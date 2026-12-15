# FIDO2

## 1. What Is FIDO2?

**FIDO2** is a set of authentication standards based on public-key cryptography, built to support secure sign-in, reduce password reliance, and resist phishing. The FIDO2 architecture combines two main components:

- **WebAuthn (Web Authentication):** A W3C web API standard enabling websites (relying parties) to request credential creation or authentication via an authenticator through the browser/platform.
- **CTAP (Client to Authenticator Protocol):** A FIDO Alliance protocol enabling a client platform to communicate with external authenticators, such as security keys over USB, NFC, or Bluetooth.

A concise way to remember it: **WebAuthn connects the web application to the browser/platform; CTAP connects the client platform to the authenticator**. Both work together to run a FIDO2 ceremony. The website receives no private key and does not need a shared password sent to the server.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, FIDO2 is foundational for understanding passkeys, credentials, phishing-resistant authentication, MFA, authenticator assurance, sessions, and recovery. Learners need to grasp both protocol operation and trust boundaries: relying party, browser, operating system, authenticator, server verifier, and public-key store.

After this lesson, learners can:

- Explain the relationship between WebAuthn, CTAP, and FIDO2.
- Describe the two ceremonies: credential registration and credential authentication.
- Explain the roles of challenge, origin, RP ID, public key, private key, UP, and UV.
- Distinguish platform authenticators, roaming authenticators, security keys, synced passkeys, and device-bound credentials.
- Identify the checks a server must enforce to prevent phishing, replay, and spoofing.
- Design enrollment, recovery, revocation, and sessions aligned with the threat model.

## 2. Architecture: WebAuthn + CTAP

FIDO2 is not a single algorithm. It defines how components exchange authentication requests and proofs.

~~~mermaid
flowchart LR
    U[User] --> B[Browser / Client]
    B <-->|WebAuthn API| RP[Relying Party website]
    B <--> P[Platform / OS authenticator]
    P <-->|CTAP if external authenticator used| K[Roaming authenticator / Security key]
    RP --> DB[(Credential store: public key)]
~~~

This diagram shows conceptual roles; in practice, the browser calls the WebAuthn API and coordinates with the operating system to locate a suitable authenticator. If an external authenticator is used, the client platform can communicate over CTAP.

| Component | Role | Example |
| --- | --- | --- |
| **Relying Party (RP)** | Website or service requesting authentication; identified by RP ID | example.test |
| **WebAuthn client** | Browser/platform component implementing the API, building client data, and relaying results | Browser on desktop or phone |
| **Platform authenticator** | Authenticator integrated into the device/platform | Biometric sensor and OS key store |
| **Roaming authenticator** | Authenticator usable across multiple compatible clients | USB/NFC/Bluetooth security key |
| **CTAP** | Protocol between client platform and external authenticator | CTAP2 over USB HID, NFC, or BLE depending on device |
| **Authenticator** | Creates and holds private keys, performs authentication operations per policy | Security key or platform authenticator |
| **RP server** | Generates challenges, stores public keys, verifies assertions, and manages accounts/sessions | Application backend |

### 2.1. WebAuthn Is Not CTAP

WebAuthn is the API and data format between the website and the browser/client. A web application does not directly open a CTAP channel to a USB security key. The browser and operating system handle authenticator selection and the appropriate communication.

CTAP is the protocol layer allowing the client platform to ask an external authenticator to perform operations like creating credentials or signing challenges. CTAP does not replace WebAuthn and is not a web API that websites call directly.

### 2.2. FIDO2 and FIDO U2F

FIDO U2F was the previous protocol generation, primarily supporting security keys as a second factor in sign-in flows. FIDO2 extends the model with WebAuthn and CTAP2, supporting multiple ceremony types, including credentials usable for passwordless sign-in depending on configuration.

Some authenticators supporting U2F/CTAP1 compatibility can be used as security keys in suitable flows, but one should not assume they support all modern FIDO2 or passkey features. When deploying, verify the actual capabilities of authenticators, browsers, and policies rather than relying solely on a FIDO label.

## 3. Public-Key Model

FIDO2 uses cryptographic key pairs generated per credential. Fundamentally:

1. The authenticator generates a private/public key pair during registration.
2. The private key is held by the authenticator or a platform-supported key management mechanism.
3. The public key and credential metadata are sent to the RP server and stored on the account.
4. During authentication, the authenticator signs data bound to the challenge and relying party.
5. The server verifies the signature using the stored public key.

