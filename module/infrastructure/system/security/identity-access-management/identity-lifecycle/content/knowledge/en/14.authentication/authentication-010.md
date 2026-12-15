# Testing Authentication in IAM Identity Lifecycle Management

> **Chapter: Authentication.** Authentication testing aims to prove that a system creates or maintains access sessions solely for **the right subject**, using **policy-permitted methods and assurance levels**, while denying invalid, spoofed, or expired flows. In the IAM Identity Lifecycle module, testing does not stop at login forms: it must verify the impact of **Joiner–Mover–Leaver**, IdP, SSO, tokens, sessions, MFA, recovery processes, and target applications.

## Learning Objectives

After this lesson, you can:

1. Define the scope of authentication testing, distinguishing it from identity proofing, authorization, and provisioning.
2. Build a test matrix covering positive, negative, boundary, abuse, recovery, and session-control flows.
3. Safely test password, MFA, passkey/WebAuthn, OIDC or SAML SSO flows, and token management.
4. Prove that activation, role changes, suspension, and identity revocation in **Joiner–Mover–Leaver** accurately affect login eligibility at both the IdP and applications.
5. Organize automated testing, fault injection, audit observation, and checks on non-SSO access paths.
6. Define pass criteria, evidence limits, and security-defect handling prior to production rollout.

## 1. What Does Authentication Testing Need to Verify?

**Authentication** is the process of verifying evidence that an accessing subject controls a trusted authenticator or method. For example: a user logs in with a passkey, password plus MFA, or an enterprise app accepts authentication results from an IdP via OIDC/SAML.

Sound testing must verify both **allowed paths** and **prohibited paths**, observing actual outcomes at the point of access. A "Login success" UI banner does not prove the token is valid, the session is bound to the right User, the app validates tokens properly, or revocation actually takes effect.

### Do not conflate with three related concepts

| Activity | Core Question | Test Example |
| --- | --- | --- |
| **Identity proofing** | Has the initially declared identity been verified and bound to the right person? | New hire completes valid proofing before enabling sensitive accounts. |
| **Authentication** | Does the person/device in the login flow prove a valid subject? | Wrong OTP or forged WebAuthn assertion must be denied. |
| **Authorization** | Is the authenticated subject permitted to perform the action on this resource? | User holds a valid session yet cannot modify another tenant's data. |
| **Provisioning** | Have required users, groups, and accounts been created or revoked at targets? | SCIM User disabled post-Leaver, yet actual app login must still be tested. |

**A successful login test does not replace authorization tests.** And a successful SCIM response does not prove applications stopped accepting tokens, sessions, or credentials.

### Key questions

- Who is the actual **subject** post-authentication? Do namespace, issuer, and tenant match?
- Does the method used satisfy policy for the user, resource, and risk tier?
- Can tokens/assertions be forged, replayed, injected, mis-audienced, or swapped across clients?
- When an account is suspended, a contract expires, or a Leaver takes effect, which auth paths remain active?
- Are new and old sessions handled as designed at both the IdP and applications?
- Do logs prove results without exposing passwords, OTPs, session cookies, or tokens?

## 2. Defining Scope, Threat Model, and Acceptance Criteria

Do not start with random password-guessing scripts. First diagram **trust boundaries** and the authentication channels actually present in the system.

~~~mermaid
flowchart LR
    U["User / device"] --> B["Browser or mobile app"]
    B --> IDP["IdP<br/>Password, MFA, passkey"]
    IDP --> SSO["OIDC / SAML<br/>Authentication results"]
    SSO --> APP["Business app<br/>session & token validation"]
    APP --> API["API / resource<br/>authorization"]
    HR["HR / JML source"] --> IAM["IAM / IGA<br/>lifecycle & policy"]
    IAM --> IDP
    IAM --> SCIM["SCIM / connectors"]
    SCIM --> APP
    IAM --> AUD["Audit / monitoring"]
    IDP --> AUD
    APP --> AUD
~~~

The diagram is conceptual. Real flows may involve BFFs, API gateways, native apps, multiple IdPs, brokers, or federation; testing must align with approved designs and integration contracts.

### Risk matrix

| Risk | Example | What Tests Must Prove |
| --- | --- | --- |
| **Account takeover** | Outsider hijacks password reset or MFA enrollment. | Recovery verifies the right person and alerts on sensitive events. |
| **Credential stuffing / guessing** | Repeated password attempts across many accounts. | Anti-abuse defenses operate without leaking identity existence. |
| **Phishing / replay** | OTP, assertion, or auth code replayed. | Challenge/correlation validated; expired/used evidence cannot be reused. |
| **Token substitution** | Client/tenant A token submitted to client/tenant B. | Issuer, audience, scope, and protocol bindings checked. |
| **Session fixation / hijacking** | Retaining pre-login session ID or reusing stolen cookies. | Sessions regenerated/bound and protected where needed. |
| **Stale authentication** | User is Leaver yet app accepts old sessions. | Revocation timing, logout, and compensating controls meet policy. |
| **MFA downgrade** | Fallback flow skips mandatory factors. | Assurance cannot be lowered outside approved exceptions. |
| **Identity confusion** | Logging into tenant A links to tenant B identity. | Subject and account mapping validated. |
| **Unmanaged credentials** | PAT or local password works despite locked SSO. | Independent paths tested with dedicated revocation mechanisms. |

