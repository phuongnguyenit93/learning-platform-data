# Unauthenticated, Partially Authenticated, and MFA-Complete States

## 1. Why Must Authentication State Be Managed Explicitly?

A service may verify that a password is correct, send an authentication notification to a phone, and then redirect the user to a code entry page. If the system immediately issues a **full-privilege session** right after the password step, an attacker only needs to know the password to access APIs, bypass the MFA screen, or download data before the user enters the code. The UI still displays *waiting for verification*, yet **the server already treats the user as logged in**.

Therefore, MFA is not just adding an OTP input box or an Approve button to a login screen. It is a **trusted state-transition rule** across different assurance levels, enforced on the service side on **every request**.

In the **Secure Authentication Flow Design** chapter, this lesson focuses on three states:

1. **Unauthenticated** (*unauthenticated*): there is not yet sufficiently trustworthy evidence to issue a user session.
2. **Partially authenticated** (*partially authenticated / MFA pending*): one step has succeeded, but policy requires additional evidence; **must not receive the privileges of an MFA-completed session**.
3. **MFA-complete** (*MFA-complete / authenticated at a required assurance level*): the verifier has validated the **exact required set of factors/protocols**, issuing a session corresponding to the confirmed assurance level.

This lesson covers **general multi-factor authentication security** knowledge, independent of any specific programming language, framework, or vendor. After this lesson, learners can design state machines, specify transition conditions, protect sessions/challenges, detect MFA bypasses, and build negative tests for each access path.

## 2. Three Core States and Corresponding Privileges

| State | What has been proven | What the system is **allowed** to do | What the system is **not yet allowed** to do |
|---|---|---|---|
| **Unauthenticated (`ANON`)** | Has not proven account control per policy | Display login, public information, start a bounded authentication transaction | Read private profiles, issue user-privileged access tokens, call protected APIs |
| **Partial (`MFA_PENDING`)** | Initial step succeeded, e.g., valid password; insufficient for target assurance level | Only allow viewing/selecting registered MFA methods within minimal scope, sending/submitting challenges, canceling, or handling errors | Enter private dashboard, access data, modify MFA, update email, obtain full-privilege refresh tokens, execute business operations |
| **Complete (`AUTHENTICATED`)** | Required authentication conditions for the session have been successfully verified by the verifier | Create a session with a specific assurance level, access resources **if authorized** | Not automatically allowed to do everything; sensitive actions may require reauthentication or step-up |

State names are only a **design model**. An implementation may use different names or include additional states such as `RECOVERY_PENDING`, `STEP_UP_PENDING`, `LOCKED`, `EXPIRED`. Never assume an intermediate state carries high privilege merely because it contains `user_id` or because the password step succeeded.

**Distinguish authentication from authorization:** `AUTHENTICATED` proves the user authenticated at a certain level; permissions to view data, change configuration, or grant admin privileges must still be checked **separately**.

### 2.1. Basic State Transition Model

```mermaid
stateDiagram-v2
    [*] --> ANON
    ANON --> MFA_PENDING: First step succeeds, additional MFA required
    ANON --> AUTHENTICATED: Sufficient multi-factor authenticator in a single ceremony
    MFA_PENDING --> AUTHENTICATED: Valid, unused second challenge for the right session
    MFA_PENDING --> ANON: Expired / cancelled / max attempts exceeded / account switched
    AUTHENTICATED --> ANON: Logout / session expired / revoked
    AUTHENTICATED --> STEP_UP_PENDING: Action requires higher level or reauthentication
    STEP_UP_PENDING --> AUTHENTICATED: Step-up satisfies requirements for specific action
    STEP_UP_PENDING --> AUTHENTICATED: Cancelled / expired - retain prior level if policy permits
```

In the last branch, **canceling step-up must not raise the AAL**; the session may return to its prior level for tasks already permitted at that level. If high risk is detected or the session has expired, policy may **revoke the entire session** instead of reverting.

### 2.2. Not Every MFA Goes Through `MFA_PENDING`

