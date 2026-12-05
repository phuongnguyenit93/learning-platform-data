# Login CSRF and Binding the Login Action

## Lesson Objectives

When mentioning **Cross-Site Request Forgery (CSRF)**, a common example is an external site trying to trick an already logged-in user's browser into transferring funds or changing a password. However, **logging in is also an action that changes authentication state**. Even before a user is authenticated, an unbound **POST /login** request can create a session **that is not the session the user intended to choose**. This is the **login CSRF** scenario.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module: applying HTTP and browser defense layers in Spring Security — from CSRF, CORS, security headers, CSP, HSTS, HTTP firewall to session protection — across both **Servlet/Spring MVC** and **Reactive/Spring WebFlux**.

After this lesson, you can:

1. Explain what **login CSRF** is, why it differs from CSRF on an already-authenticated business request, and how it differs from **session fixation**.
2. Describe a scenario where a browser is logged into an **attacker-controlled account** and its consequences for privacy, data writing, and identity confusion.
3. Design the flow **GET login page → issue pre-authentication CSRF token → POST /login with token → authenticate → create/rotate session → safe redirect**.
4. Understand clearly that **permitAll does not mean disabling CSRF**, **SameSite/CORS do not replace CSRF**, and recognize the limitations of **Origin/Referer/Fetch Metadata**.
5. Configure **Spring Security 6.x** with **HttpSecurity** and **ServerHttpSecurity**, protecting form login, custom login, and SPA login.
6. Bind **OAuth2/OIDC** federated login using **state, PKCE, nonce, redirect URI, and issuer/audience validation** according to each mechanism's role.
7. Test missing/invalid token requests, successful login, session fixation, logout, OAuth callback errors, and proxy/cookie issues in real environments.

## 1. What Is Login CSRF?

**Login CSRF** is a form of CSRF aimed at **creating or changing a browser's login state** without the user's intentional approval. Unlike traditional CSRF examples, the victim **does not necessarily need to be logged in beforehand**.

Typical example: an attacker has a valid account on the application and tries to trick the victim's browser into sending a login request **using the attacker's own account**. If the application accepts a POST login from an external site without an appropriate CSRF defense mechanism, the victim's browser may end up with a session belonging to the attacker's account.

### 1.1. A Possible Scenario

Suppose:

~~~text
Application:      https://shop.example.com
External website: https://outside.test
Attacker account: attacker-account
Victim account:   victim-account (or victim is not logged in)
~~~

A sequence of events:

1. The attacker has valid credentials for **attacker-account** on shop.example.com.
2. The victim visits the website outside.test.
3. The external website triggers a **POST /login** form containing the credentials for attacker-account.
4. If the endpoint does not validate origin/CSRF and the browser accepts the returned session cookie, the login state on shop.example.com may switch to **attacker-account**.
5. The victim returns to shop.example.com, sees the UI showing as logged in, and **does not realize the account is not theirs**.
6. The victim performs actions such as adding an address, saving a phone number, uploading documents, writing draft content, or saving transaction details **into attacker-account**.
7. The attacker logs back into their own account and can read the data written into that account, depending on application features and permissions.

This is **an illustrative scenario for defense analysis**. Feasibility depends on the endpoint, session/cookie policy, browser context, and other validation layers. Not all browsers and applications behave identically regarding Set-Cookie/navigation.

### 1.2. What Makes This Situation Dangerous?

The attacker **does not need to know the victim's password**. The goal may be:

- Causing **identity confusion**: the user believes they are working inside their own account.
- Tricking the user into inadvertently entering private data into an **attacker-controlled account**.
- Mixing data or application state such as search history, settings, shopping cart, addresses, or uploaded files.
- Causing account-linking, federated login, or binding an external identity to an unintended account if the flow lacks proper binding.
- Breaking assumptions about **user intent**: "the browser already has a session" does not prove the user chose the identity in that session.

This is not merely a UI bug displaying the wrong name; it is a **security state transition performed through a request not bound to a valid flow**.

### 1.3. Sequence Diagram

~~~mermaid
sequenceDiagram
    participant A as Attacker at outside.test
    participant B as Victim Browser
    participant S as Application shop.example.com
    A->>B: External page leads to form POST /login
    B->>S: POST /login with attacker credentials
    Note over B,S: Only succeeds if required checks are missing
    S->>S: Authenticate attacker-account
    S-->>B: Set-Cookie/session for attacker-account
    B->>S: User opens site and enters private data
    S->>S: Save data to attacker-account
    Note over A,S: Attacker can view data in their own account
~~~

What needs to be protected is **the binding between the browser, a legitimately initiated login flow, and the resulting identity**.

## 2. Distinguishing Login CSRF from Similar Vulnerabilities

| Threat | What does the attacker control or influence? | Typical consequence | Primary defenses |
| --- | --- | --- | --- |
| **Login CSRF** | Browser is triggered into an unintended login; may use attacker's credentials. | Victim receives a session for an unintended account. | Pre-login CSRF token; flow binding; additional origin checks; OAuth state. |
| **Business CSRF** | Browser already has a session; attacker triggers POST/PUT/PATCH/DELETE. | Unintended operation on the authenticated account. | CSRF token, authorization, SameSite as defense-in-depth, proper HTTP methods. |
| **Session fixation** | Attacker forces browser to use a known or pre-selected session ID, then victim logs in. | Attacker can leverage the still-valid ID after the user authenticates. | Rotate/change session ID upon auth, protect cookie/session store. |
| **Session hijacking** | Attacker steals the victim's valid session ID/token. | Direct use of the victim's session. | HTTPS, Secure/HttpOnly, session revocation, XSS mitigation, risk detection. |
| **Credential stuffing** | Attacker tries leaked username/password pairs against the login endpoint. | Direct login using the user's credentials. | Rate limiting, MFA, credential protection, and abuse detection. |
| **Login phishing** | User is lured to a fake login page. | Exposed password/token or tricked into confirming login. | Origin checks, trusted UX, phishing-resistant MFA. |
| **OAuth login CSRF** | Authorization response/callback is swapped or does not match the browser's request. | Linking or logging into the wrong account. | state bound to authorization request; callback validation; appropriate PKCE/nonce. |
| **Post-login open redirect** | Attacker controls the redirect URL after login. | Phishing or data leakage via URL, loss of flow control. | Redirect allowlist, only use validated internal paths. |

These issues can **occur simultaneously**, and fixing one does not automatically block the others. For example, **rotating the session ID after login** prevents fixation but does not detect that the browser logged into the attacker's account.

### 2.1. Login CSRF Does Not Need to "Steal Cookies"

In login CSRF, the attacker typically wants **the victim's browser to receive a session for the attacker's account**, rather than stealing the victim's current session ID. Therefore, simply adding HttpOnly to the cookie does not solve the root cause.

### 2.2. Session Fixation Is Not Login CSRF

An application may rotate the session ID upon login while still processing a POST /login without a CSRF token. In that case:

~~~text
Browser is forced to POST /login with attacker's credentials
   → server authenticates attacker-account
   → server creates/rotates session ID very securely
   → browser is still logged into the wrong account
~~~

The session ID is protected against fixation, yet **the user's intent in choosing the identity remains unverified**.

Conversely, a valid CSRF token at login does not guarantee the server rotated the session ID. **Both** must be designed properly.

## 3. Why Can an External HTML Form Send a Login Request?

The **Same-Origin Policy (SOP)** restricts JavaScript from one origin from reading the DOM/response of another origin. However, SOP does not prevent all **navigations, HTML forms, and embedded resources** from making cross-origin requests.

The following form structure illustrates a **risky request pattern** if the login endpoint lacks CSRF protection:

~~~html
<form action="https://shop.example.com/login" method="post">
  <input type="hidden" name="username" value="attacker-account">
  <input type="hidden" name="password" value="ATTACKER_OWN_TEST_PASSWORD">
  <button type="submit">Continue</button>
</form>
~~~

A standard POST form can use **application/x-www-form-urlencoded**, which belongs to the class of requests that can be sent **without a CORS preflight**. The browser can send the response to a navigation. The external website does not need CORS permission to read the response for a server-side action to have already occurred.

In real-world scenarios, the attacker does not necessarily control the victim's password: they can use credentials of **an account they own** when exploiting login CSRF.

### 3.1. CORS Is Not a Login Protection Mechanism

CORS answers: **JavaScript from which origin is allowed by the browser to read cross-origin responses and make CORS-scoped requests?**

It does **not** answer: "Is this a login intentionally initiated by the user?"

A browser can submit a non-preflighted form, the server can receive and process the POST, and the external website still cannot read the response due to SOP/CORS. **The state-changing action may already be complete before the read-permission decision occurs**.

Login CSRF is not fixed simply by returning:

~~~http
Access-Control-Allow-Origin: https://shop.example.com
~~~

The header above may be part of a CORS policy, but it **does not bind the login request to a session/flow initiated by the official login page**.

### 3.2. SameSite and Cookies During the Login Phase

