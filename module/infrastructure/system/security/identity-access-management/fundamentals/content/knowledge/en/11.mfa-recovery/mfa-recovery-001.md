# MFA enrollment — Registering Multi-Factor Authentication Factors

A user signs in with a password, opens the security section, and scans a QR code with an authenticator app. If the server marks "MFA enabled" as soon as it displays the QR code, the user may be prompted for a factor they have not yet set up successfully. If any signed-in session is allowed to add a new factor, an attacker who stole a cookie can register their own authenticator to the victim's account.

**MFA enrollment** is the process of registering and binding an authenticator to the right account, after verifying authorization and proof of possession/use of that authenticator. A completed process must produce a usable authentication method that can be managed throughout the account lifecycle and leaves an audit trail.

In an identity and access management (IAM) platform, enrollment connects account provisioning with authentication, session management, recovery, and privilege protection. It does not grant roles on its own, does not alter ABAC conditions, and does not turn a workload identity into a user with MFA.

After this lesson, learners will be able to design enrollment states, describe TOTP and WebAuthn flows, control adding or replacing factors, and identify the evidence required before activation.

## 1. Registering an authenticator is different from performing MFA

MFA combines different types of factors, such as something the user knows and something the user controls. Two secrets of the same knowledge category, such as a password and a PIN entered for the server, do not automatically become two independent factor types. [Source: OWASP — Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)

An authenticator is the specific device or application participating in authentication: an app holding a TOTP seed, a security key, or a public-key credential managed by an authenticator. Enrollment establishes the relationship between that authenticator and the account; authentication verifies its use in an authentication transaction.

| Activity | Question to answer |
| --- | --- |
| Enrollment | Is attaching a new authenticator to this account permitted? |
| Confirming the new authenticator | Can the registrant provide valid proof from the newly configured authenticator? |
| Authentication | Does the current proof satisfy sign-in or step-up requirements? |
| Recovery | When the required authenticator is lost, what alternative proof is accepted? |
| Authorization | After authentication, which actions is the identity allowed to perform? |

Having two registered authenticators on an account does not prove that every session of that account was authenticated with MFA. Conversely, a single authenticator with an appropriate user verification mechanism can participate in a multi-factor method without requiring two separate code-entry screens.

For example, a PIN or biometric used locally to unlock a credential on an authenticator is not the same as a PIN field sent to the server. When evaluating a method, examine the protocol, user verification requirements, and assurance policy, rather than counting how many times the user clicks a button.

## 2. Distinguishing three enrollment scenarios

### 2.1. Enrolling the first factor

A new user has no MFA yet and therefore cannot be required to authenticate with an already existing MFA factor. The system needs an explicit bootstrap path: an account initialization session, existing authentication, and provisioning conditions aligned with the identity model.

If the organization requires MFA before using applications, the bootstrap session may only permit completing enrollment and necessary supporting actions. It must not automatically have permission to call business APIs simply because the account was pre-assigned an administrative role.

Bootstrap is also a sensitive moment: an attacker who obtained the password before the account owner enrolled MFA may attempt to bind their own authenticator. Enabling MFA later does not prove that the entire prior initialization process was trustworthy.

### 2.2. Adding a backup authenticator

A user who already has an authentication method adds another security key or app. This is a modification to the account's credential set, not just adding a UI option.

NIST SP 800-63B-4 requires authentication when binding an additional authenticator at the lesser of the account's current maximum AAL and the maximum AAL at which the new authenticator will be used. For example, binding an AAL2-capable authenticator generally requires AAL2, unless the account is currently only AAL1-capable. NIST also requires notification independent of the authenticator binding transaction. [Source: NIST — Binding an Additional Authenticator](https://pages.nist.gov/800-63-4/sp800-63b.html#binding-an-additional-authenticator)

In product implementation, the evidence must be evaluated by the server according to policy; a `recentlyVerified=true` flag sent by the client has no substitute value.

### 2.3. Replacing an authenticator

A user who changes phones while the old device is still usable can go through the path of adding and confirming the new authenticator, then revoking the old one according to policy.

If the user has lost all required methods, that is a recovery scenario. Do not bypass authentication requirements just because they clicked a "change phone" button.

