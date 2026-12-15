# Session Testing in the IAM Identity Lifecycle

**Session testing** is the practice of verifying that login sessions are created, maintained, bounded, renewed, and terminated according to policy, while **no longer permitting unauthorized access** when a user logs out, is locked, changes permissions, or ends their relationship with the organization. In **Identity and Access Management (IAM)**, testing must cover session issuers, consuming applications, and **resource servers** enforcing authorization.

For example, a departed employee is disabled at the **Identity Provider (IdP)** yet the browser still holds an ERP application session cookie. If the ERP still allows invoice approval, the **Leaver** process has failed to eliminate the effective access path even though IdP account disablement succeeded. Proper testing must prove **requests to the ERP are denied**, rather than stopping at checking whether the account displays Disabled.

In the **Joiner–Mover–Leaver (JML)** identity lifecycle module, session testing connects **IdP, SSO, OAuth/OIDC, SCIM, RBAC/ABAC, service accounts, account deprovisioning, auditing, and reconciliation** to reduce residual access.

## 1. What Is a Session and What Is Tested?

A **session** represents authenticated interaction state between a client and a system over a bounded period. Implementations may use a **server-side session ID stored in a cookie**, a signed/encrypted state-carrying cookie, or **access tokens**. SSO can further establish distinct sessions at the IdP and within each application.

| Component | Example | Questions During Testing |
| --- | --- | --- |
| **IdP session** | Central login session | How does logging out/disabling at the IdP affect applications? |
| **Application/RP session** | ERP session cookie | Is the session terminated on time? |
| **Session identifier** | Random cookie value | Is it protected against guessing, fixation, and theft? |
| **Access token** | OAuth bearer token | Are issuer, audience, scope, and expiry enforced? |
| **Refresh token** | Credential used to obtain new access tokens | Are rotation, reuse detection, and revocation working properly? |
| **CSRF token** | Value protecting state-changing requests | Does it block cross-site forged requests? |
| **Authorization state** | Roles, groups, ABAC attributes | Are newly removed permissions still accepted via old sessions? |
| **Device/session record** | List of active sessions | Are target sessions accurately identified and revoked? |

**An OIDC ID token is not an API access token.** ID tokens generally let clients confirm a login event; APIs must validate supported access tokens or sessions alongside resource-level authorization.

## 2. Security Objectives of Session Testing

A test plan must prove:

1. **Proper session creation:** only authenticated and eligible identities receive sessions.
2. **Protection of session secrets:** session IDs/tokens never leak via URLs, logs, or insecure protocols.
3. **No session fixation:** session identifiers change when transitioning from unauthenticated to authenticated or elevating privileges, per design.
4. **Proper cookie management:** protective flags and cookie scopes are configured appropriately.
5. **Accurate timeouts:** idle timeouts and absolute lifetimes are enforced by the server/issuer.
6. **Controlled refresh:** token rotation, revocation, and reuse detection align with platform capabilities.
7. **Effective logout:** target sessions can no longer access resources once ended.
8. **Effective privilege changes:** revoked permissions can no longer be exercised out of policy.
9. **Effective JML:** Joiner, Mover, and Leaver alter session usability at the right moments.
10. **Verifiable evidence:** tests capture requests, states, traces, and authorization results.

**Merely closing a tab or deleting a cookie in one browser does not prove the server invalidated the session.** Re-test with a retained copy of the token/cookie under controlled test conditions.

## 3. Building a Session Lifecycle Test Matrix

| Phase | Expected Result | Negative Test |
| --- | --- | --- |
| **Pre-login** | Protected endpoints reject anonymous calls | Call API directly without cookie/token |
| **Post-authentication** | Session created for the exact subject | Reuse a pre-login fixated session ID |
| **Active use** | Permits only authorized actions | Access another tenant's resource |
| **Idle timeout** | Session expires after inactivity | Call API with the old cookie |
| **Absolute timeout** | Session does not live indefinitely despite activity | Send continuous keep-alives then test post-deadline |
| **Privilege elevation** | Appropriate step-up/rotation | Use old session for admin actions |
| **Logout** | Target session invalidated | Replay old cookie/token |
| **Logout all** | All in-scope sessions terminate | Use session on a second device |
| **Disable/Leaver** | No out-of-policy access remains | Use pre-existing RP session |
| **Revoked entitlement** | Actions under old privilege denied | Send token claiming stale role |
| **Compromised session** | Revocable and investigable | Reuse token post-revocation |