Password followed by TOTP typically has two steps. Conversely, a suitable **multi-factor cryptographic authenticator**, such as WebAuthn with policy-compliant user verification, can complete in **a single authentication ceremony**. Once the verifier has fully validated the challenge, origin/RP ID, signature, user verification requirement, and related attributes, the system may transition directly from `ANON` to `AUTHENTICATED`. **Two screens are not a requirement for two factors.**

## 3. Server-Side Data Needed for the Intermediate State

The `MFA_PENDING` state needs enough information to verify the challenge without **becoming a full-privilege login session**. An illustrative temporary record:

| Logical field | Purpose | Security rule |
|---|---|---|
| `login_attempt_id` | Random identifier for one login transaction | Unpredictable, contains no username/secret in its value, expires |
| `account_ref` | Reference to the account being authenticated | Server-readable only; never trust a client-modified account ID |
| `completed_evidence` | Records which step has passed, e.g., password | Updated only by the verifier after real verification, never accepts a client flag |
| `required_assurance` | Target authentication level/type per policy | Determined on the server from role and transaction, not downgraded by UI choice |
| `challenge_id` / `authenticator_ref` | Binds the challenge to the **right authenticator, session, and account** | Prevent swapping challenges between two users or two tabs |
| `created_at`, `expires_at` | Prevents keeping a half-logged-in state indefinitely | Short TTL, invalidate on expiration; duration determined by threat model |
| `attempt_count` / `consumed` state | Prevents code guessing, replay, and race conditions | Limit attempts and update state consistently and atomically |

This is a **conceptual schema**, not a mandatory NIST field standard. Do not store plaintext passwords in the temporary state. OTPs, TOTP secrets, recovery codes, and full session tokens should never appear in logs or redirect URLs.

If identifying the logging-in user is needed to display MFA options, keep information at the **minimum necessary** level. Knowing whether an account exists or listing its MFA methods can aid attackers; limit data exposure and protect against account enumeration.

## 4. Standard Flow: Password → MFA Challenge → Complete Session

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/Application
    participant V as Verifier/Service
    participant A as Registered Authenticator
    U->>B: Enter password on trusted service
    B->>V: Initiate login over protected channel
    V->>V: Verify password, rate limit, policy
    V-->>B: Issue only time-limited MFA_PENDING transaction
    B-->>U: Display eligible MFA method
    U->>A: Obtain OTP or confirm valid challenge
    A-->>U: Response/authentication evidence
    U->>B: Submit response over the exact pending session
    B->>V: Response and challenge reference
    V->>V: Verify right account/session, sufficient level, anti-replay
    V->>V: Consume challenge; create new sufficient-level session
    V-->>B: AUTHENTICATED session with protected cookie/token
    B-->>U: Grant access within authorized scope
