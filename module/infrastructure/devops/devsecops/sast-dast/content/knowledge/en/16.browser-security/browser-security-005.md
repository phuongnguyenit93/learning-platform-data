# CSRF on State-Changing Operations

A user logged into an application may simultaneously visit another website in the same browser. If that external page causes the browser to send a request to the logged-in application, certain **credentials attached automatically by the browser**—especially session cookies under browser policy—may be sent along with it. If the server checks only “does this request carry a valid session?” and executes a **state-changing operation** without adequate anti-forgery controls, the application may be vulnerable to **Cross-Site Request Forgery (CSRF)**.

This is an issue of **the origin of the requested action**, not merely identity authentication. User A is genuinely logged in; the server sees User A's real session. The weakness lies in the server lacking sufficient basis to distinguish an action initiated by User A's authorized UI/flow from an action an external web source tricked the browser into sending.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. It combines **SAST** analysis when reading Spring Security or JavaScript code with **DAST** observation of browser requests and **OWASP ZAP**, followed by recording evidence, classifying false positives, and designing anti-CSRF tests in **CI/CD**. Examples use strictly **authorized labs/staging**, test accounts, and synthetic data; never test data-mutating actions on real users or out-of-scope environments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the **necessary conditions** for a state-changing operation to carry CSRF risk and distinguish CSRF from **XSS, CORS, authentication, and authorization**.
2. Explain why browsers can automatically attach cookies/sessions to requests, and the roles and limits of `SameSite=Strict/Lax/None`, `Secure`, and `HttpOnly`.
3. Identify sensitive operations such as updating email, changing settings, transitioning order state, adding payment methods, or logging out; understand why **state-changing GETs** are a dangerous design flaw.
4. Compare **synchronizer CSRF tokens**, **signed double-submit cookies**, `Origin/Referer` checks, and **Fetch Metadata** as layered controls.
5. Configure and verify CSRF in Spring Security and in frontends using forms or `fetch()`.
6. Design **positive/negative controls** proving legitimate requests succeed while missing/invalid-token requests are rejected under an active session.
7. Interpret **ZAP**, **Semgrep**, and **CodeQL** results in context, distinguishing confirmed vulnerabilities from coverage gaps or overly broad alerts.
8. Integrate tests and evidence into CI/CD without corrupting data, leaking cookies/tokens, or claiming safety beyond tested scope.

## 2. CSRF Mechanics: Browser, Cookies, and State-Changing Actions

### 2.1. Request Model in a Typical Scenario

Suppose a lab application at `https://account.lab.example.test` uses a session cookie. A user is logged into the app; an external page in the same browser can trigger a navigation or form submission toward the app's URL. The browser decides whether to send cookies based on **cookie scope, `SameSite`, navigation type, HTTP method, HTTPS, and current policy**.

```mermaid
sequenceDiagram
    participant U as Test User
    participant X as Other Lab Page
    participant B as Browser
    participant A as Session-Based App
    U->>A: Valid login
    A-->>B: Set-Cookie session per policy
    U->>X: Open external page
    X->>B: Trigger request to state-changing endpoint
    Note over B: Browser decides whether to attach cookies
    B->>A: Request possibly carrying session cookie
    A->>A: Check session, origin/token, and permissions
    alt Missing CSRF control and cookie conditions met
        A-->>B: Operation may execute
    else Appropriate control present
        A-->>B: Reject or leave state unchanged
    end
```

Notable detail: the external page **does not need to read the session cookie** to issue the request. In certain contexts, the browser attaches the cookie automatically when policy permits. Therefore, `HttpOnly` (blocking JavaScript cookie reads) is vital against other risks, **but does not replace CSRF protection**.

### 2.2. Four Conditions to Analyze

| Condition | Specific Question |
| --- | --- |
| **Operation has side effects** | Does the endpoint change email, save settings, alter roles, create/cancel orders, transfer test funds, or delete records? |
| **Credentials are attached automatically** | Are cookies, HTTP auth, client certificates, or similar credentials auto-sent by the browser in this context? |
| **External source can trigger the request** | Can a browser generate a navigation/form/request matching the endpoint's method, media type, and constraints? |
| **Server lacks an adequate barrier** | Is there an anti-CSRF token, `Origin/Referer` verification, Fetch Metadata, and/or other suitable protection? |

If a decisive condition is **proven absent**, that specific CSRF hypothesis may not apply. However, qualify the conclusion to the **exact configuration and flow tested**, never generalizing “this API has no CSRF” for every client or auth method.

### 2.3. Email Change Example in a Test Environment

Suppose this endpoint uses a session cookie and has not yet enabled CSRF protection:

```http
POST /account/profile/email
Content-Type: application/x-www-form-urlencoded
Cookie: SESSION=<browser-managed cookie>

email=alice.new@example.test
```

For test account `alice`, this request updates the profile email. If the app checks only session and profile-edit permission while **failing to verify request origin or a CSRF token**, you must investigate whether another page can make a browser submit a similar form. Whether the cookie is actually sent still depends on **`SameSite` and browser environment**, so never conclude from the controller code alone.

For learning purposes, observe requests and state strictly across **two team-owned lab origins**; never craft test pages targeting real user accounts. Testing exists solely to verify barriers on authorized endpoints.

## 3. CSRF Is Not XSS, CORS, or Broken Authorization

| Mechanism | Nature | Appropriate Layer Control |
| --- | --- | --- |
| **Authentication** | Identifies caller/session | Valid session, login, token |
| **Authorization/BOLA** | Determines which resources the caller may touch | Server-side object owner, tenant, and role checks |
| **CSRF** | Prevents unintended web origins from abusing browser auto-attached credentials | Anti-CSRF token, origin checks, and cookie policy |
| **XSS** | Prevents untrusted data from executing as browser code | Contextual output encoding/safe DOM APIs, sanitizers |
| **CORS** | Controls cross-origin JavaScript access to resources under CORS protocol | Tight CORS allowlist; never expose credentials to arbitrary origins |
| **Clickjacking** | Prevents UI embedding/overlaying to trick user clicks | `frame-ancestors` and UI protections |

**A request with a valid session can still be CSRF** if the action did not originate from a server-permitted context. **A request with a valid CSRF token can still be BOLA** if the server fails to check resource ownership. Separate these two test categories.

### 3.1. Why CORS Is Not a Complete Anti-CSRF Mechanism

CORS governs **whether cross-origin scripts can read responses** and, for preflighted requests, whether the browser proceeds with the actual request. However, **standard HTML forms or “simple” requests can be sent by browsers** without permission to read the response. Thus, strict CORS does not prove the app blocks CSRF.

An app accepting only strictly checked JSON media types—rejecting simple form content types and disallowing arbitrary credentialed CORS—can make certain cross-origin scenarios harder. Even so, verify **actual parsers, routes, and every ingestion path**, rather than assuming “the API uses JSON so CSRF is impossible” as a universal rule.

### 3.2. XSS Can Undermine Many CSRF Controls

