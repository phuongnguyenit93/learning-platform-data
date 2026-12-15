# Session test: testing session lifecycle security

> **Chapter:** Testing  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on session testing: verifying that sessions are created, maintained, renewed, expired, revoked, and propagated across nodes per policy; testing cookie/browser behavior, session fixation and CSRF defenses; and ensuring neither users nor workloads can use a session to cross authorization boundaries.

## 1. Learning objectives

After this lesson, learners can:

1. Build a threat model and test strategy for session-based authentication.
2. Distinguish unit, integration, contract, browser end-to-end, security, and resilience tests.
3. Test session creation, rotation, idle timeout, absolute timeout, and termination.
4. Verify cookie flags, session fixation protection, and CSRF controls.
5. Test concurrent sessions, multi-device behavior, and session limits.
6. Test logout, administrative revocation, credential resets, and revocation propagation.
7. Verify session store consistency, failover, and behavior when caches/databases fail.
8. Check authentication freshness, step-up, and resource/tenant authorization.
9. Use Java/Spring Security, MockMvc, and browser automation to test sessions.
10. Design test data, clocks, test isolation, and safe regression matrices.

## 2. Why test sessions separately?

Authentication may verify credentials properly yet still create or manage sessions improperly. A session not rotated after login can open the door to session fixation. Logout might only clear the browser cookie while the server keeps accepting the old session. One node might receive revocation events late and keep accepting a revoked session.

Session testing covers the entire lifecycle:

- Sessions are created after authentication and required factors complete.
- Session IDs change at critical trust transitions.
- Cookies are issued with proper security attributes.
- Idle timeouts and absolute timeouts are enforced.
- Sessions cannot be used after logout, revocation, or account disabling per policy.
- Session state remains consistent across instances.
- Step-up authentication does not unintentionally grant long-lived privileges out of scope.
- Requests carrying valid sessions must still pass authorization.

A test checking only that the login response returns 200 is insufficient. Cookies, server-side state, and subsequent requests using that session must be tested.

## 3. Threat model and test scope

Assets to protect:

- Session identifiers/cookies.
- Authentication context and assurance level.
- Account, tenant, and resource authorization.
- CSRF tokens and browser origin context.
- Session stores, caches, and revocation state.
- Refresh tokens or tokens bound to sessions.
- Device/session metadata and concurrent session policies.

Attackers may:

- Learn or fixate a session ID before the victim logs in.
- Steal cookies via XSS, malware, or endpoint compromise.
- Send cross-site requests so browsers automatically attach cookies.
- Replay logged-out or revoked sessions.
- Use a session on another node after failover.
- Exploit races between logout, refresh, and in-flight requests.
- Alter object IDs to read another user's or tenant's data.
- Rely on clock drift or stale caches to prolong sessions.

~~~mermaid
flowchart TD
    A["Authenticated browser/client"] --> B["Session creation and cookie"]
    B --> C["Session validation on each request"]
    C --> D["Authorization for action/resource"]
    D --> E["Session renewal / step-up"]
    E --> C
    C --> F["Logout / expiry / revoke"]
    F --> G["All nodes reject old session"]
    X["Attacker: fixation, theft, CSRF, replay"] -.-> B
    X -.-> C
    X -.-> D
    X -.-> F
~~~

Test scope must cover both happy paths and negative paths. Tests must not only prove that legitimate users gain access, but also prove that old, out-of-scope, cross-tenant, or revoked sessions are rejected.

## 4. Layering the test strategy

| Test type | Scope | Example |
|---|---|---|
| Unit test | State machine, expiry calculation, policy | Session expires once past absolute deadline |
| Component test | Session service/repository | Revoke writes marker and increments security version |
| Integration test | Application + session store + security filter | Login cookie is verified on subsequent requests |
| Contract test | Browser/client and server behavior | Cookie attributes, redirects, logout contract |
| End-to-end test | Real browser and multiple steps | Login, step-up, access, logout |
| Security test | Attack scenarios | Fixation, CSRF, replay, cross-tenant access |
| Resilience test | Node/store/network failures | Revoke propagation after Redis failover |
| Performance test | Load and contention | Session lookup p95/p99, concurrent logins |