```

In practice with push or WebAuthn, the response may arrive directly from the authenticator to the service or be relayed by the browser via the appropriate protocol; the diagram illustrates **trust principles**, not a single code transport path for every technology.

### 4.1. Step 1: Only Elevate to `MFA_PENDING` After Verifying the Initial Step

- Verify the password using secure storage/hashing mechanisms; protect against automated guessing and account enumeration flaws.
- Select the MFA policy **on the server**, based on the account, privileges, transaction requirements, device, and approved rules.
- If a subsequent factor is needed, issue a **limited-scope temporary ticket/transaction**, **never** a full access token, refresh token, or cookie carrying full-session privileges.
- Bind the ticket to that specific login attempt, protect against reuse, and enforce time and attempt limits; do not place a `password_ok` result in a browser-controlled field.

### 4.2. Step 2: The Challenge Must Be Bound to the Specific Transaction

For example, a TOTP bound to account A must not be accepted to complete `MFA_PENDING` for account B. A push challenge from one tab cannot complete another tab's session without an explicit binding mechanism and clear policy. With WebAuthn, the verifier must verify the challenge, signature, RP ID/origin, and user verification per the required assurance level.

For OTP, protect against **code guessing** and **reusing an already-accepted code** within its validity window. For push, protect against flooding requests, enforce expiration, and bind the response to the exact session; number matching can reduce accidental approvals but **does not by itself become phishing-resistant**.

### 4.3. Step 3: Issue a Full Session Only When All Conditions Are Met

Once the verifier has validated successfully, the system must **mark the challenge as used and transition state via a sufficiently consistent operation** so that two parallel requests cannot both complete the same challenge. Only then should it issue the session/token matching the proven assurance level, record the authentication timestamp, and apply session limits.

If the MFA step is wrong or expired, keep the `MFA_PENDING` state only within the valid attempt threshold; if expired or attempts are exceeded, terminate the transaction and require starting over. **An incorrect code must never cause the system to automatically fall through to `AUTHENTICATED` or a weaker method.**

## 5. Access Surface by State: Enforce Controls at Every Entry Point

| Function / Access Path | `ANON` | `MFA_PENDING` | `AUTHENTICATED` |
|---|:---:|:---:|:---:|
| Public content | Allowed | Allowed | Allowed |
| Start login / submit MFA evidence | Per initial step rules | Only the pending MFA transaction | Per reauthentication rules |
| Logout / cancel temporary transaction | Not needed or discard temporary state | **Allowed**, invalidate challenge | Allowed, revoke session |
| View private profile/orders | No | **No** | Yes if authorized |
| Data APIs, GraphQL, downloads, file exports | No | **No** | Yes if authorized and sufficient AAL |
| Add/remove MFA or change recovery email | No | **No** | Only after corresponding reauth/step-up |
| Grant/revoke administrative privileges | No | **No** | Only with authorization, AAL, and policy approval |
| Issue full-privilege access/refresh tokens | No | **No** | Only per session/token policy |

**A page displaying 'Please complete MFA' does not prove the system is secure.** If an API allows downloading data using a pre-auth cookie, a bypass vulnerability still exists. Access policy must be enforced on the **server at every endpoint**: web, mobile, API, WebSocket, GraphQL, RPC, file download, legacy routes, and background tasks operating under user identity.

The rule should be **deny by default**: an access path is only exempt from MFA checks if it belongs to a short allowlist for `ANON` or `MFA_PENDING`. Do not implement by listing a few sensitive routes and allowing all remaining routes through by default.

## 6. Policy Pseudocode: Never Trust a Client `mfa=true` Flag

The snippet below is **technology-agnostic pseudocode** describing service-side decision logic. It is not runnable code for a specific framework.

```text
function authorize(request, resource, action):
    context = validate_and_load_server_session(request)

    if is_explicitly_public(resource, action):
        return ALLOW_PUBLIC

    if is_authentication_flow_endpoint(resource, action):
        return allow_only_expected_transition(context, request)

    if context == null or context.state != AUTHENTICATED:
        return DENY_UNAUTHENTICATED

    if session_expired_or_revoked(context):
        return DENY_AND_REAUTHENTICATE

    if not permission_allows(context.account, resource, action):
        return DENY_FORBIDDEN

    required = policy_for(context.account, resource, action)
    if context.verified_aal < required.aal:
        return REQUIRE_STEP_UP
    if last_authentication_too_old(context, required.max_age):
        return REQUIRE_REAUTHENTICATION
    if required.transaction_approval and not valid_bound_approval(request):
        return REQUIRE_TRANSACTION_APPROVAL

    return ALLOW