~~~mermaid
sequenceDiagram
    participant A as Authenticator
    participant R as RP Server
    Note over A: Registration
    A->>R: Credential ID + public key + attestation data if any
    Note over R: Store public key and metadata
    Note over A,R: Subsequent Authentication
    R->>A: Fresh challenge and RP context via client
    A->>R: Assertion signed with private key
    R->>R: Verify signature with registered public key
~~~

**Difference from passwords:** the server does not need to store a shared secret that can be re-entered and sent over the network. If the public-key database is read, an attacker cannot create a valid assertion from the public key alone. However, account takeover can still occur through weak enrollment, weak recovery, session theft, or verifier bugs.

Private keys do not necessarily reside inside a dedicated physical chip in every case. Depending on the authenticator type and ecosystem, keys may be protected in device hardware, an OS security enclave, or synced via a provider. Specific configurations and assurance requirements must be evaluated.

## 4. The Two Core Ceremonies

FIDO2/WebAuthn defines two primary operations:

- **Registration / credential creation:** creates a new credential and binds its public key to an account at the RP.
- **Authentication / assertion:** proves control of a registered credential by signing a fresh challenge.

### 4.1. Registration Ceremony

Conceptual flow:

1. The user is already identified in the application; the server requires appropriate current authentication before adding an authenticator.
2. The RP server generates a random challenge and maintains flow state, principal, expiry, and RP context.
3. The browser calls the WebAuthn API with `publicKey` options from the server.
4. The authenticator creates a new credential and returns the credential ID, public key, and attestation object per options.
5. The browser sends the response to the server.
6. The server checks client data, challenge, origin, RP ID hash, ceremony type, attestation per policy, algorithm, and credential data.
7. The server stores the credential ID, public key, user handle, and required metadata bound to the principal.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant R as RP Server
    participant A as Authenticator
    C->>R: Request to begin registration
    R-->>C: Challenge + RP + user + authenticatorSelection
    C->>A: navigator.credentials.create()
    A-->>C: Credential ID + public key + attestation
    C->>R: Registration response
    R->>R: Verify challenge, origin, RP ID, attestation/policy
    R->>R: Store public key and credential metadata
    R-->>C: Registration succeeded
~~~

The server must never store the private key. Registration must also never be open to an anonymous request merely because the client supplies a username. The target account must be properly identified and adding an authenticator protected, as attackers may attempt to register their own key onto a victim's account.

### 4.2. Authentication Ceremony

Authentication flow:

1. The client requests to initiate FIDO2 sign-in.
2. The server generates a fresh challenge and returns appropriate options, optionally including a list of allowed credentials or permitting discoverable credentials.
3. The browser calls the WebAuthn API to obtain an assertion.
4. The authenticator verifies the user according to configuration and signs the challenge data.
5. The client submits the assertion to the RP server.
6. The server looks up the matching credential and verifies challenge, origin, RP ID hash, signature, UP/UV flags, and relevant policies.
7. If valid, the server updates authentication state and issues a session/token per policy.

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant R as RP Server
    participant A as Authenticator
    C->>R: Begin sign-in
    R-->>C: Challenge + RP context + allowCredentials if any
    C->>A: navigator.credentials.get()
    A-->>C: Assertion: authenticatorData + clientDataJSON + signature
    C->>R: Authentication response
    R->>R: Verify challenge, origin, RP ID, flags, signature
    R->>R: Resolve principal and policy
    R-->>C: Session/token if authentication completes
~~~

**Every authentication attempt must use a fresh challenge.** Never accept old assertions, expired challenges, or responses from another flow. A valid signature not bound to a pending transaction is insufficient to authenticate the current request.

## 5. Key Data Fields to Understand

A WebAuthn response contains multiple layers of data. Not every field shares the same origin or meaning.