If an attacker can execute JavaScript **within the application's own origin** via XSS, that script can typically invoke APIs, read DOM-accessible tokens, or act as the user depending on policies and permissions. Consequently, **CSRF defense does not replace XSS defense**; fix XSS and output handling as separate layers.

### 3.3. CSRF Tokens Do Not Replace Authentication or Authorization

Anti-CSRF tokens should bind to the appropriate session/flow, yet **a valid token is not proof a user may modify someone else's record**. Enforce authentication, authorization, CSRF protection, business validation, and auditing together for sensitive operations.

## 4. HTTP Methods and Side Effects

### 4.1. GET Is Designed as a Safe Method by Semantics

By HTTP semantics, **safe** methods like `GET` retrieve data rather than requesting application state changes. A `GET` controller that accidentally sends emails, cancels orders, or updates settings is a pattern needing review; browsers, crawlers, prefetchers, and tools can trigger URLs without intentional user confirmation.

Faulty model example:

```java
@GetMapping("/orders/{id}/cancel")
public String cancel(@PathVariable long id, Principal principal) {
    orderService.cancelForUser(id, principal.getName());
    return "redirect:/orders";
}
```

The issue is not just **a missing token**: **designing `GET` with side effects** expands accidental activation surfaces. Use a state-changing operation with an appropriate HTTP method, authorization, business constraints, CSRF protection when auto-attached credentials apply, and regression tests.

### 4.2. POST/PUT/PATCH/DELETE Need Context-Appropriate Protection

In cookie-session web apps, `POST`, `PUT`, `PATCH`, and `DELETE` typically represent state-changing requests. Spring Security CSRF protection normally applies by default to **non-safe methods** when enabled.

Converting a side-effecting `GET` to `POST` **is necessary but insufficient**. An HTML form can submit `POST` under browser-permitted conditions, so cookie-authenticated endpoints still require proper barriers. Likewise, a `PUT`/`DELETE` API is not immune to CSRF merely because standard HTML forms cannot send those methods directly: method overrides or other mechanisms may exist, so inspect how routes are invoked.

### 4.3. Redirect After POST

The **Post/Redirect/Get** pattern prevents duplicate form submissions on browser refresh; the server processes `POST` and issues an appropriate redirect to a result page. However, **redirects do not prevent CSRF**. Token/origin verification must execute **before any side effect**, not after DB writes or before rendering results.

### 4.4. Inventory of Sensitive Operations

| Category | Examples | Evidence to Look For |
| --- | --- | --- |
| Profile | Changing email/phone/address | Who may edit, session, CSRF token, audit |
| Account | Changing password, linking SSO, enabling MFA | Re-auth where needed and CSRF defense, no secret leaks |
| Business | Creating/canceling orders, updating cart, approving requests | Owner/tenant, valid state, side effects |
| Admin | Creating users, editing roles, changing configuration | Role, action confirmation, CSRF protection |
| Payments | Adding methods, initiating/finalizing transactions | Sandbox tests, idempotency, separate confirmation |
| Session | Logout or changing session state | Logout CSRF protection per product requirements |
| Upload/delete | Uploading, deleting documents | Object authorization, CSRF, content controls |

An endpoint may **not write to a DB** yet still cause side effects, such as sending emails or pushing queue messages. When building a CSRF inventory, inspect **actual business behavior** instead of searching solely for `repository.save()`.

## 5. Understanding Cookie `SameSite`: Risk Reduction, Not an Absolute Guarantee

### 5.1. Distinguishing Origin and Site

**Origin** consists of scheme, hostname, and port. **Site** in modern cookie policy depends on scheme and registrable domain as defined by browsers; two subdomains can be **different origins yet the same site**. For example:

```text
https://app.example.test       ↔ https://help.example.test
different origins              potentially same site

https://app.example.test       ↔ https://external.example.org
different origins              different sites
```

Because of this, `SameSite` is not an “exact-origin-only” filter. If an organization hosts multiple subdomains, a less-trusted or third-party-managed subdomain must be treated as a threat factor **even when cookies carry `SameSite=Lax/Strict`**, depending on request type and server controls.

### 5.2. Three `SameSite` Values to Know

| Attribute | General Meaning | Notes for CSRF Evaluation |
| --- | --- | --- |
| `SameSite=Strict` | Strongly restricts cookies on cross-site requests | Can affect external navigation or login flows from other sites |
| `SameSite=Lax` | Cookies sent on many same-site requests and certain **top-level cross-site navigations using safe methods** | Insufficient to excuse state-changing `GET` endpoints |
| `SameSite=None; Secure` | Allows cookies in suitable cross-site contexts subject to browser policies; requires `Secure` in modern browsers | Does not reduce CSRF risk itself; server controls required |

Browser details vary by version, particularly when a cookie **omits `SameSite`** and the browser applies a Lax-like default or temporary grace windows for newly set cookies on certain top-level `POST`s. **Do not assume from defaults that every cross-site `POST` is blocked**; document exact browser, cookie policy, navigation type, and observed results.

### 5.3. Other Cookie Attributes

- `Secure` restricts cookie transmission to appropriate HTTPS connections; it does not verify action origin.
- `HttpOnly` prevents JavaScript from reading cookie values via APIs like `document.cookie`; browsers can still send cookies automatically when policy permits.
- `Domain` and `Path` define cookie scope; they are not authorization boundaries.
- Supported prefixes such as `__Host-` tighten cookie scope when used properly, but **do not replace CSRF tokens**.
- OAuth/SSO cookies may need different policies than app session cookies; inspect permitted login/callback flows.

### 5.4. Inspect Cookies at Runtime

SAST reading a `Set-Cookie` line cannot confirm how reverse proxies, gateways, or the browser ultimately handled it. DAST/browser tests should observe **cookie attributes, origins, redirect chains, and requests actually carrying cookies** in the lab; never publish raw cookie values in documents or logs.

## 6. Anti-CSRF Defenses: Combining Server-Side and Browser Policies

### 6.1. Synchronizer Token Pattern

The application generates an **unpredictable value** bound to the session or appropriate auth context, embeds the token into legitimate forms/pages/frontend flows, and validates it upon receiving state-changing requests. A token must not be accepted merely because it “looks like a token”; verify its binding and lifecycle.

```mermaid
sequenceDiagram
    participant B as Test User Browser
    participant S as Server
    B->>S: GET form in valid session
    S-->>B: Form with CSRF token
    B->>S: POST action + session cookie + CSRF token
    S->>S: Verify session, permissions, token, and business logic
    alt Valid token, authorized permissions
        S-->>B: Execute action
    else Missing or invalid token
        S-->>B: Reject before changing state
    end
```

**Proper test method:** keep the session authenticated, compare a `POST` **with a valid token** against an identical `POST` **missing or holding an invalid token**, and assert data invariants. If every request returns 401 due to missing login, you **have not tested CSRF**.

### 6.2. Double-Submit Cookies and Signed Tokens

