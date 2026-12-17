# Controlling Logout, Account Lockout, and Login Attempt Limits

## 1. Why Must These Three Controls Be Designed Together?

Authentication does not end when a user enters the right password. A web application must also decide **how many login attempts are allowed**, **when an account or source must be throttled**, and **how to revoke access once a user logs out**. Protecting passwords without invalidating old sessions lets anyone holding a copied session ID keep accessing the app. Permanently locking an account after a few bad guesses lets outsiders cause Denial of Service (DoS) against legitimate owners. Limiting strictly by IP lets distributed attackers bypass caps while inadvertently blocking many users behind one NAT.

Within the `DEVSECOPS_SAST_DAST` module, this topic belongs to the **Authentication and Sessions** chapter. Learners apply these fundamentals to pick **SAST** (Semgrep, CodeQL, or code review) for checking auth logic and configs, paired with **DAST** (e.g., OWASP ZAP) and API/integration tests to verify runtime behavior, triage false positives, and sustain critical checks in CI/CD.

**Learning objectives:** after this lesson, you will be able to:

1. Distinguish clearing a browser cookie from **server-side session/token revocation**.
2. Describe login–logout lifecycles, temporary lockouts, unlocking, and safe access recovery.
3. Distinguish **account lockout**, **rate limiting**, **backoff**, **credential-stuffing defenses**, and **MFA**.
4. Design failed-login counters that resist mass account lockouts and multi-node bypasses.
5. Test correctness of session revocation, timeouts, race conditions, and login throttling in authorized environments.
6. Explain what SAST/DAST can detect, what they cannot prove alone, and how to embed both in CI/CD.

## 2. Threat Model: What Are We Defending Against?

| Threat | Adversary Goal | Observable Signal | Controls to Consider |
| --- | --- | --- | --- |
| **Brute-force password guessing** | Try many passwords against one account | Many failed logins | Per-account and IP/source throttling, alerting, MFA |
| **Credential stuffing** | Replay leaked username–password pairs from elsewhere | Many accounts tested with known pairs | Distributed limits, risk checks, MFA/passkeys, monitoring |
| **Password spraying** | Try a few common passwords across many accounts | Low failures per account, high total requests | IP/network/device/service telemetry, anomaly detection |
| **Account enumeration** | Discover whether a username exists | Differing messages, statuses, latencies, or lockouts | Uniform public responses, timing/rate controls |
| **Session hijacking** | Use a stolen session/token | Session ID still accepted after victim logs out | Server-side revocation, HTTPS, secure cookies, expiry, monitoring |
| **Logout CSRF / forced logout** | Trick victim's browser into logging out unintentionally | Logout endpoint triggered by unexpected requests | Protect state-changing ops; CSRF token where appropriate |
| **Account lockout DoS** | Deliberately lock out legitimate users | Owner cannot sign in even with right password | Bounded temporary locks, layered throttling, safe recovery |
| **Replay of revoked tokens** | Reuse stale credentials | Old token/session still accepted | Session store, revocation, refresh-token rotation, expiry checks |

**Scope:** these principles apply to web apps, APIs, and internal auth systems. Exact thresholds, lock durations, and revocation strategies depend on traffic, scale, resilience, and organizational policy; numbers in this lesson are **practical examples**, not mandatory standards.

## 3. Distinguishing the Three Core Mechanisms

| Mechanism | Target Affected | When Applied? | What It Solves | What It Does Not Replace |
| --- | --- | --- | --- | --- |
| **Logout / session revocation** | One session, multiple sessions, or a token family | User logs out, changes password, loses device, or incident occurs | Terminates previously granted access | Does not stop new password guessing |
| **Account lockout** | Ability to authenticate an account for a window | Repeated failures, high risk, admin disablement | Cuts further guessing or forces extra verification | Does not auto-terminate existing sessions unless explicit revocation runs |
| **Login rate limiting / throttling** | Traffic or attempts per key/bucket | Before and during authentication | Caps attempt velocity and cost | Does not verify credential validity or revoke sessions |

**Common misconception:** locking an account for wrong passwords does not necessarily terminate **active existing sessions**. In many designs, restricting new login attempts and revoking active sessions follow separate policies. During suspected account compromise, systems often need both—never infer session revocation merely from a `locked` column in the database.

## 4. Authentication Lifecycle and Account States

### 4.1. Two distinct state machines

**Account states** typically cover:

- `ACTIVE`: allowed to authenticate with valid credentials meeting policy.
- `TEMPORARILY_LOCKED`: temporarily blocked from attempting/completing login for a period or requiring extra verification.
- `DISABLED`: administratively/policy disabled; does not auto-unlock after minutes.
- `PENDING_VERIFICATION`: email verification, MFA enrollment, or mandatory onboarding incomplete.

**Session/token states** can evolve independently:

- `ISSUED`: minted after successful authentication.
- `ACTIVE`: unexpired, unrevoked, and accepted by the server.
- `EXPIRED`: past idle or absolute lifetime, or JWT `exp` elapsed.
- `REVOKED`: invalidated by logout, password change, incident response, or other policy action.