Real timeouts depend on the application and policy. **Never apply one arbitrary timeout figure to every account**; privileged sessions need stricter controls than routine business sessions.

## 4. Layers to Test End-to-End

```mermaid
flowchart TD
    U[Browser / client] --> IDP[IdP: authentication and SSO session]
    IDP --> RP[Application / Relying Party: local session]
    RP --> API[Resource Server / API]
    API --> PDP[RBAC / ABAC / policy checks]
    HR[HRIS / JML events] --> IAM[IAM/IGA: desired identity and entitlement]
    IAM --> IDP
    IAM --> CON[SCIM / connector]
    CON --> RP
    RP --> AUD[Session logs and audit]
    API --> AUD
    IAM --> AUD
```

The IdP may report an account disabled while the **application retains an independent session**, tokens stay unexpired, or APIs cache entitlements. Always test at least three points: **new login**, **refresh/reauthentication**, and **API calls using previously issued sessions**.

An HTTP 200 serving a cached page does not prove access remains active. Negative tests must hit **protected APIs** or privileged actions against safe test data.

## 5. Testing Login and Session Creation

Baseline tests:

- Accessing protected endpoints unauthenticated must be denied or redirected properly.
- Issue sessions only after authentication completes, including MFA if required by policy.
- New sessions must bind to the exact subject/tenant, never trusting client-supplied identity in request bodies.
- Never pass session IDs in URLs, query strings, or referrers.
- Never write secrets or tokens to public response caches or logs.
- For server-side session IDs, values must be unpredictable and reveal no privilege state.
- Login failure or logout must never leave a "half-authenticated" session holding full rights.
- If `remember me` is supported, test its separate lifetime and revocation.

**Session IDs differ from user IDs.** User IDs may appear in business payloads; session IDs/tokens are credentials requiring secret-grade protection.

## 6. Session Fixation and Rotation

**Session fixation** occurs when an attacker forces a victim to use a known session identifier that later gets promoted into an authenticated session. Sample test:

1. Start an anonymous session and record **session ID A** inside the test harness.
2. Log in successfully within the same browser/test client.
3. Verify the session ID/credential **changes** across the authentication transition when using session IDs.
4. Re-send A to a protected API: **must be rejected**.
5. For MFA step-up or admin elevation, verify corresponding rotation/reauthentication.
6. Confirm logout terminates the new session.

With stateless token architectures, protections differ from server-side session IDs. The goal remains the same: **never let a pre-auth attacker-fixable credential become post-auth access proof**.

Never log session A in production logs; tests retain only hashes or safe references.

## 7. Testing Cookie Security

| Attribute | Meaning | Test |
| --- | --- | --- |
| **Secure** | Browser sends cookie only over HTTPS | Inspect `Set-Cookie`; verify plain HTTP never leaks credentials |
| **HttpOnly** | Client JavaScript cannot read cookie | Verify flag; confirm script cannot read `document.cookie` |
| **SameSite** | Limits cross-site cookie transmission | Test cross-site behavior matching functionality |
| **Path/Domain** | Restricts where browser sends cookie | Verify domain/path are not wider than needed |
| **Expires/Max-Age** | Browser-side retention lifetime | Verify server still enforces expiration independently |
| **Host-only/`__Host-`** | Curbs scope/subdomain cookie overwriting | Check prefix and compliance requirements |

For `__Host-`-prefixed cookies, standard rules require **`Secure`, `Path=/`, and no `Domain`**. Never default sensitive sessions to `Domain=.example.com` when only one host needs them.

**`SameSite` does not replace full CSRF protection.** When cookie-authenticated endpoints mutate state, test CSRF tokens or suitable defenses and verify `Origin`/`Referer` checks where used.

## 8. Testing Idle Timeout and Absolute Timeout

