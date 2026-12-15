# Device enrollment experience

**Device enrollment experience** is the experience of guiding users to register a new device or authenticator so it can participate in the account’s authentication flows. Depending on the product, users may add a passkey, security key, push-enabled phone, TOTP app, trusted device, or recovery method. Enrollment usually establishes a long-lived security association between an account, credential, and device; therefore, experience design must help users understand what they are adding, verify the right person is performing the action, and allow managing or revoking that association later.

A strong enrollment flow must be both easy to complete and hard to hijack. Users need to know why adding a device is requested, what data is stored, what the device can do, how to use it when signing in, and how to remove it if lost. The system must verify the current session, require appropriate step-up, prevent CSRF and replay, verify challenges, bind to the right account, and record audit events. If a device is lost or a user changes phones, they need a safe recovery path without lowering assurance for the entire account.

This lesson belongs to **SECURITY_AUTHENTICATION_FUNDAMENTALS**. The module teaches identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery, while modeling trust boundaries, defending against phishing, replay, and login abuse, and designing secure authentication flows. Within the **User Experience** chapter, this lesson focuses on device and authenticator enrollment and lifecycle management.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish device enrollment, authenticator enrollment, device recognition, and device binding.
2. Design device-addition flows with session verification, step-up authentication, and transaction binding.
3. Explain enrollment options for passkeys, security keys, TOTP, push, and managed devices.
4. Build UX that clarifies consent, usage scope, synchronization, and privacy.
5. Prevent enrollment takeover via re-authentication, CSRF defenses, single-use challenges, and out-of-band alerts.
6. Manage multiple accounts, multiple authenticators, and multiple platforms without mixing credentials.
7. Design pending, active, suspended, revoked, and expired states.
8. Handle device replacement, lost devices, passkey syncing, and account recovery.
9. Ensure accessibility, localization, and user support when enrollment fails.
10. Build a test plan measuring completion rate, usability, and security properties of enrollment.

## 2. Distinguishing devices, authenticators, and device binding

The phrase “trusted device” is often overloaded across different concepts. Separate them so UX and policies do not overpromise.

| Concept | Meaning | Example |
| --- | --- | --- |
| Device enrollment | Recording a device or installation on an account via a verification process | User adds a new phone to their device list. |
| Authenticator enrollment | Registering a mechanism capable of producing authentication proof | Creating a passkey, adding a security key, or TOTP authenticator. |
| Device recognition | Recognizing a device via signals or cookies to adjust risk/UX | Showing “previously used device” or reducing secondary prompts per policy. |
| Device binding | Binding credentials/tokens to a key or device under a specific protocol | DPoP key or device key proving possession. |
| Managed device enrollment | Enrolling a device into an organization’s management system | MDM/EMM applying policies to employee devices. |
| Trusted session | An authenticated session evaluated against policy | Valid session cookie after login and MFA. |

Device recognition does not prove that the person holding the device is the account owner. IPs, user-agents, recognition cookies, or fingerprints can be altered, copied, shared, or inaccurate. They serve as risk signals but cannot replace passwords, passkeys, MFA, or proof-of-possession of a private key.

Device binding is stronger when backed by cryptographic keys generated and kept in OS/hardware-protected storage with protocol-level proof-of-possession verified by the server. Even then, binding does not guarantee the device is uncompromised; malware controlling the runtime could still drive the app or invoke signing operations. UX must accurately describe the level of protection actually provided.

### 2.1. Enrollment does not equal login

Login verifies the user for one transaction. Enrollment changes the credentials usable for future logins. An attacker who hijacks an active session might try to enroll their own passkey or factor to maintain access after the session is revoked. Consequently, enrollment is a sensitive action that generally requires re-authentication or step-up.

### 2.2. One device can hold multiple authenticators

A phone can contain platform passkeys, TOTP apps, push authenticators, and app-specific device keys. Conversely, one passkey can sync across multiple devices via a credential provider. The UI should accurately display the object being managed: authenticator, physical device, installation, or synced copy. Never display a synced passkey as if it exists solely on one phone when it can actually be used on other devices.

## 3. Principles for designing enrollment experiences

A good experience clarifies intent, minimizes surprises, and preserves security control.

### 3.1. State clearly what the user is adding

Use specific labels such as:
- Add a passkey on this device.
- Register a security key.
- Add an authenticator app for codes.
- Allow this phone to receive verification requests.
- Enroll a managed company device.

