# Failure Path — Handling Failure Branches in Authentication Flows

## 1. What is a failure path and why design it upfront?

In an **authentication flow**, the *success path* consists of valid steps leading to a successful authentication decision. The **failure path** covers the handling branches when evidence is insufficient, a request is invalid, security conditions fail, or a required dependency encounters an error. Examples include a wrong password, expired TOTP, passkey challenge mismatch, OIDC response with the wrong issuer, expired session, or temporarily unavailable authentication service.

A secure flow must define **outcomes and state** for every failure branch, rather than merely displaying "Login failed". It must answer:

1. Is any access granted, session created, or authentication assurance elevated?
2. May the credential, challenge, OTP, recovery code, or pending transaction still be used?
3. How should a legitimate user be guided to recover?
4. How will the server log events, enforce attempt limits, and detect attacks?
5. Could the response accidentally leak account existence, enrolled MFA factors, or other sensitive details?

This lesson belongs to the **Authentication flow** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Knowledge of credentials, passwords, MFA, passkeys, certificates, tokens, sessions, federated identities, and account recovery must also apply when **authentication fails**. Learners need to model trust boundaries accurately and design responses for phishing, replay, bulk login attempts, and operational failures.

> **Critical invariant:** Never grant or elevate authentication privileges just because one part of the flow succeeded. Decisions to establish sessions or issue tokens must rest on **all mandatory conditions** verified on the server.

A failure path does not mean every error is an attack. A user mistyping a password, a skewed TOTP clock, or a brief network drop are normal occurrences. The design must stay secure while letting legitimate users retry per policy, avoiding mass lockouts triggered intentionally by adversaries.

## 2. Classifying failures by cause and security decision

| Failure category | Examples | Minimum decision | Key considerations |
| --- | --- | --- | --- |
| **Invalid evidence** | Wrong password, wrong OTP, invalid WebAuthn signature. | Deny authentication; create no new session. | Record failure, enforce attempt limits, leak no secrets or account state. |
| **No-longer-valid evidence** | Expired OTP/challenge, expired token, or revoked credential. | Reject that evidence; require a fresh flow when needed. | Never "stretch deadlines" or accept stale responses for UX convenience. |
| **Protocol context mismatch** | OIDC bad state/nonce/issuer/audience, SAML bad recipient, or replay. | Terminate the associated login transaction. | Never skip checks because a signature is valid in another context. |
| **Policy unsatisfied** | Missing MFA, low assurance level, disabled account. | Do not grant the requested access tier. | May offer step-up authentication when policy permits. |
| **Abuse or risk signals** | Credential stuffing, password spraying, excessive recovery requests. | Throttle/pause/challenge further based on risk. | Avoid naive lockouts that turn into denial-of-service vectors. |
| **System errors** | Auth database outage, IdP timeout, unable to read verification keys. | Never assume authentication succeeded without verification. | Show temporary error, emit metrics, allow controlled retries. |
| **Session or authorization error** | Expired session, wrong token audience, user lacks resource permission. | Reject the corresponding request. | Distinguish "unauthenticated" from "authenticated but unauthorized". |

**Bad evidence** and **infrastructure errors** can both stop a login, yet should not be treated identically internally. If the database fails, incrementing "wrong password" counters for every user causes false lockouts. If a token signer cannot be verified because trust keys are unavailable, the server must **reject unverified tokens** while raising operational alerts.

### Guiding principles

- **Fail securely / fail closed for authentication decisions:** no verified evidence means no new privileges. This does not mean deleting all prior valid sessions whenever a dependency blips; existing session lifecycles follow their own policy.
- **Clear internal error classification:** invalid credentials, protocol errors, risk blocks, expirations, missing permissions, and operational outages need distinct codes/events for investigation.
- **Minimize public-edge disclosure:** prevent messages, status codes, response latency, or next steps from easily revealing account identities.
- **Properly close/consume transactions:** spent, expired, or mismatched challenges cannot be reused to reach success.
- **Controlled recovery:** let users start a fresh transaction or use a secure recovery channel, never "skip the failing step".

