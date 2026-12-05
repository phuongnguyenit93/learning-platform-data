# Stale Tokens After Login, Logout, or Session Change

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. A 403 Error That Only Appears *After* the User Logs In

A Spring Boot application uses session cookies for the web UI and CSRF protection for state-changing requests. A typical sequence of operations:

~~~text
12:00  GET /csrf              -> token A
12:01  POST /login            -> login succeeds
12:01  POST /profile          -> 403 Forbidden
12:02  GET /csrf              -> token B
12:02  POST /profile          -> 204 No Content
~~~

The notable detail: the first `POST /profile` request **did send token A**, but that token had been obtained before authentication changed state. If the old CSRF token was cleared/invalidated upon successful login, the server will no longer accept token A.

Similar situations can occur:

- After **logout**: old cookies or sessions are cleared; the UI still holds the previous session's token.
- After **re-login**: an older tab submits a form carrying a hidden token from before the session transitioned.
- After **session timeout**: the browser still holds HTML/SPA state while the server no longer has the corresponding session.
- After **session fixation protection**: the session ID may rotate or the session may be replaced; the CSRF token may be cleared depending on the mechanism.
- After **SSO/OAuth2 redirect**: the app has a new authentication, yet the AJAX client still holds a token from the anonymous context.
- After **node switching / cookie path changes**: the server handling POST cannot find the CSRF state used by the prior GET.

**Objective:** accurately diagnose when a CSRF token becomes stale, distinguish invalidated tokens from tokens whose representation merely changed due to BREACH masking, build a safe token-refresh flow for Spring Security **Servlet** and **Reactive/WebFlux**, and test both the authentication path and business requests.

## 2. Distinguishing CSRF Tokens, Authentication Tokens, and Session IDs

A common mistake in bug tickets is using the word "token" for three different things:

| Data | Example | Role | What Happens on Login/Session Change |
|---|---|---|---|
| **CSRF token** | Hidden input `_csrf`, header `X-CSRF-TOKEN` | Proves a state-changing request carries a secret issued by the server in the proper context | May be cleared/rotated; must be re-issued or re-fetched |
| **Session ID** | `JSESSIONID` or another session cookie | Identifies the browser's server-side session | May rotate on login to prevent session fixation |
| **Authentication credential** | Basic credentials, Bearer access token, session authentication state | Authenticates the user | Login creates authentication; logout clears it; Bearer tokens have their own lifecycle |

A CSRF token **is not an access token**; never send it in `Authorization: Bearer ...`. Conversely, a valid access token does not automatically make a form's CSRF token valid, especially if the application still relies on cookies/sessions for authentication.

### Two Errors with the Same HTTP Status

~~~text
POST /profile, session still valid
  -> missing current CSRF token
  -> CsrfFilter/CSRF validation rejects, usually 403

POST /profile, valid CSRF
  -> user lacks ROLE_USER or does not own the profile
  -> authorization/method security rejects, usually 403
~~~

Therefore, do not conclude "the token expired" just because the frontend sees 403. Identify the rejecting filter/handler, exception, and authentication state.

## 3. CSRF Token Lifecycle and State Transition Events

In an application using a CSRF repository, you can reason in terms of these states:

~~~mermaid
stateDiagram-v2
    [*] --> Unmaterialized: Initial request/session
    Unmaterialized --> Current: Form GET or GET /csrf accesses token
    Current --> Current: Valid POST with current token
    Current --> StaleToken: Authentication/logout clears token
    Current --> StaleToken: Session expires or repository loses state
    StaleToken --> Current: Bootstrap fresh token in new context
    StaleToken --> Rejected: Subsequent POST uses old token
    Rejected --> Current: Load fresh token and validate
~~~

This is a diagnostic model, **not a rigid state machine for every Spring Security configuration**. A repository may store tokens in session, cookies, or custom storage; a masked token may change representation without the underlying token being deleted.

### Four Separate Events to Track

1. **Issue/materialize:** the token is created or loaded from the repository when requested.
2. **Expose:** the token is delivered to an HTML template, JSON endpoint, or cookie for client use.
3. **Invalidate/clear:** the expected token is deleted or retired due to login, logout, session expiration, or another mechanism.
4. **Re-bootstrap:** the client obtains a token matching the new context **before sending the next state-changing request**.

Without step 4, the frontend may continue sending the right header name and format, yet still send **an outdated value**.

## 4. Spring Security Servlet: Why Authentication Can Clear the CSRF Token

In Spring Security Servlet, the key components to understand are:

- `CsrfFilter`: enforces CSRF protection for protected requests.
- `CsrfTokenRepository`: loads/generates/saves tokens, such as `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`.
- `CsrfTokenRequestHandler`: exposes and resolves client-submitted values, potentially using masking.
- `CsrfAuthenticationStrategy`: strategy that can clear the old CSRF token upon successful authentication.
- `CsrfLogoutHandler`: handles clearing the CSRF token on logout per Spring Security configuration.
- `SessionAuthenticationStrategy` and `SessionManagementFilter` or corresponding authentication mechanisms: handle sessions and strategies when authentication changes.

Depending on the version and how authentication filters are configured, strategies wire into the flow differently. Always verify whether **the authentication success event actually invokes the active application's CSRF token-clearing mechanism**, rather than assuming based solely on dependency versions.

### Simulating a Login Flow

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant S as Spring Security Servlet
    participant R as CsrfTokenRepository
    U->>S: GET /login
    S->>R: Resolve/generate CSRF token A when form needs it
    R-->>S: Expected token A
    S-->>U: Login HTML with token A
    U->>S: POST /login with token A, username/password
    S->>R: Validate token A
    S->>S: Authentication success
    S->>R: Clear old token if configured strategy applies
    S-->>U: Redirect/new or updated session cookie
    U->>S: POST /profile with token A (stale)
    S->>R: Resolve new/different expected token
    S-->>U: 403 if mismatched
    U->>S: GET /csrf in new context
    S->>R: Resolve/generate token B
    S-->>U: Token B
~~~

Using **token A to validate the login request** and **no longer using A after authentication succeeds** is completely consistent. Token A was valid **at the moment POST login was verified**; afterward, the authentication strategy may invalidate it.

### Crucial Semantics

**CSRF invalidation after login does not mean authentication failed.** Login can succeed with a valid session and principal, yet the first AJAX request after login gets 403 simply because the app did not issue/read a fresh token.

## 5. Logout: Logout Requests May Also Need a Current CSRF Token

In applications using Spring Security's logout endpoint on Servlet, HTTP POST logout is typically protected by CSRF when CSRF is enabled. An interface:

~~~html
<form action="/logout" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log out</button>
</form>
~~~

When the logout request **is accepted**, the logout process may:

- Clear authentication from the security context.
- Invalidate the HTTP session per configuration.
- Clear/delete the old CSRF token via the logout handler.
- Remove or overwrite related cookies; exact behavior depends on configuration and repository.

**Valid sequence:**

~~~text
GET /account -> form/SPA receives current CSRF token
POST /logout with that token -> logout succeeds
Browser clears frontend CSRF state
GET /login or fresh GET /csrf -> token for new anonymous context
POST /login following the proper protected flow
~~~