Avoid generic labels like “Trust this device” if the action actually adds an authenticator capable of signing into the account. Explain what the device or credential can do, such as “This passkey can be used to sign in without a password”.

### 3.2. State clearly why and when

Explain why enrollment is requested:
- The user proactively adds a sign-in method.
- The organization requires MFA for privileged accounts.
- The user just signed in on a new device.
- Risk policy requires an extra factor before a sensitive action.
- The user is replacing a retiring device.

Avoid creating false urgency or using fear-mongering messages to pressure enrollment. If enrollment is mandatory, clearly state deadlines, restricted features, and support channels.

### 3.3. Meaningful consent

Before creating credentials, explain:
- Which credential type will be created.
- Which account and relying party/organization it binds to.
- Which data is stored server-side vs. managed by the OS/authenticator.
- Whether the credential syncs across devices, if known by the product.
- How users can rename it, view last usage, or revoke it.
- Whether revocation affects other devices or synced copies.

Never claim the app reads or stores biometric templates when the OS handles biometric verification locally. Never promise a passkey “stays only on this phone” if a credential provider can sync it.

### 3.4. Security must not rely on confusing prompts

If step-up is needed, explain that the user must re-verify because they are adding a method capable of signing into the account. Never ask for a password inside a form mimicking a third-party page. Prefer registered authentication flows, passkeys, or existing factors. If a session is too old, require fresh authentication per policy and bind that proof to the exact enrollment transaction.

## 4. General enrollment flow

A flow can follow these steps:

1. The user opens Security or Devices in account settings.
2. Selects the type of device/authenticator to add.
3. The system checks session, account status, risk, and policy.
4. If needed, requires re-authentication or step-up with an existing factor.
5. The server creates an enrollment transaction and a random, time-limited challenge.
6. The client calls API/OS/browser authenticators to create or verify the credential.
7. The server verifies challenge, origin, RP ID, signature, transaction, and account binding.
8. The credential is stored in pending or active state per protocol.
9. The UI shows confirmation, allows naming, and explains usage.
10. The system sends a security notification via a verified channel.
11. Audit events record actor, subject, credential reference, outcome, and timestamp.
12. The user can inspect and revoke the credential in device management.

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as Account Security UI
    participant AS as Authentication Service
    participant A as OS / Authenticator
    participant DB as Credential Store
    participant N as Notification Service
    U->>UI: Choose add authenticator
    UI->>AS: Request start enrollment
    AS->>AS: Check session, risk, and policy
    AS-->>UI: Step-up or enrollment challenge
    opt Step-up required
        UI->>AS: Additional authentication proof
        AS-->>UI: Step-up accepted
    end
    UI->>A: Create credential / sign challenge
    A-->>UI: Credential response
    UI->>AS: Submit response and transaction
    AS->>AS: Verify challenge, origin, account binding
    AS->>DB: Save credential
    AS->>N: Send security notification
    AS-->>UI: Enrollment succeeded
    UI-->>U: Display new device/authenticator
~~~

Exact sequencing depends on the protocol. For WebAuthn, the server generates creation options/challenge, the browser invokes the authenticator, and the server verifies attestation/credential responses. For TOTP, the server creates a seed/provisioning URI, the user scans it with an authenticator app, and enters a code to verify OTP generation capability. Never use one generic flow that ignores protocol-specific semantics.

## 5. Verifying the enrollment requester

Enrollment can alter account sign-in methods. Before adding credentials, verify that the request comes from an authenticated principal authorized to modify security settings.

### 5.1. Re-authentication and step-up

May require:
- Current password, if the account uses passwords and policy allows.
- Existing passkey with user verification.
- Registered security key.
- TOTP or strong existing factor.
- Step-up per organizational assurance policy.

Select factors based on risk and phishing resistance. If an attacker already compromised the password without MFA, prompting for the same password again inadequately protects enrollment. For adding passkeys or changing recovery factors, prioritize strong, recently verified registered proofs.

### 5.2. Transaction binding

Step-up proof must bind to the specific action:
- Exact account/subject.
- Type of credential being added.
- Enrollment transaction ID.
- Challenge and expiration.
- Valid client/origin.
- Nonce/state cannot be reused.
- Policy version and achieved assurance level.

Never allow one generic authentication to be reused indefinitely to enroll multiple devices. If a user opens multiple tabs, each transaction must maintain isolated state or explicitly designed synchronization.

### 5.3. CSRF and session hijacking