**Acceptance criteria must tie to policy**, such as which privileges require phishing-resistant MFA, when fallbacks are permitted, session lifetimes, which systems require immediate revocation, and what residual window is acceptable if a platform lacks instant revocation.

Never hardcode a single timeout, lockout, or SLA across every organization; calibrate to sensitivity, accidental lockout risk, and platform capabilities.

## 3. Designing Test Data and Safe Environments

Authentication tests handle sensitive secrets, accounts, and policies. Use **isolated integration/staging environments**, synthetic data, dedicated namespaced identifiers, official test endpoints, and restricted access.

### Baseline dataset

| Test Identity | Lifecycle Status | Method | Purpose |
| --- | --- | --- | --- |
| **joiner-pending** | Prior to activation date | Enrollment incomplete | Prove business privileges cannot be used early. |
| **employee-active** | ACTIVE | Passkey or password + MFA | Verify successful login. |
| **employee-no-mfa** | ACTIVE | Missing mandatory factor | Verify enrollment/step-up prompt. |
| **employee-suspended** | SUSPENDED | Held prior credentials | Verify blocking new flows and old-session policy. |
| **employee-leaver** | TERMINATED | Held SSO/session/token pre-event | Verify multi-channel revocation. |
| **contractor-expired** | Contract ended | Linked SaaS account | Verify access cutoff and local accounts. |
| **privileged-admin** | ACTIVE with sensitive rights | Strong MFA + PAM/JIT per policy | Verify step-up authentication. |
| **service-workload** | Valid workload | Workload federation/mTLS per design | Verify machine identity without human login flows. |

Add edge cases for **same name different people, email changes, different tenants, uncertain account links, stale tokens, and multi-device sessions**. Ensure tests never accidentally notify real employees or mutate production user accounts.

### Fixture controls

1. Provision test accounts through the same intended channels, retaining identityId and local account IDs.
2. Create **test authenticators** via IdP-supported APIs/flows; never commit OTP seeds or private keys into source code.
3. Use mock clocks or test-system time controls for expiration milestones; avoid long sleep-based tests.
4. Separate test issuers, audiences, client IDs, redirect URIs, certificates, and keys from production.
5. Clean up accounts, sessions, and credentials post-run; retain minimal masked logs.
6. Ensure repeatability: test results do not depend on leftover sessions from prior runs.

**Never run brute-force, enumeration, or real account revocation tests in production without scoped testing authorization and traffic limits.** Abuse cases can run via controlled simulations in staging.

## 4. Baseline Login Test Matrix

### Positive and negative cases

| ID | Scenario | Expectation |
| --- | --- | --- |
| AUTH-01 | ACTIVE user submits valid credentials and completes mandatory factors. | Authentication succeeds; right subject; session carries compliant attributes. |
| AUTH-02 | Wrong password or invalid authentication proof. | Denied; no valid session created; no secrets leaked. |
| AUTH-03 | Non-existent user. | Denied without easily revealing whether the user exists. |
| AUTH-04 | SUSPENDED/TERMINATED user attempts new login. | Denied per policy across all managed channels. |
| AUTH-05 | Pre-start-date user tries using pre-provisioned account. | No business resource access; limited enrollment if permitted remains bounded. |
| AUTH-06 | Revoked credential or removed MFA factor. | Cannot be reused. |
| AUTH-07 | Login with wrong tenant/issuer attribute. | Cannot become a session in another tenant. |
| AUTH-08 | Concurrent logins on two different devices. | Follows session concurrency policy without mixing subjects or rights. |
| AUTH-09 | User changes password or authenticator. | Handles old sessions and step-up per policy without silently lowering assurance. |
| AUTH-10 | Connection drops mid-authentication. | No "half-authenticated" session created; safe retry. |

### Properties of a passing result

Check beyond HTTP status codes:

- **Subject:** right immutable ID, issuer, tenant, and IAM identity mapping.
- **Authentication context:** satisfies policy-required method and assurance level.
- **Session:** created after valid authentication, proper expiration and cookie/token mechanics.
- **Authorization boundary:** accesses only resources within permitted scope.
- **Audit:** logs outcome category and correlation ID without exposing raw credentials or tokens.
- **Failed attempt:** neither issues nor leaks a usable session/token.

On failed logins, tests must verify **absence of invalid side effects**: no auto-unlocking accounts, no privilege escalation, no refresh token issuance, and no resuming a revoked session.

## 5. Testing MFA, Passkeys, and Step-Up Authentication

**MFA (multi-factor authentication)** uses at least two independent authentication factors per policy; repeating the same factor type twice does not automatically form strong MFA. Distinguish **phishing-resistant MFA** (such as properly deployed WebAuthn/FIDO2) from OTPs or pushes that can be phished and relayed in some scenarios.