In designs that do not store CSRF tokens in server sessions, the browser receives a CSRF cookie and sends the same value in a separate form field or header. Under double-submit, **do not compare two unbound random strings**; use an unforgeable structure, typically a **signed double-submit token bound to the session** or framework-recommended equivalent.

Do not confuse session cookies with **CSRF token cookies**: some frontends read CSRF tokens to populate headers, so the CSRF cookie may be readable by JavaScript in authorized setups. That design choice **never implies removing `HttpOnly` from authentication session cookies**.

### 6.3. Origin and Referer Checks

Servers can compare `Origin` or, under specific conditions, `Referer` against an allowed origin list and application design. This is a useful defense layer, particularly for state-changing endpoints, provided the implementation accounts for:

- which headers supported browsers/clients send in context;
- which reverse proxies/`Forwarded` headers are trusted;
- permitted schemes, hosts, and ports in origins;
- cases where headers are absent or stripped by privacy policies;
- valid paths involving SSO, subdomains, mobile apps, or server-to-server APIs.

Missing headers must not be treated as “trusted” by default. Equally, rejecting every request lacking `Origin` **must be tested against legitimate clients**. Define fail-closed rules suited to the product without using deceptive partial-hostname regexes.

### 6.4. Fetch Metadata

Headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` signal the browser context issuing a request. Gateways/servers can use them to **block unwanted cross-site requests** per policy.

However, this is **defense-in-depth**, not proof every browser/client sends these headers or that an endpoint can drop CSRF tokens. Account for browser support differences, cross-origin same-site requests, and non-browser clients; test actual behavior rather than header existence alone.

### 6.5. Measures That Are Not Substitutes

| Measure | What It Can Do | Why It Is Insufficient |
| --- | --- | --- |
| Session check | Knows who is authenticated | Does not prove they intentionally triggered the action |
| Role check | Blocks out-of-privilege actions | Actions **within the victim's privileges** can still be forged |
| `HttpOnly` | Protects cookie from direct JS reads | Browser can still attach cookies automatically |
| Strict CORS | Restricts cross-origin script reads and some requests | HTML forms/navigations can still send requests when permitted |
| `SameSite` | Reduces some cross-site auto-sent cookies | Does not protect every context, notably side-effecting GETs and same-site cross-origin |
| `Content-Type` check | Blocks unexpected media types | Must inspect all routes/clients; does not replace tokens when cookies auto-send |
| CAPTCHA or modal | Adds friction to certain operations | Not a universal anti-CSRF model |
| Checking `POST` only | Identifies non-safe method | `POST` can still be forged without barriers |

## 7. Checking CSRF in Spring Security

### 7.1. Role of `SecurityFilterChain`

In Spring Security applications using session cookies, CSRF protection is typically enabled by default in standard web configs; for custom security configurations, **verify the actual filter chain and ignored paths**.

Illustrative configuration in modern Spring Security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());
        return http.build();
    }
}
```

This snippet describes only a lab app with form login and CSRF protection; real projects require route policies, session management, logout, error handling, Spring Security version specifics, and client integration. **Do not interpret it as a complete security configuration.**

### 7.2. Avoid Disabling CSRF Globally Just Because an API Returns JSON

Configuration pattern needing audit:

```java
// Signal to investigate only; not recommended to copy.
http.csrf(csrf -> csrf.disable());
```

**Disabling CSRF is not automatically a vulnerability in every architecture.** A truly stateless API—accepting zero browser-attached credentials and accepting only client-attached header tokens in a controlled flow—has a different threat profile than a cookie-session app. However, if the same app still accepts session cookies for side-effecting `POST`s, global CSRF disabling is a risk indicator requiring thorough verification.

Never assume `SessionCreationPolicy.STATELESS` stops browsers from sending cookies or eliminates auto-attached auth. Inspect **filter chains, authentication mechanisms, cookie behavior, and actual endpoints**.

### 7.3. Thymeleaf Forms and Hidden Tokens

In Spring MVC/Thymeleaf apps, state-changing forms must transmit tokens per active Spring Security configuration. Example showing token binding if `_csrf` is exposed in the model:

```html
<form method="post" th:action="@{/account/profile/email}">
  <label for="email">New email (test account)</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
```

In certain Spring MVC/Thymeleaf integrations, hidden tokens are injected automatically by the framework. **Do not blindly duplicate them**; inspect rendered HTML and requests in DevTools/ZAP to ensure a valid token is sent under the right parameter name. Also verify tokens are not leaked into logs, URLs, or public shares.

### 7.4. Frontend SPAs Using `fetch` and CSRF Tokens

When an app uses cookie sessions with a JSON API, the frontend normally obtains the token from an **application-trusted source** (e.g., HTML/meta tag or dedicated token endpoint) and sends it in the expected header:

```javascript
// Illustrative example: token obtained via a server-designed flow.
async function updateEmail(newEmail, csrfToken) {
  const response = await fetch('/api/profile/email', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-TOKEN': csrfToken
    },
    body: JSON.stringify({ email: newEmail })
  });
  if (!response.ok) {
    throw new Error('Request rejected or failed');
  }
  return response.json();
}
```

**Note:** CSRF header name, token source, rotation timing, token repository, and how Spring Security decodes/compares tokens vary by configuration. Newer Spring Security releases include deferred token handling and SPA-specific token handlers requiring explicit setup. Never assume simply sending `X-CSRF-TOKEN` on the frontend matches every backend.

If using `CookieCsrfTokenRepository.withHttpOnlyFalse()` for an SPA, understand it intentionally lets JavaScript read the **CSRF cookie**; do not treat this as universally ideal, and **never do the same for authentication session cookies**. Under XSS, JS-accessible tokens can be misused, so DOM and script security remain essential.

### 7.5. Filter Chains, Excluded Routes, and Unsafe Methods

When reviewing source code, verify:

- Are there **multiple `SecurityFilterChain` beans**; which chain matches critical endpoints?
- Which paths are affected by `csrf.disable()` or `ignoringRequestMatchers(...)`?
- Do controllers have side effects on `GET` or method-override routes?
- Do server-to-server webhook endpoints use dedicated signature/auth verification, and are their exclusions intentional and narrow?
- Do servlet/MVC tests run the real filter chain with accurate session/CSRF state?
- Does `permitAll()` cause reviewer confusion? **Allowing route access does not disable CSRF checks.**

**Never disable CSRF across the entire API just to make a webhook `POST` work.** When exclusions are genuinely required for server-to-server requests, narrow the matcher, verify dedicated authentication, and keep approval records.

## 8. How to Test CSRF Safely: Positive and Negative Controls

### 8.1. Build a Condition Matrix

For a synthetic email update on staging:

| Case | Authentication | CSRF Token | Data / Action | Expected |
| --- | --- | --- | --- | --- |
| **P1 — Positive control** | Valid Alice | Valid session token | Change test email A→A2 | Permitted if authz and validation pass |
| **N1 — Missing token** | **Same Alice session** | Omitted | Change A2→A3 | Rejected before state changes |
| **N2 — Invalid token** | **Same Alice session** | Invalid value | Change A2→A3 | Rejected, state unchanged |
| **N3 — Guest** | No session | None | Change email | Rejected, but **insufficient alone to prove CSRF** |
| **N4 — Wrong privilege** | Valid Bob | Valid Bob token | Try changing Alice's data | Rejected by authz; tests BOLA separately |
| **R1 — Regression** | Valid Alice | Fresh valid token | Another valid update | Still works after adding protection |

The goal is separating the **authentication gate**, **CSRF gate**, and **authorization gate**. If N1 returns 401 due to an expired session, mark **`AUTH_SETUP_FAILED`**, not proof of CSRF defense.

### 8.2. Preserve Fixtures and Data Invariants

All cases use synthetic accounts and emails. After P1, verify DB/audit reflects exactly one valid change. For N1/N2, verify **zero side effects**: no email change, no real verification email sent, no unexpected queue/job created.

For hard-to-reverse endpoints, use a sandbox or **controlled test double**. Never trigger real payments, real SMS, or account lockouts just to test CSRF.

### 8.3. Verify Both Response and State

Never treat HTTP `403` alone as PASS: it could come from CSRF, authorization, WAF, invalid token, or broken setup. Record:

```text
Run ID:
Build/commit:
Endpoint + method:
Test account/role/tenant:
Session canary result:
CSRF case (positive/missing/invalid):
HTTP status and response type:
State before and after:
Server evidence identifying rejection layer (if available):
Result: confirmed defense | missing control | setup failure | needs review
```

Responses or logs may contain emails, cookies, session IDs, or real CSRF tokens; reports must **redact secrets**, referencing run IDs and fixture labels instead of raw captures.

### 8.4. Cross-Origin Testing with Two Lab Pages

To verify **browser automatic cookie attachment under `SameSite`**, use two **owned and authorized** lab origins within a single test browser profile. Have the second page issue a **harmless synthetic action** designed strictly for the lab, then check:

1. Was the cookie attached in that context?
2. Did the endpoint reject missing token / invalid `Origin`?
3. Did any unintended state change occur?
4. Did a login redirect, CORS error, preflight, or browser restriction stop the request from being sent?

If the request never reached the backend due to `SameSite` or browser policy, that is **evidence of the tested browser condition**, not proof the server validates CSRF tokens. Supplement with direct N1/N2 tests using a valid session to verify the server layer.

## 9. Testing CSRF with OWASP ZAP

ZAP observes proxy traffic and offers features for detecting/handling **anti-CSRF tokens** depending on version and add-ons. However, a report showing “no CSRF alerts” does not prove every state-changing form and API is protected.

### 9.1. Discovery and Verification Workflow Using Real Traffic

1. **Confirm scope and authorization:** only authorized staging apps, endpoints, roles, synthetic data, and actions. Exclude real payments, real emails, real user resets, and out-of-scope systems.
2. **Route browser through ZAP proxy:** use a dedicated lab browser profile; verify login and business requests appear in **History** under the target host.
3. **Establish a positive control:** log in normally and perform a safe test state change; observe the request, method, and anti-CSRF token transmission.
4. **Verify session:** a server canary confirms the expected account/role/tenant and ensures the endpoint did not redirect to login.
5. **Cross-check controls:** inspect cookie attributes, form/header tokens, Spring Security filters, Origin/Fetch Metadata policies, and business authorization.
6. **Run negative controls in lab:** using the **same valid session** and synthetic data, send equivalent requests **without a token** or with an invalid token per contract; inspect response and state.
7. **Record scoped results:** specify endpoint, method, role, session, verified controls, state deltas, and untested items.
8. **Postflight:** clean up fixtures, revoke sessions, verify app health, and protect ZAP session/HAR files from exposing cookies/tokens.

A request appearing in ZAP History **does not prove** it was tested for CSRF. History proves only **the request traversed the proxy**; security testing requires **controls and state verification**.

### 9.2. When ZAP Automatically Handles Anti-CSRF Tokens

Some tool features detect tokens and **refresh/inject valid tokens** so the scanner can pass validation and reach downstream logic. While helpful when scanning for other bug classes, note two caveats:

- Requests where the scanner auto-injected a **valid token** are not “missing-token” negative tests.
- If the tool fails to recognize custom token names/headers, requests may hit `403` before reaching controllers, leaving downstream injection scans with **insufficient coverage**.
- If test requests reuse expired tokens, the scanner may confuse “app blocks everything” with “CSRF protection verified”.
- Tokens may rotate and bind to sessions; reusing account A's token in session B must be evaluated accurately per app design.

Distinguish **tooling options that keep requests valid for other scans** from **intentional missing/invalid-token tests to verify CSRF**. Never toggle tool options without documenting their impact on tests.

### 9.3. Prevent Spiders or Active Scans from Causing Unintended Side Effects

When cataloging state-changing routes, check for side-effecting `GET` links, `POST` forms, uploads, deletes, webhooks, and admin buttons. Crawlers can hit unsafe URLs in poorly designed apps; active scans can submit many requests mutating fixtures.

Before scanning:

- add dangerous or unplanned mutating routes to **exclusions**;
- cap HTTP methods, request rate, concurrency, and total count to staging capacity;
- use least-privilege test accounts and resettable data;
- define **stop/abort policies** tied to health, data integrity, and host scope;
- prevent scans from following redirects into out-of-scope IdPs/SSO providers.

Never equate “passive scanning is non-intrusive” with “manual browser clicks through the proxy are harmless”: UI actions performed by the tester still send state-changing requests.

### 9.4. Evidence Matrix When Reading ZAP Reports

| ZAP Signal | Calibrated Interpretation | Verification Step |
| --- | --- | --- |
| `POST` contains a field named `_csrf` | Form submits a token-like field | Does the server validate authenticity and session binding? |
| `403` returned when token omitted | Some rejection occurred | Was session still valid? Was 403 from CSRF, role, CSRF filter, or WAF? |
| No token in a request | Worth investigating | Does endpoint use cookie auth or Bearer? Are Origin/Fetch Metadata/other controls active? |
| `POST` 200 with token | Valid flow likely works | Did state update properly for expected user/tenant/role? |
| `POST` 200 without token | High-priority suspicion | Was token sent in another header/cookie? Did state actually change? |
| ZAP shows no CSRF alerts | No matching findings in tested scope | Were negative controls and browser coverage executed? |
| Scanner receives login 200 | Session may be invalid | Check final URL, canary, response HTML, and History |
| State-changing routes missing | No runtime evidence | Use API specs, UI journeys, or fixture tests for discovery |

## 10. SAST Analysis: From State-Changing Routes to CSRF Defenses

**Semgrep** and **CodeQL** help locate configuration patterns and code paths needing audit. Yet CSRF depends on **browser + credentials + request origin + server policy**; inspecting one `POST` controller alone cannot confirm a vulnerability.

### 10.1. Sources, Actions, and Controls to Trace