State-changing enrollment endpoints must enforce CSRF protections matching the session model. Validate origin/referer per policy, anti-CSRF tokens, or equivalent mechanisms; `SameSite` cookies are only one layer. Never let GET requests create credentials or trigger security mutations. Prevent session fixation, rotate sessions when appropriate, and require step-up when a session shows risk signals.

### 5.4. Out-of-band notifications

After enrollment, send an alert to previously verified channels, such as email or existing push:
- A new device/authenticator was added.
- Timestamp and method type.
- How to review the list and revoke if not performed by the user.
- Link to the account management page on the official origin.

Notifications must never contain secrets, private keys, TOTP seeds, or tokens. Management links must resist phishing, point to the official domain, and require authentication for sensitive actions. Never treat email notifications as proof of valid enrollment; they serve as detection and response channels.

## 6. Passkey and WebAuthn enrollment

Passkey enrollment should explain that the authenticator generates a key pair: the private key stays with the authenticator/credential provider, while the server stores the public key and metadata to verify assertions. Users can unlock operations via device biometrics or PIN, but the application does not receive biometric templates.

### 6.1. Recommended experience

1. The user selects “Create passkey”.
2. UI states the passkey is for signing in and may be managed by the OS password/passkey provider.
3. Server creates challenge, user/account binding, and creation options.
4. Browser/OS displays the authenticator prompt.
5. User verifies via biometric/PIN or security key interaction.
6. Client submits credential response.
7. Server verifies challenge, origin, RP ID, attestation policy if applicable, and required properties.
8. Server stores credential ID, public key, transports, and metadata.
9. UI confirms the passkey was added and allows setting a recognizable label.
10. User receives a security alert and can inspect the passkeys list.

### 6.2. Avoid misrepresenting sync behavior

A passkey may:
- Reside solely on a specific authenticator/device.
- Sync across a credential provider’s ecosystem.
- Be used via cross-device authentication over QR or Bluetooth-assisted flows depending on platform.
- Reside on a physical security key.

The UI does not always know precisely where every synced copy resides. Use conditional wording such as “Your passkey is stored by your credential provider on your device/account; sync behavior depends on your provider’s settings”. Avoid claiming server-side credential revocation deletes all passkey copies from cloud providers; server-side revocation typically just stops the credential from being accepted for the account at this service.

### 6.3. Attestation and privacy

Attestation can reveal authenticator models or provenance, which can enable device fingerprinting. Request attestation only when required by threat model, policy, and ecosystem; choose appropriate conveyance and minimize collected data. Never collect attestation simply because it is available. Clearly state if the organization mandates managed or certified authenticators.

### 6.4. Failed passkey enrollment

Handle these cases clearly:
- User cancels prompt.
- Unsupported browser/OS.
- No suitable authenticator available.
- Challenge expired.
- Invalid origin/RP ID.
- Credential already registered.
- Network timeout after authenticator created the credential.
- Server persisted successfully, but UI response was lost.

Do not show a generic “failed” message if the state might have committed. Offer a button to inspect the passkey list or refresh state from the server. When transaction outcome is unknown, do not blindly retry creation; check transaction/status first.

## 7. TOTP and authenticator app enrollment

TOTP enrollment typically exchanges a one-time shared secret, requiring strict protection of provisioning data.

### 7.1. Flow

1. User chooses to add an authenticator app.
2. System enforces step-up per policy.
3. Server generates a TOTP seed using a CSPRNG and an expiring enrollment transaction.
4. UI displays QR/provisioning URI only during the enrollment session.
5. User scans with an authenticator app.
6. User enters a current code.
7. Server verifies the code within the time window and prevents replay per policy.
8. Server activates the factor and encrypts the seed for storage.
9. UI confirms activation and provides recovery codes if policy requires.
10. Enrollment alert is sent.

Never record QR/provisioning URIs, seeds, or OTPs in logs, analytics, screenshots, clipboard histories, or support tickets. If the user closes the page before verifying, pending seeds must expire and be purged per policy.

### 7.2. Code entry UX

- Allow pasting the entire code when safe.
- Advance focus sensibly without confusing screen readers.
- Do not rely solely on color to indicate errors.
- Show retry timing if a code expires.
- Allow retrying within rate limits.
- Do not regenerate a new seed on every wrong entry.
- Explain syncing device time on the authenticator if clock skew occurs.

### 7.3. Recovery codes

When providing recovery codes:
- Clearly state each code is single-use.
- Display once and recommend storing securely.
- Never resend codes over email or chat.
- Allow generating a new set after step-up while revoking the old set.
- Notify when a code is consumed.
- Provide a way to check remaining code counts without revealing original codes.

