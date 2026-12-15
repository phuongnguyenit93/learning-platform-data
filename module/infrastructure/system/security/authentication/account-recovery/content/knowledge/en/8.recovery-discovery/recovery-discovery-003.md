# Discovering Trusted Devices in Account Recovery

When losing a password, MFA, passkey, or authentication device, a user may still have a signed-in computer, another phone, or a registered security key. These assets can help them continue authenticating without immediately falling back to a weaker recovery route.

In the **Recovery Discovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, **Discovering trusted devices** is the process of identifying which devices or authentication capabilities remain usable, and then checking which recovery actions they are eligible for.

Discovering a device does not mean the device is safe, in the real user's hands, or allowed to approve every change. Device names, familiar cookies, online status, and cryptographic evidence all carry different meanings.

After this lesson, learners will be able to:

- Distinguish familiar devices, existing sessions, and registered authenticators.
- Design discovery steps without exposing an account's device inventory.
- Verify current validity rather than relying on past "trusted" labels.
- Bind confirmations from a device to the right recovery case and action.
- Handle devices that are lost, stolen, unresponsive, or only leave stale traces.

## 1. Goal of Discovery: Finding Still-Usable Capabilities

Suppose Linh loses the phone containing her MFA app. She still has a personal computer that is signed in and a previously registered security key.

An interface with only a "Send code via email to remove MFA" button ignores stronger capabilities that already exist. Discovery helps Linh recognize suitable options:

- Open a device that is still signed in to view the recovery request.
- Use a registered authenticator to re-authenticate.
- Use an available passkey through the OS or browser prompt.
- Choose another policy-permitted alternative if no suitable device remains.

If Linh still has a sufficiently strong sign-in method, normal sign-in followed by factor updates under policy may suffice. Not every single-device loss requires full account recovery.

### Three Outcomes to Keep Separate

| Outcome | Meaning |
|---|---|
| Candidate discovered | There is a sign that a device, session, or authenticator may be relevant |
| Current capability verified | A valid response or session still meets conditions |
| Action authorized | Policy accepts the evidence to carry out the exact requested change |

A six-month-old device record is only a candidate. A response from the device can prove current key possession. Authority to remove MFA or change email still requires a separate decision.

## 2. "Trusted Device" Can Refer to Different Mechanisms

This label is frequently applied to non-equivalent mechanisms.

| Subject | What Does the System Actually Know? | Limitations |
|---|---|---|
| Browser remembered via cookie | A value was previously issued to a browser | Cookies can be copied, lost, or stolen |
| Signed-in session | A session still accepted by the server | Auth strength, freshness, and exposure risk may be insufficient for recovery |
| Device with registered app | An app-to-account registration relationship exists | Need to know how that binding was established and protected |
| Device with pre-bound private key | Can request proof of key possession via challenge | Must verify key validity, purpose, and user verification conditions |
| Registered authenticator or passkey | A credential the service can verify | One credential does not necessarily correspond to a single physical device |
| Browser fingerprint, familiar IP, or location | Signals resembling a previously used environment | Not cryptographic proof of ownership |

Do not convert a weak signal into strong recovery authority simply because the UI calls it a "trusted device."

### Remember-Device Cookies Are Not Device-Possession Keys

A "remember this device" cookie is typically a bearer credential: anyone holding the cookie value can present it. It does not by itself prove execution on the same hardware.

If a design requires key-bound devices, proper key registration, storage, and verification mechanisms are mandatory. This cannot be achieved merely by naming a cookie `trusted_device`.

### An Active Session Does Not Automatically Carry Sensitive Authority

One session may have been authenticated long ago with just a password. Another session may have just re-authenticated with a strong factor.

Evaluate:

- How the session was created and the assurance level achieved.
- Authentication time, not just most recent activity time.
- Whether the session is revoked or part of an incident.
- Whether re-authentication is needed before the specific recovery action.

A device continuously sending heartbeats or API calls does not make the time of strong authentication recent.

### Passkeys Are Not Always Identifiers for One Physical Device

A passkey may be synced according to platform models. Services should verify the credential and required attributes rather than assuming the credential exists solely on the phone named in the profile.

