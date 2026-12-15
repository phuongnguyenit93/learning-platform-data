# Authenticator Application Loss Recovery

The **Authenticator application loss** topic belongs to the **Authenticator Recovery** chapter.

Users may lose the ability to authenticate after deleting an app, resetting a phone, switching devices, or losing the device containing their authenticator app. They may still remember their password, yet no longer have the codes needed for the MFA step. A secure recovery process must enable authorized users to re-enroll an authentication factor without turning the claim "I lost my app" into a way to bypass MFA.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this scenario connects risk assessment, alternative evidence, single-use tokens, abuse prevention, and session controls. The goal is to restore appropriate authentication capabilities while handling the old factor that may still exist on the lost device or in a backup.

## 1. What Does Losing an App Mean?

An authenticator app is software that stores or uses authentication credentials. Depending on the mechanism, the critical data may be a shared secret key for generating OTPs, a private key for push notification enrollment, or credentials under another protocol.

| Scenario | What to Clarify | Initial Handling Direction |
| --- | --- | --- |
| App deleted but a protected backup exists | Does the backup contain the required credentials and remain accessible? | Restore via the official mechanism if conditions are met |
| Switching phones while still holding the old device | Can the user authenticate and perform a controlled transfer? | Use the factor management flow while valid authentication capability remains |
| Device reset, no backup | Keys or device registrations have been wiped from the device | Use pre-prepared recovery evidence or an appropriate support path |
| Phone lost or stolen | Could someone else access the factor, sessions, or backups? | Assess compromise exposure and prepare to revoke related factors |
| App still exists but OTPs are always wrong | Was the wrong account selected, is the clock skewed, or is an old copy being used? | Diagnose usage issues before treating it as factor loss |
| Push notification app stops working | Are the device registration or private key still valid? | Identify the re-enrollment mechanism for that factor type |

Reinstalling an app with the same name does not mean the old keys are restored. An app's sync account also does not guarantee that every authentication entry was backed up. Do not instruct users to wipe data or reset additional devices before understanding what data may still be recoverable.

A single app may hold OTPs, passkeys, or push confirmation capabilities. These types have different key models and recovery policies. This lesson uses **TOTP** as the primary example, while maintaining the principle that factor replacement must be based on proven authority.

## 2. Understanding TOTP Keys to Avoid Flawed Recovery

With TOTP, the app and the server share a secret key `K`. The app combines the key with a time-step counter to generate a short code. The concept can be represented as follows:

```text
counter = floor((currentTime - startTime) / timeStep)
otp = truncate(HMAC(K, counter)) mod 10^digits
```

This is a conceptual description; an actual implementation must use a verified TOTP component and an appropriate parameter set. The key point to remember is that **a short code is not the secret key**.

- A currently displayed code is not sufficient to recover a TOTP key under normal usage workflows.
- The fact that a code expires after a short interval does not mean key `K` also expires.
- If someone copies `K`, they can generate future codes until that credential is revoked.
- Restoring a backup containing the same `K` restores the ability to generate old codes; it does not automatically invalidate copies on a lost device.

TOTP can be generated when a phone is offline if the app still has the key and accurate time. An app losing network connectivity does not by itself prove that TOTP is lost. If the device's absolute time is wrong, codes may fail to match; changing the display time zone alone is usually not the cause if the absolute clock remains accurate.

Do not arbitrarily widen the time acceptance window to handle every wrong-OTP case. Accepting more time steps increases the number of codes that can be accepted at a given moment and must be evaluated alongside attempt budgets.

For TOTP, the server must be able to compute or verify codes from the key, via encrypted key storage or an appropriate key protection service. That key cannot be replaced with a one-way hash and verified in the usual way passwords are checked. Access to the key must be restricted; do not provide a feature to re-display the old key as a public recovery path.

## 3. Three Distinct Activities to Differentiate

### Restoring App Data

The user restores a valid backup and resumes generating codes for an active enrollment. The service side may not have changed any credentials yet. If the old device was lost and there is a risk the key can still be accessed on it, regaining login capability does not resolve that risk.

Use only official recovery paths, paying attention to backup account access permissions and protected data. Do not upload a seed or QR code to an untrusted "authenticator recovery" tool.

### Replacing the Authentication Factor