Unit tests are fast and well suited for deterministic logic. Integration tests are essential for filter chains, cookie serialization, and shared stores. Browser tests are needed for `SameSite`, `Secure`, redirects, and real cookie-jar behavior. Do not attempt to simulate all browser behavior with MockMvc alone.

## 5. Defining the session contract before writing tests

Every system must document:

- When is a session created?
- Does the session ID rotate after login?
- Does the session ID rotate after privilege elevation?
- What are the cookie name, `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite`?
- What are the idle timeout and absolute timeout?
- Which requests count as activity?
- Is sliding expiration enabled?
- Is there a concurrent session limit?
- Does logout terminate a single session or all sessions?
- Which sessions are affected by password/MFA resets?
- What is the maximum revocation propagation time?
- Are sessions shared across subdomains/applications?
- When the store fails, how are requests handled?

Tests should pull values from the test environment's contract. Do not hard-code assumptions such as every system allowing multiple sessions or logout always revoking all devices.

## 6. Session creation and authentication gate

Fundamental checks:

1. Anonymous requests do not automatically create authenticated sessions.
2. Wrong passwords do not create authenticated sessions.
3. Incomplete mandatory MFA grants no full authenticated session.
4. Passkey assertions with wrong origin/RP ID/signature create no session.
5. Disabled/locked accounts receive no session per policy.
6. Successful login creates a new session with the right state and principal.
7. Sessions contain no passwords, OTPs, or raw credentials.
8. Session principals come from trusted authentication results, not request bodies.

If the framework creates an anonymous session for CSRF or request state, distinguish anonymous/pre-authentication sessions from authenticated sessions. Tests must not confuse the two.

### Incomplete authentication transactions

For multi-step MFA flows, a pre-authentication session should contain only the state needed to continue the challenge. It must not possess access privileges equivalent to an MFA-completed session.

Verify:

- Pre-auth sessions can call only appropriate challenge/verify endpoints.
- They cannot access data APIs or admin functions.
- Once the challenge expires, pre-auth state cannot proceed.
- Challenges obey one-time use rules.
- Completing MFA creates or upgrades the session per contract.
- Session IDs rotate at necessary boundaries to prevent fixation.

## 7. Session fixation

Session fixation occurs when an attacker knows or controls a session identifier before the victim logs in and then exploits the application preserving that same identifier after authentication.

Test:

1. Create an anonymous/pre-auth session.
2. Record the session ID before login.
3. Complete login.
4. Verify the new session ID differs from the old ID per contract.
5. Send a request with the old ID and verify there is no authenticated access.
6. Check that rotation does not break required CSRF/authentication state.

Transitions that may require rotation:

- Anonymous → authenticated.
- Password-only → MFA-complete.
- User → elevated/admin session.
- Reauthentication or account switching.

Rotating on every request is not strictly necessary. Overly frequent rotation can introduce concurrency bugs and UX issues; identify the right trust boundaries.

## 8. Cookie security attributes

For browser session cookies, verify:

| Attribute | Expectation and meaning |
|---|---|
| `Secure` | Sent only over HTTPS |
| `HttpOnly` | JavaScript cannot read the cookie directly |
| `SameSite` | Reduces cross-site cookie transmission per policy |
| `Path` | Restricts the path receiving the cookie |
| `Domain` | Does not widen the cookie to unnecessary subdomains |
| `Max-Age`/`Expires` | Matches session lifetime and persistence policy |
| Prefix | May use `__Host-` or `__Secure-` where supported |

Example cookie:

~~~http
Set-Cookie: __Host-SESSION=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

For `__Host-` cookies, `Secure`, `Path=/`, and no `Domain` attribute are required. Browsers enforce prefix rules; tests must verify actual headers and supported browser behavior.

Never write cookie values into test reports. Tests can verify cookie names, flags, and presence without saving raw values into artifacts.

### SameSite and cross-site flows

`SameSite=Lax`/`Strict`/`None` differently affect OAuth/OIDC callbacks, SAML POST bindings, and embedded flows. If `SameSite=None` is needed, the cookie must be `Secure` in modern browsers. Real browser tests must confirm callbacks work while CSRF protection remains intact.

Do not relax `SameSite` or drop CSRF tokens merely to make an integration test pass. Fix the test client or callback configuration per contract.

## 9. CSRF protection