User-assigned names, authenticator metadata, or transport hints are UX clues; they do not by themselves prove specific hardware is still held by the right person.

## 3. Threat Model of the Discovery Step

Discovery can be abused even before any account changes occur.

| Threat | Example | Control Goal |
|---|---|---|
| Account and device probing | Enter an email and learn what phone model the person uses | Do not expose inventory to unauthorized callers |
| Session or cookie theft | Adversary presents familiar-device markers | Do not treat weak bearer credentials as strong independent evidence |
| Old device already lost | Device still has trusted label and live session | Assess current status and revocation capability |
| Approval-prompt bombing | Adversary causes user to tap approve out of fatigue | Rate-limit requests, design intentional confirmation |
| Case or action mix-up | Response for password recovery used to change email | Bind challenge to the exact purpose |
| Confirmation replay | Reusing an old response after the account changed | Fresh, single-use, expiring challenge with version checks |
| Spoofing device names | Setting a label resembling the victim's device | Do not use labels or fingerprints as authorization basis |
| Adversary controls trusted device | User lost an unlocked device | Do not assume every response from an old device reflects legitimate intent |

A device with clean enrollment provenance can still be stolen or infected with malware. A valid signature proves what the key mechanism actually guarantees; it does not eliminate all scenarios where someone else controls the device.

Document assumptions explicitly: how keys are protected, whether user verification is required, whether sessions can be copied, and how platform sync affects independence.

## 4. Usable Discovery Sources

### 4.1. User Opens a Device That Is Still Signed In

Here is a guidance pattern that avoids exposing a device list on an unverified page:

> If you still have a signed-in device, open the app or account page on that device to view recovery support options.

This guidance can be displayed generically regardless of whether the account actually has any devices. Only when the device opens the app are the session and current permissions checked.

An old device may view a request tied to the account once access conditions are met. However, before approving sensitive changes, re-authentication or stronger evidence may still be required.

### 4.2. Session and Device Lists in an Authorized Area

If the user already has permission to view device management, appropriate records such as name, type, recent activity, and revocation status can be displayed.

Do not treat every recovery context as sufficient authorization to read inventory. For example, email confirmation may still be insufficient when the threat model includes a compromised mailbox.

Inventory-viewing permission must be decided separately according to sensitivity. Display only the minimal details needed for selection.

### 4.3. Available Authenticators or Passkeys

The platform's authentication prompt can help users select a still-usable credential. The service verifies the outcome of the corresponding ceremony rather than scanning credential stores across all of the user's devices arbitrarily.

The credential list in the service's database also does not tell for sure which credential is physically present on a given device. A valid response to a fresh challenge is needed to confirm usability.

If the credential already satisfies normal sign-in requirements, prioritize evaluating normal sign-in and legitimate factor management instead of forcing users into a weaker recovery flow.

### 4.4. App with a Registered Device Key

An app may have a mechanism to prove possession of a previously registered key. When used for recovery, determine:

- Who had authority to register the key to the account?
- For which purposes is the key permitted?
- Are user interaction and user verification required upon approval?
- When a device is lost or replaced, how is the key revoked?
- How is a response bound to a specific recovery action?

Do not design a naive protocol such as "the app sending a device ID is enough." A device ID is usually a lookup identifier, not a secret proving possession.

### 4.5. Environmental Signals

IP, approximate location, browser type, or usage history can help rank candidates or trigger extra checks.

They should not serve as sufficient conditions for removing MFA, adding passkeys, or changing recovery channels. Legitimate users change networks and adversaries can spoof some signals.

## 5. Designing Discovery Around the Requester's Authority

A useful model is escalating disclosed information according to established authority rather than returning the entire inventory up front.

| Context | What Can Be Provided per Policy | What to Avoid |
|---|---|---|
| Account unverified | General guidance on signed-in devices and auth methods | Confirming account existence, device count, names, or locations |
| Low-privilege recovery context | Options permitted within the exact case | Automatically opening device management or reading sensitive info |
| Session eligible for inventory view | Minimal list to identify candidates | Returning secrets, unnecessary internal IDs, or overly granular data |
| Device proving capability | Appropriate challenge and action details | Treating discovery-step success as full account authority |
| Action conditions met | Execute the exact permitted plan | Expanding to email changes, wiping all factors, or out-of-scope sessions |