If the SPA retains the previous user's token after logout, subsequent requests may fail or send an obsolete value. **Never switch to GET logout or disable CSRF just to make logout easier to call** when the application relies on cookie/browser authentication.

## 6. Session Fixation: Changing Session ID Differs from Losing the Entire Session

After login, Spring Security typically applies **session fixation** protection to avoid reusing a session ID known before authentication. However, multiple strategies exist:

| Strategy/Symptom | What Can Change | What Must Not Be Assumed Automatically |
|---|---|---|
| `changeSessionId()` | Session ID changes; session object/attributes may be preserved | "All session attributes and CSRF tokens are lost" |
| `migrateSession()` | New session; attributes may be copied over | "The CSRF token is definitely still valid" |
| `newSession()` | New session preserving data per specific policy | "Authentication and CSRF are definitely identical to old session" |
| `Session.invalidate()` | Old session is destroyed | "Client already received a new token immediately" |
| Cookie-based token repository | Expected token does not necessarily live in `HttpSession` | "Changing `JSESSIONID` automatically invalidates the raw CSRF cookie" |

**Two independent mechanisms can fire together:** session fixation protection changes the session ID **and** the CSRF authentication strategy clears the token. To know why POST after login returns 403, inspect both.

### Diagnostic Example

~~~text
Before login:
  session cookie ID A
  CSRF expected token R1

After login:
  session cookie ID B
  session attributes may have been migrated
  CSRF expected token R1 may have been cleared by auth strategy

POST using token R1:
  => Invalid if expected token was invalidated
~~~

**Never fix a CSRF error by disabling session fixation protection.** The proper fix is refreshing the CSRF token for the current context, then re-testing both login and state-changing operations.

## 7. Deferred/Lazy CSRF: A New Token May Not Exist Immediately After Login

Modern Spring Security can defer resolving/generating the CSRF token. This creates a specific scenario:

~~~text
POST /login succeeds
  -> clears old expected CSRF token
  -> redirect or JSON response never accesses the new CSRF token

Frontend reads XSRF-TOKEN cookie
  -> old cookie may have been cleared
  -> no new token included directly in login response

Frontend sends POST /profile
  -> missing token or stale token
  -> 403
~~~

That is not necessarily a bug in the CSRF repository. **The frontend simply lacks a fresh token bootstrap step.** If you need a token ready right after login, the application can:

1. Redirect to a server-rendered page containing a form that accesses `_csrf.token`.
2. Have the SPA call `GET /csrf` after authentication succeeds.
3. With a raw-cookie SPA strategy, use a handler/endpoint designed to materialize the deferred token after login/logout.

Do not assume every GET automatically creates a new token. With deferred loading, tokens only need to materialize when the frontend actually requests them; creating unneeded sessions/tokens on every static resource is not the goal.

## 8. BREACH Masking Is Not Token Rotation

Modern Spring Security Servlet often exposes CSRF tokens in a **masked** form using `XorCsrfTokenRequestAttributeHandler` to reduce the risk of leaking secrets via compressed responses (*BREACH*).

A single underlying token R can be presented in multiple ways:

~~~text
Repository token:           R
1st GET /profile:           masked(R, mask1) -> M1
2nd GET /profile:           masked(R, mask2) -> M2

M1 != M2
yet both M1 and M2 can be accepted by the server
as long as expected token R remains active.
~~~

Do not use a test like:

~~~java
assertNotEquals(firstHtmlToken, secondHtmlToken);
~~~

to **prove** the CSRF token rotated on login. Two differing strings may occur solely because each response re-masks the token.

### Proper Test to Detect Stale Tokens

Keep the same repository/session and handler:

1. Obtain a token before login; prove it is valid **before** the authentication event.
2. Log in successfully using a valid request.
3. Retry **that old token value** on a CSRF-protected POST; it should be rejected if the token was invalidated.
4. Fetch a new token in the post-login context; POST with the new token must pass CSRF validation.
5. Use logs/handlers to distinguish CSRF rejection from authorization/controller failures.

This tests **validity over time**, rather than comparing two masked strings.

## 9. HttpSessionCsrfTokenRepository vs. CookieCsrfTokenRepository After Session Transitions

The CSRF repository determines **where the expected token lives**, so the exact same login/logout sequence can produce different symptoms.

| Aspect | `HttpSessionCsrfTokenRepository` | `CookieCsrfTokenRepository` |
|---|---|---|
| Expected token location | Attribute in HTTP session | CSRF cookie |
| Browser-side signs | Hidden input/JSON token and session cookie | May also include `XSRF-TOKEN` cookie |
| After session timeout | Old expected token gone from session | CSRF cookie may remain while auth/session is gone |
| After login/logout | May be cleared by authentication/logout strategy | CSRF cookie may be cleared via `Set-Cookie` |
| How SPA receives value | Template or `GET /csrf` endpoint | Reads cookie if allowed, or endpoint |
| What to inspect | Session ID and underlying session state | Raw cookie, scope, and raw/masked handler |

### Note on Remaining Cookie After Lost Session

The browser may still hold an older `XSRF-TOKEN` cookie even after `JSESSIONID` expired. That **does not prove the user is still authenticated**, nor does it guarantee the CSRF token must be accepted. Auth/session and CSRF are two distinct layers.

In a cookie-CSRF strategy, the expected token may not depend directly on `HttpSession`. Thus, do not assume changing `JSESSIONID` **automatically** invalidates the CSRF cookie token. Check whether logout/login handlers clear the cookie and inspect the actual `Set-Cookie` headers.

## 10. Cookie Scope: Stale Token or Browser Sending the Wrong Session?

Suppose the form GET is at:

~~~text
https://app.example.com/profile
~~~

while POST is sent to:

~~~text
https://api.example.com/profile
~~~

The browser may hold a session cookie scoped only to `app.example.com` and omit it when calling `api.example.com`. The API server then cannot load the expected token for the same session, even though JavaScript still holds the right token string from the initial page.

| Attribute | Effect on Token Flow | Verification Direction |
|---|---|---|
| `Domain`/host-only | Which hostnames receive the cookie | Compare `Cookie` headers on GET vs. POST |
| `Path` | Which paths trigger sending the cookie | Does POST after proxy rewrite still match `Path`? |
| `Secure` | Cookie sent only over secure transport | Public HTTPS and TLS termination |
| `SameSite` | Restricts cookies in certain cross-site situations | Navigation, iframes, cross-site fetch |
| `HttpOnly` | JavaScript cannot read cookie directly | Does SPA use raw-cookie strategy or JSON GET? |
| `Max-Age`/`Expires` | Cookie may expire independently of server state | Compare issuance time vs. POST time |
| `fetch` `credentials` | Controls whether browser sends/receives credentials | `same-origin` vs. `include` per architecture |

**Same-origin and same-site are not identical.** Two subdomains can be same-site under certain cookie rules while remaining cross-origin for CORS. Browsers also enforce dedicated third-party cookie policies.

### Variants to Separate