```mermaid
flowchart LR
    A["Login / rate-limit check"] --> B{"Valid credentials<br/>and account permitted?"}
    B -->|"No"| C["Record failure safely<br/>throttle / temporary lock as needed"]
    B -->|"Yes"| D["Issue new session/token"]
    D --> E["Each request: check validity<br/>and authorization"]
    E --> F{"Logout / expired / revoked?"}
    F -->|"No"| E
    F -->|"Yes"| G["Reject old<br/>session/token"]
    C --> A
```

An account may be temporarily locked to stop password guessing while prior valid sessions remain active, **if policy permits**. If organization policy requires freezing all access upon an incident, pair account locking with active session/token revocation and per-request checks rather than flipping one account flag alone.

### 4.2. Security invariants to state explicitly

An **invariant** is a property the system must always uphold:

1. Once a session is revoked, every authenticated request carrying it is rejected after revocation takes effect per design.
2. Old session IDs must never gain elevated privileges upon re-login; rotate or issue a new session on auth state changes.
3. Failed login attempts must never allow unbounded guessing rates against any account or source.
4. Unauthenticated outsiders must not easily permanently lock out an account solely by sending bad guesses.
5. Unlocking, password resets, and MFA edits must never bypass identity and policy checks.
6. Test suites must distinguish **rejected for bad credentials**, **throttled**, **disabled account**, **expired session**, and **denied object permission**, even when public error responses stay intentionally uniform to prevent enumeration.

## 5. Controlling Logout: Deleting Cookies Is Not Enough

### 5.1. Server-side sessions

With cookie-based session IDs:

```http
POST /logout HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=<opaque-test-session-id>
X-CSRF-Token: <valid-test-csrf-token>
```

On a valid request, the server should explicitly perform:

1. Identify the active session from the framework-managed auth channel.
2. **Invalidate the session in the session store** (or equivalent), across clustered nodes.
3. Clear authentication context for the current request per framework mechanics.
4. Return an expired/cleared cookie matching exact name, `Path`, and `Domain` so browsers stop sending it.
5. Return a clear response without writing the session ID to logs or reports.
6. On subsequent requests, **reject the old ID**, even if a tester manually re-attaches the pre-logout cookie value.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web/API
    participant S as Session Store
    B->>W: POST /logout + cookie + CSRF (if applicable)
    W->>S: Revoke/invalidate session
    S-->>W: Confirmed
    W-->>B: Clear cookie with matching scope
    B->>W: GET /api/me with old ID (test)
    W->>S: Check ID
    S-->>W: No longer valid
    W-->>B: 401 or redirect to login