### Public Response and Inventory Response Are Two Different Contracts

A public API must never return:

~~~text
accountExists: true
trustedDeviceCount: 3
lastDeviceName: "Linh's Phone"
lastSeenLocation: ...
~~~

Renaming fields or masking a few characters does not fix the fact that information has been disclosed.

Public responses can provide generic guidance and appropriate intake status. Inventory should only be fetched through endpoints with explicit authorization checks.

It is not only JSON contents that leak information. Status codes, navigation branches, error messages, and processing-time differences must also be reviewed against anti-enumeration design. Never claim that simply adding a fixed wait eliminates every disclosure channel.

### Partially Masked Lists Still Require Access Control

OS names, activity timestamps, and locations can reveal daily routines or service usage relationships. "Masked" data does not mean everyone can see it.

A "no suitable devices found" status can also disclose security configuration. Decide messaging by context rather than assuming all discovery outcomes are public.

## 6. Trusted Device Records Must Preserve Provenance and Scope

A record containing only `device_id`, `name`, and `trusted=true` is usually insufficient to evaluate recovery.

An illustrative model may contain:

~~~text
device_record_id
account_id
record_type
credential_or_key_reference
enrollment_source
enrolled_at
allowed_purposes
state
trust_version
last_successful_proof_at
last_seen_at
revoked_at
display_label
~~~

For sessions, include or reference corresponding authentication attributes. You do not have to merge sessions, credentials, and physical devices into a single table.

### Enrollment Provenance

You need to know under what authority a device or key was linked to the account. A new key added solely from a weak recovery context cannot automatically become strong enough evidence to legitimize that recovery itself.

An untrustworthy enrollment step is not fixed by the device later proving possession of that newly enrolled key. Adversaries possess their own keys too.

### Scope of Trust

A device permitted to receive notifications is not necessarily permitted to approve recovery. A session permitted to skip a sign-in step for a set duration is not necessarily permitted to change recovery channels.

Purposes should be evaluated explicitly, such as:

- Receiving notifications.
- Signing in or continuing a session.
- Performing re-authentication.
- Providing evidence for recovery.
- Approving a sensitive change per policy.

You do not necessarily have to store everything as flags, but privilege decisions must have an explainable basis.

### Current State and Versioning

When a device is revoked, a key changes, or privilege scope changes, related old challenges and decisions must be re-evaluated.

Record versions help prevent accepting a response issued for an outdated state. An account security version can also detect when a recovery case relies on a configuration that is no longer current.

### Recent Activity Does Not Prove User Possession

`last_seen_at` only describes an observed event. It may reflect a stolen session or a background task.

`last_successful_proof_at` is also historical data. For sensitive actions, decide whether a fresh challenge and live interaction must be required.

## 7. Workflow from Candidate to Recovery Evidence

A general flow may include:

1. Accept recovery intent and create a low-privilege case.
2. Guide the user to find a still-usable device or authentication method.
3. Return a candidate list only when the viewer has appropriate authority.
4. Evaluate candidates based on enrollment source, state, and purpose.
5. Generate a fresh challenge for the exact case and action.
6. Receive live evidence from the device or authenticator.
7. Verify the evidence, record the result, and consume the challenge.
8. Evaluate all preconditions before re-granting privileges.

~~~mermaid
flowchart TD
    A["Recovery need"] --> B["Guide user to find still-usable method"]
    B --> C["Candidates: session, app, or authenticator"]
    C --> D{"Eligible and still active?"}
    D -->|No| E["Alternative option per policy"]
    D -->|Yes| F["Fresh challenge, bound to exact case and action"]
    F --> G["Appropriate response and confirmation"]
    G --> H{"Valid evidence?"}
    H -->|No| E
    H -->|Yes| I["Record evidence in case"]
    I --> J["Check conditions for re-granting privileges"]
~~~

