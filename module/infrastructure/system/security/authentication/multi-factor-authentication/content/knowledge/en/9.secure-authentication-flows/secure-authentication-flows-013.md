# Granting Full Privileges Only After Verifying Valid MFA Evidence

## 1. A Valid Code Does Not Automatically Suffice to Grant Access

A service requires a password and a one-time code (OTP). Right after checking the password, it creates a login cookie and renders the OTP entry page. Before the user enters any code, a private API checks only that the cookie exists and returns account data. On screen, MFA looks active; in reality, **privileges were granted before valid MFA evidence existed**.

In another scenario, a valid OTP generated for **account B** completes an authentication request for **account A**, because the service reads `account_id` from client input without matching the pending session. Other systems accept the **same code twice** across separate verifier servers. These flaws show that checking whether a code string looks right or matches an algorithm **is not the end of a secure authentication transaction**.

Within the **Secure Authentication Flow Design** chapter, this lesson focuses on the **authorization-granting decision boundary**: only once the server verifies sufficient proof regarding authenticator, account, transaction, timestamp, and assurance level may it issue a session with corresponding privileges. This is **general Multi-Factor Authentication (MFA) security** knowledge, independent of programming language, framework, or specific vendor.

After this lesson, learners can: define what constitutes valid MFA evidence; design an assured session-issuance gate (*authorization gate*); protect partially authenticated state; stop replay, account swapping, concurrency races, and premature elevation; distinguish authentication evidence from business permissions; and test intentional MFA bypass attempts.

## 2. Four Concepts to Distinguish: Enrollment, Verification, Assurance Level, and Authorization

| Condition | What Does It Prove? | What Does It **Not** Prove? |
|---|---|---|
| **Account has MFA enabled** | Policy or registered authenticators exist | Current login has passed MFA |
| **Valid password** | *Knowledge* factor proof verified | Claimant completed required MFA |
| **Valid MFA evidence** | Verifier validated required factor/protocol in a transaction for the right account | User may perform every action |
| **Authentication Assurance Level (AAL)** | Trust level of the **actual authentication event** per applicable rules | Authority to read others' profiles or grant admin |
| **Authorization** | Account holds permission for specific resources and actions | MFA checks may be skipped |

An **authenticator** proves control of a factor: e.g., TOTP app, FIDO2 key, or hardware OTP token. The **verifier** checks the authentication response. A **session** lets the app remember a valid authentication event via a session secret; it **does not itself create an extra factor**.

For example, `user.mfa_enabled = true` is an account attribute, not session evidence. Flags like `client.mfa_complete = true`, `aal = 3`, or a browser-generated *MFA success* message are likewise no basis to mint tokens. Trust only **verification outcomes recorded by a trusted server**, or assertions from an authenticated identity provider validated per protocol.

## 3. Invariant Principle: Verify First, Grant Access After

Workflows must uphold the following invariant:

> **Never issue a session/token with full user privileges before the verifier has validated every mandatory proof for that attempt and recorded the outcome in a way immune to reuse or cross-transaction swapping.**

Enforce this invariant across UIs, APIs, mobile apps, SSO, and legacy entry points. Redirecting to `/mfa` offers zero protection if APIs still trust a cookie issued after the password step.

| Server-Side State | Permitted | Forbidden |
|---|---|---|
| **Unauthenticated** (`ANON`) | View public resources; initiate login | Access private resources, issue full-privilege access/refresh tokens |
| **Passed initial step, awaiting MFA** (`MFA_PENDING`) | Complete exact challenge, pick eligible method, cancel transaction | Read private data, add authenticators, call business APIs, grant admin privileges |
| **Verified required MFA** (`AUTHENTICATED`) | Create session at proven AAL; access **if authorized** | Automatically bypass authorization, reauthentication, or special transaction approvals |
| **Stepping up** (`STEP_UP_PENDING`) | Complete supplemental auth for sensitive action | Execute action before new assurance level is confirmed |