**Idle timeout** tracks periods without valid activity; **absolute timeout** caps total lifetime from issuance or reauthentication.

```text
T0: login          -> session active
T1: last activity  -> idle timer resets if activity is valid
T2: idle limit     -> new requests rejected
T3: absolute limit -> session expires regardless of activity
```

Verification steps:

1. Create a session and record creation / last-activity times from a trusted source.
2. Test before deadline: valid requests succeed per policy.
3. After idle timeout: API rejects the expired cookie/session.
4. Create another session, send activity at short intervals, and test past absolute timeout.
5. Verify whether background requests, long polling, or WebSocket heartbeats reset the idle timer; behavior must match explicit policy.
6. Test clock skew, retries, and concurrent requests right at expiration boundaries.
7. Confirm the backend does not rely solely on browser cookie expiration.

**A "session expired" UI banner does not substitute for server-side checks.** Browsers can keep old cookies or attackers can replay credentials directly.

## 9. Refresh Tokens, Access Tokens, and Rotation

In OAuth/OIDC apps, **access tokens** and **refresh tokens** serve separate functions. Tests must distinguish:

| Scenario | Expectation |
| --- | --- |
| Valid access token matching issuer/audience/scope and unexpired | API checks authorization and may permit |
| Expired token | API rejects even if browser holds an IdP session |
| Wrong audience token | Resource server rejects |
| Invalid issuer/signature token | Rejected |
| Token lacking scope/role | Privileged endpoint rejects |
| Revoked refresh token | Cannot exchange for a new access token |
| Refresh rotation enabled | Old token cannot be reused out of policy |
| Reuse of already-rotated token | Triggers designed detection/response, e.g., revoking token family |
| Client or account disabled | Cannot keep minting new tokens out of policy |
| Copied token | Sender-constrained checks or abuse detection where supported |

**Rotation does not automatically invalidate unexpired access tokens.** Self-contained JWTs remain offline-verifiable until `exp` unless extra status checks or denylists exist. Tests must state **risk windows and revocation SLAs** clearly.

Never save real bearer tokens in CI logs, screenshots, tickets, or reports; use test tokens and redact sensitive values.

## 10. Logout and Logout-All

### Single-Session Logout

Test scenario:

1. Log in and save a valid test session/token.
2. Call a protected API to verify pre-logout access.
3. Execute logout via the app's supported mechanism.
4. Access via a normal browser: must prompt for login unless a live SSO session permits re-login.
5. Replay the **saved old session credential** against the protected API: must fail if server-side invalidation is required.
6. If old tokens cannot be revoked immediately, record the limitation alongside TTL/resource-side denial controls.

**Automatic SSO re-login after local logout** may be intended behavior. What tests must confirm is that **the old session is dead**, while any new session is cleanly created via a valid IdP flow.

### Log Out of All Devices

If the product offers **"Log out of all devices,"** create at least two independent sessions and test revocation across both. Some platforms have sync lag or cannot kill self-contained tokens instantly; document user-facing scope limits accurately.

## 11. SSO Logout: IdP, RP, and Applications

SSO simplifies logging into many apps yet introduces multiple session boundaries:

- **IdP session:** session with the identity provider.
- **RP/application session:** local session managed by the app.
- **OAuth access/refresh tokens:** separate lifecycles and specific audiences.
- **Backend/API sessions:** may not rely directly on browsers.

For OIDC, **RP-Initiated Logout**, **Front-Channel Logout**, or **Back-Channel Logout** may be implemented depending on platform support; never assume one logout standard is supported by every RP. For SAML, Single Logout carries configuration and platform limitations too.

Tests must confirm **apps A and B actually process logout per integration contracts**, never assuming "IdP logout" immediately kills every RP session. Late or dropped back-channel events leave residual sessions requiring alerts and reconciliation.

## 12. Testing Joiner: Effective Dates and Authentication

In **Joiner**, accounts may be prepared before the start date. Session tests must cover:

| Scenario | Expectation |
| --- | --- |
| Account provisioned before start date | Cannot log in or gain privileges before policy allows |
| Identity proofing incomplete | Cannot receive sessions with elevated privileges |
| HR status active and eligible | Can authenticate per policy |
| Mandatory MFA not yet enrolled | Cannot bypass to open privileged sessions |
| Birthright role assigned | Exact resource permissions without crossing tenants |
| Additional unapproved role | Session cannot access that role |
| Wrong account correlation | Never binds session to another person's identity |

**Account provisioning and session creation are distinct steps.** Seeing an account in IdP/SCIM does not mean sessions should immediately open application access.

## 13. Testing Mover: Mid-Session Role Changes

A **Mover** transferring from Finance to Analytics may still hold cookies/refresh tokens minted beforehand. If the app caches role claims, the old session could still approve invoices.

Test procedure:

1. Assign test user `invoice-approver`, log in, and confirm the role's action succeeds.
2. Send an authoritative Mover event.
3. IAM/connector removes the Finance role and grants Analytics per policy.
4. **Do not immediately log out the test client**: retain the old session to catch stale authorization.
5. Call `invoice.approve`: must be denied within the system's enforcement SLA.
6. Confirm Analytics APIs work only once new entitlements take effect.
7. Confirm newly issued tokens no longer contain Finance privileges.
8. Read back target app role/group state.
9. Confirm time-to-deny meets SLA and is audited.

**Mover is not merely updating an HR attribute.** If old roles persist via sessions or local assignments, fix authorization and target reconciliation.

## 14. Testing Leaver: Blocking Pre-Existing Access Paths

Leaver is especially critical because **you must never wait until the next review cycle** to cut off a departed user.

```mermaid
flowchart LR
    H[HR / contract: Leaver event] --> I[IAM: disable, revoke desired rights]
    I --> IDP[IdP: deny new auth/refresh]
    I --> APP[RP/SaaS: local session/role revoke]
    I --> API[API: runtime authorization deny]
    IDP --> T[Test new login]
    APP --> U[Test existing session]
    API --> V[Test existing access token]
    T --> W[Evidence / audit]
    U --> W
    V --> W
```

Required test matrix:

| Access Path | What to Verify Post-Leaver |
| --- | --- |
| New IdP login | No longer allowed |
| Pre-Leaver RP session | Cannot continue out-of-policy actions |
| Refresh token | Cannot mint new access tokens for ineligible account |
| Unexpired access token | Handled per designed revocation mechanism and SLA |
| SaaS local role | Deprovisioned/disabled or runtime-denied |
| Secondary/privileged accounts | No access remaining |
| SSO session in another browser | Cannot restore unauthorized access |
| Mobile/offline client | Blocked upon reconnecting with state synchronized |
| Personal API keys or delegated grants | Revoked once basis ends |
| Audit | Records exact denial timestamps and remaining discrepancies |

**SCIM `active=false` does not guarantee all RP sessions, refresh tokens, or API tokens stop working immediately.** Verify at resource servers and document technical limits clearly.

## 15. RBAC/ABAC, Tenants, and Step-Up Authorization

A valid session proves only one layer of authentication; **authorization** still governs specific actions.

Tests should cover:

- Reader roles cannot call writer APIs.
- Tenant A subjects cannot access Tenant B resource IDs.
- Users holding a role outside a project cannot bypass ABAC project scoping.
- Payment approvals enforce **Separation of Duties** at the transaction level.
- Sensitive operations require **step-up MFA or re-authentication** per policy.
- After role downgrade, old sessions retain no revoked privileges.
- After resource ownership changes, permissions reflect current policy.
- Tokens minted for service X cannot call API Y solely on a valid signature.

**Do not only test that the UI hides buttons**: send requests directly to protected backends in test environments using approved identities and test data.

## 16. Testing Session Concurrency and Device Management

Some systems allow multiple concurrent sessions; others cap session counts or support per-device revocation. Tests should verify:

1. Two browsers/devices logging into the same identity create two distinct sessions.
2. Logging out one session affects or preserves the other **strictly per policy**.
3. Logout-all takes effect across every session in published scope.
4. Users can view active sessions if the product offers that feature.
5. Password changes or MFA resets trigger policy-defined session actions, never guesswork.
6. Concurrent logins/logouts cause no races resurrecting revoked sessions.
7. In-flight requests running during logout/revocation behave consistently.
8. Session limits, device binding, and session lists are enforced server-side.

