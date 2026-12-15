# Passwordless authentication

**Passwordless authentication** is a way for users to prove access without entering a traditional password at every login. Instead of a password, a system can verify a signature from a passkey, a certificate bound to a private key, a one-time code, a sign-in link, or a response from a registered device.

Passwordless is an **authentication experience and architecture model**, not a single protocol, and it does not automatically mean strong authentication or phishing resistance. An email sign-in link may require no password yet still be relayed through a spoofed page; a properly implemented WebAuthn passkey provides phishing resistance by binding the credential to the relying party.

This lesson belongs to the **Passwordless** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners will distinguish among passwordless methods, understand passkey registration and sign-in flows, model trust boundaries, choose methods based on risk, and protect the full credential, session, and account recovery lifecycle.

## 1. What is passwordless and what problem does it solve?

In traditional sign-in, users enter a username/email and a password. The service checks the password against a stored verifier. This model is familiar, but it brings several problems:

- Users have to remember and manage many passwords, making password reuse or weak passwords common.
- Passwords can be phished, keylogged, leaked via malware, exposed in database breaches, or abused through credential stuffing.
- The service must protect password verifiers, reset workflows, and systems that handle passwords.
- MFA can increase assurance, yet it adds friction and can still be relayed if non-phishing-resistant OTPs are used.

Passwordless changes how proof is produced. Instead of sending a shared or memorized secret to the server, a device can hold a private key and sign a challenge, or the user can prove control over a registered channel.

### 1.1. Passwordless does not mean no secrets

Passkeys still rely on cryptographic keys; certificates are still bound to private keys; email magic links depend on mailbox access; TOTP relies on a seed; devices may require a PIN or biometrics to unlock the authenticator. Users do not enter a password into the application, but the system still manages **credentials, keys, devices, trust, sessions, and recovery**.

### 1.2. Passwordless is not automatically MFA

| Mechanism | Requires no application password? | Phishing resistance | Notes |
| --- | --- | --- | --- |
| Passkey/WebAuthn with proper verification | Yes | High, when RP ID/origin/challenge are verified properly | May require local user verification via PIN or biometrics. |
| Client certificate/smart card | Can be | Depends on protocol, keys, and implementation | Must prove control of the private key and verify trust. |
| Email magic link | Yes | Lower than WebAuthn | The link can be forwarded or stolen from the mailbox. |
| Email/SMS OTP | Can be | Low | Short codes can be phished and relayed. |
| Push approval | Can be | Design-dependent | Generic push prompts are prone to MFA fatigue; number matching only mitigates certain risks. |
| On-device biometrics | Often part of the experience | Not self-determining | Biometrics usually unlock a local key; the server should not receive biometric templates. |

A passwordless method may still be **a single factor**. To claim MFA, you must identify the independent factors that are actually required and verified. For example, a passkey with user verification via PIN or biometrics can combine possession of an authenticator with a local unlock factor under the protocol/device assurance model; this cannot be inferred solely from the "passwordless" label.

## 2. Common passwordless methods

### 2.1. Passkeys and WebAuthn/FIDO2

A passkey is a credential using a public/private key pair under the WebAuthn model. During registration, the authenticator generates a key pair for the relying party (RP). The server stores the credential ID and public key; the private key is kept in the authenticator or a passkey management ecosystem. At sign-in, the server sends a random challenge; the authenticator signs the appropriate data, and the server verifies the signature.

Key advantages:

- Keys are bound to the RP ID, helping prevent phishing when the browser, authenticator, and server properly validate origin/RP ID.
- No password or private key is sent to the server.
- Can support a usernameless experience with discoverable credentials.
- Can use hardware security keys, built-in platform authenticators, or synced passkeys, depending on the platform.

Limitations to understand:

- Passkeys can be **device-bound** or **syncable**. Syncable passkeys are convenient when switching devices, but they depend on the security of the sync account/ecosystem.
- Capabilities for user verification, hardware protection, backup, and attestation vary across authenticators.
- If recovery workflows are weak, an attacker can take over an account without breaking WebAuthn.
- A valid passkey only proves control of a credential bound to an account; it does not by itself verify legal identity or authorize access to every resource.

### 2.2. Certificates and smart cards

In authentication using client certificates, smart cards, or hardware tokens, the device holds the private key; the server verifies the certificate and proof of possession of the corresponding key, typically via TLS client authentication or a challenge-signing protocol.

This method fits enterprise environments with PKI, device management, and certificate issuance/revocation workflows. You must protect the CA, private keys, card PINs, trust stores, and certificate lifecycle. Public certificates can be copied; checking only a certificate file without proving control of the private key is not sufficient.

### 2.3. Email magic links and one-time codes

The application sends a link or code to the registered email address. The user opens the link or enters the OTP to complete sign-in.

The advantage is simplicity of implementation and use, making it useful for low-risk services or users who do not want to create a password. However:

- The mailbox can be compromised or left open on a shared device.
- Links can leak via browser history, logs, analytics, referrers, or email security tools that automatically scan URLs.
- OTPs can be phished/relayed in real time.
- A verified email does not mean legal identity has been proofed.
- If an email address is reassigned to someone else, automatically linking accounts by email address can cause account takeover.

Magic links/OTPs need short lifetimes, single-use consumption, proper transaction and account binding, send/attempt rate limits, enumeration protection, and change notifications.

### 2.4. Push and on-device confirmation

The application sends a request to a registered device. The user approves or denies it. To carry authentication value, the response must be bound to a trusted device/key and a specific sign-in transaction.

Do not use a generic "Approve" button. You can display service details and require number matching, limit the number of push requests, detect anomalous requests, and provide a "Not me" reporting button. Push is not inherently phishing-resistant: users can still be tricked into approving a session initiated by an attacker.

### 2.5. Biometrics are an unlock mechanism, not a standalone passwordless protocol

Fingerprints or faces are usually verified locally by the operating system/authenticator to unlock a private key. Web applications receive the protocol verification result and do not need to collect biometric templates. Therefore:

- Do not transmit or store fingerprint/face images in the application unless there is a specific need and proper basis.
- Do not treat a UI prompt asking to "touch fingerprint" as sufficient proof if the server does not verify a protocol result.
- Provide fallback options when a sensor fails, the user cannot use biometrics, or the device is lost.

## 3. Passkey/WebAuthn: registration and authentication

### 3.1. Participating components

- **User:** the person signing in.
- **Relying party (RP):** the website or application requesting authentication.
- **Authenticator:** the device or security key that creates and uses credentials.
- **Client/platform:** the browser, operating system, or app that relays requests between the RP and the authenticator.
- **RP server:** generates challenges, stores public keys/credential metadata, and verifies assertions.

### 3.2. Passkey registration

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/Platform
    participant S as RP Server
    participant A as Authenticator
    U->>S: Sign in or complete onboarding
    S->>S: Check permission to add authenticator
    S-->>B: Creation options + challenge
    B->>A: Request credential creation for RP
    A->>U: User presence/verification if required
    U->>A: Confirm on device
    A-->>B: Credential public data + attestation if present
    B->>S: Send registration response
    S->>S: Verify challenge, origin, RP ID, user, key, and policy
    S->>S: Store credential ID + public key
    S-->>U: Notify that passkey was added