SameSite=Strict/Lax cookies can reduce whether **existing cookies** are sent on many cross-site requests. However, login CSRF has a distinct trait: the login request **can cause the server to create or replace a new session cookie**, so you cannot conclude safety just by saying "the old session cookie is not sent."

Depending on the navigation type, Set-Cookie handling, third-party cookie policies, and browser behavior, outcomes can vary. For IdP login callbacks, a **top-level navigation GET** may still carry SameSite=Lax cookies. Cookie policies also change across browser versions.

**Design takeaway:** SameSite is a defense-in-depth layer, not a replacement for **CSRF token/state and flow verification**.

### 3.3. Request Content-Type and Custom Headers

For a custom-built SPA login, frontend code might use JSON:

~~~javascript
await fetch("https://shop.example.com/login", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    username: "learner",
    password: "example-only"
  })
});
~~~

**Warning:** Spring Security's default form login filter expects **username/password form parameters**, and does not automatically parse a JSON body as shown above. If you want JSON login, the application must build an appropriate authentication mechanism and preserve corresponding CSRF/session constraints.

The fact that application/json typically triggers a **CORS preflight** on cross-origin fetch is not proof that login is bound. Endpoints might still accept form POSTs, or there may be non-Fetch/XHR requests.

## 4. The Right Principle: Login Is a Sensitive State Transition

A cookie/session-based form login flow should be treated as a **state transition**:

~~~text
Before login:
  Anonymous session / request context
  ↓
GET /login:
  Display valid form, browser receives server-issued CSRF token
  ↓
POST /login:
  Browser submits credentials + CSRF token from the valid flow
  ↓
Spring Security:
  Validate CSRF → authenticate credentials → handle session fixation
  ↓
After login:
  Session bound to the right principal; CSRF token rotated/re-issued as appropriate
  ↓
Browser:
  Verify current user and proceed to controlled destination
~~~

Crucially, **the CSRF token must be available before the user logs in**. The mechanism for issuing the CSRF token must not require an already-authenticated user, because its purpose is to protect the initial login request itself.

### 4.1. GET /login and POST /login Have Different Responsibilities

| Endpoint | Purpose | Critical defenses |
| --- | --- | --- |
| **GET /login** | Display login form/UI, obtain token or initiate flow navigation. | Secure response, CSP, anti-clickjacking, HTTPS, no sensitive data in URL. |
| **POST /login** | Authenticate credentials and change session/principal. | **CSRF token**, credential verification, session fixation protection, rate limiting, valid redirect. |
| **GET /login?error** | Display safe error state. | No unescaped input reflection, no sensitive data leakage. |
| **POST /logout** | Invalidate session/credentials per policy. | CSRF token, invalidate session, clear cookies with matching scope. |
| **OAuth2 authorization callback** | Complete federated login flow. | **state** and protocol checks, do not infer safety solely from HTTP method. |

Some federated login protocols use a **GET** callback and still establish a session. That is a **dedicated boundary protected by state and OAuth2/OIDC checks**; you must not open an arbitrary GET endpoint to log users in just because GET does not require a CSRF token under the default matcher.

### 4.2. Login Must Confirm the Resulting Identity

After successful authentication, the application should display **the active identity and context**, especially when multiple accounts or tenants exist:

- Logged-in account name/identifier, organization, or workspace.
- Warning when the user switches to an unexpected account if the UX supports multiple identities.
- Re-confirmation or **step-up authentication** for particularly sensitive actions.
- Clear account-switching flow without automatically writing private data into an unintentionally switched account.

UX measures are **supplementary defenses**, not replacements for pre-login CSRF checks or server-side authorization.

## 5. Designing CSRF Tokens for the Pre-Authentication Phase

### 5.1. A CSRF Token Is Not Another Password

A CSRF token is a security value issued and verified by the application to distinguish a request going through a legitimate flow from a request crafted by an external website. It does not prove an account has permissions, does not replace MFA, and does not allow skipping password verification.

In a Servlet session-based application, Spring Security typically uses a mechanism binding the token to a session/repository. When login completes, the session ID can be rotated and the CSRF token can be refreshed according to the protection strategy.

### 5.2. The Token Must Come from a Valid Page or Endpoint

For an HTML form served by the application itself:

~~~html
<form method="post" action="/login">
  <label for="username">Username</label>
  <input id="username" name="username" autocomplete="username">

  <label for="password">Password</label>
  <input id="password" name="password" type="password"
         autocomplete="current-password">

  <input type="hidden" name="_csrf"
         value="TOKEN_ISSUED_BY_SPRING_SECURITY">
  <button type="submit">Sign in</button>
</form>
~~~

The value TOKEN_ISSUED_BY_SPRING_SECURITY **is only a placeholder** in this documentation. The server must generate and validate a real token, never hard-coding a static string in published HTML.

Template engines integrated with Spring MVC/Spring Security can automatically insert the hidden field for POST forms; inspect the actual rendered HTML output to avoid either missing or duplicating the token.

### 5.3. Pre-Login Tokens May Create an Anonymous Session

An unauthenticated browser may receive an anonymous session cookie when GET /login creates/saves a CSRF token. This **does not mean the user is authenticated**.

~~~text
GET /login
  → CSRF repository generates or stores token
  → browser may receive an anonymous-state session cookie

POST /login + token
  → CSRF filter validates token
  → Authentication filter verifies password
  → Session is rotated/re-identified according to policy
~~~

In modern Spring Security, tokens may be generated using a **deferred/lazy** mechanism. If the frontend uses a custom login page, ensure the token is **accessed/rendered** or the token-issuing endpoint actually triggers the needed token generation. Do not assume a token is always already inside the session simply because CSRF middleware is enabled.

### 5.4. The Token Must Be Bound to the Appropriate Context

Key design requirements:

1. **Unpredictable** and generated using a trusted framework mechanism.
2. **Scoped/associated with a session or repository mechanism** matching the protection model.
3. **Verified on the server** when handling POST /login; do not just check that the field name is present.
4. **Not leaked** via URLs, access logs, analytics, Referer, or sent to untrusted websites.
5. **Re-issued/adjusted after login/logout** if the session/token lifecycle requires it.
6. **Do not reuse a token from one session** in a new session and misdiagnose it as a CORS error; investigate the token repository and session properly.
7. **Do not publicly cache** responses containing a user-specific token.

Note that Spring Security 6 uses token processing that can **mask the token returned to the browser** to mitigate BREACH risks; do not manually compare two raw token strings in JavaScript and assume the server is right or wrong. The token flow must be compatible with the configured repository and handler.

### 5.5. CSRF Tokens Differ from Password Reset/MFA Tokens

- A CSRF token protects a **request/state transition** from being initiated out-of-flow.
- A password reset token proves access to a **recovery channel** per contract, usually with its own lifetime and one-time use.
- OTP/MFA/WebAuthn increase assurance of **identity or authentication**.
- OAuth2 state binds an **authorization response** to a login flow.
- OIDC nonce binds an **ID token** to an authorization request in required cases.

Do not indiscriminately substitute one token type for another.

## 6. Spring Security Servlet: Protecting Default Form Login

In **Spring Security 6.x, Spring MVC/Servlet**, CSRF protection is enabled by default unless you changed it. By default, Spring Security requires a token for unsafe methods like **POST/PUT/PATCH/DELETE** and does not require a CSRF token for **GET/HEAD/TRACE/OPTIONS**.

Because form-based login uses **POST /login**, it belongs to the group of requests requiring a CSRF token. This holds **even when the user is not yet logged in**.

### 6.1. Basic SecurityFilterChain Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class FormLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/assets/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation -> fixation.changeSessionId()))
                .logout(logout -> logout
                        .invalidateHttpSession(true))
                .build();
    }
}
~~~

Explanation of each component:

- **formLogin(Customizer.withDefaults())** uses Spring Security's form login, including the default login processing path. If no custom login page is configured, Spring Security can provide a default login page.
- **csrf(Customizer.withDefaults())** keeps CSRF protection active, including for POST /login; it is not an instruction to "skip login."
- **sessionFixation(changeSessionId())** explicitly states the intent to rotate the session ID upon successful login in supporting Servlet containers, preventing fixation.
- **logout(invalidateHttpSession(true))** requires invalidating the HttpSession on logout, rather than only changing UI state.
- **authorizeHttpRequests** manages resource access permissions; allowing anonymous access to GET /login does not mean CSRF is skipped on POST /login.

Enabling CSRF is not enough if a custom login page **fails to send the token**, or if the application adds another filter chain that disables CSRF for /login. Verify the actual filter chain applied to the endpoint.

### 6.2. permitAll Only Handles Authorization

Suppose you have this configuration:

~~~java
.formLogin(form -> form
        .loginPage("/login")
        .loginProcessingUrl("/login")
        .permitAll())
~~~

**permitAll()** allows unauthenticated browsers to access the login page and process login according to configured permissions; **it does not cause CsrfFilter to skip checking POST /login**.

This is an important distinction:

~~~text
POST /login
    ↓
CSRF filter: is the token valid?
    ↓
Authentication filter: are username/password correct?
    ↓
Session strategy: rotate/establish session per configuration
    ↓