A suitable **multi-factor cryptographic authenticator** can satisfy MFA in **one ceremony** (such as WebAuthn with policy-compliant user verification); two screens or a prior password step are not mandatory. What decides is **verified evidence**, not UI step count.

```mermaid
flowchart TD
  A[Receive auth request] --> B[Verify initial step and policy]
  B --> C{Sufficient proof for required level?}
  C -->|Not yet| D[MFA_PENDING: auth-completion access only]
  D --> E[Verifier checks supplemental proof]
  E --> F{Right account, tx, authenticator, unexpired, unused, sufficient level?}
  F -->|No| G[Deny, record failure, grant no access]
  F -->|Yes| H[Consume challenge and finalize auth outcome]
  C -->|Sufficient via one valid ceremony| H
  H --> I[Issue new session/token at verified AAL]
  I --> J[Enforce authorization on each resource access]
  G --> D
```

The rejection branch keeps pending state **only while time and attempt limits per policy remain**; if expired, locked, or attack signs appear, invalidate the transaction and require restarting. This diagram illustrates principled flow, not a specific authenticator protocol.

## 4. When Is MFA Evidence Considered Valid?

The server must never check solely *does the OTP match?*. Verify all conditions appropriate to the method:

| Verification Question | Why | Negative Test Example |
|---|---|---|
| **1. Right account?** | Authenticator response must bind to the logging-in owner | Send account B's code to A's session |
| **2. Registered, active authenticator?** | Pending or revoked keys/tokens must not work | Use code from device reported lost |
| **3. Right transaction/session?** | One challenge's response must not elevate another session | Swap `attempt_id` or use another tab's push |
| **4. Cryptographically/protocol valid?** | Never trust self-reported success, bad signatures, or guessed OTPs | Modify `approved=true` payload on client |
| **5. Unexpired and un-replayed?** | Stop replay or indefinitely hanging sessions | Resubmit already-accepted code/challenge |
| **6. Right factor types and AAL attributes?** | One possession factor may not satisfy two-factor policy | Verify TOTP only and label session AAL2 without another factor |
| **7. Matches current policy?** | Roles or requirements might change mid-wait | High privilege requested yet weak fallback used |
| **8. No mandatory denial condition?** | Locked account, revoked factor, max attempts, anomalous risk | Use old challenge after revoking device |

For TOTP, **six-digit codes are not cryptographically bound to a specific tab or URL**. The verifier must use server-side transaction state to tie verification to the **registered account and authenticator**, and block **reusing already-accepted codes** within their validity window, even across concurrent sessions. This control **does not make TOTP phishing-resistant**: attackers can still trick users into entering or relaying live codes.

### 4.1. Mandatory Checks Differ by Method

| Method | Must Substantively Verify | Common Critical Bug |
|---|---|---|
| **Password + TOTP/HOTP** | Valid password, OTP from exact account's seed, valid time/counter, anti-replay, attempt limits | Trusting valid code while skipping password or re-accepting TOTP |
| **Password + push** | Response from registered authenticator, exact session challenge, unused, unexpired, genuine approval | Accepting merely from `approve=true` request or another account's push |
| **WebAuthn/FIDO2** | Challenge, signature, registered credential ID/public key, RP ID/origin, UP/UV flags per policy | Trusting client-reported credential ID or UV flag outside verified output |
| **OTP/recovery code** | Distinguish registered auth codes from **recovery-only codes** | Accepting recovery code and granting full MFA session like normal OTP |
| **SSO/federation** | Valid assertion/token from trusted IdP, right subject and target app, auth context, freshness | Trusting successful redirect or unverified `mfa=true` claim |

Methods must also meet applicable assurance-level rules. NIST **SP 800-63B-4 (2025)** specifies AAL2 requires two factors or an appropriate multi-factor authenticator and **must offer at least one phishing-resistant option**; AAL3 adds stricter requirements including phishing-resistant protocols and appropriately protected non-exportable private keys. **Never infer AAL from product names or screen counts.**