With cookie-based authentication, browsers automatically send cookies on matching requests. An attacker can lure a user to another site to trigger requests on the user's behalf.

Test:

- State-changing requests missing a CSRF token are rejected.
- Wrong tokens or tokens from another session are rejected.
- Valid tokens matching the current session are accepted.
- `GET`/`HEAD` perform no business side effects.
- `Origin`/`Referer` validation operates per policy.
- Login CSRF and logout CSRF are addressed.
- JSON content types or custom headers are not relied upon as the sole protection.

`SameSite` is defense-in-depth, not a complete replacement for CSRF protection across all applications. Bearer tokens sent via the `Authorization` header have a different threat model than auto-sent cookies; test the appropriate client transport.

## 10. Idle timeout and absolute timeout

Timeout tests must be deterministic, not reliant on long sleeps:

- Sessions remain active before the idle deadline.
- Sessions are rejected after the idle deadline.
- Valid activity updates the idle deadline when sliding expiration is enabled.
- Activity never extends the absolute deadline.
- Pre-authentication sessions have their own timeouts.
- Pending step-up sessions expire on time.
- Clock skew does not keep sessions alive beyond policy.

Example:

~~~text
created_at = 10:00
idle_timeout = 15 minutes
absolute_timeout = 4 hours

activity at 10:10 -> idle deadline 10:25
activity at 10:20 -> idle deadline 10:35
no activity -> expires at 10:35

continuous activity cannot move absolute deadline beyond 14:00
~~~

Use a `Clock` abstraction in code to test boundaries before, at, and after deadlines. Integration tests must verify actual store TTL/expiry behavior because unit tests do not prove Redis/database expiration works properly.

## 11. Session renewal and rolling expiration

Rolling expiration updates the idle deadline upon qualifying activity. Verify:

- Only valid requests count as activity.
- Health checks, background polling, or attacker requests cannot keep sessions alive indefinitely beyond policy.
- Concurrent requests do not overwrite a newer deadline with an older timestamp.
- Renewal never exceeds the absolute lifetime.
- Session refresh does not drop the principal, CSRF state, or authentication context.
- Renewal after revocation is rejected.
- Cookie `Max-Age`/`Expires` updates properly when required by policy.

Not every endpoint should extend a session. Reading static resources or telemetry endpoints may not qualify as user activity.

## 12. Logout and session termination

Logout must be tested on both browser and server:

- Browser deletes the cookie or receives an expired cookie.
- Server-side session is invalidated/revoked.
- Old cookies cannot be reused.
- In-flight requests have defined behavior.
- The back button does not allow protected data to be re-fetched from the server.
- Logout endpoints have CSRF protection when using cookies.
- Logout is idempotent per contract.
- Logout does not accidentally clear another user's session due to shared cookie scope.

### Single-session vs. global logout

Distinguish:

- Logging out the current device/session.
- Logging out all sessions of a user.
- Admin revoking a specific session.
- Revoking all sessions after password/MFA reset.
- Revoking due to incidents or account disabling.

Test each semantic separately. Do not assume a single logout action takes effect across all RPs/IdPs unless federation logout is implemented.

## 13. Revocation and propagation in distributed systems

Across multiple nodes, sessions may be cached locally. Revocation events must reach all nodes before old sessions continue to be accepted past limits.

Test:

1. Create a session via node A.
2. Use the same session via node B.
3. Revoke at node A or the central session service.
4. Wait for event propagation per SLO.
5. Resend requests through all nodes.
6. Verify every node rejects the session.
7. Inspect cache invalidation and store versions.
8. Restart/fail over a node and verify the old session remains rejected.

Measure time from revocation commit to the final rejection. Do not check only the node that emitted the event.

### Revocation races

Test races between:

- Business requests and logout.
- Session refresh and revocation.
- Password reset and session renewal.
- Admin revocation and node failover.
- Concurrent requests updating last-access timestamps.

Define commit points and linearization semantics. For sensitive operations, if permissions or session state change before commit, services may need rechecks or optimistic version validation.

## 14. Concurrent sessions and multi-device policies

If the product limits session counts, test:

- New device login when under the limit.
- Login exceeding the limit.
- Policy rejecting the new session or revoking the old session per contract.
- Two concurrent logins do not exceed the limit due to races.
- Logging out one device does not affect other devices.
- Global logout terminates all sessions.
- Sessions carry appropriate client-type/device metadata.
- Device labels are not used as identity proof.