| Field | Origin/Meaning | Server-Side Check |
| --- | --- | --- |
| **credential ID** | Credential identifier generated by the authenticator | Look up registered credential, bind to correct principal |
| **clientDataJSON** | Client ceremony data such as type, challenge, origin | Parse safely; verify type, challenge, and origin |
| **authenticatorData** | Authenticator-generated data including RP ID hash, flags, and sign counter | Verify RP ID hash, flags, and counter per policy |
| **signature** | Signature created with the credential's private key | Verify against stored public key |
| **attestationObject** | Authenticator registration proof, potentially containing attestation statement and credential data | Verify per attestation policy if required by RP |
| **userHandle** | RP-scoped user identifier, when returned | Cross-check against linked account/credential |
| **transports** | Hints of transports supported by the credential | Primarily for UX; not standalone security proof |

### 5.1. Challenge

Challenges must be generated using a cryptographic random number generator, be sufficiently long, have an expiration, and be bound to the exact flow. The server should store the challenge in a pending state, consume it upon valid completion, and reject expired or already used challenges.

Never accept a client-generated challenge as the source of truth. The client echoes back the server-issued value, and the server must compare it against stored state.

### 5.2. Origin and RP ID

**Origin** typically includes the scheme, host, and port of the page initiating the ceremony. The server verifies that the origin is in the allowed list. **RP ID** is the relying party identifier for which the credential was created; `authenticatorData` contains the hash of the RP ID.

The two concepts are related but not identical. Avoid loose hostname string matching or allowing unnecessary subdomains. For instance, an RP ID of `example.test` has a different scope than `login.example.test`; choosing the RP ID affects which subdomains can participate.

WebAuthn binds credentials to the relying party so that a phishing site on a different origin cannot use a real website's credential to authenticate validly if the server performs proper checks. Skipping origin or RP ID checks breaks a crucial part of phishing resistance.

### 5.3. User Presence (UP) and User Verification (UV)

- **UP — User Presence:** indicates an interaction confirming user presence supported by the authenticator, such as tapping a security key.
- **UV — User Verification:** indicates the authenticator performed a local user verification step via its supported mechanism, such as a device PIN or biometrics.

UP is not equivalent to UV. A security key tap proves physical interaction/presence, not necessarily that a specific user was verified. If policy requires UV, the server must verify the UV flag in authenticator data per standard and configuration.

Do not trust the browser displaying a biometric prompt as sole proof. The server must verify the assertion and flags supplied by the authenticator within the signed data.

### 5.4. Backup Eligibility and Backup State

The **BE** and **BS** flags in authenticator data relate to backup eligibility and backup state in supporting WebAuthn versions. They help the RP understand whether a credential is backup/sync-capable and whether it is currently backed up.

These flags can inform policy and credential management, but do not by themselves prove a sync provider meets a specific security bar or that a user satisfies a particular AAL. Interpret them per the specification and policy, avoiding assigning assurance levels from a single bit.

### 5.5. Signature Counter

Some authenticators provide a sign counter that increments per use to help detect cloned credentials. However, many synced passkeys or modern authenticators may return a counter of 0 or fail to guarantee monotonic increments across devices. The RP must apply rules appropriate to the credential type—neither rejecting all passkeys just because the counter stays flat, nor ignoring counter signals when policy and authenticator support them.

## 6. Platform Authenticators and Roaming Authenticators

| Type | Characteristics | Examples | Notes |
| --- | --- | --- | --- |
| **Platform authenticator** | Integrated with device/OS, typically using platform key protection and user verification | Windows Hello, Touch ID/Face ID in compatible WebAuthn flows | Platform-dependent; keys may sync depending on ecosystem |
| **Roaming authenticator** | External device connectable to multiple clients | USB, NFC, or BLE security keys | Requires lost-key management and backup credentials |
| **Synced passkey** | Credential syncable across devices via an ecosystem | Passkey in a sync-supporting credential manager | Adds trust reliance on sync account, cloud recovery, and provider protections |
| **Device-bound credential** | Key bound to a device or security module, not synced per configuration | Certain security keys or platform configurations | Must understand exportability, backup, and device replacement |

Not every platform authenticator creates synced passkeys, and not every security key shares identical UV or attestation capabilities. Check actual capabilities rather than inferring them from device category.

## 7. Discoverable Credentials and Usernameless Sign-In

WebAuthn supports **discoverable credentials** (formerly often called resident credentials). With this type, the authenticator stores enough information to select a credential for an RP without the server sending a list of credential IDs upfront.

This enables a **username-less** experience: the user selects an account/passkey from the authenticator, and the server uses the credential ID or user handle to identify the principal. However, username-less does not mean the server skips account verification. The server must still verify the registered credential, signature, challenge, origin, RP ID, and account status.

