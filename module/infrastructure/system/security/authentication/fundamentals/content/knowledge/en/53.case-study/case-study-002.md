# MFA Login — Case Study on Designing an Authentication Flow for a SaaS Platform

## Context

Sao Mai operates a multi-tenant SaaS platform for managing orders and customer data across enterprises. Users log in with email and password. Several customers require enabling multi-factor authentication (MFA) because accounts can view personal information, export data, or change payment beneficiaries. The operations team also holds administrative accounts authorized to configure tenants, manage staff, and integrate services.

The initial version of the system only verified the password and then created a session cookie. Following a credential stuffing wave, Sao Mai decided to roll out MFA. The project team had to resolve multiple questions simultaneously: which second factors are acceptable, when to require MFA, how to prevent creating a session before completing the challenge, how recovery works when a user loses their phone, and how to prove that downstream APIs actually enforce the required authentication level.

This case study describes how to analyze and design an implementable MFA login flow. Organization names, endpoints, thresholds, and sample data are fictional for learning purposes; in real-world applications, they must be calibrated to the organization's threat model, scale, policies, and compliance obligations.

## 1. Objectives and Scope

Sao Mai set the following objectives:

1. Reduce account takeover risk when passwords are leaked or reused.
2. Never issue a full session until all required factors are completed.
3. Support TOTP during a transition period and passkeys for users with compatible authenticators.
4. Require stronger authentication for administrative accounts and sensitive operations.
5. Protect authenticator enrollment, replacement, recovery, and revocation.
6. Never disclose whether an account exists through login or recovery errors.
7. Maintain audits, monitoring, runbooks, and tests proving policy enforcement.

The scope covers browser login, API sessions, MFA challenges, passkeys, recovery codes, account recovery, and session lifecycle. Service-to-service flows are mentioned where relevant, but human user MFA is not used for workloads; workloads require separate identities and credentials.

### Out of Scope

- Designing identity proofing for opening new accounts.
- Detailed definitions of every national or industry legal requirement.
- Implementing a specific IdP or WebAuthn library.
- Determining a single risk score threshold suitable for all tenants.

## 2. Principals and Assets to Protect

### Principals

| Principal | Role | Typical Permissions |
| --- | --- | --- |
| Customer user | Customer's employee | View/create orders, update data within a tenant |
| Tenant admin | Tenant administrator | Invite/remove users, manage roles, configure MFA |
| Sao Mai operator | Platform operations staff | Support and incident handling with restricted permissions |
| Identity service | Verifies credentials and issues sessions/tokens | Issues challenges, validates proofs, manages sessions |
| Risk service | Analyzes login signals | Recommends allow, step-up, or deny per policy |
| Notification service | Sends security notifications | Sends email/push after committed events |

### Assets

- Customer data, orders, and payment information.
- Password verifiers and credential metadata.
- TOTP secrets, passkey public keys/credential records, and recovery code verifiers.
- Pre-authentication state, MFA challenges, and session cookies.
- Access tokens, refresh tokens, and token families.
- Recovery email/phone and external identity links.
- Audit logs, risk signals, policy configurations, and signing keys.

### Impact Level

Customer user accounts can access data within one tenant. Tenant admins can modify permissions for many users. Sao Mai operators can impact multiple tenants and therefore require dedicated privileged controls, phishing-resistant MFA, and approval workflows. The same session and recovery level must not be applied uniformly to every group.

## 3. Threat Model

The project team identified the primary threats:

| Threat | Scenario | Primary Controls |
| --- | --- | --- |
| Credential stuffing | Attackers try passwords from other breaches | MFA, breached-password defense, rate limits, bot detection |
| Password phishing | Users enter passwords on a fake page | Passkey/WebAuthn, domain education, risk controls |
| OTP phishing/relay | Attackers capture TOTP and relay it while valid | Prefer passkeys, challenge binding, rate limits, short window |
| MFA fatigue | Attackers spam pushes hoping a user clicks approve | Avoid simple push approval as primary; number matching and challenge limits |
| Session theft | Malware steals cookies after login | Secure/HttpOnly/SameSite, appropriate short lifetime, revocation, device/risk monitoring |
| Replay | A used challenge or OTP is resubmitted | One-time consumption, nonce, atomic state transition |
| Recovery abuse | Attackers compromise email or trick support to reset MFA | Recovery proofing, holds, notifications, dual control |
| Account enumeration | Different errors reveal whether an email has an account | Response parity, timing controls, generic public errors |
| Privilege escalation | Regular users assert roles/tenants or use weak sessions for admin APIs | Server-side authorization, step-up, tenant binding |
| Dependency outage | IdP/MFA provider timeout causes system to skip MFA | Fail closed or retryable state, never fail-open |

### Trust Boundaries

~~~mermaid
flowchart TD
    B[Browser / user device] -->|TLS| G[Web gateway]
    G --> I[Identity service]
    I --> P[Password verifier]
    I --> M[MFA verifier]
    I --> R[Risk policy]
    I --> S[(Session store)]
    I --> A[Audit event pipeline]
    B -->|Authenticated cookie| G
    G --> API[Application APIs]
    API --> Z[Authorization policy]
    Z --> D[(Tenant data)]
    A --> MON[Monitoring / incident response]
    I --> N[Notification outbox]
    N --> NS[Email / push provider]
~~~

The browser, email inbox, and user network are not considered trusted environments. The gateway must strip any identity headers self-asserted by clients. APIs must verify sessions/tokens and enforce authorization; never assume a request that passed through the gateway is inherently valid.

## 4. Authentication Requirements by User Group and Action

Sao Mai defined a sample policy:

| Group/Action | Requirement |
| --- | --- |
| Customer user login | Password + one enrolled MFA factor, or a passkey meeting an accepted profile |
| Tenant admin login | Mandatory MFA; prefer phishing-resistant passkeys/security keys |
| Sao Mai operator | Phishing-resistant MFA, separate privileged account, and privileged access workflow |
| Normal data viewing | Valid session and tenant/role authorization |
| Bulk data export | Step-up close to the operation, risk check, and audit |
| Add/remove authenticator | Sufficiently strong re-authentication, notification, and audit |
| Change recovery email/phone | Step-up, risk check, and notification to old/new channels |
| Create API key or OAuth client | Step-up; limit scope and display secret once per policy |
| Service-to-service call | Workload identity/mTLS or token federation; no interactive MFA |

This policy represents fictional product decisions. If an organization has specific assurance requirements from standards or contracts, the policy must map to the exact applicable profile and version.

## 5. Selecting MFA Methods

Sao Mai supports two tracks:

### TOTP During Transition

TOTP has the advantage of broad compatibility with authenticator apps and requires no push provider. However, TOTP codes can be phished or relayed. Therefore, Sao Mai uses TOTP as an accepted MFA method for appropriate groups, without classifying it as phishing-resistant.

Requirements:

- TOTP secrets are randomly generated, encrypted at rest, and displayed only once during enrollment.
- Enrollment becomes active only after the user verifies a valid code.
- Challenges are bound to principal, purpose, pre-auth session, and expiry.
- An accepted time-step cannot be reused for the same factor.
- Rate limits per account, source, and challenge.
- Never write seeds or OTPs to logs, traces, or support tickets.

### Passkey/WebAuthn

Passkeys are recommended for users with compatible devices and required for certain privileged groups per policy. WebAuthn binds proofs to the RP ID/origin and challenge, providing stronger phishing resistance than OTPs when properly implemented.

Requirements:

- Server generates random, short-lived, one-time challenges.
- Validate origin, RP ID hash, challenge, credential ID, signature, and user verification per policy.
- Credentials must be bound to the correct principal.
- Enrollment/replacement requires sufficiently strong re-authentication.
- Private keys are never sent to the server; the server stores public keys and required metadata.
- Server-side revocation applies to credential records and associated sessions.