## 3. State model of a login flow

Failure paths are easier to verify when login is modeled as a **state machine** rather than UI conditionals:

~~~mermaid
stateDiagram-v2
    [*] --> Started
    Started --> PrimaryVerified: Primary evidence valid
    Started --> Rejected: Invalid evidence / risk
    Started --> Expired: Transaction timed out
    PrimaryVerified --> AdditionalPending: MFA / step-up required
    PrimaryVerified --> Authenticated: Policy satisfied
    AdditionalPending --> Authenticated: Supplemental factor valid
    AdditionalPending --> Rejected: Invalid / attempt limit exceeded
    AdditionalPending --> Expired: Timed out
    Started --> Unavailable: System unable to verify
    PrimaryVerified --> Unavailable: Dependency unavailable
    AdditionalPending --> Unavailable: Dependency unavailable
    Rejected --> [*]
    Expired --> [*]
    Unavailable --> [*]
    Authenticated --> [*]
~~~

This is a **conceptual state machine**; a single mistyped OTP need not immediately terminate the entire transaction. Policy may allow several retries before transitioning to `Rejected`. However, only `Authenticated` may lead to a **successful login session**.

| State | Guarantees established | What is permitted? | What is NOT permitted? |
| --- | --- | --- | --- |
| `Started` | Evidence not yet fully verified. | Accept and check initial credential. | Issue a session treated as logged in. |
| `PrimaryVerified` | First factor valid. | Proceed to policy-required checks/challenges. | Access protected APIs if MFA remains mandatory. |
| `AdditionalPending` | Further verification required. | Submit and verify MFA, enforce attempt limits. | Elevate privileges solely from a client-sent flag. |
| `Rejected` | Verification failed or policy violated. | Log event, guide retry or support. | Reuse rejected evidence to create a session. |
| `Expired` | Transaction timed out. | Initiate an appropriate fresh transaction. | Silently extend lifetime to accept stale challenges. |
| `Unavailable` | Unable to decide safely due to system failure. | Show temporary error, alert, and retry per policy. | Default to "valid" because the auth server failed. |
| `Authenticated` | All authentication policies satisfied. | Create a fresh session with appropriate scope and lifetime. | Grant blanket resource access without authorization checks. |

A **pending login transaction** should bind to the initiating session/device via an appropriate mechanism, storing expiration, attempt count, and consumption status. Never allow the client to send `state=Authenticated` or `mfaPassed=true` to steer server decisions.

## 4. Failure paths in password login

A secure password flow typically has three layers: **pre-check abuse controls**, **verifier check**, and **post-password policy checks**.

~~~mermaid
flowchart TD
    A["Login request over TLS"] --> B{"Threshold exceeded or<br/>risk-restricted?"}
    B -->|"Yes"| R["Throttle / delay<br/>log appropriate event"]
    B -->|"No"| C["Lookup verifier<br/>and verify password"]
    C --> D{"Valid credential?"}
    D -->|"No"| F["Generic failure response<br/>update failure signals"]
    D -->|"Yes"| E{"Auth policy<br/>satisfied?"}
    E -->|"No"| M["Create MFA/step-up challenge<br/>do not issue full session"]
    E -->|"Yes"| S["Create secure new session"]
    M --> N{"Additional evidence<br/>valid and unexpired?"}
    N -->|"Yes"| S
    N -->|"No"| F
~~~

### 4.1. Wrong username or wrong password

Applications should usually show a generic message, such as:

> Unable to sign in with the provided credentials. Please check your details or use account recovery.

Avoid two publicly distinguishable messages like "no account with this email" versus "email exists but password is wrong". **Account enumeration** assists phishing, credential stuffing, and staff directory harvesting. Control differences in processing time, HTTP status codes, API payloads, and subsequent screens. No fixed "sleep" guarantees perfect timing parity; use vetted password verification libraries and test actual side channels.

For nonexistent accounts, the server can run a dummy verifier or equivalent path to reduce stark latency gaps compared to real password checks; designs must consider KDF cost and DoS resilience. **Never store raw passwords** or emit passwords, hashes, or tokens into logs.