```

`verified_aal` must be derived from an **actually verified authentication event**, not a user-submitted value. The pseudocode uses ordinal AAL comparison to illustrate the concept; in real implementations, you must also check **mandatory properties** such as phishing resistance, authenticator type, and policy-specific constraints. Never treat a 'higher AAL' as a license to skip permission checks or content approval.

**Distinguish 401 and 403:** a client without a valid session is typically asked to log in/reauthenticate; an authenticated client **lacking permission** must be denied. Exact HTTP status codes depend on protocol and API design, but **never respond to missing permission by elevating authentication state and automatically granting access**.

## 7. Temporary Sessions, Full Sessions, and Session Fixation Prevention

An application may need a temporary cookie before authentication (to remember language, CSRF token, or correlate a login transaction). That is **not wrong** as long as the cookie grants no user privileges.

| Component | State / Function | Mandatory Design Protections |
|---|---|---|
| **Pre-auth/pending ticket** | References an incomplete MFA transaction | Minimal scope, unpredictable, short TTL, attempt limits, bound to session/account, and cancellable |
| **Authenticated session** | Created after authentication requirements are met | Random session secret, protected channel, bounded lifetime, and revocation mechanism |
| **Step-up event/session state** | Records reauthentication/higher assurance for an existing session | Level and authentication timestamp issued by the verifier; not client-modifiable |

Per OWASP session management guidance, **regenerating the session ID when privilege levels change**, especially after successful login, helps prevent **session fixation**. The safe approach is to issue a **new session identifier** when transitioning from pre-auth or MFA-pending to a full session, invalidate the old ticket/challenge, and never reuse temporary tokens as full-privilege tokens.

For web cookies, consider `Secure`, `HttpOnly`, appropriate `SameSite`, restricted `Path`/`Domain`, end-to-end TLS, and CSRF protection for state-changing operations. For example, a cookie named `__Host-session` must satisfy its prefix rules (`Secure`, `Path=/`, no `Domain`). These controls **reduce risk** but do not make cookies immune to malware on the device or session theft.

**Do not** pass session IDs in URLs/query strings, do not log cookies/tokens, and do not let the client self-elevate by editing local storage, JSON, or unverified claims. When using self-contained tokens, validating the signature, expiration, audience, issuer, and active revocation/authorization is essential; never treat a self-crafted token with `mfa=true` as valid.

### 7.1. Why Separate Temporary Cookies/Tickets from Full Privileges?

Suppose the same cookie is used both when only the password is verified and after MFA completes. If middleware only checks that the **cookie exists**, the `/account/export` route will treat the user as logged in even while in `MFA_PENDING`. Separating privileges by **server-side session state** and issuing/rotating the session upon completion reduces this risk. Client-side state can drive UI rendering, **not serve as the authorization decision source**.

## 8. Expiration, Failed Attempts, Cancellation, and Concurrent Sessions

A secure state machine must also define **failure paths**:

| Event | Appropriate State Transition | Accompanying Action |
|---|---|---|
| Wrong password | Stay `ANON` | Limit attempts, return error message without excessive disclosure |
| Password correct, MFA needed | `ANON` → `MFA_PENDING` | Create temporary ticket and eligible challenge |
| Wrong OTP | Stay `MFA_PENDING` if within threshold | Increment attempt counter, grant no privileges, alert on anomalies |
| OTP/challenge expired | `MFA_PENDING` → `ANON` or require new challenge per policy | Invalidate old challenge, rate-limit resends |
| MFA succeeds | `MFA_PENDING` → `AUTHENTICATED` | Consume challenge, create new session, record AAL/timestamp |
| User cancels | `MFA_PENDING` → `ANON` | Delete temporary ticket and challenge; retain no privileges |
| User switches accounts mid-flow | Cancel old transaction, restart from `ANON` | Never reuse OTP/challenge/ticket from previous account |
| Logout | `AUTHENTICATED` → `ANON` | Revoke session/tokens per applicable mechanism |
| Session revoked/expired | `AUTHENTICATED` → `ANON` | Do not continue honoring session merely because cookie remains stored |

**Race condition:** an OTP may be submitted twice in parallel to two verifier replicas. If both requests read `unused` before either updates it, both might accept it. Checking and marking `consumed` must be sufficiently **atomic/consistent**; a challenge must never be reused to mint additional sessions.

**Multiple tabs/multiple devices:** each login attempt has an `attempt_id` and challenge bound to the session, account, and authenticator. When a user opens two tabs, the system must have a clear policy **either allowing two independent transactions or canceling the older transaction**; never let account A's OTP elevate account B's session. The fact that a TOTP code is valid over a time window does not mean the verifier may **accept an already-used OTP again**.

## 9. MFA at the Session Level, Not Just the Account Level

A `user.mfa_enabled = true` flag only describes that the user **has enrolled** MFA; it does not prove the **current login** completed MFA. Similarly, `password_verified = true` is only single-step evidence and must not be extrapolated to full assurance.

NIST **SP 800-63B-4 (2025)** specifies that a session **inherits AAL characteristics** from the authentication event that created it, may be treated at a lower level, but **must not be treated at a higher AAL** than the actual authentication event. Therefore, the server should know **which authenticator was verified, the factor type, the achieved AAL, and the authentication timestamp** before granting access.

| Data | Insufficient for Decision | Required Evidence |
|---|---|---|
| `mfa_enabled` on profile | Does not prove current session passed MFA | Verifier-validated event on this specific session |
| `mfa_method = totp` | Does not prove OTP was valid or unused | TOTP verification result + anti-replay/account binding |
| `trusted_device = true` in browser | Can be spoofed or device lost | Policy-driven identification/evaluation, not an arbitrary factor replacement |
| JWT with `aal=2` | Insufficient if token is forged/expired/wrong audience | Signature and trusted issuer, valid auth context, expiry, revocation, and permissions |

When moving from regular login to sensitive actions, apply **reauthentication** or **step-up** according to timing and transaction requirements. If a user only has AAL1 and an operation requires AAL2, you cannot simply overwrite an `aal` field in the session without performing a new authentication event meeting the target level.

## 10. Step-Up: Reauthenticating Without Losing Privilege Boundaries

For example, an account is in an `AUTHENTICATED` session sufficient to view an invoice list. When the user wants to **change the payout account**, the service requires reauthenticating with a stronger method and confirming the exact content.

```mermaid
flowchart TD
  A[Logged-in session at current level] --> B[Sensitive operation requested]
  B --> C{Authorized and sufficient AAL/freshness?}
  C -->|Not authorized| D[Deny - step-up does not grant permissions]
  C -->|Sufficient| E[Check content approval if needed]
  C -->|Insufficient AAL or too stale| F[STEP_UP_PENDING for this transaction]
  F --> G{Additional authentication succeeds?}
  G -->|No| H[Do not execute operation, retain/revoke old session per policy]
  G -->|Yes| E
  E --> I{Transaction content still matches and allowed?}
  I -->|No| D
  I -->|Yes| J[Execute and log audit event]
