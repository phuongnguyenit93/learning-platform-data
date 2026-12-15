# Credential stuffing defense

## 1. What is credential stuffing?

Credential stuffing is reusing identifier and password pairs leaked from another system to try logging in to a target system. Attackers exploit the habit of reusing passwords across multiple services. Thus, a login using a valid password can still be carried out by someone who does not own the account.

Three credential-testing patterns must be distinguished:

| Attack type | Data tested | High-level example |
| --- | --- | --- |
| Brute force | Many passwords against one or a few accounts | Continuously guessing passwords on an admin account |
| Password spraying | A small set of common passwords across many accounts | Trying the same guessable password across many employees |
| Credential stuffing | Identifier–password pairs from leaked sources | Reusing login pairs exposed from another service |

This distinction shapes defense: counting failures per account falls short when each account is only tried once. Definitions and scopes of these attack types are covered in the [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html).

In IAM, defense objectives have three parts: reducing the chance of accepting exposed credentials, controlling automated probing, and limiting damage if one authentication step is bypassed. This lesson focuses on interactive user login flows; workload identities require dedicated provisioning and authentication mechanisms.

## 2. Running scenario

Suppose a learning portal has student, instructor, and administrator accounts. The portal has a web app, a mobile app, and a legacy login API version. Users sign in with email, then view profiles, download materials, or perform administrative tasks.

During an abnormal spike, the system receives 60,000 login requests in 20 minutes from many network addresses. Most requests test different accounts. Some passwords match, yet the account owners did not initiate those logins.

These figures are hypothetical data for design analysis. They are neither universal detection thresholds nor benchmark results from a product.

If operations only watch wrong-password counts per account, this wave may look like isolated user typos. If they only block one IP address, traffic continues from others. The design needs visibility into both individual transactions and the shape of the entire login wave.

### 2.1. Assets to protect

In this scenario, passwords are not the only asset:

- Login sessions and refresh tokens can sustain access after the initial authentication.
- Email channels, phone numbers, and authenticators govern account recovery capability.
- Admin privileges can permit modifying other users' accounts.
- Login processing capacity must remain available for legitimate users during an attack.
- Telemetry data must aid investigation without turning into a new credential store.

Therefore, success is not measured solely by blocked request counts. Track how many risky sessions were prevented from issuing, how many legitimate users suffered friction, and whether sensitive functions remain protected.

## 3. Inventorying the full login surface

Before writing rules, list every place capable of verifying passwords or exchanging authentication evidence for a session.

For the learning portal, the inventory might look like:

| Surface | Points to inspect | Owner in example |
| --- | --- | --- |
| Web login | Pre- and post-password-check policies | IAM platform team |
| Mobile login API | Does it share the same policy and counters as web? | Mobile and IAM teams |
| Legacy login API | Are there MFA or limiter bypass paths? | Service team |
| Admin portal | Strong authentication requirements and admin sessions | IAM and operations teams |
| Account recovery | Can a weak channel substitute for strong authentication? | Accounts team |
| Enrolling or changing MFA | Does changing a factor demand adequate proof first? | IAM team |

This is an illustrative design table, not a mandatory endpoint list. For SSO-enabled systems, also map the boundary between application and identity provider: where passwords are actually checked, where application sessions are issued, and which party handles anomalous events.

A common design mistake is hardening the web UI while the mobile API calls directly into an authentication service with weaker policy. To avoid this, centralize authentication decisions in a shared component and test every entry point against the same scenarios.

## 4. Reducing reliance on reused passwords

### 4.1. MFA establishes an additional boundary

Even when a password matches, the system can still require independent evidence before completing login. OWASP treats MFA as a critical defense against password-based attacks; CAPTCHA and IP blocking should remain supplemental layers. See [OWASP Credential Stuffing Prevention guidance](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html).

In the learning portal, separate policies can apply to admins and regular users. For example, admins must meet strong authentication requirements for every admin session; a student login showing anomalous signals must pass extra verification before accessing their profile.

MFA does not mean submitting another static password. Two secrets of the same type can be leaked or reused together. Designs must also protect enrolling, replacing, and recovering factors: if someone holding a leaked password can enroll a new authenticator without other proof, that boundary is nullified.

