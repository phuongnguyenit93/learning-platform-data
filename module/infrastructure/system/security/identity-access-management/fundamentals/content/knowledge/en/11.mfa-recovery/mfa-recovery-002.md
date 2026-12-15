# MFA challenge

An **MFA challenge** is a step that requests and verifies authentication evidence in a pending transaction to satisfy a multi-factor policy. For example, after a valid password, the system prompts the user to provide a code from an authenticator app or use a registered security key before issuing a full login session.

A challenge is not just a code-entry screen. The server must know who is authenticating, which session the request belongs to, what purpose it serves, which methods are allowed, and whether the evidence is still valid. A valid code used for the wrong transaction must not be considered successful.

In IAM, an MFA result adds confidence to identity authentication. Permission to perform an action still needs to be checked by roles, attributes, or applicable authorization policies. Completing MFA does not automatically grant administrative privileges or bypass account restrictions.

After this lesson, learners will be able to describe the challenge lifecycle, distinguish evidence types, design binding and replay protection, and recognize the limits of recovery or SSO flows.

## 1. Two distinct meanings of the word challenge

In IAM applications, this term can refer to two different objects:

| Meaning | Content | Example |
|---|---|---|
| Pending authentication transaction | Server-managed state tracking a verification attempt | Requesting MFA after a password step |
| Cryptographic challenge | Fresh data used by a protocol to generate a cryptographic response | Random bytes in a WebAuthn request |

Both objects may appear at the same time, but they are not the same thing. An application can manage a `challengeId` for the transaction and add a `protocolChallenge` as WebAuthn input.

TOTP is an important example: the code is generated from a shared secret and a time step, not by signing the `challengeId` the server just issued. The application can still create a pending MFA transaction awaiting TOTP entry, but must not assume the TOTP code is cryptographically bound to that transaction.

MFA is also not simply asking twice. Two passwords or a password plus a security question are still knowledge-based evidence. It is necessary to identify the factors used and the assurance level achieved by the whole process. NIST distinguishes single-factor authenticators, multi-factor authenticators, and raising authentication assurance within a session. [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)

## 2. When is a challenge required?

An IAM policy may require MFA in scenarios such as:

- Establishing a login session for an account that requires MFA.
- Signing into a privileged account or from a high-risk context.
- Performing a sensitive action when the current session lacks sufficiently strong or recent evidence.
- Changing authentication methods, updating recovery details, or managing security keys.

Requesting additional evidence within an active session is often called **step-up authentication**. For example, a user may view their profile with an existing session, but must re-authenticate before changing an MFA method.

Not every action should constantly trigger a new challenge. Frequency and freshness should be based on purpose, risk level, and session policy. Excessive prompting can train users to approve out of habit and degrade usability.

The server decides the policy. A `requireMfa: false` or `isTrustedDevice: true` field sent by the browser must not automatically disable the requirement. If a remember-device mechanism exists, that evidence must be verified and have its own lifecycle.

An authentication challenge uses a **registered and currently valid** method. Registering a new device is a different flow: sufficient authority must be proven before treating that device as a factor of the account. Do not let someone who just obtained a password add their own device and then use that very device to satisfy the MFA requirement protecting login.

## 3. Login flow and pre-authentication context

A flow using a password first followed by an additional factor can proceed as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant A as IAM Service
    participant V as Method Verifier
    participant D as State Store
    U->>A: Submit initial credentials
    A->>A: Verify first step and evaluate policy
    A->>D: Create restricted context and PENDING challenge
    A-->>U: MFA completion required
    U->>A: Submit response to challenge
    A->>V: Verify evidence per method
    V-->>A: Result and evidence identifier
    A->>D: Recheck, replay protection, and atomic consumption
    D-->>A: Accepted exactly once
    A-->>U: Issue or finalize policy-compliant session