## 8. Push authenticator and challenge-receiving device enrollment

Some products allow phones to receive push challenges to approve sign-ins. Enrollment must bind the app installation/device key to the account and prove the user controls the device.

Suggested process:
1. User is authenticated and passes step-up.
2. App registers a device public key or installation credential per protocol.
3. Server generates an enrollment challenge.
4. App proves possession of the private key or completes channel verification per design.
5. Server associates the credential with the account, device reference, and app instance.
6. App requests notification permission with clear explanation; OS permission is not authentication proof.
7. Send a test challenge so the user confirms the right device.
8. UI displays device name, status, and revocation options.

Push approvals should bind to transactions and show context such as service, time, or number matching if available. Never show bare Approve/Reject buttons without context across requests. Counter notification fatigue with cooldowns, rate limits, number matching, and alerts for unexpected challenges.

If a user declines notification permission, do not automatically disable MFA. Offer enrolled TOTP/security keys or instructions to enable notifications if policy mandates push.

## 9. Physical security key enrollment

Security keys are strong phishing-resistant authenticators, though UX depends on connectors, NFC/Bluetooth, PINs, and physical touch.

Guidance should:
- Indicate which USB/NFC/Bluetooth interfaces are supported.
- Prompt users to insert/tap the key when the browser prompt appears.
- Never ask users to type a key PIN into a web page if the PIN belongs in the browser/OS authenticator UI.
- Explain that touch/PIN may be required on every sign-in depending on configuration.
- Support cancellation and retries without creating duplicate credentials.
- Allow registering multiple backup keys.
- Suggest physical labeling such as “Backup key” or “Travel key”.

Never ask users to mail security keys to support or photograph secret identifiers. If inventory is needed, store only credential references and minimal metadata; never store private keys.

## 10. Device naming and device lists

After enrollment, users need to recognize active credentials. A good list includes:
- User-assigned name or editable default label.
- Authenticator/device type.
- Date added.
- Last used timestamp when reliable data exists.
- Status: active, pending, suspended, or revoked.
- Sync/managed status if known by the system.
- Actions to rename, view details, or revoke.

Device names are user-supplied labels, not identity proof. Sanitize values, enforce length limits, handle Unicode/control characters, and never use names in authorization decisions. If using user-agent strings to suggest default names, treat them as untrusted metadata and allow user edits.

### 10.1. Avoid causing confusion

Never show identical records with no way to tell them apart. If a credential is synced, state that it may appear across multiple devices via the provider. If one installation contains multiple authenticators, separate them in the UI. When deleting a credential, clarify that the action affects the credential at this service and does not necessarily remove copies from the OS/cloud provider.

### 10.2. Current device vs. other devices

Distinguish “current session” from “device holding authenticator”. Someone can sign in using a passkey synced from another device; the current browser does not necessarily store the credential. UI should avoid claiming “this device is enrolled” simply because the current session succeeded.

## 11. Lifecycle and state machine

Credential/device enrollments need explicit states so UI and backend never desynchronize.

~~~mermaid
stateDiagram-v2
    [*] --> NotEnrolled
    NotEnrolled --> Pending: Start enrollment
    Pending --> Active: Proof verified and persisted
    Pending --> Expired: Challenge expires
    Pending --> Cancelled: User cancels
    Active --> Suspended: Risk or admin hold
    Suspended --> Active: Revalidated
    Active --> Revoked: User/admin revokes
    Suspended --> Revoked: Confirmed compromise
    Revoked --> [*]
    Expired --> [*]
    Cancelled --> [*]
~~~

Meanings:
- **NotEnrolled:** no credential linked yet.
- **Pending:** transaction started but proof incomplete.
- **Active:** credential verified and usable per policy.
- **Suspended:** temporarily rejected pending investigation or revalidation.
- **Revoked:** server no longer accepts the credential.
- **Expired:** enrollment challenge or credential expired.
- **Cancelled:** user explicitly cancelled the transaction.

Transition to Active only after the server verifies proof and persists the credential durably. Never activate based merely on a browser prompt closing or an app reporting success. If the server commits while the client loses the response, the client should query transaction/credential status instead of inadvertently creating another credential.

### 11.1. Idempotency and multiple tabs

Enrollment requests may be re-sent via double-clicks, refreshes, network retries, or multiple tabs:
- Every transaction has a unique ID and challenge.
- Use idempotency keys for creation/commit operations if the API supports them.
- Only one commit is accepted per transaction.
- Challenges are single-use and expiring.
- Never allow late responses to overwrite a Revoked state.
- Upon account switch or logout, pending transactions must be cancelled or lose commit authority.

