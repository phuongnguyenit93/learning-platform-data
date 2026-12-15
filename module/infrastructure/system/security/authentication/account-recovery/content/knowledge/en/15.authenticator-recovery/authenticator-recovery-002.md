# Authenticator Seed Replacement: Replacing the Authenticator Application Seed

## 1. Replacing a Seed Means Replacing a Long-Term Authentication Secret

A TOTP-generating app typically holds a secret shared with the server, called a **seed** or **shared secret**. From that secret and the current time, both sides compute codes to compare. The seed is not the six-digit code displayed on the screen.

When a user loses a phone, suspects a setup QR code was exposed, or needs to move to a new device, the system may need to **replace the seed**: generate a new secret, bind it to the account through an authorized workflow, confirm the new device works, and terminate verification using the old secret.

The scope of this lesson is symmetric-secret authenticators, primarily TOTP. Passkeys use a different public-key mechanism; replacing a TOTP seed does not recover a lost passkey private key.

It is necessary to distinguish operations that are easily lumped together as "authenticator recovery":

| Operation | Does the Seed Change? | Security Consequence |
| --- | --- | --- |
| Copying the old seed to a new phone | No | The old device or copy can still generate codes |
| Restoring an app backup containing the old seed | No | Restores code-generation capability; does not eliminate prior copies |
| Replacing with a new seed | Yes | Can terminate verification with the old seed if the server disables it properly |
| Rotating the server-side seed storage encryption key | Not necessarily | Protects stored data; does not automatically change the secret inside the authenticator |
| Enrolling an additional authenticator | Creates a separate binding per design | Does not mean the authenticator needing replacement has been revoked |

**Renaming a device or redrawing a QR code from the old seed is not seed replacement.**

