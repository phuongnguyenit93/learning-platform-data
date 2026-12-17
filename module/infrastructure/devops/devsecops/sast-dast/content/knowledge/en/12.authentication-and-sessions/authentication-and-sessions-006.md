# Handling CSRF Tokens, Nonces, and Per-Request Dynamic Parameters

## Lesson Objectives

In applications with login and session management, two HTTP requests can **look identical** in URL, method, and payload yet cannot simply be replayed verbatim: the application may require a **valid CSRF token**, a **flow nonce**, an HMAC-signed parameter, a record version, an expiration timestamp, or a single-use action token. When replaying through a proxy like **OWASP ZAP**, resending an old request without refreshing those values can trigger 400/403/419 responses, login redirects, or expiration errors. Such responses **neither prove a vulnerability exists** nor prove defenses work properly.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. Learners need to distinguish **SAST** (source/config analysis, e.g., Semgrep and CodeQL) from **DAST** (testing running apps, e.g., ZAP), verify findings, eliminate false positives, and integrate checks into CI/CD. Here, the direct focus is **understanding token/nonce lifecycles and handling dynamic parameters during verification**, especially in HTML forms, SPAs, cookie-session APIs, and multi-step workflows.

After this lesson, you will be able to:

1. Explain **CSRF**, its preconditions, defense models, and their limitations.
2. Distinguish **CSRF tokens**, **anti-replay nonces**, **OAuth/OIDC `state`/`nonce`**, **idempotency keys**, **ETags/versions**, and step-changing parameters.
3. Identify where tokens are generated, distributed, submitted, verified, rotated, and invalidated in Java/Spring or SPAs.
4. Build safe dynamic verification workflows with ZAP and synthetic data without confusing **expired tokens**, **wrong login sessions**, and **real defects**.
5. Design positive/negative test cases, track coverage, and feed verification outcomes back into SAST/DAST and CI/CD pipelines.

> **Safety scope:** execute checks only on authorized environments, accounts, and features. All requests, tokens, and domains in this lesson are hypothetical; never capture or store live cookies, access tokens, or real customer data in reports, logs, or source control.

## 1. What Is CSRF and When Does the Risk Arise?

**Cross-Site Request Forgery (CSRF)** occurs when a third-party origin causes a victim's browser to send a request to a target application **carrying credentials automatically attached by the browser**, where the action was not intentionally confirmed by the user within the app.

Conceptually: a user is logged into an account-management site via a session cookie; an external page induces the browser to submit a request changing account preferences. If the server checks only the session cookie without **distinguishing requests initiated via legitimate app interaction**, the unwanted action may succeed.

### 1.1. Conditions and threat model boundaries

You must evaluate several factors together:

- **Authentication channel:** does the browser auto-send cookies/session credentials, HTTP auth, or other ambient credentials?
- **Action:** does the request mutate state or expose data through observable behavior?
- **Cross-origin request capability:** browser policies, content types, CORS, SameSite, and form/request mechanics affect which requests can be triggered.
- **Server-side defenses:** session-bound tokens, Origin/Referer checks per policy, Fetch Metadata policies, authentication, and authorization checks.
- **Login state:** is the session active, does the role permit the action, and is the feature enabled?

A form lacking a hidden field is not automatically CSRF-vulnerable. An API accepting **bearer tokens attached explicitly by same-origin JavaScript via headers**, without browser auto-sent credentials, has a different CSRF model than cookie-session web apps. However, if the API still accepts cookies, HTTP auth, or alternative flows, assess the **entire authentication surface** rather than labeling it “stateless so immune.”

### 1.2. Trust boundary diagram

~~~mermaid
flowchart TD
    A["User holds active session cookie"] --> B["Browser"]
    C["Page on another origin"] -->|May trigger certain request types| B
    B --> D["Target application"]
    D --> E{"Valid session and privileges?"}
    E -->|No| F["Reject / require authentication"]
    E -->|Yes| G{"Valid anti-CSRF / origin check?"}
    G -->|Invalid| H["Reject without changing state"]
    G -->|Valid| I["Execute action per business rules"]
~~~

**CSRF tokens do not replace authorization.** A request carrying a valid CSRF token from a user lacking permission to edit an object must still fail. Conversely, an authorized request with a bad token must be rejected whenever CSRF policy applies.

## 2. Distinguishing Dynamic Values: Not Everything Is a “CSRF Token”

Real applications employ diverse anti-forgery, anti-replay, and concurrency controls; field names like `token` or `nonce` alone do not reveal their semantics.

| Value | Primary Purpose | Typical Source & Lifecycle | What to Check in Tests |
| --- | --- | --- | --- |
| **CSRF token** | Proves request did not rely solely on auto-sent credentials | Server/framework, session-bound or equivalent protection; per-session, per-form, or per-request | Valid for session, right placement; rejected when missing/wrong? |
| **Anti-replay nonce** | Detects/blocks reuse of a message or action | Fresh per flow; tracked as used or verified via equivalent mechanism | Are old, replayed, or cross-flow nonces rejected? |
| **OAuth `state`** | Binds authorization request to originating transaction and prevents callback mix-up/CSRF | Created per authorization flow, stored, matched at callback | Does callback `state` match originating flow? |
| **OIDC `nonce`** | Binds ID token to auth transaction, mitigating token replay/mix-up per design | Client creates, sends in auth request, matches `nonce` claim in ID token if used | Verified cleanly against originating session? |
| **PKCE `code_verifier`** | Binds authorization code exchange to initiating client | Client creates verifier and challenge per OAuth flow | Sent accurately during token exchange? |
| **Idempotency key** | Safely deduplicates retries within a time window per API contract | Client creates per logical operation; server tracks outcome by scope | Do retries avoid duplicating side effects? |
| **ETag / `If-Match` / version** | Optimistic concurrency control preventing stale overwrites | Follows resource version | Does editing with stale version reject or require refresh? |
| **Transaction ID / flow token** | Links wizard steps, checkout, verification, uploads | Managed per app workflow | Valid, bound to owner, step, and resource? |
| **Signed timestamp/HMAC** | Protects message integrity and freshness per protocol | Signed using secret key and specified fields | Does altering data/time/nonce break the signature? |
| **CSP nonce** | Permits specific inline scripts/styles under Content Security Policy | Random nonce per page response | Not a CSRF token; never use for form validation |
| **AES-GCM nonce** | Prevents nonce reuse under the same AEAD encryption key | Generated/managed per encryption operation | Unrelated to HTTP CSRF checks |

