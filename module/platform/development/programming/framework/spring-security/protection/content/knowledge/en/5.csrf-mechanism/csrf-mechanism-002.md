# The Role of Automatically Included Browser Credentials

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Explain why **automatically included browser credentials** (sometimes called *ambient authority*) are a prerequisite for many CSRF attacks.
- Distinguish **session cookies**, **cookies containing access tokens/JWTs**, browser-cached HTTP credentials, client TLS certificates, and **bearer tokens explicitly attached to headers by application code**.
- Predict when a cookie is sent based on `Domain`, `Path`, `Secure`, `SameSite`, site/origin, and request type (navigation, form, `fetch`).
- Analyze why a server that accurately identifies the login session can still process an operation **not intended by the user**.
- Assess CSRF defense requirements for Spring Security **Servlet** and **Reactive**, including APIs described as "stateless", and test assumptions in a browser.

## 1. Core Point: The Browser Can Carry User Authority into Requests Not Initiated by the User

When a user logs into a website, the application typically needs to identify them on subsequent requests. The most common approach is for the server to issue a **session cookie**. From then on, when the browser sends a request to a matching destination, it automatically decides which cookies to attach according to cookie rules; the currently displayed page's code **does not necessarily need to call a "login" operation or read the cookie value**.

Illustrative example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=None
~~~

When a request is sent by the browser to `https://account.example` in a context where the cookie above is allowed to be sent, the request can carry:

~~~http
POST /profile/email HTTP/1.1
Host: account.example
Cookie: JSESSIONID=opaque-session-id
Content-Type: application/x-www-form-urlencoded

email=somebody@example.test
~~~

The server looks up the corresponding session and recognizes that the user is logged in. **Identifying the session does not prove that the user intended to change their email.** That is the security gap that CSRF checks must fill.

> **Essence of CSRF:** An attacker exploits the browser automatically carrying credentials to the target application, causing the server to mistake a third-party-triggered request for a legitimate action from the user themselves.

The example cookie value is purely illustrative, not an actual session ID. Setting `SameSite=None` here demonstrates a case where cross-site cookies can be sent; browsers may still apply policies restricting third-party cookies.

## 2. What Does "Automatically Sent Credentials" Mean?

We distinguish two behaviors:

1. **Automatically attached:** The browser already holds a credential and can add it to requests to a matching target without the source page needing to read that credential.
2. **Explicitly attached:** Application code must obtain a token from a source and explicitly place it in the request, such as the `Authorization` header.

With the first behavior, another page can **trigger a request** via a form, navigation, or browser-permitted mechanism. If the credential is still sent automatically and there is no measure verifying the request's intent, CSRF can occur.

With the second behavior, a malicious page usually **does not have the token** and cannot use an HTML form alone to instruct the browser to automatically attach the target application's bearer header. This generally reduces the risk of **traditional CSRF based on automatic credentials**, though the application must still guard against XSS, token leakage, and other misconfigurations.

### 2.1. Classification of Common Authentication Mechanisms

| Mechanism | Who Puts the Credential into the Request? | Relevance to CSRF |
|---|---|---|
| **Session cookie** (`JSESSIONID`, `SESSION`, or another configured name) | Browser automatically selects and sends it per cookie rules. | **At risk** when the cookie is sent in a third-party-triggered request and the endpoint lacks protection. |
| **JWT/access token in a cookie** | Browser automatically sends the cookie; server decodes/validates the token. | **Still at risk** even without server-side session storage: a cookie is an automatically sent credential. |
| **Browser-cached/remembered HTTP Basic** | The browser *may* automatically add credentials for the matching protection realm, depending on storage and browser behavior. | **Requires assessment**; you cannot assume only cookies cause CSRF. |
| **HTTP Negotiate/Integrated Authentication** | The browser and OS *may* automatically participate in authentication per configuration policies. | **Requires assessment**, especially in internal/intranet environments. |
| **Client TLS certificate (mTLS)** | The browser may present a matching certificate during the TLS handshake per configuration/consent. | **Potentially relevant** if another source can trigger requests carrying the client's identity. |
| **Bearer token in `Authorization` added by the application** | Application JavaScript/client explicitly sets the header. | **Generally not vulnerable to cookie-style CSRF** if the browser does not auto-attach the token and no other automatic auth path exists. |
| **Token stored only in app memory or `localStorage`** | The browser itself does not automatically turn this token into a header for every request. | **Does not by itself create cookie-style CSRF conditions**; XSS and token-exposure risks still apply. |