### 4.2. Repeated failures and automated abuse

Attempt limits should combine **account, IP/network, session/device signals, and campaign patterns**. An IP-only limit can block legitimate users behind shared NAT; an account-only limit lets attackers lock out victim accounts.

Risk-tailored responses include progressive delays, rate limits, additional challenges, temporary blocks, alerts, or account recovery flows. Maintain **shared limits across instances** and visibility into distributed attempts. Client responses can return appropriate throttling/wait feedback while still avoiding disclosing unconfirmed account status.

### 4.3. Valid password when MFA is mandatory

This is **not yet the success path**. The server merely records that the primary factor passed, creates a short-lived MFA transaction, and awaits the supplemental factor. If OTP is wrong, expired, or exceeds attempt caps, the system issues no authenticated session. Holding a temporary cookie/transaction ID for MFA state **must never** suffice to call protected APIs or change credentials.

If the app already has a **low-assurance** session and the user attempts step-up for a sensitive operation, failure must **deny the privilege escalation/action**. The existing baseline session can usually remain active per policy; do not automatically wipe an entire account over an MFA typo.

## 5. Failure paths in MFA, OTP, and risk-based authentication

| Scenario | Correct decision | Helpful response |
| --- | --- | --- |
| TOTP mismatch | Reject MFA step, record one attempt. | Remind user to check current code; allow retry while attempts remain. |
| TOTP expired or clock skew beyond window | Reject stale code. | Suggest syncing device clock and entering a fresh code. |
| TOTP already accepted in same window | Enforce anti-replay per policy; prevent reuse. | Request a fresh code if appropriate, without leaking secret. |
| SMS/email OTP fails to arrive | Never auto-complete MFA. | Allow rate-limited resend; govern old codes explicitly. |
| Push notification declined | Reject pending step or terminate transaction. | Inform user approval was declined; let them report unrecognized prompts. |
| Excessive push/OTP requests | Throttle sends or require an alternate channel. | Prevent *MFA fatigue*, spam, and messaging cost abuse. |
| Lost MFA device | Never bypass MFA merely because user claims device loss. | Route to recovery codes or sufficiently strong recovery workflow. |
| High-risk login signal | Require step-up verification or block per policy. | Controlled explanation; do not publish detailed detection rules. |

**MFA fatigue** occurs when an attacker floods a victim's device with push prompts, hoping they tap "Approve" out of exhaustion or confusion. Failure paths must cap prompt frequency, protect harassed users, and let them report unsolicited requests. Using **number matching** or explicit intent confirmation reduces accidental approvals; for strong phishing resistance, properly deployed passkeys/WebAuthn are a compelling option.

**Expired OTPs must never be "let through" because the user almost typed them in time.** The server needs crisp validity windows, replay protection, and attempt caps. Usability is served by issuing a new challenge/code, not accepting invalid evidence.

## 6. Failure paths in passkeys/WebAuthn and certificates

### 6.1. Passkeys/WebAuthn

WebAuthn relies on an RP-issued *challenge* and cryptographic proof from the authenticator. Credential registration (`webauthn.create`) and authentication (`webauthn.get`) enforce different checks; responses are accepted only when matching **transaction, RP ID, origin, ceremony type, user presence/user verification policy**, and signature/attestation rules.

| Failure | What the server must do |
| --- | --- |
| User cancels passkey prompt or lacks suitable authenticator | Create no session; let user retry or pick another valid method. |
| Challenge wrong, expired, or spent | Reject; never reuse an old transaction to declare success. |
| Origin or RP ID hash mismatch | Reject evidence; log protocol error or attack indicator. |
| Assertion signature invalid under stored public key | Reject authentication; never treat session as authenticated. |
| Credential ID unknown to account / inactive | Reject or follow designed credential-discovery flow; never auto-link to another account. |
| Missing user verification flag when policy requires it | Do not treat as meeting required assurance. |
| Registration attestation violates device policy | Do not activate credential; explain how to enroll a supported authenticator. |