Discovery must not automatically jump to completion merely because a device responded.

If the discovered method is sufficient for normal sign-in, the user can be routed to that authentication path. Preserve scope and state; never use redirection to turn narrow-purpose evidence into broader privileges.

### Discovery Is Not Network Scanning

The service does not need—and generally has no basis—to scan local networks or personal devices to look for "the user's machine." It relies on registered bindings, permitted sessions, and platform authentication mechanisms.

Do not ask users to install remote-control tools or surrender secrets just to prove they still have a trusted device.

## 8. Challenges and Confirmations Must Clearly State What Is Being Authorized

A recovery challenge must bind at least the relevant factors:

- Target account.
- Recovery case.
- Requested action or plan.
- Key or credential permitted to supply evidence.
- Purpose, issuance timestamp, and expiration.
- Consumption state and security versions to verify.

Never accept a valid sign-in response and replay it at an MFA-removal endpoint. If a sign-in outcome is used as the basis for a subsequent action, it must go through proper session and authorization policies, not reuse an old challenge for the wrong purpose.

### Content Displayed on the Confirming Device

Notifications should clearly express the action, for example:

> There is a request to change your MFA method. If you are making this request yourself, open the app to review details and confirm.

In the protected UI, the user needs to see enough detail to understand:

- Which account this recovery is for, within permitted display limits.
- Which exact change will be carried out.
- Whether privileges will be granted to another browser or device.
- How to deny and respond if they did not initiate the request.

Requesting device names, locations, or browser info may be heuristic or supplied by the requester. Do not present them as conclusive proof of who is on the other side.

### Avoid Blind Approval and Notification Fatigue

A contextless "Allow" button inside a notification easily causes accidental approvals. Adversaries can also send repeated prompts to apply pressure.

Opening the app, active interaction, or number matching across two devices can reduce confusion. However, matching a number does not by itself prove a legitimate request; an adversary can still trick a user into reading or accepting it.

Combine rate limiting, clear confirmation scope, and a safe deny path. Do not resend indefinitely simply because no response has arrived.

### Notifications Are Not Bearer Credentials

Do not embed secrets sufficient to approve recovery directly in payloads shown on a lock screen. You can notify that a request needs review, while the confirmation action must go through an authenticated and authorization-checked context.

If using a handoff link or code between devices, it requires its own scope, expiration, and binding. Simply possessing a URL must not automatically grant authority to modify an account.

## 9. Pseudocode for Accepting Evidence from a Registered Device

The example below illustrates a branch requiring evidence from a registered key permitted to participate in recovery. It does not describe every session type or passkey implementation.

~~~text
function acceptTrustedDeviceEvidence(challengeId, response, deviceContext):
    require validSubmissionContext(deviceContext)

    transaction:
        records = lockRelatedRecordsInConsistentOrder(challengeId)
        challenge = records.challenge
        attempt = records.attempt
        account = records.account
        device = records.device

        require challenge exists
        require challenge.purpose == "RECOVERY_DEVICE_EVIDENCE"
        require challenge.usedAt is null
        require now < challenge.expiresAt
        require attempt is active

        require attempt.accountId == account.id
        require challenge.recoveryAttemptId == attempt.id
        require device.accountId == account.id
        require device.id == challenge.deviceRecordId

        require deviceContext is authorized for this operation
        require device.state == "ACTIVE"
        require device.trustVersion == challenge.deviceTrustVersion
        require account.securityVersion == challenge.accountSecurityVersion

        require device.enrollmentSource satisfies currentPolicy
        require device.allowedPurposes include requiredPurpose(attempt)
        require evidenceIsNotBootstrappedFromThisWeakRecovery(device, attempt)

        verifiedProof = verifyServiceBoundResponse(
            response,
            challenge,
            registeredKey(device),
            currentPolicy
        )

        require verifiedProof is valid
        require verifiedProof.userVerification meets currentPolicy
        require response is bound to challenge.approvedActionPlan

        challenge.usedAt = now
        recordRecoveryEvidence(attempt, device, verifiedProof)
        recordEventWithoutSecrets("DEVICE_EVIDENCE_ACCEPTED", attempt)

    return nextPermittedRecoveryStep(attempt)