**JWT, session, and "stateless" describe how authentication or state is managed; they do not determine whether a credential is sent automatically.** You must look at **how the token is transported**.

Note that `localStorage` has no `HttpOnly` flag. If unauthorized code runs in the application's origin (XSS), tokens stored there can be accessed. Therefore, choosing where to store bearer tokens on the client must consider threat models beyond CSRF.

## 3. Example: Valid Credentials but Invalid Action Intent

Suppose `https://account.example` has a form to change an email address:

~~~http
POST /profile/email
Content-Type: application/x-www-form-urlencoded

email=new-address@example.test
~~~

The user is logged into `account.example`. The attacker controls `https://offer.attacker.test`, where they place a form:

~~~html
<form id="change-email" method="post"
      action="https://account.example/profile/email">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
<script>
  document.getElementById("change-email").submit();
</script>
~~~

This form contains neither the victim's password nor their cookie. Nor does the attack page necessarily have permission to read the response from `account.example`. Yet if the browser **automatically sends a valid cookie** with the request, the server receives two signals:

- **Cookie/session:** "This request is associated with user A's session."
- **Form body:** "Change the email to address B."

If the server relies solely on the session to decide whether to process the request, it can execute the wrong request. **The `Cookie` header only confirms login context; it does not demonstrate the user's consent to the action being performed.**

~~~mermaid
sequenceDiagram
    actor U as User A
    participant B as Browser
    participant W as Attacker-controlled page
    participant S as account.example app

    U->>S: Valid login
    S-->>B: Set-Cookie: session
    U->>W: Open external page
    W-->>B: Auto-submitting HTML form
    B->>B: Apply Domain, Path, Secure, SameSite
    alt Cookie allowed to be sent
        B->>S: POST /profile/email + Session Cookie
        S->>S: Authenticates as User A
        alt No effective CSRF check
            S-->>B: Change email for account A
        else Valid CSRF check
            S-->>B: Reject request missing/invalid token
        end
    else Cookie blocked by policy
        B->>S: POST /profile/email without session cookie
        S-->>B: Do not process under A's identity
    end
~~~

The decision point in the diagram is the step where **the browser selects credentials and the server accepts the operation**. The form is merely the vehicle that triggers the request; in another setting, an attack page might use navigation, resource loading, or browser APIs depending on which HTTP methods the endpoint accepts.

## 4. How Does the Browser Decide to Send Cookies?

Not every cookie is sent on every request. When analyzing CSRF, specific conditions must be examined:

| Attribute / Policy | Impact on Sending Cookies | Impact on CSRF |
|---|---|---|
| **Domain (host-only / `Domain`)** | A cookie without `Domain` is usually sent only to the exact hostname that set it; a cookie with `Domain=example.com` can be sent to that hostname and matching subdomains. | Determines which endpoints can receive the cookie. |
| **`Path`** | Restricts which request paths can receive the cookie. | Helps scope cookies by path, **not a sufficiently strong security boundary** to isolate apps on the same origin. |
| **`Secure`** | Sends the cookie only over an appropriate secure connection, typically HTTPS. | Protects cookie transport; **does not by itself prevent CSRF**. |
| **`HttpOnly`** | Prevents ordinary JavaScript from reading the cookie via `document.cookie`. | Reduces certain cookie-exposure risks from XSS; **does not stop the browser from sending the cookie**. |
| **`SameSite`** | Controls cookie transmission in certain cross-site contexts. | Directly affects the exploitability of forged requests. |
| **Cookie expiration and state** | Expired, deleted, blocked, or invalidated cookies do not provide an authenticated session. | A request may be sent but will not be processed under the victim's identity. |
| **Browser cookie policies** | Browsers may block/restrict third-party cookies or apply partitioned cookies. | Outcome depends on the specific browser and navigation context. |

### 4.1. What Do Host-Only and Domain Mean?

Example:

~~~http
Set-Cookie: SESSION=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: SHARED=xyz; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Suppose both cookies are set from a hostname under `example.com` permitted to set that domain:

- `SESSION` without `Domain`: a **host-only** cookie, sent only to the hostname that set it.
- `SHARED` with `Domain=example.com`: can be sent to `example.com` and matching subdomains, subject to other attributes.
- A source page on `other.example.com` can have a different **origin** from `account.example.com` while sharing the same **site**. If it triggers a request to `account.example.com`, whether the cookie is sent is still governed by the target hostname and cookie rules.

Do not equate **"Can the source page read the cookie?"** with **"Will the browser send the cookie to the target hostname?"**. An external source page does not need to read the cookie value to exploit automatic sending.

### 4.2. SameSite: Site Is Not Origin

**Origin** is defined by *scheme + hostname + port*; for example, `https://app.example.com` and `https://api.example.com` are two different origins.

**Site** under modern classification is *scheme + registrable domain* (where applicable). Thus, two subdomains under the same registrable domain and scheme are generally **same-site yet cross-origin**. That is why `SameSite` must not be understood as "only pages from the same origin can send the cookie".

| `SameSite` Setting | Behavior Related to Cross-Site Requests |
|---|---|
| `Strict` | Cookie is not sent in cross-site contexts. |
| `Lax` | Ordinarily not sent with **cross-site form POSTs**; may be sent in **top-level navigations using safe methods**, such as a user following a `GET` link. |
| `None; Secure` | Cookie is eligible to be sent in many cross-site contexts, depending on the browser's current cookie policy. |

Examples with the same login session but different behaviors:

- External site submits a **form POST** and the cookie has `SameSite=Lax`: the cookie is usually excluded from the cross-site request.
- External site triggers a **top-level navigation via GET** and the cookie has `SameSite=Lax`: the cookie can be sent.
- External site submits a **form POST** and the cookie has `SameSite=None; Secure`: the cookie can be sent if other policies permit.
- A page on a same-site subdomain triggers a form POST to another subdomain: `SameSite=Lax` or `Strict` does not necessarily block it, because the context **may be same-site**; you still need to check whether the cookie matches the target hostname.

Some browsers have compatibility exceptions when a cookie **does not declare** `SameSite`, especially for newly created cookies. Therefore, do not infer from attribute names alone; confirm the actual cookie policy and test in target browsers.

**Important consequence:** `GET` must never modify state, even when cookies already use `SameSite=Lax`. A delete/modify action via `GET` can still suffer CSRF through cross-site navigation.

### 4.3. How Do Cookies Differ Across Forms, Navigations, and Fetch?

**Navigations and HTML forms:** The browser can send requests to another origin. If cookie rules allow, cookies matching the **request target** can be attached. The attack page does not need to know the cookie, and simple HTML forms generally do not require a CORS preflight mechanism.

**JavaScript `fetch`:** Includes an additional `credentials` option that affects credential attachment:

~~~javascript
// Same origin: fetch defaults to credentials: "same-origin".
fetch("/profile", { method: "GET" });

// Cross-origin call: only considers sending cookies when "include" is declared,
// but still subject to SameSite and browser cookie policies.
fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

// Does not send credentials under fetch's credentials mechanism.
fetch("/public", {
  method: "GET",
  credentials: "omit"
});
~~~

`credentials: "include"` **does not override** `SameSite`, `Secure`, or third-party cookie-blocking policies. Conversely, `credentials: "same-origin"` in `fetch` does not mean *every* browser request mechanism omits cross-site cookies: **HTML forms and navigations follow their own rules**.

CORS governs whether cross-origin JavaScript may access responses and which requests require a preflight. **Not being able to read the response does not mean the request was not sent**, much less that the server did not execute the action. This is a critical point to verify when investigating CSRF.

## 5. When Automatically Sent Credentials Become a CSRF Vulnerability

For the phenomenon of "browser automatically sending credentials" to become an impactful CSRF issue, the typical chain of conditions is:

1. The user holds valid credentials that the browser can automatically carry to the application.
2. A third party can trigger a request that the server accepts in terms of **method, URL, and payload format**.
3. The credentials are sent on **that exact request** under browser policies.
4. The request performs an impactful operation (changing a password, updating an email, making a payment, deleting content, linking an account, etc.).
5. The server accepts the request based solely on authentication and business checks, **lacking an effective CSRF defense**.

Missing any of these conditions can cause a specific attack path to fail. For example:

- The browser submits the form but omits the cookie, and the server returns the login page.
- The credentials are sent, but the server requires a valid **CSRF token**, so the request is rejected.
- The external page cannot construct a valid request with headers or formatting that the endpoint actually accepts.
- The endpoint does not change state, so the request path under review produces no CSRF impact in the sense of altering account actions.

Therefore, **automatically sent credentials are a critical enabling condition, but by themselves do not prove a vulnerability exists**. You must observe the endpoint and its request-rejection behavior.

### 5.1. Why Doesn't HttpOnly Solve the Problem?

`HttpOnly` prevents a page's JavaScript from reading the cookie via ordinary APIs. An attacker on another website is already prevented from reading `account.example`'s cookies due to origin boundaries. Yet neither of those **forbids the browser from sending the cookie to `account.example`** when a request satisfies cookie rules.

In other words:

- **Credential secrecy:** Does the attacker know the cookie value?
- **Credential transport path:** Does the browser automatically attach the cookie to a request triggered elsewhere?
- **Authority to perform the action:** Does the server verify that the request came from a legitimate flow in addition to validating the cookie?

CSRF defense addresses the latter two questions; `HttpOnly` primarily supports the first.

### 5.2. Is a Cookie Containing a JWT Different from a Session Cookie?

Consider two ways to structure a backend:

~~~text
(A) Cookie: JSESSIONID=opaque-id
    Server: look up corresponding SecurityContext / session

(B) Cookie: AUTH_JWT=signed-token
    Server: verify signature, expiration, and authorities in JWT
~~~

Approach (A) typically relies on server-side session data. Approach (B) can authenticate without storing sessions on the server. Yet to **the browser**, both are automatically sent cookies. If used to authenticate data-modifying requests, **both still require CSRF evaluation**.

Conversely:

~~~http
Authorization: Bearer eyJ...
~~~

if this header only appears because **legitimate client code explicitly places it on the request**, a form on an external website cannot automatically make the browser attach that bearer token. The key condition is that **no other automatic authentication method is also accepted by the server**.

## 6. Direct Connection to Spring Security: Servlet and Reactive

The **SPRING_SECURITY_HTTP_PROTECTION** module examines multiple HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Specifically for CSRF, the first question when designing configuration is: **with which credentials does the application authenticate browser-originated requests, and are those credentials attached automatically or explicitly?**

### 6.1. Spring Security Servlet

For a Spring MVC/Servlet application using `formLogin()` and HTTP sessions:

1. The user logs in successfully.
2. The security context associated with the user can be stored/retrieved via the session mechanism and `SecurityContextRepository` as configured.
3. The browser carries the session cookie (typically `JSESSIONID` in a servlet environment) on matching requests.
4. Spring Security provides **`CsrfFilter`** to validate CSRF tokens for protected requests; by default, methods not considered safe such as `POST`, `PUT`, `PATCH`, and `DELETE` are subject to verification.

Illustrative configuration keeping the default CSRF mechanism:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        // Do not disable CSRF: the default configuration still applies.
        return http.build();
    }
}
~~~

The example assumes appropriate Spring Security Servlet dependencies. When a logged-in user sends a data-modifying POST **without a valid CSRF token**, the request is typically rejected with `403 Forbidden` before executing business logic. Real-world application configurations may customize where tokens are stored or how they are transmitted.

### 6.2. Spring Security Reactive/WebFlux

With WebFlux, the security flow typically uses `SecurityWebFilterChain`, `ServerHttpSecurity`, and `CsrfWebFilter`. The browser can still use a session cookie (`SESSION` or another name depending on resolver configuration), while requests are processed reactively.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
        // CSRF remains enabled under the default configuration.
    }
}
~~~

The nature of the risk **does not change between Servlet and Reactive**: the browser can automatically send session cookies, while the server must validate state-changing requests. Differences lie primarily in the configuration APIs, filters, and corresponding session/token management mechanisms.

### 6.3. When to Be Cautious About "Our API Is Stateless So Disable CSRF"

Evaluate based on **accepted credentials**, not merely how the architecture is described:

| Case | Assessment |
|---|---|
| Endpoint using a session cookie after form login | Maintain CSRF protection for state-changing operations. |
| Endpoint decoding a JWT from an `HttpOnly` cookie | The cookie is still sent automatically; evaluate CSRF similarly. |
| API accepting only a bearer token placed in `Authorization` by the client | Cookie-style CSRF protection may not be needed for these endpoints, after confirming no other automatic credentials are accepted. |
| Same endpoint accepting **both** bearer tokens and session cookies | Cookie-based authentication path still needs protection; an attacker can target that exact path. |
| API storing no session but using HTTP Basic or browser-handled integrated auth | Must still assess CSRF because a stateless server does not eliminate client-side automatic credential attachment. |

You should not apply a global CSRF-disable statement merely because some endpoints accept bearer tokens. First, precisely determine the endpoint scope and every authentication mechanism those endpoints accept.

## 7. Why Do CSRF Tokens Solve the "Auto-Send" Problem?

A CSRF token is a value issued/verified by the application to bind state-changing requests to a legitimate flow. In principle:

- Session cookies are **automatically attached** by the browser, so an attacker does not need to know the cookie to make the browser send it.
- A valid CSRF token must be **obtained and placed into the form/header as specified by the server** by a legitimate page or client.
- A website on another origin ordinarily cannot read the content containing the token inside the target application's page; nor can it generate a valid token itself.
- The server checks the token before allowing a state-changing operation. Having a valid cookie **is not enough** if the token is missing or wrong.

Example of a valid form *after the application has embedded the issued token into the page*:

~~~html
<form method="post" action="/profile/email">
  <input name="email" type="email" required>
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Change email</button>
</form>
~~~

The value `SERVER_ISSUED_TOKEN` is only an illustrative symbol; the application must **generate and embed the real token** into the form. For JavaScript-driven applications, how the token is sent via a header and obtained depends on Spring Security configuration, token storage strategy, and client integration approach.

A cookie named `XSRF-TOKEN` **is not sufficient protection if the server only checks the automatically sent cookie**. Under the *double-submit cookie* pattern, the legitimate client must also send the token value in a header or form field and the server must compare them properly, while ensuring appropriate token integrity/binding. This relies on the difference between **a cookie the browser sends automatically** and **a value that legitimate code/pages actively transmit according to protection rules**.

Spring Security provides corresponding repositories and filters for Servlet/Reactive; selecting a specific token policy belongs to advanced configuration and testing.

## 8. Request Analysis: Detecting Which Credentials Were Sent Automatically

When testing an authorized environment, you can use browser developer network tools to observe a state-changing request.

### Step 1. Identify How the User Is Authenticated

Observe a legitimate request in the Network tab:

~~~http
POST /account/settings HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

timezone=Asia/Ho_Chi_Minh
~~~

If the server authenticates from `JSESSIONID`, investigate the cookie-sending flow and CSRF token.

If the request uses:

~~~http
POST /api/settings HTTP/1.1
Host: api.example.com
Authorization: Bearer ...
Content-Type: application/json

{"timezone":"Asia/Ho_Chi_Minh"}
~~~

ask **who added the `Authorization` header**. A header explicitly added by application JavaScript differs from an authentication mechanism attached automatically by the browser.

### Step 2. Inspect How the Cookie Was Set

Inspect the response containing `Set-Cookie` and significant attributes:

- Does the cookie have `Domain`? If not, it is host-only.
- Does `Path` cover the endpoint path?
- Does the request use HTTPS matching `Secure`?
- Is `SameSite` set to `Strict`, `Lax`, or `None`? Are there additional browser policies?
- Is the cookie still valid and the server-side session still active?

Do not draw conclusions solely from `Application → Cookies`. Check **whether the cookie was actually sent or excluded in that specific request**, including the exclusion reason if DevTools displays it.

### Step 3. Test State-Changing Requests Missing or With Wrong CSRF Tokens

In a test environment:

| Request | Expectation When CSRF Protection Is Active |
|---|---|
| Valid credentials + POST missing CSRF token | Rejected, typically `403` under default Spring Security. |
| Valid credentials + POST with wrong token | Rejected. |
| Valid credentials + POST with valid token and authorization | Can pass the CSRF step; business outcome still depends on validation, permissions, and data. |
| No credentials + POST with invalid token | Must not be executed under a logged-in user's identity. |
| Cross-site form in a real browser | Must check whether the cookie is sent and whether the token is rejected; do not infer from an HTTP client. |