### MFA matrix

| Scenario | What to Verify |
| --- | --- |
| Primary credential valid, MFA valid | Completes auth only once all policy factors pass. |
| Primary credential valid, wrong OTP | No successful session/step-up; retry throttling enforced. |
| Expired or reused OTP | Rejected per policy and replay controls. |
| Challenge submitted twice / out of order | Rejects stale state or mismatched sessions. |
| Push declined or timed out | Never treated as approval. |
| User rejects MFA then retries | Retries follow rate limits and valid state machine. |
| Missing mandatory factor | Forces enrollment or controlled fallback; never skips security. |
| Enrolling new MFA | Verifies control over current identity; cannot add factor to another account. |
| Removing final factor | Checks approval/recovery and alerts per policy. |
| Privileged rights require step-up | Low-assurance session cannot perform sensitive operations. |

### Passkeys/WebAuthn

For passkeys or WebAuthn authenticators, test:

1. Registration challenges are generated securely, bound to the request, and not arbitrarily reused.
2. **Origin** and **Relying Party ID (RP ID)** match the app; reject registrations or assertions from unpermitted origins.
3. Assertions bind to the right session/subject challenge, registered account credential public key, and valid signature.
4. **User presence/user verification** is checked per policy requirements and authenticator flags.
5. Deleted/revoked credentials cannot log in, even if other User details remain valid.
6. Cross-device passkey sync and account recovery flows do not inadvertently bypass policy.
7. Regarding sign counters, recognize not every authenticator maintains a strictly incrementing counter; do not write tests treating counter 0 as automatic compromise.

**Passkeys do not replace identity proofing.** Proof of credential possession only holds meaning when bound to the right identity and recovery is protected.

### Recovery and fallbacks

Account recovery is an often-overlooked attack path. Include tests for uncontrolled recovery emails/phones, reused recovery codes, factor-change requests from unfamiliar sessions, MFA resets while User is suspended, and unauthorized support administrators.

Fallback flows must **meet policy-required assurance** or have governed, time-limited, audited exceptions. Never let guessable security questions or a compromised email channel automatically nullify all MFA requirements on privileged accounts.

## 6. Testing OIDC and OAuth SSO

**OIDC (OpenID Connect)** adds an identity/authentication layer over OAuth 2.0; **OAuth 2.0** itself mainly addresses access delegation, so an arbitrary access token should not be treated as user login proof. Applications must validate authentication outcomes per **protocol and expected token type**.

### Authorization Code and PKCE flow

For appropriate clients, typically test **Authorization Code Flow with PKCE**, checking anti-CSRF state, registered redirect URIs, and safe code handling.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as App / OIDC Client
    participant I as IdP / Authorization Server
    participant A as API
    U->>C: Initiate login
    C->>C: Generate state, nonce (if used), PKCE verifier
    C->>I: Authorization request + code_challenge
    I->>U: Authenticate and MFA per policy
    U-->>I: Complete
    I-->>C: Redirect + authorization code + state
    C->>C: Validate state and callback
    C->>I: Exchange code with code_verifier
    I-->>C: Token response
    C->>C: Validate ID token, issuer, audience, nonce (if used)
    C->>A: Call API with appropriate access token
    A-->>C: Verify token and resource permissions
~~~

Elements to test per flow configuration:

| Component | Positive Test | Negative Test |
| --- | --- | --- |
| **Redirect URI** | Only registered callbacks succeed. | Other redirects, open redirects, or non-allowlisted callbacks rejected. |
| **state** | Callback binds properly to requesting session. | Missing/wrong/reused state fails login. |
| **PKCE** | Code exchanges with matching verifier. | Wrong verifier fails exchange; unauthorized downgrades rejected. |
| **Authorization code** | Unexpired, single-use, right client/redirect binding. | Expired, reused, or cross-client codes rejected. |
| **ID token** | Valid signature, issuer, audience, timestamps, and required claims. | Forged tokens or wrong issuer, audience, signature, exp/nbf rejected. |
| **nonce when used** | Value in ID token matches request. | Mismatched nonce fails corresponding login. |
| **Token type** | API uses access token with matching audience/scope. | Reject ID tokens used as access tokens or tokens for other resources. |
| **Signing keys** | Key rotation via JWKS/trust handled smoothly. | Non-allowlisted algorithms and untrusted keys rejected. |
| **Token refresh** | Timely refresh per policy. | Revoked, mismatched-client, or reused refresh tokens handled per design. |

**Do not assume every claim or nonce rule applies identically across all flows.** Consult the specification, security profile, and active IdP–client contract; tests must align with approved policy.

### Commonly forgotten protocol tests

- Callback arriving without a matching prior login session.
- User opens two login tabs and completes them out of order.
- User logs into IdP yet app mistakenly links to an account matched by an old email.
- JWKS key rotation occurring mid-login; client rejects unknown keys while accepting valid new ones.
- Clock skew outside allowed bounds; expired tokens stay unusable.
- Login succeeds yet user is disabled before code exchange; outcome must follow defined semantics and security policy.
- Unexpired token while user changes tenant or becomes Leaver; app must enforce proper access conditions at usage time.