Success/failure handler: respond or perform valid redirect
~~~

The overall order in a given filter chain may include additional filters; the diagram highlights that **CSRF is a check separate from anonymous authorization and password authentication**.

### 6.3. Custom Login Page with Thymeleaf

If using a custom page, e.g., a Spring MVC controller:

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

And the **login.html** template using Thymeleaf integrated with Spring MVC:

~~~html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Sign in</title>
</head>
<body>
  <form th:action="@{/login}" method="post">
    <label for="username">Username</label>
    <input id="username" name="username" autocomplete="username">

    <label for="password">Password</label>
    <input id="password" name="password" type="password"
           autocomplete="current-password">

    <button type="submit">Sign in</button>
  </form>
</body>
</html>
~~~

With **Thymeleaf/Spring MVC integration**, a form with **th:action** and method POST usually has Spring Security/Spring MVC automatically insert the hidden CSRF parameter via **RequestDataValueProcessor**. **Inspect the actual rendered HTML** and ensure the hidden field appears with the right name and value. Do not rely on auto-insertion while also manually inserting the field without checking for duplicates.

If rendering HTML manually without this integration, you may need to supply the token from the CSRF request attribute and add the appropriate hidden field:

~~~html
<!-- Illustrative approach when managing the CSRF field manually. -->
<input type="hidden"
       name="_csrf"
       value="TOKEN_ISSUED_BY_SERVER">
~~~

The value in the example is only a placeholder; never use it in production. For HTML forms with standard content types, Spring Security can by default read the token from a **request parameter** or header depending on configuration.

### 6.4. When Login Returns 403 Before Checking the Password

If the page renders normally but POST /login returns **403**, do not assume the password is wrong. Check:

1. Does the form have the **_csrf** field or CSRF header matching the configuration?
2. Does that field contain a token issued by the server for the **same browser/session**?
3. Was the session cookie used to store/read the token sent on the POST?
4. Did the token become invalid due to login/logout/session rotation or server restart?
5. Is a **load balancer** routing requests across two unsynchronized session stores?
6. Did the POST request hit the expected SecurityFilterChain with CSRF enabled?
7. Was the actual error caused by **CSRF** or another filter returning 403? Check logs to verify.

If the token is missing, Spring Security may reject the request before UsernamePasswordAuthenticationFilter checks the password; this is **the intended login CSRF protection**.

### 6.5. Production Session Cookie

Example Spring Boot 3.x properties for Servlet sessions in an HTTPS environment:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        name: __Host-APPSESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
~~~

**__Host-** requires Secure, Path=/, and no Domain when the cookie is set. Verify this cookie in DevTools in the actual deployment environment. The **30m** value is an example idle timeout, not an absolute lifetime or fixed policy.

Secure/HttpOnly/SameSite are important session defense layers. Yet **none of those attributes alone prove the user intentionally chose the account during login**. CSRF tokens and flow checks remain essential.

## 7. Cross-Origin SPA Login: Pre-Login Tokens, Cookies, and CORS

If the HTML frontend is at **https://app.example.com** and the login backend is at **https://api.example.com**, you have at least two origins. CORS, cookies, and CSRF must be designed **from the anonymous stage**.

### 7.1. Overall Flow

~~~mermaid
sequenceDiagram
    participant SPA as SPA app.example.com
    participant B as Browser
    participant API as Spring API api.example.com
    SPA->>B: Initialize login page
    B->>API: GET /csrf (credentials include)
    API-->>B: CSRF token + session cookie if needed
    B-->>SPA: Token if actual response has valid CORS
    SPA->>B: User submits username/password
    B->>API: OPTIONS preflight (if custom header present)
    API-->>B: Valid CORS policy
    B->>API: POST /login + form fields + CSRF token + cookie
    API->>API: Validate CSRF, authenticate, session fixation
    API-->>B: Success/failure per contract, Set-Cookie if appropriate
    B->>API: GET /api/me using new cookie
    API-->>SPA: User identity if CORS, auth, permissions valid
~~~