## 5. Designing Minimal-Privilege Login Transactions Before MFA

After a valid password yet before MFA completion, the server may store a **temporary transaction** tracking who is awaiting verification. That is **not a full-privilege login session**.

A logical structure might include:

```text
pending_authentication:
  attempt_id:       random, unpredictable identifier
  subject_id:       server-side account reference
  first_step:       verified status of initial proof
  required_level:   AAL and policy requirements
  allowed_methods:  eligible authenticators for transaction
  challenge_ref:    selected challenge and authenticator
  expires_at:       transaction deadline
  retry_budget:     attempt and resend limits
  status:           PENDING | VERIFIED | CONSUMED | EXPIRED | REVOKED

This is an explanatory data model, not a verbatim storage format.
```

**Crucial:** this data is **held and controlled by the server**. Browsers may hold only a bounded temporary reference; they must never alter `first_step`, `subject_id`, `required_level`, or `status` to trick the server into granting access. Keep passwords, seeds, OTPs, and recovery codes out of session IDs, URLs, and logs.

### 5.1. What Exactly Is Permitted in Pending State?

Only explicitly defined endpoints for **completing the transaction**: viewing minimal prompts, submitting challenge responses, choosing among eligible registered authenticators, canceling, or retrying within limits. Disallow changing email, adding keys, exporting data, minting API keys, issuing refresh tokens, or accessing admin privileges.

If the UI must show a display hint, expose minimal data and guard against **account enumeration**. Never let someone with a leaked password query all MFA methods, recovery emails/phones, or transaction history of the account owner.

## 6. Verification and Session-Finalization Sequence: What Must Come First?

A multi-step login can be illustrated as:

```mermaid
sequenceDiagram
  participant U as User
  participant C as Browser/App
  participant V as Verifier
  participant S as Trusted State Store
  U->>C: Initiate login
  C->>V: Submit initial proof
  V->>S: Verify, create PENDING tx for exact account
  V-->>C: Narrow-scoped temp ticket
  U->>C: Provide supplemental MFA proof
  C->>V: Submit ticket and response over protected channel
  V->>S: Read tx, verify account/challenge/AAL
  V->>S: Finalize result; mark challenge used
  S-->>V: Final valid, unconsumed outcome
  V->>V: Issue session secret/token at verified level
  V-->>C: Full-privilege session per allowed scope
  C->>V: Request private resource
  V->>V: Verify session, AAL, and authorization
```

**Logical order must hold:** substantive verification → anti-reuse finalization → session issuance. Issuing full-privilege tokens **before** state is verified/finalized risks leaving valid sessions without matching MFA proof if a late step fails or races.

### 6.1. Technology-Agnostic Pseudocode

```text
function finish_authentication(pending_ticket, response):
    attempt = load_verified_pending_attempt(pending_ticket)
    if attempt missing, expired, revoked or consumed:
        return DENY

    if account_locked_or_authenticator_revoked(attempt):
        return DENY_AND_INVALIDATE_ATTEMPT

    method = select_method_from_server_policy(attempt)
    result = verify_authenticator_evidence(method, response, attempt)

    if not result.valid:
        record_failure_and_enforce_attempt_limits(attempt)
        return DENY

    if not result.bound_to_expected_account_and_attempt:
        return DENY_AND_FLAG_ANOMALY

    achieved = calculate_assurance_from_verified_evidence(attempt, result)
    if not meets_required_policy(achieved, attempt.required_policy):
        return DENY

    commit = consume_evidence_and_finalize_attempt_atomically(attempt, result)
    if not commit.success:
        return DENY

    return issue_new_session_from_verified_result(commit, achieved)
```

This is **principled pseudocode**, not a complete authentication library. For OTPs lacking per-session challenges, consumption must enforce **system-wide OTP/time-step tracking per authenticator**; for challenge-based protocols, bind challenges to transactions and accept once. Concurrent requests need race-proof design, not merely an in-memory boolean on one server.