```

**Classic bug:** the server sends `Set-Cookie: JSESSIONID=; Max-Age=0` without deleting the session in its store. Anyone holding a copy of the old ID can keep using it. That is a **revocation** defect, not merely a missing cookie attribute.

### 5.2. Spring Security: using framework-managed logout handlers

In a Spring Security Servlet session app (e.g., Spring Boot with `SecurityFilterChain`), illustrative configuration:

```java
@Configuration
@EnableWebSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/error").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            // Keep CSRF when using session cookies with form login.
            .csrf(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID")
                .logoutSuccessUrl("/login?logout")
            );

        return http.build();
    }
}
```

This is a **configuration illustration**, not drop-in code for every project. Supply matching imports and Spring Security versions. The real cookie name may be `JSESSIONID` or `SESSION` (with Spring Session); configure `deleteCookies` to match actual session/cookie management. If cookies use custom `Path`/`Domain`, clearing by name alone may fail to delete the browser's copy. For distributed sessions, inspect store config and cross-node invalidation.

When CSRF is enabled, state-changing logout normally uses **POST with a valid token** rather than GET logout that external pages could trigger via CSRF. Stateless APIs follow different auth and CSRF models: verify whether credentials are **auto-sent by browsers** before adjusting CSRF settings.

### 5.3. Cookies, browsers, and UI state

| Control | Purpose | Limitation |
| --- | --- | --- |
| `Secure` cookie | Sent only over encrypted channels like HTTPS | Does not revoke sessions |
| `HttpOnly` cookie | Blocks JS from reading the cookie directly | Does not stop XSS from issuing authenticated requests |
| `SameSite` cookie | Reduces some cross-site cookie sends | Not a standalone CSRF replacement |
| Delete cookie on logout | Stops browsers from re-sending session | Offers no protection if old ID was copied and store never revoked it |
| Clear client cache/state | Reduces stale UI display | Not equivalent to session/token revocation |
| `Cache-Control: no-store` on sensitive responses | Limits sensitive caching where supported | Does not replace authorization or session invalidation |

Browsers hitting Back or restoring memory caches may still render stale pages. Never equate stale UI text with **the API still accepting the session**. Test a fresh request to a private resource while also setting sound cache headers for sensitive data.

### 5.4. Current-session logout vs. global logout

These are two distinct business requirements:

- **Current-session logout:** revokes only the current device/browser session; an independent session on device B can remain active.
- **Global logout:** revokes all sessions/refresh tokens linked to the user or defined scope across cluster nodes and issued tokens.

Do not write a test demanding “logout kills all sessions” when the contract specifies current-session logout. Security-critical actions like password changes, suspected compromise, or clicking “log out everywhere” typically demand broader revocation.

### 5.5. Bearer tokens, JWTs, and refresh tokens

In bearer-token APIs, “logout” may have no session cookie to clear:

| Mechanism | How Revocation Works | Key Limitation |
| --- | --- | --- |
| Opaque access tokens with store/introspection | Delete/mark revoked in store or introspection | API must actually verify revocation state |
| Self-contained signed JWT access tokens | Usually relies on short TTL, denylists, permission versions, or state checks for instant revocation | Deleting client-side **never** revokes copied tokens |
| Refresh tokens | Revoke token/family, rotate on use, detect reuse per design | Already-issued access tokens may stay valid until expiry unless revoked |
| OIDC/SSO | Follow RP/IdP logout specs and product configuration | App logout, IdP logout, and peer-app logout **are not automatically identical** |

Under OAuth/OIDC, keep **ID tokens**, **access tokens**, and **refresh tokens** separate. Never accept ID tokens arbitrarily for API access, nor log access/refresh tokens. With JWTs, `exp` checks only expiration—not whether the user just logged out unless resource servers check revocation state.

### 5.6. Timing and race conditions

Logout can race with an in-flight request that already passed authentication. Clarify **consistency guarantees**: requests starting **after revocation is confirmed** must be rejected; partially processed requests may require extra privilege rechecks prior to sensitive mutations. In distributed systems, store replication lag, token caches, and multi-region deployments create propagation windows—define SLAs and test them.

## 6. Account Lockout: Slowing Guessing Without Enabling DoS

### 6.1. Distinguishing restriction states

| State | Cause | Unlock Condition | Must Old Sessions Be Revoked? |
| --- | --- | --- | --- |
| **Temporary login lock** | Failed guesses exceeded policy threshold | Timer expires or recovery verification | Per policy—**not automatically** |
| **Administrative disable** | HR/security policy decision | Administrator / approved workflow | Usually required, must be explicitly implemented |
| **Suspicious activity hold** | High-risk telemetry detected | MFA/re-authentication or review | May revoke or step down privileges by impact |
| **MFA challenge hold** | Repeated bad OTP/device failures | Wait window or separate MFA flow | Distinct from password lockout |
| **Password reset required** | Account recovery/rotation policy | Complete reset and identity verification | Evaluate revoking prior sessions |

If bad guesses trigger permanent locks, attackers can lock out legitimate users at will. Resilient designs combine **adaptive throttling, progressive delays, and bounded temporary locks** with safe recovery and targeted attack monitoring.

### 6.2. Which events should failure counters track?

Define explicitly:

- **Wrong password** attempts increment the password-login failure control.
- Network errors, timeouts, `500` server faults, or malformed payloads normally **should not increment password failure counts**.
- Wrong OTP/MFA needs its own counter/policy rather than mixing carelessly into password counts.
- Requests blocked upfront by rate limiters before checking credentials are not necessarily fresh password guesses.
- Successful auth may reset or decay certain counters per policy, guarded against abuse and preserving risk telemetry.

Where multiple login surfaces exist (`/login`, API auth, mobile, legacy SSO bridges), ensure consistent counter scope. Leaving an API token endpoint unthrottled while guarding `/login` creates a coverage bypass.

### 6.3. Persistent locks and avoiding race conditions

In multi-node systems, store counters and lock states in **shared, atomic, TTL-backed stores** (e.g., atomic datastore/Redis updates) rather than per-JVM `static int` or `ConcurrentHashMap`. Concurrent failed guesses must increment atomically so updates aren't lost.

Illustrative data model:

```text
account_id                  [normalized identifier / kept out of raw logs]
failed_password_count       [count within policy window]
window_started_at
locked_until                [temporary lock expiration timestamp]
last_failed_at
lock_reason
updated_at
```

Account for clock sources, TTL handling, clock skew/rollbacks across regions, and store unavailability. Choosing `fail-open` vs. `fail-closed` when the rate-limit store fails must weigh security risk, UX, and SLOs rather than guessing blindly.

### 6.4. Avoiding account state disclosure

Never broadcast “this email does not exist” or “this account has 3 failures, 2 left until lock” if that leaks account existence. Design public login errors to **conceal account existence and sensitive security states** across messages, status codes, and observable timing.

Legitimate users still need recovery paths. Deliver detailed guidance through **verified channels** such as authenticated sessions, abuse-protected security notifications to verified owners, or support workflows. A generic message alone is insufficient if existing vs. missing accounts show big timing differences—review timing and rate-limit parity appropriately.

## 7. Login Rate Limiting: Multi-Dimensional, Not IP-Only

### 7.1. Rate limiting vs. account lockout

**Rate limiting/throttling** caps request or attempt velocity per time unit via token buckets, sliding windows, or similar algorithms. **Account lockout** temporarily bars an account from logging in even with the right password (or demands extra verification). Both work together with distinct semantics.

| Limiter Key | Abuse Prevented | Risk If Used Alone |
| --- | --- | --- |
| **Account identity** | Many password guesses on one username/email | Outsiders can intentionally lock out that user |
| **Trusted source IP** | Spraying many accounts from one network | Legitimate users behind shared NAT/proxies get blocked |
| **IP + account** | Throttles a specific pair precisely | Bypassed by rotating IPs or usernames |
| **Network / ASN / device / risk signals** | Catches distributed anomalous campaigns | High false positives if signals are noisy |
| **Global endpoint / service** | Protects backend CPU/hashing capacity | Can degrade all users if set too low |

**Never trust `X-Forwarded-For` blindly.** Read client IP only from **trusted, properly configured** proxies/load balancers; otherwise clients spoof headers to evade limits.

### 7.2. Illustrative multi-layer policy (for practice only)

A hypothetical staging app might enforce:

1. **Per-account:** max 5 wrong passwords in a 10-minute window, then progressive backoff or short temporary lock.
2. **Per-trusted-IP:** overall auth request cap per window to curb abuse and protect password-hashing CPU.
3. **Per-account + IP:** track specific pairs for investigation.
4. **Global/auth service:** overload circuit-breaking and anomaly alerts.
5. **Risk-based step-up:** require MFA or extra checks on elevated risk per product policy.

**Numbers like 5 attempts and 10 minutes are illustrative scenarios only**, not OWASP/NIST mandates or universal production defaults. Tune production policies to real login traffic, abuse patterns, NAT density, password-hash CPU cost, recovery SLAs, and support load.

### 7.3. Responses when throttled

For APIs, HTTP `429 Too Many Requests` with `Retry-After` helps legitimate clients when throttling is public by policy. Yet returning `429` **only for existing accounts** and `401` for missing accounts creates **account enumeration**. Balance helpful client signals with anti-enumeration privacy—standardize public responses and deliver details through verified channels.

Typically `401` indicates missing/invalid credentials, `403` denied privileges, and `429` rate limits. **Tests must follow the real API contract and security goals**, rather than demanding identical status codes when anti-enumeration policy dictates otherwise.

### 7.4. CAPTCHA and MFA are not standalone defenses

CAPTCHAs slow some automation yet can be bypassed and hurt accessibility. Never rely on CAPTCHA alone against credential stuffing, nor treat a scanner failing a CAPTCHA as “application secure.” MFA/passkeys reduce password-leak impact, yet **initial password checks and account recovery still need abuse limits**, alongside separate caps for MFA challenges and backup codes.

## 8. Illustrative Authentication-Layer Workflow

### 8.1. Model-safe pseudocode

```text
POST /login(username, password):
    normalized_id = normalize_login_identifier(username)
    trusted_ip = get_client_ip_from_trusted_proxy_configuration()

    if global_or_source_budget_exhausted(trusted_ip):
        return generic_throttled_response()

    record = find_user_record(normalized_id)
    account_key = opaque_account_bucket_key(normalized_id)

    if account_temporarily_locked(account_key):
        return generic_authentication_failure()

    # Avoid obvious processing divergence between existing
    # and nonexistent accounts using appropriate password-check flow.
    verified = verify_password_or_dummy_hash(record, password)

    if not verified or not account_allowed_to_login(record):
        atomic_record_failed_attempt(account_key, trusted_ip)
        maybe_apply_progressive_delay_or_temporary_lock()
        return generic_authentication_failure()

    if additional_authentication_required(record):
        return start_mfa_challenge_with_separate_rate_limits()

    clear_or_update_counters_according_to_policy()
    rotate_anonymous_session_id()
    create_server_session_or_issue_tokens()
    return authenticated_response()