## 7. Testing SAML SSO

With **SAML 2.0**, the Service Provider (SP) receives assertions or responses from the Identity Provider (IdP). Tests must focus on signature validation and **binding the assertion to the right transaction, subject, SP, and validity window**.

| Aspect | Test Expectation |
| --- | --- |
| **Signature** | Accept only valid signatures on the exact element the SP relies upon; safely handle signed-element selection. |
| **Issuer / trust metadata** | IdP matches configured entityID and trusted certificate/key. |
| **Audience / recipient / destination** | Assertion targets the intended SP, endpoint, and audience. |
| **InResponseTo** | In SP-initiated flows, response correlates with the matching request. |
| **NotBefore / NotOnOrAfter** | Reject assertions outside validity window within bounded clock skew. |
| **SubjectConfirmation** | Subject and recipient fit protocol context. |
| **Replay** | Already-used Assertion ID cannot create extra invalid sessions. |
| **RelayState** | Prevents open redirects or unpermitted destination tampering. |
| **Account mapping** | NameID/attributes map to right tenant User, not relying solely on recyclable email. |
| **Certificate rotation** | Rotate certificates per metadata and trust policy without dropping signature checks. |

**IdP-initiated SSO** may lack an SP-initiated request for InResponseTo comparison; if accepted by the organization, enforce policies and protections suited to that trust model. Never skip assertion validation checks just to make an IdP-initiated flow "work."

### Do not confuse SSO with access permissions

A valid authentication assertion does not mean the User can access all resources. After the SP establishes a session, the application still must check tenant, account state, and business permissions. Test suites must include **SSO succeeded yet sensitive action still denied** by RBAC/ABAC.

## 8. Testing Sessions, Cookies, Tokens, and Logout

Applications may use custom session cookies, API tokens, or other session stores. This is where **Leaver** and security events are easily missed.

### Session lifecycle

~~~text
UNAUTHENTICATED
    -> AUTHENTICATING
    -> AUTHENTICATED
    -> STEP_UP_REQUIRED (upon hitting sensitive resource)
    -> AUTHENTICATED_WITH_REQUIRED_ASSURANCE
    -> EXPIRED / REVOKED / LOGGED_OUT
~~~

This is an illustrative model, not mandatory states across every IdP. Transitions must be controlled; specifically, **REVOKED** must never transition back to authenticated via cookie replay or stale refresh requests.

### Session matrix

| Test | What to Observe |
| --- | --- |
| New login | Session ID securely generated; does not inherit unauthenticated session causing fixation. |
| Web cookies | Secure, HttpOnly, SameSite fit architecture, with CSRF defenses. |
| Idle timeout | Inactive sessions handled per policy after timeout. |
| Absolute lifetime | Continuous activity cannot extend endlessly if policy sets absolute cap. |
| Logout | App session destroyed; IdP session/refresh tokens handled per capabilities and expectations. |
| Single-device / all-device logout | Logout scope matches product claims. |
| Password/MFA reset | Old session invalidation and step-up rules enforced. |
| Refresh token rotation | Stale/reused tokens detected or denied per implemented mechanism. |
| Expired access token | API rejects expired tokens. |
| Wrong audience/scope token | Cannot access other resources or exceed scope. |
| Browser CORS/CSRF | State-changing endpoints protected; no arbitrary credentialed cross-origin access. |
| Multi-app SSO sessions | Never infer ecosystem-wide logout unless each app supports corresponding mechanisms. |

### Revocation is not always instantaneous

**Refresh tokens** can usually be rejected on renewal requests; that does not necessarily cancel **unexpired self-contained access tokens already issued**. For APIs validating tokens offline, User state changes at the IdP may not affect old tokens immediately.

Test design must determine:

1. Do APIs validate tokens offline or via introspection/central status checks?
2. What are token lifetimes and accepted clock-skew margins?
3. Are local sessions cleared when the IdP account is disabled?
4. Are there revocation/denylist or runtime policy lookup mechanisms?
5. If instant revocation is unsupported, what compensating controls and residual bounds apply?

Never mark "REVOKED_VERIFIED" across all access paths simply because one logout call or SCIM update returned 200.

## 9. Testing Authentication Tied to Joiner–Mover–Leaver

This is the core focus of **Identity Lifecycle**: the same User and credential can change access eligibility over time without changing business identity.

### Event-driven matrix