### Push MFA Not Default

Sao Mai did not choose one-tap push approval as a primary method due to MFA fatigue risks. If added in the future, it must include number matching, clear context display, challenge limits, and telemetry detecting approvals following deny/timeout sequences.

## 6. Login Flow State Machine

The login flow is modeled as a state machine to prevent premature session issuance:

~~~mermaid
stateDiagram-v2
    [*] --> ANONYMOUS
    ANONYMOUS --> PASSWORD_VERIFIED: valid password
    ANONYMOUS --> PASSKEY_VERIFIED: valid passkey assertion
    ANONYMOUS --> DENIED: wrong password / ineligible account
    PASSWORD_VERIFIED --> MFA_PENDING: policy requires MFA
    MFA_PENDING --> AUTHENTICATED: valid MFA proof and atomic consume
    PASSKEY_VERIFIED --> AUTHENTICATED: passkey policy and assurance met
    MFA_PENDING --> DENIED: wrong proof / expired / replay / revoked
    MFA_PENDING --> EXPIRED: challenge expired
    AUTHENTICATED --> SESSION_ACTIVE: session commit succeeded
    SESSION_ACTIVE --> REVOKED: logout / incident / policy revoke
    SESSION_ACTIVE --> EXPIRED: idle or absolute lifetime
    DENIED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    SESSION_ACTIVE --> [*]
~~~

Key point: `PASSWORD_VERIFIED` is not yet a fully authenticated session if policy requires MFA. A restricted pre-authentication state can be created to continue the challenge, but that state must not access data APIs.

### Invariants

1. No full session before all required factors are verified.
2. MFA challenges are bound to the exact principal and pre-authentication flow.
3. Challenges are consumed only once.
4. Sessions are created only after policy decisions and state transitions commit successfully.
5. Retries do not create multiple sessions or unnecessary notifications.
6. User/tenant/role come from server-side identity context, never from self-asserted form fields.

## 7. Detailed Password + TOTP Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant G as Gateway
    participant I as Identity Service
    participant M as MFA Verifier
    participant S as Session Store
    U->>B: Enter email and password
    B->>G: POST /login over TLS
    G->>I: Validate request and rate limits
    I->>I: Check password verifier and account state
    I-->>B: Pre-auth challenge (not full session)
    U->>B: Enter TOTP code
    B->>G: POST /mfa/verify
    G->>I: Challenge + proof
    I->>M: Verify TOTP, time-step, and one-time state
    M-->>I: Valid proof
    I->>I: Evaluate risk and authentication policy
    I->>S: Commit authenticated session
    S-->>I: Session reference
    I-->>B: Set-Cookie secure session
    B-->>U: Login succeeded
~~~

### Step 1: Receive Login Credentials

The browser sends email/password over TLS. The gateway enforces request size limits, rate limits, and strips self-asserted client identity headers. Do not log the request body in access logs.

### Step 2: Verify Password

The Identity Service normalizes the identifier per policy, looks up the principal, and verifies the password using the current KDF. If the principal does not exist, an equivalent dummy verifier may be executed to reduce timing enumeration. Public responses for non-existent principals and wrong passwords must be equivalent.

### Step 3: Evaluate Policy

If the principal is valid, the service reads account/tenant/role policies. Policy determines whether MFA is required, which factors are accepted, and whether risk requires step-up or denial. Never trust a client-selected factor if that factor is not enrolled for the principal.

### Step 4: Create Pre-Authentication Challenge

A challenge contains:

- Random/opaque challenge ID.
- Principal reference.
- Pre-auth session reference.
- Purpose of completing login MFA.
- Permitted factor reference.
- Creation time and expiry.
- Pending/consumed/revoked status.
- Nonce or operation reference for replay/idempotency protection.

The pre-auth state has strictly limited permissions: viewing/completing the challenge only—no reading tenant data, creating API keys, changing emails, or accessing authenticated features.