~~~

In a WebAuthn ceremony, verification must validate the challenge, service binding such as RP ID and origin, signature, and policy-required attributes. Do not accept a self-asserted "user verified" flag sent by the browser outside the cryptographic assertion in place of verification.

For other app-key mechanisms, use properly designed protocols and enrollment mechanisms; do not treat an arbitrary signature over an arbitrary string as sufficient.

### Limitations of This Example

- Record locking and transaction mechanics depend on architecture; concurrency must be handled consistently.
- Device evidence is an input to the decision, not final completion authority.
- Freshness and status may need re-checking right before credential modification.
- Across multiple services, revocation and privilege enforcement require practical coordination mechanisms.
- Logging must exclude tokens, cookies, challenges containing secrets, or sensitive authentication data.

Not every method meets the same assurance level. A remember-me cookie cannot pass through this branch by masquerading as a registered key.

## 10. Unresponsive, Lost, or Stale-Trace Devices

### Unresponsive Does Not Mean Denied

A phone may have a dead battery, no network, an uninstalled app, or disabled notifications. Receiving no response proves neither user denial nor device compromise.

Timeout limits, bounded retries, and fallback paths permitted by policy are needed.

Do not automatically lower verification requirements just because a device is offline. A timeout does not manufacture new evidence.

### Lost Devices Still Holding Active Sessions

If a user reports a lost device, consider the risk that sessions or keys on that device are in an adversary's hands. A past trusted label is not enough to keep using it as an approver.

Requiring user verification on the authenticator can mitigate some risks, but never assume every lost device is safe or every key shares identical protection properties.

Handle according to an incident model: restrict, revoke, or re-evaluate the exact assets involved. An unverified caller should not be able to wipe all devices merely by declaring "I lost mine," as that could also be abused to lock out a victim.

### Old Devices and Usable Credentials Have Two Lifecycles

An old browser record may lose discovery value while a credential remains valid under its own policy. Conversely, an online device might attempt to use a revoked credential.

Do not conflate these operations:

- Removing a device label from the UI.
- Terminating a session.
- Revoking app permissions.
- Invalidating a credential on the server.
- Deleting credential copies on the device.

For synced credentials, a "remove device" action inside the product does not guarantee all copies are deleted. The service must know precisely which authority it is invalidating.

### No Suitable Candidates Remain

Transition to backup codes, another independent method, or an established appropriate verification workflow.

If sufficiently strong evidence is lacking, privileges may have to be withheld. Do not turn the failure to find a device into an excuse to automatically use email to bypass all MFA or passkeys.

## 11. Two-Device Coordination and Handling Interruptions

Recovery may start on a new computer and be confirmed on an old phone. The two contexts must be joined via a server-side case and challenge, not merely an account identifier sent by the browser.

### Binding Initiation and Confirmation Requests

The response from the old device must tie to the exact case, plan, and privileges intended for the new device. Never use one confirmation to unlock all pending cases on the same account.

The new device must only receive status within its own context scope. A leaked case ID should not suffice to read results or claim privileges.

### Network Loss After Approval

If the old device submits evidence successfully but the response is lost in transit, use checkpoints and poll status with a valid context. Never reactivate an already-consumed challenge.

If the new computer has not received the outcome, it can poll progress at a rate-limited cadence. Refreshing or opening a new tab must not generate extra approvals or skip preconditions.

### Revocation While Waiting

A device may be revoked or an account altered after a challenge was issued. Check status both when accepting evidence and before applying actions.

If another recovery flow has already completed, an old case must not keep granting privileges based on the prior configuration.

### Do Not Automatically Issue Full Sessions Just for Responding

Discovery outcomes or single-step confirmations may only allow advancing the case. Policy must separately define session issuance conditions, privilege scope, new factor setup, and old session handling.

If recovery confirms the old device is no longer trustworthy, the plan must address that device's existing privileges rather than merely adding a new device.

## 12. Abuse Prevention and Protecting Device Data

### Request Limits