```

The server needs to:

1. Generate a sufficiently random, short-lived challenge bound to the session/account and usable only once.
2. Verify that `clientDataJSON` has the expected type, matching challenge, and an origin in the allowlist.
3. Verify the RP ID hash, authenticator data, user presence/user verification flags per policy, and credential structure.
4. Check that the user/account is active and the registrant is authorized to add a new method.
5. Store the credential ID, public key, and necessary metadata; do not store private keys or biometric templates.
6. If attestation is used, accept only attestation types and trust chains defined by policy; do not require attestation for every application.
7. Write audit logs and send change notifications over an appropriate channel.

Adding a passkey is a sensitive operation. If an account has a weak session or shows signs of compromise, an attacker could register their own key and maintain persistent access. Require appropriate re-authentication/step-up or proofing workflows before enrollment.

### 3.3. Passkey sign-in

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser/Platform
    participant S as RP Server
    participant A as Authenticator
    U->>S: Start sign-in
    S->>S: Generate challenge bound to transaction
    S-->>B: Request options + challenge
    B->>A: Request assertion for RP
    A->>U: Verify user if required
    U->>A: Unlock/touch device
    A-->>B: Signed assertion
    B->>S: Send assertion
    S->>S: Verify challenge, origin, RP ID, credential, and signature
    S->>S: Check account status and policy
    S-->>U: Create new session
```

The server must verify at least:

- The challenge matches the pending transaction, has not expired, and has not been consumed.
- The origin matches the configured RP; the RP ID hash is correct.
- The credential ID belongs to an identity/account permitted to sign in.
- The signature is valid against the stored public key and signed data per WebAuthn.
- User presence and user verification satisfy policy.
- The account, credential, and tenant are active.
- After authentication, create a secure session and record the actual authentication context.

Never simply decode client-side JSON and trust a `userId` field. All cryptographic verification and identity mapping must occur on the server or a trusted verifier component.

### 3.4. Usernameless and discoverable credentials

With discoverable credentials, the authenticator can find credentials matching the RP without requiring the user to enter a username first. The browser displays available passkey choices; the server uses the registered credential/user handle information to identify the user.

Avoid exposing account lists through user-lookup endpoints. Do not tell an unauthenticated client specifically whether "this email has a passkey or not." In username-first flows, keep responses consistent to limit account enumeration.

### 3.5. Assertion verification pseudocode

The example below illustrates verification ordering and does not replace a standard WebAuthn library:

```text
verifyPasskeyLogin(assertion, transaction):
    require transaction is pending and not expired
    require transaction.challenge is unused

    clientData = parseClientData(assertion.clientDataJSON)
    require clientData.type == "webauthn.get"
    require clientData.challenge == transaction.challenge
    require clientData.origin in configuredOrigins

    credential = findCredential(assertion.credentialId)
    require credential exists and is active
    require credential belongs to expected RP and account policy

    authenticatorData = parseAndValidateAuthenticatorData(
        assertion.authenticatorData,
        expectedRpId
    )
    require userPresence satisfies policy
    require userVerification satisfies policy when required
    verifySignature(
        credential.publicKey,
        authenticatorData || hash(assertion.clientDataJSON),
        assertion.signature
    )

    atomicallyConsumeChallenge(transaction.id)
    require accountAndTenantAreActive(credential.account)
    return createSecureSession(credential.account)
```

Production libraries must properly handle CBOR encoding, authenticator data, extensions, algorithms, signature counters where meaningful, and the corresponding WebAuthn requirements. Pseudocode is not a cryptographic implementation to roll yourself.

## 4. Preventing phishing, replay, and login abuse

### 4.1. Why are passkeys more phishing-resistant than OTPs?

TOTP or SMS OTPs are codes that users can read and type into a spoofed site. Attackers can relay the code while it is still valid. WebAuthn binds the credential to the RP ID and verifies the origin; the authenticator will not sign as if on the real domain when the user is actually on a spoofed domain. This drastically reduces credential-harvesting/relay phishing when the protocol is implemented properly.

However, passkeys do not solve everything:

- Malware can hijack a session after sign-in.
- Users can be tricked into granting access to their passkey-sync account or device.
- Weak recovery or enrollment workflows can be abused.
- Users can approve a dangerous transaction even when the credential itself was not phished.
- An application with misconfigured origins/RP ID can break the protection assumptions.

### 4.2. Challenges and replay