## 12. Replacing devices, lost devices, and account recovery

Enrollment UX is incomplete if it only supports adding devices. Users frequently replace phones, lose security keys, uninstall authenticator apps, or lose access to old devices.

### 12.1. User still has the old device

If the user still possesses a valid authenticator:
1. Sign in on the new device.
2. Step-up using an existing passkey/security key/factor.
3. Add the new authenticator.
4. Verify the new device works.
5. Migrate data or re-enroll necessary methods.
6. Revoke the old device once confirmed by the user.
7. Notify of changes and update the list.

Do not require deleting the old device before verifying the new one, unless the threat model mandates it. Keeping at least one valid backup method avoids lockouts.

### 12.2. User lost the old device

If no existing factor remains:
- Use designed account recovery with independent verification.
- May require recovery codes, another passkey, a backup security key, or suitable proofing workflows.
- Assess risk and apply a cooling-off period for sensitive changes if policy requires.
- Notify via previously verified contact channels.
- Revoke lost sessions/device credentials after proving ownership.
- Never allow support agents to bypass all checks using easily known info like name, date of birth, or email.

Recovery must maintain assurance commensurate with the impact of account takeover. If sufficient verification is impossible, deny or route to a controlled support process.

### 12.3. Device lost while another session remains active

From another authenticated session, the user can:
- Inspect sessions/devices/authenticators.
- Revoke the session of the lost device.
- Revoke the corresponding credential or device key.
- Change password or re-enroll MFA if compromise is suspected.
- Review recent activity.
- Receive notifications of changes.

Revoking a session does not necessarily revoke a synced passkey across devices. Clearly explain the difference between sessions, credentials, and device keys. If takeover risk exists, revoke multiple sessions/token families and require re-authentication.

## 13. Privacy and device data management

Device enrollment may collect hardware, OS, browser, location, or network metadata. Excessive collection increases privacy risk without necessarily improving security.

Principles:
- Collect the minimum required for verification, support, and credential management.
- Use internal device/credential references instead of unnecessary hardware identifiers.
- Never use IMEI, advertising IDs, or serial numbers as secrets or authentication factors.
- Explain which data is organization-managed if the device is corporate.
- Distinguish device metadata from personal content on the device.
- Enforce retention and deletion policies.
- Allow users to view, relabel, and revoke devices when policy permits.
- Never silently build long-term fingerprints without justification and proper notice.

If an enterprise requires MDM compliance, UI must explain which conditions are checked, what data is sent to the organization, and what happens if non-compliant. Never claim the organization sees only compliance state if MDM actually holds broader management permissions; describe exact scope per configuration.

## 14. Multi-account, multi-device, and household/shared devices

One device can serve multiple accounts, especially family computers or shared terminals. Enrollment must bind credentials to the right subject and tenant:
- Every enrollment transaction binds to a specific account/tenant.
- Never reuse challenges across two accounts.
- UI clearly displays which account is receiving the device.
- Logout or account switching prevents old transactions from committing to the new account.
- Device lists must not leak details of other accounts to unauthorized users.
- Shared devices must warn that credentials might be saved into the current OS/browser profile.
- Organizations may restrict enrollment by device compliance or managed profiles.

Never assume a user owns a device merely because they can open a browser on it. On shared devices, recommend separate OS profiles, screen locking, and avoiding saving credentials into uncontrolled profiles.

## 15. Accessibility and user assistance

Enrollment often blends browser prompts, OS dialogs, camera/QR, keyboard, NFC, and biometrics. Guidance must support diverse interaction modes.

Verify:
- Labels and instructions have accessible names/descriptions.
- Keyboard navigation reaches every step and focus recovers after OS dialogs.
- Screen readers announce pending/success/failure states.
- Never rely solely on colors or icons to show status.
- Provide manual setup keys as alternatives to QR codes when users cannot scan.
- Provide security key guidance for users unable to use touch/biometrics.
- Text zoom and responsive layouts never clip codes or buttons.
- Localization never scrambles character/OTP order or domain instructions.
- Error messages state next steps rather than just “Something went wrong”.
- Support exists when OS prompts are cancelled or browsers are unsupported.

Never silently downgrade a user to a weaker factor because one device fails accessibility needs. Provide an enrolled alternative method with suitable assurance.

## 16. Error handling and UX when enrollment fails