With **synced passkeys**, the signature counter may stay 0 or not increment like legacy hardware keys. Do not treat every non-incrementing counter as definitive proof of key cloning; libraries and policies must reflect authenticator behavior.

**Separate security errors from user actions:** `NotAllowedError` in the browser can result from cancellation or timeout; the server must still validate any submitted response while UX offers retry. A response with the **wrong origin** is a context violation that must never be "retried leniently" or skipped to smooth UX.

### 6.2. Certificates and mTLS

With **client certificates**, authentication can fail due to expiration, invalid CA chain, wrong key usage, failed revocation policy, or failure to prove private-key possession. Never read just the `CN` string from a certificate and treat the user as authenticated.

If certificate status checks are unavailable, **fail-open vs. fail-closed** depends on trust policy and system requirements; access requiring successful revocation verification must deny when status cannot be checked. Plan operational incident handling, certificate rotation, and valid credential replacement paths.

## 7. Failure paths in federated login (OIDC/SAML)

In **federated identity**, the application (RP/SP) trusts the IdP's authentication outcome **only after validating protocol messages as configured**. Failure paths must cover both IdP denials and malformed/tampered responses.

### 7.1. OIDC Authorization Code Flow

| Failure | Handling |
| --- | --- |
| User cancels login at IdP; IdP returns `access_denied` | Close transaction; display canceled login, allow retry. |
| `state` invalid or mismatches transaction | Reject callback; never exchange code for a session. |
| Callback belongs to different issuer/IdP than selected | Reject to prevent IdP *mix-up*. |
| Authorization code expired, spent, or PKCE verifier wrong | Issue no session; start fresh transaction after reporting error. |
| Token endpoint errors, times out, or unreachable | Never guess a valid ID token; log dependency failure, allow safe retry where appropriate. |
| ID token has bad signature, `iss`, `aud`, `exp`, or `nonce` mismatch | Reject token; never use payload claims to open a session. |
| Identity claims valid yet local account ineligible | Issue no session; enforce account/tenant policy and route provisioning separately. |

**PKCE** binds the authorization code to the initiator, while **state** binds the callback to the login state. **Nonce** (when used in OIDC) is checked against the ID token. They complement one another; none can be used to skip validating the others.

When the IdP is unreachable or signing keys (JWKS) cannot be fetched/verified reliably, the RP must never "temporarily accept the ID token" or fetch keys from arbitrary URLs inside unverified tokens. Cached trusted keys managed under rotation policy may be used within allowed limits; that is wholly different from skipping signature verification.

**Note:** ID tokens authenticate identity to the RP; access tokens authorize resource calls. Never decode an arbitrary access token and treat it as an ID token to bypass OIDC errors.

### 7.2. SAML Web Browser SSO

The SP must verify trusted signatures plus constraints such as issuer, audience, recipient/destination, time conditions, **InResponseTo** when applicable, and assertion/response replay state.

Critical failure paths:

- Expired SAML Response or Assertion, wrong audience, or delivered to an unconfigured ACS: **reject**.
- Invalid signature, signature covering a different element than the app reads, or untrusted signing certificate: **reject**. Use vetted XML Signature libraries to prevent attacks like *XML signature wrapping*.
- Already-processed assertion/response resubmitted: **reject replay**.
- In **IdP-initiated** flows, no AuthnRequest/InResponseTo may exist; the SP must apply an **explicit acceptance policy** and compensating controls rather than treating it identically to SP-initiated flows.
- IdP returns an error status or unauthenticated user: issue no session.

For both OIDC and SAML, **a valid signature is insufficient** if the proof was meant for another app, issuer, tenant, or stale transaction. Failure paths must block out-of-context evidence.

## 8. Post-login session, token, and authorization failures

Authentication security does not end when the home page renders. When an API call arrives, the server must still validate the session/token and enforce permissions:

| Scenario | Common response | Server behavior |
| --- | --- | --- |
| No valid session or token | HTTP `401 Unauthorized` for authenticated APIs. | Serve no resource; client may redirect to login. |
| Expired or revoked token/session | HTTP `401` when re-authentication is required. | Never auto-extend outside policy; handle refresh only via permitted flows. |
| Token with invalid signature, issuer, or audience | HTTP `401` or appropriate auth error. | Reject token; never decode payload unverified and trust it. |
| Authenticated yet unauthorized for resource | HTTP `403 Forbidden` is typically appropriate. | Leak no data; may return `404` if policy hides resource existence. |
| Sensitive action lacks recent authentication | Step-up challenge or API business error. | Do not execute action until sufficient assurance is proven. |
| Refresh token reuse detected post-rotation | Reject; assess token theft. | Revoke token family/associated sessions per policy; alert. |

These HTTP codes are **common conventions**, not replacements for API contracts or standard OAuth/OIDC error payloads where applicable. Never assume `403` always reveals account existence.

### Protecting session boundaries in failure paths

- **Never mint a full-privilege session before MFA completes**; keep "half-authenticated" logins in restricted server-side state.
- **Never trust a token solely because JWT syntax is valid.** Verify signature, issuer, audience, expiration, and context-relevant claims.
- **Never let an invalid bearer token trigger automatic recovery.** Token refresh must separately verify refresh tokens and prevent abuse.
- **Never let APIs bypass authorization when the authorization service fails.** Return a temporary error rather than failing open.
- **Never let a new login error wipe unrelated valid sessions** unless policy demands it; reserve broad revocation for clear risk or incidents.

For browser cookies, continue enforcing CSRF protection where needed, narrow cookie scope, configure `Secure`, `HttpOnly`, and `SameSite` per design, and support server-side revocation. A request with a bad CSRF token must **cause zero state changes**, even with a valid session cookie.

## 9. Failures in account recovery and credential changes

A **recovery flow** is an alternate authentication path: if too easy, it undermines primary login protections. Failure branches must be built in from the start:

1. **Account does not exist:** return a generic message such as "If a matching account exists, instructions have been sent" to curb email enumeration.
2. **Excessive requests:** rate-limit email/SMS sends and code attempts; avoid turning the service into a spam relay.
3. **Invalid, expired, or spent reset code:** reject and instruct starting a fresh flow; never silently extend stale tokens.
4. **Valid recovery evidence, mismatched context:** e.g., password already changed, account disabled, or token from another transaction; reject or route appropriately.
5. **Mid-flow failure while changing password or adding authenticator:** never activate unverified credentials; avoid ambiguous state where the old factor is deleted before the new one works.
6. **User lost all MFA/passkey factors:** route to strong recovery codes or controlled support verification; never skip checks just because the user claims device loss.

For example, during TOTP enrollment: **showing the QR code without the user submitting a valid code** reaches only **pending** state. The server must not mark MFA enabled yet, because there is no proof the user holds the secret in their authenticator. Conversely, if the user abandons midway, the pending record must expire and be cleaned up per policy rather than turning active.

Likewise, a **passkey registration** failing challenge or origin checks must create no binding; persisting credential ID/public key happens only after full verification of the WebAuthn registration response.

## 10. Designing responses: safe, clear, and recoverable

Failure responses serve **three distinct audiences**: users need next steps; clients need handling signals; operations teams need root causes to investigate. You should not expose detailed internal causes to everyone.

| Internal error | Suggested public message | Next action |
| --- | --- | --- |
| Invalid username or password | "Unable to sign in with these credentials." | Double-check details or use forgot password. |
| Wrong OTP | "Invalid code. Please check and try again." | Try another valid current code within attempt limits. |
| Expired OTP/challenge | "Verification session expired." | Request a fresh challenge. |
| Passkey canceled | "You canceled passkey verification." | Retry or choose another supported method. |
| Account throttled after repeated failures | "Unable to continue login attempts right now. Please try again later or contact support." | Respect cooldown or safe support channel. |
| IdP or dependency unavailable | "Sign-in service is temporarily unavailable." | Try again later or check service status. |
| OIDC callback invalid state/issuer | "Unable to complete sign-in. Please start over." | Initiate a fresh flow; log protocol error internally. |
| Session/token expired | "Your login session has expired." | Sign in again or perform valid refresh. |