```

While waiting for MFA, the user may hold a **pre-authentication** cookie or token to continue the transaction. This context should permit only actions needed for the pending process, such as checking status and submitting MFA evidence.

Do not issue an access token with normal access rights and rely on the UI to hide other screens. APIs must check the state and authentication level of the access credential.

Upon completing login, handle the session under anti-session-fixation design: create or rotate the session identifier appropriately, ensuring an attacker-controlled pre-authentication identifier never becomes a reusable full session.

For step-up, the existing session may continue performing actions already permitted at its level while sensitive actions remain gated. Avoid using a global account-wide flag that simultaneously elevates all other sessions.

## 4. Data to bind into the transaction

An illustrative record may contain:

```text
challengeId
subjectId
tenantId
boundContextId
purpose
allowedAuthenticators or allowedMethods
protocolChallenge if required by protocol
resourceBinding if binding to a specific action is needed
securityEpoch
policyVersion
createdAt
expiresAt
attemptCount
status
rowVersion
```

This is an application model to explain responsibilities, not a mandatory standard schema of any protocol.

| Component | What it helps prevent |
|---|---|
| Subject and tenant | Moving a challenge from one account or organization to another |
| Session or pre-auth context | Attaching the outcome to a session that does not own the transaction |
| Purpose | Using login evidence to change MFA or approve an out-of-scope action |
| Allowed methods | Downgrading to a weaker method |
| Expiration and status | Using an expired, cancelled, or already consumed transaction |
| Security state generation | Continuing to use a challenge after credential changes or related revocations |
| Resource or action | Carrying confirmation of one operation over to another |

`challengeId` should be unpredictable and should not contain directly readable personal data. However, unpredictability does not replace ownership checks. Knowing a challenge ID is not enough to verify or obtain that account's session.

`securityEpoch` in the example is an application-managed number incremented when older evidence needs invalidation. It is not a built-in standard claim across all systems. Every component accepting a challenge must actually check this number if the design relies on it.

If a challenge protects a business transaction, the exact approved content must be defined. After changing the recipient or amount, evidence bound to the old transaction does not automatically apply to the new content. Server-side binding is necessary; whether the protocol displays and binds content for the user depends on the transaction authorization design.

## 5. Challenge lifecycle and single-use semantics

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PENDING: Invalid evidence, attempts remaining
    PENDING --> CONSUMED: Valid evidence and outcome finalized
    PENDING --> EXPIRED: Past expiration
    PENDING --> LOCKED: Challenge attempt limit exhausted
    PENDING --> CANCELLED: Cancelled or underlying state invalidated
    CONSUMED --> [*]
    EXPIRED --> [*]
    LOCKED --> [*]
    CANCELLED --> [*]
```

`CONSUMED` means the transaction has been used to produce an outcome within its exact scope. The system must not continue accepting new evidence for the same record as if it were still pending.

A separate stored `VERIFIED` state is not strictly required. If present, ensure the intermediate state does not allow multiple requests to convert it into multiple session issuance outcomes. A design can verify, consume, and record the outcome within the same transaction rather than leaving uncoordinated separate steps.

Expired challenges must be rejected during request processing even if the cleanup job has not yet run. Expiration is enforced logically regardless of whether the database row has been deleted.

The `LOCKED` state in the diagram refers only to the challenge. Do not automatically infer that the entire account must be locked indefinitely. Combine per-account and per-method limits to prevent code guessing while avoiding easy denial of access by outsiders.

## 6. TOTP: time-based codes and two layers of replay protection

TOTP derives codes from a shared secret and a time value divided into steps. Within one time step, the user may see the same code multiple times.

RFC 6238 requires not re-accepting an OTP after it has been successfully verified within its validity window. The fact that a code remains visible on screen does not make it reusable. [RFC 6238, Section 5.2](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2)

Therefore, distinguish:

1. **Transaction replay protection:** one `challengeId` can only be completed under single-use rules.
2. **Evidence replay protection:** an already accepted OTP cannot be reused through another challenge while still within its validity window.

Merely marking the old challenge as used is insufficient if an attacker can create a new challenge and replay the just-accepted TOTP code. The verifier must coordinate usage state at the authenticator scope, such as tracking the accepted time step in the implementation design.

Accepting a time-drift window also involves trade-offs. A wider window increases the number of acceptable codes and the time a stolen code remains useful. Bound the window appropriately and synchronize server clocks; do not widen the window indefinitely to mask every clock error.

A short code has a finite guessing space. For example, a six-digit code has one million values before considering the window and specific rules. Fast expiration does not replace attempt limits, especially when an attacker can send parallel requests or create new challenges.

TOTP uses a secret that the verifier must protect to compute or check codes. Do not treat the seed like a password that can be stored as a one-way hash and still compute codes normally. Seed read permissions, encryption at rest, and key management are part of authenticator design.

TOTP also does not inherently prevent real-time phishing. A fake site can capture the code and relay it immediately to the real service while the code is still valid. Binding the challenge to a server-side session helps coordinate the transaction, but does not turn TOTP into an origin-bound mechanism like WebAuthn.

## 7. WebAuthn: verify the full protocol, not just an ID

With WebAuthn, the server generates a fresh challenge and verifies the assertion using the registered public key. Checks include the expected challenge, origin, RP ID, signature, matching credential, and user presence or user verification requirements. Use a library that implements the full procedure. [WebAuthn — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)

Receiving a `credentialId` or a `success: true` field from the browser does not prove the user authenticated. The server must verify the protocol response and bind the credential to the right transaction subject.