### 6.2. Finalizing Across Multiple Servers

Suppose two requests send the same TOTP code nearly concurrently to two verifier instances. If each reads `unused` and issues a session before recording consumption, **both can succeed**. A **consistent, atomically updated** state mechanism is required so proof is accepted once per policy. Session locks, account state, and revocations must likewise enforce consistently across replicas.

When splitting verifier and session-issuer into two services, the issuer must receive **verified outcomes over a trusted channel**, bound to the exact transaction, never accepting `MFA_SUCCESS` from a browser or unauthenticated webhook. On network errors between steps, never **assume success**; handle retries/idempotency safely, confirming whether issuance occurred before issuing again.

## 7. Post-Verification: Issuing Sessions at the Right Level, Account, and Time

**Authentication events** and **persistent login sessions** are separate entities. Valid sessions are created only after the verifier obtains genuine verification outcomes, with securely generated session secrets bound to the exact subject.

Per **NIST SP 800-63B-4**, a session **must not be treated as having a higher AAL than the authentication event that created it**. A session may be treated lower per policy, yet never upgraded from AAL1 to AAL2 merely by editing a claim. NIST also requires session secrets of at least **64 bits** from an approved random generator exchanged over protected channels; organizations should rely on vetted session mechanisms rather than inventing predictable tokens.

### 7.1. Keeping Temporary Tokens and Full Tokens Separate

| Component | Before MFA Completes | After MFA Completes |
|---|---|---|
| **Temp ticket/session** | Only for actions completing MFA | Marked ended/invalidated; never kept as a full session |
| **Session ID/cookie** | Carries no private data access | Issued or **rotated** to fresh secret bound to verified outcome |
| **Access token** | No full API privileges issued | Issued only with scopes/claims matching auth level and real permissions |
| **Refresh token** | No full-privilege refresh token issued prematurely | Issued only after valid outcome, with proper expiry/revocation rules |
| **AAL and `auth_time`** | Never self-declared complete | Recorded from verifier-checked authentication evidence/event |

OWASP recommends **rotating session IDs when privilege levels change**, especially transitioning pre-auth to authenticated, to mitigate **session fixation**. For web cookies, use `Secure`, `HttpOnly`, appropriate `SameSite`, TLS, and CSRF protection on state changes. Secure cookies do not replace MFA or authorization checks; device malware and session theft remain risks to manage.

### 7.2. Never Mix UI State with Trusted State

UIs may show/hide screens from client state, yet **every request to private resources** must verify server-side trusted state/credentials. Never trust `localStorage.mfaDone`, query parameters, custom headers, or JSON payloads saying `mfa: true` unless verified as tokens/claims issued by a trusted entity.

Never pass session secrets in URLs due to leakage in history, referrers, and logs. Enforce lifetimes, support logout/revocation, and check expired tokens or changed permissions. Proper login MFA alone cannot protect a cookie stolen afterward.

## 8. Valid Proof at an **Insufficient Level** Must Still Be Rejected

A TOTP code may be algorithmically right while the system demands a **phishing-resistant** method. A WebAuthn signature may validate while lacking **user verification** when policy requires UV. A user may satisfy AAL2 while an action demands a stronger level or property. In every case, **never grant privileges exceeding verified outcomes**.

| Technical Result | Resource Policy | Decision |
|---|---|---|
| Valid password, OTP unverified | MFA required | Maintain pending state only, **grant no privileges** |
| Valid TOTP and valid initial factor | Combination permitted, conditions met | May create session at actual achieved level |
| Valid TOTP | Privileged account mandates phishing resistance | **Insufficient**, do not elevate to privileged session |
| Valid WebAuthn signature lacking required UV | Multi-factor authenticator with UV needed | **Insufficient** for target level |
| WebAuthn passes protocol and level checks | Account active, no other blocks | May issue session **after** finalization; permissions checked separately |
| IdP assertion states authenticated yet lacks required context | RP requires MFA at defined level | Ask IdP for proof or enforce step-up |

