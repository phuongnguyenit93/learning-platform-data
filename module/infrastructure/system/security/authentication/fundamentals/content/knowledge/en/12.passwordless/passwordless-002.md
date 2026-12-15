# Authenticator-based login

## 1. What is authenticator-based login?

**Authenticator-based login** is an authentication approach in which an authentication component (*authenticator*) holds or uses a credential to prove the user controls a credential registered with the service. An authenticator can be hardware security token, a secure component built into a phone or computer, or an authenticator app.

In a **passwordless** context, the typical implementation is **passkey/FIDO2/WebAuthn**: at registration, the device creates a cryptographic key pair. The private key stays inside the authenticator; the service (relying party, RP) stores the public key. At sign-in, the RP sends a fresh challenge and the authenticator uses the private key to generate a signature. The RP verifies the signature using the registered public key.

The critical difference is that the service does not need to receive or store a shared password with the user. With properly implemented WebAuthn, the credential is also bound to the RP ID and origin, helping prevent phishing sites that impersonate the domain.

However, not every login involving an authenticator app is passwordless:

| Method | What does the authenticator do? | Is it passwordless in the passkey sense? |
| --- | --- | --- |
| **Passkey/WebAuthn** | Holds the private key and signs the RP's challenge. | Yes; can replace passwords with public-key authentication. |
| **FIDO2 security key** | Hardware device holds the private key and performs cryptographic operations. | Yes; the user can verify via touch, PIN, or a supported method. |
| **TOTP app** | Generates codes from a shared secret and current time. | Not automatically; usually an additional factor alongside a password. |
| **Push approval app** | Receives a request and sends an approval decision. | Not necessarily; may serve as MFA or step-up. |
| **On-device biometrics** | Unlocks locally to allow the authenticator to use a credential. | Can be part of a passkey; the RP usually does not receive biometric data. |

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, an authenticator should be viewed as one link in the entire authentication lifecycle: credential registration, sign-in verification, session issuance, device management, revocation, and account recovery.

## 2. Components and trust boundaries

A typical passkey flow involves these components:

- **User:** selects an account or sign-in method and performs on-device verification.
- **Authenticator:** component that creates and holds credentials; may be a *platform authenticator* or a *roaming authenticator*.
- **Client:** browser or app that invokes the WebAuthn API and passes results between the authenticator and the RP.
- **Relying party (RP):** website/service that registers credentials and verifies responses.
- **Credential store:** where the RP stores the credential ID, public key, metadata, and account association.
- **Session service:** issues and manages sessions after successful authentication.

~~~mermaid
flowchart LR
    U["User"] --> C["Browser / Client"]
    C --> A["Authenticator"]
    A -->|Private key: signs locally| A
    C -->|Challenge / assertion| R["Relying Party"]
    R --> S["Credential store: public key"]
    R --> P["Authorization and session"]
    P --> X["API / resources"]
~~~

The private key should not leave the authenticator under normal operation. The RP only needs the public key and signed response to verify. The browser/client is an important boundary: it must enforce origin rules and relay data properly per WebAuthn. The server must still validate the full response; never trust that the client has checked everything.

**Biometrics are usually processed locally.** When a device asks for a fingerprint, face, or PIN, the result typically only authorizes the authenticator to use the key. The RP receives user verification flags and a signature, not fingerprint/face templates. This reduces centralization of biometric data on servers, though it does not mean the device itself does not store or process biometric data.

## 3. Types of authenticators

### 3.1. Platform authenticators

A platform authenticator is built into the device, operating system, or hardware security enclave—for example, biometric/PIN verification combined with an OS-protected keystore. Users can sign in directly on their phone or computer without plugging in a separate device.

Advantages:

- Smooth user experience that leverages the lock screen and local verification.
- Private keys can be protected by secure hardware or a trusted execution environment, depending on the device.
- Supports seamless sign-in flows and can sync passkeys through a user-chosen ecosystem.

Limitations:

- Key protection strength depends on the platform, configuration, and device state.
- Device loss, platform account recovery, or session-hijacking malware can impact access.
- You cannot assume every platform authenticator offers the same resistance to key extraction or the same user verification policy.

### 3.2. Roaming authenticators and security keys

A roaming authenticator is an external authentication device usable across multiple clients, such as a security key connected over USB, NFC, or Bluetooth. Private keys are managed on the device; users may need to touch the device, enter a PIN, or perform a verification gesture.