```

This is **conceptual logic**, not production code. Never hand-roll authentication primitives instead of maintained libraries. In real implementations, lock checks may also need re-verification **after password hashing finishes** under concurrency; lock updates must be atomic with well-defined ordering so concurrent guesses cannot race past thresholds.

When storing `account_key` in limiter telemetry, use opaque stable identifiers or dedicated HMAC keys to protect usernames/emails in metrics and logs.

### 8.2. Three scenarios to test explicitly

| Scenario | Condition | Expectation |
| --- | --- | --- |
| Valid login right after one failure | Account below threshold, right password | Succeeds after passing all security checks; updates counter per policy |
| Valid password while temporarily locked | Account in `TEMPORARILY_LOCKED` | Cannot bypass lock when policy demands wait or extra verification |
| Lock expires, valid password | Clock/fixture advances past `locked_until` | Auth proceeds normally; account is not stuck locked |

Specify these behaviors upfront rather than writing tests that assert only “login failed” without checking internal reasons and counter states.

## 9. Spring Security: Integrating Lock State and Auth Events

### 9.1. What the framework provides vs. what it does not

Spring Security models account state via `UserDetails` methods (`isAccountNonLocked()`, `isEnabled()`, `isAccountNonExpired()`, `isCredentialsNonExpired()`) plus authentication filters/handlers. That **does not mean Spring automatically counts failed guesses, enforces temporary locks, or runs distributed rate limits** out of the box.

Teams must explicitly design:

- Where account lock state and lock expiry live.
- How **real failures** are recorded across every active auth provider/endpoint.
- Atomic, TTL-bounded, cluster-shared counter updates.
- Separating password failures, MFA failures, backend errors, and blocked requests.
- How account state changes affect active sessions and sensitive endpoints.
- Admin/recovery unlock flows without creating bypasses.

### 9.2. Code smell worth reviewing

```java
// Anti-pattern example for identification only; do not deploy.
private static final Map<String, Integer> FAILURES =
        new ConcurrentHashMap<>();