In this diagram, GET /csrf does not require the user to be logged in, though it may require an **anonymous** session cookie for the repository. **CORS must allow GET /csrf and POST /login**, not only /api/**.

### 7.2. Exposing the Token in Spring MVC

An example endpoint using CsrfToken provided by Spring Security:

~~~java
import java.util.Map;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PreLoginCsrfController {

    @GetMapping("/csrf")
    Map<String, String> csrf(CsrfToken csrfToken) {
        return Map.of(
                "headerName", csrfToken.getHeaderName(),
                "parameterName", csrfToken.getParameterName(),
                "token", csrfToken.getToken());
    }
}
~~~

With the appropriate repository/handler, calling **getToken()** materializes the need to retrieve the server-issued token value. Evaluate the **deferred token** mechanism, token representation for BREACH mitigation, and token rotation for your Spring Security version.

**This endpoint should only be callable from a frontend allowed by CORS**. Do not open reading the token response to all origins with credentials. Token responses should avoid public caching; never log tokens or put tokens in URLs.

### 7.3. Servlet Configuration for SPA Login

An illustrative configuration with Spring Security 6.x:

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
class SpaLoginSecurityConfig {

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
                        .successHandler((request, response, authentication) ->
                                response.setStatus(
                                        HttpServletResponse.SC_NO_CONTENT))
                        .failureHandler((request, response, exception) ->
                                response.sendError(
                                        HttpServletResponse.SC_UNAUTHORIZED))
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation -> fixation.changeSessionId()))
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
                "Content-Type", "X-CSRF-TOKEN"));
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

Here, returning **204 No Content** after successful login is an **illustrative application-defined contract**, not the formLogin default. Returning **401** for invalid credentials is also illustrative; real systems must handle errors without leaking information.

Because default formLogin uses **form parameters** for username/password, the frontend must send data in a compatible format or you must build an authentication filter/handler supporting JSON. Do not confuse adding application/json to headers with the default parser being able to read JSON.

**Important note on Java code:** The basic Servlet configuration in section 6 and the SPA configuration here are **two illustrative options for two different applications/strategies**. Do not put two SecurityFilterChain beans with overlapping matchers into the same application expecting them to merge automatically. Choose and refine one to fit your actual architecture.

### 7.4. Frontend Sending Form Parameters and CSRF Token

An SPA example:

~~~javascript
const apiBase = "https://api.example.com";

async function login(username, password) {
  // Fetch token while unauthenticated, still sharing the same browser cookie jar.
  const csrfResponse = await fetch(apiBase + "/csrf", {
    credentials: "include",
    cache: "no-store"
  });
  if (!csrfResponse.ok) {
    throw new Error("Failed to initialize login session");
  }

  const csrf = await csrfResponse.json();
  const body = new URLSearchParams({ username, password });

  const loginResponse = await fetch(apiBase + "/login", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body,
    redirect: "follow"
  });

  if (!loginResponse.ok) {
    throw new Error("Login failed");
  }

  // Do not infer user identity solely from POST status.
  const meResponse = await fetch(apiBase + "/api/me", {
    credentials: "include",
    cache: "no-store"
  });
  if (!meResponse.ok) {
    throw new Error("Failed to verify session after login");
  }

  return meResponse.json();
}
~~~

This example assumes the backend returns **204 on login success** and implements **GET /api/me** returning the session's identity data. If the backend uses formLogin's default 302 redirect, fetch follows redirects per Fetch rules, but **does not navigate the document like a browser form**; do not use response.redirected or a 200 from an HTML login page to conclude the user is authenticated.

**Do not log username/password/CSRF token** in production telemetry, do not store passwords in localStorage, and do not put credentials in URL queries.

### 7.5. Common SPA Login Issues

| Symptom | Possible cause | Check |
| --- | --- | --- |
| GET /csrf returns 401. | Token-issuing endpoint requires authentication. | Allow anonymous access to the specific endpoint, keep CSRF on POST /login. |
| GET /csrf does not store the expected cookie. | Secure, Domain, Path, SameSite, credentials, or third-party cookie policy. | DevTools Storage/Network and cookie blocked reasons. |
| POST /login returns 403. | Missing/wrong CSRF token, mismatched session, or request routed to a different chain. | CsrfFilter logs, Cookie, token header, and repository. |
| OPTIONS /login returns 401/403. | Preflight blocked by authentication/gateway before CORS. | CORS filter/allowed Origin/method/header, proxy ordering. |
| POST /login returns 200 but user is still not logged in. | Request may have redirected to HTML login page or custom handler. | Inspect redirect chain and call GET /api/me. |
| POST succeeds but JS cannot read response. | Actual response lacks proper CORS headers. | Inspect actual 204/401/403 response; never open wildcard. |
| A post-login request fails with 403 CSRF. | Token was rotated/cleared on successful authentication. | Fetch fresh CSRF token after login using the current session. |
| Post-login cookie unstable across multiple servers. | Session repository not shared or proxy/cookie config wrong. | Redis/Spring Session, routing, and session TTL. |

### 7.6. Do Not Use CORS as a User Identity Allowlist

Even if the API returns:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

an XSS script running inside app.example.com itself can call the API via the browser if conditions align. **CORS does not protect against XSS on a trusted origin**. Furthermore, non-browser HTTP clients are not bound by SOP/CORS like JavaScript.

The API must validate session, resource permissions, CSRF token, and request data regardless of whether Origin is in the allowlist.

## 8. Reactive/WebFlux: Login CSRF with ServerHttpSecurity

**Spring Security WebFlux** uses **SecurityWebFilterChain** and **ServerHttpSecurity**, not Servlet's HttpSecurity/HttpSession. However, the browser model **remains the same**: cookie/WebSession login is a state transition that must be protected.

### 8.1. WebFlux Form Login Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveLoginSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/assets/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

Core points:

- Default form login handles credentials via Spring Security WebFlux's mechanism.
- **CSRF is not disabled**: login POST still requires a token under the default matcher.
- WebFlux uses **WebSession** and reactive CSRF repositories, not Servlet's HttpSessionCsrfTokenRepository.
- The login page or token-issuing endpoint **must support unauthenticated users** if required by a custom frontend.
- Verify the token is included in HTML/form/SPA and submitted properly.
- Successful login execution must establish/maintain authentication state per WebFlux's session strategy; do not assume Servlet session fixation settings automatically apply identically in WebFlux.

### 8.2. Custom Login Page in WebFlux

When designing a custom WebFlux login page, note that the CSRF token may be stored/placed in **ServerWebExchange** as a **Mono<CsrfToken>**. Template/rendering logic must actually resolve this value to generate the hidden form field.

An illustrative form:

~~~html
<form method="post" action="/login">
  <label for="username">Username</label>
  <input id="username" name="username">
  <label for="password">Password</label>
  <input id="password" name="password" type="password">
  <input type="hidden" name="_csrf"
         value="TOKEN_FROM_REACTIVE_CSRF_REPOSITORY">
  <button type="submit">Sign in</button>
</form>
~~~

This **is not a complete production template**. The token must come from the active CSRF mechanism, never hardcoded as a placeholder. If using Thymeleaf/WebFlux or another library, verify integration to render the reactive token properly.

### 8.3. WebFlux CORS When SPA Is on Another Origin

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveLoginCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/csrf", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

When using this CORS source configuration, **SecurityWebFilterChain** must integrate it via appropriate CORS configuration, for example:

~~~java
// Add inside ServerHttpSecurity configuration for SPA/WebFlux:
http.cors(cors -> cors.configurationSource(corsConfigurationSource()));
~~~

**Do not mix** Servlet's UrlBasedCorsConfigurationSource with the **org.springframework.web.cors.reactive** package. Determine how the WebSession cookie, CSRF repository, and token exchange work in the reactive stack.

CORS preflight OPTIONS requests usually do not carry session cookies, so they must be handled before authentication steps that could block for missing sessions. **The actual POST /login** still requires a CSRF token.

### 8.4. WebFlux Session Cookie

In an HTTPS system, you can configure WebSession cookie attributes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
                new CookieWebSessionIdResolver();

        resolver.setCookieName("__Host-APPSESSION");
        resolver.addCookieInitializer(cookie -> cookie
                .path("/")
                .secure(true)
                .httpOnly(true)
                .sameSite("Lax"));
        return resolver;
    }
}
~~~

With **__Host-**, do not set Domain. If WebSessionIdResolver is already registered by Spring Session or another configuration, pick a single configuration owner to avoid duplicate beans. WebFlux does not use **server.servlet.session.*** like Servlet.

### 8.5. Protect Login as a Flow, Not a Single 302 Result

Both Servlet and WebFlux must test:

1. Anonymous GET /login or /csrf receives a valid form/token per design.
2. POST /login missing a token is rejected.
3. POST /login with an invalid token is rejected.
4. POST /login with a valid token but wrong password is rejected.
5. POST /login with a valid token and valid password establishes the expected session/principal.
6. Session is not fixed to an attacker-known ID.
7. After logout, the old session is no longer accepted.
8. A user cannot send a custom header to switch identity or tenant on their own.

## 9. OAuth2/OIDC Login CSRF: Binding the Authorization Response to the Initial Request

An application that does not use a direct username/password form may authenticate via **OAuth2 Authorization Code Flow** or **OpenID Connect (OIDC)**. In that case, the browser redirects through an **Identity Provider (IdP)** and returns to the application's **callback**. Login CSRF risks still exist if an authorization response **is not properly bound to the flow initiated by this browser**.

### 9.1. Trust Boundary of Federated Login

Suppose:

~~~text
Application: https://app.example.com
IdP:         https://identity.partner.test
Callback:    https://app.example.com/login/oauth2/code/partner
~~~

Illustrative flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring OAuth2 Client
    participant I as Identity Provider
    B->>A: Start login with IdP
    A->>A: Generate state, PKCE; store flow context
    A-->>B: Redirect to authorization endpoint
    B->>I: Authorization request
    I->>I: Authenticate user, consent if needed
    I-->>B: Redirect back to callback with code and state
    B->>A: GET /login/oauth2/code/partner?code=...&state=...
    A->>A: Verify state and browser's original request
    A->>I: Back-channel code exchange + PKCE verifier
    I-->>A: Token response
    A->>A: Verify issuer/audience/signature/nonce if OIDC
    A-->>B: Create or update application session
~~~

**The browser is a front-channel transport**, not proof that any callback is valid. An attacker might try directing the browser to a callback containing a code/state from another flow. If the app processes the callback without verifying the binding, there is a risk of **logging into or linking the wrong account**.

### 9.2. What Is State For?

**state** is a sufficiently unpredictable value generated by the OAuth2 client when starting the authorization request, linked to the login context stored by the client. Upon receiving the callback, the client must verify **the received state matches the pending request** and process exactly one valid flow.

Principles:

- State is freshly generated per request/flow and unpredictable.
- State is stored or bound to the browser/session using an appropriate repository.
- State must be verified before accepting the authorization response.
- Never use a fixed constant state for all users.
- Never accept a callback without a corresponding initiated request.
- Manage request/state lifecycle to prevent replay and confusion across concurrent flows.
- Do not embed unnecessary plain-text sensitive data inside state in URLs.

In Spring Security Servlet, authorization requests are by default stored via a repository tied to HttpSession when using standard OAuth2 client configurations. If customizing **AuthorizationRequestRepository**, preserve secure binding; do not switch to an arbitrary integrity-unprotected cookie and skip state validation.

### 9.3. PKCE Does Not Replace State

**Proof Key for Code Exchange (PKCE)** binds the authorization code to the **code verifier** created by the client at the start of the flow. It is especially important to mitigate **authorization code interception/injection** and is the recommended defense for modern authorization code flows.

However:

- PKCE is not a redirect URI allowlist.
- PKCE does not confirm the user is authorized to access a resource.
- PKCE does not allow skipping state/correlation checks in the login architecture.
- PKCE does not replace OIDC ID token validation requirements.

**State and PKCE complement each other**, protecting different properties of the flow.

### 9.4. OIDC Nonce and ID Token

When using OIDC, some flows need or use **nonce** to bind the ID token to the authorization request and mitigate replay/substitution per protocol rules. When validating an ID token, verify:

- Signature and allowed algorithms.
- **iss** matches the trusted IdP.
- **aud** matches the client ID, along with related rules if multiple audiences exist.
- **exp**, iat, and applicable timing checks.
- **nonce** if sent/required by the flow.
- Other OIDC claims like azp when applicable, and issuer/provider mix-up handling.

**An ID token proves identity to the OIDC client under protocol rules**, not an access token granting access to every API. Do not extract only a sub claim from a token while ignoring issuer, audience, or signature.

### 9.5. Redirect URI and Mix-Up

A valid callback must arrive at the path configured for the client/IdP:

~~~text
https://app.example.com/login/oauth2/code/partner
~~~

Do not accept an arbitrary redirect_uri or next parameter from the browser to override the registered callback. Nor should you use a policy like "URL contains example.com" to allow redirects, because that string can appear inside an attacker's hostname.

Systems connecting to multiple IdPs must distinguish **which provider/issuer issued the response** and avoid confusing an authorization response from IdP A with a request intended for IdP B. Issuer mix-up can lead to trusting the wrong token/endpoint even though the callback looks valid.

### 9.6. GET Callbacks Are Not Protected by Default CSRF Matchers Like POST /login

An OAuth2/OIDC callback typically uses **GET** and can modify the session after authentication. By default, Spring Security does not require a **CSRF form token** on GET, so you cannot rely solely on CsrfFilter to protect the callback.

This boundary must be protected by **state, PKCE, redirect URI, token validation, and authorization request context**. That is why you must never conclude "GET callbacks have no CSRF token so there is no protection against login CSRF."

In some integrations, **response_mode=form_post** causes the IdP to POST the callback via the browser. In that case, evaluate **SameSite cookies, state correlation, CSRF matchers, and the callback endpoint** specifically. If a CSRF exception is needed for that exact protocol callback, it must be **very narrow** and paired with full flow validation; never disable CSRF application-wide.

### 9.7. Spring Security OAuth2 Login Configuration

In Spring MVC/Servlet, federated login configuration can start with:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OidcLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .oauth2Login(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

This configuration also requires **spring-security-oauth2-client**, client registration and provider metadata, registered redirect URIs, and appropriate scopes. When using OIDC, proper configuration/validators are also needed to perform OpenID Connect login.

**This is an alternative to password-based formLogin in the previous examples**, not a requirement to enable both for login CSRF protection. An application supporting multiple login methods must design the UX and boundaries of each flow.

In WebFlux, the conceptually equivalent structure is:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveOidcLoginSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/public/**").permitAll()
                        .anyExchange().authenticated())
                .oauth2Login(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

Both snippets keep CSRF enabled for other session/cookie-based operations. Do not assume that just because login happens via OAuth2, all POST requests in the application no longer need CSRF protection.

## 10. Binding Login to the Right Browser, Account, and Session

A secure implementation must look at the **entire lifecycle** rather than just the /login endpoint.

### 10.1. Before Login: Anonymous Context

The login page may need to create a CSRF token before authentication. An anonymous session exists on the server if required by the repository, but there is no authenticated principal yet.

Mitigate **session fixation** and never accept a client-chosen session ID and keep reusing that exact ID after authentication. If remember-me cookies or another automatic login method exist, the user state transition policy must also be defined.

### 10.2. Upon Successful Login: Session Fixation Strategy

A session-based application should use appropriate fixation protection:

~~~text
Before login:
  Session ID A (anonymous)
  ↓
POST /login + valid CSRF token + correct credentials
  ↓
Spring Security authenticates
  ↓
Session fixation protection
  ↓
After login:
  Session ID B (authenticated), per configured strategy
~~~

In modern Servlet containers, **changeSessionId** is a built-in strategy. This **differs** from requiring a CSRF token: both protect against different conditions.

One technical note: **the pre-login CSRF token may be cleared/rotated after successful authentication** depending on CsrfAuthenticationStrategy or the configured repository/handler. An SPA should not cache one pre-login token forever for all subsequent POSTs; it needs a way to obtain a new token after session change when required.

### 10.3. When a User Has Multiple Accounts

If the application supports switching accounts or multiple tenants:

- Clearly display the **current user/tenant** before sensitive operations.
- Never automatically submit user data into an account that was unexpectedly switched.
- Never trust client-supplied X-Account-Id/X-Tenant-Id headers from the frontend as proof of identity.
- Never treat "account is logged in" as proof that the user is authorized to access someone else's order.
- Include confirmation/reauthentication steps when linking accounts, changing email, adding payment methods, or confirming sensitive actions.
- Evaluate session and token boundaries when a user **switches accounts in the same browser**.

### 10.4. Post-Login Redirects Must Not Be Arbitrarily Chosen by Attackers

A parameter like:

~~~text
/login?next=https://outside.test/collect
~~~

if used directly by the server for redirection can create an **open redirect** or phishing vector. When using SavedRequest/RequestCache in Spring Security, understand how the original request is saved and where the user is sent after login.

For custom-designed application redirects, prefer **validated internal paths** or an origin/route allowlist. Never allow arbitrary query strings or headers to redirect to an attacker's host.

### 10.5. Login Success Handlers Must Not Leak Credentials

Never put session IDs, refresh tokens, access tokens, or CSRF tokens into:

- Redirect URL query strings.
- Logs or analytics.
- Generated download filenames/paths.
- Publicly visible error messages.
- postMessage with targetOrigin "*" when carrying sensitive data.
- Responses sent to an origin without an appropriate CORS allowlist.

When using **Secure, HttpOnly** session cookies, the frontend generally does not need to read the session ID directly; the browser sends it automatically per cookie rules. When needing to know login state, the frontend calls a protected **/api/me** endpoint to retrieve authorized identity details.