A possible flow:

1. Server issues a challenge and requests discoverable credentials.
2. Browser/authenticator presents matching credentials for the RP.
3. Authenticator returns an assertion along with credential ID and optionally `userHandle`.
4. Server looks up the credential ID in its store, cross-checks `userHandle` if present, and verifies the signature.
5. Server constructs an authentication context for the resolved principal.

The **user handle** should be a stable internal identifier containing no email or direct personal info if unnecessary. Design handling for multiple credentials per account, multiple accounts on the same authenticator, and revoked credentials.

## 8. Attestation: Proving Authenticator Properties During Enrollment

Attestation is a mechanism that can inform the RP about the provenance/type of an authenticator during registration. It is not the same as a sign-in assertion, nor is it direct proof of the user's legal identity.

An RP can:

- Accept `none` attestation to minimize device data collection.
- Require specific attestation in managed-device environments or for compliance needs.
- Verify attestation signatures, certificate chains, trust anchors, and metadata per policy.
- Use the FIDO Metadata Service or another trusted metadata source to evaluate authenticator models, security status, and related details.

Attestation can strengthen device risk management, but also introduces fingerprinting or device-linking risks. Carefully evaluate what data is collected, retention duration, access controls, and whether model verification is genuinely necessary.

**Attestation does not replace user verification, authorization, or assertion verification.** An authenticator of an accepted model can still be lost or misused; sessions and permissions must be governed separately.

## 9. Passkeys, FIDO2, and the Passwordless Experience

A **passkey** is an implementation of public-key credentials aimed at a simplified sign-in experience, typically built on WebAuthn/FIDO. Depending on the ecosystem, passkeys may be synced across devices or bound to a specific device.

FIDO2 supports passwordless sign-in when the RP allows discoverable credentials and the authenticator performs user verification per policy. However, FIDO2 can also serve as a second factor or replace one step in an existing flow; not every FIDO2 flow is automatically passwordless.

| Term | Practical Meaning |
| --- | --- |
| **FIDO2** | Architecture/standards combining WebAuthn and CTAP |
| **WebAuthn credential** | Public-key credential registered for an RP |
| **Passkey** | FIDO public-key-based credential, often designed for reuse across a user's devices/platforms |
| **Security key** | Physical authenticator that may support FIDO2/WebAuthn |
| **Passwordless** | Flow that does not require the user to type a password |
| **Phishing-resistant** | Proof bound to relying party/origin and properly verified by the verifier |

Do not call every passwordless method a passkey. Magic links, email OTPs, and SMS OTPs can be passwordless, yet they lack WebAuthn's cryptographic binding to the RP.

## 10. Preventing Phishing and Replay

### 10.1. Phishing Resistance

WebAuthn resists phishing because credentials are tied to an RP ID and client data includes the origin. A phishing page on another origin cannot compel the authenticator to sign for the real RP in a server-accepted way if the server verifies properly.

Conditions:

- RP ID is chosen accurately and is not overly broad.
- Origin is verified against a strict allowlist.
- Challenges are server-issued and server-verified.
- Signatures are verified with the public key of the right credential.
- No weak fallback undermines the benefit, such as easily hijacked email recovery.
- New credential enrollment is protected as a sensitive action.

### 10.2. Replay Resistance

Random, time-limited challenges prevent old assertions from being reused. The server must store challenge state, bind it to the flow/principal, and enforce single-use consumption. A valid response for a previous challenge must never be accepted for a new login.

FIDO2 does not automatically protect everything after sign-in. If a session cookie is stolen, an adversary can use the issued session until revoked or expired. Therefore, session TTLs, rotation, revocation, cookie/token hardening, and step-up authentication for sensitive actions remain essential.

## 11. Threat Model: Common Implementation Flaws

