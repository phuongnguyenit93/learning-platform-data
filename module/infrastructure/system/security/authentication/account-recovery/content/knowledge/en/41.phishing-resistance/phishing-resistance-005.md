# Out of band confirmation

## 1. Out-of-band confirmation in account recovery

**Out of band confirmation** is confirming an operation through a channel separate from the channel initiating that operation. In account recovery, a browser may submit an MFA replacement request, while a registered app on a trusted device receives the request and lets the account owner review it.

The purpose is to add a control point: compromising the browser, password, or recovery-initiation link is not enough to complete a sensitive change. Its protective value depends on whether the secondary channel remains under the account owner's control, whether the approval data matches the operation to be executed, and who receives the approval result.

For example: Lan loses the phone with her TOTP app but still has a registered tablet. A recovery request may require confirmation on the tablet before the system allows re-enrolling MFA. If Lan loses both devices, the system must switch to another recovery method meeting the account's policy; sending more notifications to the lost phone creates no new evidence.

Three message types must be distinguished:

| Type | Meaning | Does it grant recovery permission by itself? |
| --- | --- | --- |
| Notification | Indicates a request or change has occurred | No |
| Recovery transaction confirmation | User approves a specifically described change | Only one condition within policy |
| Authentication evidence | Proves control over an authenticator or secret | Must be verified per the corresponding mechanism and assurance level |

An email saying "MFA was just changed" helps detect incidents, not block changes. An "I approve" button on a push notification also does not prove that the account owner controls the browser that will receive access.

## 2. Why out-of-band does not automatically mean phishing-resistant