```text
Browser or HTTP client sends request
  ↓
Cookie/session/Bearer attached by browser or client per mechanism
  ↓
Spring Security filter chain / proxy / CSRF token verification
  ↓
Authentication + authorization
  ↓
@PostMapping / @PutMapping / @DeleteMapping controller
  ↓
Service causes side effect / DB / email / queue
```

Analysis must answer: **which paths require tokens**, **which paths are excluded**, **whether credentials are browser auto-attached**, and **which operations actually mutate state**. Never ignore the filter chain just because a controller lacks an explicit `verifyCsrf()` call.

### 10.2. Semgrep: Illustrative Rule Finding Disabled CSRF

Example **reference rule to test against your project's Semgrep version**:

```yaml
rules:
  - id: review.java.spring-csrf-disabled
    languages: [java]
    severity: WARNING
    message: >
      Audit where CSRF protection is disabled; cross-check auth
      mechanism, filter chain, and state-changing endpoints.
    pattern-either:
      - pattern: $HTTP.csrf().disable()
      - pattern: $HTTP.csrf($CSRF -> $CSRF.disable())
```

This is a **filter to locate review candidates**, not a CSRF prover. Rule authors must verify parser compatibility, versions, and real config idioms, expanding patterns for custom security DSLs or method wrappers.

If the app is a truly stateless API accepting only client-attached Bearer tokens, a `csrf.disable()` hit may not represent a CSRF vulnerability. Conversely, with **multiple `SecurityFilterChain` beans** where one chain serves cookie-authenticated `POST`s without CSRF, a narrow rule can under-report or over-report.

### 10.3. Evaluate CSRF Exclusions by Scope

Example:

```java
// Pattern requiring audit: which endpoints does the exclusion cover?
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/integrations/webhook"));
```

Do not immediately conclude the webhook route is CSRF-vulnerable for lacking a token. If the webhook is **server-to-server** using proper signature verification, cookie-free auth, and separate controls, the exclusion may be intentional. However, if the matcher is overly broad and sweeps in session-authenticated user state-changing endpoints, risk emerges. Compare **matcher**, **filter chain**, **actual credentials**, and **webhook verification**.

### 10.4. CodeQL and Limits of Static Modeling

CodeQL analyzes framework configurations, call graphs, and dataflows according to queries/libraries present in the environment. Never assume the active query pack **proves CSRF status for every Spring route**, nor models all reverse proxies, browser policies, sessions, and SSO flows.

When reviewing CodeQL results:

1. Read the **rule/query ID**, severity, path/call chain, and hypothesis.
2. Verify whether the Spring Security filter chain, controllers, and routes were actually extracted/analyzed.
3. Check whether authentication uses cookies or client-sent `Authorization` headers.
4. Verify server defenses: tokens, `Origin`, Fetch Metadata, or context-justified exclusions.
5. Cross-check runtime behavior on staging with synthetic data; never close a finding just because a guest `POST` returned 401.

If the scanner failed to extract security config or skipped the frontend, document a **coverage gap**, never interpreting “0 alerts” as proof of zero CSRF.

### 10.5. Patterns Commonly Causing SAST False Negatives

| Code or Architecture | Why Scanner May Miss It | What to Supplement |
| --- | --- | --- |
| Multiple `SecurityFilterChain`s and dynamic matchers | Fails to resolve which chain governs a route | Review matchers and integration tests |
| `GET` route mutating state in service layer | Rule targets only `@PostMapping` | Analyze service calls and side effects |
| CSRF token enforced at API gateway | App SAST lacks gateway configuration visibility | Gateway evidence and runtime tests |
| Custom security filters | Tool lacks models for proprietary filters | Code review and session tests |
| Frontend uses cookie auth while backend looks stateless | Browser auto-attached cookies unseen in controller | Check `Set-Cookie` responses and runtime traffic |
| Method override or RPC actions | URL/method hides state mutation | Inspect API contract and business logic |

## 11. Tokens, Cookies, and APIs: Cases Requiring Careful Classification

### 11.1. Cookie Sessions in SPAs and REST Backends

JSON APIs **still require CSRF protection** when browsers attach authentication cookies automatically. CORS and JSON media types provide partial barriers but should not be the sole reason to drop protection.

If an app shares cookie sessions across HTML forms and `fetch()`, audit **the entire filter chain**, ensure tokens reach the frontend safely, verify transmission on state-changing requests, and test both browser and backend.

### 11.2. Bearer Tokens Explicitly Attached by JavaScript

An architecture using `Authorization: Bearer ...` where JavaScript explicitly retrieves and attaches the token—without the server accepting any auto-attached cookie/session—has a **different traditional CSRF profile**. Another site cannot automatically make the browser attach an `Authorization` header like a session cookie. Still, verify:

- whether any endpoint **still accepts cookies**;
- whether CORS lets unexpected origins send custom headers with credentials;
- where tokens are stored and what **XSS/token theft** risks exist;
- whether refresh tokens or SSO sessions rely on auto-sent cookies;
- whether logout, email change, or account-linking routes follow special flows.

Never move from cookie sessions to `localStorage` tokens **just to skip CSRF** while ignoring XSS risks. That is an architectural trade-off requiring threat modeling across multiple risks.

### 11.3. Basic Authentication, Client Certificates, and Other Auth

Any auth mechanism that browsers may automatically resend in certain contexts must be evaluated for CSRF under real behavior. Never assume “no cookies means no CSRF” while another auto-attached credential exists. Verify **browser, server, redirects, request source, and applicable policies**.

### 11.4. Webhooks and Server-to-Server Clients

Webhooks naturally do not use CSRF tokens: webhook senders are not browsers holding user sessions. Protect them with signatures/HMAC or appropriate authentication, anti-replay, network controls, and validation. An overly broad CSRF exclusion remains dangerous, yet **lacking a CSRF token on a webhook is insufficient to report CSRF**.

### 11.5. Never Put CSRF Tokens in URLs

Placing CSRF tokens in query strings exposes them in browser history, access logs, referrers, and observability tools. Use framework hidden fields for HTML forms and headers or backend-designed channels for APIs. Tokens must be unpredictable, bound to the right session, and kept out of logs/traces.

## 12. Writing Spring MockMvc Tests to Verify Controls

A meaningful test suite proves **an authorized operation succeeds** and **the same operation fails when the CSRF token is invalid or absent** while authentication remains active.

### 12.1. Lab Controller Pattern

```java
@Controller
class ProfileController {

    private final ProfileService profileService;

    ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PostMapping("/account/profile/email")
    String changeEmail(@RequestParam String email, Principal principal) {
        profileService.updateEmail(principal.getName(), email);
        return "redirect:/account/profile";
    }
}
```

This illustrates the handler path; `ProfileService` must enforce real business policies and validation. To test CSRF, the real Spring Security filter chain must be active in the test context.

