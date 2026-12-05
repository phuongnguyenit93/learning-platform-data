# Reproducing an Expired Session and Fetching a Fresh CSRF Token

## Practice Objectives

In a Spring Security web application, a user may open an edit page, leave the browser idle long enough for the **HTTP session to expire**, and then return and click Save. The UI still holds the old form and previously fetched CSRF token, while the server no longer recognizes the original login session. The state-changing request may receive `403 Forbidden` due to an invalid CSRF token, `401 Unauthorized` due to missing authentication, or a redirect to the login page depending on configuration and filter ordering.

This **Integrated Practice** lesson falls under `SPRING_SECURITY_HTTP_PROTECTION`, connecting session protection, CSRF, HTTP status codes, cookies, HTTPS, browsers, and Spring Security testing. You will reproduce an expired session accurately, fetch a **fresh CSRF token**, re-authenticate when necessary, and verify the business request executes only once after explicit user confirmation.

By the end of the lesson, learners will be able to:

- Explain why **session expiration** and **CSRF token invalidation** are related yet distinct events.
- Implement a CSRF token endpoint aligned with sessions and Spring Security's deferred token mechanism.
- Design client error handling for `401`/`403` that distinguishes re-authentication from token refresh, avoiding loops and unsafe automatic retries.
- Reproduce the failure in `MockMvc` and a real browser against a cookie/session store, observing HTTP responses, tokens, and side effects.
- Identify similarities and differences between **Servlet/MVC** and **WebFlux/Reactive**, as well as limits of cookie-based CSRF for SPAs.

The main examples use **Spring Boot 3.x / Spring Security 6.x**, Java 17+, Spring MVC/Servlet, and form login with `JSESSIONID` cookies. The concepts carry over to newer Spring Security releases after checking version-specific APIs; Reactive is covered separately near the end.

## 1. Analyzing the Phenomenon Before Configuring

Consider an application with three endpoints:

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/csrf` | `GET` | Returns header name and CSRF token for the **current HTTP session** |
| `/api/session` | `GET` | Verifies whether the user is currently logged in |
| `/api/actions` | `POST` | Performs a state-changing action requiring authentication and valid CSRF |

Normal flow:

1. The user opens the app over HTTPS and signs in via `POST /login` with the form's CSRF token.
2. The browser stores the session cookie; the app calls `GET /api/csrf` and receives a token for state-changing requests.
3. The browser sends `POST /api/actions` with cookie and CSRF token; the server authenticates, checks CSRF and permissions, and runs the action.
4. The user goes idle or an admin revokes the session; the old session is no longer valid on the server.
5. The browser still holds the page, possibly along with the stale cookie and old token. The next `POST` **must be blocked**.
6. The frontend checks login status, guides the user to re-authenticate, fetches a new CSRF token, and proceeds only upon user confirmation.

### 1.1 Two States That Are Not Synonyms

| State | What the Browser Observes | Meaning on the Server | Proper Handling |
| --- | --- | --- | --- |
| Valid session, matching CSRF token | `POST` succeeds if authorized | Auth, CSRF, and permissions all pass | Proceed |
| Valid session, missing/wrong token | `POST` typically returns `403` | CSRF policy blocks before business logic | Inspect token, optionally refresh token; do not assume logout |
| Expired session, client sends stale token | `403`/`401`/redirect per config | Server dropped old session; CSRF may fail before auth | Check session; prompt re-login if needed |
| New session, user not logged in | Can fetch token from an anonymous-permitted endpoint | Has CSRF token but **no authenticated identity** | Sign in before invoking business actions |
| After successful login or logout | Prior CSRF token may be cleared/rotated | Spring Security may clear old tokens to prevent fixation | Fetch fresh token from the current session |
| Logged-in user lacking permissions | May return `403` | Authorization denies even with valid CSRF | Inform user of missing permissions; never "fix" by swapping tokens |

CSRF defends browsers when **credentials are attached automatically**, notably session cookies. Bearer tokens explicitly placed by JavaScript into `Authorization` behave differently from cookies; CSRF policies must match how clients actually authenticate. In this lesson, **keep CSRF enabled** for session-backed form login.

### 1.2 Processing Order Produces Different 401/403 Outcomes

```mermaid
flowchart TD
    A[Stale tab sends POST with saved cookie and token] --> B{Does CSRF filter match token?}
    B -- No --> C[Usually returns 403 and stops processing]
    B -- Yes --> D{Session/principal still authenticated?}
    D -- No --> E[401 or login redirect per entry point]
    D -- Yes --> F{Has business permission?}
    F -- No --> G[403 due to authorization]
    F -- Yes --> H[Execute action exactly once]
    C --> I[Client checks session via protected GET]
    E --> I
    I --> J{Still logged in?}
    J -- No --> K[Prompt user to re-authenticate]
    J -- Yes --> L[Check/refresh CSRF token as needed]
    K --> M[After login fetch fresh token and ask user to proceed]
    L --> M