1. **Stale raw token:** token from repository was cleared/rotated.
2. **Missing session cookie:** browser omits `JSESSIONID` or corresponding session cookie.
3. **Stale CSRF cookie retained:** raw `XSRF-TOKEN` was not refreshed after authentication.
4. **Duplicate cookie names on different Path/Domain:** JavaScript and backend may read different cookies if configuration is inconsistent.
5. **CSRF header stripped by proxy:** frontend sends it, upstream never receives it.

Do not widen `Domain` site-wide, disable `Secure`, or switch to `SameSite=None` just to make tests pass. Such changes must respect trust boundaries and undergo security review.

## 11. Servlet: Application Config with Login, Logout, and CSRF

Example Spring MVC application using form login/session:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SessionSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/csrf").permitAll()
            .requestMatchers("/login", "/css/**", "/js/**").permitAll()
            .requestMatchers("/profile/**").authenticated()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.logout(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This assumes a user store and `/profile` handler exist. If multiple `SecurityFilterChain` beans exist, verify which chain actually processes `GET /csrf`, `POST /login`, `POST /logout`, and `POST /profile`; another chain might use a different repository/handler.

**Do not disable CSRF application-wide** merely because the frontend forgot to fetch a new token after login. In session-cookie flows, CSRF is an essential defense for state-changing requests.

### Token Bootstrap Controller

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public ResponseEntity<Map<String, String>> csrf(
            HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute("_csrf");
        if (token == null) {
            throw new IllegalStateException(
                "No CSRF request attribute; check security chain"
            );
        }

        // Call getToken() to resolve deferred token when needed.
        Map<String, String> body = Map.of(
            "headerName", token.getHeaderName(),
            "parameterName", token.getParameterName(),
            "token", token.getToken()
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

This endpoint is for applications where the CSRF filter exposes the `_csrf` request attribute as configured. If `GET /csrf` lands in a chain with CSRF disabled, the attribute may be null; **never invent a random token inside the controller** to mask a chain misconfiguration.

Responses containing a user-context-bound token must avoid **shared caching**, never log the token, and never allow arbitrary external sites to read it via CORS.

### Why Can GET /csrf After Login Be Necessary?

After the login request finishes, the old token may be cleared. Calling `GET /csrf` within that same session **forces the backend to issue/read the current token**, avoiding accidental reliance on whether the login response or a static asset GET happened to materialize a new token.

### Demo Endpoint for Testing

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {
    record ProfileUpdate(String displayName) {}

    @PostMapping("/profile")
    ResponseEntity<Void> update(@RequestBody ProfileUpdate update) {
        // Lab purpose: observe request traversing security filters.
        return ResponseEntity.noContent().build();
    }
}
~~~

This fixture **performs no real data update**. Production applications must also validate inputs, verify resource ownership, and enforce service-layer data protection.

## 12. Thymeleaf Forms: Login Page Token Differs from Post-Login Token

A login page using POST form submission can receive its CSRF token from the request attribute:

~~~html
<form th:action="@{/login}" method="post">
  <input type="text" name="username" autocomplete="username">
  <input type="password" name="password" autocomplete="current-password">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log in</button>
</form>
~~~

Depending on Thymeleaf/Spring MVC integration, the form processor may **auto-insert the CSRF hidden input** for POST forms. If an input is already auto-inserted, avoid adding a duplicate with the same name. Inspect the **actual HTML response**, not just template source.

After logging in, the browser normally navigates to a new page. If that page contains a POST form, the token must come **from the post-login context**, never by reusing a hidden input previously stored in the DOM.

### Risk of Fragment Caching

A layout caching a whole fragment containing `_csrf.token` across users/sessions can cause user A to receive user B's token. This is both a functional bug and a security vulnerability; avoid shared caches for personalized content.

## 13. SPA: Clear Contract at Four Authentication Boundaries

SPAs typically keep a shared `csrfToken` state for AJAX requests. To prevent stale tokens, define **when that state can no longer be trusted**:

| Event | What Should the Frontend Do? |
|---|---|
| SPA startup | Fetch CSRF token from backend when state-changing requests are needed |
| Login succeeds | Discard old token, **await** fresh GET token before next request |
| Logout succeeds | Discard prior session's token; fetch anonymous-context token if continuing to use form/login |
| Session expired / re-authentication | Clear cached token; prompt user to re-authenticate and bootstrap token |
| Login in another tab | Propagate an authentication-change signal; do not share token secrets directly across tabs |
| API hostname/cookie path change | Load token for current API/session, checking CORS/cookie scope |

**Do not handle every 403 by calling `GET /csrf` and retrying POST forever.** A 403 may come from insufficient permissions, a WAF rule, CSRF, or business logic; POST actions may not be idempotent.

### Flow Before and After Login

~~~mermaid
flowchart LR
    A[Unauthenticated SPA] --> B[GET /csrf]
    B --> C[POST /login with token]
    C --> D{Login confirmed successful?}
    D -- No --> E[Show login error, do not send profile POST]
    D -- Yes --> F[Clear old csrfState]
    F --> G[GET /csrf in new session]
    G --> H[Current CSRF token]
    H --> I[POST /profile with cookie and token]
~~~

If the application uses a dedicated login token or SSO redirect instead of form login, adapt step C to the designed mechanism; **steps F–H still matter** whenever session-bound CSRF tokens can change.

## 14. SPA JavaScript: Avoiding Races Between Old and New Tokens

One way to manage frontend state without needing to know whether the token is raw or masked (relying only on backend-returned `headerName` and valid `token`):

~~~javascript
let csrfState = null;
let authEpoch = 0;

function invalidateCsrfState() {
  authEpoch += 1;
  csrfState = null;
}

async function refreshCsrf() {
  const requestEpoch = authEpoch;
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }
  const result = await response.json();
  if (!result.token || !result.headerName) {
    throw new Error("CSRF bootstrap response is incomplete");
  }

  // An older GET request may resolve after login/logout already finished.
  if (requestEpoch !== authEpoch) {
    throw new Error("Discarding CSRF token from previous auth state");
  }
  csrfState = { epoch: requestEpoch, value: result };
  return result;
}

async function csrfForUnsafeRequest() {
  if (csrfState?.epoch === authEpoch) {
    return csrfState.value;
  }
  return refreshCsrf();
}

async function afterLoginOrLogoutSucceeded() {
  invalidateCsrfState();
  // Wait until the server persists session/cookies and completes the auth transition.
  await refreshCsrf();
}

async function submitProfile(displayName) {
  const csrf = await csrfForUnsafeRequest();
  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error("Profile request failed: " + response.status);
  }
  return response;
}
~~~

This code demonstrates **the epoch principle**: a token GET started under an earlier authentication state must never overwrite a newer token if its response arrives late. It does not yet provide single-flight deduplication, retries, or login/logout API definitions: callers must invoke `afterLoginOrLogoutSucceeded()` **only after confirming the authentication transition succeeded**.

### Points to Adapt in Production

- You may share an in-flight Promise to avoid parallel `GET /csrf` calls, while still discarding results from an outdated epoch.
- Once logout finishes, `GET /csrf` only works if the endpoint permits anonymous access. Otherwise, invalidate local state only and bootstrap upon entering the login page per your design.
- This snippet uses `credentials: "same-origin"` for same-origin setups. Cross-origin requires proper CORS and cookie policies rather than switching blindly to `include`.
- If the app uses masked tokens from a JSON endpoint, send the exact received token; never decode or mix raw cookies with the endpoint response.
- With multiple tabs, each tab must invalidate its CSRF cache when auth state changes; avoid broadcasting token secrets across tabs.

## 15. Multiple Tabs and Asynchronous Requests: "Already Logged In" Is Not Enough

A hard-to-reproduce bug occurs with two concurrent requests:

~~~mermaid
sequenceDiagram
    participant T1 as Tab 1
    participant T2 as Tab 2
    participant S as Spring
    T1->>S: GET /csrf (token A)
    T2->>S: POST /logout (token A)
    S-->>T2: Logout succeeds, session/token A gone
    T1->>S: POST /profile (token A)
    S-->>T1: 403
    T1->>S: GET /csrf new context
    S-->>T1: Current token for new session
~~~

Because each tab has its own JavaScript memory while sharing the same cookie jar, Tab 1 can still hold an old token even after Tab 2 changes the session.

### Controlled Synchronization Signal

A browser mechanism such as `BroadcastChannel` can emit **secret-free events**:

~~~javascript
const authChannel = new BroadcastChannel("auth-lifecycle");

authChannel.addEventListener("message", event => {
  if (event.data?.type === "AUTH_CHANGED") {
    invalidateCsrfState();
    // This tab will bootstrap its own token when needed.
  }
});

function announceAuthenticationChanged() {
  authChannel.postMessage({ type: "AUTH_CHANGED" });
}
~~~

Invoke `announceAuthenticationChanged()` only after login/logout succeeds. Never transmit CSRF tokens or session cookies over the channel. `BroadcastChannel` follows browser origin and storage-partitioning policies and **does not guarantee sync across every tab/domain/browser**; you must still handle session expirations that occur without an event.

## 16. CookieCsrfTokenRepository: Why Does XSRF-TOKEN Disappear After Login?

An SPA reading raw tokens from a cookie might report:

~~~text
Before login:
  XSRF-TOKEN = R1
  POST /login with token R1 -> succeeds

After login:
  Browser sees XSRF-TOKEN cookie deleted
  or frontend still holds R1 in memory

POST /api/settings with header X-XSRF-TOKEN: R1
  -> 403 because R1 is no longer the valid expected token
~~~

If the CSRF authentication strategy clears the token via `CookieCsrfTokenRepository`, the response may send a `Set-Cookie` header deleting the cookie. **With deferred tokens, do not assume a new cookie will automatically be emitted in the login response itself.** The SPA may need to call a bootstrap endpoint or use a handler configured to materialize the token per your chosen design.

### Raw Cookie and Masked HTML Are Two Different Flows

| HTML Form | SPA Reading Cookie |
|---|---|
| May use XOR-masked `_csrf.token` | May use raw token in `XSRF-TOKEN` cookie |
| Submitted token sits in form parameter | Submitted token sits in `X-XSRF-TOKEN` header |
| Handler must accept and unmask when applicable | Handler must know how to read raw headers |
| After login, new form renders with a valid token | After login, cookie/token state must be refreshed |

If the server receives a raw token in a header while using a handler that always expects a masked value, POST can still return 403 **even when the token is not stale**. Separate two questions:

1. Was the token cleared after login/logout?
2. Is the token still the current raw value while the handler does not understand the submitted format?

Both causes can occur together and require separate tests.

## 17. Servlet: Handler for Raw-Cookie SPAs While Keeping Masking for Forms

For applications that genuinely need JavaScript to read `XSRF-TOKEN` and send the raw token in a header, you can structure it using:

- `XorCsrfTokenRequestAttributeHandler` to expose BREACH-masked tokens to HTML.
- `CsrfTokenRequestAttributeHandler` to resolve raw headers for the SPA.
- Proactively resolving deferred tokens when issuing the cookie, including on the next request after an authentication transition.

Example class:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(HttpServletRequest request,
                       HttpServletResponse response,
                       Supplier<CsrfToken> csrfToken) {
        xor.handle(request, response, csrfToken);

        // Ensure the repository actually resolves the deferred token.
        // This is an SPA trade-off, not mandatory on every GET.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request, CsrfToken csrfToken) {
        String header = request.getHeader(csrfToken.getHeaderName());
        return StringUtils.hasText(header)
            ? plain.resolveCsrfTokenValue(request, csrfToken)
            : xor.resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Configuration on the corresponding Servlet chain:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler())
);
~~~