| Risk | How It Happens | Control |
| --- | --- | --- |
| **Skipped origin check** | Accepting assertions from disallowed websites | Origin allowlist, test invalid origins |
| **Wrong RP ID** | Overly broad RP ID or inaccurate checks | Choose minimal necessary RP ID and verify RP ID hash |
| **Challenge replay** | Accepting old responses or reused challenges | Fresh nonce/challenge, TTL, consume-once |
| **Enrollment takeover** | Attacker adds their public key to victim's account | Reauthentication/step-up, audit, notification, account binding |
| **Credential confusion** | Using a credential ID outside the principal or tenant | Verify credential–principal–RP mapping |
| **Ignored UV** | Policy requires user verification, but server only checks UP | Verify UV flag per requirement |
| **Trusting client state** | Client sends `passkeyVerified=true` flag | Trust only the server verifier checking the assertion |
| **Attestation misconfiguration** | Trusting certificates/metadata with wrong trust anchors | Validate chains, metadata, and policy |
| **Counter false positives** | Rejecting synced passkeys because counter stays flat | Interpret counter by authenticator type and standard |
| **Sync account takeover** | Cloud account syncing passkeys is compromised | Assess recovery and protection of sync accounts |
| **Recovery bypass** | Weak email reset substitutes for strong passkeys | Commensurate recovery assurance, privilege limits, and review |
| **Session hijacking** | Cookie stolen after WebAuthn login | Secure/HttpOnly/SameSite, TTL, rotation, revocation, CSRF/XSS controls |
| **Credential loss** | User loses sole device/key | Backup credentials, secure recovery, and revocation |

An implementation must test error branches and fallbacks as well. The primary sign-in path may be very strong while re-registration or recovery becomes the weakest link.

## 12. Server Implementation: Verification Checklist

The server must handle registration and authentication as stateful transactions. A conceptual checklist:

### 12.1. Registration

- Target account/principal is identified and enrollment flow is authorized.
- Challenge is server-generated, random, unexpired, and bound to the right flow.
- Verify client data `type` is credential creation ceremony.
- Verify challenge and origin.
- Verify RP ID hash in authenticator data.
- Verify attestation per policy; if required, validate chain and metadata.
- Verify credential public key, credential ID, algorithm, and user handle.
- Verify the credential is not duplicated or bound to the wrong account.
- Store public key and required metadata; never store private key.
- Log audit events and notify of enrollment per policy.

### 12.2. Authentication

- Fresh challenge is issued and unexpired.
- Verify client data `type` is assertion retrieval ceremony.
- Verify challenge and origin allowlist.
- Verify RP ID hash.
- Look up the registered credential public key.
- Verify signature over standard-specified data.
- Check UP/UV per policy.
- Cross-check `userHandle`/principal if returned.
- Interpret sign counter and backup flags appropriately for the credential type.
- Check account/credential status and risk policy.
- Consume challenge, build server-side auth context, and issue appropriate session/token.
- Never let the client declare assurance level or principal.

**Recommendation:** use a maintained and tested WebAuthn server library; do not write custom parsers or cryptographic verifiers without appropriate expertise and testing. Keep track of library versions, WebAuthn/CTAP specs, and security updates.

## 13. Example Server-Side Data Structures

An internal data model may include:

~~~ts
type WebAuthnCredential = {
  credentialId: Uint8Array;
  publicKey: Uint8Array;
  userHandle: Uint8Array;
  rpId: string;
  userId: string;
  signCount: number;
  transports?: string[];
  backupEligible?: boolean;
  backupState?: boolean;
  createdAt: string;
  lastUsedAt?: string;
  status: "active" | "revoked";
};

type WebAuthnChallenge = {
  challengeId: string;
  challenge: Uint8Array;
  userId?: string;
  purpose: "registration" | "authentication";
  expiresAt: string;
  consumedAt?: string;
};
~~~

This is a **conceptual model**, not a mandatory standard schema. Implementation requires handling serialization, indexing, uniqueness, transactions, tenant boundaries, sensitive credential data, and retention rules. Do not store raw attestation or excessive telemetry without clear purpose and retention policy.

## 14. Credential Lifecycle: Add, Lose, Revoke, and Recovery

FIDO2 reduces password dependence but does not eliminate lifecycle management needs:

1. **Adding credentials:** only via an authenticated enrollment flow; require step-up for sensitive actions.
2. **Displaying credentials:** users can identify devices/credentials via suitable metadata, such as user-chosen names, creation dates, and last-used timestamps.
3. **Changing devices:** support registering a new credential before removing an old one when safe.
4. **Losing an authenticator:** provide ways to report loss and revoke affected credentials/sessions.
5. **Recovery:** evaluate sync accounts, backup credentials, recovery codes, and manual verification; do not leave the recovery path significantly weaker.
6. **Revoking:** update credential status on the server, revoke sessions/tokens per policy, and write audit logs.
7. **Offboarding:** for enterprise accounts, revoke credentials and devices when employees depart or devices become unmanaged.