Crucially, **`nonce` is not interchangeable across protocols**. Never put OAuth `state` in a CSRF header, never use a CSP nonce to validate forms, and never use an AES-GCM nonce to authorize account updates.

### 2.1. Per-session tokens vs. per-request tokens

Not every CSRF token rotates on every submission:

1. **Per-session token:** lives for the session and is accepted across multiple requests in that session. Reuse within the same session **can be completely valid by design**.
2. **Per-form/per-flow token:** bound to a form, step, or workflow, potentially refreshed upon completion.
3. **Per-request/single-use token:** every request needs a fresh or unconsumed token; replays are rejected.
4. **Signed double-submit token:** cookie/token validated via signature and session binding; rotation depends on design.

Do not write a test claiming “replaying an old token succeeded = CSRF bug” when the app uses a **per-session synchronizer token**. Evaluate **unpredictability, session binding, resistance to external forging/reading, and validation logic** against the contract rather than enforcing unpromised single-use rules.

### 2.2. Which features actually need dynamic data updates?

Suppose a form sends:

~~~text
email=example-user@example.test
csrf_token=<dynamic-csrf-token>
version=7
flow_id=<dynamic-flow-id>
~~~

Each field serves a different role: `email` is business input; `csrf_token` blocks forgery; `version` catches concurrent edits; `flow_id` tracks workflow state. Replaying the same request can fail on **any of these checks**. Isolate each condition before interpreting responses.

## 3. Common Anti-CSRF Mechanisms

### 3.1. Synchronizer token pattern

Standard pattern for server-side session applications:

1. Server generates an unpredictable value bound to the user's session.
2. When rendering forms or bootstrap data, server delivers the token to the app/client.
3. Client returns the token in a hidden field or designated header on state-changing requests.
4. Server validates the value and **rejects** missing/invalid tokens per policy.
5. Token is rotated or invalidated alongside session/workflow transitions.

Avoid placing tokens in **URLs/query strings**, where they leak into browser history, logs, analytics, referrers, or accidental shares. Never put raw tokens into telemetry, error messages, or scan reports.

~~~mermaid
sequenceDiagram
    participant U as Legitimate browser
    participant S as Application
    U->>S: GET /account/settings (session cookie)
    S-->>U: Form / bootstrap containing approved token
    U->>S: POST /account/email (cookie + CSRF token)
    S->>S: Authenticate, authorize, validate CSRF & input
    alt Valid token, permissions, and data
        S-->>U: Action processed
    else Invalid token or other condition
        S-->>U: Rejection response, state unchanged
    end
~~~

This is a simplified model: storage and transmission details vary by framework, SPA vs. server-rendered architecture, and cookie policy.

### 3.2. Double-submit cookie and session binding

With **double-submit**, the client reads a cookie value and also sends it as a parameter or header for server comparison. Stronger designs use a **signed double-submit cookie bound to the session**, avoiding naive plaintext cookie/header comparisons that attackers might influence via cookie injection on subdomains or certain setups.

Points to evaluate:

- Is the token bound to the session/context, or signed to resist forgery?
- Could cookie scope (`Domain`, `Path`), `Secure`, `SameSite`, or subdomain cookie tossing compromise it?
- Can the client read and send the header per policy?
- Does the server actually validate the token on all protected methods/actions?
- Are XSS defenses in place? **XSS can undermine assumptions of many CSRF protections**.

Some SPAs deliberately use a **non-HttpOnly CSRF cookie** so JavaScript can read it into a header. That **does not mean the authentication session cookie** should also drop `HttpOnly`. Decisions follow framework design and threat models; avoid inventing custom tokens when framework middleware already provides them.

### 3.3. SameSite, Origin/Referer, and Fetch Metadata

Valuable defense-in-depth controls:

| Mechanism | Benefit | Do Not Infer |
| --- | --- | --- |
| `SameSite=Lax/Strict` | Restricts cross-site cookie transmission | Complete guarantee across all browser flows, subdomains, or exceptions |
| `Secure` on cookies | Sends cookie only over HTTPS when supported | Standalone protection against CSRF or XSS |
| `HttpOnly` on session cookies | Restricts direct JS reading of cookies | Stops browser auto-sending or replaces CSRF checks |
| `Origin`/`Referer` checks | Verifies request origin per policy and protocol rules | Missing/special headers handled safely; avoid naive substring checks |
| Fetch Metadata (`Sec-Fetch-Site`) | Blocks disallowed cross-site requests | Policy must align with browsers, clients, and legitimate flows |
| CORS | Limits cross-origin response reads in browsers | **Not** a complete CSRF defense; cross-site forms can still dispatch certain requests |
| XSS defenses | Reduces arbitrary JS execution within origin | Does not replace CSRF validation or authorization |

Layering controls must not break legitimate flows like login callbacks, approved cross-origin integrations, or mobile clients; review exceptions with regression tests.

### 3.4. HTTP methods and state changes

Servers should honor HTTP semantics: normal GET requests should not cause state mutations. Yet real apps sometimes have **side-effecting GETs due to design flaws**. When testing, never assume **crawling GET links is harmless**; inventory sensitive destinations before spidering.

CSRF checks typically cover unsafe methods (POST, PUT, PATCH, DELETE), though **actual coverage depends on framework configuration**. If a GET mutates state, fix the design and enforce controls; enabling default CSRF alone may leave that broken GET unprotected.

## 4. Where Tokens Appear in HTML, SPAs, and APIs

### 4.1. Server-rendered forms

A server-rendered form often includes a hidden field:

~~~html
<!-- Illustrative HTML: real tokens must be issued by server/framework. -->
<form method="post" action="/account/email-change">
  <input type="email" name="email" value="demo@example.test">
  <input type="hidden" name="_csrf" value="<DYNAMIC_CSRF_TOKEN>">
  <button type="submit">Request email change</button>
</form>
~~~

`_csrf` is a common name in some setups, **not universal**. Frameworks may use different field names, headers, or masked tokens; verify against the app's actual contract.

When mapping, document **field name**, acquisition method, session/flow preconditions, and expiration behavior. Never paste real values into tickets or Markdown files.

### 4.2. SPAs using app-supplied headers

An SPA may obtain the token from same-origin bootstrap HTML or a protected endpoint and send it via header:

~~~javascript
// Illustrative client: getCurrentCsrfToken() provided by the application.
// Never hardcode tokens or pull values from untrusted sites.
async function changeEmail(newEmail) {
  const token = await getCurrentCsrfToken();

  const response = await fetch("/api/account/email-change", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": token
    },
    body: JSON.stringify({ email: newEmail })
  });

  if (!response.ok) {
    // Distinguish auth/session, CSRF, concurrency, and input errors.
    throw new Error("Action was not accepted");
  }
}
~~~

This is **illustrative code**, not a complete function: `getCurrentCsrfToken()` must match real API/config and refresh tokens when lifecycle events require. Header names also vary by framework. Never reuse one fixture token across users or sessions.

If the browser auto-sends **session cookies** via `credentials`, assess CSRF. If the app uses only JS-attached bearer tokens and rejects ambient cookies, the threat model differs—though XSS, token storage, authorization, and CORS still apply.

### 4.3. Headers, cookies, meta tags, and JSON responses

| Token Source | Discovery in Authorized Environment | Common Pitfalls |
| --- | --- | --- |
| Hidden DOM input | Inspect rendered form; note field name | Dynamically rendered forms; token present only post-login |
| HTML meta tag | Inspect DOM/bootstrap HTML | Value may go stale after session rotation/refresh |
| Anti-CSRF cookie | Browser/proxy in test session | Confusing CSRF cookie with session cookie; missing signing/binding |
| JSON response / bootstrap endpoint | Network tab and API contract | Token expired or endpoint requires fresh session |
| Response header | Network tab on relevant request | Confusing auth/challenge headers with CSRF tokens |
| JavaScript state/store | Trace SPA event flow | Token may update dynamically upon subsequent responses |

**Do not enable full request/response logging** in CI if it captures live `Cookie`, `Authorization`, or anti-CSRF tokens. Log metadata, field names, statuses, timestamps, and test run IDs with secrets redacted.

## 5. Token Lifecycle: Issuance, Binding, Consumption, and Invalidation

To diagnose why a replayed request failed, understand the **token state machine**:

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Server issues token/flow value
    Issued --> Accepted: Valid session, flow, policy, and lifetime
    Issued --> Rejected: Missing/wrong session/scope or expired
    Accepted --> Issued: If design rotates a fresh token
    Accepted --> Consumed: For single-use tokens
    Consumed --> Rejected: Replay no longer valid
    Issued --> Invalidated: Logout/session rotate/flow cancel
    Invalidated --> Rejected: Resubmission
~~~

This diagram shows **possible transitions**, not a mandatory lifecycle for every system. Per-session CSRF tokens can stay valid across many requests. Single-use nonces require tracking consumption or checking freshness per spec.

### 5.1. Events that alter tokens

- Successful login, logout, session regeneration, or switching users.
- Refreshing the page/form, opening a new wizard, advancing workflow steps.
- Completing a single-use transaction or consuming an action nonce.
- Reaching TTL or inactivity timeout.
- Rotating session cookies, resetting devices/roles, or security state updates.
- Switching tabs sharing a session and mutating app state.
- Network retries, redirects, or OAuth/OIDC token exchanges.

Do not guess token rotation based on request counts: observe **the application's supported mechanism** and valid signals rather than trying to predict or forge server tokens.

### 5.2. Session binding and tokens across two sessions

An important test verifies that a token from **session A** is rejected for **session B** when session binding is required. Isolate browser profiles, cookie jars, and test accounts to avoid session mix-ups that skew results.

However, **never transfer real tokens or cookies across production accounts**. Test binding only with owner-provisioned staging accounts and sessions under approved scenarios using harmless or rollback-safe actions.

### 5.3. Token leakage can defeat the defense

Tokens or nonces can leak into logs, URLs, browser history, analytics, JS errors, or CI artifacts. Strong anti-CSRF still depends on attackers being **unable to forge or read valid values** under the threat model. Check:

- Could tokens leak into query strings or redirect URLs?
- Could cookie `Domain`/`Path` be influenced by untrusted subdomains or components?
- Does the page harbor XSS, malicious scripts, or third-party code running in the same origin?
- Could caches/proxies replay bootstrap HTML containing another user's token?
- Do debug errors or test reports log raw tokens or cookies?

Never infer “hidden token exists = CSRF is fully prevented.” The server must **validate** it, and generation, binding, and delivery must all be sound.

## 6. Why Do ZAP or Proxies Commonly Fail on Dynamic Parameters?

DAST sends requests to a live app. A proxy captures a valid request at T1, yet by T2:

- The token/nonce has been **consumed** or expired.
- The session cookie rotated, the user logged out, or the role changed.
- `version`/`If-Match` is stale because the record changed.
- `flow_id` belonged to an old wizard or a new operation requires a new ID.
- The `timestamp` or HMAC signature expired after a short window.
- The token depends on an **initialization request** or prior response the scanner skipped.
- The CSRF token rotated after submission or via frontend response updates.

If a scanner mutates only `email` while keeping every other field from an old capture, the result may be a **defense-layer rejection** rather than validation feedback on `email`.

### 6.1. Example request with multiple dynamic values

~~~http
POST /api/profile/change-email HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Cookie: SESSION=<TEST_SESSION_REDACTED>
X-CSRF-TOKEN: <FRESH_CSRF_TOKEN>
If-Match: "profile-version-7"

{"email":"new-demo@example.test","flowId":"<FRESH_FLOW_ID>"}
~~~

To succeed, the request may need **a valid CSRF token, session, version, and flow ID simultaneously**. On rejection, determine which stage failed; never conclude “CSRF blocked attack” solely from HTTP 403 or “email input is safe” simply because email did not update.

### 6.2. Classifying responses to avoid misinterpretation

| Observation | Hypothesis to Verify | Do Not Jump to Conclusion |
| --- | --- | --- |
| 401 or login redirect | Expired/invalid session, different auth flow | All security checks passed |
| 403 | CSRF failure, insufficient privilege, or another policy | Complete and correct CSRF protection |
| 400/422 | Schema/input validation, missing field, invalid signature | Request reached core business logic |
| 409/412 | Version conflict, stale `If-Match` | Blocked by CSRF |
| 419 (in some apps) | Token/session expired per framework convention | Every framework uses 419 |
| 302 back to form or auth page | Session/CSRF/auth redirect | Whether operation succeeded or failed |
| 200 with error body | Inconsistent HTTP status conventions | Action was actually persisted |
| 200/204 and data changed | Server processed state change | No flaws exist on other branches |

HTTP status is only **one piece of evidence**. Inspect response bodies, server behavior, safe logs, database fixtures, and test permissions to classify by **actual root cause**.

## 7. Runbook: Handling Tokens/Nonces During ZAP Verification