Control discovery initiation, notification delivery, challenge creation, and status checks. Combine limits across accounts, cases, devices, and request sources.

Per-account limits alone can be abused to block legitimate users. Per-IP limits alone can affect shared-network users or be evaded. Balance takeover risk against denial-of-service risk.

An unverified caller should not be able to blast recovery notifications to every device owned by a victim. Favor guiding the user to open the app themselves, or only allow sending notifications once suitable initiation conditions are met.

### Inventory Minimization

Device names, locations, network addresses, and activity timestamps must be protected according to role and purpose. Do not place them in public URLs, lock-screen notifications, or unnecessary analytics.

Device names may be user-supplied. Render them safely without interpreting them as code or HTML, and never use them as identity evidence.

### Necessary Audit Trails

Useful events include:

- Discovery initiated and inventory-view authorization checked.
- Candidates selected or excluded with reason codes.
- Challenges issued, expired, revoked, or accepted.
- Evidence attached to the case.
- Authorization decisions and related revocation outcomes.

Do not log cookies, tokens, private keys, or approval secrets. Use internal identifiers and minimal data; investigations do not require full copies of every authentication response in routine logs.

### Interpret Metrics by Stage

Measure candidate discovery rate, valid evidence submission rate, wait times, and fallback rate. These are distinct units.

"Device found" does not equal "recovery succeeded." A high approval rate may also result from confusing prompts or bypassed controls.

Combine metrics with incidents, user feedback, and evidence quality. An absence of immediate takeover reports does not prove a mechanism is safe, since incident detection can lag.

## 13. Scenarios for Reviewing the Design

The following table lists design-review scenarios for this lesson, not test results for a specific system.

| Scenario | Expected Outcome |
|---|---|
| Stranger enters an email on recovery page | Receives no device names, counts, or locations |
| Has remember-me cookie but lacks required strong evidence | Cannot automatically remove MFA or change recovery channels |
| Old session is still active | Checks auth strength, freshness, and exposure risk before sensitive actions |
| Device sends heartbeat | Only updates activity signal; not treated as recovery confirmation |
| Valid credential is still available | Can use appropriate authentication path instead of forcing weaker recovery |
| Passkey is synced elsewhere | Verifies credential per actual model; does not assume one physical device |
| Device only has notification permission | Does not automatically gain authority to approve changes |
| Key just added from weak recovery context | Cannot be used to legitimize earlier recovery privileges |
| Device revoked after challenge issued | Old response cannot continue granting privileges against current state |
| Valid response for case A presented in case B | Rejected due to binding mismatch |
| Approval to replace MFA used to change email | Rejected due to action mismatch |
| Challenge submitted twice or concurrently | Accepted at most once |
| Device unresponsive | Has timeout and alternative path; does not skip verification |
| Requester sends many notifications | Controlled without making it easy to lock out the victim indefinitely |
| Response lost after accepting evidence | Resumes via checkpoint; does not resurrect challenge |
| Deleting device label in UI | Does not claim sessions and credentials are revoked unless actually executed |
| No suitable devices remain | Proceeds per policy; may withhold privileges if evidence is insufficient |

## 14. Reapplying to Linh's Scenario

Linh lost her phone containing MFA, but still has a signed-in computer and a registered security key.

An appropriate journey may look like this:

1. The recovery page gives general guidance on still-usable devices or methods without exposing inventory.
2. Linh opens her account on the old computer. The service checks the session and does not treat a familiar cookie as complete evidence.
3. If the security key meets requirements, Linh performs appropriate authentication using a fresh challenge.
4. The outcome binds to the exact case and MFA-replacement action; it does not automatically permit changing all security settings.
5. Before completion, the service re-checks account state and privileges on the lost phone that need handling.
6. Upon successful change, sessions, old factors, and remaining privileges are handled per plan, accompanied by appropriate notifications.

If the computer only had an old cookie or the lost phone was the only candidate, the system must not mark it "verified" merely because a device record still exists.

What must be preserved is the distinction between **finding a trace of a device**, **verifying current capability**, and **authorizing a specific action**. Secure discovery helps users find the right usable evidence while keeping those three decisions separate in how authority is granted.