After being granted appropriate authority, the user enrolls a new key, proves the new app can generate codes, and revokes the old credential being replaced. This is an account security management operation, not merely installing software.

### Recovering Account Access

The user can no longer satisfy normal authentication and therefore must prove authority via a recovery mechanism. The outcome may be a scoped permission to replace the lost factor. It does not necessarily create a full session immediately.

If the user still has the old device and can authenticate, they should use the transfer or re-enrollment flow while holding valid authority. Do not route users to a weaker recovery branch merely because that branch takes fewer steps.

## 4. What Alternative Evidence Can Be Used?

The server must determine which forms of evidence were pre-registered or are permitted by policy before allowing factor replacement. A claim that a device was lost is risk assessment data, not proof of account ownership.

| Evidence or Context | Potential Value | Conditions and Limitations |
| --- | --- | --- |
| Registered independent factor, such as a still-usable security key or passkey | Proves authority via another factor | Check protocol, enrollment, assurance level, and recency of authentication |
| Pre-issued recovery codes | Proves knowledge of a backup secret | Single-use, sufficient entropy, scope-checked, and protected against concurrent use |
| Remembered password | Partial evidence for password-based accounts | Not sufficient on its own to disable MFA that was placed to protect the password |
| Active logged-in session | Provides context and may contain relevant authentication history | Cookies can be stolen; must evaluate time, authentication method, and session privileges |
| Verified email or phone number | Evidence of access to a channel | Trust level depends on the channel, recent changes, and takeover risk |
| Identity verification support workflow | Can handle total factor loss within product scope | Requires criteria, role separation, audit trails, and anti-social-engineering controls |

An old session should not automatically hold factor-replacement authority merely because it has existed for several days. If using a session as part of the basis, the server must obtain the authentication method and timestamp from trusted state; do not accept a client-asserted field claiming that MFA has been completed.

Evidence independence is critical. If the authenticator backup, recovery email, and session all depend on the same compromised cloud account, adding up signals does not produce assurance equivalent to multiple independent factors.

For high-entropy recovery codes, an appropriate hash verifier can be stored instead of plaintext codes. This is a different kind of secret from a short OTP. The system must protect the code list and consume each code atomically.

When a recovery code is accepted to authorize a flow, that code should be marked used and bound to the flow by design. Valid retries continue the same flow; do not restore the code to an unused state merely because the user reloaded the page or suffered a network interruption.

## 5. Risk Assessment for App Loss Scenarios

Data loss must be distinguished from the possibility that someone else has obtained the credentials:

- Deleting the app on a device still controlled by the user may be an availability issue.
- A misplaced, unlocked, or malware-compromised phone may involve exposure of keys, sessions, and email.
- Losing access to a backup account can affect multiple authentication entries simultaneously.
- Requests from an unusual device, location, or context must be evaluated alongside the account's security change history.

Decisions may include allowing continuation, requiring additional evidence, holding for review, or rejecting the current recovery branch. Do not turn a risk score into an absolute identity conclusion. Waiting periods also do not by themselves prove the claimant is the account owner.

Suspending the old factor immediately upon receiving an unverified request can cause denial of service: a stranger only needs to claim "lost authenticator" to lock the account owner out of logging in. If there is credible evidence of compromise and authority to take protective action has been established, the system may suspend or revoke early per policy. Those two cases must be clearly separated.

Do not temporarily disable MFA and rely solely on the password while waiting for the user to re-enroll. That gap may be the exact window an attacker uses to exploit a stolen password.

## 6. Scoped and Time-Bounded Recovery Flow

A process for replacing a lost TOTP can be described as follows:

```text
STARTED
    -> EVIDENCE_PENDING
    -> AUTHORIZED_FOR_REPLACEMENT
    -> NEW_AUTHENTICATOR_PENDING
    -> COMPLETED

At appropriate steps, it may transition to:
HELD, REJECTED, EXPIRED, or CANCELLED
```

Meaning of each phase:

1. **Start:** create a time-bounded flow record bound to the browser, account, purpose, and target factor to replace.
2. **Collect evidence:** verify backup codes, other factors, or permitted workflows; enforce attempt limits and account enumeration protections.
3. **Grant scoped authority:** once requirements are met, create a grant allowing only replacement of the specified authenticator.
4. **Prepare new factor:** generate a new key, display enrollment data over a protected channel, and hold it in a pending-confirmation state.
5. **Confirm and switch:** verify a code from the new app, update factor state, and consume the grant in a single consistent operation.
6. **Complete:** enforce session policy, revoke related grants, notify, and guide the user to review backup options.