Do not equate user presence with user verification. Touching a key and the authenticator verifying the user have different meanings; policy must verify the appropriate result.

The label "passkey" is also insufficient to automatically assign a single assurance level to every use. Evaluate the method, user verification requirements, and actual deployment context.

## 8. Push, out-of-band codes, and downgrade risks

### Push approval

With push, the user receives a prompt on a registered device. The acceptance response must come from a channel or provider verified by the server and must map back to the exact transaction.

Do not accept an `approved: true` body from the browser and issue a session. When using provider callbacks, verify origin, integrity, and transaction identifier per supported integration mechanisms. Late callbacks arriving after the challenge is cancelled or expired must still be rejected.

Sending repeated prompts can cause users to approve just to make them stop. OWASP describes this MFA fatigue pattern and recommends push rate limits, anomaly monitoring, and mechanisms like number matching to reduce blind approvals. Number matching does not on its own replace a phishing-resistant method. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#mfa-fatigue-push-notification-bombing)

### Out-of-band codes

Server-generated codes sent over a channel have their own requirements for generation, storage, expiration, and attempt limits. Verification data must be bound to the transaction and a properly established receiving channel.

Do not let a client change the receiving phone number during a login request and treat a code sent to the new number as the account owner's registered factor. SMS also carries number hijacking or SIM-swapping risks; method selection must match the required assurance level.

A code sent by email does not automatically prove an independent factor in every situation. Examine how the email itself is protected and which policy permits its use. Do not label every confirmation-code step as equivalent-strength MFA.

### Method downgrade

If an account requires a strong method, choosing "try another way" must not silently open a weaker path disallowed by policy. Alternative methods must be determined by the server from enrollments, policy, and verified context.

## 9. Illustrative API and trust boundaries

After the initial step, the server can return a restricted response:

```json
{
  "status": "MFA_REQUIRED",
  "challengeId": "opaque-random-id",
  "methods": ["TOTP", "WEBAUTHN"],
  "expiresAt": "server-defined-expiry"
}
```

This is an example application schema, not a standard OIDC message. The `methods` list must come from server-side policy. Do not return the TOTP seed, private keys, or full user contact details.

A TOTP verification request may look like:

```http
POST /api/auth/mfa/verify HTTP/1.1
Content-Type: application/json
Cookie: pre_auth={bound-pre-auth-context}

{
  "challengeId": "opaque-random-id",
  "method": "TOTP",
  "code": "{user-entered-code}"
}
```

The server must verify that the `pre_auth` context actually owns the transaction. The target account comes from the challenge and trusted context, not from an arbitrary `subjectId` in the body.

In cookie-based implementations, protect requests against CSRF according to the application's model. Use protected transport channels throughout; do not place codes, pre-authentication secrets, or sensitive responses in URLs where they can be logged.

Status-check or resend endpoints must also enforce ownership checks. Do not let someone holding an arbitrary ID view another account's transaction or trigger mass prompts to their devices.

## 10. Atomic completion and concurrent requests

Two requests may submit a valid code nearly simultaneously. If each request only reads `PENDING`, checks the code, and issues a session before updating state, both may succeed unintentionally.

A conceptual processing model:

```text
challenge = loadBoundChallenge(request.challengeId, trustedContext)
checkPurposeAndAllowedMethod(challenge, request.method)
applyRateLimits(trustedContext, challenge)

verification = verifyWithAuthenticatorLibrary(
    trustedAuthenticator,
    request.response,
    expectedProtocolContext
)

if evidence is invalid:
    atomically increment failure count and apply appropriate state
    return failure

begin transaction
    read/lock or check version of challenge and related state
    require challenge still PENDING, unexpired, and matching subject
    verify securityEpoch, authenticator, and policy remain valid
    record single-use evidence; reject if already accepted
    consume challenge exactly once
    create outcome record bound to subject, session, and purpose
commit

finalize session or step-up evidence from the committed outcome
```

Authenticator replay-protection steps and challenge consumption must be coordinated consistently. A non-atomic read-then-write across two different servers can allow the same OTP to be accepted twice.

If cryptographic verification runs before the transaction to avoid holding locks for long, commit time must still recheck challenge state, credential version, and authenticator usability. A key that was just revoked should not still be accepted merely because signature verification started slightly earlier.

The outcome record can be uniquely bound to the challenge to prevent creating multiple outcomes on client retry. If commit succeeds but the response is lost, retry handling must reference the finalized outcome within the proper context; do not create a new authentication or return a session to a client that merely knows the challenge ID.

The pseudocode describes responsibilities, not complete implementation code. When challenge store, verifier, and token issuer are separate services, design corresponding coordination and single-use protocols.