```

This is an explanatory model. In practice, a request can be stopped earlier by another filter or proxy before reaching controllers. **Never rely on `403` alone to conclude the session expired**: 403 can also come from a wrong CSRF token, missing authorization, or another rule.

With default form login, unauthenticated API calls typically redirect to `/login`. For frontends using `fetch` expecting JSON, a redirect to login HTML causes confusing JSON parse errors. The practice below configures `401` for unauthenticated `/api/**` calls while keeping regular UI redirects for login pages.

## 2. Trust Model and Infrastructure Prerequisites

```mermaid
sequenceDiagram
    participant U as Browser
    participant P as HTTPS proxy
    participant S as Spring Security
    participant R as Session store
    participant B as Business logic

    U->>P: GET /api/csrf + session cookie
    P->>S: Forward trusted request
    S->>R: Read/generate CSRF token bound to session
    S-->>U: 200 {headerName, token} + cookie if needed
    U->>P: POST /api/actions + cookie + CSRF token
    P->>S: Forward request
    S->>R: Validate token and session
    S->>B: Call only after passing defenses
    B-->>U: 204 No Content
    Note over R: Old session expired/invalidated
    U->>P: POST with stale cookie/token
    P->>S: Forward request
    S-->>U: 403 or 401/redirect; business logic does not run
    U->>P: GET /api/session
    P->>S: Check current authentication
    S-->>U: 401 if not logged in
    U->>S: Re-authenticate via valid flow
    U->>S: GET /api/csrf after login
    S-->>U: CSRF token for current session
    U->>S: Re-submit action only if user confirms
```

Preparing the test environment:

- Use **HTTPS**, a valid certificate, and proper cookie policies. When TLS terminates at a reverse proxy, configure forwarded headers and trust only controlled proxies.
- Keep cookies on the same origin so token, login, and action requests share **the same session**. Never put `JSESSIONID` or CSRF tokens into URLs, logs, or public docs.
- Maintain two test accounts (or one account plus a revoked session), with test data capable of counting side effects (DB/audit/event records).
- Have a deterministic way to terminate sessions in an **isolated test environment**, such as server-side test-fixture invalidation or direct mutation in a test session store. Never ship an unprotected "expire session" endpoint to production.
- If using Spring Session with Redis/JDBC, run integration tests against that store; `MockHttpSession` represents only the Servlet test layer.

Never treat the browser still holding a cookie as proof of being logged in. Browsers continue sending cookies even after the server expires the session.

## 3. Endpoint Issuing the Current Session's CSRF Token

### 3.1 Why Is an Active Endpoint Needed?

Spring Security 6 uses **deferred CSRF tokens**: tokens are loaded or generated lazily on demand, avoiding unnecessary sessions on static GETs. When the backend must supply a CSRF token to JavaScript, the frontend needs **an endpoint that forces token creation/loading** and returns the header name and token.

Controller example:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record CsrfResponse(String headerName, String parameterName, String token) {}

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfResponse> getCsrf(CsrfToken csrf) {
        // getToken() forces the deferred token to materialize.
        CsrfResponse body = new CsrfResponse(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken());

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: JSESSIONID=<opaque-value>; Secure; HttpOnly; SameSite=Lax

{
  "headerName": "X-CSRF-TOKEN",
  "parameterName": "_csrf",
  "token": "<opaque-csrf-value>"
}
```

`Set-Cookie` may be omitted if the browser already holds a valid session and the server does not need to reissue the cookie. Cookie policies and token names vary by environment. Never hardcode header names globally; let the client read `headerName` from the endpoint response.

With the **default `HttpSessionCsrfTokenRepository`**, tokens belong to the session. In Spring Security 6, default **XOR/masking** mitigates BREACH when tokens appear in responses; the exposed token string may change across requests even while **the underlying session CSRF token remains unchanged**. Therefore, checking "new token differs from old token string" **does not prove the session expired or the server token was rotated**. Verify via the session store, request outcomes, and zero-side-effect assertions.

### 3.2 SecurityFilterChain for the Servlet Demo

Example using form login with sessions. `GET /api/csrf` is permitted anonymously because unauthenticated users also need tokens to start certain flows (such as form login). `GET /api/session` and `POST /api/actions` require authentication.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

@Configuration
class SessionCsrfSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().authenticated())
            // Unauthenticated API calls return 401 so JS never parses login HTML by mistake.
            .exceptionHandling(ex -> ex
                .defaultAuthenticationEntryPointFor(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED),
                    new AntPathRequestMatcher("/api/**")))
            .formLogin(form -> form.permitAll())
            .logout(logout -> logout.permitAll());
            // Keep default CSRF enabled; do not call csrf.disable().

        return http.build();
    }
}
```

This policy covers only the practice baseline: production apps must add role/object permissions for `/api/actions`, session timeouts, error handling, HTTP security headers, and HTTPS. With multiple `SecurityFilterChain` beans, ensure the right chain matches these endpoints. `AntPathRequestMatcher` fits Spring Security 6.x here; check replacement matchers when upgrading to newer API versions.

**Note on allowing anonymous `/api/csrf`:** obtaining a CSRF token **does not equate to being logged in**. The endpoint returns only the token—never credentials or other secrets—and must be served over HTTPS with `no-store` and strict same-origin/CORS policies. Never combine `Access-Control-Allow-Origin: *` with credentials. For APIs restricting token retrieval to logged-in users only, recovery flows must start from the login page or another anonymous-capable route rather than assuming expired clients can always call `/api/csrf`.

### 3.3 Endpoints Confirming Session Status and Actions

To let JavaScript check whether re-login is needed, expose an **authentication-protected** endpoint returning `200` when the session is active and `401` when expired:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

record SessionStatus(boolean authenticated) {}

interface ActionService {
    void executeAs(String username);
}

@RestController
class SessionActionController {
    private final ActionService actions;

    SessionActionController(ActionService actions) {
        this.actions = actions;
    }

    @GetMapping("/api/session")
    SessionStatus currentSession(Authentication authentication) {
        return new SessionStatus(true);
    }

    @PostMapping("/api/actions")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void perform(Authentication authentication) {
        // Demo: service must enforce user business permissions if objects are involved.
        actions.executeAs(authentication.getName());
    }
}
```

`/api/session` may return minimal UI display metadata, without exposing cookies, session IDs, or CSRF tokens. With logout/SSO, expiration behavior also depends on the identity provider; a silent re-auth call to an IdP could issue a new session silently, so tests must observe exactly when login happens.

## 4. Reproducing an Expired Session in Practice

### 4.1 Positive Control: Valid Token and Session

Over HTTPS:

1. Visit `/login`, enter test credentials, submit the rendered login form with its CSRF token, and sign in.
2. Call `GET /api/session` and confirm `200 OK`.
3. Call `GET /api/csrf` using the **same cookie jar**, capturing `headerName` and `token`.
4. Call `POST /api/actions` with the active session `Cookie` and matching CSRF header; confirm `204 No Content`.
5. Verify the service/DB/audit recorded **exactly one** business action.

Example request/response pair:

```text
GET /api/csrf
Cookie: JSESSIONID=<session-a>
   -> 200 { "headerName": "X-CSRF-TOKEN", "token": "<token-a>" }

POST /api/actions
Cookie: JSESSIONID=<session-a>
X-CSRF-TOKEN: <token-a>
   -> 204 (records 1 action)
```

This is illustrative. Automated tests should extract tokens and cookies **from live responses**, never hardcoding tokens or pasting real cookies into logs.

### 4.2 Expiring the Session in a Controlled Way

Two sound approaches:

**Method A — Test fixture or session store (recommended for deterministic tests):** after establishing session `A`, use a server-side test harness to invalidate session `A` directly. The client then **retains cookie and token A** and re-submits. This simulates "browser unaware the server dropped the session" without waiting on wall clocks.

**Method B — Short timeout in an isolated test environment:** example config:

```properties
# Use only in isolated test/staging configurations.
server.servlet.session.timeout=1m

# Production cookies must still carry Secure, HttpOnly, and SameSite.
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
```

Container/session-store timeouts vary in sweep granularity and renewal rules. Polling requests touching the session can extend its lifetime, so avoid writing CI tests that "sleep 60 seconds and hope it expired." Method A is far more reliable in CI.

When a session expires server-side, the client's `JSESSIONID` cookie may **still remain**. Inspect the server session store rather than checking whether the cookie disappeared.

### 4.3 Retrying POST with the Old Token

Keep token A and session cookie A and re-send `POST /api/actions`. The expected outcome is **the request does not execute**. Typically:

- `CsrfFilter` finds no stored token for the vanished session, generates/loads another token, and returns `403` for token A.
- If the request carried a token matching a fresh session while the user is unauthenticated, the API entry point returns `401`.
- Other form-login configs may redirect to `/login`. Reverse proxies or custom error handlers may emit different statuses.

**Proof required:** zero new records/actions and zero duplicate outbound events, emails, or charges. A status code alone **is not enough** if business logic ran before a filter or on an error path.

### 4.4 Fetching a New Token and Checking Authentication

Call `GET /api/csrf` after session A becomes invalid. Because the demo permits anonymous access and calls `getToken()`, Spring Security may issue a new token bound to **session B**, and the browser may receive a new cookie. Next:

- Call `GET /api/session`: receiving `401` proves **the user is still not logged in**. Never infer authentication from having received token B.
- Call `POST /api/actions` with token B while **unauthenticated**: CSRF may pass, yet authentication must reject it (e.g., `401` per config).
- Log in again through the valid flow; post-login, **fetch a fresh CSRF token** before sending `POST`. Spring Security clears pre-auth tokens on authentication success to prevent token fixation.
- Re-submit the business action only after the user confirms, backed by duplicate-prevention controls.

```text
Session A expires
POST /api/actions (token A, cookie A)
   -> 403 or unauthenticated policy response; zero side effects

GET /api/csrf
   -> 200 { token B } (may initialize session B, still anonymous)

GET /api/session
   -> 401 (not logged in)

Re-login using session B and valid login-form CSRF
GET /api/csrf
   -> 200 { token C } (post-login token)

GET /api/session
   -> 200 (authenticated)

User confirms proceeding
POST /api/actions (token C, authenticated session cookie)
   -> 204; one new action permitted
```

Labels A/B/C denote **lifecycle stages**, not a guarantee that character-by-character strings always differ. Under XOR token masking, client-visible values may differ on every fetch even within the same session.

## 5. Client: Controlled Error Handling

The frontend must not blindly auto-retry every `POST` after receiving `403`. A 403 can mean missing authorization, CSRF mismatch, or another policy; blind retries can cause duplicate mutations if the original response was lost after server execution.

Same-origin JavaScript example assuming `/api/session` returns `401` when unauthenticated per Section 3:

```javascript
async function getCsrfToken() {
  const response = await fetch("/api/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });
  if (!response.ok) {
    throw new Error("Unable to fetch CSRF token");
  }

  const info = await response.json();
  if (!info.headerName || !info.token) {
    throw new Error("CSRF response missing fields");
  }
  return info;
}

async function isAuthenticated() {
  const response = await fetch("/api/session", {
    credentials: "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });
  if (response.status === 401) return false;
  if (response.ok) return true;
  throw new Error("Unable to determine authentication status");
}

async function submitActionOnce() {
  // Fetch token right before the action; do not persist long-term in localStorage.
  const csrf = await getCsrfToken();
  const response = await fetch("/api/actions", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      [csrf.headerName]: csrf.token
    }
  });

  if (response.status === 204) {
    return { outcome: "success" };
  }

  if (response.status === 401 || response.status === 403) {
    const authenticated = await isAuthenticated();
    if (!authenticated) {
      return {
        outcome: "sign-in-required",
        message: "Your session has expired. Please sign in again."
      };
    }

    // Still logged in, yet the request was rejected:
    // Could be CSRF, missing permission, or another policy error.
    // Fetch a fresh token for the user's next explicit attempt.
    await getCsrfToken();
    return {
      outcome: "review-required",
      message: "Request rejected. Please review and try again."
    };
  }

  throw new Error("Action failed: HTTP " + response.status);
}
```

This snippet intentionally **does not re-send `POST` automatically**. The UI keeps non-secret form data in page memory, guides the user through sign-in, and asks for explicit confirmation before re-submitting. For mutations creating records or payments, enforce **idempotency keys** and server-side deduplication because network drops can happen **after the server already executed the action**.

Implementation notes:

- `fetch` follows redirects by default. If an API redirects to login HTML returning `200`, JSON parsing breaks silently. Configure APIs to return `401` cleanly or detect unexpected redirects reliably.
- Never spin in a token-refresh loop on `403`. A fresh token cannot fix missing permissions or an unauthenticated session.
- If multiple tabs hit expiry simultaneously, coordinate **a single** transition to login/refresh rather than firing bursts of requests. After logout in Tab A, Tab B must treat its old token as invalid.
- Never write CSRF tokens, session cookies, or passwords to console logs, analytics, URLs, or `localStorage`. CSRF tokens must stay within the trusted origin; they are **not access tokens**.
- If a state-changing request succeeds server-side before the browser loses connectivity, never assume it did not run. Check business state before letting the user re-submit.

## 6. MockMvc Integration Test: Replacing Sessions and Confirming Old Tokens Fail

`MockMvc` is well suited to testing **the relationship between CSRF tokens and sessions** in `SecurityFilterChain`. The test below assumes the security config, `/api/csrf`, and `/api/actions` from Section 3 plus `spring-security-test`.

Key detail: `spring-security-test`'s `csrf()` helper generates a **valid token for the simulated request**. That works for happy-path endpoint tests, but using it in an "expired token" test fails to replay a real stale token. For the negative case, **fetch a real token from the endpoint**, replace the server session with a new one, and intentionally replay the stale token.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SessionCsrfExpiryIT {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    record Token(String headerName, String token) {}

    private Token tokenFrom(MockHttpSession session) throws Exception {
        String body = mvc.perform(get("/api/csrf")
                    .session(session).secure(true))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();

        JsonNode value = json.readTree(body);
        return new Token(
                value.get("headerName").asText(),
                value.get("token").asText());
    }

    @Test
    void staleCsrfTokenMustFailAfterSessionReplacement() throws Exception {
        MockHttpSession firstSession = new MockHttpSession();
        Token old = tokenFrom(firstSession);

        // Control check: token was issued for session A.
        assertThat(old.token()).isNotBlank();

        // Simulate server dropping session A and client holding session B.
        firstSession.invalidate();
        MockHttpSession replacement = new MockHttpSession();

        mvc.perform(post("/api/actions")
                    .session(replacement)
                    .secure(true)
                    // Provide a mock principal solely to isolate CSRF checking.
                    .with(user("alice"))
                    .header(old.headerName(), old.token()))
                .andExpect(status().isForbidden());

        Token fresh = tokenFrom(replacement);

        mvc.perform(post("/api/actions")
                    .session(replacement)
                    .secure(true)
                    .with(user("alice"))
                    .header(fresh.headerName(), fresh.token()))
                .andExpect(status().isNoContent());
    }
}
```

**Test limitation:** `with(user("alice"))` injects a mock principal per request, so this verifies only CSRF token validity across sessions. It **does not prove** a browser actually re-authenticated after HTTP session expiration. Never rely solely on this test to claim the full login flow is secure.

To strengthen the test, back `ActionService` with an observable fixture (spy or test repository) and assert **the stale-token call never invoked the service**, whereas the valid call invoked it once. Avoid asserting only `403` when proving zero side effects.

Add tests confirming anonymous `GET /api/session` returns `401` per config while authenticated requests return `200`. For login/logout CSRF, run dedicated tests proving tokens are re-fetched after authentication/logout strategies invalidate older tokens.

## 7. End-to-End Against a Real Browser and Session Store

MockMvc does not simulate cookie jars, TLS, redirects, caches, or Redis/JDBC store timing. Therefore run an integration test with a real browser over HTTPS against the configured session store.

Browser test steps using Playwright or controlled DevTools checks:

1. Open a **fresh** browser context with no prior cookies; log in and confirm `GET /api/session` returns `200`.
2. Fetch token A from `GET /api/csrf`, submit one valid request with a unique business ID, and verify DB/audit recorded it once.
3. In the server test fixture, **invalidate that newly created session** (or wait for a verified store timeout). Keep the browser's cookie jar and token A intact.
4. Submit `POST` with token A, log status/redirect/headers, and verify zero side effects.
5. Call `GET /api/csrf`, noting the current session may now be a fresh anonymous session; `GET /api/session` must confirm unauthenticated status.
6. Re-authenticate via form/SSO per policy, fetch a post-login token, and verify `GET /api/session` succeeds.
7. Have the user or test driver **explicitly confirm** the next action; submit `POST` with the new token. Verify no unintended duplicate action ran.
8. Repeat for explicit logout, two concurrent tabs, and session-store replacement.

A Playwright test skeleton can separate fixtures instead of sleeping for timeouts:

```typescript
import { test, expect } from "@playwright/test";

// loginAsTestUser: performs real UI login with a test account.
// expireCurrentSessionInTestStore: hook ONLY in test harness,
// mutates session store via a protected test admin channel.
// readActionCount: reads test DB/audit directly (not UI cache).
declare function loginAsTestUser(page: import("@playwright/test").Page): Promise<void>;
declare function expireCurrentSessionInTestStore(): Promise<void>;
declare function readActionCount(): Promise<number>;

test("expired session rejects old csrf and requires re-login", async ({ page }) => {
  await page.goto("https://app.example.test/login");
  await loginAsTestUser(page);

  const before = await readActionCount();

  const old = await page.evaluate(async () => {
    const response = await fetch("/api/csrf", {
      credentials: "same-origin", cache: "no-store"
    });
    if (!response.ok) throw new Error("GET /api/csrf failed");
    return response.json();
  });

  await expireCurrentSessionInTestStore();

  const rejected = await page.evaluate(async (csrf) => fetch("/api/actions", {
    method: "POST",
    credentials: "same-origin",
    headers: { [csrf.headerName]: csrf.token }
  }).then(r => ({ status: r.status, url: r.url })), old);

  // With the API config in this lesson, the request must fail with 401 or 403.
  // A redirect to a login page returning 200 does not count as valid.
  expect([401, 403]).toContain(rejected.status);
  expect(await readActionCount()).toBe(before);

  const authAfterExpiry = await page.evaluate(async () => {
    const r = await fetch("/api/session", {
      credentials: "same-origin", cache: "no-store"
    });
    return r.status;
  });
  expect(authAfterExpiry).toBe(401);
});
```

This is a **skeleton requiring fixture implementations**, not a standalone runnable test. It accepts two rejection branches (`403` CSRF or `401` unauthenticated); if your app commits to a single status, assert **that exact status**. Remember `fetch` follows redirects automatically, so a `200` returning login HTML is not a successful action. Inspect `Content-Type`, final `URL`, and server traces, and standardize APIs on `401` for stronger tests.

Extend the test past the `401` check to cover re-login, fetching the new token, and submitting the confirmed action; the skeleton stops at rejection to keep fixture focus clear. Clean up test data and sessions via a dedicated test channel without logging session IDs or passwords.

## 8. Integrated Test Matrix

| ID | Scenario | Expected Outcome and Evidence |
| --- | --- | --- |
| S01 | Valid login, fetch CSRF token, authorized POST | `2xx`, exactly one side effect |
| S02 | POST missing CSRF token while session is valid | `403` per default policy; zero side effects |
| S03 | POST with forged/wrong-session token | `403`; zero side effects |
| S04 | Server invalidates session A; client keeps cookie/token A | POST blocked; record `403/401` or redirect per contract |
| S05 | Client fetches CSRF token B after session A expires | Receives token for current session, **still unauthenticated** |
| S06 | `GET /api/session` after expiration | `401` per API config; zero sensitive data leaked |
| S07 | POST with token B while unauthenticated | Rejected by authentication; zero side effects |
| S08 | Re-login then fetch fresh CSRF token | Protected API works when authorized |
| S09 | Keep old token across login clearing server token | Old request rejected per config; frontend fetches post-login token |
| S10 | Logout via POST with valid CSRF | Server invalidates session per policy; next protected call rejected |
| S11 | Logout missing CSRF | Does not log out when CSRF is enabled; no unintended session change |
| S12 | Tab A logs out while Tab B holds old form/token | Tab B cannot keep acting under logged-out session |
| S13 | Logged-in user lacking business permission | Rejected by authorization; does not retry with new token |
| S14 | Two rapid POSTs from browser retry or network drop | Idempotency or business state check prevents duplicate effects |
| S15 | `GET /api/csrf` response over HTTPS | `Cache-Control: no-store`, token absent from URLs/logs |
| S16 | Redis/JDBC session store expires while cookie remains | Server rejects old session, creates new one when appropriate |
| S17 | Valid cross-origin SPA | CORS, credentials, `SameSite` cookies, and CSRF work together |
| S18 | Frontend receives login HTML instead of JSON | Detects redirect/content type; API never misreports success |
| S19 | CORS/Origin or CSRF blocked by reverse proxy/framework | Diagnosed at right tier; never disables CSRF or opens wildcard CORS |
| S20 | Concurrent CSRF refreshes across two tabs | No retry loops; sessions and permissions stay intact |

A solid test run requires both **positive controls** and **negative evidence**: failures are caught, rejected requests trigger no business logic, and after re-authentication the user completes exactly one valid action.

## 9. WebFlux/Reactive: Same Behavior, Different APIs

In WebFlux, protections run through `SecurityWebFilterChain`/`ServerHttpSecurity` and reactive sessions (`WebSession`), never Servlet `HttpSecurity`/`MockHttpSession`. Reactive Spring Security uses `ServerCsrfTokenRepository` (usually session-backed) and matching token handlers. With deferred tokens, you must subscribe to/read the token before sending it to the client.

Illustrative endpoint:

```java
import reactor.core.publisher.Mono;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record CsrfResponse(String headerName, String parameterName, String token) {}

@RestController
class ReactiveCsrfController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<CsrfResponse>> csrf(Mono<CsrfToken> token) {
        return token.map(csrf ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfResponse(
                    csrf.getHeaderName(),
                    csrf.getParameterName(),
                    csrf.getToken())));
    }
}
```

Matching route protection config:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSessionCsrfConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().authenticated())
            .formLogin(org.springframework.security.config.Customizer.withDefaults())
            // Keep default CSRF protection for unsafe methods.
            .build();
    }
}
```

This Reactive example keeps the **token issuance and endpoint protection** concept without customizing `401` for APIs yet. If the frontend expects JSON, configure an appropriate `ServerAuthenticationEntryPoint` for the API or separate chains with exact matchers; never copy Servlet's `HttpStatusEntryPoint` into Reactive.

Test WebFlux with `WebTestClient`, real test session cookies, and a controlled `WebSession` invalidation hook. Use `mutateWith(csrf())` for happy paths, while stale-token tests must capture a **real issued token** and replay it after the server drops the session. In reactive apps, also verify no business publisher runs or emits events when CSRF or auth fails.

### 9.1 When Using `CookieCsrfTokenRepository` for SPAs

Some SPAs read an `XSRF-TOKEN` cookie and send back an `X-XSRF-TOKEN` header. This differs from the `/api/csrf` endpoint used by default above. In Spring Security 6, keep in mind:

- Tokens can be **deferred**, so the cookie is not written unless the app actively requests the token.
- The default `XorCsrfTokenRequestAttributeHandler` uses masked tokens; an SPA reading the **raw cookie value** and sending it in a header needs a request handler supporting plain cookie matching. Never enable `CookieCsrfTokenRepository.withHttpOnlyFalse()` alone assuming every Spring Security 6 release handles it identically.
- `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can clear old tokens on login/logout. Ensure a flow exists to reissue the cookie/token after these events.
- When a CSRF cookie is JS-readable, XSS defenses like CSP and output encoding become even more critical; `XSRF-TOKEN` never replaces server-side data authorization.

This lesson uses the token endpoint to make the session lifecycle explicit and avoid mixing SPA cookie-repository details into the core scenario.

## 10. Common Troubleshooting Pitfalls

| Symptom | Distinction to Make | Action |
| --- | --- | --- |
| After 30 minutes, Save returns `403` | Did CSRF fail from an expired session, or does the user lack permissions? | Check `GET /api/session` and standardized failure logs |
| `GET /api/csrf` returns a new token, yet POST still returns `401` | The new token may belong to an anonymous session | Re-authenticate and fetch a post-login token |
| Every token GET returns a different string | Per-response XOR/masked token | Never treat differing strings as proof the session changed |
| Login succeeds, then POST with the pre-login token gets `403` | Old token was cleared on authentication | Fetch a fresh CSRF token **after** login |
| Logout succeeds, yet another tab renders old data | Cache/bfcache and stale DOM | Test fresh network requests; apply proper caching policies to sensitive data |
| Browser still has `JSESSIONID`, yet API returns `401` | Session expired on server | Never judge login status from cookie presence |
| Token endpoint returns HTML | API redirected to login; bad matcher/entry point | Inspect status, redirect chain, and content type |
| Tokenless POST passes in tests | Test used `csrf()` helper, endpoint ignored, or wrong filter chain | Replay real stale tokens and verify active chains/filters |
| Token works on only one node | Unshared session store or broken sticky sessions | Check Redis/JDBC/session replication and cookies |
| Token GET returns 200, yet browser drops cookie | `SameSite`, `Secure`, `Domain`/`Path`, HTTPS/CORS | Inspect DevTools Network/Application; never loosen CORS blindly |

**Safe observability:** log timestamps, route templates, statuses, exception types (such as `MissingCsrfTokenException` or `InvalidCsrfTokenException`), irreversible user/session fingerprints if permitted by policy, correlation IDs, and action status. Never log raw CSRF tokens, cookies, passwords, access tokens, or sensitive PII. On the client, show only generic messages sufficient for user action without exposing security-check internals.

## 11. Extension Exercise: Two Tabs and a Transaction Requiring Confirmation

An employee is editing an order in Tab A. In Tab B, someone logs out and logs in with a different account. Tab A still displays the form, old token, and "Confirm" button. When clicked, the frontend receives `403`.

Design a safe recovery flow:

1. Determine which session Tab A's token belongs to; check `GET /api/session` to see if the user is signed in, and if the account changed, **discard stale account context**.
2. Never automatically re-submit the order upon obtaining a new token. Above all, **never carry Account A's order payload into Account B's session**.
3. Once the user re-authenticates with the right account and permissions, fetch a new token and ask them to review the order before submitting.
4. Assign an idempotency key to the order; the server must prevent duplicate writes if the earlier request succeeded before the client lost the response.
5. Test Tab A logout / Tab B login, stale tokens, new object permissions, caching, redirects, and DB side effects.

Every `403` is a signal to verify root cause. Recovering a smooth UX must preserve **authentication, object authorization, and action uniqueness**.

## 12. Completion Checklist

1. **Sessions:** Have a deterministic way to expire/invalidate sessions in test environments; inspect both the server session store and cookies.
2. **CSRF:** Enabled for cookie-based unsafe methods; token endpoint runs over HTTPS with `no-store` and matches the current session.
3. **Error distinction:** Client never assumes every `403` means expired session; `GET /api/session` or equivalent verifies auth state.
4. **Post-login/logout:** Refreshes token and verifies auth state; never carries old tokens across session changes.
5. **No blind retries:** Important POSTs require user confirmation and duplicate protection where appropriate.
6. **Testing:** Covers happy path, stale token, anonymous-with-new-token, re-login, logout, multi-tab, and business permissions.
7. **Observability:** Proper logs/metrics with zero token/cookie/password leaks, and service/DB side-effect verification.
8. **Compatibility:** Verified across HTTPS, reverse proxies, `Secure`/`HttpOnly`/`SameSite` cookies, supported browsers, and real session stores.
9. **Servlet/Reactive:** Uses the right APIs and test tools for the deployed stack.

## References

- [Spring Security Reference — CSRF (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): deferred CSRF tokens, BREACH/XOR, form login, and SPAs.
- [Spring Security Reference — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): HTTP session lifecycle and session fixation.
- [Spring Security Reference — CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF tokens in WebFlux.
- [Spring Security Reference — Testing CSRF (MockMvc)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` test helpers.
- [Spring Framework Reference — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): testing reactive and HTTP apps.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): defending cookie-authenticated requests.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, and `SameSite`.