**Deployment warnings:**

- This example targets Spring Security Servlet versions supporting these APIs; check your application's version and test thoroughly.
- `withHttpOnlyFalse()` makes the CSRF cookie readable from JavaScript. Use it only if the frontend requires it; never disable `HttpOnly` on the session cookie.
- If the frontend retrieves a **masked token via `GET /csrf`**, do not swap it for the raw cookie value within the same request.
- After login/logout, verify that a fresh cookie is issued and AJAX POSTs send the updated value.
- If both parameter and header are sent together, the handler above prefers a non-empty header; design the frontend to avoid sending two conflicting tokens.
- Keep CSRF validation on the server; never compare tokens in JavaScript and assume a request is safe.

A simpler alternative for some SPAs is having **`GET /csrf` return the token to the client** as in section 11, avoiding a JS-readable CSRF cookie altogether. Choose one strategy intentionally and avoid mixing pieces arbitrarily.

## 18. Reactive/WebFlux: Same Stale-State Problem, Different Stack and API

In Spring Security Reactive, the related components are:

| Servlet | Reactive/WebFlux |
|---|---|
| `CsrfFilter` | `CsrfWebFilter` |
| `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `HttpServletRequest` | `ServerWebExchange` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |

WebFlux may expose a `Mono<CsrfToken>` on the exchange; merely seeing a publisher does not prove the token was created/saved. The publisher must be subscribed to in order to resolve the deferred token.

**Important:** `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` mentioned in section 4 are **Servlet** mechanisms. Do not assume Reactive invokes those exact classes by default or shares an identical filter order. In WebFlux, verify CSRF/session/logout behavior in your actual Reactive version and configuration: whether the token clears on authentication/logout, whether the session invalidates, whether cookies are deleted, and whether the first post-transition request receives a fresh token.

### Example Reactive Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/login", "/csrf").permitAll()
            .pathMatchers("/profile/**").authenticated()
            .anyExchange().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

If the application has multiple `SecurityWebFilterChain` beans, ensure `GET /csrf` and `POST /profile` use compatible repositories/handlers; `permitAll()` in authorization **does not disable CSRF**.

## 19. Reactive GET /csrf: Resolving the Token Before the SPA Sends POST

Example WebFlux controller:

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfBootstrapController {

    @GetMapping("/csrf")
    public Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
        exchange.getResponse().getHeaders()
            .setCacheControl(CacheControl.noStore());

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());
        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF publisher unavailable; check security chain"
            ));
        }

        return tokenMono.map(csrfToken -> Map.of(
            "token", csrfToken.getToken(),
            "headerName", csrfToken.getHeaderName(),
            "parameterName", csrfToken.getParameterName()
        ));
    }
}
~~~

`Mono.map(...)` runs only when the response is subscribed. This allows the token to be loaded/initialized when truly needed; **never use `block()` to force token resolution during WebFlux request processing**.

### Cookie-Based CSRF in WebFlux

When designing a cookie-based SPA flow, WebFlux can use:

~~~java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse()
    )
);
~~~

Changing the repository alone **does not automatically solve stale tokens or raw/masked handling**. Test behavior after login/logout, inspect which requests emit cookies, verify how the Reactive CSRF request handler resolves client values, and confirm `WebSession` remains valid. Never copy Servlet's `CsrfTokenRequestHandler` into WebFlux.

### Differences in Sessions

WebFlux uses `WebSession`; when testing session expiry, clustering, or cookie scope, inspect Reactive session storage (and Spring Session Reactive if used). A test running on a mock exchange does not fully reproduce Reactor Netty or a production gateway.

## 20. SSO/OAuth2 Login: Pre-Redirect Tokens May No Longer Apply

An OAuth2 login flow:

~~~text
SPA at /login holds CSRF token A
  -> browser starts OAuth2 authorization redirect
  -> returns to /login/oauth2/code/...
  -> Spring handles authentication success, session/cookie changes
  -> SPA hydrates from old cache, still holding A
  -> POST /profile uses A -> 403 if A is no longer valid
~~~

**Do not confuse the application's CSRF token with the `state` parameter of an OAuth2 authorization flow.** `state` protects the link between authorization request and callback per OAuth2; it is not a token to place into `X-CSRF-TOKEN` on business POSTs.

With OpenID Connect, also do not confuse the ID token's `nonce` with a form CSRF token. These values have different purposes, storage, and lifecycles.

### How to Handle It

- Wait for the authentication callback to finish and session/cookies to persist before bootstrapping the CSRF token.
- When the SPA starts after the redirect, do not reuse token state saved from the pre-redirect page.
- If the frontend serves HTML/JS from a CDN, HTML CSP and the API CSRF endpoint carry distinct responsibilities.
- Check same-site/cross-site cookie policies for each redirect hop, especially under HTTPS and a reverse proxy.

For OAuth2 callback requests, **never arbitrarily attach form CSRF token requirements** without understanding how the framework handles callbacks; inspect the auth flow and security chain separately, then test both the callback and business POSTs.

## 21. Other Changes That Make Tokens Stale Without an Obvious Login

| Event | How Can the Token Become Stale? | Symptom |
|---|---|---|
| Session timeout | Server no longer holds expected token/session | Fails only after long idle period |
| Session concurrency control | A session is expired when logging in elsewhere | User unexpectedly sees login redirect or 403 |
| Security context change | Principal/authorization changes while frontend state does not refresh | Fails only on account/tenant switch |
| Session store eviction/TTL | Expected token disappears from backend | Cookie still exists, yet server finds no session |
| Deployment changes CSRF repository | New node uses a different mechanism | Fails only during rolling/canary deploys |
| Proxy alters route/host | Token GET and POST traverse different services/chains | Origin vs. public path behaves differently |
| Multi-tab logout | Tab 1 retains an old hidden token | Fails after actions taken in Tab 2 |
| Bfcache restores page | Old DOM restored without a new HTTP GET | Navigating back/forward then submitting fails |
| CDN caches HTML with token | Serves a token from another response/session | Failures appear randomly per cache hit |

In every case, locate **where the expected token changed or disappeared** before designing frontend refresh policies.

## 22. MockMvc: Filter Testing Alone Does Not Verify Post-Login Tokens

Quick test with `spring-security-test`:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());
~~~

This assumes `POST /profile` returns 204 and `ROLE_USER` has permission to call it. MockMvc has Spring Security attached, the CSRF filter applies, and the controller accepts the JSON.

**Weakness of this test:** `with(csrf())` injects a matching CSRF token directly into the test request. It does not perform `GET /csrf`, real login, session rotation, or stale-token reuse. Consequently, these tests can pass even when the production SPA retains stale tokens after login.

## 23. MockMvc: Measuring Token Lifecycle Across a Real Login

A solid integration test should exercise **the real authentication flow** and **the real session**. The following example assumes:

- The app uses Servlet, a session repository, and form login.
- Test user `alice` has test password `test-password` and role `USER`.
- `GET /csrf` returns JSON `token`, `headerName`, `parameterName`, and materializes the token.
- Successful login redirects to `/` per test configuration, and the CSRF authentication strategy clears the old token.
- `POST /profile` returns 204 when CSRF and auth are valid.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

ObjectMapper json = new ObjectMapper();

// 1. Anonymous GET materializes token A.
MvcResult anonymousBootstrap = mockMvc.perform(get("/csrf"))
    .andExpect(status().isOk())
    .andReturn();

JsonNode before = json.readTree(
    anonymousBootstrap.getResponse().getContentAsString()
);
String tokenBeforeLogin = before.path("token").asText();
String csrfParameterName = before.path("parameterName").asText();
MockHttpSession anonymousSession =
    (MockHttpSession) anonymousBootstrap.getRequest().getSession(false);
assertNotNull(anonymousSession);

// 2. REAL login via form-login filter using valid token A.
MvcResult login = mockMvc.perform(post("/login")
        .session(anonymousSession)
        .param("username", "alice")
        .param("password", "test-password")
        .param(csrfParameterName, tokenBeforeLogin))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/"))
    .andReturn();

// Retrieve active session after authentication/session fixation strategy.
MockHttpSession loggedInSession =
    (MockHttpSession) login.getRequest().getSession(false);
assertNotNull(loggedInSession);

// 3. Using token A in the post-login session: expect rejection
// when the CSRF authentication strategy invalidated token A.
mockMvc.perform(post("/profile")
        .session(loggedInSession)
        .header(before.path("headerName").asText(), tokenBeforeLogin)
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

// 4. Bootstrap the current token for the post-login session.
MvcResult freshBootstrap = mockMvc.perform(get("/csrf")
        .session(loggedInSession))
    .andExpect(status().isOk())
    .andReturn();

JsonNode fresh = json.readTree(
    freshBootstrap.getResponse().getContentAsString()
);

// 5. New token is accepted on the same session.
mockMvc.perform(post("/profile")
        .session(loggedInSession)
        .header(
            fresh.path("headerName").asText(),
            fresh.path("token").asText()
        )
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());
~~~

This snippet illustrates **code inside a test method** that already has `MockMvc mockMvc`; it is not a standalone compilable test class. Never put real passwords in test source. If the app redirects elsewhere after login, adjust `redirectedUrl("/")` to match your configuration.

### Why Is This Test Better Than Comparing Two Token Strings?

This test verifies **behavior**: the pre-login token used to be valid, was rejected after authentication, and the post-login bootstrapped token passed CSRF to reach the controller. Checking only `tokenBeforeLogin != tokenAfterLogin` is inconclusive because a masked representation can change even if the expected token remained the same.

**Note on session strategies:** a custom application might intentionally not clear the token after login. In that case, step 3 would not necessarily return 403 and tests should reflect your reviewed policy. If the post-login session differs and tokens are carried forward specially, inspect that mechanism rather than forcing a default assumption.

### Avoid Mistaking Failed Login for Successful Login

Observing HTTP 302 alone does not prove login succeeded: failed login can also redirect to `/login?error`. Confirm the exact redirect target or an authenticated resource. In the test, `redirectedUrl("/")` is specific to the example config, not a universal requirement for every system.

## 24. MockMvc: Logout and Tokens for the Anonymous Context

Logout is an **authentication state-transition event**, so it also requires a valid token and must invalidate frontend state on success.

Test flow:

~~~text
1. Log in using the real mechanism.
2. GET /csrf on the authenticated session -> token L.
3. POST /logout in the same session with token L -> logout succeeds.
4. Browser discards pre-logout session/token state.
5. GET /csrf in the new anonymous context -> token N.
6. POST to a public endpoint still protected by CSRF:
   - using token L -> rejected (if repository cleared it)
   - using token N -> passes CSRF filter.
~~~

**Do not rely on `POST /profile` after logout as your sole CSRF check**, because the request might be rejected **by authentication** even with a valid token. A fixture like `POST /csrf-lab/submit` with `permitAll()` authorization yet CSRF enabled isolates the CSRF layer.

A proper logout test must also verify that the session cookie is cleared, redirects/responses match expectations, `SecurityContext` is cleared, and protected routes are no longer accessible. CSRF token checks do not replace logout/session security testing.

## 25. MockMvc: A Fresh Token Means Different *Validity*, Not Just a Different String

Keep three parallel tests in mind:

| Test | What It Proves | What It Does Not Prove |
|---|---|---|
| Same session, two `GET /csrf` calls return different strings | Re-masking may be occurring | Does not prove CSRF token rotated |
| Same session, both masked values are accepted | Handler resolves exposed tokens properly | Does not prove logout cleared tokens |
| Pre-login token rejected after login; freshly bootstrapped token accepted | Token lifecycle matches the auth-transition test | Does not prove browser/proxy cookies work in production |

In applications using a cookie repo, tests must forward the `XSRF-TOKEN` cookie from GET to POST instead of relying only on `MockHttpSession`. To test both raw-cookie reading and masked forms, write **two separate cases** exercising the configured handler.

### Warning About Test Helpers

Injecting a mock user with `with(user(...))` is convenient for authorization tests, but it does not trigger **form-login authentication success**, session fixation strategies, or CSRF authentication strategies like a real login flow. Therefore, lifecycle tests must go through a real login request or an equivalent integration harness.

## 26. WebTestClient: Reactive CSRF Filter and Session Transitions

Quick tests in WebFlux:

~~~java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .post().uri("/profile")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post().uri("/profile")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isNoContent();
~~~

Assumes a WebFlux controller returning 204, `spring-security-test` configured, and CSRF enabled for POST. These helpers verify filter logic without performing real login/logout or testing browser sessions/cookies.

### Testing WebFlux Bootstrap

~~~java
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.emptyOrNullString;

webTestClient.get()
    .uri("/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches("Cache-Control", ".*no-store.*")
    .expectBody()
    .jsonPath("$.token").value(not(emptyOrNullString()))
    .jsonPath("$.headerName").exists();
~~~

In a Reactive app, to verify stale tokens **after login/logout**, bind WebTestClient to a **real HTTP server capable of managing cookies**, or use browser E2E tests. Perform:

1. GET token + preserve the `WebSession` cookie.
2. Submit real login with a valid token.
3. Confirm authentication succeeded.
4. Submit the old token in the post-login context and record the outcome.
5. GET a fresh token, submit POST, and confirm the controller runs.

**Do not assert that pre-login tokens are always rejected in every WebFlux configuration.** Invalidation behavior depends on your CSRF/session/authentication/logout setup. Measure actual behavior and compare against your application's security contract.

## 27. Browser E2E: Proving Stale Tokens on the Real HTTP Path

A Playwright test in a lab environment should use a **real browser cookie jar** rather than mocking headers:

~~~javascript
import { test, expect } from "@playwright/test";

test("stale token after login is rejected; fresh token works", async ({ page }) => {
  const base = "http://localhost:8080";

  // /login serves a Spring Security form working with the test user.
  await page.goto(base + "/login");

  async function getCsrf() {
    return page.evaluate(async () => {
      const response = await fetch("/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store"
      });
      if (!response.ok) throw new Error("CSRF bootstrap failed");
      return response.json();
    });
  }

  async function submit(token) {
    return page.evaluate(async csrf => {
      const response = await fetch("/csrf-lab/submit", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          [csrf.headerName]: csrf.token
        },
        body: JSON.stringify({ value: "demo" })
      });
      return response.status;
    }, token);
  }

  const before = await getCsrf();
  expect(await submit(before)).toBe(204);

  // Log in via real form. Requires fixture with valid test user/password.
  await page.locator('input[name="username"]').fill("alice");
  await page.locator('input[name="password"]').fill("test-password");
  await page.locator('button[type="submit"]').click();

  // Authenticated route provided by the lab; do not trust HTTP 302 alone.
  await expect.poll(() => page.evaluate(async () => {
    const r = await fetch("/csrf-lab/whoami", {
      credentials: "same-origin"
    });
    // fetch follows redirects automatically: do not mistake 200 on /login for auth success.
    return r.redirected ? 0 : r.status;
  })).toBe(200);

  // Tests Servlet default clearing CSRF token on authentication success.
  expect(await submit(before)).toBe(403);

  const after = await getCsrf();
  expect(await submit(after)).toBe(204);
});
~~~

### Required Fixtures for This Playwright Test

- `GET /csrf-lab/whoami` returns 200 **only when authenticated**, otherwise returning 401/302 as configured.
- `POST /csrf-lab/submit` is permitted by authorization while **keeping CSRF enabled**, and the controller returns 204 when valid.
- `GET /login` serves an HTML login form matching the selectors used; test user `alice` is configured.
- Authentication success in the lab config clears the old token as specified by the contract under test.
- All requests share the same origin and active cookie jar; `/csrf` responses must not be cached by a CDN.

If any fixture is missing or the flow uses SSO, adapt the test before running. Never treat this illustrative script as passing outside an application providing those exact routes.

### Why Not Compare Token Strings?

A browser test needs to answer: **after login, is a request with the old token still valid or rejected, and does a request with the new token work?** It does not need to assume pre- and post-login tokens differ in length or encoding. With masking, two differing strings are merely a presentation detail, not repository state.

## 28. Multi-Tab E2E and Back/Forward Cache Scenarios

Beyond single-tab flows, also test:

1. Open two pages in the **same browser context** so they share cookies/session.
2. Tab A gets the form and retains its hidden token.
3. Tab B logs out and then logs back in.
4. Tab A submits the old form: if the token was invalidated, it must be rejected.
5. Tab A refreshes the form/token and retries in the new authenticated context.

When the user clicks Back, the browser may restore the document from *back-forward cache* without issuing a fresh HTTP GET. The page looks newly opened, yet its hidden input still holds the old token. Do not confuse this with shared HTTP caching or a CSRF repository bug.

A solid UX strategy monitors the auth/session lifecycle and prompts the user to refresh the form after a session change, rather than automatically resubmitting sensitive data with an outdated token.

## 29. Distinguishing Stale Tokens from Cookie, CORS, CSP, and Authorization Errors

The exact same "Save" button in an SPA can receive 403 or a JavaScript error for many reasons **other than a stale token**:

| Symptom | Suspected Error Source | Evidence to Look For |
|---|---|---|
| POST has token, session, and `InvalidCsrfTokenException` | Stale token or raw/masked format mismatch | Repository, handler, login/logout timeline |
| POST lacks token while session is valid | Bootstrap never ran; frontend forgot header | DevTools Request Headers/Form Data |
| POST omits session cookie | `SameSite`/`Secure`/Domain/Path/`credentials` | DevTools request Cookies, session logs |
| OPTIONS preflight returns 403, POST never appears | CORS processor/gateway | Origin, requested method/headers, CORS config |
| Browser reports `Content Security Policy: connect-src` | HTML document's CSP | Console violation, CSP on HTML response |
| POST has valid CSRF yet returns 403 | Authorization/method security/business denial | `AccessDeniedHandler`, authorities, controller |
| 401 or 302 to `/login` | Authentication/session expired | Entry point, cookies, principal |
| 400 and `RequestRejectedException` | Servlet HTTP firewall | URI/method/header, `RequestRejectedHandler` |
| Proxy/WAF returns 403, no backend logs | Gateway/edge rule | Trace ID, edge response and access logs |
| POST hits wrong route/chain after redirect | Proxy rewrite or different `securityMatcher` | Selected chain, actual received path |
| Fails only after login; fresh `GET /csrf` fixes it | Token lifecycle/deferred regeneration | Reproduce login → stale POST → bootstrap → POST |
| Fails only on one node | Session store/affinity/canary config | Node ID, session state, repository version |

**Step 1 is always confirming whether the HTTP POST actually reached the CSRF filter.** If the browser blocked it due to CSP/CORS or a WAF blocked it before Spring, refreshing the token will not change the result.

### Do Not Confuse 401 with CSRF 403

In Servlet, `CsrfFilter` can reject an unsafe request before the authentication entry point responds in the way the UI expects. Thus, a POST from a logged-out user can return 403 due to a missing token while a GET to the same route returns a 302 login redirect. Never use a lone status code to conclude the user is still authenticated or authorization succeeded.

## 30. Browser DevTools: Timeline Table to Catch Stale Tokens

When errors appear only after a state transition, inspect **the entire sequence**, not just the final request.

| Order | Request/Response | Evidence to Keep |
|---|---|---|
| T1 | `GET /login` or `GET /csrf` before login | Route, cookie scope, whether token was exposed |
| T2 | `POST /login` | Valid token present, authentication success/failure |
| T3 | Redirect/auth callback | New session cookie, `Location`, status, timestamp |
| T4 | `GET /csrf` after login (if any) | JSON response, `Cache-Control`, token state |
| T5 | First `POST /profile` | Active cookie, CSRF header/parameter, trace ID |
| T6 | Logout or session timeout | When token/session was cleared |
| T7 | Login/token GET after logout | Token for the new anonymous context |

In the **Network** tab, enable `Preserve log` across redirects and inspect **Response Headers** of requests that set cookies, not only Request Headers of the failing request.

### What to Record vs. Never Record

Record: method, sanitized path, HTTP status, request ID, token repository type, session cookie presence, header name, authentication event, and CSRF exception category.

Never record verbatim: session cookies, `Authorization` headers, Bearer/JWTs, raw/masked CSRF tokens, passwords, sensitive form payloads, or queries containing tokens.

**An HTTP 302 after login does not prove login succeeded** if it redirects to an error page. Verify an authenticated principal/resource or a known post-login target.

## 31. Servlet and Reactive Logs: Finding Where Tokens Clear Without Printing Tokens

When diagnosing in dev/staging:

~~~properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.session=DEBUG
logging.level.org.springframework.security.web.server.csrf=DEBUG
~~~

For short windows, you can enable TRACE on the component under investigation if environment/log policies allow. Never leave TRACE enabled across all HTTP traffic long-term in production, especially when tokens/cookies are involved.

### Questions Logs Should Answer

1. **When** did authentication success or logout success occur?
2. Which security chain actually handled token GET, POST login, POST logout, and POST profile?
3. Is the active CSRF repository **session**, **cookie**, or **custom**?
4. After the transition, was the expected token cleared/absent? Log boolean status flags only.
5. Did the POST carry a submitted token, and were the header/parameter names right?
6. Which filter/handler rejected? Was there `MissingCsrfTokenException`, `InvalidCsrfTokenException`, or another error?
7. Was session state restored on the right node/cluster?

**Exceptions do not always share identical names across Servlet, WebFlux, or versions.** A 403 can come from authentication/authorization or a custom handler. Logs must include correlation IDs and classify the *cause* rather than guessing from the word "Forbidden".

## 32. Proxies, CDNs, and Multiple Nodes: Session Transitions Without Synchronized State

After login, one backend node may clear the CSRF token, yet the next request lands on a node holding an older session or an incompatible cache. Scenarios to test:

### 32.1. Token GET from Node A, POST via Node B

~~~text
GET /csrf:
  node A -> expected token in session store A

POST /login:
  node A -> authentication succeeds, session/token transition

POST /profile:
  node B -> fails to restore matching session/CSRF token
  => mismatch or missing authentication
~~~

Inspect session persistence, Spring Session if used, cookie scope, affinity, and configuration parity across nodes. **Do not use stickiness as an excuse to skip failover testing**, and do not pin tokens arbitrarily to one node.

### 32.2. HTML Containing Tokens Served from Shared Cache

~~~text
User A: GET /profile -> HTML with token for context A
CDN caches HTML
User B: GET /profile -> receives A's cached HTML
User B: POST /profile with token A, session B cookie
=> CSRF rejects; also risks leaking A's data
~~~

Personalized HTML and token bootstrap endpoints require a cache policy such as:

~~~http
Cache-Control: no-store
~~~

Along with edge rules preventing storage/sharing of responses carrying secrets. Do not simply read `Cache-Control` and assume the CDN obeys it; verify cache hit/miss and headers/body along the public path.

### 32.3. Back-Forward Cache Is Not a Shared HTTP Cache

After logout/re-login, the browser may return to an older form via **bfcache** without making a fresh HTTP GET. The form token in the DOM still belongs to the previous session. The solution is tracking the authentication lifecycle, reloading the form/token when needed, and ensuring the server continues rejecting stale tokens. **Do not disable CSRF just to support the Back button.**

### 32.4. Reverse Proxy Causing Session Cookie Delivery Failures

At the origin, the app runs at `http://service:8080`, while public traffic uses `https://app.example.com`. If cookie `Secure`/`Domain`/`Path` or forwarded headers are misconfigured relative to trusted proxies, the browser may omit the session cookie on POST. The previously retrieved CSRF token then lacks the matching expected context on the server.