### Step 5: Verify TOTP

The verifier retrieves the secret from protected storage, computes time-steps within the allowed clock skew window, and performs a constant-time comparison. Upon a valid code, the transaction must atomically consume the challenge and record the accepted time-step to prevent reuse of the same code. If two concurrent requests submit the same code, at most one is allowed to succeed.

### Step 6: Create Session

After a valid factor, the service re-checks account status, challenge state, and policy version prior to commit. A new random session ID is generated; pre-auth state must not simply be elevated while retaining the same session identifier if architecture requires rotation. Cookies are set with `Secure`, `HttpOnly`, and appropriate `SameSite`; authentication responses use `Cache-Control: no-store`.

## 8. Passkey Login Flow

A passkey can serve as a passwordless login method or a strong authentication method accepted by policy. When a passkey satisfies user verification and the required assurance profile, do not append a password solely to label the flow as MFA.

### Conceptual Flow

1. Browser asks server to initiate WebAuthn authentication.
2. Server generates a random challenge, storing it with expiry, RP ID, and purpose.
3. Browser invokes the authenticator; user confirms via PIN/biometric/device gesture.
4. Authenticator signs the assertion with the credential's private key.
5. Server verifies origin, RP ID hash, challenge, credential ID, signature, user presence/verification, and credential status.
6. Server evaluates risk, assurance, and policy.
7. Server creates a new session and audits the outcome.

### Failures That Must Be Rejected

- Incorrect, expired, or already-used challenge.
- Incorrect origin or RP ID.
- Credential does not belong to the principal or is revoked.
- Invalid signature.
- User verification required by policy but absent in the assertion.
- Credential enrolled from a flow lacking sufficient re-authentication.

Do not automatically treat a non-incrementing authenticator counter as compromise in every case; synced passkeys have different semantics. Evaluate according to the WebAuthn implementation and chosen policy.

## 9. Session and Post-Login Assurance Level

After MFA completes, the session stores minimal context:

- Principal reference and verified tenant context.
- Authentication time.
- Authenticator class/factor method.
- Assurance/policy version.
- Session `created-at`, idle expiry, and absolute expiry.
- Session/device reference and revocation state.
- Risk decision reference if needed.

Never store OTPs, TOTP seeds, passwords, or raw authenticator proofs in the session. APIs validate the session and still enforce resource/action authorization.

### Session Freshness

Sao Mai requires step-up when:

- A user exports large amounts of data.
- A tenant admin adds/removes users or changes roles.
- A user changes email, phone, password, or authenticators.
- A user adds a beneficiary or performs sensitive financial operations.

The freshness window must be defined per action. A recently completed MFA does not grant unlimited step-up permission for every operation.

### Cookies and CSRF

- Cookies have `Secure` and `HttpOnly`.
- `SameSite` is selected according to cross-site/SSO architecture.
- Cookie-authenticated mutations require CSRF protection and appropriate origin checks.
- Session IDs are rotated after authentication/privilege elevation.
- Logout/revocation must be enforced in the session store and relevant validators.
- Never place tokens/session secrets in URLs or analytics.

## 10. Recovery When a User Loses Their Phone

MFA is only secure if recovery does not become a weaker bypass. Sao Mai designs recovery by risk level:

### Case A: Another Trusted Authenticator Remains

The user logs in with the remaining passkey/security key, performs step-up, removes the lost authenticator, and enrolls a new method. The system sends a notification to verified contacts, revokes sessions of the lost device, and writes an audit record.

### Case B: Recovery Codes Remain

Recovery codes are stored as appropriate verifiers/hashes, displayed only when generating the code set, and each code is single-use. When using a code:

1. Verify principal, purpose, expiry, and code status.
2. Atomically consume the code.
3. Create a recovery-limited session or challenge.
4. Require setting up a new authenticator.
5. Revoke the old code set and issue a new set upon completion.
6. Send notifications and apply holds/risk checks for sensitive actions.