## 11. Logout and Re-Login: A Connected Chain of States

Login CSRF directly relates to logout and re-authentication:

~~~text
Anonymous → Login success → Authenticated
Authenticated → Logout → Anonymous
Anonymous → Re-login → Authenticated (possibly a different account)
~~~

Each transition must be properly protected:

- **POST /login**: do not skip CSRF just because there is no principal yet.
- **POST /logout**: is an authentication-state-changing action; typically protected by CSRF when enabled by default.
- **GET /logout**: must not become an endpoint that automatically invalidates sessions just for the convenience of an anchor link.
- **OAuth callback**: bind authorization request/state instead of treating arbitrary GET callbacks as safe.
- **Remember-me or IdP SSO**: after logout, the browser may still hold credentials that re-authenticate per policy, so clearly define the scope of "logging out."

### 11.1. Logout Must Revoke the Server-Side Session

Example logout form in a server-rendered application:

~~~html
<form method="post" action="/logout">
  <input type="hidden" name="_csrf"
         value="TOKEN_ISSUED_BY_SERVER">
  <button type="submit">Sign out</button>
</form>
~~~

The token is an illustrative placeholder. Framework/template integrations can automatically insert the corresponding CSRF field.

Do not merely delete cookies and hide the UI. **The server must invalidate the session**; if remember-me tokens, refresh tokens, or other sessions fall under the logout policy, handle them explicitly.

### 11.2. Login State Across Multiple Tabs

Two same-origin tabs can hold different UI states while sharing a single cookie jar in the browser profile. When one tab logs into another account:

- The other tab may keep displaying the old username in its cache/UI.
- New requests will carry the new session cookie, causing a mismatch between "displayed user" and "server-authenticated user."
- SPAs need a mechanism to **revalidate the principal** on tab focus, after login/logout, or upon receiving auth-state-change signals.
- For sensitive actions, the server must check current authorization rather than trusting an identity cached in the frontend.

BroadcastChannel can synchronize UX across same-origin tabs, but **BroadcastChannel is not authentication proof and does not revoke sessions on its own**.

### 11.3. CSP, Frame Policy, and Protecting the Login UI

Login pages containing password fields and authentication state should be protected with appropriate layers:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Cache-Control: no-store
~~~

This policy illustrates **login HTML served by the application**. A cross-origin frontend needs CSP configured on the host serving the HTML page itself. If logging in via an IdP or using other legitimate assets/redirects, test and tune the directives.

**frame-ancestors** helps mitigate clickjacking by preventing the login page from being embedded arbitrarily. CSP does not replace CSRF tokens, and TLS/HSTS protect the transport channel rather than proving user login intent.

### 11.4. Defending Against Credential Stuffing and Account Enumeration

CSRF protection does not stop attackers from sending bulk login requests directly via an HTTP client. Independent measures are required:

- Multi-signal rate limiting with safeguards against mass account lockouts.
- Password spraying and anomalous login detection.
- MFA/WebAuthn where appropriate.
- Secure password storage using proper password hashing; never log passwords.
- Avoid leaking account existence via error messages or timing where feasible.
- Secure account recovery and password reset policies.
- Restrict access to admin pages and high-risk endpoints appropriately.

**Brute-force protection and login CSRF are two distinct threat models**. Do not weaken CSRF just because the application has CAPTCHA or MFA.

## 12. Origin, Referer, and Fetch Metadata: Supplementary Signals for Login

Beyond CSRF tokens/state, an application can inspect browser-managed headers to evaluate request context. However, they **must not serve as the sole authentication proof**.

### 12.1. Origin

For example, a browser sends:

~~~http
POST /login HTTP/1.1
Host: shop.example.com
Origin: https://shop.example.com
Content-Type: application/x-www-form-urlencoded

username=learner&password=...
~~~

For a login request coming from a same-origin page, Origin reflects the valid origin. If the request comes from **outside.test**, the browser may send outside.test's Origin per applicable rules.

To use Origin as a secondary signal:

- Compare exact **scheme + host + port** against an allowlist; never just search for the substring example.com.
- Do not trust **Origin: null** by default.
- Define a policy for requests missing Origin based on client/browser/flow type.
- Separate same-origin, different-origin same-site, and cross-site cases.
- Never use Origin to verify passwords, OAuth tokens, or user permissions.

A non-browser HTTP client can spoof Origin freely, so Origin must never replace authentication/authorization.

### 12.2. Referer

Referer can indicate the source URL:

~~~http
Referer: https://shop.example.com/login
~~~

However, Referer can be **absent or stripped** due to Referrer-Policy, privacy settings, or request type. Never rely on substring matching against URLs, nor conclude a missing Referer always means an attacker.

Origin/Referer can help flag unexpected flows alongside CSRF checks, but fallback logic must be explicitly designed and tested.

### 12.3. Sec-Fetch-Site and Fetch Metadata Headers

Modern browsers can send:

~~~http
Sec-Fetch-Site: same-origin
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
~~~

These headers help the server distinguish navigations, API requests, or same-origin/same-site/cross-site sources.

Limitations:

- **same-site is not same-origin**: an untrusted subdomain can be same-site with the application.
- Some requests from bookmarks, the address bar, or older browsers may omit headers or carry **Sec-Fetch-Site: none**.
- OAuth2/OIDC callbacks typically come from a **cross-site IdP**, so blindly rejecting all login-related cross-site navigations can break valid federated logins.
- Fetch Metadata headers are not cryptographic proof; non-browser HTTP clients can set them arbitrarily.