The advantage is separating the credential from the computer in use and carrying it across devices. This is a useful choice for privileged accounts or environments requiring dedicated authentication hardware.

Limitations include device loss, hardware failure, theft risk, port/connector compatibility, and the need to register at least one backup method. A security key still cannot fix authorization bugs, session hijacking, or weak recovery workflows.

### 3.3. Synced passkeys and device-bound credentials

Passkeys can follow different designs:

- **Device-bound:** the credential is bound to a specific authenticator/device, and the private key is not synced via standard passkey mechanisms. Losing the device may require using a backup credential or re-proofing.
- **Synced passkey:** the credential can sync across devices via a provider's account ecosystem. Syncing simplifies recovery and multi-device use, but trustworthiness also depends on platform account security, recovery workflows, and how key copies are protected.

Both approaches have trade-offs. Device-bound fits stricter device-control requirements but increases lockout risk if hardware fails. Synced passkeys improve accessibility and recovery but introduce another trust boundary in the sync ecosystem. Neither should be claimed universally more secure in every context.

WebAuthn defines backup eligibility and backup state flags to indicate certain properties about a credential's backup/sync capability. RPs may store and evaluate them per policy, but should not over-interpret a single flag or treat it as absolute proof of how a key is protected.

## 4. Authenticator registration: creating and binding credentials

Before a user signs in with a passkey, the RP needs to **register the credential** and bind its public key to the right account. This typically happens after the user authenticates with an existing method, is invited via a proofing workflow, or is provisioned an account by an organization.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Client
    participant A as Authenticator
    participant RP as Relying Party
    U->>B: Choose to register passkey for account
    B->>RP: Request registration options
    RP->>RP: Generate challenge and store flow/expiry
    RP-->>B: PublicKeyCredentialCreationOptions
    B->>A: navigator.credentials.create()
    A->>A: Generate credential key pair and verify locally
    A-->>B: Attestation / credential response
    B->>RP: Send registration response
    RP->>RP: Verify challenge, origin, RP ID, data, and policy
    RP->>RP: Store credential ID + public key + metadata
    RP-->>U: Registration succeeded
~~~

Key steps:

1. The user's account to enroll is identified; the RP verifies they are authorized to add an authenticator to that account.
2. The RP generates a random challenge, expiration, and flow ID, storing state server-side.
3. The RP returns options such as RP ID, non-sensitive user ID, username/display name, accepted algorithms, exclude-credentials list if appropriate, authenticator selection, and user verification policy.
4. The client calls the WebAuthn API; the authenticator creates the credential and returns the credential ID and public key in the response structure.
5. The RP verifies challenge, origin, RP ID hash, authenticator data structure, signature/attestation per policy, and required attributes.
6. The RP stores the public key, credential ID, account owner, registration timestamp, and required metadata; it never stores the private key.

**Attestation** can provide information about the authenticator's provenance or model, depending on format and policy. Many consumer services do not need to verify device models and can use a constrained attestation policy to minimize device data collection. Require specific attestation only when there is a clear assurance need; weigh privacy, compatibility, and user impact.

An RP must not let just anyone add a new passkey simply because they know an email or username. Adding a credential can create long-lived access and must be protected as a sensitive security action.

## 5. Signing in with an authenticator

In the assertion/authentication flow, the RP generates a fresh challenge for each login. The client calls the WebAuthn API so the authenticator signs the authentication data with the corresponding private key.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant RP as Relying Party
    U->>B: Choose sign in with passkey
    B->>RP: Request challenge
    RP->>RP: Generate nonce, bind flow and expiry
    RP-->>B: PublicKeyCredentialRequestOptions
    B->>A: navigator.credentials.get()
    A->>A: Verify locally and sign assertion
    A-->>B: Credential ID + authenticatorData + signature
    B->>RP: Send assertion
    RP->>RP: Verify challenge, origin, RP ID, signature, UP/UV
    RP->>RP: Consume challenge and check credential state
    RP-->>B: Authentication result
    RP-->>U: Issue session per policy
~~~

The RP must verify the response per WebAuthn, including:

- `clientDataJSON.type` is the expected assertion type, typically `webauthn.get`.
- The challenge matches the recently issued value, belongs to the current flow, is unexpired, and has not been used.
- `origin` matches the RP's origin allowlist; never accept an unchecked client-supplied origin.
- The RP ID hash in authenticator data matches the expected RP ID.
- The credential ID is registered, its public key exists, and it belongs to the right account/tenant.
- The signature is valid over `authenticatorData || SHA-256(clientDataJSON)` using the stored public key.
- User Presence (UP) and User Verification (UV) flags meet the RP's policy.
- Credential/account status and active risk policies allow sign-in.

WebAuthn should be handled by a maintained, tested server-side library; never roll your own parser or skip a verification field just to "make login work."

## 6. User Presence and User Verification

These two concepts are distinct:

| Flag | General meaning | What cannot be inferred |
| --- | --- | --- |
| **User Presence (UP)** | Proof that a user is present/interacting with the authenticator, such as touching a security key. | Does not necessarily verify a specific user. |
| **User Verification (UV)** | The authenticator performed a local user verification method according to its capabilities, e.g., PIN or biometrics. | Does not prove biometric data was sent to the RP, legal identity, or user intent for every transaction. |

The RP can require UV for high-risk accounts or sensitive operations. If policy requires UV and the response lacks the appropriate UV flag, the server must reject it or fall back to another policy-permitted method.

Do not confuse UP with MFA, or assume UV always means "biometrics." UV may be a device PIN or another local mechanism. Actual protection depends on the authenticator and how the device implements it.

## 7. Why are passkeys phishing-resistant?

Passkey/WebAuthn binds the credential to the **RP ID** and binds the response to the **origin** used by the client. A spoofed website on a different origin cannot simply ask the authenticator to sign the real website's credential as if it were on the legitimate origin.

For example:

- The real website uses RP ID `example.com`.
- An attacker creates `example-login.test` and proxies sign-in requests.
- The browser/authenticator sees that the spoofed site's origin differs from the RP ID the credential was registered under.
- The credential for `example.com` is not used to produce a valid assertion for the spoofed origin.

This is a key difference from OTPs. A victim can enter an OTP into a spoofed site, which relays it to the real service while the code is still valid. Passkeys are designed to bind proof to the origin/RP ID at the protocol layer.

Still, phishing resistance does not mean immunity to all attacks:

- XSS on the real origin can act inside the user's session.
- Malware controlling the device or browser can abuse permissions after authentication.
- Attackers can hijack sessions post-login or trick users into approving business actions.
- Weak recovery, authenticator-enrollment, or account-linking flows can be exploited to swap credentials.
- Attackers can target the platform account used to sync passkeys or an already unlocked device.

Passkeys strongly mitigate one class of credential phishing; the RP still needs to protect sessions, authorization, recovery, and transaction confirmation.

## 8. Discoverable passkeys and account selection flows

A WebAuthn credential can be a discoverable credential (often called a resident credential in older terminology), allowing the authenticator to list credentials matching an RP without the RP specifying credential IDs up front.

With discoverable credentials, users can sign in usernamelessly: open the page, select a passkey/account from the OS or browser picker, and verify locally. The RP still receives the credential ID and resolves the account from registered records.

In a non-discoverable flow, the RP can ask the user to enter a username first to look up allowed credentials. The client receives the corresponding list of credential IDs and the authenticator performs authentication.

| Flow | Experience | What to protect |
| --- | --- | --- |
| Discoverable / usernameless | User selects an account in the passkey picker. | Avoid exposing account lists; verify credential ID and map to the right tenant. |
| Username-first | User enters username/email, then selects passkey. | Keep responses non-enumerating; challenges stay fresh and flow-bound. |
| Conditional UI / autofill | Browser suggests passkeys inside the sign-in field. | Must use proper APIs and RP configuration; never treat client autofill hints as authentication results. |

Discoverable does not mean the RP must publicly expose every account or credential. The server can still use consistent challenges and response policies to reduce enumeration.

## 9. Managing multiple authenticators and credential lifecycle

Users can have multiple passkeys: one on a phone, one on a laptop, and a backup security key. The RP needs to manage them as independent credentials bound to the same account.

A credential record typically needs:

| Field | Purpose |
| --- | --- |
| `credentialId` | Identifies the credential during authentication. |
| `publicKey` | Verifies the assertion signature. |
| `userId` / `tenantId` | Maps the credential to the right account and organization. |
| `createdAt` / `lastUsedAt` | Display and lifecycle management. |
| `transports` | Hints for how the client can communicate with the authenticator. |
| `backupEligible` / `backupState` | Records backup status as defined by WebAuthn when needed. |
| `signCount` | Tracks the sign counter per authenticator capabilities and policy. |
| `nickname` | User-friendly label, not trust evidence. |
| `revokedAt` | Stops accepting revoked credentials. |

The sign counter can help detect some cases of cloned authenticators, but many synced passkeys or authenticators may not provide a monotonically increasing counter. The RP should not treat a zero or non-incrementing counter as definitive proof of credential cloning; follow protocol recommendations and evaluate in context.

Management features should allow:

- Viewing registered authenticators with label, time added, and last used timestamp.
- Adding new credentials after appropriate re-authentication or step-up.
- Renaming entries for recognition, without using user-supplied names for access decisions.
- Revoking lost, stolen, or no-longer-controlled credentials.
- Sending notifications when authenticators are added/removed or major security changes occur.
- Requiring extra verification when changes carry account takeover risk.

Never allow a session relying solely on a stolen bearer cookie to silently add a new passkey and delete all old credentials without step-up or risk controls.

## 10. Sessions after successful authenticator verification

A WebAuthn assertion is proof of a single authentication event; it is not a long-lived session. After the RP verifies it successfully, the application typically creates a session cookie or issues a separate token.

Session management principles:

1. Generate a fresh session ID after login to prevent session fixation.
2. Web cookies typically need `Secure`, `HttpOnly`, and appropriate `SameSite`; add CSRF protection for state-changing operations where needed.
3. Enforce idle/absolute lifetimes appropriate to risk, along with logout and revocation when an account is locked or a credential is suspected compromised.
4. Never store access tokens or session secrets in logs, URLs, or analytics data.
5. Check authorization on every request and resource; a passkey does not automatically grant business permissions.
6. Step up again for sensitive actions, and confirm the exact action details if the goal is protecting transaction intent.

If an access token is a bearer token, it can still be replayed if stolen. A phishing-resistant sign-in method does not automatically make downstream sessions/tokens replay-proof.

## 11. Recovery and backup authenticators

Account recovery is part of passwordless design. Users can lose their phone, break their security key, lose access to their sync account, or become unable to use biometrics/PIN.

A sound recovery design requires multiple backup options configured **before an incident occurs**, such as:

- Registering at least two independent authenticators when risk demands it.
- Using a backup security key stored securely.
- Synced passkeys through an ecosystem with a trustworthy recovery flow, after evaluating platform account risk.
- Random recovery codes displayed once and consumed atomically, if the service chooses to support them.
- Re-proofing or controlled support procedures for cases where all credentials are lost.

Never recover an account using only public information such as date of birth, relatives' names, or easily guessed security questions. The recovery path must not be significantly weaker than primary login; otherwise attackers will target recovery instead of breaking passkeys.

When recovery succeeds, consider:

1. Revoking suspicious sessions and tokens.
2. Revoking lost or uncontrolled authenticators.
3. Enrolling a new credential via a secure enrollment flow.
4. Notifying via an independent channel when appropriate.
5. Logging the event and monitoring for anomalous logins.

## 12. Threat model and implementation pitfalls

| Threat/mistake | Impact | Control |
| --- | --- | --- |
| Not checking challenge or accepting stale challenges | Assertion replay. | Random, flow-bound challenge with expiry and atomic single-use consumption. |
| Not checking origin/RP ID | May accept responses outside the intended context. | Origin allowlist, RP ID hash, and verification via a standard library. |
| Trusting client-supplied data | Can spoof principal, user verification, or credential state. | Server-side verification; retrieve metadata from the credential store. |
| Adding a passkey using only a weak session | Session-hijacking attacker can enroll their own credential. | Step-up, risk checks, notifications, and security change confirmation. |
| Storing private keys on the server | Expands blast radius if the database is breached. | Passkeys use a public-key model; the server stores only the public key and required metadata. |
| Requiring excessive attestation | Reduces compatibility and collects extra device data. | Require only when there is a specific assurance goal and clear privacy policy. |
| Treating UV as proof of legal identity | Over-inferring from local verification. | Distinguish credential control, local user verification, and identity proofing. |
| Having no backup authenticator | Users get locked out when losing a device. | Multiple credentials, secure recovery, and support processes. |
| Assuming sign counter always increases | Falsely rejects synced passkeys or valid authenticators. | Handle according to specification and authenticator characteristics. |
| Not managing sessions post-login | Session hijacking/replay despite strong passkey sign-in. | Secure cookies/tokens, expiry, revocation, and CSRF/XSS protection. |
| Relying on matching email to link accounts | Account takeover or mis-merging accounts. | Map via stable internal subject and verified linking workflows. |