If an account has only a single passkey on a phone and the user loses that phone, having no backup method leads to lockout. Conversely, overly easy recovery lets attackers register their own passkeys. Design must balance accessibility with assurance.

## 15. Privacy and Accessibility

FIDO2 is designed to minimize sharing secrets with websites, yet implementations can still collect sensitive metadata.

- Require attestation only when clearly needed.
- Do not use attestation or credential metadata to fingerprint users beyond stated security purposes.
- Do not store unnecessary device/transport information unless it serves policy or UX.
- Clearly explain where passkeys are stored/synced by platform and how to manage devices.
- Support multiple authenticators, backup devices, and recovery flows.
- Test WebAuthn dialogs with assistive technologies, real browsers, and real devices.
- Do not force users to supply biometrics to the website; user verification can happen locally via any suitable authenticator mechanism.
- Protect account linking data, credential IDs, user handles, and audit logs under privacy policies.

## 16. FIDO2 Implementation Evaluation Checklist

| Question | Sign of Good Implementation |
| --- | --- |
| Are WebAuthn and CTAP understood properly? | Website uses WebAuthn; client platform talks to external authenticators via CTAP |
| Are RP ID and origin accurate? | Explicit allowlists, no arbitrary wildcards |
| Are challenges secure? | Random, fresh, time-limited, flow-bound, consumed properly |
| Is registration protected? | Authenticated principal, step-up, binding checks, and audit |
| Does server verify signatures? | Registered public key, exact ceremony data |
| Are UP/UV checked? | Matches policy; presence not confused with user verification |
| Is attestation justified? | Clear policy, valid trust anchors/metadata, privacy considered |
| Are synced passkeys handled properly? | BE/BS and sign counter understood; AAL not inferred from one flag |
| Are backup credentials supported? | Supports multiple authenticators and lost-device flows |
| Is recovery weaker than login? | Threat-modeled, rate-limited, step-up, notifications, and audit |
| Are sessions protected? | TTL, rotation, revocation, secure cookies/tokens |
| Are phishing/replay tested? | Wrong origin, wrong RP ID, old challenge, and fake assertions rejected |
| Are privacy/accessibility addressed? | Minimal attestation, assistive tech and multi-device support |

### Self-Check Scenarios

**Scenario 1:** A website receives a WebAuthn response, decodes the JSON, and sees the credential ID exists in the database. Can it sign the user in immediately?

**Answer:** No. It must verify the challenge, origin, RP ID hash, signature, UP/UV flags, and credential/principal mapping per the standard.

**Scenario 2:** An authenticator reports `UP=true` but `UV=false`, while policy requires user verification. Should it be accepted?

**Answer:** No. UP proves only user presence; when policy requires UV, the verifier must enforce UV.

**Scenario 3:** A synced passkey's sign counter does not increment. Can we conclude the credential was cloned?

**Answer:** Cannot conclude solely from the counter. Must interpret based on authenticator type, backup/sync behavior, and policy.

**Scenario 4:** The server verifies the signature correctly but accepts any origin. Is it still phishing-resistant?

**Answer:** No. Origin and RP ID binding are core requirements; a valid signature without verifying the recipient can still create a trust boundary failure.

**Scenario 5:** A user loses their device, and support adds a new passkey using only an email link. Is this commensurate recovery?

**Answer:** Not by default. Must evaluate email trustworthiness, risk, account value, and additional verification/step-up requirements.

## 17. Takeaways

**FIDO2 combines WebAuthn and CTAP to authenticate using public-key cryptography.** WebAuthn is the interface between the website and browser/platform; CTAP is the protocol between the client platform and external authenticators. During registration, the authenticator creates a credential and the RP stores the public key. During authentication, the authenticator signs a fresh challenge and the server verifies the assertion against the exact relying party.

FIDO2's strength comes from credentials being bound to the RP ID/origin, private keys never being sent to websites, and the verifier checking challenges/signatures. Yet an implementation is only secure when enrollment, UP/UV, attestation policy, sessions, recovery, revocation, and authorization are all designed properly. Evaluate **the full credential lifecycle and trust boundaries**, not just whether the browser displays a passkey button.