### Case C: All Authenticators Lost

Requires identity proofing or support-assisted recovery under a controlled workflow. Support agents must never rely solely on easily found public information or security questions. Admin/operator accounts require dual control, approval, and auditing. If the primary email is suspected compromised, that email must not be used as the sole independent proof.

### Recovery State

A recovery session is only permitted to complete recovery. It must not read tenant data or create API credentials before policy allows. After recovery, revoke old sessions/refresh families and require re-authentication.

## 11. Error Handling and Account Enumeration

Login and recovery must not disclose whether a principal exists. For example, wrong password and unregistered email return the same public response:

~~~text
Unable to complete login with the provided information.
Please verify your details or use an official recovery method.
~~~

Principles:

- Equivalent public status/body/response shape for cases that must stay confidential.
- Run a dummy KDF when the principal does not exist to reduce timing signals.
- Multi-dimensional rate limiting; never permanently lock accounts based solely on unauthenticated requests.
- Never return MFA factor lists, full email/phone, or account status.
- Internal audits still distinguish principal-not-found, password mismatch, MFA invalid, and policy denial.
- Never log passwords, OTPs, cookies, recovery codes, or tokens.
- Use opaque correlation IDs for authorized support investigations.

## 12. Rate Limiting and MFA Abuse Defense

Sao Mai enforces rate limits by account reference, source/network, tenant, device/session, and challenge. Production thresholds must be tuned to traffic and risk; never hard-code a single value across all tenants.

### Password Guessing

- Throttle by account and source.
- Detect password spraying across multiple accounts.
- Check breached-password and credential stuffing signals.
- Avoid account lockouts easily abused by attackers to lock out victims.

### OTP Guessing

- Limit attempts per challenge/factor/account.
- Challenges expire and cannot be consumed repeatedly.
- Generic messages when proofs are invalid/expired.
- Monitor failure rates and source patterns.

### Push Fatigue

If push is implemented:

- Number matching or context confirmation.
- Challenge limits and cooldowns.
- Prevent approvals from a challenge that does not match the login attempt.
- Alert on sequences of consecutive denies/timeouts followed by an approval.

## 13. Auditing and Monitoring

Sao Mai logs these events:

- `LOGIN_ATTEMPT` and `LOGIN_DENIED`.
- `PASSWORD_VERIFIED`.
- `MFA_CHALLENGE_CREATED`, `MFA_CHALLENGE_FAILED`, and `MFA_CHALLENGE_CONSUMED`.
- `PASSKEY_ASSERTION_ACCEPTED`/`DENIED`.
- `SESSION_CREATED`, `SESSION_ROTATED`, `SESSION_REVOKED`, and `SESSION_EXPIRED`.
- `AUTHENTICATOR_ENROLLED`, `AUTHENTICATOR_REMOVED`, and `RECOVERY_COMPLETED`.
- `STEP_UP_REQUIRED`/`COMPLETED`/`DENIED`.

Events include event ID, timestamp, principal reference, tenant reference, factor type, result, reason category, correlation ID, and policy version. Never log passwords, OTPs, TOTP seeds, private keys, bearer tokens, or cookies.

### Detection

- Rising password failures across multiple accounts: password spraying/credential stuffing.
- Multiple rejected MFA challenges followed by an approval: suspected MFA fatigue.
- MFA/passkey added immediately after recovery or high-risk login: suspected account takeover.
- Old refresh token reused: token family reuse detection.
- New session from an unusual context followed by recovery changes: correlate into a single alert.

Alerts need severity, confidence, evidence references, and a runbook. A single anomalous event does not automatically prove compromise; context and false positives must be evaluated.

## 14. Pseudocode: Completing MFA and Creating a Secure Session

Conceptual example for TOTP. This is not a production API or library:

~~~ts
async function completeLoginMfa(preAuthRef, challengeRef, submittedCode) {
  const preAuth = await preAuthStore.get(preAuthRef);
  if (!preAuth || preAuth.state !== "MFA_PENDING") {
    return deny("AUTHENTICATION_FAILED");
  }

  const challenge = await challengeStore.get(challengeRef);
  if (!challenge ||
      challenge.principalRef !== preAuth.principalRef ||
      challenge.preAuthRef !== preAuth.ref ||
      challenge.purpose !== "LOGIN_MFA" ||
      challenge.expiresAt <= clock.now()) {
    return deny("MFA_VERIFICATION_FAILED");
  }

  const factor = await factorStore.getActiveTotp(challenge.factorRef);
  if (!factor) return deny("MFA_VERIFICATION_FAILED");

  const proof = await totpVerifier.verifyWithoutLogging(
    submittedCode,
    factor.secretRef,
    challenge.allowedTimeWindow
  );
  if (!proof.valid) return deny("MFA_VERIFICATION_FAILED");

  const committed = await transaction.atomicConsumeMfaAndCreateSession({
    challengeRef: challenge.ref,
    factorRef: factor.ref,
    acceptedTimeStep: proof.timeStep,
    preAuthRef: preAuth.ref,
    principalRef: preAuth.principalRef,
    policyVersion: preAuth.policyVersion
  });

  if (!committed) return deny("MFA_VERIFICATION_FAILED");

  return issueSecureSession(committed.sessionRef);
}
~~~

Points to maintain in implementation:

- Never trust client-asserted principals, factors, or purposes.
- Secrets are fetched from protected storage by reference; never emitted to logs.
- Challenges and time-steps are consumed atomically.
- Re-verify account/policy state at transaction commit.
- Never issue a session cookie before commit succeeds.
- Handle retries idempotently without creating multiple sessions.
- Public errors must not reveal account existence or factor inventory.

## 15. Test Plan and Acceptance Evidence

| Test Case | Expected Result | Evidence |
| --- | --- | --- |
| Wrong password | No full session | Response, session-store snapshot, audit |
| Non-existent principal | Public response equivalent to wrong password | Contract tests and timing distribution |
| Correct password, MFA incomplete | Only restricted pre-auth state exists | Protected APIs reject request |
| Wrong/expired TOTP | Rejected | Challenge state does not transition to consumed-success |
| TOTP replay | Second attempt rejected | Atomic consume/audit |
| Two concurrent requests with same OTP | At most one succeeds | Concurrency test |
| Challenge belonging to another user | Rejected | Negative integration test |
| Wrong passkey origin/RP ID | Rejected | WebAuthn validation test |
| Revoked passkey credential | Rejected | Credential registry + validator evidence |
| Already-used recovery code | Rejected | One-time state test |
| Recovery lacking strong proof | No full session issued | Recovery workflow test |
| IdP/MFA provider timeout | No fail-open | Fault-injection results |
| Session store commit failure | No authenticated success returned | Transaction/compensation test |
| Session cookie | Secure, HttpOnly, SameSite match policy | Browser integration/config test |
| Invalid CSRF/origin | Mutation rejected | API integration test |
| Account enumeration | No principal/factor state leaked | Response parity and timing test |
| Reused refresh token | Family policy triggered | Token family event and revocation evidence |
| Expired step-up freshness | Re-authentication required | Policy test |
| Tenant mismatch | No access to other tenant's data | Authorization negative test |
| Audit logging | Events recorded without secrets | Secret marker scan |

### Release Gate

Do not enable MFA broadly if:

- Any path creates a full session before required factors complete.
- Challenges or recovery codes can be replayed.
- Enrollment/recovery is weaker than login without an approved exception.
- APIs bypass session assurance or tenant authorization.
- Dependency outages cause MFA to be skipped.
- Old sessions/tokens are not revoked within the committed SLA.
- Logs or alerts contain OTPs, tokens, cookies, or secrets.

## 16. Phased Rollout Plan

### Phase 1: Preparation