NIST SP 800-63B-4 does not consider out-of-band authentication to be phishing-resistant. Manually entered codes can be relayed through a fake page; two transmission channels do not automatically bind to the right verifier. NIST also distinguishes sending recovery codes or confirming an email address from out-of-band authentication: email is not used as an out-of-band authenticator under that definition, though it may participate in recovery workflows. See [NIST — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

A typical scenario:

1. The attacker opens recovery on the real service using the victim's account identifier.
2. The fake site asks the victim to enter the code just received via SMS.
3. The code is immediately forwarded to the recovery request initiated by the attacker.
4. The server accepts the valid code, but the beneficiary of the outcome is the attacker.

Single-use tokens and short lifetimes can block later replay, but can still be used on the first attempt by a relayer. Therefore, these properties must be separated:

- **Replay resistance:** already-used evidence cannot be reused.
- **Transaction binding:** evidence is valid only for a specific request and set of changes.
- **Phishing resistance:** a mechanism preventing a fake party from collecting and using evidence at the real verifier.
- **Result recipient control:** newly recovered privileges are granted to the verified subject.

These properties complement one another. A valid signature from a trusted app can bind transaction data, yet does not by itself prevent a user from being tricked into approving an adverse transaction.

## 3. Evaluating channel independence

Do not just count addresses or apps. Examine the paths an attacker could use to control each channel.

| Channel or evidence | Potential benefit | Limitations to consider in recovery |
| --- | --- | --- |
| Pre-registered email | Reachable when losing a device; alerts on changes | Mailbox may be compromised; links may be forwarded |
| SMS/call to existing number | Can reach the user outside the browser | SIM swap, porting, recycled numbers, and code phishing |
| App with bound device key | Can authenticate the device and approve specific data | Device may be lost or malware-infected; user may be tricked into tapping approve |
| Separately stored recovery codes | Does not require the lost device | A secret that can be stolen or shared |
| Backup passkey or security key | Can authenticate via properly implemented phishing-resistant mechanisms | Must still be usable; being a "second channel" does not automatically make it out-of-band authentication |

Three important design questions:

1. **Was the channel established beforehand?** An address newly entered by the requester is not yet a trusted channel to authorize MFA replacement.
2. **Is there a shared point of failure?** Email and an app sitting on the same lost phone may no longer be independent in a recovery scenario.
3. **Is there a circular dependency?** If the email is recovered using the very phone number suspected of compromise, using both does not necessarily create independent evidence.

A cloud-sync account can be a shared control point for email, synced passkeys, and notifications. Two physically separate devices can still suffer from the same account compromise.

Old channels are not always safe either. If the account owner changed their phone number because the old number was compromised, do not automatically bring the old number back into the flow merely because it has a longer history. The system needs current state, change reason, and evidence that the channel remains trustworthy.

## 4. Confirming the exact operation the user will authorize

This lesson's design proposal treats recovery as a sensitive transaction. The confirmation app must fetch content from the server rather than trusting descriptions sent from the browser requesting recovery.

An approval screen should show:

- The relevant account or service, appropriately masked.
- The exact operation: reset password, replace TOTP, add passkey, or change recovery email.
- Which authenticator or channel is replaced, what is added, and consequences for login sessions.
- Request timestamp, an easy-to-compare reference code, and confirmation deadline.
- An option to deny or report a request not initiated by the user.

Example copy:

> MFA replacement request for account l•••@example.com.
>
> If completed, TOTP on the device reported lost will be revoked. Enrolling the new method will continue in this app.
>
> Only confirm if you are making this request. Support staff will not ask you to read codes or approve on their behalf.

Browser names, IPs, and guessed locations are only context. Attackers can mimic devices or use infrastructure near the victim; do not use those labels as identity proof.

OWASP guides that transaction authorization must let users see critical data, and the server must protect that data from modification between confirmation and execution. Applying this principle to recovery is a design choice of this lesson: if the change set changes, a new transaction requiring confirmation must be created. See [OWASP — Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 5. Reference flow when a trusted device remains

The following flow is an illustrative model for a system with an app bound to a device key. It is not a claim that a custom push protocol satisfies all NIST requirements or a specific AAL level.

~~~mermaid
sequenceDiagram
    participant B as Requesting Browser
    participant R as Recovery Service
    participant A as Bound App
    participant P as Policy Engine
    B->>R: Start recovery
    R->>P: Check allowed methods
    R-->>B: Generic response, no session granted
    R-->>A: Notify pending request
    A->>R: Authenticate device, fetch content from server
    R-->>A: Challenge and fixed change set
    A->>R: Approve or deny, with evidence
    R->>P: Re-check risk and recovery conditions
    R-->>A: Continue in verified context
    A->>R: Register new authenticator via separate flow
    R->>R: Complete once, revoke old privileges per policy
    R-->>B: Only show appropriate status
~~~

### Step 1 — Intake without trusting yet

The recovery-start endpoint returns a generic message, such as "If the request is valid, instructions will be sent to the registered channel." Do not leak account existence, device lists, full phone numbers, or recovery emails.

A request tracking code must not become a ticket to complete recovery by itself. Tracking endpoints also need access control or restricted information to avoid creating a new data-probing vector.

### Step 2 — Selecting channels by policy

The server selects from verified and still-valid channels. The requester must not change the destination address within the same transaction and then use the new address to self-confirm.

If a device is reported lost, do not send approval requests to that device as decisive evidence. If a channel recently changed or shows compromise signals, require additional evidence or route to another flow.

### Step 3 — Push is only a wake-up signal

The push payload only needs to indicate a request exists. The app opens a protected connection to the backend, authenticates with the bound mechanism, and downloads the pending content.

A push token is a notification delivery address, not proof of account ownership. Do not put recovery tokens, full account data, or approval authority into lock-screen notifications.

### Step 4 — Bound approval

Evidence needs to bind at least the request, action, change set, random challenge, expiration, and authorized confirming device.

Unlocking the app with a PIN or biometrics can help protect local operations. The backend only knows what the protocol and authenticator actually prove; do not trust a client-asserted JSON field saying `"biometricChecked": true`.

### Step 5 — Re-checking before completion

Approval does not replace recovery policy. The backend must still check other evidence, channel status, new alerts, and whether the request was cancelled.

Any waiting period must be defined by risk. It creates an opportunity to detect and object, but silence during a waiting period must not automatically turn into consent.

### Step 6 — Delivering the result to the right party

In the example, the user continues enrolling the new authenticator inside the verified app. The browser that initiated the request does not automatically receive a full session.

This is a commonly missed point: an attacker may control the initiating browser while the legitimate owner accidentally approves on another device. If the system merely sees `APPROVED` and issues a session to that browser, it has handed the account to the attacker.

If handing off to a new device is required, the design must have an authenticated handoff step and proof of possession of the target key. Do not issue a full-privilege bearer token to anyone merely knowing the request ID. Binding to the target key prevents key substitution after approval, but does not by itself prove the target key belongs to the account owner; the handoff flow must still resolve that.

## 6. Request states and data

An illustrative state model:

~~~text
PENDING_CONFIRMATION
    -> CONFIRMED
    -> READY_TO_COMPLETE
    -> COMPLETED

From non-terminal states:
    -> DENIED
    -> CANCELLED
    -> EXPIRED
~~~

`CONFIRMED` means one condition was satisfied. `READY_TO_COMPLETE` means all current conditions are met, including any waiting period required by policy. `COMPLETED` means the change has been applied.

| Field | Role in the model |
| --- | --- |
| `requestId` | Random identifier of the transaction |
| `accountId` | Account owner mapped by the server |
| `action` | Permitted operation type |
| `changeSetDigest` | Hash of the canonically formatted change set |
| `challenge` | Fresh random value for this confirmation |
| `eligibleDeviceId` | Device permitted to confirm |
| `channelVersion` | Channel info version at request creation |
| `createdAt` / `expiresAt` | Time bounds |
| `confirmationConsumedAt` | Timestamp when confirmation evidence was used |
| `state` / `version` | State and optimistic concurrency control |

If multiple eligible devices exist, store the list and explicit approval policy; do not assume any random device replying is sufficient in all cases.

The server must pull `accountId` and the change set from the canonical record itself. Client-sent digests are only for comparison, never as the execution data source. Signed data needs canonicalization rules, versioning, and a dedicated domain separator such as `ACCOUNT_RECOVERY_CONFIRM_V1` to avoid confusion with signatures used for other purposes.

Do not use a blanket `account.recoveryApproved` flag valid across all requests. Two transactions on the same account remain two distinct authorizations.

## 7. Java illustration of server-side approval handling

The code below illustrates responsibility boundaries; repositories, policy, and verifier are hypothetical components. Device authentication, cryptographic verification, and transaction management must be implemented using the system's appropriate mechanisms.

~~~java
record Confirmation(
    String requestId,
    String challenge,
    String changeSetDigest,
    byte[] proof
) {}

void confirmRecovery(
    AuthenticatedDevice device,
    Confirmation input,
    Instant now
) {
    transactions.run(() -> {
        RecoveryRequest request =
            requests.findByIdForUpdate(input.requestId());

        if (request == null
                || request.state() != State.PENDING_CONFIRMATION
                || !now.isBefore(request.expiresAt())) {
            throw new InvalidRecoveryRequest();
        }

        // device comes from the authentication layer, not a deviceId in the body.
        devices.requireEligibleAndNotRevoked(
            device, request.accountId(), request.eligibleDeviceId()
        );

        policy.requireConfirmationAllowed(request, device, now);

        if (!request.challenge().equals(input.challenge())
                || !request.changeSetDigest()
                    .equals(input.changeSetDigest())) {
            throw new InvalidRecoveryRequest();
        }

        // Verification data is reconstructed by the server from the canonical record.
        deviceProofVerifier.verify(
            device,
            request.canonicalConfirmationBytes(),
            input.proof()
        );

        request.confirmOnce(device.id(), now);
        requests.saveWithVersionCheck(request);

        // Event is saved in the same transaction for reliable post-commit processing.
        outbox.add(RecoveryConfirmed.from(request));
    });
}
~~~

The method above only records confirmation; it neither adds an authenticator nor grants a session. Completion requires a separate transaction to re-verify state, policy conditions, new key registration evidence, and permissions of the continuing context.

Row locking or compare-and-set with versioning must ensure two concurrent responses do not yield two outcomes. When network errors occur and the client resends the same response, the backend may return the recorded result per idempotency rules; it must not issue additional recovery permissions.

If authenticator changes and session revocations span multiple services, a reliable execution mechanism is needed. While mandatory revocations have not met required conditions, do not report recovery as complete or grant sensitive privileges beyond policy.

## 8. Abuse resistance and user manipulation defenses

### Rate-limiting requests and notifications

Apply budgets per account, device, request source, and delivery system. IP-only rate limiting is insufficient when requests arrive from multiple sources.

Identical pending requests can be coalesced per policy to prevent notification flooding. Resending a notification must not silently extend the transaction expiration or revive an old challenge.

Do not lock an account solely because many recovery requests arrive from outside. Anti-spam measures must protect the account owner from being subjected to denial of service by others.

### Avoiding blind approval

A prompt saying "Are you trying to sign in?" is insufficient when the actual operation is replacing MFA. Present the specific recovery action, avoiding making it look like a harmless check.

Entering a session-linking value or matching context can increase user attention, yet can still be coached remotely. Do not market number matching, QR codes, or custom app signatures as a phishing guarantee for the whole flow.

### Do not turn support into a shortcut

Support staff must not ask users to read codes, forward links, or tap approve to "cancel" a request. Denying a request must be a separate action requiring no exchange of recovery secrets.

If no trusted channel remains, choose another pre-designed recovery method instead of downgrading to personal questions just to keep going. OWASP notes that MFA recovery must be designed from the start and can weaken all MFA if mishandled. See [OWASP — Multifactor Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

## 9. Completion and access control

Policy must distinguish forgetting a password from suspected account takeover. In suspected takeover cases, active sessions, unauthorized authenticators, and altered recovery info must all be addressed; changing the password alone may be insufficient. OWASP also recommends notifying the user via appropriate still-registered addresses. See [OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

In this lesson's model, the completion step must clearly decide:

- Which authenticators are revoked and which remain kept.
- Which sessions and refresh tokens must be invalidated for the situation.
- Which pending recovery requests and temporary privileges need cancellation.
- Which recovery details the account owner must review.
- Which method the user must use to sign in again.
- Whether temporary restrictions apply to changing recovery channels or sensitive actions.

If a temporary recovery session is used, grant only necessary operations, set a short lifetime, and enforce permissions on the backend. Do not allow that session to read all data or call account management APIs like a normal authenticated session.

Post-completion notifications must state the change that occurred and how to report if unauthorized. Incident-reporting links should not become a mechanism that automatically grants reverse recovery privileges to anyone who can read old emails.

Logs can record request IDs, operation types, internal device identifiers, state transitions, policy decisions, and timestamps. Do not write OTPs, recovery tokens, sensitive signatures/evidence, or URLs containing secrets into logs, analytics, and error-tracking systems.

## 10. Three scenarios for applying the model

**Lost TOTP but still have a trusted device:** the user reviews the TOTP replacement operation in the bound app. After confirmation and other conditions, they enroll the new method in the verified context. The initiating browser is not automatically signed in.

**Mailbox may be compromised:** email confirmation is no longer sufficient evidence for replacing MFA. The system uses pre-established independent evidence or another verification process. Do not treat being able to reply to an email as resolving mailbox risk.

**No authenticators or safe channels remain:** out-of-band confirmation cannot be completed by repeatedly sending to lost channels. The system needs another workflow suited to the assurance level, which may include separately stored recovery codes, identity verification, or controlled support. Some cases cannot be safely self-served.

When designing, always connect four questions: **who is requesting, who is confirming, exactly what is being permitted, and who receives privileges at the end?** Out-of-band confirmation provides meaningful protection only when all four answers align.