Using a FIDO2 key does not automatically equal **AAL3**: NIST 2025 also requires non-exportable private keys, hardware protection, and specific technical criteria. **Method name is not assurance level**; assurance level is the verified outcome of the transaction under the applicable framework.

## 9. MFA Cannot Replace Authorization and Transaction Approval

Even after issuing a full session, the system must check:

1. **Who is permitted?** Roles, resource scope, active permissions, and account status.
2. **At what level authenticated?** Does the session satisfy AAL, phishing resistance, or policy traits?
3. **Is reauthentication needed?** Elapsed time since last auth, risk, and step-up rules for the action.
4. **Is content approval needed?** Do recipient, amount, granted roles, or export/deletion scopes require confirmation and/or independent approval?

For example, a user lacking admin roles logs in strongly with WebAuthn. They still **must not receive admin privileges** solely due to high AAL. Conversely, an authorized admin whose session bypassed MFA **must not enter admin consoles** merely because authorization allows that role.

### 9.1. Step-Up Is a Fresh Authentication Gate for Sensitive Actions

When a user in a valid session requests changing a recovery address, adding an authenticator, or granting privileges, the server may demand **reauthentication/step-up**. Only once the supplemental step **meets policy and remains fresh** does the action run. If canceled or expired, **do not execute the sensitive transaction**; the prior session may continue at its old level if still valid and permitted.

**Exact content approval** is another layer: never verify only the approver while ignoring that amount, recipient, or role mutated after the confirmation screen. Where needed, the server must bind approval to **immutable transaction content** and recheck right before execution.

## 10. Handling Failure Paths via Fail-Closed Principles

| Event | What the System Should Do | Strictly Avoid |
|---|---|---|
| Wrong or missing OTP | Hold pending state within limits; log failure | Issuing access tokens just because password matched |
| Challenge expired | Invalidate; require issuing valid new challenge | Accepting stale codes to "help the user" |
| Already-used OTP | Reject replay, alert if needed | Re-accepting within the same window |
| User cancels MFA | End pending transaction, grant no full session | Keeping `logged_in` and allowing API calls |
| Push denied or spammed | Grant no privileges; throttle prompts/investigate | Auto-downgrading to weak factor |
| Verifier/IdP unresponsive | Accept no unverified outcomes; run incident flow | "Temporarily assume MFA passed" to keep uptime |
| Revoked authenticator detected | Reject and invalidate related transactions | Trusting stale cache ignoring revocation |
| All authenticators lost | Route to **separate account recovery** | Turning email recovery links into valid MFA logins |
| Error after auth commit before returning session | Check final outcome, retry safely, avoid duplicate minting | Minting full tokens by guessing first attempt succeeded |

**Fail-closed** does not mean permanently locking users out on network glitches. You can offer a registered backup authenticator or approved recovery workflow, yet **never grant privileges for a transaction lacking valid proof**. Emergency recovery accounts require dedicated policies, tight privileges, and monitoring; never turn them into wide MFA bypasses.

### 10.1. MFA Succeeded Yet Device Is Stolen Afterward

Valid login MFA does not keep a session safe forever. If a cookie/session token is stolen post-login, attackers can use the session without re-entering OTPs. Enforce timeouts, reauthentication for sensitive actions, anomaly detection, and revocation on suspected takeover.

## 11. Federating Multiple Systems: MFA Evidence from IdP/SSO

In SSO, the relying application (**Relying Party — RP**) typically relies on **assertions or tokens issued by an IdP** rather than checking passwords/keys directly. This can serve as trusted proof **if** the RP validates per protocol, rather than merely receiving a successful redirect.

The RP must verify signatures/integrity protection, **issuer**, **audience**, expiration, **state/nonce**, and anti-replay as required, binding exact subject and agreed authentication level. With OpenID Connect, `acr`, `amr`, and `auth_time` provide context, yet exact meanings depend on the IdP–RP contract. Never arbitrarily interpret `"mfa"` strings as AAL3.