Use Fetch Metadata as a **supplementary resource isolation policy** with explicit exceptions for genuinely needed flows, while keeping CSRF tokens/state where required.

### 12.4. CSP form-action and frame-ancestors

On **the login page HTML**, a policy like:

~~~http
Content-Security-Policy: form-action 'self'; frame-ancestors 'none'
~~~

helps the browser restrict form targets and iframe embedding of the page. This mitigates unintended submissions/clickjacking targeting the application's own page.

However, an external website can build **its own form** pointing its action at your application; the CSP of **shop.example.com's login page** does not control forms created inside outside.test's document. Therefore, **form-action does not replace CsrfFilter** on POST /login.

## 13. Testing Login CSRF and Session Binding

The scenarios below are meant for **test environments you control**. Do not attempt to log into someone else's account or accidentally write personal data in production.

### 13.1. Expected Results by State

| Scenario | Pre-request state | Request | Expected result |
| --- | --- | --- | --- |
| Open login page | Unauthenticated | GET /login | Valid page/token issued per configuration. |
| Missing CSRF token | Unauthenticated | POST /login with valid credentials, no token | **Rejected** due to CSRF (usually 403) before creating an authenticated session. |
| Wrong CSRF token | Unauthenticated | POST /login with wrong token | Rejected; principal unchanged. |
| Valid CSRF token, wrong password | Unauthenticated | CSRF-valid POST /login | Authentication fails; no authenticated principal created. |
| Valid token, valid password | Unauthenticated | POST /login | Logs in the right user, applies session fixation handling, responds per contract. |
| Login from external form without token | Browser may hold anonymous cookie | Cross-site POST /login | Does not switch to the externally chosen account. |
| User logged in as A, non-CSRF login as B | Authenticated as A | Externally triggered POST /login | Does not switch A to B on a tokenless request. |
| After login | Newly authenticated | Business POST with invalidated old CSRF token | May return 403; frontend must fetch fresh token per flow. |
| OAuth callback wrong state | Pending OAuth request | Callback with mismatched state | Reject callback; do not create unwanted user session. |
| OAuth callback without initiated request | No pending flow | Callback carrying code/state from elsewhere | Reject. |
| Session fixation | Existing anonymous session ID | Valid login | ID is rotated/changed per appropriate session strategy. |
| Logout | Authenticated | Valid POST /logout | Session/credentials invalidated per policy. |

### 13.2. MockMvc: Login with Missing or Invalid Token