Never assume "one session per account" is a universal rule. Policies depend on app type, risk, and business UX.

## 17. CSRF, XSS, and Session Leakage

### CSRF

Where browsers attach cookies automatically to state-changing calls, attackers try tricking victims into sending unintended mutations. Test:

- `POST`/`PATCH`/`DELETE` requests missing CSRF tokens or valid origin proof.
- Requests from disallowed origins.
- Requests pairing a valid cookie with another session's CSRF token.
- `SameSite`/`Lax` and cross-site navigation matching real browser behavior.
- Endpoints for logout, email change, MFA change, or privilege grants enforce proper protection.

### XSS and Token Protection

`HttpOnly` reduces JavaScript cookie reads yet **does not stop all XSS impact**: malicious scripts on the same origin can still send cookie-bearing requests. Test output escaping/CSP and content-handling rules, without mistaking them for session management.

Avoid storing sensitive bearer access tokens where untrusted JavaScript can read them when safer architectures exist.

### Leakage via Logs/URLs

Check URLs, referrers, response headers, reverse proxy logs, error traces, and distributed tracing to confirm session IDs, access tokens, and refresh tokens never leak. Redact credentials in test reports; real secrets never belong in evidence.

## 18. Testing Networks, APIs, and Caches

Session testing must examine scenarios beyond happy-path browser flows:

| Scenario | What to Verify |
| --- | --- |
| Connection drops during logout | Backend still records revocation or client safely retries |
| API caching | Sensitive data never served to subjects who lost access |
| CDN/reverse proxy | Private responses never shared out of policy |
| WebSockets | Old connections handled when sessions expire or permissions revoke |
| Long-running requests | Permissions controlled for long tasks per policy |
| Mobile/offline | Session/permission state updates upon reconnecting |
| Clock skew | Token `nbf`/`exp` evaluated with bounded leeway |
| Multi-region replication | Revocation propagation and latency limits |
| Network retries | Late revocation/login retries never mint improper sessions |
| Back-channel logout | Messages verified; duplicates handled idempotently |

**An HTTP 200 from a cached page does not mean permissions stay active**, yet serving sensitive cached data to someone who lost access remains a defect to fix. Tests must separate client caches, CDNs, and origin authorization.

## 19. Session Management for Service Accounts

**Service/machine identities** generally use OAuth access tokens, API keys, mTLS certificates, or workload tokens rather than browser sessions. Testing still follows credential and permission lifecycle principles:

- Invalid credentials cannot exchange for new tokens.
- Tokens enforce proper issuer, audience, scope, and expiry.
- Deprovisioned principals cannot keep executing out-of-policy actions.
- Key rotation does not leave old keys active indefinitely.
- Revoked workload federation trust blocks exchanging assertions for new tokens.
- Service account roles/ACLs are removed on target APIs/databases.
- Residual windows for unexpired self-contained tokens are bounded per system design.
- Human owners who Move/Leave lose access to fetch secrets or trigger jobs.

**Do not call a static API key a browser session**, yet testing **live access paths post-revocation** shares the exact same security goal.

## 20. Illustrative Automated Test Model

Integration tests can use **test users, test clients, test resources**, and controllable clocks inside a test environment.

```text
test "revoked user session cannot approve invoice":
    user = create_test_identity(role="invoice-approver")
    session = login(user)
    invoice = create_test_invoice(tenant=user.tenant)

    assert api.approve(invoice, session) == ALLOW

    iam.revoke_role(user, "invoice-approver")
    wait_until_authoritative_revoke_propagated()

    assert api.approve(new_test_invoice(user.tenant), session) == DENY

    evidence.record(
        identity_id=user.id,
        session_ref=masked_reference(session),
        event="role-revoked",
        observed_result="DENY"
    )
```

This is **pseudocode**, not runnable syntax. `wait_until_authoritative_revoke_propagated` needs an **explicit timeout and SLA** so tests neither hang indefinitely nor mask sluggish systems. To verify "immediate cutoff," fire requests right after the event and measure real latency.

Automation principles:

1. Provision dedicated test identities/resources; never touch live data.
2. Use headless API clients independent of UI to exercise backend authorization.
3. Use deterministic clocks/timers for timeout tests.
4. Avoid fixed sleeps when source/propagation state can be observed directly.
5. Mask tokens, cookies, and session IDs in assertions/reports.
6. Clean up test accounts and sessions after runs.
7. Test negative paths alongside positive paths.
8. Track results by application, tenant, policy version, and release.

## 21. JML and Concurrency Test Matrix

| Case | Expected Result |
| --- | --- |
| Joiner before effective date with pre-created account | No privileged session issued before policy permits |
| Eligible Joiner + valid MFA | Session created with exact permissions |
| Mover loses Finance role | Old session cannot continue approving Finance |
| Mover receives new role | New actions allowed only once eligible |
| Leaver IdP disable | No new logins and no out-of-policy session restoration |
| Leaver with lingering RP cookie | Protected ERP operations denied within SLA |
| Leaver refresh token | Cannot issue new tokens |
| Two sessions for same identity, revoke all | Both handled per published capability |
| Duplicate logout | Never recreates session |
| Unexpired self-contained access token | Residual window measured alongside resource-side checks |
| Service account trust revoked | No new tokens issued from old trust |
| Out-of-order Mover and Leaver events | Stale grants never overwrite Leaver |
| Concurrent grant and revocation | Never restores basis-less permissions |
| Stolen session on another device | Revoked and alerted per design capabilities |

In test pipelines, IAM events may flow asynchronously; distinguish **event received**, **connector processed**, **observed permissions updated**, and **API actually denied**.

## 22. Tooling and Observation Methods

Sources of evidence include:

- Browser developer tools to inspect cookie attributes **without sharing secret values**.
- HTTP test clients running in authorized environments with test tokens.
- API integration tests calling protected endpoints.
- IdP audit logs and session/logout notifications.
- Application logs for session creation, refresh, revocation, and termination.
- Resource server logs recording Permit/Deny authorization decisions.
- IAM/IGA provisioning records and SCIM connector results.
- Distributed traces linked by correlation IDs instead of bearer tokens.
- Test clocks or shortened-TTL test environments to verify expiration logic.

Never rely solely on a UI screenshot showing "You are logged out." The strongest proof is **a controlled request using the exact old credential getting rejected by the backend**.

## 23. Auditing and Session Quality Metrics

Minimum test evidence captures: **test case ID, identity ID, masked session reference, IdP/RP, resource/action, policy version, lifecycle event, timestamp, expected/actual outcome, and remediation status**.

| Metric | Interpretation |
| --- | --- |
| **Time to deny after Leaver** | Time from Leaver event until old requests fail |
| **Time to deny after role revoke** | Delay until access drops after Mover or access review |
| **Logout invalidation success rate** | Share of old sessions properly blocked per policy |
| **Token replay window** | Window during which stale tokens remain usable |
| **Cross-tenant authorization failures** | Tested tenant-isolation breaches |
| **Refresh reuse alerts** | Detected out-of-policy refresh token reuse |
| **Session fixation test pass rate** | Session identifiers rotated across auth state changes |
| **Cookie protection coverage** | Share of apps with compliant cookie attributes |
| **SSO logout propagation latency** | Delay across IdP/RP/target sessions |
| **Residual privileged sessions** | Admin sessions left open after revoke or incident close |
| **Unverified Leaver sessions** | Sessions lacking target-side denial evidence |
| **Session incident response time** | Time to revoke and verify upon session compromise |

**Never write raw session IDs, refresh/access tokens, OTPs, or cookies into audits.** Keep masked references, enforce integrity, and restrict report access.