If the process requires a long waiting period or support handling, issue a short-lived operational grant only after conditions are satisfied. Do not issue a short-lived token and then silently extend it repeatedly throughout the handling period.

An illustrative policy might set the self-service operation flow to 20 minutes, the factor replacement grant to 10 minutes, and the pending enrollment to 5 minutes. All sub-deadlines must remain within the validity conditions of their corresponding grant and flow. These numbers serve as examples; products must choose values based on actual risk and user experience.

## 7. Data and Constraints to Persist

The following conceptual model can be used:

```text
AuthenticatorCredential
  credentialId
  accountId
  type
  encryptedSecretRef
  status
  createdAt
  activatedAt
  revokedAt
  lastAcceptedTimeStep

AuthenticatorRecoveryFlow
  flowId
  accountId
  lostCredentialId
  purpose
  browserBindingRef
  evidenceDecisionRef
  accountAuthVersionAtAuthorization
  state
  expiresAt

RecoveryGrant
  grantId
  tokenDigest
  flowId
  allowedActions
  state
  expiresAt

PendingAuthenticator
  pendingId
  flowId
  encryptedSecretRef
  state
  attemptsUsed
  expiresAt
```

Recovery grants must be unpredictable, protected as secrets, and verified server-side. If using an opaque token, a digest of the high-entropy token can be stored for verification. If using a signed token, a consumption and revocation mechanism is still needed when single-use is required; a valid signature does not automatically prevent replay.

`allowedActions` may contain only the action to replace one specific factor. That grant does not implicitly allow changing email, phone number, password, all passkeys, or payment information. If multiple types of information must be recovered at once, policy must explicitly permit it and require corresponding evidence.

`accountAuthVersionAtAuthorization` helps detect whether the account's security data changed after the grant was issued. For example, if another flow just replaced a factor successfully, the old grant should not continue to apply against the changed state.

Flow and browser bindings do not automatically make a system immune to all forms of phishing. They serve to limit where and for what purpose the grant can be used, while evidence verification and risk assessment remain mandatory.

## 8. Enrolling a New Authenticator Without Premature Activation

The server generates a new key suitable for TOTP using a cryptographic random source and stores it in the `PENDING` state. Enrollment data, typically a QR code or setup string, contains the secret that allows generating future codes.

This data must be protected:

- Display only while the factor replacement grant is valid and bindings match.
- Use a protected transport channel; avoid caching sensitive content.
- Do not put the key or QR code into logs, page access URLs, analytics tools, or screenshots sent to support.
- Do not use an external QR generation service by passing the seed in the URL.
- Limit the lifetime of the pending enrollment and clean up data when cancelled or expired.
- Store the key server-side using appropriate encryption and access control mechanisms.

The user scans the data into the new app and enters a code to prove the app actually holds the newly issued key. **A code from the new app is not proof that the user was originally the account owner.** An attacker viewing a QR code they requested themselves can also generate the matching code. Authority to create and activate the enrollment must be independently verified beforehand.

Do not delete the old factor immediately upon displaying the QR code if doing so leaves the account without MFA. During a normal transfer, the old factor can be kept per policy until the new factor is confirmed, then transitioned consistently. If the old factor was already suspended with cause due to suspected compromise, the system must still enforce appropriate authentication requirements rather than downgrading the account to password-only.

If a QR code is regenerated with a new key, the previous pending enrollment data must be invalidated. Do not grant a fresh unlimited attempt budget on every regeneration.

## 9. Confirming and Replacing the Factor Atomically

The confirmation endpoint must check both the factor replacement grant and the new OTP. Checking that the TOTP is valid alone is insufficient.

The pseudocode below describes the processing contract, not a complete implementation:

```text
confirmReplacement(request):
    enforceIngressAbuseLimits()
    binding = resolveBoundRecoveryContext(request)

    atomicForAccount(binding.accountId):
        checkIdempotencyKeyAndBoundRequestFingerprint()
        loadAccountFlowGrantAndPendingAuthenticator()
        requireFlowAndGrantToBeValidForReplacement()
        requirePendingAuthenticatorToBelongToThisFlow()
        requireAllRelevantDeadlinesToBeValid()
        requireCurrentAuthVersionToMatchAuthorizedSnapshot()
        requireEvidenceDecisionToRemainAcceptable()

        reserveVerificationAttemptInAllRequiredBudgets()
        matchedStep = verifyNewTotpWithinAllowedWindow()

        if no step matched:
            persistFailureAndCommitConsumedAttempt()
            return rejectedResult()

        activateNewAuthenticatorWithReplayState(matchedStep)
        revokeExactlyTheOldCredentialAuthorizedForReplacement()
        consumeRecoveryGrant()
        markFlowCompleted()
        incrementAccountAuthVersion()
        invalidateConflictingRecoveryState()
        appendSecurityNotificationAndSessionActionsToOutbox()
        saveIdempotentCompletionResult()
        commit()

    return replacementCompletedReceipt()
```

Properties that must be guaranteed:

- Two concurrent requests cannot both consume the same recovery grant or both activate two enrollments outside policy.
- Failed verification attempts are still persisted; do not use exceptions that cause the transaction to roll back the attempt counter.
- If the update fails, do not return success and do not leave a half-applied outcome such as the old factor deleted while the new factor is inactive.
- The revoked factor is strictly the one authorized for replacement; do not arbitrarily delete other healthy security keys or passkeys.
- Repeated requests for the same operation return the appropriate result without creating new factors or grants. Reusing the same idempotency key with altered payload must be rejected.

TOTP replay-prevention state must be considered across the credential scope and related endpoints. If storing the accepted time step, that update must be consistent so a code cannot be reused against policy on a concurrent request or another endpoint. Do not assume that time-changing codes automatically solve all replay within the current time step.

For notifications or session revocation on external systems, an outbox supports execution and reconciliation after the transaction. It does not turn all external side effects into a single local transaction. When the grant or budget state store fails, do not skip checks to "help the user get in first."

## 10. Revoking Old Factors, Sessions, and Backup Options

When replacing a TOTP key due to exposure risk or loss of device control, the enrollment using the old key must be invalidated. If the old app is later restored from a backup, its codes must still be rejected because that enrollment has been revoked.

For push notification enrollments, the corresponding device key or registration must be handled, not just deleting a display name. For a device holding multiple factor types, revoking TOTP does not automatically revoke passkeys, sessions, or other registrations on the same device; each type must be evaluated according to evidence and permitted action scope.

After recovery, session policy may require:

- Revoking sessions or refresh tokens of the lost device and any sessions suspected of compromise.
- Requiring re-authentication with the new factor before sensitive actions.
- Invalidating recovery grants or pending enrollments that conflict with the new state.
- Replacing the backup code set if the old set may have been accessed, or per product re-issuance policy.

Incrementing `authVersion` only supports revocation if places using sessions or tokens actually check the version by design. A self-contained access token accepted completely offline does not automatically expire immediately just because a number in the database incremented. The checking mechanism, token lifetime, and acceptable enforcement latency must be clearly defined.

If issuing a new set of backup codes, make clear whether the old set remains valid or is replaced; in a replacement design, maintain only one valid set per policy and update consistently. Do not send the entire TOTP seed or backup codes via email as a default completion step.

Notifications via appropriate registered channels help users detect unauthorized changes. Do not send notifications solely to a channel newly added within the same process. Notifications must not contain seeds, OTPs, backup codes, or full recovery tokens.

## 11. Preventing Abuse Without Arbitrary Account Lockouts

An attacker who knows an email address can repeatedly open flows, guess backup codes, submit support requests, or exhaust quotas. Controls must cover evidence verification, grant issuance, and new factor enrollment.

Scopes that typically need management include account, evidence type, flow, request source, and service-wide. Account-scoped budgets must persist across browser switches, new flow openings, or choosing another branch targeting the same account takeover.

An illustrative budget of 5 enrollment OTP checks per flow can be applied, alongside cumulative account-level limits. Lifetimes and attempt counts must be chosen appropriately; do not mechanically apply the same rule to short OTPs and high-entropy recovery codes.

Restarting a pending enrollment, rotating QR codes, or resending requests must not reset broader-scoped limits. Store state server-side; counters or disabled buttons on the frontend are for user experience only.