With **spring-security-test** and configured Spring MVC, you can write tests:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LoginCsrfMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingCsrfDoesNotAuthenticate() throws Exception {
        mvc.perform(post("/login")
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfDoesNotAuthenticate() throws Exception {
        mvc.perform(post("/login")
                .with(csrf().useInvalidToken())
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfAndCredentialsCanAuthenticate() throws Exception {
        mvc.perform(post("/login")
                .with(csrf())
                .param("username", "learner")
                .param("password", "test-secret"))
            .andExpect(authenticated().withUsername("learner"));
    }
}
~~~

**Conditions for this example:** The test configuration must have a user **learner** with test password **test-secret**, and formLogin plus CsrfFilter must be active. Do not use the password above in production. Adjust assertions if your login success handler or processing endpoint differs.

The goal is to verify that **the CSRF token is a mandatory requirement even when credentials are valid**. Tests should also verify **no principal is attached to the session** after missing/invalid token requests, not merely check the HTTP status.

### 13.3. Testing Session ID Rotation

In Servlet tests, verify this sequence:

1. Browser visits GET /login and receives an anonymous session cookie if the CSRF repository creates a session.
2. Record the session ID using a safe test mechanism without logging full secrets.
3. Submit POST /login with a valid token and test credentials.
4. Confirm the session carries the right principal and **the ID has changed** per the active session fixation strategy.
5. Verify the old ID/session no longer retains previous access, confirming repository behavior.
6. After logout, verify the old session ID can no longer access protected resources.

Do not conflate session fixation tests with CSRF tests: **both need dedicated test cases**.

### 13.4. WebTestClient: Login Without and With CSRF

For WebFlux, an illustrative test snippet using **spring-security-test**:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

// webTestClient is already bound to the application/chain in the test.
webTestClient
    .post()
    .uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData("username", "learner")
            .with("password", "test-secret"))
    .exchange()
    .expectStatus().isForbidden();

webTestClient
    .mutateWith(csrf())
    .post()
    .uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData("username", "learner")
            .with("password", "test-secret"))
    .exchange()
    .expectStatus().is3xxRedirection();
~~~

This is an **illustrative snippet**, not a complete test class; it assumes successful login redirects per default formLogin and the test user is valid. If the app uses a custom success handler returning 204, update the assertion per contract. Also verify the **principal after login**, not just the redirect status.

### 13.5. Do Not Use oauth2Login() Mocks as a Substitute for Protocol Tests

Spring Security Test provides request post-processors to simulate an authenticated OIDC/OAuth2 user. They are useful for **authorization tests**, but **do not prove** that authorization code flow, state, PKCE, nonce, issuer validation, or redirect URI are protected at runtime.

To test **login CSRF in OAuth2/OIDC**, write integration scenarios against a test IdP or a real protocol simulation environment:

- Authorization response **missing state**.
- State **does not match** the authorization request initiated by the browser.
- Code issued for a different **client/redirect URI**.
- Callback arriving when **no request is pending**.
- ID token from an **untrusted issuer** or **wrong audience**.
- Wrong nonce if the flow requires nonce.
- User identity unexpectedly switching between flow steps.
- Multi-tab login/logout breaking session/state correlation.

Verify the server **does not create an authenticated session** from invalid callbacks.

### 13.6. Inspecting Form Login in DevTools

In **DevTools → Network → Application/Storage**:

1. Open GET /login and look for the **CSRF hidden field** in the rendered DOM/form if using an HTML form.
2. Check whether the response includes **Set-Cookie** and whether the browser stores the anonymous session cookie.
3. Perform a valid test login; verify POST /login carries the **Cookie** and correct CSRF parameter/header.
4. Observe the HTTP status, **Location redirect** (if any), post-auth session cookie, and **/api/me** response.
5. Verify cookies have appropriate **Secure, HttpOnly, SameSite, Path, Domain** attributes.
6. If logging in from a cross-origin SPA, inspect OPTIONS preflight and actual response CORS headers.
7. Confirm JS/HTML do not log passwords, tokens, session IDs, or responses containing secrets.
8. Log out and retry the API with the old cookie in the test environment.

A **GET /login returning Set-Cookie** is not necessarily a bug: it may simply serve an anonymous session/CSRF token. What matters is whether **POST /login validates the token** and **authenticated state** appears only after valid checks.

### 13.7. curl Helps Read HTTP, but Does Not Prove Browser Behavior

Example against a test endpoint:

~~~bash
curl -i "https://shop.example.com/login"
~~~

A simulated POST missing a CSRF token to verify server rejection, using only test accounts and authorized endpoints:

~~~bash
curl -i -X POST "https://shop.example.com/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "username=learner" \
  --data-urlencode "password=test-secret"
~~~

The result may be 403 when the CSRF filter is active, though without cookies/sessions or with other security filters, the status code may vary. **curl does not enforce SOP/CORS, SameSite, or real browser cookie mechanics**. Use curl to inspect HTTP/headers, then use a browser/DevTools to verify login CSRF scenarios end-to-end.

Never put real credentials in terminal history, shared scripts, or production logs; examples should only use dummy data in test environments.

## 14. Troubleshooting Issues Commonly Confused with Login CSRF

| Symptom | Possibilities to check | Verification method |
| --- | --- | --- |
| POST /login returns 403 before checking password. | Missing/wrong CSRF token, session mismatch, or CsrfFilter rejection. | Request token, Cookie, Spring Security logs, CSRF repository. |
| SPA reports error on POST /login, yet server authenticated. | Redirect/CORS response incompatible with fetch. | Inspect actual response, cookies, and GET /api/me. |
| GET /csrf returns 401. | Token-issuing endpoint protected like an authenticated endpoint. | Allow anonymous on the specific endpoint, keep CSRF on POST login. |
| OPTIONS /login returns 401, no POST seen. | CORS preflight blocked by authentication/gateway. | Check Origin/Access-Control-Request-* and CORS ordering before auth. |
| Browser does not save cookie after login. | Secure, SameSite, Domain/Path, __Host- prefix, third-party policy. | DevTools Cookies/Issues and Set-Cookie response. |
| GET /login missing CSRF field. | Custom template did not render token or integration broken. | Inspect rendered HTML, Thymeleaf RequestDataValueProcessor. |
| Token valid pre-login, post-login business POST returns 403. | CSRF token rotated after authentication. | Fetch new token, check repository/handler. |
| Request to instance A logs in, instance B loses session. | Unshared session store or misconfigured sticky sessions. | Check session repository, load balancer, TTL, secret/config. |
| OAuth callback reports invalid state. | Browser lost session cookie, flow expired, callback from another tab, or state actually wrong. | Authorization request repository, cookie, redirect chain, timeouts. |
| OAuth logs back in immediately after logout. | IdP still holds SSO session even though app session was destroyed. | Distinguish app cookie from IdP cookie, logout policy. |
| User logged into unintended account. | Login CSRF, account switch, or misconfigured SSO linking flow. | Audit login intent, POST /login token, state/correlation, and session principal. |
| Login fails after HTTPS proxy change. | Wrong forwarded headers/host/scheme, Secure cookie dropped, or redirect URI mismatch. | TLS termination, trusted proxies, redirect URI, and Set-Cookie. |
| Link /login?next=... redirects to strange site. | Uncontrolled open redirect / saved request. | Inspect success handler, host/path allowlist. |
| Login page CSP blocks script or form submission. | CSP script-src/form-action too strict for legitimate functionality. | Console CSP violations of the **HTML login document**. |
| POST URL works with curl but fails in browser. | Browser policy: CORS, SameSite/credentials cookies, CSP, or Mixed Content. | DevTools; do not blame everything on CSRF. |
| Cross-site POST /login lacks old session cookie. | SameSite/cookie policy, though the request may still reach the login endpoint. | Never conclude safety merely from absence of Cookie. |
| User has session but can edit another account. | Authorization bug, not purely a login CSRF bug. | Check principal and owner/tenant checks on backend. |

### 14.1. Investigating in the Right Order

For failed logins or abnormal account behavior:

1. Identify the **exact endpoint, method, and origin** that initiated login.
2. Check whether the **actual request** was sent by the browser or blocked by preflight/CSP.
3. Check where the pre-login **CSRF token** was issued and whether it belongs to the right session.
4. If federated with an IdP, inspect **state, correlation, redirect URI, and issuer**, not just a callback HTTP status.
5. Inspect the **resulting principal** on the server and session ID lifecycle.
6. Verify **cookies and session repository**, without inferring from UI.
7. Check whether redirect/logout/account switch steps can be influenced by external input.
8. Determine **business impact**: which account stored data, and whether unauthorized access occurred.
9. Only adjust CORS/CSRF/security headers once the root cause is identified; never disable defense layers just to make login "stop erroring."

### 14.2. Proxy, HSTS, and Host Headers

In production behind a reverse proxy, browsers may connect over HTTPS while the backend sees internal HTTP. The server needs the accurate **public scheme/host** to generate redirect URIs, callbacks, and cookies.

Headers such as **Forwarded** or **X-Forwarded-Proto/Host** should only be trusted after the proxy has **sanitized client-supplied headers** and only when the backend receives traffic through trusted proxies. Never trust an arbitrary Host or X-Forwarded-Host sent by an HTTP client to construct login/callback/password-reset URLs.

**HSTS** tells browsers to prefer HTTPS per received policy, but it does not solve login CSRF or state mismatch. CSP, CORS, cookie policy, TLS, and CSRF are independent layers.

## 15. Case Studies

### Scenario A — Browser Logged into the Attacker's Account

A victim is not logged into the shop. An external website causes the browser to send POST /login with the attacker's username/password. The shop does not check CSRF, and the browser subsequently displays the attacker's account. The victim saves their personal address into that account profile. What kind of vulnerability is this?

**Answer:** **Login CSRF**. The attacker does not need the victim's password; they want the victim to write data into an attacker-controlled account. POST /login must be protected with a valid CSRF token/flow, and the resulting identity must be clearly displayed.

### Scenario B — Do Anonymous Requests Still Need CSRF?

A developer argues that only logged-in users need CSRF tokens; since /login must be permitAll, they add ignoringRequestMatchers("/login"). Is that appropriate?

**Answer:** No. Login itself changes authentication state and carries login CSRF risk even without a principal. **permitAll is authorization**, not a reason to disable CSRF on POST /login.

### Scenario C — Does Rotating the Session ID Prevent Login CSRF?

An application always rotates the session ID after authentication. However, it still accepts POST /login from external pages without a CSRF token. Is there still a login CSRF risk?

**Answer:** Yes. Rotation prevents session fixation; it does not prove the victim chose the account being logged into.

### Scenario D — HttpOnly and SameSite=Lax Cookies

The team sets Secure, HttpOnly, SameSite=Lax on the session cookie and then disables CSRF on /login. Can login CSRF be considered completely eliminated?

**Answer:** No. Cookie flags reduce the attack surface but do not bind login to a CSRF token/session/authorization flow. A POST login can create a new authentication state; you must test in practice and keep login CSRF defenses enabled.

### Scenario E — CORS Disallows External Websites

The API only returns Access-Control-Allow-Origin for the official frontend. An external website can still trigger a form POST to /login without reading the response. Has CORS completely protected login?

**Answer:** No. CORS restricts cross-origin response reading, not all form POSTs or server-side actions. POST login requires a CSRF token.

### Scenario F — Custom Spring Security Form Missing _csrf

GET /login renders a nice form, username/password are correct, but POST /login always returns 403. The template uses a plain HTML form action and lacks a hidden CSRF field. How should this be fixed?

**Answer:** Ensure the login page supplies a real CSRF token and the form submits the matching field/header. If using Thymeleaf with th:action and Spring Security integration, verify the hidden token is auto-inserted; if rendering manually, obtain the token from the repository and add the proper field.

### Scenario G — Wrong Credentials but Valid CSRF

POST /login carries a valid CSRF token, but the password is wrong. Does Spring Security have to create an authenticated session because the token is valid?

**Answer:** No. CSRF only passes one check layer. Authentication still has to verify username/password, MFA if applicable, and account policies. Wrong credentials must not create an authenticated principal.

### Scenario H — SPA Needs Pre-Login CSRF, but GET /csrf Returns 401

An SPA has its login backend on another origin; it can only get a CSRF token after logging in, creating a catch-22 loop. What should be done?

**Answer:** Allow anonymous access to the specific CSRF-token-issuing endpoint or valid login page while keeping POST /login protected by the token. Configure CORS for both /csrf and /login, and verify matching cookies/sessions.

### Scenario I — SPA Sends JSON to Default formLogin

Frontend POSTs application/json with username/password fields to /login, but Spring Security does not authenticate. The team blames CSRF. Is there another cause?

**Answer:** Default form login expects **form parameters**, not automatically parsed JSON bodies. Send URL-encoded form data per contract or implement a JSON-capable authentication mechanism, while keeping CSRF if cookies/sessions can be automatically sent.

### Scenario J — OPTIONS /login Has No Cookie

When an SPA calls a cross-origin API with X-CSRF-TOKEN, the browser sends OPTIONS first and gets 401 due to a missing session cookie. Should you disable CSRF or force the frontend to attach Cookie to OPTIONS?

**Answer:** No. OPTIONS preflights normally do not carry session cookies. Configure CORS to run before auth on valid endpoints. The actual POST must still verify session, CSRF, and credentials.

### Scenario K — Login Succeeds, but Next POST Returns 403

The SPA reuses the pre-login CSRF token to send a POST updating the profile after login; the request returns 403. Why might this happen?

**Answer:** The CSRF token may be rotated/invalidated when authentication succeeds. Fetch a fresh token via the application's mechanism and ensure the new session is sent properly by the browser.

### Scenario L — State Mismatch at OAuth Callback

The browser starts logging in with an IdP; the callback returns a code, but state differs from the saved request. Should state verification be skipped because the code is valid and PKCE is enabled?

**Answer:** No. You must bind the authorization response to the browser's pending authorization request; state mismatches must be rejected per flow. PKCE is a separate code-binding layer and must not be used as an excuse to accept arbitrary callbacks.

### Scenario M — Signed ID Token, Different Audience

The IdP sends an ID token with a valid signature, but aud is not the application's client ID. Should the app create a user session because the signature is valid?

**Answer:** No. You must verify issuer, audience, signature, expiration, and nonce/applicable OIDC claims. A valid signature does not guarantee the token was issued for this client.

### Scenario N — OIDC GET Callback Creates Session

The team says GET must never create a session, so an OAuth2/OIDC callback using GET must be insecure and must be changed to POST with a CSRF form field. Is this assessment complete?

**Answer:** Incomplete. Front-channel callbacks in the authorization code flow normally use GET and are protected by **state, PKCE, redirect URI, and token validation**. You cannot arbitrarily change the method if the IdP/protocol does not support it; nor can you replace state with the application's CSRF form field.

### Scenario O — OAuth form_post and SameSite Cookies

The IdP sends a callback via form_post from another site, while the app's cookie holding the authorization request is set to SameSite=Lax. The callback cannot find the old flow. What issue needs investigating?

**Answer:** Examine cookie SameSite behavior on cross-site POSTs, how authorization requests are stored/correlated, and the actual response_mode. Do not loosen all cookies/CSRF globally; design a compatible callback flow while still validating state/nonce/PKCE per protocol.

### Scenario P — Post-Login Open Redirect

The application reads next from the query string and uses it as the redirect URL after successful login. An attacker supplies next=https://outside.test/phishing. What is the issue?

**Answer:** **Open redirect** after login, which can assist phishing or URL data leakage. Only allow internal paths or allowlist-verified origins/routes; never trust arbitrary client URLs.

### Scenario Q — Multiple Tabs on Two Accounts

Tab A displays user A. Tab B just logged into user B; the browser profile shares the new cookie. Tab A still allows updating A's orders based on the cached username A. Where is the issue?

**Answer:** The client UI is out of sync with the active session/principal. Before sensitive actions, the server must check permissions of **the actual principal on the new request**, not rely on cached names/accounts; the frontend should revalidate state on auth changes.

### Scenario R — Login on Server A, Continue on Server B

GET /login and the CSRF token are created on instance A; POST /login hits instance B using a local session store, so the token is not found. Should CSRF be removed to fix it?

**Answer:** No. This is likely a **session repository/load balancing** issue. Use a shared session store or consistent session strategy; ensure POST reaches the matching token from the anonymous session, then verify post-login rotation.

### Scenario S — Logout via GET Link

A developer changes /logout to GET so users can click an `<a>` tag; later another site can trigger this GET. What is the risk?

**Answer:** **Logout CSRF** and violation of safe GET semantics. Keep logout as a state-changing operation using POST with a CSRF token when session/cookie-based, invalidating the session server-side.

### Scenario T — OAuth Logs Back In Right After Logout

A user logs out of the app but still has an SSO session at the IdP. When they click login again, the IdP does not prompt for a password. Does this prove application logout failed?

**Answer:** Not necessarily. The app session and IdP session are independent. Verify that the app properly invalidated its own session, then determine the desired IdP logout/SSO policy.

### Scenario U — Valid CSRF Token, Unauthorized Account

A validly logged-in user holds a valid CSRF token and sends a POST changing another user's email. Can it succeed because the token is valid?

**Answer:** No. A CSRF token does not grant access to resources. The backend must verify the principal and authorization per account/tenant, and consider re-authentication for sensitive actions.

### Scenario V — Origin Header Looks Like Login Page

A non-browser HTTP client sends Origin: https://shop.example.com in POST /login without a CSRF token. Should it be allowed through because Origin is trusted?

**Answer:** No. Non-browser HTTP clients can spoof Origin. Origin is a supplementary signal; in a session/form login model, a CSRF token or equivalent design-level binding is still required.

### Scenario W — Login Page Receives CSP on JSON API

SPA HTML lives at app.example.com; the API at api.example.com sets Content-Security-Policy: frame-ancestors 'none' on JSON and assumes the HTML login is protected against clickjacking. Correct?

**Answer:** No. CSP protects the document receiving the policy; CSP/frame-ancestors must be set on **the HTML response of the login/frontend page**, not only on a cross-origin JSON API.

### Scenario X — External Form Logs In with Attacker Account

The forced-login account is low-privilege with no admin rights. A colleague concludes login CSRF is harmless because it does not make the victim an admin. Correct?

**Answer:** No. The victim can still **enter personal data, addresses, documents, or transactions** into an attacker-controlled account; low privilege does not eliminate identity confusion and data leakage risks.

## 16. Secure Implementation Checklist

### 16.1. Before Login

- [ ] Treat the login flow as a **state transition**, potentially starting from an anonymous user.
- [ ] GET /login or /csrf endpoint can **issue a valid CSRF token pre-authentication**.
- [ ] Custom forms include the right CSRF field/token; verify rendered HTML, never hard-code tokens.
- [ ] Login page uses HTTPS, appropriate CSP, anti-clickjacking, and keeps secrets out of URLs.
- [ ] No arbitrary GET endpoint accepts username/password to create an authenticated session.
- [ ] CORS for SPAs only allows specific origins and supports /csrf, /login if cross-origin.
- [ ] Session cookies have appropriate Secure, HttpOnly, SameSite, Path/Domain; verify __Host- if used.
- [ ] Password manager/autocomplete and error messages are designed not to leak accounts/passwords.

### 16.2. POST /login

- [ ] Do not disable CSRF on POST /login of session-based form login just because the endpoint is permitAll.
- [ ] Token is **verified by the server**, not merely checked for header/field presence.
- [ ] Credentials are verified by a trusted authentication provider with secure password storage.
- [ ] Rate limiting/anti-abuse mechanisms exist independently of CSRF.
- [ ] Successful login applies stack-appropriate session fixation protection.
- [ ] Failed login creates no authenticated session and avoids excessive information disclosure.
- [ ] Success/failure redirects are controlled, never accepting arbitrary external URLs.
- [ ] Frontend verifies the resulting principal rather than relying solely on a 200/302 response.
- [ ] Never log passwords, session IDs, CSRF tokens, or other credentials.

### 16.3. OAuth2/OIDC Login

- [ ] Authorization request is bound to an **unpredictable state and browser context**.
- [ ] Callbacks with no pending request or mismatched state **are rejected**.
- [ ] PKCE is used and verified for applicable authorization code flows.
- [ ] OIDC ID tokens are checked for issuer, audience, signature, timing, and nonce where applicable.
- [ ] Redirect URIs are registered/allowlisted, not dependent on arbitrary query parameters.
- [ ] Distinguish app user sessions from IdP SSO sessions.
- [ ] Test multiple IdPs, multiple tabs, flow expiry, issuer mix-up, and state correlation.
- [ ] If using form_post callbacks, assess cookie SameSite and a narrow CSRF matcher instead of disabling CSRF site-wide.

### 16.4. After Login and Logout

- [ ] New session holds the exact right principal and permissions, not relying on client-supplied account IDs.
- [ ] CSRF token is re-issued after auth/session rotation when needed.
- [ ] Multiple tabs/account switching do not cause the UI to authorize using a cached principal.
- [ ] POST /logout is appropriately protected and invalidates the server-side session.
- [ ] Refresh/remember-me tokens are revoked per separate policy.
- [ ] Expired tokens/sessions are handled cleanly in the frontend without unintentionally repeating sensitive requests.
- [ ] Private data of the old account is no longer rendered/cached as the new account.
- [ ] Audit logs record which account logged in, when, and from what event source, without storing secrets.

### 16.5. Pre-Release Negative Testing

- [ ] POST /login missing CSRF token creates no authenticated session.
- [ ] POST /login with invalid token does not alter user state.
- [ ] Valid login requires **both valid CSRF and valid credentials**.
- [ ] User A is not switched to B by an unbound external website request.
- [ ] OPTIONS /login is not blocked by auth filters before CORS evaluation.
- [ ] OAuth callbacks with missing/wrong state, issuer, or audience are rejected.
- [ ] Session fixation strategy operates as configured.
- [ ] After logout, the old session can no longer access protected endpoints.
- [ ] No open redirects via login, login error, or saved requests.
- [ ] HTTPS proxies, multiple instances, cookie policies, and CSP behave consistently.
- [ ] QA verifies server state when the browser reports errors, never assuming failure solely from a CORS error.

## 17. Key Takeaways

1. **Login CSRF is the act of forcing a browser to change login state unintentionally**, typically placing the victim into an attacker-controlled account. It can cause **identity confusion and data leakage** even when the attacker does not know the victim's password.
2. **POST /login also needs CSRF protection in session-based applications**, even before the user is logged in. **permitAll** only governs authorization; it does not bypass CsrfFilter.
3. A proper form login flow generally follows **GET /login issues token → POST /login sends token + credentials → authenticate → rotate session ID if applicable → verify resulting account**.
4. **SameSite, Secure, HttpOnly, SOP, and CORS** are defense-in-depth layers; CORS does not block all cross-origin forms, and cookie flags do not prove the user chose the account.
5. **Session fixation and login CSRF are different**: rotating the session ID does not replace verifying that the login request was legitimately initiated.
6. In **Spring Security Servlet**, keep CSRF enabled, use HttpSecurity/formLogin, and protect sessions. In **WebFlux**, use ServerHttpSecurity/formLogin/WebSession and ensure tokens are properly rendered/resolved.
7. In **cross-origin SPA login**, allow anonymous access to fetch a valid CSRF token, configure CORS on both the token and login endpoints, send cookies per browser policy, and verify the principal post-login. **JSON login is not the default for formLogin**.
8. **OAuth2/OIDC login** binds callbacks using **state**, uses PKCE for code flows, nonce when OIDC requires it, and validates redirect URIs, issuer/audience, and tokens. Never assume a GET callback is automatically safe simply because it lacks a CSRF form token.
9. **A CSRF token does not grant resource permissions**. The backend must still authenticate, authorize per account/tenant, validate business inputs, and defend against abuse.
10. **Logout** must invalidate sessions/credentials per policy and must not have side effects via GET. Handle token rotation, session lifecycle, and multiple tabs around login/logout.
11. When troubleshooting incidents, distinguish **CSRF 403**, bad credentials, session/cookie mismatches, CORS preflight, CSP, OAuth state mismatches, and reverse proxies; never disable protection layers just to mask an error.