void onBadPassword(String username) {
    FAILURES.merge(username, 1, Integer::sum);
}
```

An in-JVM `static` map does not share across cluster nodes, lacks TTL and cleanup, and fails against distributed attacks. Each node sees divergent counts, and restarts wipe state. `ConcurrentHashMap` fixes only single-JVM thread safety, not distributed login protection.

### 9.3. Layered defense pattern

```mermaid
flowchart TD
    R["HTTPS login request"] --> G["Gateway/WAF coarse rate limiting"]
    G --> L["Account controller + shared<br/>atomic storage"]
    L --> P["Spring Security Authentication Provider<br/>verifies password and account state"]
    P --> M{"MFA / risk step-up needed?"}
    M -->|"Yes"| C["Verify MFA under separate policy"]
    M -->|"No"| S["Issue session/token"]
    C --> S
    S --> A["Every request: authn + authz"]
    A --> O["Logout/revocation + timeout"]
```

API gateway rate limiting helps yet does not replace per-account/behavioral tracking inside the app; likewise, app logic does not replace gateway overload protection.

## 10. Practical Testing: Logout and Session State

Suppose staging `https://app.example.test` exposes `POST /login`, `GET /api/me`, `POST /logout`, and two team-created accounts `studentA` and `studentB`. Test solely against **authorized accounts, environments, and sessions**.

### 10.1. Logout test matrix

| Case | Precondition | Action | Expectation | Rationale |
| --- | --- | --- | --- | --- |
| **LO-01** | A logged in with valid session `S1` | `POST /logout` | Succeeds per contract; `S1` revoked | Core functionality check |
| **LO-02** | A copied `S1` pre-logout | Post-logout, `GET /api/me` with `S1` | A's data denied | Proves server-side revocation |
| **LO-03** | A holds `S1` (browser 1) and `S2` (browser 2) | Logout from `S1` | `S1` revoked; `S2` follows current-session policy | Distinguishes single-session logout |
| **LO-04** | A holds `S1`, `S2`, and “logout all” exists | Call logout all | Both `S1` and `S2` revoked per policy | Multi-device revocation |
| **LO-05** | `S1` hits idle/absolute expiry | Call `GET /api/me` | Denied despite cookie present | Verifies server-side expiry |
| **LO-06** | `S1` already logged out | Call logout again with `S1` or no session | Does not resurrect session; behaves cleanly | Idempotency/robustness |
| **LO-07** | Browser cached private page | Logout then reload API | API denies; UI/cache behaves safely | Separates caching from API access |
| **LO-08** | Cookie auth with CSRF protection | Call logout missing/wrong CSRF per design | No unintended logout occurs | Protects against logout CSRF |
| **LO-09** | A and B hold separate sessions | A logs out | Never drops or alters B's privileges | Identity isolation |
| **LO-10** | Multi-node session store | Logout via node X, request via node Y | Old ID rejected once revocation propagates | Distributed consistency |

### 10.2. Why replay the old ID in tests?

If a browser deletes its cookie on logout, new requests naturally fail for **missing cookie**—which proves nothing about server store invalidation. In staging, save a test opaque session ID **temporarily inside an isolated test harness** and replay it post-logout to verify rejection; never write the raw ID into reports.

Conceptual request example:

```http
GET /api/me HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=<previously-issued-test-session-id>
```

Expected result is `401` or a login redirect per contract—**never** `200` with private data. Only target authorized apps; never replay another user's session.

### 10.3. Server-side session state checks

Where internal integration tests have access, verify:

- Session store rejects the ID after invalidation/logout.
- Sessions track idle and absolute timeouts against a trusted clock.
- Logout does not accidentally mint a fresh session when writing responses/clearing context.
- Password changes or “logout all” revoke the full intended scope, including refresh tokens.
- Requests arriving **after revocation takes effect** cannot authenticate using the old ID.

Never treat “cookie has `Max-Age=0`” as a substitute for those assertions.

## 11. Practical Testing: Login Limits and Lockouts

### 11.1. Testing with small thresholds and isolated data

For an **illustrative** policy of “5 wrong passwords in 10 minutes, 10-minute temp lock,” you do not need thousands of requests. Use a **test/fake clock** and simulated counters or a TTL-enabled test Redis to test boundary timing without sleeping or stressing systems.