Error messages should separate user-fixable errors, transient errors, and policy/security blocks.

| Situation | Appropriate UX | Backend handling |
| --- | --- | --- |
| User cancels authenticator prompt | State enrollment is incomplete, allow retry | Cancel or hold transaction pending per TTL. |
| Browser unsupported | State required capability and enrolled alternatives | Do not create credential. |
| Challenge expired | Prompt starting a new transaction | Invalidate old challenge. |
| Network timeout | Allow status check before retry | Query transaction/commit status, avoid duplicates. |
| Credential already exists | State credential is already added or offer list management | Idempotent response or controlled conflict. |
| Step-up failed | Halt enrollment and guide using existing factors | Do not create/commit credential. |
| Rate limit | State when user can try again if appropriate | Enforce server-side cooldown. |
| Non-compliant device policy | Explain org requirement and support channel | Do not bypass compliance policy. |
| Storage/provider error | State outcome unknown if commit may have succeeded | Reconcile transaction with store. |
| Risk engine blocks enrollment | Generic message, route to safe support channel | Log internal reason code, hide detection logic. |

Never expose stack traces, tokens, seeds, or risk rule details. If the backend persisted the credential while the client missed the response, UI should display the verified server state. When uncertain, say “Checking status” rather than claiming failure and encouraging endless retries.

## 17. Enrollment coordinator pseudocode

The pseudocode below outlines general principles; real implementations must use standard authenticator/IdP APIs and SDKs.

~~~text
startEnrollment(account, authenticatorType, currentSession):
    requireAuthenticatedSession(currentSession)
    requireAccountMayManageCredentials(account)
    requireRecentStepUpIfPolicyNeedsIt()

    transaction = createEnrollmentTransaction(
        subject = account.id,
        type = authenticatorType,
        challenge = secureRandom(),
        expiresAt = now + shortEnrollmentTTL,
        sessionRef = currentSession.reference
    )

    emitAudit("credential.enrollment.started", transaction.reference)
    return transaction.publicOptions

completeEnrollment(transactionId, response):
    tx = loadPendingTransaction(transactionId)
    requireNotExpired(tx)
    requireSameSubjectAndSession(tx)
    requireChallengeUnused(tx)

    proof = verifyAuthenticatorResponse(
        type = tx.authenticatorType,
        response = response,
        challenge = tx.challenge,
        origin = configuredOrigin,
        relyingParty = configuredRelyingParty
    )

    requireProofValid(proof)
    credential = persistCredentialAtomically(
        subject = tx.subject,
        type = tx.authenticatorType,
        publicMaterial = proof.publicMaterial,
        metadata = minimalApprovedMetadata
    )

    markTransactionCompleted(tx.id)
    emitAudit("credential.enrollment.completed", credential.reference)
    notifyPreviouslyVerifiedChannel(tx.subject, credential.reference)
    return safeCredentialSummary(credential)

revokeCredential(subject, credentialRef, session):
    requireAuthenticatedSession(session)
    requireRecentStepUpIfPolicyNeedsIt()
    requireCredentialBelongsTo(subject, credentialRef)

    revokeCredentialAtomically(credentialRef)
    invalidateRelatedSessionsOrBindingsByPolicy(credentialRef)
    emitAudit("credential.revoked", credentialRef)
    notifyOtherVerifiedChannels(subject, credentialRef)
~~~

Invariants to maintain:
- Challenges are sufficiently random, transaction-bound, and single-use.
- Transactions cannot switch subjects or authenticator types mid-flight.
- Proofs are verified server-side before moving to Active.
- Persisting credentials and completing transactions have atomic/idempotent semantics.
- Responses contain no private keys or raw shared secrets except when provisioning requires one-time display.
- Audit events contain no secrets.
- Logout/revocation takes precedence over late enrollment responses.

## 18. Lab: designing the device enrollment experience for StudyHub

**Context:** StudyHub has a web app and a mobile app. Users can sign in with passwords, passkeys, or TOTP. Instructors and administrators must have MFA. Users may sign in across multiple devices; passkeys may sync across provider ecosystems. Some organizations use managed devices. Customer support handles requests when users lose phones or security keys.

Design an experience for adding and managing devices that meets these criteria:

1. Users understand whether they are adding a device, passkey, TOTP, or push authenticator.
2. Enrollment requires a valid session and step-up per risk/policy.
3. Challenges bind to the right account, transaction, and origin.
4. Credentials cannot be enrolled into another account when switching tabs or accounts.
5. UI explains what data is stored and whether passkeys may sync.
6. TOTP seeds/QRs are never logged or stored outside the enrollment flow.
7. Push enrollment verifies device keys/installations per protocol, and notification permission is never treated as proof.
8. Users can name devices, view statuses, and see last-used timestamps when available.
9. Backup methods can be registered to prevent lockouts.
10. Logout/account switches cancel pending transactions per policy.
11. Users who still have an old device can add and verify a new one before revoking the old one.
12. Users who lose all devices go through account recovery with commensurate assurance.
13. Users can revoke sessions/device credentials with clear scope.
14. Notifications are sent over verified channels and contain no secrets.
15. Accessibility, localization, and browser/OS capabilities are supported.
16. Backend defends against replay, duplicate commits, timeout ambiguity, and enrollment takeover.

### 18.1. Design decisions to document

- Supported device/authenticator types.
- Distinctions between device recognition, device binding, and authenticator enrollment.
- Step-up policy and freshness requirements.
- Challenge format, transaction ID, expiry, and idempotency.
- WebAuthn RP ID/origin/attestation policy.
- TOTP provisioning, verification, and seed encryption.
- Push device keys, notification permissions, and number matching.
- Device metadata, privacy notice, and retention.
- State machine, pending cleanup, and revocation semantics.
- Multi-account/multi-device behavior.
- Recovery and lost-device runbook.
- Audit events, notifications, and support escalation.
- Accessibility and browser/OS compatibility.

### 18.2. Acceptance test suite

| Case | Expected result |
| --- | --- |
| Fresh session and valid step-up | Enrollment transaction created for the right account. |
| Stale session | Re-authentication/step-up required per policy. |
| Invalid CSRF token or origin | Enrollment request rejected. |
| Replayed challenge | Server rejects and does not create a second credential. |
| Expired challenge | Transaction closed; must start a new one. |
| User cancels OS prompt | No Active credential; UI allows retry. |
| Wrong passkey origin/RP ID | Server rejects response. |
| Syncing passkey provider | UI does not claim credential exists only on one device. |
| TOTP seed/QR appears in logs | Security test fails. |
| Wrong or expired TOTP code | Factor not activated. |
| Push notification permission denied | Does not auto-skip MFA; displays valid alternative methods. |
| Push approval from another transaction | Server rejects. |
| Two tabs commit same transaction | Only one commit takes effect. |
| Account switch during enrollment | Old transaction cannot commit to new account. |
| Network timeout after server commit | UI checks status; does not create duplicate credentials. |
| Server commits but response lost | Credential appears via server state readback. |
| Notification provider outage | Enrollment still audited; pending notification retried per policy. |
| Device flagged non-compliant | Enrollment blocked or remediation required per policy. |
| Lost device | Sessions/keys/credentials revoked per selected scope. |
| Revoke one device session | Other devices unaffected outside policy. |
| Server-side passkey revocation | Subsequent assertions from that credential rejected at service. |
| Recovery lacks sufficient proof | Neither new credential added nor recovery factor changed. |
| Recovery succeeds | Events, notifications, and session review executed per policy. |
| User cannot use QR | Secure manual setup option available if supported. |
| Screen reader/keyboard | Can complete or cancel flow and understand statuses. |
| Enrollment response arrives after logout | Late response does not activate credential/session. |
| Audit event | Contains actor, subject, credential reference, outcome; no raw secrets. |
| Device label has markup/control chars | Sanitized and does not affect authorization. |
| One device used across accounts | Credentials and transactions isolated by account/tenant. |

### 18.3. Self-assessment questions

1. How does device enrollment differ from authenticator enrollment and device recognition?
2. Why is adding a passkey or MFA factor a sensitive action?
3. When is re-authentication or step-up required prior to enrollment?
4. How does transaction binding prevent reusing proof?
5. Why is a device fingerprint not proof of possession?
6. Where are passkey private keys kept and what does the server store?
7. Why must UI clarify that passkeys may sync via providers?
8. How must TOTP QRs/provisioning URIs be protected?
9. Does notification permission prove the user controls an authenticator?
10. How should you handle cases where the server commits a credential but the browser misses the response?
11. Why should the old device not be deleted before the new device is verified?
12. When all factors are lost, what must recovery ensure?
13. How does revoking a session differ from revoking an authenticator credential?
14. How do you prevent multiple tabs or account switches from mixing enrollment transactions?