Accept forwarded headers only from trusted proxies. Never widen cookie `Domain` or disable `Secure` carelessly to patch a 403.

## 33. Safety Boundaries: Avoiding "Fixes" That Break Protection

| Wrong Fix | Risk | Right Approach |
|---|---|---|
| Disabling `http.csrf(...)` because post-login POST returns 403 | Eliminates CSRF defense for cookie-authenticated workflows | Bootstrap a fresh token after auth transitions |
| Disabling session fixation protection | Increases session fixation risk | Keep session protection; fix token lifecycle |
| Accepting old tokens forever | Weakens isolation between authentication contexts | Respect invalidation; refresh tokens |
| Hard-coding a global CSRF token in frontend | Token unbound to context; predictable/reusable | Let the repository generate/store proper tokens |
| Comparing `rawCookie == maskedForm` directly | Both representations intentionally differ | Use a handler matching the format |
| Turning every 403 into "token expired" | Hides authorization/CORS/WAF issues | Controlled backend classification/logging |
| Auto-retrying POST immediately on 403 | Can repeat non-idempotent operations | Re-auth/refresh and ask user confirmation |
| Using GET to mutate data instead of POST | GET can be triggered via prefetching or cross-site requests | Use unsafe methods with CSRF protection |
| Using `Access-Control-Allow-Origin: *` for credentialed requests | Breaks CORS security model | Explicit allowed origins/methods/headers |
| Allowing every origin to read `GET /csrf` | Exposes secret in browser-credentialed models | Restrictive SOP/CORS, proper auth context |
| Logging full CSRF tokens or session IDs | Leaks sensitive secrets | Log booleans and trace IDs |
| Shared caching on responses containing tokens | Wrong-session tokens, data leakage risk | `no-store` + edge configuration |
| Setting `HttpOnly=false` on all cookies | Exposes sensitive session cookies to JavaScript | Consider JS-readable CSRF cookie only when needed |
| Skipping CORS/HTTP firewall/HSTS when CSRF tests fail | Weakens unrelated defenses | Fix the exact evidence-proven layer |

