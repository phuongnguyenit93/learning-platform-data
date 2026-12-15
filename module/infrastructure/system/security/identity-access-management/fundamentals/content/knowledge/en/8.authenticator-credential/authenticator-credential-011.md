# Authenticator Binding

## 1. What Is Authenticator Binding?

Authenticator binding is the process of establishing an association between a specific authenticator and an account so that the authenticator can be used to authenticate for that account. Generating a key, installing an OTP app, or plugging a security key into a machine does not automatically establish this association at the service.

NIST distinguishes provider-issued authenticators from user-supplied authenticators; both must be bound to the account through an appropriate process. [NIST SP 800-63B-4 — Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#binding)

For example, An has logged into a work application and wants to add a security key. The server must identify An's account, authorize the add operation, process credential registration, and store the relationship under the right account. If the server mistakenly binds someone else's public key, subsequent authentications may be cryptographically valid yet resolve to the wrong account owner.

This lesson focuses on three questions:

- Who has authority to create this binding relationship?
- Is the registration evidence valid and scoped to the right transaction?
- How will the created relationship be managed, replaced, and revoked?

This is the bridge between identity management and using authenticators in practice.

## 2. Distinguishing Binding from Related Concepts

| Concept | Primary Question | Example |
|---|---|---|
| Identity proofing | To what level has the enrolled identity been verified? | Checking identity evidence during enrollment |
| Authenticator binding | Which authenticator is accepted for which account? | Storing a security key credential under an internal account |
| Authentication | Did the caller present valid evidence this time? | Verifying a signature against a bound credential |
| Authorization | What is the authenticated user allowed to do? | May they approve documents in this tenant? |
| Device enrollment | Which management system has the device joined? | Enrolling a laptop into organizational device management |
| Token/key binding | Which key or presenter is a token bound to? | Requiring proof of key control when using a token |

These relationships can work together, yet they do not replace one another. A managed laptop does not automatically make every credential on that machine an authenticator for the user. A successfully bound credential also does not automatically grant administrative roles or tenant membership.

In a multi-tenant system, determine whether the binding belongs to a global account or a domain-specific identity. If the same account logs into multiple tenants, adding a credential to that account can affect every tenant using it. Never assume a credential is valid only inside the tenant currently displayed in the UI.

## 3. Two Parts of Evidence Must Stay Separate

### 3.1. Authority Over the Existing Account

The service needs to know the actor is authorized to add an authenticator to the target account. For users who already have authenticators, this is usually a reauthentication or step-up check designed for sensitive actions.

An unexpired session cookie alone is insufficient to conclude adding a new credential is safe. Someone who hijacked a session can use the security settings page to bind their own authenticator, turning temporary access into persistent login capability.

NIST specifies the authentication level when adding an authenticator based on the lower of the highest level the account currently has and the highest level the new authenticator will be used at. That rule is based on AAL, not counting login screens. [NIST — Post-Enrollment Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#post-enroll)

The application must map its requirement to concrete evidence: method used, authentication timestamp, account, session, and the action being approved. A recently refreshed access token does not by itself prove the user just completed step-up authentication.

### 3.2. Validity of the New Authenticator Registration

The service must also validate registration data according to the specific authenticator type. Being authorized to add an authenticator does not mean the server may accept an arbitrary public key or phone number in the request body.

For example:

| Type | Data/Association to Establish | Related Evidence or Checks |
|---|---|---|
| TOTP | Shared secret and parameters for one registration | Verify a code from the pending registration, with attempt limits |
| WebAuthn | Credential ID, public key, and RP account | Verify registration ceremony and RP policy |
| Out-of-band | Confirmed endpoint/channel | Verify channel control per accepted mechanism |
| Certificate/key | Key accepted for the account | Verify key, certificate, and protocol proof |

Scanning a QR code or returning a valid code answers only part of the question. Someone holding the TOTP secret of a transaction can generate codes, yet that does not prove they own the account being bound to.

## 4. Binding at Enrollment vs. Post-Enrollment Binding

### 4.1. First Authenticator

When an account has no authenticator yet, you cannot require authentication with a factor that does not exist. The first binding must tie to an authorized enrollment process: creating the account, verifying required evidence, and transferring initial control.

An invitation can initiate the workflow, yet you must define who may issue it, the recipient, scope, expiration, and consumption rules. Never design a public endpoint that merely accepts `email + publicKey` and attaches a key to whichever account matches that email.

For employees, the process may rely on a record approved by an authorized department. For self-signup products, the flow may differ. Do not infer a high level of identity proofing simply because a user confirmed an email address.

### 4.2. Adding a Backup Authenticator

An authenticated user can add another method to reduce reliance on a single device. However, two labels in the UI are not necessarily two independent authenticators.

Two TOTP apps sharing the same seed produce the same category of evidence from the same secret. A passkey synced across multiple devices must also be understood in terms of its credential model and sync platform. Do not count phones or displayed devices to assume independent recovery capability.

### 4.3. Replacing After Device Loss

If a valid method remains, the user can authenticate per policy and add a new authenticator. If insufficient methods remain, they must go through approved account recovery.

Recovery must never be reduced to "knowing a username and saying I lost my phone." Manual support workflows also require actor accountability, evidence, approvals, and auditing. System admin privileges do not inherently permit attaching arbitrary keys to any account without a corresponding record.

## 5. Designing a Binding Transaction

### 5.1. Initiating with a Server-Verified Context

In self-service flows, the target account must come from the server-verified authentication context. If the client sends an `accountId`, the server must still validate it rather than treating it as authoritative.

An initial request might only specify the authenticator type and a friendly name:

```http
POST /security/authenticator-bindings HTTP/1.1
Content-Type: application/json

{
  "type": "WEBAUTHN",
  "displayName": "Backup security key"
}
```

The endpoint and payload are illustrative design choices. The request must also satisfy session protection, anti-forgery controls, and the application's reauthentication requirements. The client-supplied display name is a user label, not evidence of hardware model or ownership.

For support-assisted admin flows, dedicated actions and permissions, a reason, a precisely identified target account, and appropriate approvals are required. Do not reuse a self-service endpoint with a client-sent `admin=true` flag.

### 5.2. Creating a Time-Limited Pending Context

The server stores a transaction object, such as:

```yaml
bindingId: bind-9b17
identityRealm: workforce-example
accountId: account-0042
authenticatorType: WEBAUTHN
purpose: ADD_AUTHENTICATOR
status: PENDING
initiatingSessionRef: session-ref-31
authorizationEvidenceRef: stepup-ref-88
accountSecurityVersion: 12
challengeRef: protected-challenge-ref
createdAt: '2026-12-01T09:00:00+07:00'
expiresAt: '2026-12-01T09:05:00+07:00'
```

This is a sample internal schema. The 5-minute lifetime is an example choice, not a universal requirement for every protocol. `authorizationEvidenceRef` references a verified outcome, not client-asserted token contents.

Challenges or binding codes must be generated properly and bound to the account, purpose, and transaction. Unpredictable IDs help resist guessing, yet do not replace permission checks. If a user logs out and logs into another account, the old transaction must not carry over to the new user.

Server state may branch as:

```text
PENDING -> COMMITTED
        -> EXPIRED
        -> CANCELLED
        -> REJECTED
```

`COMMITTED` appears only after verification and successful recording of the binding. Pending candidate data must never be usable for logging in as an `ACTIVE` authenticator.

### 5.3. Verification and Commit

When receiving the response, the server must re-check context rather than only cryptography:

```text
- Matching bindingId and purpose.
- Transaction is pending, unexpired, and unconsumed.
- Actor still holds authority over the right account.
- Reauthentication evidence still satisfies requirements.
- Account has not been locked or undergone relevant security-state changes.
- Registration data is valid for the authenticator type and policy.
- No credential or account-binding conflict exists.
```

Transaction consumption and credential activation must prevent race conditions. Two concurrent completion requests must not create two distinct bindings or let one transaction be reused.

If idempotency is required, a repeated request after commit may return the recorded result when the entire context matches; it must not re-execute binding another credential.

## 6. Example with TOTP

TOTP relies on a shared secret and agreed time parameters between the code generator and verifier. RFC 6238 requires a distinct secret per prover and protection of the key against unauthorized access and use. [RFC 6238 — Algorithm Requirements](https://www.rfc-editor.org/rfc/rfc6238.html#section-3)

Sample setup flow:

1. User completes reauthentication required to add TOTP.
2. Server creates a pending registration with a distinct seed and expiration.
3. Server displays provisioning data for that exact transaction over a protected channel.
4. User adds the secret to an authenticator app and submits a generated code.
5. Server verifies the code against the pending registration's seed with attempt limits.
6. Only upon meeting requirements does it commit the binding and enable use at login.

Simply loading the page or displaying the QR code is insufficient to set `mfaEnabled=true`. The user may not have configured the app, scanned the wrong QR code, or abandoned the process.

QR codes containing seed data must be treated as secrets. Keep them out of analytics, logs, support screenshots, and public caches. When a transaction expires or cancels, clean up or mark pending data per policy so it cannot accidentally remain usable as a credential.

A TOTP verifier needs the seed or equivalent computation capability to check codes. Therefore, do not apply a raw password-hashing model to the seed and expect TOTP verification to keep working. Protect the secret via encryption/key management and access controls suited to the architecture.

A valid TOTP code for a pending registration only proves the sender can generate codes with that secret under that test. If a hijacked session initiated registration on a victim's account, entering the new code does not cure the missing initial authority.

After activation, replay prevention and time-window controls belong to the TOTP authentication flow. Do not let a lax check in the binding step become an unlimited code-guessing endpoint or bypass later credential status checks.

## 7. Example with WebAuthn

### 7.1. Binding an RP Credential to an Internal Account

In WebAuthn registration, the RP provides a challenge and account details; the client and authenticator perform the ceremony, and then the server verifies the response before storing the credential.

Key checks include ceremony type, challenge, origin, RP ID hash, user verification requirements, algorithms, and attestation per policy. This list serves as orientation, not a substitute for the full standard verification algorithm or the library implementing it. [W3C WebAuthn — Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)

The server must hold the target account in the initiated context. Never pick the account based solely on a name or email sent by the client during completion. An RP-managed user handle should maintain a stable relationship with the account; display labels are not reliable identifier keys.

Upon success, the record might contain:

```text
authenticatorRecordId
identityRealm + accountId
RP ID + credential ID
credential public key
ACTIVE state
verified attributes needed for policy and authentication
createdAt + bindingEventRef
user label and appropriate operational metadata
```

Never store the authenticator's private key at the RP. Nor is there any need to send fingerprint or face samples to the RP merely because the authenticator uses biometrics to unlock locally.

### 7.2. User Presence, User Verification, and Attestation

User presence and user verification have different meanings; a touch does not prove the true identity of the person touching. Attestation helps evaluate authenticator properties per policy, not substitute for authority to bind to the account. Not all registrations provide the same level of attestation. [W3C WebAuthn — Registration Verification](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)

Therefore, do not take "valid registration" and automatically assign a high AAL or special role. The application must evaluate the attributes actually verified and the entire related flow.

For high-value accounts, a product may choose to add one verification login using the new credential to confirm usability after registration. That is an additional product design step; do not describe it as an identical requirement across every WebAuthn deployment.

### 7.3. One Device Does Not Equal One Credential

One authenticator can serve multiple accounts or multiple RPs; one account can also hold multiple credentials. Synced credentials can appear across multiple devices. Therefore, do not use device serials, laptop names, or displayed device counts as unique keys to manage bindings.

When removing a credential record at the RP, block that credential via service state. Deleting a passkey on one device does not prove the RP record and related copies have been disabled.

## 8. Attack Scenarios Against Binding

### 8.1. Session Hijacker Attaches Their Authenticator

An attacker steals Binh's cookie, opens security settings, and adds their own key. Subsequent logins may no longer need the previously stolen cookie.

Require appropriate reauthentication using an existing method, assess risk, and notify of changes via an independent channel. OWASP emphasizes that changing MFA factors is a high-risk action and should not rely solely on an active session. [OWASP Multifactor Authentication — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

Notifications help detect incidents, yet do not replace pre-commit controls. An email arriving after the attacker bound a key still requires a rapid mechanism for the account owner to contest the event.

### 8.2. Cross-Account Transaction Mixing

A user starts binding for account A, switches tabs to account B, and submits the old response. Or a request modifies `accountId` to route registration data to someone else.

The server must match the transaction against the approved account and session/context. Do not treat whichever account is currently displayed on the frontend as proof that the response belongs to that account.

Across multiple identity domains, the same email string in two realms does not mean the same account. Locate targets using internal IDs and verified realms.

### 8.3. Replay, CSRF, and Cross-Device Binding Codes

Used challenges or codes must not create new bindings. Server-enforced expiration, purpose, and consumption are needed, along with anti-forgery protections matching the application model.

A QR code used to link devices can be swapped so a user approves someone else's transaction. UIs should clearly show the account, purpose, related device/endpoint, and instructions to cancel if suspicious. Do not share one vague code type across login, adding an authenticator, and recovery.

Knowing a binding code does not grant authority to re-choose the target account or operation type. The code should point to a server-fixed context rather than meaning "whoever submits the code first gets bound to an arbitrary account."

### 8.4. Simultaneously Changing Authenticator and Notification Channel

If a session hijacker can change the recovery email and then bind a key, alerts might go solely to their new address. Changing notification/recovery addresses also requires dedicated protection and evaluation of its effect on binding flows.

A sample design sends event notifications to channels verified prior to the change along with instructions to dispute it. Do not treat an address freshly submitted by the client as an already-trusted independent channel.

## 9. Commit, Audit Trail, and Notification

The data model should separate at least three objects:

| Object | Purpose | Typical States |
|---|---|---|
| Binding request | Tracks add/replace transactions | Pending, committed, expired, cancelled |
| Authenticator record | Tracks relationships used for authentication | Active, suspended, revoked |
| Security event | Retains audit trails and notification jobs | Recorded, pending delivery, sent, needs retry |

Pseudocode for the commit portion:

```java
BindingResult completeBinding(Context context, BindingId id, Proof proof) {
    PendingBinding pending = loadPendingBinding(id);
    requireAuthorizedContext(context, pending);

    VerifiedCandidate candidate = verifierFor(pending.type())
        .verifyRegistration(pending, proof);

    return transaction(() -> {
        PendingBinding current = lockAndReload(id);
        requireStillPendingAndNotExpired(current);
        requireSameContextAndCandidate(current, pending, candidate);
        requireAccountStillEligibleAndVersionMatches(current);
        requireAuthorizationEvidenceStillValid(context, current);
        requireNoCredentialOwnershipConflict(current, candidate);

        AuthenticatorRecord record = insertActiveRecord(current, candidate);
        markBindingCommitted(current, record.id());
        appendSecurityEventAndNotificationOutbox(current, record);
        return BindingResult.completed(record.id());
    });
}
```

Types and functions are design notation, not a complete Java library. Verification adapters must execute proper flows per type; `Proof` does not imply all authenticator types share the same format or cryptographic evidence.

Checking account state and version at commit prevents an account offboarded while the user was interacting with the authenticator from completing binding. After commit, authentication flows must still check account and credential status rather than relying solely on the presence of a public key or seed.

Independent notification when adding an authenticator is part of binding event management under NIST. [NIST SP 800-63B-4 — Post-Enrollment Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#post-enroll)

If the notification service temporarily fails, do not repeat credential creation just to resend an email. Persist the notification job durably, retry, and escalate operationally if uncompleted. Policy must clearly define what state counts as full workflow completion and how notification failures are handled.

Audit events can record actor, account, authenticator type, binding ID, timestamp, appropriate source, referenced authentication evidence, and outcome. Never log TOTP seeds, provisioning QR codes, private keys, plaintext OTPs, or session tokens.

## 10. Replacement, Revocation, and Recovery

For planned replacement, keep the old authenticator active while setting up the new method per policy. Confirm the new method works before revoking the old one. Do not delete the last method before the user completes a valid replacement path.

If the old authenticator is lost or suspected compromised, prioritize disabling it through an approved flow; do not leave it active merely to make replacement convenient. When remaining authentication methods are insufficient, transition to recovery with dedicated authority and evidence.

Revocation must affect credential usability at the verifier. Deleting a device name in the UI while the backend still accepts the old credential ID fails the objective. Likewise, revoking an authenticator does not prove all sessions created by it have ended; dedicated session policy is needed.

For TOTP with an exposed seed, renaming or reinstalling the app with the same seed does not create a new secret. For passkeys, distinguish RP deletion, device deletion, and sync-platform handling. Procedures must reflect what each operation actually controls.

Recovery is also an opportunity to form new bindings, so bypasses that lower overall protection must be avoided. After recovery, review old authenticators, backup credentials, active sessions, and related recovery changes.

## 11. Verification Cases Needed During Implementation

| Scenario | Expected Outcome |
|---|---|
| Has session but fails reauthentication requirement | Does not create active binding |
| Started with account A, completed under account B context | Rejected; does not bind to wrong account |
| Client tampers with account or realm in request | Cannot override server-fixed target |
| Transaction expired or cancelled | Does not activate candidate |
| Two concurrent completion responses submitted | Single consistent outcome; does not create two unintended credentials |
| Replaying a consumed challenge or proof | Does not create new binding |
| TOTP QR shown without code verification | Not usable as a registered factor |
| Consecutive wrong TOTP inputs | Rate-limited; does not become an unlimited guessing endpoint |
| WebAuthn wrong challenge, origin, or RP ID | Registration rejected |
| WebAuthn fails user verification or attribute policy | Does not assign unproven assurance capabilities |
| Credential conflicts with existing account binding | Does not silently transfer ownership |
| Account disabled while binding is pending | Commit does not produce active login capability |
| Temporary notification delivery failure | Notification retried; credential creation not repeated |
| Credential revoked then login attempted with it | Verifier rejects per policy |
| Logs, tracing, and support data inspected | No provisioning secrets or tokens exposed |

These checks are test design requirements for the system to be implemented. They validate account relationships, state management, and protocol verification—not merely whether the browser displayed a success dialog.

## 12. Practice Exercise

Design a flow to add a backup authenticator for a workforce application. The user currently has a password and TOTP, and wants to add a security key. Identify required pre-initiation evidence, target account/realm, pending states, commit conditions, and notification channels.

Then add two variants: the account is offboarded while registration is incomplete; the user lost their phone and holds only an old browser session. Explain which case can proceed with self-service binding and which requires recovery, plus how to avoid turning a stolen session into ownership of a new credential.

Deliverables must include a transaction diagram, record structure, one happy path, and rejection cases for wrong account, replay, expiration, missing authority, and state conflicts. The design must demonstrate both valid registration and why that credential is permitted to represent the right account.