**Completion criteria:** Learners can design clear, understandable enrollment flows, verify the true account owner, bind challenges to transactions, protect credentials, accurately describe privacy and syncing, and handle multi-device, lost-device, recovery, and revocation without creating authentication bypass paths.

## 19. Common design mistakes

- **Calling device recognition authentication:** recognition signals do not prove possession or identity.
- **Allowing enrollment solely because a session cookie exists:** session hijackers can enroll their own factors.
- **Skipping step-up on sensitive actions:** enrollment takeover easily persists access.
- **Unbound challenges across transactions/accounts:** proofs can be misused or replayed.
- **Activating credentials before server verification:** UI may show success while proof is invalid.
- **Ignoring timeout ambiguity:** retries may create duplicate credentials or corrupt state.
- **Misrepresenting passkey syncing:** users mistakenly think credentials live on one device only.
- **Logging TOTP seeds/QRs:** exposes shared secrets to anyone reading telemetry.
- **Treating notification permission as authenticator proof:** permission merely allows delivering notifications.
- **Providing no backup factors:** users get locked out when losing devices.
- **Deleting old devices too early:** users lose sign-in access before the new device works.
- **Revoking sessions without revoking compromised credentials:** attackers can mint new sessions.
- **Revoking credentials without explaining scope:** users think all provider copies were deleted.
- **Using device fingerprints as secrets:** signals can be spoofed and raise privacy issues.
- **Using device names in policies:** user-entered labels are not security evidence.
- **Inaccessible enrollment:** pushes users toward weaker recovery paths.
- **Sending alerts outside verified channels:** attackers can change contacts before alerts arrive.
- **Not auditing factor changes:** impossible to investigate who added or removed authenticators.

## 20. Operations and improving the experience

Enrollment measurement must balance completion and security:
- Start and completion rates by authenticator type.
- Cancellation rates by step and reason code.
- Completion times and retry counts.
- Expired challenge or invalid response rates.
- Step-up failure and recovery escalation rates.
- Rate of enrollments blocked by risk policy.
- First-used and last-used credential rates.
- Share of users with backup methods.
- Reports of unrecognized enrollments or account takeovers.
- Notification delivery rates and latency.
- Error rates by browser/OS/device class and accessibility mode.

Never optimize completion rate by dropping step-up or weakening proof requirements. Low enrollment completion may stem from confusing UX, unsupported browsers, cancelled prompts, or policies legitimately blocking risky behavior. Analyze reason codes and run usability tests before changing controls.

When an unauthorized enrollment is reported:
1. Identify the credential/device reference and transaction.
2. Revoke related credentials and sessions per policy.
3. Inspect authentication, recovery, and admin events before/after enrollment.
4. Verify which contact channels and sessions remain trustworthy.
5. Help the user recover via a verified process.
6. Audit transaction binding, step-up freshness, CSRF, and notifications.
7. Preserve audit evidence without adding secrets to tickets.
8. Monitor whether old credentials remain accepted in any region/cache.

## 21. References and further reading

- **W3C Web Authentication (WebAuthn):** credential creation, assertions, origins, RP IDs, and authenticators.
- **FIDO Alliance — Passkeys:** passkey models, synced credentials, and user experience.
- **NIST SP 800-63B — Digital Identity Guidelines:** authenticator enrollment, binding, lifecycle, and recovery.
- **OWASP Authentication Cheat Sheet:** re-authentication, MFA, and account management.
- **OWASP Forgot Password Cheat Sheet:** recovery flows and account owner verification.
- **OWASP Session Management Cheat Sheet:** session lifecycle, rotation, and revocation.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to keys.
- **Apple Platform Security / passkeys documentation:** Keychain, passkeys, and authenticator integration.
- **Android Credential Manager documentation:** passkeys and credential selection on Android.
- **WCAG 2.2:** accessibility for forms, focus, status messages, and authentication.
- **OWASP Application Security Verification Standard (ASVS):** authentication, session, and access controls.

When implementing, consult current standard versions and platform APIs. Passkey syncing, attestation, device compliance, and notification behavior depend on the specific ecosystem. Enrollment policies must be tested on real browsers/OSes with threat modeling, privacy reviews, and approved recovery workflows.

**Conclusion:** Device enrollment experience is part of the authentication lifecycle, not just an “add device” screen. A good experience clearly explains credential types and permissions, verifies users with appropriate step-up, binds proofs to the right transaction/account, protects data, and notifies on changes. Managing multiple devices must support naming, status inspection, revocation, and lost-device recovery. Every path must preserve assurance and never turn convenience into an authentication bypass.
