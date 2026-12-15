# Time Based Code Recovery — Recovering Authentication Capability With TOTP

## 1. What Does Time-Based Code Recovery Actually Mean?

Users often say "I lost my authenticator code" when switching phones, reinstalling the app, or seeing codes repeatedly rejected. Those situations have different causes and should not go through the same "turn off MFA" action.

**TOTP** (time-based one-time password) is a one-time code computed from a shared secret and time. Within the scope of this lesson, **time based code recovery** means restoring the ability to use a TOTP factor: fixing clock issues, restoring a valid backup, or replacing the authenticator when the secret or device is no longer secure.

There are three distinct objectives:

- Determine why the user cannot use current codes.
- Evaluate evidence permitting restoration of control over the authentication factor.
- Return the account to a state where it can authenticate securely, while revoking compromised permissions or secrets.

There is no feature to "retrieve yesterday's TOTP code" to keep logging in today. An old code is meaningful only within its corresponding time window and is not long-term recovery evidence.

This lesson focuses on TOTP in account recovery flows when a password, MFA, or device is lost. Nor can TOTP regenerate a passkey's private key; each authenticator type requires an appropriate recovery or re-enrollment workflow.

## 2. Understanding the TOTP Model Before Designing Recovery

The authenticator app and server share a long-term secret, called a **seed** or `K`. Both sides compute codes from the seed and the time-step index:

```text
T = floor((UnixTime - T0) / X)
TOTP = HOTP(K, T)
```