Quotas must be enforced atomically in the session store/service. Sequential tests miss races where two concurrent requests both read the current session count.

### Device binding

If sessions bind to device posture or keys, test:

- Valid proof-of-possession is accepted.
- Revoked keys/devices cannot keep using old bindings.
- Cloning cookies to another device is handled per policy.
- Device metadata is not trusted simply because the client sent it.
- Device re-enrollment requires identity verification and auditing.

## 15. Authentication freshness and step-up

A session may be valid yet have authentication too stale for sensitive actions.

Test:

- Regular endpoints accept valid sessions.
- Sensitive endpoints require `auth_time` within the freshness window.
- Password-only sessions are not treated as MFA-complete.
- Successful step-up updates the assurance context per contract.
- Step-up does not change subject/tenant.
- Failed step-up does not elevate privileges.
- Step-up grants apply only to specified actions/resources if required by policy.
- Sessions after step-up rotate if required.
- Revocation during pending step-up prevents the challenge from elevating the old session.

Do not infer assurance solely from having multiple factor metadata entries. Rely on defined issuer/policy semantics.

## 16. Authorization with a valid session

A valid session only verifies the principal/context. It does not automatically allow access to all resources.

Object-level tests:

- User A reading User A's resource is allowed per policy.
- User A reading User B's resource is denied.
- User in tenant A cannot access tenant B.
- Viewer role cannot perform updates/deletes.
- Admin session requires step-up/freshness for privileged actions.
- Disabled accounts or revoked memberships lose access within SLA.
- Clients cannot alter principal, role, or tenant via request body/headers.

Test IDOR/BOLA by swapping resource IDs, including hard-to-guess UUIDs. Tests must verify zero side effects and that responses leak no out-of-scope data.

## 17. Session store and distributed cache tests

Integration tests must verify real stores or compatible containers:

- Create/read/update/delete sessions.
- TTL and expiry precision.
- Concurrent updates.
- Serialization compatibility across app versions.
- Failover and reconnect.
- Eviction behavior.
- Replication lag.
- Cache invalidation.
- Security versions/revocation markers.

Tests using in-memory mocks do not prove Redis or database behavior. Use Testcontainers or dedicated integration environments for critical semantics.

### Failure behavior

When the session store is unavailable:

- Do not create unmanaged local authenticated sessions.
- Do not accept sessions solely from stale caches beyond policy.
- Do not skip revocation checks for sensitive actions.
- Return consistent error/degraded responses.
- Circuit breakers and timeouts prevent hanging requests.
- Recovery after reconnect does not resurrect revoked sessions.

## 18. Token-backed sessions and refresh

Some systems use opaque session handles, JWT access tokens, or refresh token families. Tests must distinguish:

- Session cookies vs. server-side session state.
- Access token expiry vs. session lifetime.
- Refresh token rotation.
- Reuse detection.
- Token revocation/introspection.
- Audience and scope.
- Local logout vs. RP/IdP logout.

Test:

- Expired access tokens are rejected.
- Valid refresh tokens rotate properly.
- Reused old refresh tokens are detected per policy.
- Session revocation affects refresh token families per contract.
- Tokens with wrong audiences cannot serve as sessions for other services.
- Clock skew does not allow tokens to be accepted beyond limits.

Do not assume deleting browser cookies revokes already-issued JWTs at resource servers. Test actual revocation/version/introspection mechanisms.

## 19. Browser end-to-end testing

Browser tests must verify real cookie and redirect behavior:

- Login forms and redirects.
- Cookie flags and domain/path.
- `SameSite` behavior across cross-site callbacks.
- Session ID rotation.
- CSRF token lifecycle.
- Logout and cookie deletion.
- Multi-tab behavior.
- Concurrent requests during session renewal/revocation.
- Back button and cached page behavior.

Use dedicated test accounts and environments. Never store cookie jars or HAR files containing tokens/sessions in public artifacts. If test frameworks capture videos/screenshots/network traces, verify redaction and access policies.

Browser automation does not prove all browsers/versions behave identically. Select a browser matrix based on support policy and flows involving cross-site behavior.