**Special risk:** an old SSO session may remain active even when the RP needs fresh reauthentication. The RP must verify **freshness and assurance level of the IdP event**, not simply accept a newly minted token from an old IdP session. RP full-session issuance is valid only once the assertion passes validation and **meets the RP's own policy**.

## 12. Test Suite: Proving No Early Privilege Grant Is Possible

Tests below target **test accounts on authorized systems** to verify design, never real users' accounts.

| Test Case | Expected Result |
|---|---|
| Enter valid password, **omit MFA**, call `/profile` API | **Denied**, zero private data returned |
| Directly hit download, GraphQL, WebSocket, or mobile API in pending state | **Denied** for functions needing full sessions |
| Tamper `mfa_done=true`, `aal=3`, `account_id` in client payload | Does not elevate server state or mint tokens |
| Submit account B's OTP for A's pending session | Denied; no subject switch |
| Use OTP from revoked authenticator | Denied, logged if needed |
| Replay an already-accepted OTP/challenge | Replay rejected, no extra session issued |
| Two parallel requests submit same proof | No two independent auth outcomes from single-use evidence |
| Valid TOTP lacking required first factor | Not counted as MFA complete |
| Valid OTP when policy mandates phishing resistance | No privileged phishing-resistant access granted |
| Valid WebAuthn signature lacking required UV flag | Target AAL not granted |
| MFA wrong/expired/canceled or verifier error | No default privilege-granting fallback |
| SSO assertion with wrong audience/issuer or missing context | No full session issued |
| Valid MFA step completes cleanly | Issues/rotates new session at exact AAL/account; temp ticket voided |
| MFA-complete session yet user lacks role | Resource denied due to missing authorization |
| Request sensitive action then cancel step-up | Action unexecuted; old session level unchanged |
| Revoke session after device reported lost | Old cookies/tokens lose access per revocation policy |

### 12.1. How to Test Without Misleading Yourself?

Do not check only that the UI renders an MFA page. Inspect **actual server responses**, issued sessions, claims/scopes, pre/post-auth cookies, multi-instance consistency, and parallel request behavior. Ensure test artifacts never store OTPs, seeds, session tokens, or secrets.

Negative tests must **fail as expected**; that proves bypass blocks work, not broken tests. Track results and link them to specific policy requirements for regression checks after any login-flow change.

## 13. Three Illustrative Scenarios and Fixes

### Scenario A — 'Valid Password' Treated as 'Logged In'

After checking the password, a service sets `logged_in=true` in the session, sends a push, and shows a waiting screen. A legacy API route only checks `logged_in` and serves private files.

**Flaw:** privileges granted on first-factor proof alone. **Fix:** issue only a narrowly scoped `MFA_PENDING` ticket; APIs must verify `AUTHENTICATED` sessions and true AAL; only after valid verifier MFA results should full sessions rotate/issue. Test legacy APIs, not just the new login UI.

### Scenario B — Two Sessions Use the Same TOTP Code

An account has two logins awaiting TOTP. Two requests in the same interval hit different verifiers and both succeed because each keeps "used" state in local memory.

**Flaw:** missing system-wide OTP anti-reuse. **Fix:** record code acceptance per authenticator and time step with sufficient concurrency consistency; check/consume atomically. Never mint two independent sessions simply because one code hit two instances.

### Scenario C — Valid MFA Yet Insufficient for Admin Action

An employee logs in with password + TOTP, both verified properly. Then they request editing security policy, where the organization mandates **phishing-resistant** auth and independent approval.

**Flaw if allowed:** conflating generic MFA proof with the action's **exact level/properties**, skipping authorization and approval. **Fix:** keep regular session at its achieved level, require step-up with an eligible method, check permissions, display changed content, and require independent approval per policy. If step-up fails, leave the action unexecuted.

## 14. Self-Assessment Exercises

### Exercise 1 — Account Has MFA, Session Does Not