## 11. Expiration, resend, and attempt limits

MFA transaction expiration and evidence expiration are two different things. A pending challenge does not allow reusing an OTP whose window has passed or that was already used. Conversely, valid cryptographic evidence cannot rescue a cancelled transaction.

Limits must be coordinated across multiple scopes:

| Scope | Objective |
|---|---|
| Single challenge | Block excessive response attempts against the same transaction |
| Single account or authenticator | Prevent creating new challenges to reset guessing budgets |
| Single session context | Limit abuse of the pre-authentication flow |
| Request source and system | Limit automation and resource exhaustion |
| Resend or push | Limit spam against devices, SMS, or providers |

Do not automatically extend expiration just because the user clicked resend. For server-issued codes, clearly define whether old codes stay valid or are replaced; avoid leaving multiple unmanaged old codes active simultaneously. For TOTP, a resend button does not generate a new TOTP secret the way SMS resend works.

Countdown timers in the UI only help the user track time. Expiration decisions rely on trusted server time and protocol rules, not an `expiresAt` value modified and sent back by the client.

If a method or provider fails, do not issue an MFA-level session as if the step had succeeded. The system can fall back to an allowed method, prompt to retry, or route to recovery; each path must maintain proper verification requirements.

## 12. MFA outcomes in sessions, SSO, and authorization

A system can store server-established attributes in the session: method used, authentication time, assurance class, and scope of a step-up outcome. Distinguish an outcome permitting session continuation from one meant only for a single operation.

In OIDC, `amr` describes authentication methods, `acr` represents the authentication context class, and `auth_time` indicates when the user authenticated. These claims must be interpreted per the IdP and trust agreement. `iat` is token issuance time and does not replace `auth_time`. [OpenID Connect Core — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

The RP must verify the ID Token and check that the outcome meets actual policy. Sending `acr_values` or receiving a new token does not by itself prove the desired level was achieved. If required claims are missing or insufficient, the application must not infer that MFA was completed.

Do not accept an MFA flag from URL parameters or request bodies and write it directly into the session. Likewise, do not treat client-side JWT payload decoding as sufficient to trust the data; full protocol token verification is required.

Even after strong authentication, APIs must still check that the account is active, holds resource permissions, matches the tenant, and meets business conditions. An employee who passed MFA but lacks the approval role still cannot approve disbursements.

For workload identities, flows proving machine keys, tokens, or certificates follow their own model. Do not force a background service to simulate a human OTP screen and call that MFA.

## 13. Recovery, auditing, and verification scenarios

### Recovery is not a challenge bypass button

When a device is lost, users need a recovery flow with appropriate evidence, such as pre-issued backup codes or a pre-designed verification procedure. A support request with a name and email is not on its own sufficient to remove MFA.

Do not let recovery flows automatically set `mfaVerified = true` on all sessions. After recovery, define temporary permissions, method re-enrollment, revocation of old devices, and impact on pending challenges.

Single-use backup codes must be consumed with coordination like other single-use evidence. If two parallel requests use the same code and both succeed, single-use semantics are broken.

### Audit trail

An event can record:

```text
eventType: MFA_CHALLENGE_COMPLETED
subjectId: internal identifier
challengeReference: non-secret correlation reference
purpose: LOGIN or defined purpose
method: server-verified method
result: SUCCESS
occurredAt: finalization timestamp
requestId: technical correlation ID
```

Do not log OTPs, seeds, recovery codes, cookies, or full tokens. Restrict access to both verification data and audit data. A staff member needing support outcomes does not automatically need read access to authenticator secrets.

Useful metrics include challenges created, failed, expired, cancelled, rejected due to replay, and pushes sent to users. Distinguish user errors, provider errors, and attack signals so the same remediation is not applied blindly to every case.

### Verification scenarios

1. Correct password without completed MFA: cannot access APIs requiring a full session.
2. Valid evidence for account A submitted to account B's challenge: rejected.
3. Challenge for one session submitted from another context: no session issued or elevated.
4. Expired challenge whose record has not yet been cleaned up: still rejected.
5. Two requests using the same evidence: only the policy-permitted outcome is finalized.
6. Already accepted TOTP submitted to a new challenge in the same window: verifier detects reuse.
7. Push callback arriving after cancellation: does not revive the challenge.
8. Client switches to a disallowed method: cannot downgrade the requirement.
9. Authenticator revoked during verification: commit-time check blocks continued use.
10. MFA completed but missing resource permission: API still denies the action.

These scenarios reflect the core conditions of an MFA challenge: evidence must be valid, belong to the right subject and transaction, remain permitted for use, and produce outcomes strictly within policy scope.