| Case | Test Condition | Action | Expectation |
| --- | --- | --- | --- |
| **AT-01** | Test account has 0 failures | Submit wrong password once | Unauthenticated; failure count increments accurately |
| **AT-02** | 4 failures already in window | Submit 5th failure | Triggers policy restriction; no session issued |
| **AT-03** | Account temporarily locked | Submit right password | Does not bypass lock if policy demands wait |
| **AT-04** | Fake clock past `locked_until` | Submit right password | Login allowed per policy; not permanently locked |
| **AT-05** | Failures below threshold | Submit right password | Handles counter per policy; issues new session |
| **AT-06** | One shared IP across multiple test accounts | Send modest valid logins | Does not trigger wide unintended blocks |
| **AT-07** | Multiple simulated IPs in unit test | Target one test account | Per-account limit still triggers |
| **AT-08** | Multiple test accounts from one source | Small pattern burst | Source/global budget reacts per policy |
| **AT-09** | Two concurrent wrong attempts | Update counter right at threshold | Atomic increment; zero lost updates |
| **AT-10** | Two auth nodes sharing store | Distribute failures across nodes | Consistent restriction state across both nodes |
| **AT-11** | One nonexistent vs. one real account | Submit identical bad attempts | Zero obvious response/timing enumeration leak |
| **AT-12** | Simulated timeout to rate-limit store | Exercise error path | Follows designed fallback & alerts; no silent bypass |

### 11.2. Watch exact threshold boundaries

Policies must clarify **“more than 5”** vs. **“on the 5th”**, and whether the 5th failure merely records or blocks immediately. If docs and code disagree, tests pass without matching security intent. Document `count >= threshold` vs. `count > threshold` explicitly per approved policy.

For `Retry-After` or lock expiry, test **recovery after timeout** and verify public responses do not disclose account existence. Apply fake clocks consistently across counters, lock logic, and evaluation checks to prevent flaky tests.

### 11.3. Never run brute-force tests on production

Testing these policies **never** requires dictionary attacks, credential stuffing against live services, or touching real user accounts. Use test accounts, small approved attempt counts, and unit/integration tests with mocked counters to verify thresholds, windows, TTLs, and atomicity. If a DAST active scan might hammer login forms, cap rates, scope, and attempts so real users aren't locked out or paged.

## 12. SAST: Locating Code and Configs to Review

### 12.1. Useful SAST signals

| Topic | Code/Config Indicator | Verify Before Concluding |
| --- | --- | --- |
| Logout fails to revoke session | Custom handler deletes cookie without invalidating/revoking | Does another framework filter handle invalidation? |
| Logout over GET | `@GetMapping("/logout")` or custom GET logout | Are CSRF/other guards present? Is route actually active? |
| CSRF disabled in cookie app | `csrf(...disable())` | Pure bearer-header APIs without auto-sent cookies have different models |
| Weak session IDs | IDs built from timestamps/`Math.random()` | Is the value actually an auth secret? Does a session library manage IDs? |
| In-process failure counters | `static int`/`HashMap` inside login handler | Are multiple nodes, TTLs, or external stores used? |
| Buggy lock/expiry logic | Flawed `lockedUntil` comparisons, non-atomic updates | Check clock tests, race conditions, and runtime behavior |
| Account enumeration | Distinct error strings for existing vs. missing users | Does an outer layer normalize responses? |
| Credential logging | `logger.info(password/token/sessionId)` | Is dataflow real and unmasked? |
| Missing revocation check | JWT verifies only `signature`/`exp` despite instant-logout requirement | Do access-token TTLs and denylists/versions meet policy? |
| Login bypass | Alternate endpoint/token grant skips rate limiting | Could limits reside at gateway or shared layer? |

SAST excels on source code yet **cannot easily prove** deployed clusters share counters/stores properly or whether a CDN/WAF blocks users at runtime. Combine source checks with stateful tests, authorized telemetry, and deployment reviews.

### 12.2. Semgrep: running rulesets and understanding limits

On authorized repos, run language-appropriate rules:

```bash
semgrep scan --config auto --json --output semgrep-auth-results.json .
```

This is only a starting point. `--config auto` is not guaranteed to catch all logout, lockout, or distributed throttling defects; rule coverage varies by version and config. For Java/Spring apps, curate team-approved rules for Spring Security, session management, and logging, supplemented by targeted Service/filter logic tests.

Illustrative Java **configuration review rule**:

```yaml
rules:
  - id: spring.csrf-disabled-review
    languages: [java]
    severity: WARNING
    message: >-
      CSRF protection is disabled. Review whether this application
      uses browser-automatically-sent credentials such as session cookies.
    metadata:
      category: security
      cwe: "CWE-352"
    pattern: $HTTP.csrf($C -> $C.disable())
```

This rule matches only **one specific syntax** in Spring Security config. It misses `csrf(AbstractHttpConfigurer::disable)` or helper wrappers, and triggers false alarms on genuinely stateless APIs using explicitly attached bearer tokens without ambient cookies. **Do not treat the rule as proof of CSRF.** Back gated rules with positive/negative tests and inspect real auth mechanics.

### 12.3. CodeQL: tracing dataflows and configurations

CodeQL locates **sensitive dataflows** such as inputs/credentials reaching logs, weak ID generators, or risky configs where queries support them. Ensure the CodeQL database extracts all Java/Kotlin modules cleanly and uses appropriate query suites.

However, questions like “**are failures across nodes counted atomically?**” or “**does logout on node X revoke tokens cached on node Y?**” depend on runtime state and infrastructure that static analysis rarely resolves alone. Distributed integration tests and store/revocation verification are decisive here.

## 13. DAST/ZAP: Verify Behavior Without Overclaiming