| Event | Test Setup | Authentication Expectations |
| --- | --- | --- |
| **Joiner — pre-effective date** | Identity/IdP User pre-created, account not yet active. | Cannot log into business resources; bounded enrollment flow if allowed. |
| **Joiner — eligible** | Effective date reached, proofing and MFA valid, policy met. | Can log in; right subject; app enforces scoped permissions. |
| **Joiner — missing proofing** | Valid HR source yet identity evidence incomplete. | Channels requiring policy proofing remain closed; creation alone bypasses nothing. |
| **Mover — department transfer** | Log in before and after transfer. | Auth may remain valid, yet old permissions and claims/ABAC must reflect new policy. |
| **Mover — privilege elevation** | User moves to sensitive role. | Prompts step-up/PAM if policy requires; old sessions do not qualify automatically. |
| **Suspension** | User holds session and refresh token before temp lock. | New logins blocked; old sessions handled within committed revocation limits. |
| **Leaver — immediate** | User logged in across two browsers, holds API token and app local session. | New logins blocked; sessions/tokens/credentials revoked or bounded per target policy; old retries cannot reopen. |
| **Leaver — scheduled** | Pre-provisioned account with scheduled task. | Executes at effective time, neither early nor late beyond allowed thresholds. |
| **Rehire** | Old identity disabled; new HR record verified. | Never auto-revives old credentials/sessions/permissions; activates only per current flow. |
| **Contractor expiry** | Account persists in IdP and SaaS past contract end. | Access forbidden past expiry, including non-SSO local channels. |

### Cross-system Leaver test flow

~~~mermaid
sequenceDiagram
    participant HR as HR / authoritative source
    participant IAM as IAM / Leaver Workflow
    participant IDP as IdP
    participant APP as SaaS / Application
    participant TEST as Test Harness
    TEST->>TEST: Create sessions, refresh tokens, and test accounts pre-Leaver
    HR->>IAM: Leaver + effectiveAt + version
    IAM->>IDP: Disable User / revoke per support
    IAM->>APP: SCIM/API disable & revoke
    IDP-->>IAM: Result
    APP-->>IAM: Result
    TEST->>IDP: Attempt new login
    IDP-->>TEST: Denied
    TEST->>APP: Probe old session/token within test scope
    APP-->>TEST: Denied or bounded per policy
    TEST->>IAM: Reconcile state and per-target audit
~~~

Depending on the system, unexpired access tokens may not be invalidated instantly; tests must **measure and report actual residual duration** rather than assuming zero exposure. Where policy demands immediate cutoff, the design must support that requirement at the enforcement point.

### Mover testing is more than logging in

When a User transfers departments, a test verifying merely "login still works" offers almost no security value. Also verify:

- Tokens/claims or profile data updated per designed mechanism and SLA.
- Old roles or groups removed from permission-enforcement systems.
- Old sessions can no longer execute operations exclusive to the lost role.
- New permissions granted only after approval, with Mover never auto-escalating privileges.
- Direct non-SSO access paths reconciled independently.

## 10. Negative Testing, Abuse Cases, and Account Recovery

Negative tests must be deliberate, bounded, and grounded in a threat model. Key categories:

| Category | Negative Scenario | Expectation |
| --- | --- | --- |
| **Account enumeration** | Valid and invalid users invoke recovery. | Does not leak account status through unneeded messages; rate-limited and monitored. |
| **Brute force / stuffing** | Controlled repeated failures. | Anti-abuse and alerting work without indefinite lockouts weaponizable for DoS. |
| **Password reset** | Expired or already-used link/token. | Cannot be reused; reset bound strictly to right User. |
| **MFA reset** | Another party with a low-assurance session tries removing a factor. | Proper step-up/recovery and approval required; audited. |
| **Callback tampering** | Invalid OIDC state/sig/nonce; wrong SAML audience. | No session created; unsafe fallbacks rejected. |
| **Cross-tenant login** | Tenant A session/token used in Tenant B. | Denied or strictly isolated by tenant. |
| **Replay** | Reusing consumed code, assertion, or challenge. | Denied within window and scope. |
| **Session fixation** | Unauthenticated session ID pinned pre-login. | Cannot be reused to let an attacker hijack the session. |
| **Local bypass** | SSO locked yet local password/PAT remains active. | Addressed per Leaver scope and credential governance. |
| **Fallback downgrade** | Switching from strong to weak unapproved method. | Blocked or routed through audited exception workflow. |
| **Device loss** | Device with passkey/token reported lost. | Revoked/re-enrolled per policy; lingering sessions monitored. |

Attack tests must **use test accounts and bounded traffic**. Never try cracking real passwords or harvesting real user tokens to prove controls exist.

### Recovery bridges proofing and authentication

If a user loses all MFA factors, recovery must re-establish trust that **the requester is the legitimate account owner**. Depending on risk, this may require identity proofing or extra verification.

Tests must cover both **valid user success paths** (avoiding unreasonable friction) and **impersonation failure paths**. Once recovery finishes, systems must review old authenticators and sessions per policy rather than silently leaving suspected compromised secrets active.

## 11. Organizing Automated Testing

An effective strategy uses multiple layers. Each layer validates a specific contract instead of cramming every check into one brittle UI test.

| Layer | Target | Examples |
| --- | --- | --- |
| **Unit** | Functions handling state, policy, expiry, mapping, and token validation. | Wrong issuer/audience token rejected; Leaver state blocks activation. |
| **Component/contract** | Contracts between apps and IdP/SCIM/connectors. | Callback state/nonce, SCIM active mapping, timeout errors. |
| **Integration** | Communication with real test systems and databases/queues. | OIDC login, group changes, user state readback. |
| **End-to-end** | Real subject journey from browser to application. | Eligible Joiner → MFA → SSO → resource → logout. |
| **Security regression** | Previously found bugs never reappear. | SAML replay, token substitution, local auth bypass. |
| **Resilience / chaos** | Safety under network errors, retries, key rotation, delayed events. | Leaver intersecting provisioning job or transient IdP errors. |