A profile states `mfa_enabled = true`. The user just typed the right password and sees the code prompt. May an API return private profile data? Name the missing proof and proper state.

**Suggested answer:** no. Profile MFA enrollment differs from the current event; state must be `MFA_PENDING`, limited strictly to completing verification.

### Exercise 2 — Valid Code for Wrong Account

A valid TOTP for B is sent with `account_id=A`. List checks the server must run before accepting.

**Answer:** look up transaction/account from server-trusted ticket, pick authenticators bound to A, verify code and used state, ignore client-tampered `account_id`. B's code cannot complete A.

### Exercise 3 — Two Verifiers Receive One Code

Two verifiers accept the same OTP concurrently. Does setting `used = true` in each server's RAM solve it? Why?

**Answer:** no, because state is inconsistent across instances. Record consumption system-wide and update atomically to stop replay/races.

### Exercise 4 — Distinguish Valid MFA from Admin Authority

An employee without an admin role logs in with a security key and valid UV. Should they receive admin privileges?

**Answer:** no. Valid authentication does not replace authorization; the service must check active roles/scopes and deny if missing.

### Exercise 5 — Valid OTP Yet Below Required Level

A transaction mandates phishing-resistant MFA, yet the user completed password + TOTP. How should the system respond?

**Answer:** it may record verified proof for general login policy, yet **must not** execute the phishing-resistant transaction; demand a compliant method or deny if unavailable.

### Exercise 6 — MFA Result from IdP

An RP receives an ID token with `amr=["mfa"]`, without checking issuer, signature, audience, or auth timestamp. Should it grant a full session?

**Answer:** no. Validate token/assertion per protocol, trusted issuer, subject, audience, expiry, anti-replay, and auth context/freshness per RP policy. An unverified claim is not proof.

## 15. Pre-Deployment Checklist for Authentication Flows

- [ ] Unauthenticated, MFA-pending, MFA-complete, and step-up states defined and enforced **server-side**.
- [ ] Valid passwords or `mfa_enabled` never create full sessions/access tokens.
- [ ] Authentication proof verified for **right account, authenticator, transaction, expiry, revocation status, and policy**.
- [ ] Each OTP/challenge is single-use per rules, attempt-limited, and race/replay-proof across verifiers.
- [ ] Challenge state finalized reliably prior to session issuance; network/IdP errors never count as success.
- [ ] Full sessions issued/rotated post-auth; temporary tickets invalidated and unusable as access/refresh tokens.
- [ ] Sessions never assigned an **AAL higher than the true authentication event**; phishing resistance and UV verified per policy.
- [ ] APIs, web, mobile, GraphQL, WebSocket, downloads, and legacy routes all enforce state, AAL, and permissions server-side.
- [ ] Client-sent `mfa=true`, `aal=3`, `logged_in=true` cannot elevate trust state.
- [ ] SSO validates assertions/ID tokens, issuer, audience, auth context, and freshness; never trusts redirect success as sufficient MFA.
- [ ] Sensitive actions enforce reauth/step-up, authorization checks, and content approval where needed.
- [ ] Wrong/canceled/expired MFA, locked accounts, revoked authenticators, and IdP outages **never grant privileges**.
- [ ] Recovery is a separate verified workflow, never an MFA skip button.
- [ ] Negative tests, concurrency, revocation, and **secret-free** audit logging verified.

## Official References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): verifiers, authentication methods, AALs, and anti-replay.
- [NIST SP 800-63B-4 — Authenticator Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): authenticator validation, OTPs, cryptography, freshness, and anti-reuse.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session secrets, session continuity, and session AAL bounds.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): authentication events at AAL1/AAL2/AAL3, phishing resistance, and assurance criteria.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): enforcing MFA, anti-bypass, switching factors, and managing recovery.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): verification, anti-guessing, and reauthentication.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, post-login session ID rotation, cookies, and logout.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and per-request permission checks.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Tokens, issuer/audience, `acr`, `amr`, `auth_time`, `nonce`, and trust in federated login outcomes.