ZAP can support contexts, authentication, session handling, and **anti-CSRF token** handling in certain features/scan modes. Menu labels, options, add-ons, and automation scope vary by **installed ZAP version**. Always check your version's docs and verify against a **valid request** before expanding scans; never assume ZAP automatically handles custom app nonces or flow tokens.

### Step 1 — Confirm ROE and prepare test data

- Confirm permitted hostnames, origins, paths, APIs, schedule, and accounts.
- Pick only harmless actions or actions with clear fixtures/rollbacks.
- Exclude privilege changes, real deletions, payments, external emails/SMS, or heavy jobs.
- Isolate test sessions, browser profiles, and logs from real user data.
- Record ZAP, browser, app, and commit versions plus approved methods.

**Crawling is not inherently harmless**: even a poorly designed GET can cause side effects. Active scanning is separate and requires explicit authorization.

### Step 2 — Capture one valid action sequence

In an authorized test browser:

1. Log in with a fixture account.
2. Open the form and observe how the token is issued.
3. Only **if permitted**, perform a benign change (e.g., updating a test account's display name).
4. Record **request order**, field/header/cookie names, and status codes; do not store real secret values.
5. Check whether the server issues a fresh token after submission or in subsequent responses.

If submission is not authorized, stop at **observing the form and mapping parameters**. Never bypass safety constraints just to gather test data.

### Step 3 — Group parameters by semantics

| Observed Field | Classification | Handling on Replay |
| --- | --- | --- |
| `_csrf`, `X-CSRF-TOKEN` | CSRF token | Fetch from official source bound to session; never hardcode |
| `state` in auth callback | OAuth state | Run valid authorization flow with matching state |
| OTP/action `nonce` | Anti-replay nonce/flow | Do not reuse if single-use; initiate a fresh flow |
| `version`, `If-Match` | Concurrency control | Read current fixture version before updating |
| `timestamp`, `signature` | Request signing | Use approved test client/harness to sign; never disable verification |
| `requestId`, `correlationId` | Tracing/idempotency per contract | Do not guess whether to regenerate or keep; check semantics |
| `email`, `displayName` | Business input | Use synthetic values; mutate cleanly |
| `SESSION` cookie | Session state | Manage via browser/session handling; never copy across users |

Do not label every changing field “CSRF.” An `idempotencyKey` has different retry semantics than a single-use nonce. A field named `nonce` could be CSP, OIDC, or transactional; verify where it is generated and consumed.

### Step 4 — Configure context, authentication, and sessions

- Constrain the **Context** or scan scope to approved hosts/paths.
- Pick compatible auth/session management and verify login truly works.
- Set verifiable **logged-in**/**logged-out** indicators so login pages aren't mistaken for app content.
- Configure anti-CSRF token tracking if supported by your ZAP version and scan mode.
- For custom flows, consider team-approved scripts/session handling or browser-based auth—**never forge or fake CSRF tokens**.
- Protect logs and reports; exclude live `Cookie`, `Authorization`, and tokens.

If tokens rotate per request, verify ZAP actually **fetches a fresh token in the same session and right sequence** prior to test requests. Enabling anti-CSRF with only a field name without fetching valid tokens still fails.

### Step 5 — Verify a valid baseline

Before running negative tests, execute/observe **one valid app-flow request** on test data:

- Session active, right role, right fixture object.
- Token server-issued and placed in the expected location.
- Nonce/flowId/concurrency version valid.
- Request reaches the expected handler; side effects recorded and reversible.

If the valid baseline fails, **do not evaluate anti-CSRF defenses from subsequent negative results**. Fix authentication, token extraction, or fixture state first.

### Step 6 — Test only approved variations

Once CSRF testing on fixtures is approved:

- Compare baseline against missing or wrong tokens under **identical session conditions**.
- Where session binding applies, test a token from an **independent test session**, never real accounts.
- For per-request tokens/nonces, test replay or consumed nonces **per contract**, avoiding false assumptions on per-session tokens.
- Verify **no state mutation** occurs on rejected variations.
- Never “disable CSRF on the server,” bypass auth, or forge signatures to make DAST run.

If tests mutate data or emit notifications, use isolated fixtures and rollback scripts. If unauthorized, mark `NOT_EXECUTED` instead of guessing.

### Step 7 — Triage and iterate on discrepancies

When a test request diverges from baseline, check **each hypothesis**:

1. Was the token still fresh and bound to the right session?
2. Were permissions or roles mismatched?
3. Did version/flow ID go stale?
4. Did headers, content type, or cookies differ from baseline?
5. Did the request actually reach business logic?
6. Did redirects, retries, caching, or client scripts auto-update tokens?
7. Did any side effect occur or require cleanup?

Record findings by **root cause**, not isolated status codes. Until proven, keep `NEEDS_INVESTIGATION` or `TEST_SETUP_FAILED`.

### Step 8 — Revert and save redacted evidence

Restore fixtures, revoke test tokens/sessions if required, clean up generated files or jobs, check dummy notification sinks, and save a **redacted report**. Include test ID, app version, role, status, token type, and response evidence—never raw tokens.

## 8. Spring Security Example: Letting the Framework Handle CSRF Properly

### 8.1. Baseline config for session-cookie apps

In Spring Security applications with form login and HTTP sessions, CSRF protection is typically enabled by default for state-changing requests per framework policy. You can also express it explicitly:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**This example is only a starting point:** router/API setup, Spring Security version, forms, and token delivery must fit your app. Having `.csrf(Customizer.withDefaults())` does not prove every endpoint and flow is protected; still audit matchers, authentication types, CSRF token repositories, entry points, custom filters, and exclusions.

### 8.2. Rendering forms with Thymeleaf

With proper Spring MVC, Security, and Thymeleaf integration, forms access CSRF info from request attributes:

~~~html
<!-- Example Thymeleaf fragment for Spring Security apps. -->
<form th:action="@{/account/email-change}" method="post">
  <label>
    New email
    <input type="email" name="email" required>
  </label>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Submit request</button>
</form>
~~~

In Thymeleaf/Spring Security integration, form processing may **auto-insert hidden tokens** depending on template and config. The snippet highlights the variables; avoid blindly duplicating fields. Inspect the **rendered HTML**, parameter names, and backend handling in use.

Recent Spring Security versions support **masked** or deferred tokens to mitigate attacks like BREACH; do not compare two client strings verbatim and declare “invalid token” when the framework uses randomized masking. What matters is that the server accepts valid submissions and rejects invalid ones.

### 8.3. SPAs and `CookieCsrfTokenRepository`

Spring Security provides `CookieCsrfTokenRepository` in some SPA designs so JavaScript reads a **separate CSRF cookie** and attaches it as a header. Commonly discussed configuration:

~~~java
// CONCEPTUAL ILLUSTRATION ONLY, not a complete config for all versions:
// csrf.csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
~~~

**Important warnings:**

- `withHttpOnlyFalse()` applies here to the **CSRF cookie** for JS access, **never** the authentication session cookie.
- Spring Security versions and `CsrfTokenRequestHandler`/BREACH masking rules may require specific configuration for SPAs to send header tokens properly.
- Verify tokens are issued on login, updated on logout/rotation, and sent in the expected header.
- Adding config alone does not prove the SPA is safe; run tests for valid/missing/invalid tokens and authorization.

If an app genuinely uses JWT bearer headers with zero ambient cookies, **assess architecture first** rather than forcing session-based settings. Never disable CSRF globally just to simplify DAST.

### 8.4. Anti-pattern: disabling protection so scanners stop failing

~~~java
// WARNING: never do this to work around test errors in cookie-session apps.
// http.csrf(csrf -> csrf.disable());
~~~

A scanner failing to supply fresh tokens **is never a valid reason to disable defenses**. If specific endpoints truly carry no CSRF risk under their auth model, every matcher exception needs rationale, review, and tests—never call `disable()` app-wide just because a job hit 403.

## 9. OAuth/OIDC and Nonces: Follow the Flow, Do Not Replay Blindly

Federated logins introduce their own dynamic parameters—vital, yet **distinct** from form CSRF tokens.

### 9.1. OAuth authorization code + PKCE

An approved flow may look like:

~~~mermaid
sequenceDiagram
    participant B as Browser/Client
    participant A as Authorization Server
    participant C as Client Backend
    B->>C: Start login
    C-->>B: Redirect with state and PKCE challenge
    B->>A: Authorization request
    A-->>B: Redirect with code and state
    B->>C: Callback code + state
    C->>C: Verify state belongs to right transaction
    C->>A: Token request with matching code_verifier
    A-->>C: Token exchange result if valid
~~~

In OIDC, when `nonce` is used, the client must verify the ID token's nonce **matches the originating transaction**. Each field has its own purpose and validation point.

### 9.2. Why replaying old callbacks triggers false alarms

A callback `?code=...&state=...` cannot be reused once the code is exchanged. If ZAP replays an old URL, receiving `invalid_grant` or state mismatch **neither indicates a vulnerability** nor proves full protocol hardening.

When testing in scope:

- Initiate a **fresh login flow** via the app rather than hardcoding old codes/states.
- Preserve sessions, redirect chains, and browser profiles appropriately.
- Let official OAuth/OIDC libraries handle PKCE and `state`/`nonce` validation.
- Verify callbacks and log only metadata—never authorization codes, ID tokens, or client secrets.
- Never write proxy scripts to guess or disable `state`/`code_verifier` just to force replays.

If a custom library skips `state` or `nonce` checks, verify through code review/SAST and dedicated integration tests with contract and runtime flow evidence before concluding.

## 10. Other Per-Request Parameters: Versions, Signatures, and Idempotency

### 10.1. Optimistic locking with ETag or version

Suppose a client fetches a resource and sees:

~~~http
GET /api/profile HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

Server returns version metadata:

~~~http
HTTP/1.1 200 OK
ETag: "v7"
Content-Type: application/json

{"displayName":"Demo"}
~~~

When updating, the client sends:

~~~http
PATCH /api/profile HTTP/1.1
Host: staging.example.test
Content-Type: application/json
If-Match: "v7"
X-CSRF-TOKEN: <FRESH_TEST_CSRF>

{"displayName":"Demo Updated"}
~~~

If the record already advanced to `v8`, the server rejects with `412 Precondition Failed` per contract. That is **concurrency control**, not CSRF. When testing, fetch the latest `ETag` from a valid response; never alter the backend to skip version checks just to make tests pass.

### 10.2. Idempotency keys and retries

In APIs creating logical transactions, the same `Idempotency-Key` is used across **retries of the same operation** to avoid duplicates on flaky networks. Conversely, creating a **new transaction** requires a new key. If a test harness generates a new random key on **every retry**, it can cause duplicate side effects; reusing an old key for different payloads triggers rejections.

Classify per **API contract**:

| Action | Key Usage to Evaluate |
| --- | --- |
| Retrying one logical request after network error | Usually keep that operation's key to deduplicate |
| Creating a new logical request | Usually generate a new key |
| Changing payload while reusing key | May be rejected or raise conflict per server contract |
| Evaluating CSRF tokens | Never substitute idempotency keys for CSRF tokens |

When side effects involve payments, orders, or notifications, **never use production** to test retry behavior without explicit scenarios and authorization.

### 10.3. HMAC/timestamp signatures

An API may sign requests over `timestamp`, body, path, nonce, and a secret key. Mutating a field without re-signing breaks the signature even when business inputs are valid.

For authorized DAST:

1. Use the **official test SDK/client** or an owner-supplied test signer.
2. Document the contract: signed fields, time window, nonce, canonicalization order, account/scope.
3. Never embed real secrets in scripts or proxy outputs.
4. Never disable server-side signature verification.
5. On failure, separate **signature mismatch** from target business logic errors.

Recomputing signatures on body changes **does not make them CSRF tokens**; they serve distinct threat models and purposes.

## 11. Writing Controlled Test Cases (Positive/Negative/Edge)

Pick a **display-name update** on a staging test account (a reversible action), rather than payments, role changes, or deletions.

### 11.1. Defense verification matrix

| Case | Condition | Expected Outcome | How to Conclude |
| --- | --- | --- | --- |
| BASE-01 | Valid test session, valid CSRF token, valid data | Action processed per contract | Positive control for test setup |
| CSRF-01 | Same session/privileges, **missing** CSRF token | Rejected if endpoint is in CSRF scope | Verify zero side effects |
| CSRF-02 | Same session/privileges, **wrong/fake** token | Rejected | Check response and server state |
| CSRF-03 | Token from a different test session | Rejected when design requires session binding | Verify two separate sessions and binding |
| CSRF-04 | Reusing valid token within same session | Matches published per-session/per-request design | Do not flag reuse as a bug if allowed by design |
| AUTH-01 | Expired session, seemingly valid token | Action not executed | Separate auth failure from CSRF failure |
| AUTHZ-01 | Test user lacks permission to edit resource | Rejected even with valid CSRF | Separate authorization from CSRF |
| FLOW-01 | Single-use nonce/flow ID replayed | Rejected if contract mandates one-time | Do not generalize to all CSRF tokens |
| CONC-01 | Stale `If-Match`/version | Update rejected per concurrency contract | Do not count as CSRF pass |
| INPUT-01 | Invalid input with valid CSRF | Validation errors per contract | Confirms request reached validation |
| UNSCOPED | Unapproved action | **NOT_EXECUTED** | Log gap; do not send request |

**Setup must pass BASE-01** before comparing any other case. Submitting the same payload with different tokens can yield different responses due to auth, flow, or version; hold non-test variables constant.

### 11.2. Testing one property vs. testing the whole system

A single rejected tokenless request proves only **that test condition** was rejected. To confirm scope-wide protection, check:

- All state-changing HTTP methods and endpoints listed by the owner.
- Bypasses/exclusions in filter configs and reverse proxies.
- Session binding and token issuance policies.
- Server-side roles and authorization.
- Login, logout, and token rotation states.
- Form, SPA, and non-browser client paths.

Select cases by risk and ROE. Do not spray every side-effecting feature just to inflate coverage numbers.

## 12. What Does SAST Find vs. What Does DAST Prove?

SAST and DAST complement each other:

| Question | SAST: Semgrep/CodeQL and Review | DAST: ZAP/Browser/Integration Tests |
| --- | --- | --- |
| Is CSRF disabled in Spring config? | Find `csrf.disable()` or skipped matchers within rule scope | Test runtime behavior of cookie-backed endpoints |
| Which endpoints mutate state? | Find controller mappings, services, and data-writing methods | Observe requests/side effects on staging |
| Are tokens actually validated? | Inspect middleware/filters, verification code, framework config | Compare baseline vs. missing/bad token and server state |
| Is session binding sound? | Review token generation/storage/verification and scope | Test two isolated sessions per approved scenario |
| Do nonces stop replay? | Read consumption tracking/expiry logic and models | Compare fresh vs. replayed requests on fixtures |
| Are OAuth state/nonce verified? | Inspect library configs and callback handlers | Observe valid flows and test in dedicated sandboxes |
| Could tokens leak? | Trace logs, URLs, responses, caches, sensitive sinks | Inspect traffic and responses in authorized test sessions |
| Did token issues trigger scanner false alarms? | Know the contract and token code | Verify right session, fresh token, flow/version, and response |

ZAP cannot infer all internal contracts on its own. A 403 could stem from **CSRF, authz, or WAF**. Likewise, Semgrep flagging `csrf.disable()` does not prove a truly stateless API without ambient credentials is CSRF-vulnerable; inspect the full config and threat model.

### 12.1. Example Semgrep signal rule for Java/Spring

~~~yaml
# Illustrative example: flag CSRF-disabling calls in Java configuration.
# Verify against your Semgrep version, parser, and codebase.
rules:
  - id: spring-csrf-disabled-review
    languages: [java]
    severity: WARNING
    message: "CSRF is disabled; review authentication model and endpoints."
    pattern: $HTTP.csrf($C -> $C.disable())
~~~

This is a **review signal**, not proof that every `disable()` is a vulnerability. Rules may miss DSL variants, matchers/extensions, or config in other files; for genuinely stateless JWT apps, the verdict depends on whether browsers auto-attach credentials.

### 12.2. Illustrative positive and negative fixtures

~~~java
// Snippets within the same context holding HttpSecurity http.
// Fixtures solely for the rule above; never deploy to production.
class CsrfRuleFixtures {
    void disableCsrf(HttpSecurity http) throws Exception {
        // ruleid: spring-csrf-disabled-review
        http.csrf(csrf -> csrf.disable());
    }

    void keepDefaultCsrf(HttpSecurity http) throws Exception {
        // ok: spring-csrf-disabled-review
        http.csrf(org.springframework.security.config.Customizer.withDefaults());
    }
}
~~~

To test rules, use `ruleid`/`ok` annotations per Semgrep convention and your installed CLI version; a negative case **not matching a rule** does not prove CSRF protection covers every route. `disableCsrf` findings still require environment review before confirming severity.

### 12.3. CodeQL and modeling gaps

CodeQL can analyze Java/Spring call paths or custom token/session logic when queries and models cover them. Still:

- A checker looking for a method named `verifyCsrfToken()` can emit FPs if the method only reads without enforcing.
- Custom filters in internal libraries may be missed if models are lacking.
- Properties like **unpredictable** tokens or nonces **never repeating across sessions** require deeper reasoning, tests, and runtime checks—never assume safety from seeing `SecureRandom`.
- If a module with filters/controllers isn't extracted, CodeQL misses dangerous paths—a **coverage gap**.

Write independently reviewed positive/negative/edge fixtures to validate queries before gating, rather than disabling an entire query suite over one false alarm.

## 13. Classifying TP, FP, FN, and Test Errors

| Situation | Appropriate Verdict | Action |
| --- | --- | --- |
| Cookie-session endpoint mutates state and accepts tokenless test-session request violating contract | Likely **TP** needing full verification | Document conditions, side effects, fix, and regression |
| Form includes hidden token yet server skips validation | **Protection flaw** if threat model applies | Inspect middleware, bypass paths, and retest |
| Bearer-only API without ambient cookies; generic rule flags “missing CSRF token” | **Possible FP** per CSRF contract after review | Narrow rule/model; keep tests for cookie sessions |
| DAST gets 403 due to expired session | **TEST_SETUP_FAILED** / auth issue | Refresh session and baseline; do not mark CSRF pass |
| DAST gets 412 due to stale version | **Concurrency conflict** | Fetch fresh version before testing other properties |
| ZAP fails to refresh single-use nonce | **DYNAMIC_PARAMETER_HANDLING_FAILED** | Add flow initialization/session handling |
| Rule misses state-changing endpoint outside CSRF matcher | **FN** if within committed scope | Add positive fixture and update rule/model |
| Scanner skips Java class containing filter | **COVERAGE_INCOMPLETE** | Fix build/extraction; do not count as TN |
| Test user lacks permission to edit resource | **AUTHZ_REJECTION** | Distinguish from CSRF; test further only if approved |
| Unclear which token rotated | **NEEDS_INVESTIGATION** | Review contract and redacted logs |

A **false positive** is an erroneous SAST/DAST alert relative to ground truth and verified detection contracts. **Risk acceptance** accepts a real flaw formally—never relabel a TP as FP for convenience.

### 13.1. Sample triage record

~~~yaml
# Redacted record template, not a ZAP configuration.
case:
  id: "AUTH-SESSION-CSRF-006"
  app: "demo-profile"
  environment: "authorized-staging"
  commit: "abc1234"
  role: "customer-test"
  method: "POST"
  path_pattern: "/api/account/email-change"
  authentication: "session-cookie"
  dynamic_parameters:
    - name: "X-CSRF-TOKEN"
      scope: "session-or-flow; verify contract"
      value: "<REDACTED>"
    - name: "flowId"
      scope: "flow"
      value: "<REDACTED>"
  baseline:
    result: "valid request accepted on test fixture"
    side_effect: "fixture email-change recorded"
  variation:
    change: "omit CSRF token"
    observed_result: "rejected; no fixture update"
  conclusion: "works for this case; broader scope not inferred"
  evidence_ref: "REDACTED-TEST-RUN-042"
  next_action: "check other approved state-changing routes"
~~~

In real reports, omit raw tokens/flowIds even from templates. Fill `baseline` and `observed_result` only after **actually executing tests** within permitted scope.

## 14. Integrating Checks into CI/CD Without Weakening App Security

A well-structured pipeline separates **unit/integration token tests**, **SAST code/config checks**, and **controlled DAST** in staging:

~~~mermaid
flowchart LR
    A["PR alters auth/session/form/API"] --> B["SAST: Spring Security, filters, matchers, token handling"]
    B --> C["Unit/MockMvc tests: valid/missing/invalid tokens"]
    C --> D["Deploy staging with synthetic accounts & data"]
    D --> E["Scoped Browser/ZAP DAST; refresh tokens per flow"]
    E --> F{"Auth, token, concurrency, and coverage valid?"}
    F -->|No| G["Setup/coverage error or finding needing triage"]
    F -->|Yes| H["Review evidence and verify side effects"]
    G --> I["Fix, regression, or owner-approved exception"]
    H --> I
    I --> J["Store redacted report, track changes per revision"]
~~~

### 14.1. Semantic Spring testing with MockMvc

In a properly configured Spring Security Test project, **MockMvc** integration tests can verify requests with/without CSRF tokens per contract. The snippet **illustrates testing approach**, not a standalone runnable test class:

~~~java
// Conceptual example assuming MockMvc mvc and test users are configured.
// static imports: post(...), csrf(), user(...), status().

// Baseline: valid test fixture and token.
mvc.perform(post("/api/profile/display-name")
        .with(user("fixture-user"))
        .with(csrf())
        .param("displayName", "Demo Updated"))
    .andExpect(status().is2xxSuccessful());

// Negative: same user/endpoint, missing token when CSRF is required.
mvc.perform(post("/api/profile/display-name")
        .with(user("fixture-user"))
        .param("displayName", "Demo Updated"))
    .andExpect(status().isForbidden());
~~~

**Important conditions:**

- Applies only if the app and filter chain **actually require CSRF** on that endpoint; if matchers exclude it or API contracts differ, adjust expectations.
- `status().isForbidden()` is typical in illustrative setups, **not mandatory** for every framework or exception handler.
- Test environments may need proper security contexts, CSRF token repositories, and session setup.
- Confirm **data state remained unchanged** on rejection; HTTP status alone is insufficient.
- Builder syntax, bodies, and assertions vary by `spring-security-test` version; adapt to your actual API.

Never replace server validation checks with merely checking whether the frontend attached a CSRF header: the server must reject missing/invalid requests per policy.

### 14.2. Three quality gate tiers

| Tier | Risk-Based Required Tests | When to Block or Triage |
| --- | --- | --- |
| **SAST / Code Review** | No unjustified CSRF disabling; matchers and token flows reviewed | Defense changes on cookie-session endpoints |
| **Integration tests** | Valid, missing/bad tokens, privileges, expired sessions, replay if single-use | Positive baseline fails or negative check causes side effect |
| **Staging DAST** | Valid session, token refresh, actual outcomes, bounded scope/side effects | Setup/coverage fails, unverified finding, or inconsistent app behavior |

**Never allow automated scan jobs to disable CSRF protections** or use production sessions to bypass test failures. If single-use nonces cannot be automated yet, log a coverage gap and cover them with authorized browser/integration tests.

### 14.3. Store metadata without storing secrets

Record:

- Commit/build, Spring/Security versions, ZAP and rule/query pack versions.
- Endpoint/path pattern, method, role, and descriptive session state.
- Token header/field name, lifecycle type (per-session/per-flow/per-request), and issuance point.
- Baseline and negative outcomes, HTTP statuses, and server behavior.
- `SCAN_FAILED`, `COVERAGE_INCOMPLETE`, or `NEEDS_INVESTIGATION` states.
- Owner, issue, triage verdict, regression test, and rollback plan.

Never store `Set-Cookie`/`Cookie`, `Authorization`, raw CSRF tokens, OAuth codes, ID tokens, PKCE verifiers, signing secrets, or bodies containing personal data. If debugging forces retaining requests, apply approved redaction, access control, and retention limits.

## 15. Common Mistakes

| Mistake | Why It Fails | Remediation |
| --- | --- | --- |
| Treating every dynamic token as CSRF | Nonces, ETags, OAuth states, and signatures have different semantics | Check contract and validation site |
| Replaying old request and claiming “CSRF safe” on 403 | May be session, flow ID, concurrency, or authorization | Compare baseline under equal conditions; check side effects |
| Flagging reusable per-session CSRF tokens as bugs | Per-session tokens are validly reusable across POSTs | Assess unpredictability/binding; don't force single-use |
| Enabling `csrf.disable()` so ZAP can scan | Strips real protection from cookie-session apps | Fix test token retrieval; keep protection enabled |
| Checking only that a hidden input exists | Server might skip validation or session binding | Test missing/invalid tokens and server state |
| Assuming CORS always stops CSRF | Browsers can still send certain cross-site requests | Verify SameSite/token/origin policies per threat model |
| Storing tokens in query strings or reports | Leaks via logs, history, referrers, artifacts | Use safe transport channels and redact outputs |
| Sharing one cookie jar across roles | Mixes sessions and corrupts triage | Isolate profiles and test accounts |
| Generating a new `Idempotency-Key` per retry | Risks duplicate side effects | Keep the operation's key across retries per contract |
| Replaying consumed OAuth `code`/`state` | One-time or expired flows fail by design | Start a fresh login flow per protocol |
| Skipping side-effect checks | Status 200/403 may not reflect actual persistence | Inspect authorized fixtures/server state |
| Calling every 0-finding scan secure | Requests may be rejected before handlers | Report auth/token/coverage errors separately |
| Cranking up crawler concurrency | Nonces/flows and test data collide | Cap load and isolate state |
| Suppressing SAST rules because API looks stateless | Routes might still accept ambient cookies | Audit full auth paths and threat model |

## 16. Scenario Exercises

### Scenario A — CSRF token stays constant across multiple POSTs

A cookie-session Spring app issues a token upon loading a form. Two valid POSTs in the same session send the same token and both succeed.

**Question:** Is there enough evidence to report a CSRF flaw?

**Hint:** No. Under a **per-session synchronizer token** design, that is expected. Verify the token is unpredictable, validated, session-bound, and missing/invalid tokens are rejected, while reviewing adjacent defenses and scoped endpoints.

### Scenario B — ZAP gets 403 on every request

ZAP replays an email-change request captured earlier from a browser; it receives 403. Meanwhile, the browser session has timed out.

**Question:** Can you report “CSRF protection PASS”?

**Hint:** No. Fix **authentication/session setup**, obtain a fresh token, verify a passing baseline against the fixture, and only then test missing/wrong tokens. The 403 could stem from session loss or authorization; do not guess.

### Scenario C — Request carries both CSRF token and ETag

A PATCH endpoint requires `X-CSRF-TOKEN` and `If-Match`. ZAP mutates a business field using an old ETag and receives 412.

**Question:** Was CSRF tested validly?

**Hint:** Unverified. 412 normally reflects optimistic concurrency control. Fetch the fixture's fresh ETag/version, keep CSRF/session valid, and test CSRF separately.

### Scenario D — Single-use nonce while scanner retries

An action-verification flow issues a single-use `actionNonce`. The initial request succeeds, but the proxy replays the same request to fuzz inputs and gets rejected.

**Question:** Should we change the server or the test harness?

**Hint:** Never disable one-time checks. Each new operation must initiate a **valid flow** to acquire a fresh nonce from the official source; if testing retries of one operation, follow the retry contract. Record automation limits if unsupported.

### Scenario E — OAuth callback rejected

A tester replays an old `code`/`state` after login already completed and gets an authorization-code error.

**Question:** Is this an OAuth bug?

**Hint:** Do not jump to that conclusion. Authorization codes are normally single-use after exchange, and `state` binds to the transaction. To test, start a fresh flow with matching cookies/session, PKCE, and nonce where applicable; never disable checks.

### Scenario F — Rule flags `csrf.disable()` as HIGH

A Semgrep rule finds `http.csrf(csrf -> csrf.disable())` in Java. The team says the API uses bearer headers only, yet a filter also accepts session cookies on some routes.

**Question:** Should it be marked FP immediately?

**Hint:** No. Map every endpoint accepting cookies, session auth, and state changes; review security matchers and browser behavior. If cookie-backed routes lack defenses, real risk exists. Only if the architecture truly excludes ambient credentials across scope can the verdict reflect that evidence.

### Scenario G — Tokenless test returns 200

A POST without a CSRF token returns HTTP 200, yet the body is the login page and the fixture record did not change.

**Question:** Can we report a CSRF bypass?

**Hint:** No. Separate HTTP status from auth redirects/login HTML and verify session validity. The baseline with a valid token must actually reach the handler before testing tokenless variants.

### Scenario H — Token appears in URL

An SPA places the anti-CSRF token in `/change-email?csrfToken=...`, and the URL goes to an analytics service.

**Question:** What finding should be recorded and how should it be fixed?

**Hint:** Risk of **token leakage via URL/logs/analytics**. Verify token type, reusability, and data access; move transmission/validation to framework-supported headers/hidden forms, curb logging/referrer leakage, and handle exposed values per procedure.

## 17. Checklist for Safe Dynamic Token Handling

### Before testing

- [ ] ROE specifies hosts/paths, schedule, permissions, test accounts, and request caps.
- [ ] Side-effecting operations classified; only approved fixtures/rollbacks selected.
- [ ] Commit/build, framework, browser, ZAP/engine versions, and rulesets recorded.
- [ ] Cookie-session, bearer-header, OAuth/OIDC, and other client flows distinguished.
- [ ] Name, source, placement, and lifecycle identified for CSRF tokens/nonces/versions/signatures.

### During capture and replay

- [ ] Valid baseline passes under the same session/role/flow.
- [ ] Stale tokens/flow IDs never reused across requests when rotation is required.
- [ ] Valid per-session token reuse not mistaken for a flaw.
- [ ] Session expiry, authorization, CSRF, version, and input errors distinguished.
- [ ] Cookie jars never mixed across users, sessions, or test cases.
- [ ] Server defenses never disabled just to silence scanner errors.
- [ ] Where ZAP lacks dynamic parameter handling, approved harness used or gap documented.
- [ ] **Actual side effects** verified rather than status codes alone.

### With Spring, SAST, and CI/CD

- [ ] CSRF configs, matchers, sessions, and client headers/forms reviewed.
- [ ] SPA sends tokens cleanly matching Spring Security version and real lifecycle.
- [ ] Integration tests cover valid, missing/wrong tokens, permissions, and expired sessions.
- [ ] Single-use nonces/OAuth state/PKCE/concurrency tested per **exact contract**.
- [ ] Semgrep/CodeQL scoped accurately; findings and FP/FN verified.
- [ ] Parser/build/extraction, auth setup, and dynamic token handling failures reported separately.
- [ ] CI never exposes raw tokens/cookies/secrets in fixtures, logs, or uncontrolled reports.
- [ ] Owner, verdict, regression tests, and test data cleanup recorded.

## Key Takeaways

**Handling CSRF tokens, nonces, and per-request parameters is about managing transaction state properly—not replaying stale requests with swapped inputs.** CSRF tokens belong to threat models with auto-sent credentials and may be **per-session or per-request**. Anti-replay nonces, OAuth `state`/OIDC `nonce`, PKCE, idempotency keys, ETags, and signatures carry **distinct purposes, sources, and lifecycles**. With ZAP, first verify a **valid baseline**, right session/role, and official dynamic parameter extraction; only then run authorized variations while inspecting both server responses and side effects. Combine SAST (Semgrep, CodeQL), integration tests, and DAST to uncover real flaws, cut false alarms, document untested gaps, and preserve defenses instead of disabling them to make pipelines green.
