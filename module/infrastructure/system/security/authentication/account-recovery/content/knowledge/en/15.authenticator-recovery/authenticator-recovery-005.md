# Authenticator Enrollment Proof in Account Recovery

## 1. Re-enrolling an Authenticator Is an Access-Control Change

**Authenticator enrollment proof** is evidence showing that the enrollment process for an authentication factor has met the necessary conditions before that factor can be used for the account.

In account recovery, the question is not just "was a QR code or public key generated?". The system must answer all of the following simultaneously:

1. Is the claimant already authorized to enroll or replace an authentication factor for this exact account?
2. Can the new factor actually produce valid evidence that the server can verify?
3. Does that evidence belong to the exact enrollment attempt, the intended purpose, and remain valid at activation time?

NIST uses the concept of *authenticator binding* to describe establishing a link between a specific authenticator and a subscriber account so the authenticator can be used to authenticate for the account. Generating authentication material and binding authority to use that material to an account are two responsibilities that must be managed explicitly. [Source: NIST SP 800-63B-4, Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#binding).

This lesson situates enrollment proof within recovery flows for passwords, MFA, passkeys, or authentication devices. The two primary examples are TOTP apps and WebAuthn/passkey credentials. The states, field names, and business protocols in this lesson are illustrative design models, not a complete implementation standard.

For example, someone who loses a phone containing a TOTP app is granted authority to reset the factor after an appropriate recovery workflow. The server still should not enable the new TOTP immediately upon displaying the QR code. It must verify a code from the new secret, record the result, and complete activation per policy.

## 2. Distinguishing Types of Evidence

| Evidence Type | Question Answered | What It Does Not Prove on Its Own |
| --- | --- | --- |
| Enrollment authority | Which principal is permitted to change factors on the account? | That the person has configured the new factor. |
| Control over new factor | Can valid OTPs or signatures be generated from the new material? | That the proof creator is the rightful account owner. |
| Local interaction or verification | Did user interaction or local unlock occur as requested? | Legal identity or account recovery authority. |
| Authenticator properties | Do the factor type and characteristics satisfy policy? | That every claim sent by the client is trustworthy. |
| Future usability | The user just tested successfully in the verification context. | That the secret was backed up safely or the device will not be lost. |

The first two types are especially easy to conflate. An attacker can create their own TOTP app or passkey and prove control over it very well. That proof still grants zero authority to bind the factor to the victim's account.

Conversely, a user with recovery authority who scans the wrong QR code, configures wrong parameters, or registers a credential into the wrong context can still lock themselves out if the factor is activated before verification.

A client message like `enrollmentComplete: true`, an app screenshot, a device name, or a confirmation statement "I saved the code" is merely UI data. The server must verify protocol outputs and authoritative business conditions.

### Independent Evidence Must Exist Before Granting Authority

Never design a circular loop:

```text
Claimant creates new authenticator
    -> new authenticator generates an OTP
    -> treat that OTP as proof they are the account owner
    -> allow binding the authenticator to the account.
```

An OTP from the new factor is proof of factor usage, not a source of authorization to own the account. Enrollment authority must come from an independently approved verification or recovery state.

## 3. Constraints That Must Hold From Start to Finish

A piece of evidence is meaningful only when bound to the right context. The relationship needing protection can be viewed as:

```text
account + tenant
    + recovery attempt
    + enrollment authorization
    + enrollment attempt
    + pending authenticator
    + purpose and operation type
    + challenge or OTP step
    + security state version
```

Critical invariants:

- A pending authenticator is never used for login or step-up authentication at normal endpoints.
- Only a server-verified result can transition an enrollment to proven.
- Proof for enrollment A cannot activate pending authenticator B.
- Proof for adding a factor does not implicitly permit deleting all existing factors.
- An expired, used, or revoked challenge must not be reactivated by retries.
- Recovery state changes or enrollment authorization revocations must take effect even if the client holds an old page.
- Factor activation and corresponding authority consumption must have duplicate-execution protection.

A factor's display name may be entered by the user for convenience. It is not a security identifier. "My Phone" must not substitute for `pending_authenticator_id` or credential ID.

IP address, user agent, and familiar device signals can assist risk assessment. Do not use an easily mutable attribute like IP as the sole binding for evidence.

## 4. Data Model and Pending States

A minimal model may include:

| Object | Representative Data | Role |
| --- | --- | --- |
| Recovery attempt | Account, purpose, state, deadline, security version | Records how far the recovery process has progressed. |
| Enrollment authorization | Action scope, verification source, expiration, usage state | Grants authority to create and activate a factor within specific bounds. |
| Enrollment attempt | ID, factor type, pending ID, state, counters, deadline | Links all steps of a single enrollment attempt. |
| Pending authenticator | Protected secret or pending public key/credential | Holds material not yet usable for normal login. |
| Enrollment proof | Evidence source, pending ID, version, verification timestamp | Persists the passed verification outcome. |
| Active authenticator | Identifier, type, verification material, lifecycle state | Factor permitted for use per policy after activation. |

A state machine can be used:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Authorized and enrollment created
    PENDING --> PROVEN: Server verifies proof
    PROVEN --> ACTIVE: Activation conditions satisfied
    PENDING --> CANCELLED: Cancelled by user or policy
    PROVEN --> CANCELLED: Authorization revoked or context changed
    PENDING --> EXPIRED: Expired
    PROVEN --> EXPIRED: Expired before activation
    ACTIVE --> REVOKED: Revoked after activation
    CANCELLED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

`PROVEN` is an optional intermediate state. If there is no reason to defer, the system can verify and activate within the same transaction once all conditions are met.

If keeping `PROVEN` to wait for risk review or additional confirmation, enforce a deadline and re-check authority at activation. Do not let a proof exist indefinitely and be used after recovery was cancelled.

There is no need to transition an expired or cancelled record back to `PENDING`. The user can start a new enrollment within the still-valid authorization scope, with a new identifier and challenge.

## 5. Granting Scoped Enrollment Authority Instead of Opening a Full Session

After the recovery workflow approves, a short-lived grant can be issued such as:

```text
subject: server-identified account
scope: ENROLL_REPLACEMENT_AUTHENTICATOR
allowed_type: TOTP
recovery_attempt: R
security_version: V
expires_at: grant expiration
usage: one successful activation
```

This is an example of **enrollment authorization**, not a bearer token template to copy verbatim into production.

This authorization should not permit reading all account data, changing recovery channels, exporting API keys, or disabling other controls. An enrollment page needs only the minimum privileges to complete that task.

An opaque token with sufficient secret strength or server-side state bound to the recovery context can be used. If using a bearer token, protect it in transit/storage, support revocation, and avoid placing it in query strings or logs. If using cookies, apply appropriate session controls and CSRF protection.

Conditions to check when starting an enrollment:

1. The authorization belongs to the right account, tenant, and recovery attempt.
2. The authenticator type and replacement operation lie within the permitted scope.
3. The authorization is unexpired, unconsumed, and unrevoked.
4. Risk and security state still satisfy policy.
5. Pending enrollment counts and attempt budgets have not exceeded limits.

One implementation pattern puts the authorization into a reserved state for one enrollment ID while processing. On cancellation or retry, rules for releasing the authorization must be explicit with an overall cap; never allow creating unlimited pending authenticators to gain extra OTP-guessing budgets.

If recovery still lacks sufficient evidence, creating a new factor does not compensate for that deficit. The flow must stop at the appropriate step or require additional verification.

## 6. Proving Enrollment With TOTP

### 6.1. Generating a New Secret in Pending State

The server generates a new random secret for the pending authenticator, records the required algorithm parameters, and stores the secret with appropriate protection. Do not reuse the secret of a factor reported lost or suspected exposed merely to keep old codes working.

TOTP relies on a shared secret and time steps. The server and app must agree on parameters; a picture of an app displaying a code does not prove the code belongs to the current enrollment's secret. [Source: RFC 6238](https://www.rfc-editor.org/info/rfc6238/).

Provisioning QR codes or manual-entry keys contain information capable of reproducing the factor's outputs. Therefore, handle them as secrets:

- Provide only within an authorized enrollment context, over a protected connection.
- Never place the secret in page URLs that could enter browser history, referrer headers, or access logs.
- Do not let analytics tools, session replay, or unnecessary external resources access the provisioning area.
- Never send the secret in emails, support tickets, or audit notifications.
- Destroy pending material when enrollment is cancelled or expires according to defined retention rules.

Hashing the secret like a regular password is insufficient for the server to compute TOTP later. The design must allow the verification component to use the secret in a protected environment, such as via encryption and access-controlled key management.

### 6.2. Checking Codes Against the Exact Pending Secret

The user enters a code generated by the newly configured app. The server retrieves the pending secret from the current enrollment and verifies it within the configured time window.

Do not test the submitted code against every secret on the account and declare enrollment successful if any secret matches. A code from an old factor may be authorization evidence if policy permits, yet it does not prove the new factor was configured.

Example contract:

```text
verifyPendingTotp(enrollmentId, code):
    check authorization and enrollment state
    fetch the exact pending authenticator
    check deadline and attempt budget
    compare code against the pending authenticator's secret and parameters
    if matched: record the used time step for this proof
    if not matched: update failure within the appropriate shared scope
```

Keep the code as a string so leading zeros are not lost. Do not widen the time window indefinitely when the user repeatedly enters wrong codes; clock skew must be handled with explicit rules.

Attempt budgets must be enforced atomically under concurrent requests. Regenerating QR codes, switching tabs, or recreating pending enrollments must not reset all limits for the same recovery authorization.

### 6.3. Carrying Replay-Prevention State Into the Active Factor

RFC 6238 requires rejecting an OTP after a successful verification of that same OTP. If a code was used as enrollment proof, activation must not wipe usage traces so the same code can immediately be reused at the login endpoint. [Source: RFC 6238, Validation and Time-Step Size](https://www.rfc-editor.org/info/rfc6238/).

Appropriate replay-prevention state must be carried over to the active authenticator according to the verification window policy in use. Storing only the highest accepted step versus a set of used steps behaves differently for out-of-order requests; behavior must be consistent between enrollment and normal authentication.

A valid code only shows some party produced output from the new secret. It does not prove the secret exists on only one device, was not photographed, or was backed up securely. If a user enters the same secret into two apps, those two copies do not automatically become two independent factors.

## 7. Proving Enrollment With WebAuthn or Passkeys

### 7.1. Storing a Pending Credential From a Verified Registration

WebAuthn distinguishes registration from assertion. The server verifies the challenge, origin, RP ID, and ceremony requirements; assertion additionally requires a valid signature from the credential's public key. Attestation `none` provides no attestation of authenticator provenance. [Source: W3C WebAuthn, Registration and Assertion Verification](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential).

For implementation, use a maintained server-side WebAuthn library configured with the right RP, origin, and requirement policies. The conceptual list above does not replace the standard's full verification algorithm, including relevant options, flags, and extensions.

Account and user handle must be determined from the server's authoritative context. Never let the client swap `account_id` in the response and bind the credential to another account.

The new credential is stored in pending state. The pending record holds the credential ID, public key, and verified attributes needed by policy. Device names or descriptions supplied by the client only assist UI display.

### 7.2. Testing Usage of the New Credential Itself

This lesson adopts an illustrative policy: after a valid registration, perform an additional assertion using the pending credential itself before activation.

The goal of this step is verifying the usage path of the new credential in the recovery context. This is an added verification step of the design, not a claim that every registration in every product strictly requires such an extra ceremony.

A possible sequence:

```text
1. Valid registration creates pending credential C for enrollment E.
2. Server generates new challenge Q for operation PROVE_PENDING_CREDENTIAL.
3. Q is bound to E, C, enrollment authorization, and security version.
4. Client requests using C to generate an assertion.
5. Server verifies the assertion with C's public key.
6. If all bindings remain valid, record proof for exact E and C.
```

Do not reuse the registration challenge as the assertion test challenge. The two steps have different purposes and need separate state to avoid replay or response confusion.

If the account still has an old credential D, an assertion from D must not count as proof of using C. It may serve a separate authorization step, whereas enrollment proof must point strictly to the new credential.

Merely specifying the expected credential allowlist on the client is not enough. The server must still verify that the returned credential matches the exact pending record and exact enrollment. Normal login endpoints continue rejecting pending credentials.

### 7.3. Reading Authentication Flags Accurately

WebAuthn user presence or user verification does not by itself prove legal identity or account recovery authority. They must be interpreted within the right ceremony and policy. [Source: W3C WebAuthn, Verifying an Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

From a recovery design perspective, do not infer that "biometrics present" equals "rightful account owner." Anyone who controls their own device can also perform local verification on that device.

Similarly, a passkey may involve synchronization mechanisms. Proof that a credential works does not by itself prove the key exists on a single physical device or is independent of every other backup factor. If the product requires specific properties, corresponding acceptance policies and attribute evidence are needed.

## 8. Persisting Sufficient Proof to Audit Decisions

A proof record can store:

| Field | Meaning |
| --- | --- |
| `proof_id` | Server-side identifier of the verification result. |
| `enrollment_id` | Enrollment attempt that produced the evidence. |
| `pending_authenticator_id` | Exact pending factor verified. |
| `material_version` or appropriate fingerprint | Version of the secret/credential used by the check. |
| `authorization_id` | Authority permitting the enrollment. |
| `proof_method` | E.g., TOTP from new secret or assertion with new credential. |
| `challenge_id` or required replay info | Binding to one specific verification check. |
| `verified_at`, `expires_at` | Timestamp and validity limit for using the result. |
| `policy_version`, `security_version` | Policy context and security state. |
| `state` | E.g., valid, used, or revoked. |

Plaintext OTPs or private keys need not be stored to create an audit trail. For TOTP, the secret remains managed in the authentication material store; the proof only records the check outcome and necessary links.

For signatures or ceremony data, storing entire raw responses indefinitely is not required by default. Consider investigative needs, access permissions, and retention periods; limit device details that could be used to track users.

A public key fingerprint can help detect whether a pending record changed. Hashes of TOTP secrets should not be exposed or placed into metrics. Choosing binding metadata must suit the material type and sensitivity level.

`proof_id` is not itself a bearer capability. Knowing the ID must not allow activating a factor or fetching secrets. Processing endpoints must still verify authority, account, state, and proof scope.

If proofs are passed between services, the receiver must authenticate the source and integrity, never trusting a `verified = true` flag in a client-modifiable request.

## 9. Atomic Activation With Authority and Proof Consumption

Cryptographic verification is only part of the decision. Before granting usage rights to the new authenticator, recovery state must still be valid.

A completion model:

```text
completeEnrollment(request):
    read server-managed context
    validate format and payload limits
    verify evidence for the exact pending authenticator
    produce internal check result bound to the read versions

    BEGIN

    lock objects in consistent order:
        account -> recovery -> authorization -> enrollment -> pending/challenge

    re-read authoritative time and state
    verify recovery still permits completion
    verify authorization is unexpired, properly scoped, and unconsumed
    verify enrollment is in expected state and matches pending ID
    verify material version, challenge, and security version have not changed
    verify cryptographic result belongs to the exact locked objects
    verify additional policy conditions are met

    persist proof or consume pending proof
    mark challenge used per factor-type mechanism
    transition pending authenticator to ACTIVE
    carry necessary replay-prevention state to ACTIVE
    consume activation authorization
    handle old factors within exact permitted scope
    update related recovery version/state
    write audit and notification work to outbox

    COMMIT

    return committed result
```

This is business pseudocode. Cryptographic verification outside the transaction must be trusted server logic bound to an immutable snapshot or explicit versions. Never accept an "internal check result" created by the browser.

Performing cryptography before holding locks can keep transactions shorter, yet re-checking versions inside the transaction is mandatory. If the public key, pending secret, or challenge changed, the computed result must not apply to the new record.

If choosing to persist `PROVEN` in a prior transaction, the activation transaction must check the stored proof, expiration, and similar constraints. Authority checks cannot be skipped merely because the proof was once valid.

### Related Operations Must Coordinate Together

Locking the account on the completion path helps nothing if recovery cancellation or authorization revocation paths do not use the same coordination mechanism. All related write paths must align on locking, versioning, or compare-and-set.

Unique constraints can provide extra protection, such as ensuring one authorization yields at most one activation result when policy specifies single-use. Credential IDs also need uniqueness rules fitting the RP scope and account model to avoid accidentally binding the same credential to multiple subjects.

If incrementing the security version during completion, stay consistent with the post-change state of the newly activated factor. Do not let a generic revocation mechanism accidentally treat the new factor as stale evidence right after commit.

Success results are returned only after commit. A sent notification or finished callback does not substitute for transaction state.

### Do Not Assume Local Transactions Span Other Services

If the authenticator lives in one service and recovery authority in another, two independent writes can fail halfway. Completion protocols must be designed with idempotency, transitional states, and appropriate reconciliation.

For instance, the service receiving the activation command must validate the command and avoid creating duplicate factors when receiving the same operation ID again. An outbox helps dispatch commands after commit, yet does not automatically make all cross-service changes atomic.

While the outcome remains undetermined, do not open broad permissions and wait for a background job to "fix it if something fails."

## 10. Concurrent Requests, Retries, and Lost Responses

### Two Tabs Enrolling From One Authorization

Suppose tab A creates pending TOTP P1, while tab B creates pending TOTP P2. The user enters a code from P1 into the page pointing to P2.

If the server searches for the code across all pending secrets and accepts any match, it may activate a factor that does not match the UI. Requests must be bound to the exact enrollment and pending ID.

You can choose only one current pending enrollment per authorization or support multiple pending records with explicit rules. Either way, a single-activation grant must not allow two factors to become active due to a race.

### Verify Running Concurrently With Cancel

If cancel commits first, the subsequent proof must be rejected even if the cryptographic check already completed.

If activation commits first, the cancel request must recognize the state has moved to active. It must not arbitrarily delete a pending record that no longer exists in a way that loses audit history. Revoking an active factor must go through a properly authorized revocation workflow.

### Lost Response After Commit

The user may miss the success response even though the factor is already active. Retry requests should receive the same committed result within an authorized context, or be guided to check status safely.

Never:

- Activate another new factor to "make up" for a lost response.
- Reset a consumed authorization back to unused.
- Mark a consumed challenge active again.
- Re-display a TOTP secret merely because the page reported a network error.

Idempotency keys must bind to the subject, enrollment, and operation intent. A client-chosen key cannot allow retrieving another account's result.

## 11. Replacing Old Factors Without Opening a Security Gap

Two scenarios differ:

| Scenario | Handling Direction |
| --- | --- |
| Planned device swap, old factor still trusted | May keep old factor during pending stage and revoke per policy once new factor works. |
| Reported lost or suspected compromised old factor | Must handle revoking/restricting old factor based on risk; do not leave active by default until new enrollment finishes. |

There is no single fixed order safe for every scenario. If the old factor is suspected compromised, continuing to trust it could allow an attacker to cancel recovery or create a competing enrollment. If merely performing a normal device swap, deleting the old factor before testing the new one can lock the user out.

The authorization must state explicitly which factor is being replaced and how far deletion extends. "Enroll a replacement TOTP" does not implicitly grant permission to delete all passkeys or change recovery email.

Recovering one factor does not mean deleting other valid backup methods. Meanwhile, exposed backup codes or proofs require separate revocation policies; do not assume the new enrollment automatically invalidates them.

If the process is interrupted before activation, pending secrets or pending credentials must not be usable for login. Such material can be cleaned up after retaining required audit data. Restoring an old backup must also not resurrect cancelled pending enrollments.

## 12. Multi-Device Enrollment and Preventing Misbinding

Someone may start a recovery flow on a desktop computer and add an authenticator on a new phone. In that case, a linking code or pairing QR is only a bridge between two endpoints; it does not replace authorization evidence.

The design must ensure:

- Linking codes are random, time-bounded, attempt-controlled, and usable only for their intended purpose.
- Codes bind to the approved enrollment, account, and endpoints.
- The approving endpoint genuinely holds appropriate verification or recovery state.
- The user clearly sees which factor they are adding and for which account, with displayed details appropriately minimized.
- Never accept a callback from the new endpoint as approval in place of the authoritative endpoint.
- Cancellation on one side is checked at the completion decision.

An attacker could send a victim a QR code the attacker generated and call it a "sync" or "identity verification" step. If the victim approves by mistake, technically valid proof can still sit inside a manipulated transaction.

The UI must explain the impact in concrete language, such as "Add an authentication method to this account." Do not use a generic "Continue" button for address confirmation, device approval, and MFA replacement without showing the difference to the user.

State-changing endpoints need authorization checks and appropriate CSRF protection. Loading a page via GET, QR images, or link previews must never automatically complete activation. XSS prevention and restricting external resources on provisioning pages are also vital because a compromised browser session can leak secrets or manipulate enrollment intent.

If manual support authority exists, staff should not ask users to send TOTP secrets, QR images, or private keys. Staff approval authority must be scoped and backed by workflow evidence, not based on looking at an app screenshot.

## 13. Sessions and Notifications After Successful Enrollment

Enrolling a new factor, completing recovery, and issuing a login session are separate decisions.

After activation, the system must determine:

| Object | Decision Needed |
| --- | --- |
| Enrollment authorization | Has it been consumed or revoked within the proper scope? |
| Remaining recovery proofs and attempts | Can any still be used for further actions? |
| Limited recovery session | Close, keep narrow scope, or transition through a fresh login step? |
| Existing sessions | Which sessions must be revoked due to factor loss or exposure? |
| Refresh tokens and trusted-device grants | Do they depend on factors or security state that just changed? |
| Backup methods | Retain, re-issue, or revoke based on what evidence and scope? |

Do not set a global `mfa_verified = true` flag for the entire account merely because an enrollment proof exists. Evidence has a specific purpose and timestamp; other sessions do not automatically inherit that trust level.

If issuing a new session after recovery, enforce corresponding session issuance and rotation policies, avoiding reuse of an old session identifier already known to another actor. An enrollment-only grant does not automatically escalate into a full-privilege session.

NIST requires notification when adding an authenticator via a mechanism independent of the binding transaction. In recovery design, such notification helps the account owner detect a change they did not perform. [Source: NIST SP 800-63B-4, Post-Enrollment Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#post-enrollment-binding).

Notifications should avoid secrets and include appropriate incident-handling guidance. Do not treat email delivery, opening, or clicking a notification as enrollment proof. If a "this wasn't me" reporting feature exists, its revocation or hold effect must be designed so it cannot become a sabotage tool via an easily leaked link.

Notification delivery failures should not reactivate a consumed authorization. Delivery jobs can be written to an outbox and retried per policy while preserving the committed activation outcome.

## 14. Clear Audits Without Copying Secrets

Observable events include:

```text
enrollment.created
enrollment.proof_failed
enrollment.proof_verified
enrollment.activation_committed
enrollment.cancelled
enrollment.expired
authenticator.revoked
```

Each event needs an internal correlation identifier, server timestamp, operation type, authorization source, and appropriate reason category. Never place TOTP secrets, OTPs, provisioning URIs, recovery tokens, or cookies into events.

For investigation, it must be possible to answer:

1. Which verification state did enrollment authority originate from?
2. Which pending authenticator was actually verified?
3. Did the proof belong to the current challenge and material version?
4. Who or which process activated the factor and handled old factors?
5. Was enrollment authority reused or were there competing attempts?
6. How were remaining sessions and proofs handled?

Aggregate metrics can track pending enrollment counts, expiration rate prior to verification, proof failures by reason category, state conflicts, and technical activation error rates. Use bounded labels; never use account IDs, credential IDs, or enrollment IDs as arbitrary labels.

If a system lacks telemetry, do not log raw WebAuthn responses or secrets to "make debugging easier." Restore observability while maintaining data minimization.

These events help reconstruct decisions; they do not replace the authoritative state store. A `proof_verified` event sitting in a queue does not allow ignoring that recovery was subsequently cancelled.

## 15. Example: Replacing TOTP After Losing a Phone

Suppose a user completed an approved recovery workflow and received authorization A to replace the exact TOTP factor reported lost.

```text
09:00:00  Create enrollment E and pending authenticator P1.
09:00:05  Display provisioning for P1 inside the limited recovery session.
09:01:00  User triggers re-configuration via permitted action.
09:01:01  P1 is cancelled; create P2 with a new secret and version.
09:01:10  Old tab submits a code valid for P1.
09:01:11  Server rejects because P1 is no longer the current pending record.
09:02:00  Current tab submits a code from P2.
09:02:01  Server verifies P2 and records replay-prevention state.
09:02:02  Transaction activates P2, consumes A, and writes audit/outbox.
09:02:03  Response is lost on the network.
09:02:05  Client retries the same operation.
09:02:06  Server returns the same committed result within the permitted context.
```

Only P2 is activated. P1 does not come back to life due to the old tab or because its code was once valid. Retries after commit do not create P3 and do not reopen authorization A.

If recovery was cancelled right before the 09:02:02 transaction, P2's cryptographic result is still insufficient to activate. Authoritative state checks determine whether completion is allowed to commit.

If the old factor is suspected exposed, handling it follows incident policy; do not wait for an OTP from the old factor to prove recovery authority. If it is merely a planned device swap, policy may retain the old factor until the appropriate milestone to reduce self-lockout risk.

Timestamps and identifiers in the example illustrate processing order only, not recommended deadline configurations.

## 16. Scenarios to Verify During Implementation

This table outlines verification requirements for an implementing system, not test results already executed in this lesson.

| Scenario | Property to Preserve |
| --- | --- |
| Unauthorized person creates a valid TOTP/passkey themselves | Cannot bind factor to account solely from the new factor's proof. |
| QR page loaded but user has not generated a code | Factor remains pending, unusable for login. |
| Valid code from old TOTP entered into new enrollment | Must not count as proof for the new secret. |
| Code with leading zeros or clock skew entered | Consistent format and window checks, no infinite auto-widening. |
| Two tabs use two different pending versions | Only proof for the current version applies. |
| Assertion uses a credential different from pending credential | Unverified credential must not be activated. |
| Response has wrong challenge, origin, or RP context | Rejected per corresponding WebAuthn verification step. |
| Client sends `verified = true` or alters account ID | Has no effect on authoritative server decision. |
| Pending material changes after cryptographic check ran | Version check blocks applying stale result. |
| Valid proof but authorization expired | Must not be activated. |
| Verify runs concurrently with cancel or revocation | Outcome follows protected commit order. |
| Multiple requests complete the same single-use authority | At most one activation outcome within permitted scope. |
| Commit succeeds but response is lost | Retry does not create a new factor or restore consumed authority. |
| Enrollment OTP replayed at login immediately after activation | Replay-prevention state preserved per policy. |
| Login attempted with still-pending credential/secret | Normal endpoints reject. |
| Target service receives duplicate activation command | Handled idempotently, no duplicate factor or side effects. |
| Recovery completes while old sessions remain | Session privileges handled per policy; no out-of-scope inheritance of enrollment proof. |
| Cleanup job or backup restoration runs | Must not revive cancelled/expired enrollments. |
| Inspecting logs, traces, notifications, and manual support | Never expose secrets, provisioning QR data, or bearer tokens. |

Enrollment proof has value when it connects approved enrollment authority to the exact newly verified authenticator and is consumed in a controlled state transition. Having a valid code or valid signature is only one link; account usage rights still depend on the entire recovery flow and related activation, revocation, and session decisions.