### 13.1. What can ZAP help check?

- Inspect `Set-Cookie` headers for `Secure`, `HttpOnly`, and `SameSite` on live responses.
- Verify protected endpoints enforce valid sessions using test accounts.
- Observe login response differences across authorized test cases suggesting enumeration.
- Trigger valid logout requests and pair with API checks verifying old IDs are rejected.
- Exercise auth/CSRF flows, redirects, headers, caching, and session states in selected scenarios.

### 13.2. What does ZAP not guarantee alone?

| DAST Observation | What Cannot Be Inferred | Appropriate Supplement |
| --- | --- | --- |
| Browser lacks cookie after logout | Server store revoked session/token | Replay old test ID and inspect store |
| Login returns `429` after bursts | Per-account and per-source limits work across all nodes | Unit/integration tests for counters, TTL, races |
| No obvious enumeration message | Zero timing or error side channels exist | Code review and controlled differential tests |
| No high alerts on login | Zero credential-stuffing or lockout DoS risk | Threat modeling, risk tests, monitoring |
| Session A denied B on one route | Entire API enforces authorization | Role/tenant/object route matrix tests |
| Single-browser logout works | “Logout all” or cross-service JWT revocation works | Multi-device, multi-node, token-lifecycle tests |

ZAP passive scans do not systematically test failure counts or lockouts; active scans risk load spikes or locking test accounts. Design targeted auth checks with test accounts, capped attempts, and state fixtures rather than using scanners to hammer production logins.

### 13.3. Verifying each alert

When ZAP flags missing `HttpOnly` on a cookie, check **whether that cookie carries auth**, whether a proxy/framework emitted it, and its actual host/HTTPS settings. When Semgrep flags disabled CSRF, inspect whether the API relies on browser cookies. When login shows no lockout, check whether **non-locking throttling** runs at the gateway. **Never** dismiss as false positive merely because “login works,” nor mark every response difference a confirmed flaw.

## 14. Separating False Positives, False Negatives, and Coverage Gaps

| Outcome | Example | Remediation |
| --- | --- | --- |
| **True positive** | Logout deletes cookie only; old ID still reads `/api/me` in tests | Fix server-side revocation; add regression test |
| **False positive** | Rule flags missing invalidation in custom controller when framework filter revokes properly | Document code path and test proof; add narrow exception |
| **False negative** | Rule meant to catch CSRF disable missed alternative DSL syntax | Expand pattern and rule test cases |
| **Coverage gap** | Login unscanned due to SSO/MFA or missing test account | Record blocked/not-tested; add approved auth script/fixture |
| **Risk accepted** | Real risk formally deferred under approved sign-off | Record owner, compensating controls, review date; never label FP |
| **Needs investigation** | Unclear how limiter handles Redis timeout races | Run test or inspect config; keep open |

Never infer an absent alert means brute-force defenses don't exist: controls may live in a gateway, IdP, or upstream service. Conversely, clean rules don't guarantee all login and logout paths are hardened. Trace **auth paths**, owning services, deployment configs, and test evidence.

## 15. CI/CD Integration

### 15.1. Categorizing checks by pipeline stage

| Stage | Activities | Exit Criteria |
| --- | --- | --- |
| **Pull request** | Scoped Semgrep/CodeQL, unit tests for logout/lockout/rate limiters, security config diffs | Rules ran on right modules; core security invariants tested |
| **Build / integration** | Tests against real session/token stores, fake clocks, concurrency, simulated multi-node | Lock durations, TTLs, revocation, and atomic counters behave accurately |
| **Post-staging deploy** | ZAP baseline/passive, auth flow checks, cookie flags, logout replay with test accounts | Scanner authenticates cleanly; old IDs rejected per policy |
| **Security regression** | Role–object, enumeration, distributed limiter, and unlock checks | Both responses and server state asserted |
| **Scheduled / pre-release** | Audit gateway/IdP infra changes, policies, open alerts, and exceptions | Zero unmonitored auth components lacking coverage |
| **Post-remediation** | Re-run reproducers, SAST/DAST on exact fix commit/release | Root cause fixed, not merely silenced |

### 15.2. Quality gates must inspect all three dimensions

A trustworthy gate checks:

1. **Scan health:** did tools finish cleanly on the right commit, modules, URLs, and roles?
2. **Control coverage:** are logout revocation, temp locks, counters, unlocks, multi-node, and token lifecycles tested per contract?
3. **Security findings:** are any verified high-priority defects unresolved without formal risk acceptance?

If ZAP saw only `/login` or CAPTCHAs blocked tests, mark **coverage incomplete**. If CodeQL analyzed only frontend JS while skipping Java auth modules, mark **SAST incomplete**—never pass solely because zero alerts appeared.

### 15.3. Redacted test report sample

```yaml
assessment_id: "AUTH-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
commit: "commit-under-test"
cases:
  - id: "LO-02"
    control: "server-side logout revocation"
    role: "student-A-test"
    status: "verified"
    expected: "old session cannot access /api/me"
    observed: "authentication rejected"
    session_value_stored: false
  - id: "AT-09"
    control: "atomic failure counter"
    status: "needs-investigation"
    expected: "two concurrent failures counted correctly"
    observed: "distributed test not yet available"
limits:
  - "No real user accounts tested"
  - "MFA external provider covered by separate approved contract tests"
owner: "application-security-team"
```