### 12.2. Positive Test with Valid Token

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProfileCsrfTest {

    @Autowired
    MockMvc mvc;

    @Test
    void validCsrfAllowsAuthorizedUpdate() throws Exception {
        mvc.perform(post("/account/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "alice2@example.test"))
           .andExpect(status().is3xxRedirection());
    }
}
```

JUnit, MockMvc, and Spring Security Test imports are omitted for clarity; requires `spring-security-test`, a runnable test app, and matching `alice`/service fixtures. `with(csrf())` supplies a MockMvc test token and **does not simulate a real cross-site browser**.

### 12.3. Negative Tests with Missing or Invalid Tokens

```java
@Test
void missingCsrfRejectsUpdate() throws Exception {
    mvc.perform(post("/account/profile/email")
            .with(user("alice"))
            .param("email", "alice3@example.test"))
       .andExpect(status().isForbidden());
}

@Test
void invalidCsrfRejectsUpdate() throws Exception {
    mvc.perform(post("/account/profile/email")
            .with(user("alice"))
            .with(csrf().useInvalidToken())
            .param("email", "alice3@example.test"))
       .andExpect(status().isForbidden());
}
```

These helpers come from Spring Security Test. When applying them, verify the **right security chain is active—do not disable filters in MockMvc**—and ensure 403 does not stem from another cause. Stronger tests also assert the **service was not invoked** or **DB/fixture state stayed unchanged** in both negative cases.

### 12.4. A 403 Alone Does Not Prove CSRF

In tests, if `with(user("alice"))` is misconfigured, the route requires another role, or business state disallows the action, 403 might not come from the CSRF filter. Ensure:

1. the positive control with a valid token **succeeds for the exact same account and fixture**;
2. negative controls alter only the token without **changing identity or payload validity**;
3. state stays unchanged when tokens are missing/invalid;
4. the intended security filter chain is active;
5. where needed, logs or test doubles confirm the rejection layer.

Never assume MockMvc tests check `SameSite`: cookie policy is **browser behavior**, requiring dedicated lab browser tests.

## 13. Mapping CSRF Across Roles, Origins, and States

### 13.1. Sample Coverage Matrix

| Endpoint / Operation | Credential | Session Check | Positive Control | CSRF Negative | Cross-Site Browser Check |
| --- | --- | --- | --- | --- | --- |
| `POST /account/profile/email` | Session cookie | Alice with valid role | Yes, synthetic data | Missing/invalid token blocked | Yes, two-origin lab |
| `POST /orders/{id}/cancel` | Session cookie | Owner of ORDER-A | Only in `CREATED` state | Missing token blocked | Yes, avoid real routes |
| `POST /admin/users` | Test admin cookie | Dedicated admin role | Create synthetic user | Invalid/missing token blocked | Only if authorized |
| `POST /api/cart/items` | SPA cookie | Customer | Add synthetic item | Invalid header token | Yes, verify credentials/CORS |
| `POST /integrations/webhook` | Server-to-server signature | No user cookie | Valid sandbox webhook | CSRF token not primary oracle | Test signature/anti-replay separately |
| `GET /account/logout` | Cookie | Design review required | Should not cause side effects on `GET` | Fix design if logout via `GET` | Check navigation behavior |

Never label every row “CSRF tested” just because URLs were scanned. Separate **route observed**, **session verified**, **token negative tested**, **state integrity confirmed**, and **browser `SameSite` observed**.

### 13.2. Conditions That Invalidate a Test

A CSRF test request can fail before reaching CSRF checks due to:

- expired token/session causing 401 or 302→200 login page;
- nonexistent resource or ownership mismatch for test user;
- business state no longer permitting mutation;
- omitting CSRF token **simultaneously** with missing required fields, obscuring rejection cause;
- WAF/rate limiter returning a block page;
- request bypassing ZAP proxy, hitting a mock, or serving from cache;
- browser blocking cookie via `SameSite`, making the server see an anonymous request.

Fix the fixture/setup and classify as **`NOT_TESTED`/`INCOMPLETE`**, never prematurely marking “CSRF protected”.

### 13.3. Multi-Dimensional Coverage

A metric such as “8/10 state-changing endpoints tested without tokens” is meaningful only if those 10 endpoints are a **well-defined scope** by route, method, and role, and each of the 8 tested endpoints had a **passing positive control**, valid session, negative control, and state-integrity check.

```text
Scope: 10 cookie-authenticated state-changing operations
Validated baseline: 9/10
Valid missing/invalid-CSRF negative tests: 8/10
Cross-origin browser behavior observed: 5/10
Untested: 1 missing fixture, 1 missing authenticated session
Confirmed weaknesses: reported individually with evidence
Overall: PARTIAL COVERAGE, not "application is 80% secure"
```

Never turn coverage percentages into a “security score”. Untested endpoints can carry higher risk than numerous low-risk tested routes.

## 14. Reading Findings and Handling False Positives and False Negatives

### 14.1. Finding: “Form Missing CSRF Token”

An SAST or DAST rule inspects a `POST` form and finds no hidden token. Do not jump to conclusions:

- The form may submit a token via an **HTTP header** attached by frontend JS.
- An integration might inject the token dynamically at runtime into the DOM.
- The endpoint may not rely on auto-attached credentials.
- A gateway/filter may enforce origin checks.
- A token exists under a custom name unrecognized by the scanner.

To conclude, inspect actual requests, credential mechanisms, filter chains, and **negative controls**. If a cookie-authenticated request without a token still produces side effects from an authorized external test origin, you have credible evidence of a weakness.

### 14.2. Finding: “CSRF Protection Disabled”

SAST flags `http.csrf(csrf -> csrf.disable())`. Answer:

| Question | If Unanswered, What Conclusion Applies? |
| --- | --- |
| Which endpoints does this chain match? | Configuration scope undetermined |
| Do endpoints mutate state? | Side effects undetermined |
| Does browser auto-attach server-accepted credentials? | CSRF applicability undetermined |
| Are Origin/Fetch Metadata/tokens checked at another layer? | Barrier unverified |
| Can requests succeed with valid context on staging? | Runtime behavior unverified |

A truly stateless API can make the rule a **false positive for that specific CSRF hypothesis**, backed by architectural and request evidence. Conversely, dismissing it as a false positive because a guest `POST` returned 401 is **unfounded**.

### 14.3. False Negatives: CSRF Missing from Reports

Common causes:

- scanner crawls only `GET`s and lacks forms/`POST`s that mutate state;
- ZAP sees only the login page due to missing user/session setup;
- tool auto-injects valid tokens and never tries missing-token requests;
- state-changing actions live behind SPA events or multi-step workflows;
- tool does not model cookies/`SameSite` or custom `Origin` policies;
- side-effecting `GET` routes are skipped because the tool assumes `GET` is read-only;
- dynamic forms or missing role/state fixtures prevent rendering.

**No alerts ≠ no CSRF.** Record a **coverage gap** and add authorized targeted tests.

### 14.4. Evidence That Increases Confidence

Confidence in a CSRF assessment rises when:

1. **Positive control** on the cookie-authenticated endpoint mutates test state.
2. Under the **same session and business state**, missing/invalid-token behavior is verified.
3. `Origin`/Fetch Metadata headers and gateway rules are cross-checked in context.
4. Lab browser, under observed `SameSite` policy, sends the cross-site request per model.
5. Before/after state proves whether side effects occurred; request IDs/traces clarify execution.
6. Other policies rejecting prior to the endpoint or broken mocks/fixtures are ruled out.

Confidence that **token checking works** differs from confidence about **cross-site browser exploitation**. A MockMvc missing-token 403 proves the server layer works in that config; it does not prove every browser/route or `SameSite` case.

### 14.5. What a Finding Report Should Contain

```text
Finding ID / CWE (if applicable):
Route, method, source/action, and side effect:
Commit / artifact / environment:
Client authentication (cookie/auto credentials/Bearer):
Role, tenant, fixture, and workflow state:
Observed cookie SameSite/Secure/Domain/Path:
Server CSRF/token/Origin/Fetch Metadata policy:
Positive control result:
Missing-token and invalid-token controls:
Cross-origin browser observation (if any):
Response status/content type and state before/after:
Semgrep/CodeQL rule IDs, ZAP history reference:
Confirmed observations:
Assumptions / untested contexts:
Confidence (separate rationale) / severity / priority:
Fix owner / regression test / retest:
Secrets: redacted or not collected
```

Never attach raw CSRF tokens, session cookies, or passwords to tickets. For ZAP History/HARs, share only sanitized artifacts under ACLs and retention limits.

## 15. Integrating Anti-CSRF Verification into CI/CD and Controlled DAST

### 15.1. Complementary Verification Layers

```mermaid
flowchart TD
    A[Pull request / commit] --> B[SAST: Semgrep / CodeQL]
    A --> C[Spring Security unit / MockMvc tests]
    B --> D[Review filter chain, exclusions, state-changing routes]
    C --> E{Positive & negative controls pass?}
    E -->|No| F[Fail test / fix security config]
    E -->|Yes| G[Deploy staging with synthetic data]
    G --> H[Browser login & auth canary]
    H --> I[Observe cookie, SameSite, origin]
    I --> J[ZAP passive + targeted authorized validation]
    J --> K[State integrity / health / coverage checks]
    K --> L[Triage, report, retest]
    D --> L
```

SAST highlights disabled CSRF configs or side-effecting routes. Unit/MockMvc checks verify server-side token enforcement. Browser + ZAP verify real cookies, session state, requests, and origins. Keep these three evidence types **distinct** in reporting.

### 15.2. Illustrative Pipeline Workflow

Script names below are **hypothetical** job placeholders, not pre-existing files:

```yaml
# Pseudocode; adapt to your actual CI and ZAP setup.
steps:
  - name: Build and run Java security checks
    run: ./ci/run-security-tests.sh
  - name: Run SAST rules and CodeQL analysis
    run: ./ci/run-sast.sh
  - name: Deploy isolated staging
    run: ./ci/deploy-security-lab.sh
  - name: Seed test users and safe state-changing fixtures
    run: ./ci/seed-csrf-fixtures.sh
  - name: Verify guest and authenticated canaries
    run: ./ci/check-auth-context.sh
  - name: Run browser cookie and origin assertions
    run: ./ci/test-browser-csrf-context.sh
  - name: Run scoped ZAP discovery and approved CSRF checks
    run: ./ci/run-scoped-zap.sh
  - name: Assert protected state unchanged after negative cases
    run: ./ci/check-csrf-state-integrity.sh
  - name: Publish redacted coverage and findings
    run: ./ci/publish-security-report.sh
  - name: Cleanup sessions/fixtures even on failure
    run: ./ci/cleanup-security-lab.sh
```

Real CI needs an **always-run teardown/finalizer** so cleanup executes even if prior steps fail. Never allow an untrusted PR to retarget DAST at out-of-scope hosts or access production secrets; use only restricted lab accounts and short-lived sessions.

### 15.3. Quality Gate: Validate Test Health Before Interpreting 0 Alerts

| Situation | CI / Report Conclusion to Record |
|---|---|
| MockMvc positive control fails | **`TEST_SETUP/BUSINESS_FAILURE`**; cannot conclude CSRF |
| Positive succeeds, missing-token `POST` mutates state | **`SECURITY_FINDING`**; investigate/fix per policy |
| Guest returns 401 without authenticated negative test | **`COVERAGE_INCOMPLETE`** |
| ZAP redirects to login during test | **`AUTH_FAILURE/PARTIAL_COVERAGE`** |
| Cookie `SameSite` differs from expectation | **`CONFIGURATION_REVIEW`**; check browser and deployment |
| Missing-token test returns 403, DB unchanged, right filter chain | **`SERVER-CSRF-CHECK PASSED`** within tested scope |
| Tool shows 0 alerts yet saw no `POST` routes | **`NOT_TESTED`**; add journey/fixture |
| SAST flags `csrf.disable()` without documented exception test | **`NEEDS_REVIEW`**; never auto-suppress |
| Valid runs across reviewed routes yield no alerts | **`NO MATCHING FINDINGS IN TESTED SCOPE`**, not absolute safety |

### 15.4. Turning Findings into Regression Tests

Once a route missing CSRF protection is fixed, tests should ensure:

- legitimate requests with valid tokens still succeed;
- same-session requests with missing/invalid tokens are blocked;
- state stays unchanged on blocked cases;
- authorization is not bypassed;
- cookie/`SameSite`/`Origin` behavior is verified on staging;
- ZAP reaches the endpoint using an authorized user;
- no out-of-scope impact or synthetic residue remains.

**Simply adding `csrf()` to make every test green is insufficient**, as it hides whether the endpoint actually enforces tokens: negative tests must explicitly assert behavior when **no token is supplied**.

## 16. Hands-On Exercises and Answers

### Exercise 1. Does an `HttpOnly` Cookie Prevent CSRF?

An API uses a session cookie with `HttpOnly; Secure; SameSite=None`. `POST /account/profile/email` accepts `form-urlencoded`, relies on the session, and updates email without verified token or origin checks.

**Question:** Can CSRF be dismissed because the cookie is `HttpOnly`?

**Answer:** No. `HttpOnly` blocks direct JavaScript cookie reads but **does not prevent browsers from sending cookies** when policy permits. Verify whether an external source can make the browser send the request, whether filter chains/`Origin`/Fetch Metadata enforce checks, and whether state changes in the lab.

### Exercise 2. Guest `POST` Returns 403

A scanner sends a `POST` with no cookie and no token; the server returns 403. A reviewer logs “CSRF secured.”

**Answer:** Insufficient. 403 can result from missing authentication, authorization, WAF, or CSRF. Run a positive control with a **valid session** and valid token, then a negative control under the **same session** with a missing/invalid token, checking state.

### Exercise 3. Form Has Hidden `_csrf`, Yet Risk May Remain?

HTML contains:

```html
<form method="post" action="/account/profile/email">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_TEST_SERVER">
  <input type="email" name="email">
  <button type="submit">Save</button>
</form>
```

**Answer:** Having a hidden field is not enough. Verify the token is **unpredictable, session-bound, and validated by the server** before side effects occur. If the server skips verification or uses a static shared token, the control may be ineffective. Avoid saving real tokens in reports.

### Exercise 4. REST JSON and `Authorization` Header

An API accepts only `Authorization: Bearer` manually attached by same-origin scripts, accepting no cookies, Basic auth, or auto-attached credentials. SAST flags `csrf.disable()`.

**Answer:** This alone is **not enough** to conclude CSRF. Verify real architecture, filter chains/excluded endpoints, token storage, CORS, and refresh flows. If the “no auto-attached credentials” invariant holds across all routes, that specific CSRF alert can be closed as inapplicable/false positive with evidence. XSS/token storage and authorization must still be assessed separately.

### Exercise 5. `GET` Cancels an Order

An app exposes `GET /orders/ORDER-A/cancel`, uses session cookies, and cancels the order as a side effect. A developer argues `SameSite=Lax` is sufficient.

**Answer:** **Fix the action design** so `GET` never mutates state; use an appropriate method, authorization, state checks, and CSRF protection for cookie-authenticated contexts. `Lax` still sends cookies on certain top-level cross-site safe-method navigations; never rely on it to defend side-effecting `GET`s.

### Exercise 6. Negative Test Failed Due to Token Rotation

The first test succeeds with a valid token; resending the old token returns 403. The reviewer concludes CSRF is blocked.

**Answer:** Check the app's **token rotation/lifetime**. Rejecting a stale token may be expected, but proving missing-token protection requires testing the **same valid session** with a current positive baseline and genuinely missing or invalid tokens—not just an expired token. Tests should log server identity/fixture to distinguish session loss.

### Exercise 7. ZAP Finds No Vulnerabilities

ZAP reports 0 CSRF alerts; History shows only `GET /login`, `GET /assets/app.js`, and one API request returning 401.

**Answer:** **Authenticated coverage was not achieved.** Fix test login, configure Context/user, replay state-changing journeys, establish baselines in the same session, and inspect ZAP History. Never use 0 alerts to dismiss Semgrep/CodeQL findings of `csrf.disable()` in code.

### Exercise 8. Complete a Finding Record

Fill out the form below for an authorized lab endpoint:

```text
Endpoint / method / state-changing effect:
Credential automatically attached by browser?:
Cookie attributes and browser context:
Authentication canary, user/role/tenant:
Positive control with valid CSRF:
Missing-token negative control:
Invalid-token negative control:
Same-site vs cross-site observation (if tested):
State before/after each case:
Server-side filter/Origin/Fetch Metadata evidence:
SAST/DAST rule IDs and exact scan scope:
Conclusion, confidence, severity, assumptions:
Owner, fix, retest, sanitized artifact links:
```

The goal is not “forcing a vulnerability proof at any cost,” but **producing a conclusion backed by evidence and explicit limitations**, even when test preconditions are incomplete.

## 17. Checklist for Reviewing CSRF on State-Changing Operations

### Risk Identification

- [ ] Enumerated endpoints that **actually have side effects**, including `GET`/logout and job queues?
- [ ] Confirmed whether requests use session cookies, Basic auth, client certificates, explicit Bearer tokens, or another mechanism?
- [ ] Checked whether browsers **auto-attach credentials** in the evaluated context?
- [ ] Distinguished **site, origin, subdomain**, top-level navigation, and form/`fetch()` contexts?
- [ ] Inspected runtime `SameSite`/`HttpOnly`/`Secure`/`Domain`/`Path` rather than guessing from source?

### Server and Framework Defenses

- [ ] Are CSRF tokens unpredictable, bound to the right session/context, and verified **before side effects**?
- [ ] Is Spring Security CSRF protection actually enabled on the **filter chain matching the route**?
- [ ] Reviewed `csrf.disable()` and `ignoringRequestMatchers(...)` by exact scope?
- [ ] Checked `Origin`/`Referer`/Fetch Metadata handling, including missing headers across supported clients?
- [ ] Do webhook/server-to-server exclusions have dedicated auth/signatures, narrow scope, and formal review?
- [ ] Separated **authentication**, **authorization**, **CSRF**, **validation**, and **XSS** as distinct controls?
- [ ] Ensured state-changing actions do not arbitrarily use `GET`?

### Testing and Evidence

- [ ] Executed a **positive control** with valid session/role/fixture and valid state change?
- [ ] Executed missing-token and invalid-token negative controls under the **same active session**?
- [ ] Added **state-integrity assertions** to negative controls, not status codes alone?
- [ ] Tested guest and wrong-privilege cases separately so 401/403 is not confused with CSRF?
- [ ] Where applicable, tested in a lab browser across **two authorized origins** and observed cookies/`SameSite`?
- [ ] Verified ZAP History shows requests reaching target endpoints, not just login or static assets?
- [ ] Documented whether ZAP auto-token-handling affected negative tests?
- [ ] Backed false positives with evidence refuting the **specific hypothesis** without broad suppressions?
- [ ] For “0 alerts,” listed untested **routes/methods/roles/states**?

### CI/CD and Safety

- [ ] Does CI run MockMvc/integration tests for server protection, including negative tests?
- [ ] Are browser cookie/`Origin`/Fetch Metadata checks verified on staging where relevant?
- [ ] Do active scans run strictly on authorized hosts with rate limits, stop conditions, and synthetic fixtures?
- [ ] Are test accounts, sessions, cookies, and CSRF tokens excluded from public logs/SARIF/HARs?
- [ ] Does cleanup/teardown run even when jobs fail?
- [ ] Do reports distinguish **`CONFIRMED`**, **`NEEDS_REVIEW`**, **`FALSE_POSITIVE`**, **`NOT_TESTED`**, and **`COVERAGE_INCOMPLETE`**?
- [ ] Do conclusions cite commit, framework config, context, confidence, severity, owner, and retest evidence?

## 18. Conclusion

**CSRF on state-changing operations** occurs when an unintended web source causes a browser to issue a request carrying an authenticated user's credentials while the server **fails to adequately verify the action's origin**. Accurate assessment requires understanding **which credentials browsers attach automatically, cookie `SameSite` policies, HTTP methods, filter chains, and business side effects**—not simply looking for hidden tokens in HTML or counting HTTP 403s.

For cookie-session apps, a durable defense combines **server-side permission and business checks, properly verified CSRF tokens, `Origin`/Fetch Metadata checks, and cookie policies**, while avoiding state-changing `GET`s. Semgrep/CodeQL highlight suspicious configs or code paths; ZAP and browser tests provide real request evidence; and MockMvc/integration tests prove **positive requests work while missing/invalid-token requests leave state unchanged**. Testing these layers with safe fixtures, documenting coverage explicitly, and enforcing them in CI/CD allows DevSecOps teams to reduce false positives without missing CSRF on critical operations.