Challenges must be random, sufficiently long, short-lived, and bound to a session/transaction. Each challenge must be consumed at most once using an atomic operation so two concurrent requests cannot both succeed. Never reuse challenges across accounts, tenants, or environments.

For magic links/OTPs, use random high-entropy tokens, store secure verifiers where appropriate, enforce short lifetimes, bind properly to the account and transaction, and enforce single-use consumption. Rate-limit both sending and verification attempts to prevent spam, code guessing, and denial of service.

### 4.3. Protecting sessions after passwordless sign-in

Passwordless only protects the authentication step. Once a session is created:

- Web cookies should have `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; use HTTPS.
- Rotate the session ID after authentication or assurance elevation to prevent session fixation.
- Enforce idle timeouts and absolute lifetimes based on risk.
- Support session revocation when a device is lost, an account is suspended, or a credential is removed.
- Require step-up for changing recovery emails, adding passkeys, exporting data, or administrative actions.
- Protect APIs with tokens that enforce proper audience/scope and per-tenant/per-resource authorization.

## 5. Passkey and passwordless credential lifecycle

### 5.1. Enrollment and identity binding

A passkey is only meaningful when bound to the right user identity/account. Before adding a credential, the server must determine:

- Which method the user authenticated with and whether the assurance level is sufficient?
- Is the account active and which tenant does it belong to?
- Does the person adding the passkey control the current account?
- Is re-authentication, approval, or out-of-band notification required?
- Has the credential ID already been registered, and does it belong to the right RP?

Do not automatically merge accounts simply because the email address from a passkey, IdP, or internal profile matches. Email is an attribute that can change or be reassigned, not a unique linking key.

### 5.2. Multiple passkeys and backup devices

Encourage users to have appropriate backup options: a passkey on a second device, a hardware security key, or a controlled recovery method. Management UIs should display a user-assigned device name, date added, and revocation option while avoiding unnecessary metadata disclosure.

When a device is lost, users may need to sign in with another passkey or go through recovery. Revoking a lost credential must handle related sessions and send notifications. Do not assume that deleting a passkey on one device automatically deletes every synced copy across an ecosystem.

### 5.3. Synced passkeys and device-bound passkeys

| Type | Characteristics | Considerations |
| --- | --- | --- |
| **Device-bound** | Credential is tied to a specific authenticator/device or a key protected on the device. | Managing device loss, backup, device replacement, and revocation. |
| **Syncable** | Credential can sync across a provider's account ecosystem. | Protecting the sync account, provider recovery, trusted devices, and ecosystem access. |

Both can use WebAuthn and resist phishing via RP binding. The difference lies in the key-protection model, portability/recovery, and device governance. Do not claim that all passkeys are non-exportable or always tied to a single device.

### 5.4. Revocation and replacement

When removing a passkey, resetting an account, or detecting a compromised credential:

1. Verify the request and the actor authorized to modify credentials.
2. Disable that specific credential in the server-side store.
3. Revoke or evaluate sessions/tokens issued by that credential.
4. Send a change notification and record an audit log.
5. Require registering a new credential through a sufficiently trusted workflow.
6. If sync-account or device compromise is suspected, review other credentials and recovery methods.

## 6. Recovery is the weakest link if designed inconsistently

Users can lose all devices holding their passkeys. If a service allows recovery using only an easily compromised email or SMS channel, an attacker can bypass the strong passwordless mechanism.

Recovery must be designed as a **distinct authentication and identity-binding flow**:

- Assess account risk, data sensitivity, and privileged permissions.
- Use pre-registered backup methods, single-use recovery codes, or appropriate additional proofing workflows.
- Verify the request origin and bind it to the account/tenant.
- Notify via known channels whenever credentials or recovery details change.
- Apply waiting periods, additional approvals, or transaction limits when risk is high.
- Revoke old sessions and credentials per policy; provide a way to report unauthorized actions.
- Never allow helpdesk staff to strip MFA or attach passkeys without evidence, separation of duties, and auditing.

### 6.1. Recovery codes

Recovery codes are backup secrets that can restore access. Generate them with a secure RNG, display them once, encourage secure storage, store appropriate verifiers, consume them once, and limit attempts. Never log codes or resend them via email after creation.

Recovery codes are not automatically an independent factor. If codes are stored in the same place as the primary credential, both methods can be compromised together.

### 6.2. Avoiding fallback downgrades

If an account is protected by a phishing-resistant passkey, yet a "Don't have your passkey? Enter email to get a code" screen lets anyone sign in without additional checks, attackers will target the weakest fallback. Ensure fallbacks provide assurance commensurate with account value, or restrict actions allowed after signing in with a weaker method.

## 7. Threat model for passwordless

| Threat | Affected methods | Controls |
| --- | --- | --- |
| Phishing/relay | OTP, magic link, push; also misconfigured flows | Prefer WebAuthn with proper RP/origin checks, show context, prevent fallback abuse. |
| Replay | Challenges, OTPs, magic links, or callbacks | Single-use challenges/tokens, expiration, atomic consumption, and transaction binding. |
| Account enumeration | Username-first, link/code sending endpoints | Consistent responses, rate limits, and monitoring. |
| Enrollment takeover | Adding a passkey/IdP to an account | Re-authentication, step-up, permission checks, and notifications. |
| Device loss/theft | Passkeys, smart cards, push/TOTP apps | Credential revocation, device lock, backup methods, and strong recovery. |
| Sync-provider compromise | Syncable passkeys | Protect provider accounts, device verification, notifications, and revocation paths. |
| Session theft | All methods post-login | Protect cookies/tokens, lifetimes, revocation, and monitoring. |
| Recovery downgrade | Email/SMS/helpdesk | Appropriate evidence, SoD, limits, notifications, and auditing. |
| Misbinding | Wrong credential-to-account/tenant mapping | Stable internal keys; verify RP, issuer, subject, and tenant. |
| Push fatigue | Push approvals | Number matching, request limits, clear transaction details, and deny/report buttons. |

## 8. Designing a step-by-step passwordless rollout

A rollout plan can proceed as follows:

1. **Classify users and risk:** Public users, employees, administrators, and workloads have different needs.
2. **Choose methods:** Prefer WebAuthn/passkeys for interactive logins requiring phishing resistance; consider certificates/smart cards for managed device environments; use email/OTP only where risk is appropriate.
3. **Prepare identity/account mapping:** Maintain stable internal keys, clear tenancy, linking policies, and enrollment rules.
4. **Design recovery before broad release:** Ensure fallbacks do not undermine security goals.
5. **Roll out in parallel and migrate:** Allow users to register passkeys within an authenticated session; never auto-create credentials from unverified client information.
6. **Monitor and support:** Track success/failure rates, incompatible devices, recovery events, phishing reports, and anomalous enrollment behavior.
7. **Reduce password dependency on a roadmap:** Remove passwords only when replacement methods, support, recovery, and operational processes meet requirements.
8. **Review periodically:** Audit origin/RP ID configurations, WebAuthn libraries, key lifecycles, account policies, and fallback paths.

Do not turn off passwords for all users before verifying browser/device compatibility, accessibility, lost-device handling, and enterprise support.

## 9. Practical example: implementing passkeys for a learning platform

**Context:** A learning platform currently uses email/password and TOTP. The product team wants to support passkeys to reduce phishing and password reset requests.

**Proposed design:**

- Users with a valid session perform enrollment; account status and tenant are checked before starting.
- The server generates a WebAuthn challenge bound to the session and configured RP ID.
- The browser invokes the authenticator; the user confirms via the device's mechanism.
- The server verifies challenge, origin, RP ID, credential, signature, and user verification flags per policy.
- Store the credential ID/public key with `user_identity_id`; notify the user and write an audit log.
- At sign-in, the server sends a fresh challenge, verifies the assertion, and checks account status.
- On success, create a secure session and record the authentication method and user verification level actually achieved.
- Users can add backup devices or security keys; removing a credential requires re-verification.
- Recovery can use a pre-registered method or a commensurate proofing flow; email alone does not automatically bypass all controls.

**Test cases:**

| Case | Expected result |
| --- | --- |
| Assertion with stale or wrong challenge | Reject; do not create session. |
| Origin not in allowlist | Reject. |
| Credential ID not linked to account | Reject; do not auto-merge by email. |
| Suspended account | Do not create session even if signature is valid. |
| Lost device | Credential can be revoked; recovery follows policy. |
| User adds new passkey in suspicious session | Require re-authentication/step-up or block. |
| Passkey sync account compromised | Review related credentials/sessions, notify, and handle recovery. |
| Fallback OTP brute-forced | Rate-limit, monitor, and do not reveal account existence. |

## 10. Passwordless review checklist

- [ ] Define the goal: fewer passwords, better UX, or phishing resistance; do not use "passwordless" as a blanket quality label.
- [ ] Distinguish passkeys/WebAuthn, certificates, magic links, OTPs, push, and local biometric unlock.
- [ ] Evaluate methods for phishing resistance, replay, key protection, device loss, and assurance level.
- [ ] For WebAuthn, verify challenge, origin, RP ID, signature, credential, user presence/verification, and account status.
- [ ] Bind credentials to the right user identity/account/tenant; never auto-link solely on matching email.
- [ ] Protect enrollment and authenticator changes with re-authentication/step-up as needed.
- [ ] Challenges, magic links, OTPs, and recovery codes must expire, be single-use, be rate-limited, and resist replay.
- [ ] Protect post-login sessions/tokens with revocation, timeouts, and per-resource authorization.
- [ ] Design recovery and fallbacks so they are not weaker than the account's security target.
- [ ] Support multiple devices, lost devices, accessibility, and environments without passkey support.
- [ ] Do not collect or store biometric templates when verification is performed locally on the device.
- [ ] Audit enrollment, sign-in, revocation, recovery, and linking changes; never log secrets/tokens.
- [ ] Test phishing, relay, replay, account enumeration, enrollment takeover, and recovery downgrades.

## 11. Self-check questions

**1. Does passwordless mean the system no longer manages credentials?**  
No. The system still manages public keys, certificates, tokens, one-time codes, identity bindings, credential state, and sessions.

**2. Is an email magic link as phishing-resistant as a passkey?**  
No. Links can be harvested/forwarded or exposed via the mailbox; WebAuthn binds credentials to RP ID/origin when properly implemented.

**3. Do passkeys always reside on a single device?**  
No. There are device-bound passkeys and syncable passkeys. Their sync, key protection, and recovery models differ.

**4. Are biometrics sent to the server for verification?**  
Typically no. The device verifies biometrics locally to unlock the authenticator; the server checks the protocol assertion and flags.

**5. Why is adding a passkey a sensitive operation?**  
Because someone adding a passkey creates a persistent sign-in method for the account. If the current session is hijacked, an attacker can attach their credential and maintain access.

**6. Should email be used as the sole fallback for administrative accounts?**  
No. Mailboxes can be compromised; recovery requires verification and approval commensurate with account value.

**7. Is passwordless automatically MFA?**  
No. You must evaluate the independent factors actually used. A single OTP or passkey does not automatically prove two factors.

**8. Once a passkey authenticates successfully, can it access every resource?**  
No. Authentication establishes a principal/session; authorization still checks permissions, tenant, and resources on every operation.

**Key takeaway:** Passwordless removes traditional password entry, yet still requires strict credential management and trust boundaries. Passkeys/WebAuthn provide strong phishing resistance when protocol checks are sound; overall effectiveness also depends on enrollment, identity mapping, sessions, recovery, and fallback paths.