**Errors do not always have to look identical everywhere.** Inside an already-established MFA transaction, telling the user "invalid code" helps them correct a typo. On a public username prompt, avoid distinguishing "no account" from "wrong password". The decision depends on **how much information is safe to disclose in the current state**.

### API response sample

~~~json
{
  "error": "authentication_failed",
  "message": "Unable to complete sign-in with the provided credentials.",
  "request_id": "req-example-123"
}
~~~

`request_id` helps support look up controlled logs, not access data. Public responses must **never** include password hashes, secrets, tokens, signing-key details, resolved usernames, risk-scoring rules, or stack traces.

To prevent double submissions when latency spikes, the UI can disable the submit button while in flight, show progress, and allow retrying after timeout. Still, **disabling buttons is only UX**: the server must enforce abuse controls and deduplicate concurrent requests.

## 11. Timeouts, retries, and partial failures

An authentication flow can fail partway through: the IdP issued an authorization code yet the RP timed out exchanging it; the server verified an OTP yet the connection dropped before responding; the session persisted yet the client missed the cookie.

Handling principles:

- **Distinguish request retries from evidence replay.** Letting users start a fresh transaction does not permit reusing spent authorization codes, OTPs, challenges, or recovery tokens.
- **Bound retries with backoff.** Avoid request storms overloading IdPs or messaging gateways; never auto-retry sensitive credential mutations without checking state.
- **Use atomic state transitions or clear commit points.** When minting sessions or binding credentials, avoid "issued but not persisted" or "reported success without committing".
- **Apply idempotency purposefully.** An idempotent response does not mean re-accepting single-use evidence. You may safely query a committed transaction's outcome without minting extra sessions/privileges.
- **Cap pending lifetimes.** Abandoned transactions must expire and never be promoted to success by an out-of-context request.
- **Set timeouts and resource caps.** Prevent hung requests, long database locks, or unbounded pending transactions per account.

**Example:** a user submits an OTP, the server verifies it and commits success, yet the network drops the response. If the user resends the same OTP, the server must not "open" a second transaction from the already-spent code. The system can safely check completion via a pre-designed status mechanism or ask the user to log in again. Crucially, **never mint duplicate sessions or privileges on retry**.

## 12. Pseudocode: centralized state-driven failure handling

The example below shows how to preserve security invariants across password + MFA authentication. This is **educational pseudocode**, not production-ready code.

~~~text
authenticate(request, context):
    tx = newLoginTransaction(context)
    try:
        if abusePolicy.denies(request, context):
            audit("login_restricted", tx.id, safeMetadata)
            return publicFailure("temporarily_restricted")

        verifier = lookupPasswordVerifier(request.identifier)
        primaryOk = verifyPasswordSafely(verifier, request.password)
        // Do not reveal difference between missing account and wrong password.
        if not primaryOk:
            updateAbuseSignals(request, context)
            tx.reject("primary_invalid")
            audit("login_failed", tx.id, safeMetadata)
            return publicFailure("authentication_failed")

        tx.markPrimaryVerified()
        if policy.requiresMfa(tx.account, context):
            tx.markAdditionalPending()
            return issueRestrictedMfaChallenge(tx)
            // Do not issue a session allowed to call protected APIs.

        return finalizeLogin(tx)
    catch TrustedDependencyUnavailable:
        tx.markUnavailable()
        audit("login_unavailable", tx.id, safeMetadata)
        return publicFailure("temporarily_unavailable")

verifyMfaAndFinish(txId, response, context):
    tx = loadPendingLoginTransaction(txId)
    require tx.belongsToContext(context)
    require tx.state == "additional_pending"
    require tx.notExpired
    require tx.attemptsRemaining

    if not verifyMfaProofAndReplayPolicy(tx, response):
        tx.recordFailedAttemptAtomically()
        audit("mfa_failed", tx.id, safeMetadata)
        return publicFailure("mfa_failed")

    return finalizeLogin(tx)