## 24. Common Mistakes When Testing Sessions

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Testing only successful login | Misses logout and residual sessions | Test the entire lifecycle |
| Clearing only browser cookies | Server session may remain active | Replay saved test credentials |
| Equating IdP logout with RP logout | Apps hold independent sessions | Test every RP |
| Checking only SCIM `active=false` | Local tokens/roles may stay usable | Run negative API tests |
| Checking only hidden UI buttons | Direct API calls may still Permit | Hit protected backends |
| Testing only idle timeout | Sessions could still live forever | Test absolute timeout |
| Confusing ID tokens with access tokens | Tests the wrong authorization layer | Distinguish token purpose/audience |
| Ignoring cached/group claims | Mover rights linger in sessions | Test stale roles/permissions |
| Printing bearer tokens to CI logs | Leaks credentials in artifacts | Mask/redact and use test identities |
| Testing only one device | Logout-all goes unverified | Test concurrent sessions |
| Checking only HTTP 200/302 | Caches/redirects hide real status | Hit protected endpoints and verify effects |
| Not measuring propagation | Unaware how long Leavers retain access | Measure time-to-deny against SLA |
| Testing on real accounts | Risks disrupting access and security | Use authorized test environments |

## 25. Pre-Release Testing Checklist

- [ ] Anonymous callers cannot reach protected APIs.
- [ ] New sessions bind to the exact identity, tenant, and auth context.
- [ ] Session identifiers are protected and rotated at appropriate auth boundaries.
- [ ] Cookies set `Secure`, `HttpOnly`, `SameSite`, and proper scopes per design.
- [ ] Zero session/token leaks via URLs, logs, referrers, or caches.
- [ ] Idle timeout enforced server-side.
- [ ] Absolute timeout enforced server-side.
- [ ] Access tokens with wrong issuer/audience/signature/expiry rejected.
- [ ] Refresh rotation/revocation/reuse follow policy.
- [ ] Logout invalidates old sessions per published behavior.
- [ ] Logout-all verified across multiple devices.
- [ ] SSO logout propagation measured per RP.
- [ ] State-changing requests enforce appropriate CSRF defense.
- [ ] Step-up MFA/reauth enforced for privileged operations.
- [ ] Movers lose old permissions within SLA, including pre-event sessions.
- [ ] Leavers cannot log in, refresh, or use old sessions against policy.
- [ ] Revoked service identities mint no new tokens and keep no out-of-policy access.
- [ ] WebSockets/API caches tested against permission changes.
- [ ] Race conditions and duplicate/out-of-order JML events handled.
- [ ] Evidence redacts credentials and links to audits.
- [ ] Negative authorization tests run at resource servers.

## 26. Self-Check Questions

**Scenario A:** User clicks Logout, browser clears the cookie, yet a request sending a saved copy of the old cookie still calls the API successfully. Does this satisfy session invalidation? **No**, if the feature promises invalidation; the backend must reject old credentials or clearly disclose mechanism limits.

**Scenario B:** A Leaver is disabled at the IdP yet an RP session still approves invoices. What is missing? **Revocation or runtime authorization checks at the RP/API**, not only the IdP.

**Scenario C:** An access token carries a valid signature yet `aud` targets a different API. Should it be accepted? **No.** Resource servers must verify audience.

**Scenario D:** A Mover loses the Finance role while their cookie session carries earlier Finance claims. What is the right test? **Call a Finance-restricted API using the old session and verify Deny within SLA.**

**Scenario E:** After logging out of ERP, the browser immediately logs back in via SSO. Does that prove logout is broken? **Not from that symptom alone.** Distinguish the old ERP session being invalidated from a brand-new session legitimately created via a live IdP session.

**Scenario F:** A self-contained JWT has 5 minutes left after client secret rotation. Can we promise the token stops working instantly? **No, without revocation/resource-side checks.** Document the risk window.

**Scenario G:** An app hides the Admin button once a role is revoked, yet direct API calls still succeed. Is security adequate? **No.** Authorization must be enforced on the backend.

## Key Takeaways

**Session testing in IAM** must prove sessions are **created properly, protected properly, expired properly, and stop granting out-of-policy access after logout, Mover, Leaver, or revocation**. Distinguish **IdP sessions, RP sessions, access tokens, refresh tokens, cookies, and runtime permissions**; measure **time-to-deny** at APIs rather than watching UI banners or provisioning flags alone. Combine **IdP/SSO, OAuth/OIDC, SCIM, RBAC/ABAC, service identities, JML, auditing, and reconciliation** to uncover and eliminate **lingering sessions and tokens carrying residual access**.