- Inventory accounts, roles, sessions, and recovery methods.
- Identify tenants and user groups requiring distinct policies.
- Verify verified email/phone records and notification quality.
- Standardize events, audits, rate limits, and error responses.
- Finalize support/recovery runbooks before enforcing MFA.

### Phase 2: Pilot

- Enable MFA for employees and volunteer tenant groups.
- Support TOTP and passkeys per policy.
- Monitor enrollment completion, login failures, recovery volume, and support tickets.
- Run negative, concurrency, outage, and revocation propagation tests.
- Gather accessibility and device feedback.

### Phase 3: Rollout

- Enforce MFA by tenant/role/risk tier.
- Send enrollment reminders before deadlines and provide recovery instructions.
- Enforce earlier for admins than regular users.
- Maintain an exception register with owner, expiry, and compensating controls.
- Monitor bypasses/fallbacks and alert on policy modifications.

### Phase 4: Optimization

- Increase adoption of passkeys/phishing-resistant authenticators.
- Phase down weaker fallbacks according to plan.
- Review session lifetimes and step-up freshness.
- Conduct periodic recovery exercises and revocation drills.
- Update policies against new threat models, incidents, and standards.

## 17. Fictional Incident: Attacker Knows Password Without Completing MFA

A credential stuffing campaign leaves multiple accounts with valid password hits. The attacker attempts to proceed using TOTP phishing. Several users reject the challenge, while one user inadvertently enters an OTP on a fake page.

### Detection

- Login events show `password verified` from unusual sources.
- MFA challenge failures spike.
- One challenge is consumed successfully after multiple attempts.
- A new session is created and an export API is invoked.

### Response

1. Correlate password, MFA, session, and API events by principal/session reference.
2. Revoke sessions and refresh families showing signs of compromise.
3. Require the user to recover via an independent verified method.
4. Check whether authenticators/recovery methods were added or altered.
5. Assess exported data and notify according to incident policy.
6. Tighten rate limits/risk controls for the campaign while avoiding arbitrary tenant-wide lockouts.
7. Evaluate migrating high-risk accounts to phishing-resistant passkeys/security keys.
8. Preserve audit evidence and verify old credentials are rejected.

### Lessons Learned

MFA reduces the impact of password compromise but does not eliminate phishing, session theft, or recovery abuse. When an OTP is relayed, the post-MFA session may already be in the attacker's hands. Hence phishing-resistant authenticators, session monitoring, transaction step-up, and secure recovery are essential.

## 18. Self-Check Exercise

You are an IAM engineer at Sao Mai. Design and evaluate an MFA flow for three groups: customer users, tenant admins, and platform operators.

1. Identify the assets and threat model for each group.
2. Choose allowed passwords, TOTP, passkeys/security keys, and fallbacks.
3. Draw the state machine from anonymous to authenticated session.
4. Define pre-auth challenge data and atomic consume conditions.
5. Design recovery when one or all authenticators are lost.
6. Define step-up for exports, changing recovery channels, and privileged operations.
7. Write tests proving no full session exists before MFA.
8. Design alerts for password spraying, MFA fatigue, and refresh token reuse.
9. Propose a pilot rollout and metrics to measure adoption/abuse.

**Evaluation hints:** A good solution differentiates policies by risk, distinguishes TOTP from phishing-resistant MFA, keeps pre-auth sessions restricted, defends against replay/concurrency, ensures recovery is no weaker than login, and includes test evidence at the API/resource server layer.

---

**Key Takeaway:** MFA only protects effectively when the entire flow is properly designed. Verify the password first, create a restricted pre-auth state, consume challenges once, and only issue a full session after policy and all required factors succeed. TOTP increases protection but remains susceptible to phishing/relay; passkeys/WebAuthn provide stronger origin binding when correctly implemented. Enrollment, recovery, sessions, step-up, revocation, auditing, and authorization must uphold the same trust model. A screen prompting for an OTP code alone does not prove a system has strong authentication.