~~~mermaid
flowchart TD
    A["Credential is registered"] --> B["Authenticator holds private key"]
    B --> C["RP issues fresh challenge"]
    C --> D["Authenticator signs per RP/origin"]
    D --> E["RP verifies response and state"]
    E --> F{"Valid and matches policy?"}
    F -->|No| G["Reject / record risk"]
    F -->|Yes| H["Create session"]
    H --> I["Per-request authorization"]
    I --> J["Step-up / recovery when needed"]
~~~

## 13. Design example: enabling passkeys for employee accounts

An organization wants employees to sign in to an internal portal with passkeys. Accounts are provisioned from HR records and tied to employee IDs.

**Enrollment:**

1. The employee signs in using an existing method or receives a scoped onboarding session.
2. The RP checks that the account is active, belongs to the right tenant, and the user is permitted to register an authenticator.
3. The RP generates a WebAuthn registration challenge bound to the session, user ID, and expiration.
4. The employee creates a passkey on their laptop; the authenticator verifies locally per policy.
5. The RP verifies the response, stores the credential ID/public key and metadata, and notifies about the new device.
6. For privileged roles, the organization can require an extra backup security key or policy-driven device checks.

**Login:**

1. The RP generates a fresh authentication challenge.
2. The employee picks the passkey in the browser or OS.
3. The authenticator verifies the user locally and signs the assertion.
4. The RP verifies challenge, origin, RP ID, signature, UP/UV, credential state, and account state.
5. The RP issues a new session; APIs continue checking the employee's roles and permissions on each operation.

**When a laptop is lost:**

- The employee uses a backup authenticator or an organization-approved recovery procedure.
- Administrators revoke the lost laptop's credential ID, evaluate active sessions, and notify about the event.
- The employee registers a new passkey via a verified enrollment flow.

In this example, the passkey authenticates control of a credential bound to the employee account. The HR system establishes employment status; authorization decides application access. Those three responsibilities must not be collapsed into one.

## 14. Authenticator-based login implementation checklist

Before taking passwordless login to production, verify:

1. **Authenticator:** Do you support platform, roaming, or synced passkeys? Are key protection levels and backup experiences clearly understood?
2. **Enrollment:** Who can add credentials, how are credentials bound to the right account, and are step-up and change notifications enforced?
3. **Challenge:** Is it random, fresh, flow-bound, and consumed once?
4. **WebAuthn verification:** Does the server verify challenge, origin, RP ID hash, credential ID, signature, UP/UV, and state using a standard library?
5. **Privacy:** Do you genuinely need attestation? Are device data and metadata collection minimized?
6. **Account selection:** Do discoverable credential and username-first flows handle enumeration, tenancy, and account mapping safely?
7. **Credential lifecycle:** Can users view, add, rename, revoke, flag lost credentials, and manage multiple authenticators?
8. **Session:** Is the session ID regenerated, are cookies/tokens protected, and are expiry and revocation clear?
9. **Authorization:** Do APIs enforce per-resource and per-tenant authorization after authentication?
10. **Recovery:** What happens if a user loses all devices? Is recovery protected commensurately with login?
11. **Accessibility:** Do users without compatible devices or unable to use biometrics have a safe alternative?
12. **Monitoring:** Are enrollment/login/revocation events logged without secrets, with anomaly detection and incident response workflows?

**Conclusion:** Authenticator-based login lets users prove control of a credential via an authentication component, and passkey/WebAuthn is the flagship passwordless implementation based on public-key cryptography. Phishing resistance comes from binding the credential to the RP ID/origin and validating responses per specification. A complete system must also protect enrollment, multiple authenticators, sessions, authorization, and recovery; if any of these paths is weak, accounts can still be compromised even when primary login is strong.