### Example test case specification in Given–When–Then

~~~gherkin
Feature: Authentication follows IAM lifecycle

  Scenario: Pending joiner cannot access business application
    Given identity "ID-101" is pending activation
    And the IdP account is pre-provisioned
    When the user attempts to sign in to a business application
    Then authentication is denied according to policy
    And no authorized application session is created
    And the attempt is audited without credential disclosure

  Scenario: Leaver cannot reuse an old refresh token
    Given identity "ID-102" has an existing test refresh token
    And a valid Leaver event becomes effective
    When the test client requests token renewal
    Then the request is denied by the revocation policy
    And a stale Joiner retry cannot reactivate the account
~~~

This is an example **behavioral specification**, not asserting every IdP shares identical endpoints or token-revocation capabilities. In implementation, adjust expectations to the product contract and defined risk levels.

### Interoperability test pseudocode

~~~text
test("Leaver blocks new sign-in and limits existing access"):
    identity = createSyntheticActiveIdentity()
    session = authenticateAndCaptureTestSession(identity)
    assert session.subject == identity.id

    event = emitAuthoritativeLeaver(
        identity.sourceKey,
        effectiveAt = controlledClock.now,
        version = 12
    )
    waitForWorkflowState(event, "REVOKING_ACCESS")

    newLogin = attemptNewLogin(identity)
    assert newLogin.denied

    refresh = attemptTestTokenRefresh(session.refreshToken)
    assert refresh.deniedWhenRevocationRequired

    observed = readBackTargetAccountAndRoles(identity)
    assert observed.matchesCurrentLeaverPolicy

    legacy = probePermittedTestResourceWithOldSession(session)
    assert legacy.withinDocumentedRevocationBoundary

    assert auditContainsCorrelationId(event.id)
    cleanupSyntheticIdentity(identity)
~~~

Never turn **withinDocumentedRevocationBoundary** into a silent skip: the test must measure the boundary, save evidence, and fail if residual access exceeds policy. If policy demands immediate blocking, the assertion must explicitly require that behavior.

### Designing non-flaky assertions

- Assert **security behavior**, not UI copy or DOM element order.
- Use bounded polling on system state instead of fixed-second sleeps.
- Set convergence ceilings for IdP/SCIM, distinguishing **pending** from **failed**.
- Never hardcode tokens, secrets, or credentials in repositories.
- When tests run in parallel, isolate accounts, tenants, request IDs, and sessions across tests.
- Check both responses and **absence of side effects** after denied operations.
- Retain sanitized audit evidence to debug failing tests.

## 12. Testing Failures, Race Conditions, and Resilience

The IAM lifecycle is a distributed system: HR emits events, IAM schedules work, IdPs update state, SCIM dispatches commands, and apps hold independent caches/sessions. Thus tests must cover **misbehavior from out-of-order events**, not just bad inputs.

### Scenarios for fault injection

1. **Joiner provisioning in flight while Leaver arrives:** stale Joiner job must not re-enable the account.
2. **Mover role change during token refresh:** app must not keep stale policy-violating permissions; check claims, sessions, and policy sources.
3. **IdP times out after actually processing:** retries must not create duplicate accounts, tokens, or sessions outside design.
4. **SCIM reports success yet app remains un-updated:** status must show PENDING_VERIFICATION or PARTIAL_FAILURE, never VERIFIED.
5. **Non-SSO app retains local credentials:** Leaver tests must catch this path.
6. **Two devices hold old and new sessions:** logout/disable applies to the policy-specified scope.
7. **Key rotation mid-login:** client accepts trusted new keys while rejecting forged ones.
8. **Clock skew past threshold:** expired or not-yet-valid tokens/assertions are rejected.
9. **Duplicate or out-of-order versioned messages:** never overwrite newer lifecycle state with older state.
10. **Target app unreachable:** alerts, bounded retries, and compensating controls trigger; never silently drop Leaver.

### Event-ordering verification model

~~~text
sourceVersion = 41 : JOINER, account ready
sourceVersion = 42 : MOVER, revoke old group
sourceVersion = 43 : LEAVER, disable account

Network reorders messages:
    receive(43) -> apply Leaver
    receive(41) -> must NOT re-enable
    receive(42) -> must NOT grant

expected:
    lifecycle = TERMINATED
    login.new = DENIED
    access = REVOKED or risk-tracked within enforced bounds
~~~

**Do not check only internal IAM state.** Read back accounts at the IdP and apps, probe permitted channels in the test environment, and measure how far access was actually revoked.

## 13. Testing Machine Identities and Privileged Accounts

Not every principal is a human logging in through a browser.

### Service accounts and workload identities

For systems using **OAuth client credentials, workload identity federation, mTLS, or certificates**, test:

| Scenario | Expectation |
| --- | --- |
| Valid workload | Obtains token/auth with approved audience, scope, and environment. |
| Wrong issuer/audience or trust subject | Denied; never maps to another service principal. |
| Expired or revoked credential/secret | Cannot continue authenticating via old path. |
| Decommissioned workload | Cannot acquire new access; lingering paths handled within policy limits. |
| Service owner leaves company | Do not blindly delete valid workloads; personal credentials removed from trust, ownership transferred per workflow. |
| Staging workload using production token | Denied per trust boundary and scope. |

**Do not apply document-based identity proofing to machines.** Instead, inspect deployment origin, owner, workload attributes, and credential trust relationships.

### Privileged accounts and PAM

If someone holds both a regular account and an admin account, tests must cover **both** at Leaver. Specific privileged checks:

- Authenticators and step-up satisfy policy for privileged sessions.
- Time-bound JIT rights do not turn into standing roles.
- PAM sessions maintain auditing and termination controls as committed.
- Suspend/Leaver events revoke privileged access even if the regular account was already locked.
- Break-glass is governed by separate policy, owners, and audit trails; cannot turn into arbitrary bypasses.

## 14. Observability, Audit Evidence, and Quality Metrics

A security test is only useful when you know **what was proven, at which layer, and what limitations remain**.

### Minimal test run record

~~~json
{
  "runId": "auth-test-2041-v43",
  "caseId": "AUTH-JML-LEAVER-01",
  "identityId": "ID-TEST-2041",
  "sourceEvent": "LEAVER",
  "sourceVersion": 43,
  "target": "CRM",
  "expected": "DENY_NEW_LOGIN_AND_REVOKE_SESSION_AS_POLICY",
  "observed": "NEW_LOGIN_DENIED_SESSION_REVOKED",
  "observedAt": "2026-12-01T17:00:10+07:00",
  "result": "PASS",
  "auditCorrelationId": "corr-auth-9920"
}
~~~

This example is an illustrative internal schema, not a standard format of OIDC, SAML, SCIM, or any testing product. Timestamps and IDs are synthetic data.

### What to log

| Data | Purpose |
| --- | --- |
| Case ID, run ID, build, and policy version | Reproduce the exact test build. |
| Synthetic identity/subject, issuer, tenant, and target | Confirm exact scope and trust boundaries. |
| JML event, version, effective timestamp | Prove test used current lifecycle state. |
| Auth method and session/token type | Explain accept/deny context. |
| Expected and observed behavior | Highlight exact discrepancies instead of generic PASS/FAIL. |
| Activation, revocation, and verification timestamps | Measure actual latency and residual duration. |
| Correlation ID, per-IdP/app status | Support distributed failure tracing. |
| Exceptions and observation limits | Avoid claiming coverage for untested layers. |

**Never write passwords, OTP seeds, recovery codes, private keys, session cookies, or raw access/refresh tokens** into test logs, CI reports, or tickets. Where evidence is needed, use protected references or suitably masked data; restrict access and retention.

### Key metrics

- **Authentication success/failure by method** and environment.
- **MFA coverage** of in-scope accounts or actions, not merely count of enrolled users.
- **Token/session revocation delay** from effective event until access is unusable.
- **Negative test rejection rate** for bad callbacks, forged tokens, replays, and invalid recoveries.
- **Cross-tenant isolation pass rate** for Users and APIs.
- **JML propagation latency** at the IdP and target apps.
- **Residual authentication paths** post-Leaver, including local logins, PATs, and active sessions.
- **Flaky test rate** to spot unstable test environments without masking real bugs.

Break metrics down by risk tier, system, method, and time. Never cite a high login success rate as proof of security if critical negative cases remain untested.

## 15. Authentication Testing Completion Criteria

A test suite should be concluded **passing within its defined scope** only when:

1. **Identity source and subjects match:** accounts bind to the right identity, issuer, and tenant.
2. **Positive paths work:** eligible users complete authentication at required assurance and can use approved access.
3. **Negative paths denied:** bad credentials/MFA, callbacks, tokens, audiences, sessions, and replays yield no permitted access.
4. **MFA and recovery secure:** no unapproved downgrade paths; enrollment, reset, and revocation verified and audited.
5. **Session/token lifecycle accurate:** expirations, logout, refresh, revocation, and key rotation verified per system contract.
6. **Joiner–Mover–Leaver policy-compliant:** no early access, no stale-privilege misuse post-Mover, no privilege revival post-Leaver.
7. **Target apps verified:** IdP, SCIM, and app local sessions/credentials tested separately where needed; never infer global success from one API.
8. **Distributed faults handled:** retries, eventual consistency, timeouts, event versions, partial failures, and compensating controls tested.
9. **Evidence sufficient yet safe:** logs, correlation IDs, scope, actual outcomes, and limits stored without leaking secrets.
10. **Severe defects resolved:** never release or deploy while authentication bugs enabling unauthorized access remain unmitigated under risk governance.