RFC 6238 requires a distinct secret per prover and describes TOTP based on HOTP with a time factor. See [RFC 6238, Sections 3 and 4](https://www.rfc-editor.org/rfc/rfc6238.html#section-3). In this design, a new authenticator binding is issued an independent new seed.

## 2. Identify the Situation Before Choosing Replacement Order

### Switching Devices While the Old Device Remains Trusted

Lan can still use her old authenticator and wants to switch to a new phone. The system can require appropriate re-authentication, generate a new seed in a pending state, and only switch the active binding once Lan confirms with a code from the new device.

This approach reduces the risk of self-lockout if Lan opens the setup page without completing the QR scan.

### Device Lost or Seed Suspected Compromised

If a phone was stolen or the setup QR code was photographed, keeping the old seed active while waiting for the user to finish setup may leave an access path open to someone else.

In this situation, after sufficient verification authority or an authorized incident-response decision is obtained, the system may need to revoke the old authenticator immediately and then allow new enrollment via a scoped recovery grant.

A public claim merely saying "I lost my phone" is not enough to disable any account's authenticator. Doing so would allow an attacker to cause denial of service for the account owner.

| Situation | Illustrative Order | If New Setup Is Abandoned |
| --- | --- | --- |
| Old device still trusted | Issue pending seed → confirm new → replace and revoke old | Pending seed expires; old binding stays active |
| Old device lost or suspected exposed | Verify authority → revoke old per policy → issue and confirm new | Do not auto-restore old seed; proceed via remaining trusted methods |
| Insufficient claimant evidence | Complete verification before granting replacement authority | Do not issue a seed and do not change state from claims alone |

The common rule is that issuing a new seed must be authorized. The timing of old-seed revocation depends on the risk situation.

## 3. Authorize Authenticator Replacement Before Issuing a Seed

Replacing an authenticator is an action that can transfer account control. An active session may not be sufficient, because that session could be stolen.

OWASP recommends re-authenticating when changing MFA factors, evaluating risk, and notifying of changes through appropriate channels; do not rely solely on an open session. See [OWASP Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

There are two common authorization paths:

- **User still has a sufficiently strong authentication method:** re-authenticate using a method currently accepted for authenticator replacement.
- **User lost the needed method:** go through the designed recovery workflow, such as using backup codes, a remaining independent authenticator, or other appropriate verification.

Do not create a loop forcing someone who lost their authenticator to enter a code from the very device they lost. Also do not downgrade the requirement to "just knowing the email" or sending a code to a newly declared phone number.

NIST distinguishes post-enrollment authenticator binding from recovery when control of required methods is lost. See [NIST SP 800-63B-4, Post-Enrollment Binding and Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#post-enrollment-binding). Specific requirements must match the assurance level targeted by the system.

### Single-Purpose Recovery Grants

A seed replacement grant may be bound to:

- The account being recovered.
- The old authenticator permitted to be replaced.
- The verified recovery session or context.
- The evidence type and verification timestamp.
- Allowed actions, expiration, and consumption status.
- The account's security version at grant issuance.

This grant permits preparing and confirming one new authenticator. It does not implicitly allow reading account data, changing email, deleting other passkeys, or full-privilege login.

If a backup code is used to issue a recovery grant, that code must be consumed as single-use. Do not wait until the end of setup to mark the code used if during that interval the code could still open multiple independent flows.

## 4. Distinguish Claimant Authority From Ability to Use the New Seed

Two questions must be checked separately:

1. Is the acting party authorized to replace an authenticator on this account?
2. Can the new device generate codes from the pending seed?

A valid TOTP code from the new device only helps answer the second question. Anyone who reads the new seed can generate codes for that seed. Therefore, letting someone scan a QR code and enter a valid OTP does not by itself prove the scanner is the account owner.

Conversely, a user who has verified their identity but has not yet scanned the new seed may not yet have a working authentication device. If the server activates immediately upon generating the QR code, the user could lose their login path if the app failed to save the seed.

The design must connect both proofs within the same controlled context:

~~~text
Valid authenticator replacement grant
        +
Confirmation code from the exact pending new seed
        +
Risk check and unexpired valid state
        =
Permitted to complete authenticator binding replacement
~~~

An account name or authenticator ID sent by the browser does not replace server-side ownership checks.

## 5. State Model for Pending and Active Seeds

An illustrative model uses these states:

| State | Meaning | Usable for Normal Login? |
| --- | --- | --- |
| PENDING | Seed issued for an authorized setup operation | No |
| ACTIVE | Seed confirmed and accepted by policy | Yes, in corresponding authentication flows |
| REVOKED | Binding has been revoked | No |
| EXPIRED | Pending setup expired | No |
| CANCELLED | Pending setup cancelled or superseded | No |

Sequence diagram for switching devices while the old authenticator remains trusted:

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant V as Authenticator Store
    participant A as New App

    U->>R: Request authenticator replacement
    R->>R: Verify re-authentication and replacement authority
    R->>V: Create new PENDING authenticator
    R-->>U: Present seed via QR or manual entry
    U->>A: Scan or enter seed
    A-->>U: Generate TOTP from new seed
    U->>R: Submit confirmation code with setup context
    R->>R: Verify pending seed, grant, and deadline
    R->>V: Atomically: new ACTIVE, old REVOKED, complete grant
    R-->>U: Authenticator replacement succeeded
~~~

Invariants of the model:

- A PENDING seed is checked only at the setup confirmation endpoint and never enters the login seed set.
- A candidate belongs to only one account, one replacement grant, and one purpose.
- Confirming a candidate for account A must not replace an authenticator of account B.
- Completing replacement must not unintentionally leave the old binding active.
- Cancelling or expiring a candidate must not create new access privileges.
- Never automatically switch an account into MFA-exempt mode merely because a seed is being replaced.

If multiple independent authenticators are supported, the replacement operation must identify the exact old binding. Do not revoke all of an account's authenticators merely because the UI says "replace phone," unless that action was explicitly authorized.

## 6. Generating Independent New Seeds and Storing Them Properly

### Generating Secrets With a Cryptographic Random Source

A new seed should not be derived from an email, username, timestamp, phone number, or predictable string. Nor should the old seed be reused with only a renamed label.

The Java example below only illustrates generating 20 random bytes:

~~~java
import java.security.SecureRandom;

SecureRandom secureRandom = new SecureRandom();
byte[] newSeed = new byte[20];
secureRandom.nextBytes(newSeed);
~~~

20 bytes equals 160 bits. RFC 4226 recommends a 160-bit secret length for HOTP. See [RFC 4226, Section 4, Requirement R6](https://www.rfc-editor.org/rfc/rfc4226.html#section-4). When selecting TOTP parameters, ensure compatibility with supported algorithms, libraries, and authenticator apps.

The Java snippet does not include storage encryption, QR issuance, access control, or lifecycle management. Do not reuse a fixed seed from documentation examples across multiple accounts.

### Seeds Cannot Be Stored Like Password Hashes

For standard TOTP, the server needs the shared secret or a cryptographic service capable of performing computations with that secret. Keeping only a one-way hash of the seed does not allow the server to compute the corresponding codes.

A storage design may use:

- Encrypting the seed with an appropriate integrity-authenticated mechanism.
- Managing encryption keys separately via KMS or key-protection infrastructure.
- Restricting which components have decryption permissions.
- Binding ciphertext to the enrollment context to prevent swapping seeds across accounts.
- Storing algorithm, code length, and time parameters as consistently managed data.

Base32 is merely a byte encoding for provisioning to apps; it does not encrypt the secret. Anyone holding the full Base32 string may be able to clone the corresponding authenticator.

Audit data typically needs only the binding ID, version, status, and change timestamp. There is no need to store plaintext copies of the seed in history.

## 7. Provisioning Seeds via QR Without Creating Uncontrolled Copies

Setup QR codes typically represent data for the app to receive the seed and associated parameters. Because they contain a long-term secret, these QR codes must be protected far more strictly than ordinary UI images.

A seed provisioning approach has these constraints:

- Display only after verifying authenticator replacement authority.
- Each setup has its own candidate ID and expiration.
- The viewer can access only the candidate belonging to their own context.
- Generate the QR code inside a controlled component; do not send the seed to a public QR image service.
- Do not write the seed, QR data, or full provisioning URI into logs, analytics, session replay, or error reports.
- Do not put the seed in navigation URLs, query strings, or resources accessible via browser history and referrer headers.
- Sensitive responses use appropriate cache policies, such as `Cache-Control: no-store`.
- After completion, cancellation, or expiration, the UI must stop serving that candidate's seed.

Manual seed entry paths require protection equivalent to QR codes. Do not expose a "view current seed again" endpoint merely to help users switch devices faster.

### Page Reloads and Generating New QR Codes

Reloading the page should not accidentally create a new candidate while the user has just scanned the previous candidate. You may resume a still-valid candidate within the same authorized session, or require an explicit action to cancel and regenerate.

If the user chooses "generate another QR code," the previous pending seed must be cancelled per policy. Prompt the user to scan the latest code and reject the superseded candidate.

Candidate expiration and replacement grant expiration are two separate limits. Having an unexpired pending seed does not allow completion if the replacement grant has been revoked or requires re-verification.

If manual seed copying is allowed, help users understand this is a secret used to generate codes. Do not email seeds or ask users to read seeds aloud to support staff.

## 8. Confirming the New Device Against the Exact Candidate

When the user scans the QR code, the new app computes TOTP from the provisioned seed. The server receiving the confirmation code must know exactly which candidate it is verifying.

Do not use logic that "tries the code against every seed on the account; if any seed matches, activates the new seed." A code from the old authenticator does not confirm the new candidate.

Verification steps include:

1. Obtain the account and replacement grant from the server-authenticated context.
2. Verify the candidate belongs to that grant and is in `PENDING` state.
3. Check the expiration of the candidate, replacement grant, and evidence freshness.
4. Verify the code format matches the stored parameters.
5. Verify the code against the candidate's seed and configured time window.
6. Record the result, used time step, and attempt budget.
7. Activate only if all business conditions remain valid.

Codes must be handled as strings to preserve leading zeros. Do not trust parameters such as algorithm or code length sent by the client to widen acceptance conditions.

### Time Window and Replay Prevention

Device clocks can drift. The server needs a bounded verification window policy and guidance for checking device time when needed. Do not arbitrarily widen the window until a code happens to match.

RFC 6238 requires rejecting subsequent uses of an already successfully verified OTP. See [RFC 6238, Section 5.2](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2). In this design, the activation confirmation code is also recorded with its corresponding time step to prevent immediate reuse within the same verification mechanism.

If an app only stores the "last OTP" without tying it to the credential and time step, replacing a seed can easily corrupt replay-prevention scope. State must belong to the specific authenticator binding.

Attempt counts must be limited both per candidate and across the account or overall operation. Generating more QR codes must not become a way to obtain unlimited code-guessing attempts.

### If Additional Confirmation Codes Are Desired

A product may require an additional code in the next time step to verify operational capability. This is a design choice, not a universal requirement for every seed replacement flow.

If applied, explain waiting for the code to rotate, keep the replacement grant valid, and continue enforcing attempt limits. Do not treat two codes from the same seed as two independent authentication factors.

## 9. Completing Replacement via an Atomic State Transition

The most sensitive point is when the new seed becomes `ACTIVE` and the old seed loses authentication authority.

In a planned device transfer, changes must be performed consistently:

- The new candidate transitions to `ACTIVE`.
- The designated old authenticator transitions to `REVOKED`.
- The replacement grant is marked completed.
- Replay-prevention state for the confirmation code is recorded.
- Security version and related data are updated.
- Notification events are durably persisted.

The pseudocode below illustrates responsibilities, not a complete implementation:

~~~text
completeSeedReplacement(flow, operationId, candidateId, submittedCode):
    requireRequestProtection(flow)
    enforceReplacementRateLimits(flow, operationId)
    validateCodeFormat(submittedCode)

    atomically:
        operation = loadOperationForUpdate(operationId)
        requireAuthorizedFlow(operation, flow)
        requireUnexpiredAndUnused(operation)

        account = loadAccountForUpdate(operation.accountId)
        requireExpectedSecurityVersion(operation, account)

        candidate = loadCandidateForUpdate(candidateId)
        requirePendingCandidateOfOperation(candidate, operation)
        requireUnexpired(candidate)
        requireAttemptBudget(candidate, operation)

        result = verifyCandidateTotp(candidate, submittedCode)
        recordAttemptDurably(candidate, operation, result)

        if result is invalid or alreadyUsed:
            persistRejectionWithoutActivation()
            return CANNOT_CONFIRM

        oldAuthenticator = loadReplacementTargetForUpdate(operation)
        requireExpectedTargetState(oldAuthenticator, operation)

        activateCandidateWithUsedStep(candidate, result.timeStep)
        revokeTargetIfStillActive(oldAuthenticator)
        completeOperation(operation)
        advanceAccountSecurityVersion(account)
        invalidateConflictingPendingOperations(account)
        persistRequiredSessionRevocationState(account, operation)
        appendNotificationToOutbox(operation)

    return REPLACEMENT_COMPLETED
~~~

"Atomically" can be achieved with transactions and locks or appropriate conditional updates. It is not necessary to hold locks while the user scans the QR code.

Failed attempts must still be saved. If returning errors via exceptions causes the transaction to roll back the counter, attempt limits will fail to work properly.

In cases where a lost device was already revoked beforehand, the completion operation must accept the old state already recorded in the operation. Do not re-activate the old seed merely to force the model through an "ACTIVE then REVOKED" branch.

### Handling Two Tabs Replacing the Seed Concurrently

Two tabs may open two replacement operations at once. If both use stale data and write sequentially, the later completion could overwrite the result the user just confirmed.

One option is allowing only one active replacement operation per target at a time. Whichever approach is chosen, verify expected version or state on commit. Stale operations must be rejected or restarted under control.

### Handling Lost Responses

The transaction may have committed while the browser never received the response. Resending the same request must not issue another seed, complete a different operation, or consume another grant.

Result lookup can be supported using the bound session and operation ID. The returned result need only indicate that the operation completed; do not re-display the seed or grant a full session merely because an operation ID is present.

## 10. Revoked Old Seed Means the Server No Longer Trusts the Old Binding

After replacement, the old phone can still display codes. The phone app does not need to contact the server to keep computing TOTP from the seed it holds.

The server cannot guarantee deletion of every seed copy from the old device, QR screenshots, or external backups. What the system can enforce is ceasing to use that seed for verifying the revoked binding.

Therefore:

- Never reuse an old seed in a new candidate.
- Do not automatically revert to the old seed when the user struggles with the new setup.
- All authentication nodes must honor revocation state.
- Caches or lagging replicas must not continue accepting old bindings contrary to system guarantees.
- Backup data restoration procedures must reconcile revocation state to avoid resurrecting old credentials.

If the architecture includes caches, design invalidation and version checking strong enough for the committed assurance level. Merely emitting an async message without knowing which nodes still trust the old seed can leave an authentication gap.

### Do Not Test Revocation by Comparing Two OTP Strings

You cannot conclude that seed replacement failed merely because at one moment the old and new phones display the same six digits. Two different secrets can produce the same short code value.

Similarly, a string read by the user from the old phone may coincidentally match a valid code for the new seed. The server verifies the submitted value under the new binding; it cannot tell from the digit string alone which device generated it.

What must be demonstrated in design is that **the old seed and old credential are no longer included in permitted verification paths**, rather than promising that every digit sequence ever appearing on the old device will be rejected.

## 11. Sessions, Refresh Tokens, and Remembered Devices Need Separate Handling

Replacing a seed only changes how authentication evidence is generated in corresponding checks. Previously issued sessions may remain valid unless the system has another mechanism.

Therefore, determine:

| Component | Decision Needed |
| --- | --- |
| Lost device's session | Must it be revoked immediately when loss of control is established? |
| Other active sessions | Keep or require re-authentication depending on risk situation? |
| Refresh tokens | Should new tokens still be issued after the replacement time? |
| MFA-remembered browsers | Should they continue skipping the MFA step? |
| Open recovery grants | Which grants must be consumed, cancelled, or re-verified? |
| Other candidates | Should they remain valid after the security version changes? |

Clearing cookies on the current browser does not revoke sessions sitting on another device. For self-contained tokens, replacing a seed also does not automatically invalidate token signatures.

Depending on the architecture, the system can use a session store, security version, revocation mechanism, or token lifetime combined with server-side checks. Clearly state when revocation takes effect; do not call it immediate revocation if in reality it waits for tokens to expire.

If the recovery flow uses a scoped session, after seed replacement that session retains only its designed privileges. Granting a normal login session requires satisfying authentication policy and creating or rotating the session identifier appropriately, avoiding implicit privilege escalation.

There is no need to force a password reset merely because a user performed a planned phone replacement, unless there is a specific reason or policy. Conversely, if there are signs of account compromise, the scope of remediation may need to cover more methods and sessions than just one seed.

## 12. Backup Codes, Notifications, and Failures During Replacement

### Backup Codes Have Their Own Lifecycle

Replacing a TOTP seed does not automatically change the contents of previously issued backup codes. The system must decide whether the old code set remains appropriate for the current risk level.

If secrets are suspected of being copied, the old code set may need to be revoked and a new set issued once conditions are met. If simply switching devices in a well-authenticated flow, policy may differ.

Do not issue and store backup codes the same way as TOTP seeds. Backup codes are typically verified via a one-way representation and consumed upon use; TOTP seeds serve to compute codes across many time steps.

If issuing new backup codes, users must be guided to store them appropriately, avoiding keeping them solely on the very device that just became a single point of failure.

### Change Notifications Without Secrets

A notification may state:

- When the authenticator was replaced.
- Device name or binding in a way that avoids excessive disclosure.
- Which sessions or methods were revoked.
- How to report if the user did not perform the action.

Do not send seeds, QR images, or backup codes in notifications.

If the system uses an outbox, the notification event is recorded alongside the business change and then delivered with retries. Email delivery failure must not cause the server to re-activate the old seed. Monitor notification failures as a separate operational issue.

### Expired Candidates or Failing Cryptographic Services

If a candidate expires before confirmation, do not activate it from a late-arriving code. The user must proceed per guidance, potentially re-verifying before creating another candidate.

If KMS or verification components are unreachable, do not fall back to an MFA-bypass mode to "let the user in first." Maintain consistent state and provide an appropriate continuation path.

If the old seed was already revoked due to suspected exposure, a failure in new setup is not grounds to restore trust in the old seed.

## 13. Practical Scenarios and Common Design Mistakes

### Planned Device Transfer

Lan re-authenticates using an accepted method, opens setup on the real service, and scans the new seed onto her new phone.

If Lan closes the page before confirmation, the candidate expires and the old phone remains usable under the device-transfer policy. Once Lan completes confirmation, the service swaps the binding and stops verifying with the old seed. Independent methods not targeted for replacement are retained according to their policies.

### Lost Phone With an Independent Method Remaining

Minh loses the phone containing TOTP but still has a valid passkey on another device. If that passkey satisfies the action requirement, the system can use it to authorize seed replacement.

The old device is revoked according to the loss-of-control assessment. Minh sets up and confirms the new seed using a scoped grant. Whether sessions on the lost phone remain valid must be handled additionally; do not assume revoking the seed resolved everything.

### All Methods Lost

Ha no longer has an authenticator, backup codes, or an independent method. The system must follow an authorized recovery workflow. Support staff do not ask Ha to send the old QR code, do not issue a seed to an untrusted new address, and do not treat answering public information as sufficient proof.

If sufficient basis is lacking, seed replacement authority cannot be granted. The difficulty of this scenario is why backup methods must be prepared before an incident occurs.

| Design Mistake | Consequence | Remediation |
| --- | --- | --- |
| Re-displaying the old seed for the user to scan | Preserves all old copies | Issue an independent new seed when replacement is the goal |
| Activating immediately when creating the QR code | Can switch to a device that has not finished setup | Keep `PENDING` until confirmed |
| Accepting a code from any seed on the account | Fails to prove the new candidate works | Check the exact pending seed of the operation |
| Allowing MFA changes with only a session | Stolen sessions can swap factors | Re-authenticate or complete an appropriate recovery workflow |
| Accepting both old and new seeds without bounds | Leaves unintended access paths | Enforce explicit states and replacement targets |
| Storing seeds in Base32 and calling it encrypted | Readable data enables cloning the authenticator | Protect seeds with cryptography and key management |
| Updating data on only one node | Other nodes may still trust the old credential | Synchronize and enforce revocation state |
| Setting an MFA-bypass flag during recovery | Opens a control-bypass path | Use action-scoped recovery grants |

Complete seed replacement comprises four interconnected responsibilities: **authorizing the right person, generating and protecting a new secret, confirming before activation, and terminating trust in the old binding**. Sessions and backup methods must be managed under their own policies so that seed replacement achieves proper account recovery.