Never present illustrative numbers/successes as live project metrics. Real reports must include tool versions, rulesets, scan scope, timestamps, approvers, and evidence links—while excluding passwords, access tokens, refresh tokens, or reusable session IDs.

## 16. Case Study: Account Locked Yet Old Sessions Stay Alive

**Hypothetical scenario:** a learning platform hosts account `studentA`. After five wrong passwords, the database sets `locked_until`, blocking new logins. However, an already-logged-in browser session `S1` continues accessing `GET /api/me`. Meanwhile, logout deletes only the browser cookie without invalidating the session store.

### 16.1. Root-cause breakdown

| Observation | Possibly a Bug? | Must Verify |
| --- | --- | --- |
| Failed logins throttled | Provides baseline brute-force friction | Per-account/source, duration, DoS, multi-node behavior |
| Session `S1` stays valid while temp-locked | **Depends on policy** | Does temp lock block only new logins or must it freeze all sessions? |
| Logout clears cookie yet store keeps `S1` | **Broken session revocation risk** | Replay `S1` on test account after logout |
| All logins from one NAT IP blocked | Risks unintended user disruption | Thresholds, layered policy, false positives |
| User still blocked after lock expires | Possible TTL/clock bug | Fake clock tests, store state, unlock flow |

### 16.2. Remediation actions

1. Define policy explicitly: do password-failure locks revoke active sessions? Does `DISABLED` block all active requests immediately?
2. Fix logout to perform server-side invalidation/revocation rather than clearing cookies alone.
3. Use a shared atomic TTL store for failure counters; never trust unverified IP headers.
4. Add current-session and global-logout tests, multi-node tests, fake clock checks, and NAT cases.
5. Run SAST for logout anti-patterns and configs; run DAST/API tests with test accounts to confirm runtime behavior.
6. Triage separately: distinguish **broken revocation** from **account lockout policy**, ensuring one fix doesn't hide the other issue.

### 16.3. Practice questions

**Q1.** Does clearing the logout cookie in a browser prove the session was revoked? **No.** You must prove the server rejects the old ID.

**Q2.** If `S1` still works after a temp lock for bad passwords, is that automatically a vulnerability? **Cannot conclude without checking policy.** Temp lockouts often block only new logins; locking down all active access requires explicit session revocation/checks.

**Q3.** Is IP-only gateway rate limiting enough to stop password guessing on an account? **Not necessarily.** Distributed sources can target one account while NAT users suffer collateral blocks; use layered policies.

**Q4.** Why shouldn't you throw 10,000 password guesses at production to “verify rate limits”? **Risks locking real accounts, overloading systems, and violating scope.** Use fixtures, small thresholds, and simulated clocks/concurrency instead.

**Q5.** If Semgrep misses broken logout while API tests prove old sessions stay active, what is the verdict? **Confirmed runtime defect**; classify it as a Semgrep FN only if a rule was explicitly designed to catch that bug within scope—otherwise record a coverage gap and add tests.

## 17. Checklist Before Certifying Mechanisms Safe

- [ ] Session architecture documented (server-side, bearer token, JWT/refresh, SSO/OIDC).
- [ ] Logout revokes sessions/tokens across scope rather than merely deleting cookies.
- [ ] Auth cookies enforce `Secure`, `HttpOnly`, `SameSite`, and tight scope.
- [ ] Logout uses HTTP method and CSRF protection matching the auth model.
- [ ] Old session IDs fail after revocation takes effect, including across cluster nodes.
- [ ] Current-session logout, global logout, and forced revocation events distinguished.
- [ ] Idle/absolute timeouts and refresh-token rotation/revocation tested.
- [ ] Multi-dimensional rate limiting/throttling present, not solely IP or account.
- [ ] Failure counters update atomically with TTLs, store-failure policy, and concurrency tests.
- [ ] Temp lock/unlock policies prevent unauthenticated outsiders from forcing permanent DoS.
- [ ] Public responses never leak account existence or sensitive account status.
- [ ] MFA, password resets, and recovery flows carry separate limits and strong checks.
- [ ] Semgrep/CodeQL cover right modules, frameworks, and rulesets; alerts triaged by code path.
- [ ] ZAP/API tests run strictly on approved staging with synthetic accounts and capped traffic; zero live credential stuffing.
- [ ] Both HTTP responses **and** server session stores/counters/states verified via unit/integration tests.
- [ ] CI/CD separates confirmed security defects from incomplete scans, coverage gaps, and false positives.
- [ ] Redacted evidence stored with owners, release/commit IDs, test cases, and retest outcomes.

**Key Takeaway:** Three controls serve distinct roles yet operate together: **throttling caps attempt rates**, **account lockout manages login risk**, and **logout/revocation ends granted access**. Trustworthy security requires verifying both external HTTP behavior and internal server state; SAST inspects logic and config, DAST/ZAP observes runtime responses, and integration/security tests prove invariants and consistency across multi-session, multi-node, and multi-step flows.