## 34. Comprehensive Practice Lab

**Context:** Build a Spring Boot demo app with cookie-session login, a profile edit form, a CSRF bootstrap endpoint for an SPA, logout, and an admin page. Failures appear only when users log in/out, open multiple tabs, or switch nodes.

### Tasks

1. **Servlet baseline:** configure `SecurityFilterChain` with form login, logout, CSRF enabled, and `GET /csrf`.
2. Call token GET in anonymous session A; use token A to POST a real login. Confirm authentication success via a protected route.
3. Without bootstrapping a new token, attempt `POST /profile` with token A. Record the exception and status under default invalidation behavior.
4. Call `GET /csrf` after login and retry POST with the fresh token; verify the request passes the CSRF filter without disabling CSRF.
5. Repeat with logout: use the active token for POST logout, then fetch a token for the new anonymous session and test a form.
6. With MockMvc, write three tests: request missing token, stale pre-login token, and valid post-login token.
7. For a Thymeleaf form, compare hidden tokens across two GETs in the **same session**; explain why strings can differ due to XOR masking.
8. Switch to `CookieCsrfTokenRepository` in the lab environment: check whether the cookie is cleared after login, which GET re-issues it, and how the SPA reads the raw token.
9. Using a mock SPA form or JavaScript illustrating `authEpoch`, reproduce an older bootstrap request resolving after login and verify it does not overwrite the new token.
10. Use two tabs in the same browser context: Tab B logs out/back in while Tab A submits the old form; verify the stale token is rejected.
11. Use Playwright for real browser testing, observing cookies, redirects, and request headers; **never print secrets into test reports**.
12. Create a **Reactive/WebFlux** version using `CsrfWebFilter` and `Mono<CsrfToken>`. Measure actual post-login/logout behavior instead of assuming Servlet mechanics apply verbatim.
13. Run behind a reverse proxy, test cache hit/miss and mismatched cookie `Path`/`Secure`; distinguish session failures from stale-token failures.
14. Write a report covering: login/logout timestamps, repository/handler, cookie/session continuity, old/new tokens, CSRF exception, response status, and regression tests.