finalizeLogin(tx):
    require tx.allRequiredFactorsVerified
    require tx.account.active
    require policy.allowsLogin(tx.account, tx.authenticationContext)
    atomically:
        consumeTransactionOnce(tx)
        session = createNewSession(tx.account.id, tx.assuranceLevel)
    audit("login_succeeded", tx.id, safeMetadata)
    return protectedSessionResponse(session)
~~~

Production implementations must also handle request concurrency, cookie session/state checks, CSRF, secure transaction persistence, API error formatting, and vetted password/MFA libraries. `finalizeLogin` must never trust client-supplied "MFA verified" flags; they must originate from server-verified results. Failure counters and single-use consumption must operate consistently across instances.

### Fail-closed token validation example

~~~text
authorizeApiRequest(request):
    token = extractTokenSafely(request)
    if token == null:
        return 401

    verification = verifySignatureIssuerAudienceLifetime(token)
    if verification.invalid:
        audit("invalid_token", safeMetadata)
        return 401
    if verification.cannotBeCompletedSafely:
        audit("token_verification_unavailable", safeMetadata)
        return controlledUnavailableResponse()

    subject = verification.trustedSubject
    if not permissionPolicy.canAccess(subject, request.resource, request.action):
        audit("access_denied", safeMetadata)
        return 403

    return performAuthorizedOperation()
~~~

Separating `invalid` from `cannotBeCompletedSafely` distinguishes bad credentials from infrastructure outages. **Neither may grant access.** With JWTs, verification must use configured trusted keys/algorithms, never URLs or verification options taken from untrusted tokens.

## 13. Logging, alerting, and investigation support

Failure paths are hard to operate if every case logs only "login failed". Internally categorize analyzable events linked via controlled **request IDs/transaction IDs**.

| Internal event | Meaning | Operational response |
| --- | --- | --- |
| `primary_invalid` | Initial login evidence invalid. | Track failure patterns by account/source; do not page on single user typos. |
| `mfa_failed` | Supplemental factor failed. | Monitor attempt counts, MFA fatigue, or phishing indicators. |
| `challenge_replay` | Spent challenge, code, or transaction resubmitted. | Investigate replay, buggy retries, or concurrency issues. |
| `federation_validation_failed` | Bad issuer, audience, state, nonce, signature, or assertion constraint. | Investigate IdP/RP config, mix-up risks, or attacks. |
| `login_restricted` | Throttled by anti-abuse policy. | Measure false positives, spray campaigns, and UX impact. |
| `auth_dependency_unavailable` | Cannot verify due to broken dependency. | Page operations; never fold into "wrong password" metrics. |
| `session_invalid` | Expired, malformed, or revoked session/token. | Track anomalies and session hygiene. |

Logs need adequate context such as timestamp, transaction type, account/tenant where permitted, minimized source context, outcome, and correlation ID. **Never log passwords, OTPs, reset codes, TOTP seeds, authorization codes, bearer tokens, session cookies, private keys, or unnecessary identifying fields.** Sensitive audit events require access controls and retention policies.

Key practical metrics:

- Failure rates segmented by **bad credentials, failed MFA, protocol errors, throttling, and infra outages**.
- Detected credential stuffing/password spraying campaigns and real-account impact.
- Legitimate user login/recovery completion rates, false lockout rates, and failed OTP deliveries.
- OIDC/SAML callbacks rejected for binding or replay errors, filtering operational noise.
- Detection and recovery times for IdP/token verification outages, plus session revocation speed upon compromise.

An **increase** in failures can reflect blocking more attacks or broken UX; always interpret metrics with context rather than from a single number.

## 14. Systematic testing of failure paths

Design tests starting from **invariants**: no session before all factors pass; challenges valid only in exact context; APIs deny invalid tokens; recovery never skips verification. The table below lists valuable cases:

| Test scenario | Observable expected result |
| --- | --- |
| Nonexistent username or wrong password | No session; public response resists enumeration; internal logs classify accurately. |
| Valid password but wrong, canceled, or expired MFA | No full login session created; attempt caps enforced and transaction closed as needed. |
| Replaying spent OTP/challenge | No extra privilege granted from old evidence. |
| Two concurrent completion requests for one transaction | At most one commit succeeds per policy; no duplicate bindings or sessions. |
| WebAuthn bad challenge, origin, RP ID, signature, or missing required UV | Rejected; no session or credential binding created. |
| OIDC callback with bad state, issuer, audience, nonce, or expired code | Rejected; no session and no unverified claims used as identity. |
| Replayed, expired, or wrong-SP SAML assertion | Rejected per policy and binding checks. |
| Database/IdP/JWKS verification outage | No false "success"; temporary error returned and alert logged. |
| Expired, bad-signature, or wrong-audience JWT | API denies access; never decodes payload unverified. |
| Valid session lacking permission | Denies resource/action without leaking data. |
| Expired or twice-used reset token | Denies reset; credential unchanged. |
| Continuous brute force from multiple IPs | Anti-abuse engages without indefinitely locking out everyone behind shared networks. |

### Scenario-based reasoning

**Scenario 1 — MFA bypassed via bad state:** The app sets `logged_in=true` right after password verification, then navigates to the OTP screen. A user calls APIs directly with the issued cookie. This is a design flaw because **the pending-MFA branch was promoted into an authenticated session**. Fix session creation and assurance middleware rather than merely hiding UI buttons.

**Scenario 2 — IdP outage:** An OIDC RP receives a syntactically valid authorization code, yet the token endpoint times out. If the RP reads an email claim from the query string to "let the user in temporarily", attackers can spoof identities. Keep the transaction incomplete and return a temporary error; issue no session.

**Scenario 3 — Victim locked out via password spraying:** Attackers deliberately submit bad passwords across many accounts, triggering permanent lockouts. Rate limits and alerts must pair anti-automation with legitimate recovery options, avoiding trivial denial-of-service vectors.

**Scenario 4 — Timeout retry:** A user submits a valid recovery code, yet the network drops after the server saves the new password. The request retries with the same code. The server must not make the single-use code reusable; safely communicate outcomes or require a fresh transaction.

## 15. Self-check exercises

**Question 1.** Login verified the password, yet MFA is incomplete. Can an access token with normal logged-in privileges be issued? Explain using state and trust boundaries.

**Question 2.** Why might a validly signed OIDC ID token still have to be rejected? Name at least three checks beyond the signature.

**Question 3.** In a multi-server setup, each server counts failed logins locally. What happens when an attacker distributes requests? How should you adjust?

**Question 4.** A user reports "my OTP is correct yet the system still rejects it." Give two legitimate causes and how to handle them without weakening defenses.

**Question 5.** When an API token expires, why can't the server accept it automatically just because the user passed MFA yesterday?

**Question 6.** A user holds a valid baseline session, yet step-up to change their password fails. How should the password change and baseline session be handled?

### Answer hints

1. **No.** `PrimaryVerified` or `AdditionalPending` has not satisfied full policy; only after all factors pass may the server mint sessions/tokens with corresponding privileges.
2. Wrong `issuer`, `audience`, `nonce`, expired, wrong context, or transaction mismatch. Signature checks only part of the requirements.
3. Per-instance limits are easily bypassed; use shared/coordinated counters and track by account, source, and campaign pattern.
4. Code expired, clock skew beyond window, code already consumed, or wrong authenticator. Support clock sync, fresh codes, or secure recovery; never accept expired codes.
5. Sessions/tokens have independent lifetimes and revocation rules. Past MFA does not make an expired bearer token valid.
6. **Do not execute the password change** without completed step-up. The baseline session may remain active if still valid and uncompromised; act differently if risk policy demands revocation.

## 16. Key takeaways

**The failure path is part of the authentication protocol, not an afterthought error screen.** For every verification step—credentials, MFA, passkeys, certificates, SSO, sessions, tokens, and recovery—explicitly define rejection criteria, post-failure state, retry rules, and permissible disclosures. Critical invariants are **never grant privileges on incomplete evidence, reject replay and out-of-context proof, never skip verification during outages, and prevent anti-abuse controls from locking out legitimate users indefinitely**. Designing failure paths upfront makes systems both more secure and easier to operate and recover.