## 20. Test clocks and deterministic expiry

Do not use long sleeps in unit tests to wait for session expiration. Instead:

- Inject `Clock` into the session service.
- Use a fixed/mutable clock to advance past deadlines.
- Test the instant right before the deadline.
- Test exactly at the deadline per defined semantics.
- Test immediately after the deadline.
- Separate wall clocks from monotonic duration clocks.
- Integration tests verify real store TTLs.

Example:

~~~java
class SessionExpiryPolicy {
    private final Clock clock;
    private final Duration idleTimeout;
    private final Duration absoluteTimeout;

    SessionExpiryPolicy(
            Clock clock,
            Duration idleTimeout,
            Duration absoluteTimeout) {
        this.clock = clock;
        this.idleTimeout = idleTimeout;
        this.absoluteTimeout = absoluteTimeout;
    }

    boolean isExpired(Instant createdAt, Instant lastActivityAt) {
        Instant now = clock.instant();
        return !now.isBefore(createdAt.plus(absoluteTimeout))
            || !now.isBefore(lastActivityAt.plus(idleTimeout));
    }
}
~~~

The example uses an inclusive deadline rule: at the exact deadline timestamp, the session is expired. If the system chooses different semantics, adjust code and boundary tests accordingly.

## 21. Java/Spring: testing login and sessions with MockMvc