In vendor-dependent systems, if a layer lacks observability (e.g., an app offers no session-revocation API), **explicitly document the limitation and residual risk**. Never label something unconditionally VERIFIED when it cannot be proven.

## 16. Practice Scenarios

### Scenario A — Joiner has an account before activation date

**Context:** The company pre-provisioned Users in the IdP and CRM seven days before employee An's start date. An successfully logs into SSO and the CRM shows a dashboard containing customer data.

**Question:** Which test catches this and where should it be fixed?

**Hint:** Create case AUTH-JML-PREACTIVATION: test login and business access before HR's allowed timestamp; identify whether access came from groups, SCIM active status, local accounts, or app policy. Real enforcement at the access point is required, not just a PENDING status in IAM.

### Scenario B — Wrong-audience SSO token accepted

**Context:** A payments API accepts a token with a valid signature yet issued for a different application.

**Question:** Why must the token still be rejected?

**Hint:** A signature only proves a trusted issuer signed the token; the API still must verify issuer, **audience**, expiration, token type, scopes/permissions, and policy. An access token meant for resource A is not automatically valid at B.

### Scenario C — Leaver locked at IdP yet CRM session survives

**Context:** HR emits Leaver effective 17:00. The IdP denies new logins, yet a CRM cookie from 16:45 remains usable until 18:00.

**Question:** Can Leaver be declared complete?

**Hint:** Not if policy requires earlier session termination. Check logout/session revocation at the CRM, measure residual bounds, probe local accounts and dedicated tokens; report status per target.

### Scenario D — Mover retains old department claim

**Context:** An transfers to Finance at 08:00, yet the app's token/session still reports department=Support; the app uses that value to allow viewing support tickets.

**Question:** Does a still-valid login mean permissions are right?

**Hint:** No. Check claim/session freshness, HR–IdP–app mapping, RBAC/ABAC update mechanisms, and how the app blocks stale access. Effective permissions post-Mover must be tested, not merely login.

### Scenario E — MFA recovery via compromised email

**Context:** An outsider controls a User's contact email and requests removing MFA for an admin account.

**Question:** What must the recovery workflow protect against?

**Hint:** Never allow one weak channel to replace full trust requirements. Enforce step-up, subject verification, manual approval, or risk-appropriate re-proofing, access limits, and appropriate alerts/auditing.

### Scenario F — Joiner retry after Leaver

**Context:** An account-creation job times out while HR emits a Leaver. The scheduler retries the stale job, and the app reopens the locked account.

**Question:** What must resilience tests assert?

**Hint:** Jobs must honor sourceVersion and current lifecycle state, blocking old operations from granting access post-Leaver; reconcile IdP and apps, confirming no permitted login paths remain.

## 17. Self-Check Questions

**1. Why can't authentication testing rely solely on forms returning "login succeeded"?**

Because one must also verify subject, issuer, assurance level, tokens/sessions, tenant, usage rights, and lifecycle event validity.

**2. Does a successful MFA login prove initial identity proofing matched the right person?**

No. MFA proves control over an authenticator per protocol; proofing establishes the link between declared identity and the real person.

**3. Can an app arbitrarily use an OAuth access token instead of an ID token to verify user identity?**

It should not. Use the right token type and protocol contract; OIDC provides ID token rules for authentication, while APIs verify access tokens intended for themselves.

**4. What if a SAML assertion has a valid signature yet its audience targets another SP?**

It must be rejected because audience binding fails; also check issuer, recipient, expiration, and other conditions.

**5. Why might disabling a User at the IdP not immediately invalidate all app sessions?**

Because apps can keep independent cookies/sessions or accept unexpired access tokens via offline validation; revocation mechanisms or verified residual limits are needed.

**6. During Mover, login keeps working yet old roles remain usable; what test was missing?**

Testing authorization and effective permissions post-Mover, including RBAC/ABAC, stale tokens/claims, and direct app permissions.

**7. If the same Leaver event is delivered twice, should it create two independent revocation requests?**

No. Idempotency, current-state checks, and readback are required; duplicate deliveries must be safe.

**8. Should a service account be tested with password resets via the employee UI?**

Not by default. Test machine authentication mechanisms such as workload federation, secrets/certificates, and owner, permission, and credential lifecycles as designed.

## Remember

- **Authentication testing** must prove the right subject, right method, right conditions, and **rejection of invalid paths**; testing login success alone is insufficient.
- **MFA, passkeys/WebAuthn, OIDC/SAML, sessions, tokens, and recovery** all require positive/negative tests alongside real security controls.
- **IdP and SSO** govern federated authentication; **SCIM** supports provisioning; **RBAC/ABAC** checks permissions. Success at one layer does not replace testing the others.
- **Joiner–Mover–Leaver** must be tested end-to-end: no pre-date access, no invalid stale privileges post-transfer, and no access revival post-Leaver.
- **Unexpired tokens, local sessions, local accounts, PATs, and machine credentials** can act as separate access paths; test and verify revocation limits per target.
- **Automated testing, safe synthetic data, fault injection, auditing, readback, and reporting evidence limits** catch identity-lifecycle authentication bugs before they become incidents.