Public responses must limit disclosing whether an account exists, whether TOTP is enabled, or how many backup codes remain. Once a sufficiently trusted context is established, the UI can provide more specific guidance. Processing timing, error codes, and notification behavior should also be considered to avoid account enumeration via side channels.

Do not revoke all sessions or disable valid factors merely because a series of unverified failed requests occurred. Responses should rate-limit the abused activity specifically while preserving a path for the authorized user.

## 12. When Support and Identity Verification Are Required

If no other factor, backup code, or policy-compliant channel remains, the user may need to go through a product-designed support workflow. Staff need evidence criteria, action authorization separation, decision audit trails, and elevated review mechanisms for sensitive accounts.

Easily known or leak-obtainable facts, such as name, date of birth, or a few public activities, should not by themselves be sufficient to bypass MFA. Urgency, a persuasive voice, or screenshots provided by the claimant also do not substitute for proper evidence.

If collecting identity documents or sensitive data, collect only what is necessary under service policy and protect access, retention, and processing. Do not assume every application needs the same document workflow or has legal identity verification capability.

A valid outcome of the process may be that recovery is not possible due to insufficient evidence. Do not invent a backdoor to guarantee everyone who asks can regain their account. Users should be informed of available options and the limitations of each.

## 13. End-to-End Walkthrough Example

Minh resets his phone, loses his TOTP app data, and has no usable backup. Minh still remembers his password and holds a pre-issued recovery code in a separate storage location. Suppose product policy permits combining these two pieces of evidence to replace the lost authenticator.

1. Minh opens the official page, selects lost authenticator, and starts a time-bounded flow `F1`.
2. The server verifies the password, checks the valid recovery code, and consumes the code atomically. Continuation authority is bound to `F1`.
3. After risk assessment, the server issues a grant solely for replacing the old TOTP `A1`, recording the account's current security version.
4. The server generates a new key, creates pending enrollment `P1`, and displays the QR code in a protected context. `P1` is not yet treated as an active factor.
5. Minh scans the QR code, enters one wrong code, and then enters the correct new code. The failed attempt is still counted; the valid code is verified alongside the grant and deadlines.
6. In the completion update, the system activates `A2`, revokes `A1`, consumes the grant, and increments the security version. MFA remains an account requirement.
7. The system enforces session policy, notifies of the change, and guides Minh to prepare appropriate backup methods.

Afterward, if an old backup is restored and continues generating codes from `A1`'s key, those codes cannot be used to log in. If another flow already replaced the factor before step 6, the version check must prevent the old grant from applying to the new state.

Contrast this with an attacker who only knows the password: they must not be allowed to enroll a new seed and then use an OTP from their own seed to prove account ownership. Scanning a QR code and generating a valid code only proves they hold the newly issued key, so prior authorization to replace the factor is the decisive boundary.

## 14. Scenarios to Verify During Implementation

| Scenario | Expected Outcome |
| --- | --- |
| User only reinstalls the app without restoring keys | Do not assume the old TOTP has returned |
| Wrong OTP due to clock skew or selecting the wrong account | Provide diagnostic guidance; do not automatically disable MFA |
| Only password provided without required evidence | Do not issue an authenticator replacement grant |
| Two requests use the same recovery code | At most one valid consumption per design |
| New enrollment request lacks proper authority | Do not display the seed or activate the factor |
| Claimant can generate an OTP from the new QR code | Still requires previously established replacement authority |
| Pending enrollment expires or is regenerated | Old pending data can no longer be activated |
| Two concurrent confirmation requests | No duplicate activation or reuse of the same grant |
| Account replaces a factor after grant issuance | Old grant is blocked or re-evaluated per policy |
| Factor replacement transaction fails | Do not return success or leave the account in an MFA gap |
| Backup containing a revoked old seed is restored | Codes from the old seed are rejected |
| Security version incremented while self-contained access tokens exist | Revocation behavior matches the documented enforcement mechanism |
| Unverified app-loss claim | Do not automatically suspend all of the victim's factors and sessions |
| Support or logs capture authentication data | Do not leak seeds, QR codes, backup codes, or recovery grants |

Recovery after authenticator loss must address both factor-replacement authority and key lifecycle. When evidence is verified upfront, the new enrollment is properly confirmed, and the old factor is consistently revoked, users can regain authentication capability while the system preserves account protection requirements.