### Self-Assessment Questions

1. Why might a CSRF token that worked on POST login fail on the very next POST?
2. What roles do `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` play in Servlet?
3. Does a changed session ID after login automatically prove the expected CSRF token was cleared?
4. Why must you not disable session fixation protection to fix a CSRF 403?
5. What distinguishes `CookieCsrfTokenRepository` from `HttpSessionCsrfTokenRepository` when the session cookie changes?
6. Why can `_csrf` values across two renders differ while the token remains valid?
7. What evidence is stronger than comparing two token strings before and after login?
8. Why might a deferred token not be immediately present in a successful login response?
9. After logout, how should an SPA handle its cached token?
10. When two tabs share cookies without sharing JavaScript state, what error can arise?
11. Should `BroadcastChannel` transmit raw CSRF tokens between tabs? Why or why not?
12. Why does a passing `with(csrf())` test not prove stale post-login tokens are handled?
13. When testing form login with MockMvc, why must you verify actual login success rather than just HTTP 302?
14. In Reactive, why must you not assume Servlet's `CsrfAuthenticationStrategy` is automatically invoked?
15. Is an SSO/OAuth2 `state` parameter the same as the CSRF token used in `POST /profile`?
16. If the browser never sends POST due to CORS preflight, can you conclude the CSRF token was stale?
17. If POST carries both token and cookie yet produces no app logs, which layer should you inspect?
18. How do HTTP caching and bfcache differently cause forms to submit outdated tokens?
19. When multiple nodes run different versions, what evidence should you gather to diagnose token failures?
20. Why should you never automatically retry a payment POST merely because it returned 403?

## 35. Key Takeaways

**A stale CSRF token after login, logout, or session change is a context-lifecycle bug, not merely a missing header.** In Spring Security Servlet, authentication/logout can clear the expected token; session fixation protection can also rotate the session ID, though **ID rotation and CSRF invalidation are two distinct events**. With deferred tokens, after clearing the old token, a new token may not be created immediately unless a view, controller, or endpoint requests it.

The standard solution is **valid login/logout → confirm transition → discard old frontend token → bootstrap token in current context → only then send unsafe requests**. Never treat changing hidden tokens caused by XOR BREACH masking as proof that the token rotated. Test *validity* with real requests and the same cookies/session rather than comparing strings.

In **Servlet**, inspect `CsrfFilter`, `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and authentication/logout strategies; in **Reactive/WebFlux**, use `CsrfWebFilter`, `ServerCsrfTokenRepository`, `WebSession`, and `Mono<CsrfToken>`. Combine MockMvc/WebTestClient with browser E2E tests to separate CSRF from CORS, CSP, authorization, the HTTP firewall, proxy/cache issues, and session clustering. The goal of `SPRING_SECURITY_HTTP_PROTECTION` is fixing stale tokens while preserving **CSRF, CORS, HSTS, security headers, CSP, and session protection**.