```

**Step-up is an assurance state transition, not a privilege-granting mechanism.** A user must not view admin data simply because they entered a valid OTP after being denied for missing permissions. For a high-value action, check session freshness, right AAL, right permissions, and **bind approval to transaction content**; if content is altered after confirmation, require re-approval.

A new `STEP_UP_PENDING` state may exist **alongside the prior-level session** for actions already permitted there, but must never elevate the entire session prior to verification. When a pending transaction is canceled or expires, do not complete the sensitive action. For particularly high risk, policy may force terminating the entire session and reauthenticating from scratch.

## 11. Federated Login (SSO) and Tokens: Do Not Misread MFA Level

In an SSO environment, the **IdP** performs authentication, while the relying application (**Relying Party — RP**) needs to know whether the authentication event meets the resource's requirements. Never treat `SSO success` or `email_verified` as sufficient MFA evidence.

When using an appropriate federation protocol, the RP must validate the assertion/token per specification, including **signature/issuer, audience, expiration, `state`/`nonce`/replay protection where applicable, and authentication context**. For example, in OpenID Connect, claims such as `acr`, `amr`, and `auth_time` can convey authentication information, but their meanings **must be agreed upon and mapped per policy**; never arbitrarily treat a client-supplied `amr=["mfa"]` string as AAL3 evidence.

With OAuth/OIDC, **an API-capable access token does not mean the ID token proves MFA**, nor is an ID token a reason to permit an unauthorized action. The RP must ensure it issues a full-privilege session only after obtaining appropriate authentication evidence, without letting newly linked accounts or legacy login channels bypass MFA conditions.

**SSO and session timeouts:** IdP sessions and RP sessions may expire differently. When an action requires recent reauthentication near execution time, the RP must have a mechanism to request/verify **freshness of the authentication event**, rather than merely redirecting to the IdP and receiving an assertion from an old SSO session without reauthentication.

## 12. Recovery Is Not an Automatic 'Complete MFA' Step

Losing a phone or security key can prevent an `MFA_PENDING` transaction from completing. When no sufficient authenticator remains, the user needs a **separate account recovery process**, not a **skip MFA** button that turns `MFA_PENDING` into `AUTHENTICATED`.

| Path | Proper Handling |
|---|---|
| Another **registered** sufficient authenticator remains | Use as an alternative authentication method per policy |
| All sufficient authenticators lost | Start a recovery process with appropriate IAL/AAL verification, then re-bind an authenticator |
| Entering a recovery code | Follow the recovery flow and separate **`RECOVERY_PENDING`** state, not treated by default as a normal MFA OTP |
| Helpdesk asked to remove MFA | Verify support agent permissions, requester identity, event, approval/audit logging; do not trust email or caller ID alone |
| Unfamiliar authenticator enrollment detected | Reject/revoke invalid binding, review issued sessions, and notify account owner |

Per **NIST SP 800-63B-4**, adding an authenticator and account recovery have independent verification/notification rules. An email link used for account recovery **does not automatically turn email into a login session MFA factor**. After recovery, protect the new binding, revoke potentially compromised factors, and handle old sessions per policy.

## 13. Session, Browser, and API Controls to Block Bypasses

Defense layers must work together:

| Layer | Recommended Controls | What Bugs It Prevents |
|---|---|---|
| **Session** | Random session secret, `Secure`/`HttpOnly`/`SameSite`, rotate on auth/privilege change, TTL and revoke | Session fixation, temporary cookie reuse, infinite sessions |
| **MFA challenge** | Bind to right account/session, time/attempt limits, single-use consume | Code guessing, replay, challenge swapping |
| **CSRF and navigation** | CSRF token or equivalent for state-changing requests, origin check where appropriate, validate redirect URLs | Others triggering flows/actions on user's behalf |
| **Authorization** | Deny by default, check permissions at the API and per transaction | UI-hidden routes still directly callable |
| **Login/rate limit** | Limit password, OTP, push, recovery attempts; monitor abuse | Brute force and MFA fatigue |
| **Audit** | Log events, denial reasons, protected account/attempt IDs | Undetected bypasses or access disputes |
| **Logout/incident** | Invalidate appropriate sessions/challenges/tokens, detect factor changes | Sessions remaining alive after revocation or credential leak |

**CSRF does not become MFA** and MFA does not replace CSRF protection: a full-privilege session can still be abused by a browser sending state-changing requests if the app lacks request-origin controls. For bearer tokens, protect storage and transport; for cookies, evaluate CSRF and SameSite. The same state principles apply to web, mobile, and APIs.

### 13.1. Avoid Overly Disclosing Responses

The UI may need to indicate *pending MFA required*, but must not allow an unauthenticated caller to look up full phone numbers, devices, recovery emails, roles, or account profile data. Wrong password, wrong OTP, and recovery messages should follow **anti-account-enumeration** policy. Never write OTPs/seeds, passwords, session cookies, or challenge secrets into support logs.

## 14. Three Illustrative Scenarios and Fixes

### Scenario A — API Accessible While UI Awaits OTP

After entering the right password, the user is sent to `/mfa/verify`. However, a data-reading API call still returns results because the API only checks that a cookie contains `user_id`.

**Root cause:** temporary cookie used like a full-privilege session; missing MFA state check at the API. **Fix:** separate or restrict the temporary session, require the API to accept only `AUTHENTICATED` sessions with sufficient AAL and authorization, rotate the session upon MFA completion; add API tests calling endpoints directly outside the UI.

### Scenario B — Using Account B's OTP to Complete Account A

An attacker holds an `MFA_PENDING` transaction for account A while controlling account B's OTP. The OTP verification API accepts `code` and a client-submitted account field, so it falsely accepts.

**Root cause:** challenge is not tightly bound to the pending account and session. **Fix:** verifier reads the account/authenticator from transaction A's server-side record, never accepting a client override; verify the right factor, validity/unused state, and update atomically. B's code must never elevate A.

### Scenario C — Two Tabs, One MFA Response, Two Sessions Issued

Two tabs await a code. The system receives the same OTP twice concurrently across two servers and issues two sessions because both see the challenge as unused.

**Root cause:** missing anti-replay and synchronized challenge consumption state. **Fix:** separate transactions or a controlled single-pending-session rule; check/mark as used atomically so an OTP cannot be reused and full session creation is bounded.

## 15. Security Test Matrix for Both Success and Failure Paths

These tests use **test accounts and authorized environments**, never touching real user accounts:

| Test | Initial State | Expected Result |
|---|---|---|
| Call personal API while unauthenticated | `ANON` | Denied, no data leaked |
| Correct password but OTP not yet entered | `MFA_PENDING` | Private APIs and full-privilege refresh tokens denied |
| Direct access to deep link/download/WebSocket | `MFA_PENDING` | Does not bypass MFA control gate |
| Submit account B's OTP for A | `MFA_PENDING` for A | Denied, no subject swap |
| Tamper with `user_id`, `mfa=true`, `aal=3` on client | `MFA_PENDING` | Does not alter actual server state |
| Replay OTP or reuse accepted challenge | `MFA_PENDING` / used | Subsequent uses denied |
| Send two valid MFA responses concurrently for same challenge | `MFA_PENDING` | At most one valid state transition/success per policy |
| Pending transaction expired/cancelled | `MFA_PENDING` | Cannot continue using old ticket |
| Switch account in another tab while MFA pending | `MFA_PENDING` | Accounts and challenges do not mix |
| MFA succeeds | `MFA_PENDING` | Issue/rotate new session, record true AAL, invalidate temp ticket |
| AAL1 session calls operation requiring AAL2 | `AUTHENTICATED` AAL1 | Step-up required; not executed early |
| Unauthorized user completes step-up | `AUTHENTICATED` | Still denied due to missing authorization |
| SSO returns stale assertion lacking freshness/AAL | SSO-dependent | Do not grant higher level than actual auth event |
| Change email/recovery while pending | `MFA_PENDING` | Denied, require full authentication and reauth per policy |
| Logout/session expiration/revocation | `AUTHENTICATED` | Old token/cookie no longer grants access |

Do not test only via browser UI. **Send direct requests** to APIs/protocol flows in the lab, test 401/403 behavior per design, concurrency states, page reloads, the back button, and caching. In particular, verify **re-authorization** at transaction execution time, not only when rendering buttons.

## 16. Common Pitfalls

| Pitfall | Consequence | Remediation Principle |
|---|---|---|
| Setting `logged_in=true` after correct password | MFA bypass when accessing resources outside OTP screen | Issue full-privilege session only after satisfying MFA policy |
| Giving `MFA_PENDING` full refresh/access tokens | App or attacker calls protected APIs | Narrowly scoped temp token, not user session privileges |
| Checking MFA only on the frontend | API/legacy/mobile routes bypass MFA | Enforce server-side, deny by default |
| Reading account ID from OTP request without binding | Using another account/session's code | Bind challenge server-side by account/attempt/authenticator |
| Not rotating session on level transition | Session fixation/reuse of old identifier | Issue new session secret, invalidate temporary ticket |
| Treating `mfa_enabled` as 'passed MFA' | Unauthorized AAL elevation for password-only sessions | Store **per-session** authentication evidence/events |
| Missing anti-replay/race protection | OTP can complete multiple sessions | Consume challenge atomically and rate-limit requests |
| Canceling step-up yet still executing action | Assurance bypass on transaction | Cancellation/expiration must leave sensitive action unexecuted |
| Email recovery auto-enabling full MFA session | Email compromise bypasses authenticator | Separate recovery, verify and re-bind authenticator |
| Trusting client `amr` claims or skipping assertion checks | Spoofed SSO/AAL level | Verify IdP, token, context, and freshness |

## 17. Self-Assessment Exercises

### Exercise 1 — Designing State Boundaries

A web app verifies a password, sets a `session_id` cookie, and then shows an OTP form. The `/profile` API only checks whether the cookie exists. Identify the flaw and the minimal changes needed in **session state, route policy, and timing of full cookie issuance**.

**Suggested answer:** an `MFA_PENDING` session/ticket without profile privileges is needed; the API must require `AUTHENTICATED` and authorization; only when the OTP is valid should a new full-level session be rotated/issued.

### Exercise 2 — Which Session's OTP?

A user opens two tabs logging into accounts A and B. A TOTP code for B is sent to the pending MFA endpoint for A. What data must be checked on the server to block B's code from completing A?

**Answer:** `attempt_id` bound to A, authenticator registered to A, valid and unused challenge/OTP, and pending state for the exact transaction. Do not use an arbitrary client-supplied account field as a trusted source.

### Exercise 3 — Must Single-Step WebAuthn Pass Through `MFA_PENDING`?

Can a WebAuthn authentication with user verification fully validated by the verifier per policy transition directly from `ANON` to `AUTHENTICATED`? Why?

**Answer:** yes, if it is a multi-factor authenticator and all AAL/protocol requirements are met. MFA is not defined by screen count or requiring a password first.

### Exercise 4 — When Step-Up Fails

A user is logged in to view invoices, starts changing the payout account, but cancels the reauthentication step. How should the application handle invoice viewing permissions and the payout account change request?

**Answer:** do not execute the payout account change; the prior session may continue viewing invoices if still valid and permitted by policy. Do not raise AAL, do not store fake approval; high risk may require terminating the entire session.

### Exercise 5 — SSO and Authentication Freshness

An application requires recent reauthentication right before an administrative action. The IdP returns an SSO session created several hours earlier. Why is merely receiving `SSO success` not necessarily sufficient?

**Answer:** the RP must verify AAL/authentication context and actual authentication time, requesting IdP reauthentication when needed; the token/assertion must be valid, match issuer/audience, and be protected against replay.

### Exercise 6 — Race and Bypass Scenarios at the API

Design five negative tests to evaluate an application with `MFA_PENDING`, including private API access, OTP replay, sending two parallel responses, client-side state tampering, and a recovery request. Explain what conditions force all tests to fail.

**Suggested answer:** deny private permissions by default before MFA completion; server-side state immutable from client; challenge bound to account and consumed atomically; recovery must follow a separate flow; only sessions with sufficient AAL/permissions can access resources.

## 18. Secure MFA Flow Design and Implementation Checklist

- [ ] Document `ANON`, `MFA_PENDING`, `AUTHENTICATED`, `STEP_UP_PENDING`, expiration, and cancellation states.
- [ ] Before sufficient MFA, never issue session/access/refresh tokens with full user privileges.
- [ ] Bind each challenge to the **exact account, transaction, authenticator, and session**, with TTL and attempt limits.
- [ ] OTP/push/WebAuthn results are fully verified by the verifier with anti-replay/race protection.
- [ ] After MFA completion, issue/rotate the session secret, invalidate the temp ticket, and record AAL and authentication timestamp.
- [ ] Protect sessions with TLS, secure cookies/tokens, CSRF controls, and proper revocation.
- [ ] Every endpoint—including API, mobile, download, GraphQL, WebSocket, and legacy routes—enforces state + authorization server-side.
- [ ] Client-side `mfa_enabled`, `logged_in`, `aal`, `amr` never decide authentication or authorization.
- [ ] Step-up only elevates assurance after completion, and **grants no additional authorization** when permissions are missing.
- [ ] SSO validates assertions/tokens and authentication context/freshness, never trusting a successful redirect as sufficient MFA.
- [ ] Logout, expiration, account switching, max attempts exceeded, and recovery transition state safely without shortcutting into a full session.
- [ ] Include negative tests, race tests, direct API path checks, and event monitoring without logging secrets.
- [ ] Policy uses methods matching AAL and threat model, including phishing resistance when required.

## Official References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): requirements for authenticators, verifiers, AALs, and sessions.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session creation/maintenance/revocation, session AAL limits, and reauthentication.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1/2/3 authentication criteria, phishing resistance, and timeouts.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, session ID rotation, cookies/tokens, and logout.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, error responses, attempt limiting, and login management.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA bypass, methods, and fallback/recovery flows.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, per-request permission checks.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting state-changing actions under session cookies.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `acr`, `amr`, `auth_time`, and assertion trust in SSO.