OWASP recommends re-authenticating with a registered factor rather than trusting only the active session, and treats changing factors as a high-risk operation. [Source: OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

## 3. Choose the method before designing the screen

Each authenticator type requires different enrollment evidence. A generic endpoint that merely accepts a device name and marks it active ignores these differences.

| Method | Key server-side data | Evidence or operation to handle |
| --- | --- | --- |
| TOTP | Protected shared secret, algorithm parameters, and replay-protection state | Valid code from an app holding the same secret |
| WebAuthn/passkey | Credential ID, public key, and required metadata | Registration ceremony result verified by the server |
| SMS or phone call | Bound communication channel and method metadata | Channel verification through a controlled flow |
| App-based push | Relationship between account and approved app/device | Appropriate pairing and confirmation flow |

TOTP is convenient for many systems, but codes entered by users can be phished and relayed. WebAuthn provides relying-party binding; meeting a specific assurance level still depends on configuration and authenticator characteristics. SMS carries the inherent risks of phone numbers and telecom infrastructure. Supporting multiple methods does not mean they are accepted interchangeably for every action.

Policy may allow TOTP for regular users while requiring a phishing-resistant method for administrative operations. In that case, "has any method enrolled" is not a sufficient condition to grant permission for administrative operations.

## 4. Enrollment state must be separated from active credentials

A registration attempt can be modeled as an **enrollment attempt**. The attempt holds context and temporary material; the credential is added to the usable set only after all conditions are satisfied.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Permitted to start
    PENDING --> COMPLETED: Verified and committed successfully
    PENDING --> EXPIRED: Expired
    PENDING --> CANCELLED: Cancelled by user or policy
    PENDING --> LOCKED: Attempt limit exceeded
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    LOCKED --> [*]
```

`COMPLETED` is the state of the attempt, whereas `ACTIVE` or `REVOKED` is the state of the credential managed afterward. Separating the two concepts avoids treating the cancellation of an attempt as disabling an active authenticator.

An illustrative attempt record:

```text
attempt_id: opaque-enrollment-reference
subject_id: internal-subject-reference
tenant_id: internal-tenant-reference
purpose: ENROLL_TOTP
state: PENDING
initiating_session_id: server-side-session-reference
authorization_context_id: server-side-proof-reference
security_version: 12
expires_at: server-controlled-expiration
failed_attempts: 0
pending_secret_ref: protected-secret-reference
```

Do not use `attempt_id` as the sole proof authorizing completion. The server must also verify the account, tenant, granted session or enrollment authority, expiration, and current state.

In the example, an attempt may expire after 10 minutes. This is a product choice to limit how long pending material is retained, not a mandatory expiration for every MFA protocol.

Opening multiple tabs also requires deterministic behavior. If the system allows only one pending TOTP attempt, creating a new attempt must consistently invalidate the old one; a code from an old QR must not activate the new secret.

## 5. TOTP enrollment flow

TOTP generates codes from a shared secret and time-step value. RFC 6238 describes this model with a default 30-second time step and requires not re-accepting an OTP that has already been successfully verified within the same step. The time-drift window must be bounded. [Source: RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

### 5.1. Start with an authorized context

The user requests to start enrollment. The server obtains the account from the authenticated context and determines the policy for first-time, additional, or replacement enrollment.

```http
POST /me/mfa/enrollments/totp
```

Do not accept an arbitrary `userId` and bind a secret to that account. For administrative actions on behalf of a user, a separate permission and audited flow are required; do not reuse the self-service endpoint by bypassing subject checks.

If the context is not at a sufficient level or is too old under policy, the server requires reauthentication or step-up before granting permission to start. The fresh proof must serve this exact account and sensitive action.

### 5.2. Generate a temporary secret and deliver it to the app

The server generates a secret using a cryptographic random generator, selects parameters supported by the library and apps, and constructs provisioning data to display as a QR code or manual-entry key. That material is bound to the exact `PENDING` attempt.

The provisioning QR contains data that lets an app generate codes; it is not a harmless image. Anyone who copies the seed can generate the corresponding codes. Do not send the seed to analytics tools, logs, support tickets, or diagnostic emails.

Scanning one seed into two apps creates two copies of the same secret. From a TOTP code alone, the server cannot conclude which physical copy produced it. Therefore, a display name such as "personal phone" is only a management label, not proof of device identity.

### 5.3. Confirm with a code from the pending secret

The user enters the code generated by the app. Illustrative request:

```http
POST /me/mfa/enrollments/<attempt-id>/confirm
Content-Type: application/json

{"otp":"<code-from-authenticator-app>"}
```

The server resolves the secret from the attempt rather than accepting a secret submitted in the confirmation request to replace the issued material. Keep the OTP as a string to preserve leading zeros; format and digit count must match the configured method.

Having opened the page, downloaded the QR, or clicked "I scanned it" is not sufficient evidence. A valid code proves the ability to generate codes from the shared secret at that point in time; it does not on its own prove identity origin beyond the enrollment authority already verified.

An incorrect code must not lead to activation. Attempt limits must operate across application nodes; recreating attempts must not become a way to obtain an unlimited guessing budget for the same action.

### 5.4. Activate after verification and commit

If conditions are met, the server creates an active credential from the confirmed secret and marks the attempt completed within the same transactional decision. The replay-protection state of the new credential should record the time step used for confirmation.

This may require the user to wait for the next code if they immediately perform a separate authentication transaction right after enrollment. Do not clear the replay-protection state just to re-accept the code just used.

If the attempt expires or the user cancels, temporary material must be invalidated and cleaned up according to retention policy. An old QR must not remain a way to activate a credential in the future.

## 6. Protecting a TOTP seed differs from protecting an OTP

A TOTP verifier needs the shared secret to compute and compare codes. Storing only an irreversible hash of the seed will not provide the material needed for standard TOTP verification.

A design may store the seed encrypted using the system's key management mechanism, restricting decryption permissions to the authentication component and recording the key version. If authenticated encryption is used, binding context such as account, tenant, and credential type should be included in the design to limit swapping material across records.

| Data | Processing need | What to avoid |
| --- | --- | --- |
| Pending seed | Short-lived provisioning and confirmation | Retaining indefinitely after attempt ends |
| Active credential seed | Compute and verify TOTP | Plaintext in database, logs, or support exports |
| User-submitted OTP | Compare for a single transaction | Logging request body, storing unnecessary OTP history |
| Used time step | Replay control | Keeping only in a single node's memory |
| Encryption key reference | Locate the right key version | Confusing a reference with storing the decryption key beside ciphertext |

Seed store backups also contain sensitive data and must have corresponding controls. Disk encryption alone does not replace application-level access control: a service account that can read and decrypt every seed still creates a large blast radius if compromised.

When the key store or verification component is unavailable, do not skip the confirmation step and mark enrollment successful. Infrastructure errors must be distinguished from incorrect codes for operations, and neither should create a verified credential.

## 7. WebAuthn/passkey registration flow

WebAuthn registration uses a server-issued challenge and the result from `navigator.credentials.create()`. The server verifies the transaction before saving the public-key credential. Checks include transaction type, challenge, origin, RP ID, required user presence/user verification flags, algorithm, and attestation per policy. [Source: W3C WebAuthn — Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)

Illustrative implementation flow:

1. The server verifies enrollment authorization, then creates a new attempt and challenge.
2. The client receives server-controlled creation options and requests the authenticator to create a credential.
3. The client sends the result back to the server, bound to the pending attempt.
4. The verifier library executes the WebAuthn verification procedure and applicable policy.
5. The server saves the valid credential, consumes the challenge, and completes the attempt atomically.

The list above describes integration points and does not replace the full verification algorithm in the specification. Being able to parse JSON or receiving a `credentialId` from the browser does not mean a valid registration occurred.

### Constraints to enforce accurately

The challenge must belong to the exact registration session/context, account, and tenant. Completing attempt A with a response from attempt B must be rejected, even though both challenges were issued by the server.

Origin and RP ID are determined from the application's trusted configuration. Do not take the expected origin directly from a client-supplied field and compare it against itself. If the product has multiple domains or iframes, configure the supported cases and appropriate verifier rather than relaxing checks so that "every domain works."

When policy requires user verification, the client requests that capability and the server must verify the corresponding evidence. A UI property such as `userVerification: required` does not protect the backend if the backend does not inspect the result.

Private keys belong to the authenticator or passkey provider's management model, which may include synchronization depending on credential type. Do not automatically assert that every passkey is a hardware-bound key on a single device, or that every successfully created credential satisfies the same assurance level.

On the server, credential ID and public key must be bound to the right account within the RP scope. Do not allow a credential that already belongs to another account to be transferred to a new owner merely via a new registration request.

## 8. Atomic completion and handling concurrent requests

Sensitive operations must be re-checked at write time. Between initiation and confirmation, the account may be disabled, the session may be revoked, or policy may change.

Pseudocode for a TOTP confirmation:

```text
Receive attempt_id and OTP from an appropriately protected request.
Apply rate limits before expensive operations.

In a transaction, using a consistent lock order:
    Lock/read account and attempt.
    Verify current account, tenant, and authorization.
    Verify attempt is still PENDING and unexpired.
    Verify enrollment context and security version remain valid.
    Retrieve the exact pending secret; verify OTP with the selected library.

    If OTP is invalid:
        Persist failed attempt count effectively.
        Transition to LOCKED if limit reached.
        Do not create an active credential.

    If OTP is valid:
        Check account credential limits/conditions.
        Create active credential with the confirmed secret.
        Store the used time step for replay protection.
        Mark attempt COMPLETED and end its confirmation authority.
        Increment security version if the design uses that mechanism.
        Write notification/audit events without secrets.

Commit before returning success.
```

The failure-recording branch must actually persist. If a counter is incremented and then an exception rolls back the whole transaction, the attempt limit might never advance. Conditional updates or result-based handling instead of exceptions can be used depending on framework design.

If decryption or verification must call a remote service, do not implicitly hold database locks for the entire wait time. Evidence can be prepared outside the transaction and state, version, and unused status re-checked before commit. The specific mechanism must preserve the same invariants, especially under two competing requests.

Two requests confirming the same attempt simultaneously must create at most one credential. Locking, conditional updates, unique constraints, or an equivalent datastore mechanism is needed; checking `state == PENDING` in the application layer and writing separately is insufficient.

If the transaction has committed but the response is lost, a retry must not create a second credential or reissue the secret. The endpoint may return the completed status when the context is authorized to view the result, while keeping the attempt unable to execute the action again.

## 9. Preparing recovery before the user loses a device

Enrollment should guide users to prepare a fallback when the primary authenticator is no longer usable. This may be a backup authenticator, recovery codes, or another policy-defined process. This does not mean allowing any weaker method to substitute in every situation.

A recovery code is not a TOTP seed. Codes are used under recovery rules with their own single-use semantics; a seed enables generating many TOTP codes over time. Do not hand users a provisioning QR and treat it as a managed set of recovery codes.

If recovery codes are issued, generate them with appropriate randomness, protect the server-side stored representation, and restrict display. Storage design depends on entropy and code format; do not mechanically apply a fast hash to every short numeric code.

When generating a new batch of codes, define when the old batch becomes invalid and ensure consistent replacement. If the display response is lost, the system needs an authenticated re-issuance path rather than exposing an API that returns plaintext of all old codes to any session.

The UI should guide users to store backups in an appropriate place. An "I saved it" checkbox reflects only a UI interaction, not proof that the user actually holds a recoverable copy.

Replacing a phone while the old device still works should prioritize completing and testing the new authenticator before revoking the old one. Where compromise or theft is detected, emergency invalidation must be decided based on risk; do not keep a compromised credential active just to maintain a minimum count of authenticators.

## 10. Post-enrollment: sessions, SSO, and privileges

### Do not upgrade every session with one account flag

`mfa_enabled` may serve as summary data showing that an account has a valid method. It is not MFA evidence for a specific session.

Suppose a user has an old password-only session and a new session that just completed enrollment. Adding a credential does not retroactively make the old session satisfy the new factor. Decisions requiring step-up must rely on evidence, freshness, and authentication context of that specific session.

Similarly, do not simply look at `amr` or `acr` field names in a token and infer arbitrary meanings. The application must understand the values and commitments from a trusted issuer. Recording an enrollment outcome and issuing an authentication session that satisfies policy are two decisions that must be linked intentionally.

### Centralize where authenticators are managed

If the IdP manages MFA in an SSO model, applications using SSO generally do not need to collect another TOTP seed for the same user. Applications should request and evaluate authentication level according to the integration contract with the IdP.

If a local fallback path exists, it must have its own policy. An SSO account must not silently gain a local login path just because the user visited a security settings page.

For API keys, certificates, or workload identities, do not apply a human QR-scanning model as if it replaces secret management. Authority to enroll for human accounts and authority to issue credentials for workloads must be separated by function.

### Preserve the authorization lifecycle

Completing enrollment does not reopen a deactivated account, add RBAC roles, or bypass ABAC conditions. If an administrative account had its roles revoked while an attempt was pending, commit time must still use the current state.

Notifications about a new authenticator should inform the account owner of the change type, timestamp, and how to report if they did not perform it. Merely displaying "success" on the session that just made the change is not enough for a victim whose session was hijacked to notice the action.

## 11. User experience and auditing

The UI should clearly state the method being enrolled, the current account/tenant, and which steps remain incomplete. For TOTP, include instructions to scan the QR or enter manually, explain that codes are short-lived, and allow retries within defined limits.

Do not display "MFA enabled" while a credential is still awaiting confirmation. If the server expires the attempt, the screen must guide the user to restart and use fresh material; do not continue showing an old QR as if it were still valid.

Device names are useful for management, but do not use user-entered labels to determine trust level. Labels like "company key" or "secure device" do not prove technical properties of an authenticator.

An illustrative internal event:

```text
event_type: AUTHENTICATOR_ENROLLMENT_COMPLETED
subject_ref: internal-subject-reference
tenant_ref: internal-tenant-reference
authenticator_type: TOTP
attempt_ref: internal-attempt-reference
authorization_method: POLICY_APPROVED_REAUTHENTICATION
policy_version: mfa-enrollment-policy-v2
result: SUCCESS
```

Do not put OTPs, seeds, provisioning QRs, recovery codes, or full sensitive payloads into logs. Internal references also need restricted read access and retention limits rather than being exported to every analytics tool.

Metrics can track start/completion rates, confirmation failures, expired attempts, key-service latency, and method types. Do not use user IDs, secrets, or challenges as metric labels.

When confirmation failure rates rise, distinguish clock skew, parameter mismatch, key-store errors, and guessing attempts. Widening the code acceptance window indefinitely is not a universal fix for every UX failure.

## 12. Scenarios to verify during implementation

| Scenario | Expected outcome |
| --- | --- |
| Start first-time enrollment in bootstrap session | Only policy-granted permissions; no automatic access to business flows requiring MFA |
| Add factor with overly old session or missing evidence | Appropriate reauthentication/step-up required |
| Client alters account or tenant in request | Credential is not bound to another subject |
| User only views or downloads QR | Attempt remains pending; credential not yet active |
| OTP valid for a different attempt's secret | Does not confirm the pending secret |
| OTP with leading zeros | Compared as formatted string without stripping digits |
| Repeated wrong OTPs across nodes or attempts | Attempt limit remains enforced |
| Expires before commit | Enrollment does not complete |
| Two concurrent confirmation requests | At most one credential created for the attempt |
| Retry after lost success response | Does not recreate credential or reissue secret |
| Reuse TOTP step just confirmed | Does not bypass replay-protection state |
| WebAuthn wrong challenge, origin, RP ID, or missing required proof | Verifier rejects; no active credential stored |
| Credential already belongs to another account in same RP scope | No unauthorized ownership transfer |
| Key store or verification service fails | Does not report enrollment success |
| Cancel enrollment when an old factor already exists | Does not accidentally delete old credential |
| Account disabled during enrollment | Does not reopen or grant additional permissions |
| Old non-MFA session continues calling sensitive API | Must still satisfy policy of that session |
| Logging, tracing, session recording, and error reporting enabled | Does not expose authentication material |

Concurrency scenarios must be tested against real transactional and state-store mechanisms. A screen that works when operated sequentially does not prove replay protection or resistance to races across multiple requests.

## 13. End-to-end scenario

A company mandates MFA for its administrative portal. A new employee receives an account, signs in for the first time with credentials provisioned per company process, and enters a bootstrap session. This session only permits setting up an authenticator and viewing related guidance.

The user starts TOTP enrollment but closes the browser before confirming. The server lets the attempt expire and does not record the account as MFA-ready. Next time, the user creates a new attempt, scans the new QR, and enters a valid code; the backend verifies it, activates the credential, and sends a notification.

After some time, the user adds a security key. The system requires evidence from a registered method per policy before allowing a new credential to be created. The key is verified via WebAuthn before appearing in the list of usable methods.

If the phone is later lost, the user still has the backup key to authenticate and handle the lost TOTP credential. If all authenticators are lost, they enter recovery; the helpdesk does not remove MFA merely because a caller knows a username.

This design must uphold three bindings: the right authorized person requests the change, the right authenticator is confirmed, and the right access state is granted upon completion. Enrollment is the beginning of the authenticator lifecycle, not the end of responsibility for managing it.

## References

- [NIST SP 800-63B-4 — Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b.html#authenticator-binding)
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238.html)
- [W3C Web Authentication — Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential)