Example illustrating testing session fixation and cookie contracts in Spring Security. Endpoints, cookie names, and configurations must match the actual application.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionLoginIntegrationTest {
    @Autowired
    MockMvc mvc;

    @Test
    void loginRotatesSessionIdentifier() throws Exception {
        MockHttpSession beforeLogin = new MockHttpSession();
        String oldId = beforeLogin.getId();

        MvcResult result = mvc.perform(post("/login")
                .session(beforeLogin)
                .param("username", "test-user")
                .param("password", "test-password"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        HttpSession afterLogin = result.getRequest().getSession(false);
        assertThat(afterLogin).isNotNull();
        assertThat(afterLogin.getId()).isNotEqualTo(oldId);
    }
}
~~~

This is an illustrative skeleton; form login, CSRF, and session strategies may require additional test setup. With Spring Security, session fixation protection may change the session ID or create a new session depending on container/configuration. Tests should verify the behavior contract rather than assuming a specific implementation.

### Checking cookie flags

~~~java
@Test
void sessionCookieHasSecureAttributes() throws Exception {
    MvcResult result = mvc.perform(post("/login")
            .with(csrf())
            .param("username", "test-user")
            .param("password", "test-password"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    String setCookie = result.getResponse().getHeader("Set-Cookie");
    assertThat(setCookie).contains("Secure");
    assertThat(setCookie).contains("HttpOnly");
    assertThat(setCookie).contains("SameSite=Lax");
    assertThat(setCookie).contains("Path=/");
}
~~~

In HTTP test environments, `Secure` cookies may not be sent back by browsers. Use an HTTPS test setup or appropriate browser tests. Never drop `Secure` just for MockMvc convenience.

## 22. Java/Spring: testing logout and revocation

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionLogoutIntegrationTest {
    @Autowired
    MockMvc mvc;

    @Test
    void oldSessionCannotAccessProtectedResourceAfterLogout()
            throws Exception {
        MockHttpSession session = authenticatedSessionFor("test-user");

        mvc.perform(post("/logout")
                .session(session)
                .with(csrf()))
            .andExpect(status().is3xxRedirection());

        mvc.perform(get("/api/profile").session(session))
            .andExpect(status().isUnauthorized());
    }
}
~~~

`authenticatedSessionFor` is a test helper that should create sessions via a real authentication flow or controlled fixture. If merely injecting a fake `SecurityContext` into the session, tests must verify that the session repository and logout handler actually use the right keys/configuration.

For distributed sessions, run tests across multiple application instances and a shared store; a single MockMvc instance does not verify propagation.

## 23. Java/Spring: testing CSRF and authorization

~~~java
@Test
void stateChangingRequestRequiresCsrf() throws Exception {
    MockHttpSession session = authenticatedSessionFor("test-user");

    mvc.perform(post("/api/profile/email")
            .session(session)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"email\":\"new@example.test\"}"))
        .andExpect(status().isForbidden());
}

@Test
void userCannotReadAnotherUsersResource() throws Exception {
    MockHttpSession session = authenticatedSessionFor("user-a");

    mvc.perform(get("/api/users/user-b/profile").session(session))
        .andExpect(status().isForbidden());
}
~~~

Status 403/404 depends on the API contract and resource enumeration protections. Beyond the response, verify the database is unmodified and no side effects occurred. CSRF tests must run with the real security filter chain.

## 24. Test data and isolation

Session tests easily turn flaky when sharing accounts, cookies, or stores:

- Each test creates its own user/session or isolated namespace.
- Clean up sessions after tests.
- Never use production credentials.
- Never share static session IDs.
- Reset test clocks and store states.
- Isolate parallel tests by tenant/namespace.
- Use deterministic keys/fixtures only in test environments.
- Never log cookies/tokens in failure output.
- Mask secrets in screenshots, HARs, and CI artifacts.

Test isolation must extend to distributed stores. A global logout test must not break another test by sharing the same account.

## 25. Performance and concurrency testing

Session validation typically sits on the API hot path. Test:

- Lookup throughput under normal and peak loads.
- p95/p99 latency.
- Concurrent login and session creation.
- Concurrent renewal/updates.
- Concurrent logout and business requests.
- Revocation event fan-out.
- Session store saturation and connection pools.
- Expired session cleanup throughput.
- Memory/storage growth.

Load tests must not use real credentials or create millions of real accounts. Use synthetic identities, test keys, and bounded blast radius.

Verify retries do not create duplicate sessions or token families. If session creation is a side effect with an idempotency contract, test duplicate requests and post-commit timeouts.

## 26. Security regression cases

A minimum regression suite should cover:

- Session IDs are not preserved across login.
- Cookie flags are not lost after deployment.
- CSRF protection is not disabled.
- Logout invalidates server-side state.
- Revoked sessions are rejected across all nodes.
- Idle/absolute timeouts cannot be extended beyond policy.
- Account disabling/password resets take effect within SLA.
- Step-up does not elevate sessions for the wrong subject or tenant.
- Object-level authorization is always checked.
- Sessions are not created before mandatory MFA.
- Session store outages do not fail-open.
- Browser back/cache does not expose protected data.

Each security regression should have a reproduction test and assertions for both responses and state/side effects.

## 27. Session testing matrix

| Test | Expected result |
|---|---|
| Anonymous accesses protected endpoint | Prompted for authentication |
| Valid password login | Authenticated session created |
| Wrong password | No authenticated session created |
| Mandatory MFA incomplete | Only pre-auth state, no protected privileges |
| MFA completed | Session reaches policy assurance |
| Wrong passkey origin/RP ID | No session created |
| Login after anonymous session | Session ID rotates |
| Reuse old session ID after login | No authenticated access |
| `Secure`/`HttpOnly`/`SameSite` cookies | Headers and browser behavior match contract |
| Cross-site state-changing request missing CSRF | Rejected |
| CSRF token from another session | Rejected |
| Activity before idle deadline | Session remains valid |
| Activity after idle deadline | Session rejected |
| Continuous activity past absolute deadline | Session still expires |
| Renewal after revocation | Rejected |
| Current-session logout | Cookie and server-side state invalidated |
| Cookie replay after logout | Rejected |
| Global logout | All scoped sessions revoked |
| Password reset | Old sessions handled per policy |
| Account disable | Session no longer accepted |
| Concurrent logins exceeding session limit | Policy enforced atomically |
| Logout on one device | Other device sessions preserve state per contract |
| Revoke on node A, request via node B | Node B rejects within revoke SLO |
| Node restart after revocation | Old session not resurrected |
| Session store unavailable | Fail/degraded per policy, no fail-open |
| Stale replica promoted | Revocation/security version reconciled |
| Expired JWT | Request rejected |
| Refresh token reuse | Detection/revocation per policy |
| Wrong token audience | Rejected |
| Valid session, object belongs to another user | Authorization denies |
| Valid session, different tenant | Authorization denies |
| Step-up grant wrong resource/action | Cannot be used for other actions |
| Browser back after logout | Protected data not reloaded from server |
| Session ID appears in metrics/logs | Secret/identifier scan detects |
| Concurrent renewal and logout | Outcome follows ordering/commit policy |
| Clock boundary | Accurate expiry before/at/after deadline |
| Cookie `SameSite` in OIDC/SAML callbacks | Callbacks work and CSRF controls remain effective |
| Parallel test execution | Session and store state do not leak across tests |

The matrix should be tailored to the specific contract, but fixation, cookies, CSRF, timeouts, revocation, distributed consistency, and authorization categories must never be skipped.

## 28. Scenario analysis

### Scenario A: logout only deletes the cookie

The browser receives the logout response and deletes the cookie. An attacker holding a copy of the old cookie sends API requests and succeeds.

**Analysis:** Logout failed to invalidate the server-side session. Tests must replay the old cookie after logout and verify rejection across all nodes.

### Scenario B: login preserves the session ID

The application creates an anonymous session before login and keeps using that ID after password/MFA succeeds.

**Analysis:** Session fixation. Add session fixation protection and test ID rotation at trust transitions.

### Scenario C: session never expires while user stays active

Idle timeout resets on every request, yet absolute timeout is never enforced.

**Analysis:** Sliding expiration unintentionally became an infinite session lifetime. Clock tests must prove the absolute deadline never shifts.

### Scenario D: revocation fails to reach other nodes

Node A writes the revocation, yet Node B retains a stale cache and keeps accepting the session.

**Analysis:** Requires shared revocation state, event propagation, cache invalidation, and failover/restart tests. Measure revocation latency until final rejection.

### Scenario E: CSRF disabled to make login tests pass

An integration test disables the CSRF filter because POST requests returned 403.

**Analysis:** The test bypassed a security control. Use proper CSRF tokens/helpers and keep the real filter chain in integration tests.

### Scenario F: User A reads User B's resources

A's session is valid and the API returns resources by ID without checking ownership.

**Analysis:** Authentication passed, yet object-level authorization failed. Add tests swapping resource IDs and verifying zero out-of-scope data or side effects.

## 29. Process for building a session test suite

Before releasing a session implementation, determine:

1. What are the session contract, state machine, and source of truth?
2. How are pre-authentication and authenticated sessions distinguished?
3. At which trust transitions does the session ID rotate?
4. Which cookie attributes and browser matrix need verification?
5. How is CSRF protection tested on state-changing requests?
6. Do idle, absolute, and pre-auth timeouts have deterministic clock tests?
7. Do logout, single-session revocation, and global revocation have explicit semantics?
8. Are concurrent session limits enforced atomically?
9. Does revocation propagation have multi-node and failover tests?
10. Do session store outages/stale replicas fail safely?
11. Are authentication freshness and step-up bound to actions/resources?
12. Do object/tenant authorizations have negative tests?
13. Are cookies/tokens/session identifiers written into test artifacts?
14. Is test isolation safe under parallel execution?
15. Do performance/chaos tests have blast-radius limits and rollback plans?
16. Does the regression suite run in CI before release?

## 30. Key takeaways

- **Session testing must span the entire lifecycle.** Creation, rotation, usage, renewal, expiration, logout, and revocation.
- **Login success does not prove session security.** Inspect cookies, server-side state, and subsequent requests.
- **Session fixation, CSRF, and cookie flags are essential test categories.**
- **Idle timeout does not replace absolute timeout.** Activity must not extend sessions indefinitely.
- **Logout must invalidate sessions per server-side contract.** Clearing browser cookies alone is insufficient.
- **Distributed revocation requires multi-node and post-failover tests.** Measure time until the last node rejects the old session.
- **Valid sessions still require authorization.** Test IDOR/BOLA, tenant isolation, and action-specific permissions.
- **Use test clocks and test stores properly.** Unit mocks do not replace Redis/database integration tests and real browsers.
- **Keep test artifacts free of cookies/tokens.** Screenshots, HARs, traces, and CI logs are also data requiring protection.
- **A test passes only when the security outcome is right.** Returning a success response while permitting stale sessions or cross-tenant access is a test failure.

Good session testing proves that sessions are created properly after authentication, exist only within authorized lifetimes and scopes, revoke consistently across the system, and never turn a valid principal into excessive access. Combining unit, integration, browser, security, and resilience tests uncovers flaws across protocols, frameworks, browsers, and distributed state.