**Note:** HTTP clients like cURL/Postman can deliberately insert a `Cookie` header as configured by the tester. That helps test whether the server requires a CSRF token, but **does not prove a browser will send the cookie when a victim visits an external website**. To test web exploitability, you must verify against real browser behavior.

### Step 4. Distinguish Reasons for Rejection

A `403` error may stem from a **CSRF token**, **access permissions**, or another defensive mechanism. A `401`/redirect to the login page may indicate that credentials were not sent or are no longer valid. Inspect the filter/security chain and endpoint behavior before concluding.

On Servlet, CSRF-related exceptions can include `MissingCsrfTokenException` and `InvalidCsrfTokenException`. On WebFlux, cross-check against `CsrfWebFilter` behavior and reactive security configuration. Do not infer causes from status codes alone.

## 9. Cases Commonly Misjudged

### "The app uses JWT so CSRF is impossible"

Incorrect if the JWT is placed in an automatically sent cookie. You must inspect how the token is transported and whether the endpoint accepts that cookie when performing operations.

### "HttpOnly cookies prevent the attack page from reading the session, so that is safe enough"

The attack page does not need to read the cookie to trigger a request. `HttpOnly` protects cookie secrecy, whereas CSRF controls **the legitimacy of state-changing requests**.

### "CORS does not grant permission, so forms from other sites cannot be submitted"

A simple HTML form can create a cross-site request without needing CORS permission to read the response. If the server executes the action before response reading is blocked, the impact has already occurred.

### "SameSite=Lax blocks every request not sent from our own page"

`Lax` still has cases where cookies are sent, notably top-level navigations using safe methods. Two different origins can also be same-site. `SameSite` should not be treated as the sole defense.

### "Just check that the user is logged in"

Checking login status only answers **who is being identified**. For requests carrying automatically sent credentials, the server still needs to verify **whether the state-changing request is valid under CSRF protection**.

### "Not storing sessions on the server eliminates automatically sent credentials"

A cookie containing a JWT, browser-reused HTTP Basic credentials, or other automatic authentication forms can still carry authority into requests. Server-side "statelessness" does not automatically eliminate CSRF.

## 10. Quick Analysis Exercises

**Scenario A — session cookie and POST from an external site.** The application uses `SameSite=None; Secure`, relies on a session cookie for authentication, has a POST endpoint accepting forms, and performs no CSRF token check. Target browsers actually send the cookie in the request. **Assessment:** typical prerequisites for CSRF are satisfied; appropriate CSRF validation must be added.

**Scenario B — bearer header created by an SPA.** The application accepts only `Authorization: Bearer ...` explicitly added by same-origin client code. No automatically sent cookie/session/Basic auth is used by the API to authenticate. **Assessment:** an external page cannot simply submit a form and automatically gain a valid bearer header; traditional CSRF risk is lower, though XSS prevention, token protection, and proper CORS configuration remain essential.

**Scenario C — JSON Web Token in a cookie.** The backend is called "stateless" yet reads a JWT from an `AUTH` cookie and handles `PATCH /profile`. **Assessment:** a cookie is an automatically sent credential, so CSRF must still be evaluated based on request types, cookie policies, and measures to reject forged requests.

**Scenario D — two subdomains.** The frontend `https://ui.example.com` and API `https://api.example.com` have different origins but share the same site. The API authenticates using a cookie matching the `api.example.com` host. **Assessment:** you cannot conclude `SameSite=Strict` automatically blocks every request from `ui.example.com` or another same-site subdomain; you must examine `Domain` configuration, request mechanisms, and CSRF tokens.

## Summary

Automatically attached browser **credentials** are the foundation of many CSRF scenarios: a browser can carry session cookies, JWTs in cookies, or other automatic authentication into a third-party-triggered request. The server may authenticate the **right identity** while still processing the **wrong intent**.

When designing Spring Security HTTP defense layers on **Servlet** or **Reactive**, verify credential types and their transport paths before deciding CSRF scope. `HttpOnly`, `Secure`, `SameSite`, and CORS provide different barriers; **CSRF tokens or equivalent request verification mechanisms** are the direct defense layer enabling the application to reject forged state-changing operations. Testing must examine both **actual browser requests** and **decisions made by the server's security filter chain**.