`X` is the time-step length, typically defaulting to 30 seconds; `T0` is typically the Unix epoch. This is the RFC 6238 model, distinct from HOTP which uses an event counter. [RFC 6238, Section 4](https://www.rfc-editor.org/rfc/rfc6238.html#section-4).

Key implications for recovery:

| Component | Role | Meaning During an Incident |
|---|---|---|
| Seed `K` | Secret generating the codes | If all secure copies are lost, a new factor must be enrolled |
| Time | Determines the current step | A wrong clock can cause codes to be rejected even when the seed is right |
| Algorithm parameters | HMAC function, digit count, time step | Restoring with wrong parameters can produce incompatible codes |
| Currently displayed code | Short-lived proof | Does not replace the seed and is not used as a long-term backup code |
| Server state | Factor active status, code usage history, attempt limits | Can cause a mathematically valid code to still be rejected |

The app can generate TOTP while offline if the seed and clock are accurate. Losing Internet connectivity does not cause the seed to disappear. However, clock synchronization or restoring from a backup service may require connectivity.

A short TOTP code does not allow users to feasibly reverse-engineer the seed when the system is designed properly. The server must not treat a few old codes, a screenshot of codes, or the account name shown in the app as sufficient proof to re-export the seed.

## 3. Classifying the Incident Before Replacing the Authentication Factor

| Scenario | Question to Clarify | Primary Handling Direction |
|---|---|---|
| App still has the right account entry, but codes are rejected | Are device time, selected account, and parameters right? | Diagnose and sync time within bounds |
| Just switched phones, still holds the safe old device | Can the user re-authenticate with the currently active factor? | Perform controlled migration or enroll a new seed |
| Reinstalled app, has a valid backup | Does the backup have the right seed and parameters? | Restore per the app's mechanism, then verify a code |
| Lost phone, unknown who might unlock it | Could the seed or sessions on the device be used? | Treat as an incident needing compromise assessment and factor replacement |
| No device, backup, or alternative factor remains | Is there any pre-established recovery evidence? | Go through identity recovery policy and new enrollment |
| Seed or enrollment QR was exposed | Are there copies controlled by someone else? | Revoke the old seed and issue a new seed |

Initial support steps should help the user check the right account entry, service name, and clock. Do not ask them to send currently displayed codes, QR codes, seeds, or backup codes via support email.

A label like "New phone" is descriptive data, not proof of an independent authenticator. If two devices are restored from the same seed, they can generate the same codes and the server generally cannot distinguish which device generated the code.

Swapping a SIM or keeping the same phone number does not automatically restore an authenticator app's seed. An app having a cloud backup feature also does not mean every account entry was backed up; that depends on the product's actual features, configuration, and state.

## 4. Clock-Skew Repair Branch: Restoring Code Usage While Keeping Verification Limits

### Device and Server Diagnostics

Users should check their OS date and time and use their device's trusted time synchronization mechanism. TOTP relies on absolute time; choosing a different display time zone does not break codes if Unix time remains right. Manually adjusting the clock to "chase codes" can introduce further skew.

The server also needs a synchronized clock. If many accounts begin failing simultaneously on one node, check time infrastructure before concluding every user lost their authenticator.

Do not take a `clientTime` field sent by the browser as the verification time. If an attacker could choose the time, they could ask the server to check codes belonging to steps disallowed by policy.

### The Verification Window Must Be Bounded

Suppose an illustrative configuration uses a 30-second step, accepting the current step and one previous step to accommodate latency. When the server step is `T`, the check set is:

```text
acceptedSteps = { T, T - 1 }
```

This is an illustrative choice, not a mandatory rule for every implementation. If using per-authenticator drift adjustment, drift must be bounded and established through a controlled procedure. RFC 6238 discusses transmission windows and bounded resynchronization; widening the window increases the attack surface. [RFC 6238, Sections 5.2 and 6](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2).

If a phone is 90 seconds ahead of the server in the configuration above, its code may belong to a future step outside the window. The normal handling is fixing device time, not enabling a mode that accepts any code within ten minutes across the entire account.

With a `d`-digit code and `w` checked steps, the number of values potentially accepted in one attempt can scale with `w`. In a simple model with nearly uniform values, the single-attempt guess probability is roughly `w / 10^d` when the code space is large; steps with colliding codes make the distinct value count smaller. Wider windows must be weighed alongside attempt budgets.

For codes belonging to step `[start, end)`, crossing into a new step does not necessarily cause the old code to be rejected immediately if policy still accepts one previous step. The 30-second countdown in the app and the server's verification window are two concepts to distinguish.

### Resynchronization Is Not Recovering a Lost Seed

An advanced resynchronization workflow may require additional evidence and multiple observations to confirm a token's skew. Do not scan an arbitrary time range for any caller and automatically save the first offset matching a code. When no seed remains on the device, changing an offset will not help the user generate codes again.

## 5. Backup Branch: Restoring a Seed Can Also Restore a Stolen Copy

Restoring an authenticator from a secure backup can bring the seed and parameters back to a new device. Afterward, the user needs to verify the right account and perform a verification step per policy.

However, backup does not automatically disable the old device's ability to generate codes:

```text
Old device holds K ──┐
                     ├── both generate codes from K and time
New device holds K ──┘
```

If the old device was lost or the seed may have been exposed, restoring the same seed on the new device does not revoke the copy on the old device. The system must allow replacing it with a new seed after sufficient recovery authority has been established.

Storing the same seed on two devices also does not provide two independent authentication factors. If the product requires multiple independent authenticators, separate enrollments with distinct secrets and distinct states should be managed according to system capabilities.

Backups containing seeds must be protected like long-term secrets. Encryption, unlocking, and recovery of the account storing the backup must be evaluated. If the cloud account holding the backup itself depends entirely on the very TOTP being lost, the user may hit a recovery dependency loop.

On the service side, a TOTP seed differs from a sent random OTP: a typical verifier needs access to the seed to compute the expected code, so it cannot keep only an irreversible hash. OWASP recommends encrypting seeds and not returning them after enrollment. [OWASP MFA Cheat Sheet, TOTP Seeds and Validation Window](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#totp-seeds-and-validation-window).

Encryption keys should be managed separately from application data, with restricted decryption permissions. Admin pages should not have a button to export the old seed for staff to resend to users. If users cannot restore a backup under their control, the proper path is recovering enrollment authority for a new factor per policy.

## 6. When the Authenticator Is Completely Lost: Establish Independent Recovery Authority

If the user cannot generate valid TOTPs, the system must determine what evidence is sufficient to permit factor replacement. Some pre-established sources may exist:

- Another active authenticator, such as a security key or passkey meeting policy.
- Pre-issued single-use backup codes stored securely.
- Pre-verified recovery channels or contacts, under an accepted combination of evidence.
- Controlled identity re-verification or support workflow, if the system has a basis to perform it.

No single option fits every account. Admin accounts or accounts with sensitive data require criteria matching their risk level. A reply email from a self-declared address, a few pieces of public information, or a screenshot of the authenticator app do not by themselves prove authority to change MFA.

If applying NIST SP 800-63B-4 at AAL2, the guidance outlines options such as two recovery codes from different methods; one recovery code combined with a single-factor authenticator bound to the account; or identity re-verification if prior identity proofing exists. All conditions of the standard must be evaluated; do not infer that any arbitrary email suffices to remove MFA. [NIST SP 800-63B-4, Recovery at AAL2](https://pages.nist.gov/800-63-4/sp800-63b.html#recovery-at-aal2).

An open session is a useful signal but may have been hijacked. Factor replacement should require re-authentication with a usable factor or an approved recovery decision. OWASP likewise treats changing MFA as a high-risk operation and advises against relying solely on the current session. [OWASP MFA Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

Backup codes used in this branch have their own lifecycle. They are not old TOTPs written down from last week. After successful use, the backup code must be consumed per policy; do not allow replay to open multiple authenticator replacement grants.

## 7. TOTP Replacement Grants Must Be Narrow, Time-Bounded, and Target-Bound

Once evidence meets requirements, the service can create a temporary grant to enroll a replacement TOTP. Call this grant `recoveryGrant`.

An illustrative data model:

| Field | Purpose |
|---|---|
| `grantId`, `tokenVerifier` | Identifier and secret token verifier of the grant |
| `accountId`, `tenantId` | Account and organization scope |
| `recoveryAttemptId` | Approved recovery attempt |
| `purpose` | For example `REPLACE_TOTP` |
| `targetFactorId`, `expectedFactorGeneration` | Factor and generation permitted to be replaced |
| `evidenceDecisionRef` | Evidence decision leading to grant issuance |
| `issuedAt`, `expiresAt` | Absolute validity interval |
| `state`, `usedAt` | State and successful usage timestamp |
| `flowBindingRef` | Binding to the recovery context permitted to continue |

A TOTP replacement grant does not automatically permit changing passwords, changing recovery email, deleting other passkeys, or accessing all account data. If multiple actions are needed, policy must grant each scope explicitly.

Grant TTL differs from TOTP's 30-second step. For instance, a grant may allow completing enrollment within five minutes, yet each new TOTP code is still checked only within the specified algorithm window. Five minutes is an illustrative application parameter, not a universal default TTL for all grants.

While the grant remains valid, the server must still check revocation, account state, and target factor generation. If the factor was already replaced by another flow, the old grant must not replace it again.

Protect grant tokens from logs, leaked URLs, and unnecessary scripts. If cookies are used for the flow, apply appropriate cookie and CSRF protections. An easily observable `grantId` does not replace a secret token or server-side authorization checks.

## 8. Enrolling a New Seed Using a Pending Confirmation State

Do not delete the old TOTP and let the user enter the account with only a password before they finish the new setup. The workflow must separate the pending state from the state usable for login.

```mermaid
stateDiagram-v2
    [*] --> RECOVERY_REQUESTED
    RECOVERY_REQUESTED --> EVIDENCE_VERIFIED: Evidence sufficient per policy
    EVIDENCE_VERIFIED --> PENDING_ENROLLMENT: Issue grant and new seed
    PENDING_ENROLLMENT --> COMPLETED: Confirm new code and switch atomically
    PENDING_ENROLLMENT --> EXPIRED: Enrollment or grant expired
    RECOVERY_REQUESTED --> REJECTED: Requirements not met
    PENDING_ENROLLMENT --> CANCELLED: Cancelled or risk detected
```

Specific steps:

1. Check that `recoveryGrant` is still valid and has purpose `REPLACE_TOTP` for the exact account.
2. Generate a new seed using a cryptographic random source and supported parameter set; do not reuse a seed suspected of exposure.
3. Persist a time-bounded `pendingFactor` bound to the grant and the factor generation being replaced.
4. Display the QR code or setup string to the user within the authorized enrollment session.
5. Require a TOTP code from the new authenticator to confirm the device received the right seed and parameters.
6. Activate the new factor, revoke the old factor, and consume the grant within the same consistent decision.
7. Send a security notification and handle related access permissions per policy.

Enrollment QR codes contain the secret or data that can derive the secret. Do not put QR codes into logs, session replay tools, or analytics. The setup page should use HTTPS, restrict caching, and avoid third-party resources that could read sensitive data. Never return the seed via account info APIs after enrollment completes.

**Entering the right code for the new seed only proves the submitter knows the new seed.** Because the system just provided that seed, this confirmation step does not replace prior identity evidence. If the QR-issuing endpoint fails to check the grant, an attacker can enroll their own device and enter a code they generated themselves.

When a pending enrollment expires, that record must not auto-activate. The user must restart under a still-valid grant or request a new grant. If re-issuing a seed while pending is allowed, revoke the previous pending seed and preserve the flow's attempt budget and absolute deadline.

## 9. Revoking the Old Device by Risk Level Without Arbitrary Account Lockouts

For planned migrations where the old device remains safe, the system can keep the old factor active until the new factor is confirmed. This avoids creating a window where the account has only a password.

For lost or stolen devices or exposed seeds, suspending the old factor before new setup finishes may be necessary, based on sufficiently credible evidence or an incident-response decision. During that interval, the account goes through a restricted recovery flow; do not open normal access merely to compensate for having disabled MFA.

An unverified report from someone who only knows the victim's email should not automatically delete an active factor. Otherwise, the recovery endpoint becomes a denial-of-service tool.

Also do not automatically restore the old seed when new enrollment fails if the old seed was marked compromised. Rolling back an enrollment transaction and revoking an exposed secret are distinct decisions. Rollback must preserve established security conclusions.

With multiple independent TOTP factors, policy must specify which factor is being replaced. Do not delete every other authenticator merely because a user lost one phone, unless incident assessment indicates they are no longer trustworthy either.

## 10. Replay Prevention Must Be Shared Between Login and Recovery

A valid code within the time window may still have already been used. RFC 6238 requires verifiers to reject subsequent uses after an OTP has been successfully verified. [RFC 6238, Section 5.2](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2).

One implementation option is storing `lastAcceptedStep` per authenticator and seed generation. When a code matches `matchedStep`, allow usage only if:

```text
factorState == ACTIVE
matchedStep is within the current window
matchedStep > lastAcceptedStep
```

Then update `lastAcceptedStep` atomically with the authorized action. Rejecting steps prior to the accepted step as well is a monotonic replay-prevention policy; its consequences when allowing clock skew or future steps must be understood.

For example, a code at step 100 is used to log in. Within that same step, a request reusing the code at the recovery endpoint must be rejected. If two endpoints store independent histories, the same evidence could be reused to mint additional grants.

Similarly, restoring the same seed on a new device is no reason to reset `lastAcceptedStep`. Two copies of the same seed must share the same logical replay-prevention state. Do not re-enroll the same seed under a different `factorId` and treat it as a brand-new secret.

When a new seed is activated, the code used to confirm enrollment must also be recorded under the single-use policy. If the user immediately tries to log in again with that same code, the system can require waiting for the next step or proceed via the properly scoped enrollment result; do not silently accept replay to make the UI more convenient.

The verifier must return the matched step, not just a `true` boolean. If multiple steps share the same code string due to coincidental collision, a consistent selection or rejection rule is needed; do not try to bypass used state by searching for a different match depending on the endpoint. This is a detail to verify when choosing a TOTP library.

## 11. Recovery Completion Transaction and Concurrency Handling

The following pseudocode illustrates consistency requirements, not an off-the-shelf library API:

```text
confirmReplacement(grantToken, pendingFactorId, submittedTotp):
    check format, source limits, and flow binding
    begin transaction

    lock account, grant, target factor, and pendingFactor
        in a consistent lock order
    verify grant is unused, unrevoked, and unexpired
    verify purpose, account, tenant, and target factor generation
    verify pendingFactor belongs to this grant and is unexpired
    verify appropriate shared failed-attempt budget

    read trusted server time after waiting for locks
    compute allowed steps from fixed configuration
    verify submittedTotp against pending seed using verified library

    if invalid:
        increment failure counter
        commit counter changes before returning error
        do not activate new factor

    re-verify deadlines and window at decision point
    record consumed TOTP step
    activate new factor
    revoke designated old factor
    mark grant and recovery attempt completed
    update security version per policy
    persist notification event in outbox within same transaction
    commit

    return success only after commit
```

If code verification runs outside the transaction to avoid holding locks during slow decryption, on update it must re-verify that the seed, generation, state, time, and related conditions have not changed. A result computed from a stale snapshot must not override a revocation that already occurred.

Two concurrent requests must not both activate two replacement factors from one grant. This can be achieved via locking, conditional versioned updates, and appropriate data constraints. Two different recovery attempts must also check the same target factor generation so a later completion does not overwrite an existing result.

If the transaction committed but the response was lost, retries should return the completed recovery state to the rightful caller rather than creating a new grant or seed. Idempotency must not allow reusing an OTP to create additional side effects.

Code-entry errors should not roll back the failure counter. Beyond per-pending-factor counters, account-level or time-window limits are needed so reopening enrollments does not yield an unlimited code-guessing budget.

## 12. Java Example for Determining the Time Step

In Java, `Instant` represents an absolute point in time and `Clock` decouples the time source from logic. The function below only computes the time step with `T0 = 0`; it is not a complete TOTP verifier:

```java
import java.time.Clock;
import java.util.Objects;

public final class TotpTimeStep {
    private final Clock clock;

    public TotpTimeStep(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public long currentStep(int stepSeconds) {
        if (stepSeconds <= 0) {
            throw new IllegalArgumentException("stepSeconds must be positive");
        }

        long epochSeconds = clock.instant().getEpochSecond();
        if (epochSeconds < 0) {
            throw new IllegalStateException("Unsupported time before Unix epoch");
        }

        return Math.floorDiv(epochSeconds, (long) stepSeconds);
    }
}
```

Use `long` for the time-step counter; do not squeeze Unix time or step indices into a smaller type for storage convenience. `Clock.systemUTC()` does not automatically fix the OS clock; verification nodes still require synchronization and monitoring.

Do not compute steps from a timezone-less `LocalDateTime`, a browser-declared timestamp, or a rounded timestamp string. When verifying inside a transaction that may wait on locks, the time source should reflect the chosen decision point rather than holding onto a timestamp from the start of the request.

HMAC computation, truncation, leading-zero handling, and parameter compatibility should use an appropriate library verified against standard test vectors. The step-calculation function above does not replace factor state checks, replay prevention, or recovery policies.

## 13. Sessions, Backup Codes, and Notifications After TOTP Replacement

Replacing the old seed does not automatically invalidate previously issued sessions. If an attacker holds a refresh token or session on the lost phone, they can continue accessing the account even without generating new TOTPs.

Policy must decide related impacts:

| Resource | Potentially Needed Handling |
|---|---|
| Old TOTP seed | Revoke per replacement outcome or incident decision |
| Sessions and refresh tokens on lost device | Revoke when identifiable, or broaden scope based on risk |
| Other account sessions | Require re-authentication or revoke if signs of compromise exist |
| Remembered-device cookies | Invalidate or re-evaluate trust level |
| Other grants, pending enrollments, and recovery requests | Cancel authorities no longer permitted to proceed |
| Backup codes | Evaluate replacing the code set if potentially exposed with the device |

Incrementing `securityVersion` only works if authentication layers actually enforce that version. For self-contained access tokens, an appropriate revocation mechanism, version check, or lifetime is needed; updating one database column alone does not guarantee all services stop accepting old tokens immediately.

If issuing a new set of backup codes, display them over an authorized channel, protect stored data, and instruct users to keep an independent copy. Do not send all codes together with the new seed in a plain email for "easy recovery next time."

Factor change notifications should be sent to trusted notification addresses per policy, stating the timestamp and how to report unauthorized activity. Never include seeds, QR codes, or active codes. Notifications aid fraud detection but do not replace authorization checks prior to replacing an authenticator.

## 14. Practical Scenarios and Behavioral Criteria

### Phone Runs Fast While the User Still Holds the Right Seed

A user sees all codes rejected after manually adjusting the clock. The app still has the right account entry, and the system records no factor changes.

The handling direction is checking device and server clocks, restoring trusted synchronization, and trying a code within the normal window. Do not reset MFA immediately, do not widen the window system-wide, and do not clear replay history just to accept the submitted code.

### Phone Lost but Backup Remains Restorable

The user restores the app on a new phone and can generate codes again. That proves the backup contains the seed, but does not stop the copy on the lost device from working.

The flow must assess the risk of the old device being accessed. When unauthorized seed usage is a risk, establish replacement authority, enroll a new seed, revoke the old seed, and handle related sessions. Reinstalling the app on a new phone is not a revocation measure.

### Attacker Has the Password and an Open Session

An attacker visits the settings page, selects "lost authenticator," and requests a new QR code. If the system issues a QR code merely because the session is valid, they can bind their own seed to the account.

The design must check authenticator replacement authority, require re-authentication or an appropriate recovery decision, and scope the grant's purpose. A TOTP code from the new QR code only confirms the newly issued seed; it does not verify that the seed recipient is the account owner.

### Behavioral Criteria to Verify During Implementation

| Scenario | Expected Outcome |
|---|---|
| Code belongs to current step, right seed, unused | Accept if other conditions are met |
| Code lies outside configured window | Reject; do not auto-widen the window |
| Browser sends time differing from server | Does not alter the set of permitted steps |
| Code used at login is replayed at recovery endpoint | Reject replay |
| Two verification requests with same code, same seed version | At most one successful effect per single-use policy |
| Backup of same seed restored on new device | Does not reset used-code history |
| Caller knows `grantId` without valid token | Cannot view QR or enroll replacement |
| Pending factor expired | Cannot be activated |
| Right code for new seed submitted without valid grant | Cannot replace factor |
| Two grants targeting same old factor generation | Completed result is not overwritten by the remaining flow |
| Duplicate request after commit due to lost response | Return completed state for the exact context; do not create a new seed |
| Multiple wrong evidence submissions then reopening flow | Account-scoped anti-abuse budget still enforced |
| Old seed exposed even though user changed password | Old seed must still be revoked separately |
| New enrollment cancelled during a confirmed incident | Do not auto-restore old factor already deemed compromised |
| TOTP replaced while old access token remains unexpired | Token acceptance decision must follow actual session management enforcement |

Useful operational events include per-node TOTP failures, detected clock skew, factor replacement requests, issued grants, expired pending enrollments, and completed replacements. Use controlled event identifiers and avoid logging TOTP codes, seeds, QR data, or recovery tokens.

Safe TOTP recovery starts by determining whether time synchronization was lost or the secret was lost. Fixing the clock resolves the first branch; recovery evidence and new seed enrollment resolve the second branch. Both branches must preserve attempt limits, replay prevention, and access control across the entire account.