Never flood users with MFA approval prompts triggered by uncontrolled requests. In the example design, transactions must pass traffic controls, maintain bounded pending state, and avoid endlessly regenerating notifications.

### 4.2. Passkeys change the type of evidence

WebAuthn uses public-key credentials scoped to a relying party. The server verifies cryptographic proof instead of asking the user to type a shared password. Credential scoping is specified in the [W3C WebAuthn specification](https://www.w3.org/TR/webauthn-3/).

Consequently, an email–password pair leaked at another service cannot generate valid WebAuthn proof for the learning portal. That is why the example design prioritizes migrating users toward passkeys.

However, if a “use password instead” button still issues full sessions on a password alone, that credential stuffing surface remains open. Rollouts must evaluate fallback and recovery paths while defining authenticator user-verification requirements. Never assume every passkey configuration yields the same assurance level.

### 4.3. Screening passwords upon creation or change

An early lifecycle control checks new passwords against lists of common or known-breached values. NIST describes blocklist checks during password setup or change, alongside throttling failed authentications, in [Digital Identity Guidelines — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

For the learning portal example, implementation decisions must answer:

- How are check lists updated?
- If the checking service is unreachable, how are password changes handled?
- What data leaves the system, and could it expose user secrets?
- What guidance helps users pick a password unique to this service?

Never send plaintext passwords to an external analytics service. Nor log entered passwords to “compare later”. If using a privacy-preserving lookup protocol, implement and evaluate that protocol properly.

Screening does not prove a password was never used elsewhere. In this model, it reduces part of the input risk and must operate alongside the remaining boundaries.

## 5. Separating password verification from session issuance

A key design invariant is: “password matched” does not mean “login completed”.

```mermaid
flowchart TD
    A[Login request] --> B[Validate input and processing budget]
    B --> C{Can continue?}
    C -->|No| D[Reject or ask to retry]
    C -->|Yes| E[Verify password]
    E --> F{Password matches?}
    F -->|No| G[Generic auth error and update signals]
    F -->|Yes| H[Evaluate login completion conditions]
    H --> I{Additional verification needed?}
    I -->|Yes| J[Expiring pending verification transaction]
    J --> K{Evidence valid?}
    K -->|No| L[Terminate or keep pending within limits]
    K -->|Yes| M[Issue session]
    I -->|No| M
```

The first step protects capacity and applies policy to untrusted data. Once the password matches, account context informs whether additional verification is needed.

During a pending transaction, if the browser holds a reference token, that token only permits continuing the authentication transaction. It must not grant access to profile APIs, must not be a full application session, and must expire.

A pending transaction in the example has these properties:

```text
transaction_id: server-generated random value
subject_id: account being verified
state: PENDING_ADDITIONAL_VERIFICATION
created_at: start timestamp
expires_at: expiration deadline
attempt_budget: limit on evidence checks
policy_version: applied policy version
```

Never let the client send a flag like `mfaPassed=true` to receive a session. The server must check transaction state and the corresponding evidence. Upon completion, the transaction must be consumed so it cannot be reused to mint extra sessions unintentionally.

## 6. Designing multi-dimensional limits

### 6.1. Each dimension answers a different question

In the proposed learning portal design:

| Observation dimension | Question to answer | Limitation to account for |
| --- | --- | --- |
| Account identifier | Is this account under heavy probing? | Insufficient when each account sees few tries |
| Network source | How many requests is this source sending? | Many legitimate users may share one network |
| Source and account pair | Is a specific pairing anomalous? | Misses distributed campaigns |
| Transaction or identified client | Is a flow looping or replaying challenges? | Clients can clear cookies or spoof metadata |
| Service-wide | Is processing capacity being exceeded? | Broad blocks can impact legitimate users |
| Operation type | Are login, reset, or MFA checks abused individually? | Limiting only login misses other paths |

Do not use “new IP” or “new device” to conclude account compromise. In the example, those are merely decision inputs; users replace phones, use VPNs, or switch networks legitimately.

### 6.2. Counters must match system scope

Suppose the authentication service runs on four instances. If each instance allows an independent budget without shared state, requests routed across instances receive multiples of the intended budget.

Therefore, the portal proposal uses a limiter with atomic updates for shared keys. Single-instance in-memory counters are only local protection, not an accurate service-wide limit.

With a distributed store, “check remaining budget and consume” must execute atomically via that store's mechanism. Splitting it into plain read and write calls lets concurrent requests see available budget simultaneously.

Also specify:

- Key TTLs and eviction timing.
- Bounds on keys unauthenticated requests can create.
- Behavior across regions or during state-store partitions.
- Acceptable error margins if using approximate counts.
- Read/write permissions and data retention for the limiter component.

If every random identifier creates a long-lived key, the defense itself can exhaust memory. In the example design, key count, TTLs, and input lengths are all part of the resource budget.

### 6.3. Align identifier normalization with the authentication flow

Rate-limit keys must derive from the same identifier representation the system actually uses to look up accounts. If login treats two input forms as the same account while the limiter hashes them as distinct keys, budgets split unintentionally.

Conversely, never mutate passwords by stripping whitespace or lowercasing. Identifier normalization rules do not grant license to alter secrets.

For telemetry or counters, the example may use an HMAC key derived from the canonicalized identifier instead of plaintext emails. The HMAC key needs protection and a rotation plan. This reduces direct email exposure rather than making the data truly anonymous.

### 6.4. Choose responses by severity and target

In the learning portal, three response levels can be illustrated:

1. Lightly tighten checks on a source generating high request rates.
2. Require additional verification on a transaction where the password matches under elevated risk.
3. Temporarily block clear abusive traffic while keeping support paths for legitimate users.

Locking accounts by failure counts must weigh the risk of attackers intentionally locking out users. Login responses should also avoid disclosing whether an account exists. Both concerns are detailed in the [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

In this example, never let unauthenticated requests automatically lock someone else's account permanently. If an account-restriction state exists, define its duration, exit criteria, and verification steps for restoration.

### 6.5. Never turn delays into resource exhaustion

A “wait a few seconds” design that parks a worker thread per request can bloat queues. In the example, prefer failing fast or coordinating waits via architecture-appropriate mechanisms with concurrency and time caps.

For APIs, rate-limit responses can follow clear retry conventions. However, such responses must not trigger solely for real emails, lest the limiter itself become an account enumeration signal.

## 7. Illustrative policy and processing pseudocode

The configuration below is a discussion proposal for a hypothetical system. All numbers must be replaced by measurements and operational needs of the actual system.

```yaml
illustrative_login_policy:
  source_window_seconds: 60
  source_attempt_budget: 40
  identifier_window_seconds: 900
  identifier_attempt_budget: 12
  pending_transaction_ttl_seconds: 180
  maximum_additional_verification_attempts: 5
  privileged_login:
    strong_authentication_required: true
  state_store_unavailable:
    privileged_login: reject_temporarily
    ordinary_login: bounded_local_protection_and_existing_factor
```

Budgets in the example are thresholds to start controls, not sole proof that an account is under attack. Policies must also specify retries, multi-window tracking, and per-account-type conditions.

The following pseudocode shows responsibility order and boundaries. It is not a production-ready security library.

```text
handleLogin(request):
    rejectMalformedOrOversizedInput(request)

    source = resolveSourceFromTrustedIngress(request)
    identifier = canonicalizeIdentifier(request.identifier)

    admission = admissionPolicy.consumeAttempt(
        source,
        protectedIdentifierKey(identifier),
        operation = LOGIN
    )

    if admission.mustStop:
        return publicRetryOrFailureResponse(admission)

    subject = identityDirectory.find(identifier)
    passwordMatches = verifyUsingRealOrDummyVerifier(
        subject,
        request.password
    )

    if subject is absent or passwordMatches is false:
        recordFailureWithoutSecrets(admission, subject)
        return genericAuthenticationFailure()

    eligibility = accountPolicy.checkLoginEligibility(subject)
    if eligibility.denied:
        recordInternalDenialReason(subject, eligibility)
        return genericAuthenticationFailure()

    completion = completionPolicy.evaluate(
        subject,
        source,
        admission,
        requestContext
    )

    if completion.requiresAdditionalVerification:
        transaction = createBoundedPendingTransaction(subject, completion)
        return pendingVerificationResponse(transaction)

    return issueSessionAfterCompletedAuthentication(subject, completion)
```

Points to clarify:

- Network source is resolved at trusted ingress. Never treat arbitrary client-sent headers as trusted sources.
- Non-existent accounts pass through an appropriate dummy verification path to reduce observable discrepancies. This does not guarantee strictly identical request timing.
- Admission control precedes expensive password checking. The dummy verification branch must also sit within this budget.
- Account-status checks remain active, while detailed reasons stay server-side.
- Session issuance is called only after completion policy passes.
- Pending verification transactions have a dedicated endpoint with corresponding budgets and completion rules.

Never use this example to skip other login requirements such as transport protection, cookie security, CSRF/request protection per architecture, and token lifecycle management.

## 8. Handling defensive component failures

Defenses need deterministic behavior when the counter store, risk service, or challenge service fails.

In the example, the design team settles on this table beforehand:

| Incident | Proposed behavior for learning portal | Operational signal |
| --- | --- | --- |
| Distributed rate-limit store fails | Enable bounded local limits; temporarily deny admin logins | Protection-degradation alert |
| Risk scoring service fails | Apply predefined conservative policy; never default risk to 0 | Log degraded mode and blast radius |
| Challenge service fails | Never issue sessions just because challenges cannot be verified | Dependency error alert |
| Event logging path lags | Use bounded queue; report dropped events if any | Track latency, backlog, and data loss |

These are design choices for the illustrative scenario. Other systems may pick differently per availability needs and sensitivity, provided decisions are made and tested upfront.

You cannot simultaneously claim global limits are always exact and the service runs completely normally when all state needed for limiting is lost. Accurately document remaining protection in degraded mode.

## 9. Observing without collecting credentials

Per-stage event design separates:

- Requests rejected before password checking.
- Password mismatches.
- Password matches awaiting verification.
- Additional verification failures or expirations.
- Completed logins and issued sessions.

For the learning portal, an internal event might look like:

```json
{
  "event_type": "authentication_decision",
  "correlation_id": "example-request-27",
  "account_key": "protected-identifier-key",
  "stage": "POST_PASSWORD",
  "outcome": "ADDITIONAL_VERIFICATION_REQUIRED",
  "reason_code": "UNFAMILIAR_CONTEXT_WITH_CAMPAIGN_SIGNAL",
  "policy_version": "example-policy-3",
  "occurred_at": "2026-01-01T10:00:00Z"
}
```

Values in the example are dummy data. Internal reasons must not be returned verbatim to the login UI.

Never log passwords, OTPs, recovery codes, session cookies, access tokens, or refresh tokens into events. To correlate events by session, use an investigative reference ID instead of logging bearer tokens.

Retention limits must fit defined operational needs with access control. An email HMAC can still link behavior over time; manage it as sensitive data per system design.

### 9.1. Measuring both security and user experience

An illustrative dashboard should include these metric groups:

| Category | Evaluation questions |
| --- | --- |
| Traffic | Is volume rising on web, mobile, or legacy API? From one source or many? |
| Authentication | How many transactions reach the password step vs. actually get sessions? |
| Additional verification | How do completion, expiration, and abandonment rates shift? |
| Legitimate users | Where are login complaints, recoveries, and latencies rising? |
| System capacity | Are password-verification CPU, queues, or limiter store latencies abnormal? |
| Policy effectiveness | Which rules trigger; which policy version creates the most friction? |

For example, compute:

```text
additional_verification_completion_rate
  = completed_additional_verifications / started_additional_verifications

observed_legitimate_login_impact
  = labeled_legitimate_attempts_affected / labeled_legitimate_attempts
```

Both require clear time windows and denominators. The second metric depends on labeling quality; you cannot simply label all blocked requests as attacks.

Similarly, “password right but verification failed” is an investigative signal, not automatic proof of credential stuffing. Real users lose devices or hit network glitches. Conclusions require correlating events, context, and supplemental evidence.

## 10. Responding when an attacker session may have been issued

If a risky session was already issued, tightening login rate limits will not revoke that session. In the learning portal, runbooks must pivot from login-attempt control to controlling existing access.

Illustrative procedure:

1. Identify affected accounts, transactions, and sessions via correlation IDs.
2. Restrict suspicious sessions or revoke sessions where warranted.
3. Audit changes to email, phone, MFA, recovery info, and admin roles.
4. Require verification through an appropriate trusted path before restoring full access.
5. Handle compromised credentials while inspecting refresh tokens and active sessions.
6. Notify selectively via vetted channels; preserve evidence for investigation.
7. Audit all login paths for missing policy or config drift.

Changing a password does not automatically revoke all tokens in every architecture. Runbooks must know the system's real mechanics: which tokens revoke immediately, which stay valid until expiration, and which components check revocation state.

For administrators, also review permission changes and actions taken while the suspicious session was active. Blocking future logins does not undo data or privilege mutations already committed.

## 11. Testing defenses within controlled scope

Use only test accounts, dummy credentials, and authorized environments. Never use real breached credential lists of actual people to test this design.

A test suite for the learning portal might cover:

| Scenario | Expected outcome to verify |
| --- | --- |
| One source probes many fake identifiers | Source policy and resource budgets take effect |
| Many sources probe same test account | Account counters are not split per instance |
| Many sources probe many accounts, few tries each | Campaign telemetry spots the aggregate pattern |
| Password right, pending additional step | Cannot call APIs requiring completed session |
| Two concurrent requests hit pending transaction | No session issued outside defined conditions |
| Reusing completed or expired transaction | Cannot trigger unauthorized completion |
| Sending self-claimed network source header | Cannot override trusted-ingress source resolution |
| Counter store stops responding | Behavior matches published degraded policy |
| Legitimate users behind large shared network | Impact and support path remain measurable |
| Calling legacy login API | Cannot bypass policies applied to the same account |
| Inspecting logs after all tests above | No passwords, OTPs, or tokens appear |

Distributed scenarios must span multiple instances if production runs multiple instances. Single-process tests cannot verify shared-counter consistency.

For rate limits, test concurrent requests near budget boundaries and post-window expiration behavior. For verification transactions, test expiration, attempt counts, account binding, and consumption rules.

These are test suggestions for implementers, not claims that these tests were executed on a specific system.

## 12. Misconceptions to avoid

**“If passwords are well hashed, credential stuffing cannot succeed.”** Password hashing protects stored data. Once attackers hold the real plaintext password from elsewhere, the system can verify it cleanly.

**“Long and complex passwords can be reused.”** A strong secret leaked elsewhere can still be replayed. Unpredictability and avoiding reuse solve two different risks.

**“SSO solves everything.”** SSO shifts part of the responsibility to the identity provider. Applications must still understand satisfied auth conditions, protect their own sessions, and audit lingering local login paths.

**“CAPTCHA proves the person logging in owns the account.”** An anti-automation challenge is not proof of identity ownership. In the example design, it neither replaces MFA nor satisfies auth completion conditions.

**“Longer locks are always safer.”** If unauthenticated requests can lock arbitrary accounts, policies become disruption tools. Balance anti-guessing, durations, and reliable recovery.

**“More blocked requests means better defense.”** Rising blocks might reflect heavier attacks, overly broad rules, or client changes. Evaluate risky sessions, user impact, and evidence quality together.

## 13. Applying the concepts

Return to the learning portal scenario and answer four questions:

1. If every attacking request carries a valid password, which boundaries still block session issuance?
2. If one IP hosts thousands of legitimate students, which policies curb false-positive blocks?
3. If the counter store fails, do operators know protection degraded and which login types are restricted?
4. If a session was compromised, can the system revoke actual access and audit MFA changes, or only block future logins?

A design that clearly explains these answers connects credential stuffing defense to credential lifecycle management, MFA, sessions, privileges, and auditing in IAM.
