# Biometric unlock

## 1. What is biometric unlock?

**Biometric unlock** is a mechanism that uses a device owner's biological traits, such as a fingerprint or face, to permit unlocking a device, unlocking an app, or using a protected credential. On modern phones, applications typically invoke biometric APIs provided by the operating system. The OS interacts with the sensor, secure execution environment, and platform verification mechanisms.

Biometric unlock is normally a **local verification** operation. Fingerprint or facial data is processed inside the device; apps do not need and should not collect biometric templates. The app's server generally never receives biometric data. Instead, the local verification result can unlock a local session or authorize using an OS-protected cryptographic key.

The key point is never to equate unlocking an app with authenticating an identity remotely. If an app merely reveals screens after Face ID/fingerprint succeeds, the server has received no fresh cryptographic proof that the user just verified. If the app uses a device-bound private key requiring biometric verification before signing a server challenge, the server can verify that signature without receiving biometric data.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, biometric unlock connects authentication factors, device security, passkeys, credential lifecycle, sessions, and trust boundaries. Secure design must define exactly what biometrics unlock, which keys are authorized, which fallbacks are permitted, and what happens when users add/remove biometrics or switch devices.

After this lesson, learners can:

- Distinguish local biometric verification from remote authentication.
- Explain the roles of the OS biometric framework, TEE, and Secure Enclave.
- Use Android `BiometricPrompt`/Keystore and iOS `LocalAuthentication`/Keychain for their intended purposes.
- Protect cryptographic keys with user authentication requirements.
- Distinguish biometric unlock, device passcode, and passkey user verification.
- Design fallbacks, lockout handling, enrollment changes, and recovery.
- Evaluate privacy, spoofing, rooted/jailbroken devices, and app lifecycle.
- Test cancellation, fallbacks, biometric enrollment changes, key invalidation, and remote challenges.

## 2. Two distinct models: local unlock vs. remote authentication

The exact same Face ID or fingerprint prompt UI can serve two very different security goals.

### 2.1. Local app unlock

The app asks the OS to verify biometrics. If successful, the app unlocks a local data store or resumes displaying a protected session.

Examples:
- Re-opening a banking app after the user already logged in earlier.
- Unlocking a screen backed by data encrypted with a key in Keychain/Keystore.
- Unlocking a local refresh token or secret used for the active session.
- Confirming the user is currently holding the device before revealing private content.

In this model, the server might not receive a new request. The biometric outcome is purely a local signal to the app. If the app simply sets `isAuthenticated=true` in the callback and lets API calls proceed with an old token, you must evaluate token lifetime, session state, and the risk of app state tampering.

### 2.2. Remote authentication via proof-of-possession

When the server needs proof that a device performed user verification, the app can use a private key generated and protected in hardware or a keystore. The private key is configured to require user authentication prior to use.

General flow:
1. The server generates a random challenge bound to account, session, action, or transaction.
2. The app requests biometric verification through the OS.
3. Upon success, the OS authorizes signing with the protected private key.
4. The app signs the challenge or transaction data with the private key.
5. The server verifies the signature against the registered public key, checking challenge freshness, expiry, audience, and transaction binding.
6. The server makes an authentication/authorization decision per policy.

The server never needs to know which finger or face the user presented. It verifies that the device holding the private key produced a valid signature; user verification is enforced by the platform and key/attestation properties under the chosen trust model.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Mobile App
    participant OS as Biometric Framework / Secure Hardware
    participant S as Server
    U->>A: Request sensitive operation
    A->>S: Request challenge
    S-->>A: Nonce + transaction context
    A->>OS: Request biometrics and private key use
    OS->>U: Biometric verification
    U->>OS: Complete verification
    OS-->>A: Authorize signing with protected key
    A->>S: Signature + key reference + challenge
    S->>S: Verify signature, freshness, binding, and policy
    S-->>A: Decision result
~~~

### 2.3. Comparison table

| Feature | Local app unlock | Remote proof-of-possession |
| --- | --- | --- |
| Goal | Unlock UI or data on the device | Prove key control to the server |
| Biometric data | Processed locally by OS | Still processed locally by OS |
| Proof sent to server | Possibly none | Signature over challenge or transaction |
| Key | Possibly just a local encryption key | Private key bound to device and user-verification policy |
| Replay protection | Session/app state policy | Single-use challenge, expiry, transaction binding |
| Assurance | Depends on how app protects local state | Depends on key protection, enrollment, and server validation |

Never claim remote authentication simply because the app showed a biometric prompt. Always identify what proof the server receives and how that proof binds to the principal.

## 3. Biometric factors and the limits of biometrics

Biometrics are physical or behavioral traits usable to identify/verify a person. Common mobile modalities:
- Fingerprint.
- Facial recognition.
- Certain platforms may support additional biometric traits.

Biometrics offer high convenience since users need not memorize a secret. However, they differ from passwords:
- Users cannot easily change fingerprints or faces if templates are exposed.
- Sensors and algorithms have non-zero false accept and false reject rates.
- Verification quality varies by device, sensor conditions, and platform policy.
- Biometric matching does not by itself prove intent for a specific transaction.
- Not every biometric modality on every device offers equal assurance.

### 3.1. False Accept and False Reject

- **False Accept Rate (FAR):** probability that the system mistakenly accepts an unauthorized person.
- **False Reject Rate (FRR):** probability that the system mistakenly rejects a legitimate user.

Both metrics depend on sensors, algorithms, environment, and configuration. App developers generally do not tune OS matching thresholds; they select appropriate APIs/policies and rely on platform-documented assurance.

Do not compare vendor marketing numbers directly when measurement conditions and definitions differ. For sensitive apps, use platform authenticators with an appropriate security class and require key protection per policy.

### 3.2. Liveness and presentation attacks

Attackers may attempt to spoof sensors using photos, videos, masks, fingerprint molds, or artificial artifacts. Sensors and OSes may employ liveness detection, depth sensing, or presentation-attack countermeasures.

Apps should not replace these mechanisms with a plain camera feed or roll custom recognition algorithms. Use OS APIs and evaluate which biometric/platform classes are acceptable for the purpose. Never assume identical anti-spoofing strength just because two devices both have a biometric sensor.

### 3.3. Biometrics are not rotatable secrets

If a password leaks, the user can change it. If a biometric template leaks, the user cannot easily swap fingerprints or faces. Therefore:
- Never collect or store templates on the backend.
- Never send fingerprint/face images to the server.
- Never log biometric data into logs or analytics.
- Let the OS manage templates and matching.
- Use revocable/rotatable cryptographic keys for remote proof.
- Provide alternative fallback/recovery methods when biometrics cannot be used.

## 4. Where does biometric matching live?

On modern devices, templates and matching logic are typically managed by the OS and secure hardware. The app requests a policy; the platform returns success, failure, cancellation, or a fallback request.

Components may include:
- Sensor: captures fingerprint/face signals.
- OS biometric service: orchestrates enrollment and authentication.
- Trusted Execution Environment (TEE) or Secure Enclave: processes or protects data/keys per platform.
- Keystore/Keychain: manages keys and access control.
- Application: requests verification and reacts to the outcome.
- Backend: verifies signatures/tokens if the flow needs remote proof.

Not every device shares the same hardware architecture. Apps must rely on API-reported capabilities and security levels rather than assuming all biometrics run in identical secure hardware.

### 4.1. Templates must not enter the app

Applications should not read raw fingerprint images, face templates, or internal matching data. OS APIs expose only the verification outcome and/or permit operations on protected keys.

If an SDK demands uploading face/fingerprint images to match remotely, that is a completely different model from platform biometric unlock and creates severe privacy, data-protection, and compliance risks. It requires explicit legal basis, consent, security review, and a dedicated threat model; never treat it as the default pattern.

### 4.2. User verification vs. user presence

User presence indicates a confirmation/presence gesture on the authenticator. User verification indicates the authenticator verified the user via a supported method such as biometrics or PIN.

The two concepts are not synonymous. In WebAuthn/passkeys, the server can inspect the User Verified flag in authenticator data if policy requires it. For local app unlock, an OS success callback carries meaning only within the scope of the invoked API/policy.

## 5. Android: BiometricPrompt

Android provides **BiometricPrompt** for apps to request OS biometric authentication. The app never reads templates or runs matching. The framework orchestrates the prompt UI and results across supported device authenticators.

Common choices:
- **BIOMETRIC_STRONG:** biometrics meeting Android's strong class criteria.
- **BIOMETRIC_WEAK:** biometrics in a weaker class; suitable for certain convenience cases but not equivalent to strong.
- **DEVICE_CREDENTIAL:** device PIN, pattern, or password, depending on policy and API version.

For sensitive cryptographic operations, use crypto-based authentication and require suitable authenticators—typically `BIOMETRIC_STRONG` when key policy demands strong biometrics. Never select `BIOMETRIC_WEAK` and assume equivalent private key protection.

### 5.1. BiometricPrompt for local unlock

The app builds a `BiometricPrompt`, supplies clear prompt text, and handles callbacks:
- Authentication succeeded.
- Authentication failed.
- Authentication error or lockout.
- User canceled or system canceled.

A success callback should not grant open-ended blanket permission. Bind the result to a specific action, short timeframe, and current app state. When the app backgrounds or the session changes, re-evaluate per lifecycle policy.

### 5.2. CryptoObject and Android Keystore

For remote proofs or unlocking encryption keys, the app can create an Android Keystore key requiring user authentication before use. `BiometricPrompt` can attach a `CryptoObject` wrapping a cryptographic operation such as `Cipher`, `Signature`, or `Mac`.

General flow:
1. Generate a key in Android Keystore with user authentication required.
2. Configure authenticator type and authentication validity duration per purpose.
3. When signing a challenge, initialize `Signature` with the private key.
4. Pass `Signature` inside `CryptoObject` to `BiometricPrompt`.
5. After verification succeeds, complete the signing operation.
6. Send the signature to the server to verify against the public key and challenge.

~~~text
keyGen = AndroidKeyStoreKeyGenerator()
keyGen.setUserAuthenticationRequired(true)
keyGen.setAllowedAuthenticators(BIOMETRIC_STRONG)
privateKey = keyGen.generateKeyPair()

signature = Signature.getInstance("SHA256withECDSA")
signature.initSign(privateKey)

cryptoObject = BiometricPrompt.CryptoObject(signature)
prompt.authenticate(promptInfo, cryptoObject)

// In onAuthenticationSucceeded:
// obtain the authenticated Signature from CryptoObject
// sign the server challenge and submit the signature
~~~

This is illustrative pseudocode, not complete Kotlin code. Follow the target Android version's API level, AndroidX/Platform APIs, and key configuration rules.

### 5.3. Device credential fallback on Android

If permitted by policy, `BiometricPrompt` can support device credentials such as PIN/pattern/password. Understand that this fallback changes assurance: success may originate from a device credential rather than biometrics.

If business policy strictly requires biometrics, do not enable device credential fallback and then tell the server the user verified biometrically. If general user verification is the goal, device credentials may be acceptable provided the authentication context is recorded accurately.

### 5.4. Biometric enrollment changes and key invalidation

Android Keystore provides options to invalidate keys when biometric enrollment changes, depending on how the key is created and configured. For instance, `setInvalidatedByBiometricEnrollment(true)` can invalidate biometric-bound keys when biometric enrollment changes per API semantics.

This is useful when an app wants to ensure only biometrics enrolled at key-creation time can unlock the key. If a user adds a new fingerprint or changes enrollment, the app can require re-enrolling the credential/key via a verified flow.

Never enable invalidation without a recovery plan. Invalidated keys can render data encrypted with that key permanently undecryptable. Distinguish keys protecting recoverable data from keys used to sign challenges that can simply be re-registered.

### 5.5. StrongBox and hardware-backed keys

StrongBox Keymaster/KeyMint is a dedicated secure hardware environment on some devices. Keystore can report whether a key is hardware-backed and provide its security level. Apps must check capabilities via API and policy; never assume every Android device includes StrongBox.

If the threat model demands hardware-backed keys, reject non-compliant devices or apply a controlled lower-assurance tier. Never infer hardware protection solely from device model names or Android version numbers.

## 6. iOS: LocalAuthentication

iOS provides **LocalAuthentication** for apps to ask the OS to verify the user via Face ID or Touch ID, depending on hardware. The app uses `LAContext` to evaluate policies and receive results. The app never reads biometric templates.

Common policies:
- **deviceOwnerAuthenticationWithBiometrics:** requires biometrics.
- **deviceOwnerAuthentication:** allows device owner verification, which may fall back to passcode per platform behavior.

Choose the policy based on the goal. If biometrics are strictly required, do not substitute a passcode-allowing policy and log the result as biometric. If general user presence/owner authentication is acceptable, document the policy and audit accurately.

### 6.1. LocalAuthentication for local unlock

The app creates an `LAContext`, checks whether the policy can be evaluated, and invokes evaluation. Outcomes include success, failure, user cancel, system cancel, biometric lockout, or unavailability.

Requirements:
- Handle every error code explicitly.
- Do not count cancellation as a password authentication failure.
- Do not unlock the app if the session has expired or the account was revoked.
- Do not keep success state indefinitely.
- Invalidate contexts and clean up temporary data appropriately.
- Display a safe fallback when Face ID/Touch ID is unavailable.

### 6.2. Keychain and access control

Keychain can store keys or secrets with access control requiring user presence or biometrics. Common access control flags:
- **biometryAny:** allows any biometric enrolled on the device per platform semantics.
- **biometryCurrentSet:** binds to the current biometric set; enrollment changes can render the item inaccessible.
- **userPresence:** requires user presence via OS-supported mechanisms, potentially including passcode/biometrics per policy.

Use Keychain access control to protect secrets/keys; never simply invoke `LocalAuthentication` and save a boolean flag in `UserDefaults`. Such booleans can be tampered with if app state is manipulated.

### 6.3. Secure Enclave

Secure Enclave is a hardware security subsystem on supported Apple devices. Private keys can be generated inside Secure Enclave with Keychain access controls requiring user authentication prior to operations.

When used for remote proofs:
1. Generate the private key in Secure Enclave with appropriate settings.
2. Register the public key with the server.
3. The server creates a random challenge bound to account and action.
4. The app requests signing using `LAContext`/Keychain access control.
5. The OS prompts for Face ID/Touch ID or fallback per policy.
6. The key signs the challenge.
7. The server verifies the signature and challenge status.

Never export private keys from Secure Enclave. Having Secure Enclave does not automatically prove every request had user verification; configure access controls properly and verify actual flow behavior.

### 6.4. BiometryCurrentSet and enrollment changes

Access controls bound to the current biometric set can make Keychain items inaccessible whenever a user adds or deletes a biometric. This is an option for detecting enrollment changes and forcing key re-registration.

Inform users clearly that changing Face ID/Touch ID may require re-verification or device re-enrollment. Never silently downgrade to a weaker method without policy approval.

## 7. Biometric unlock and passkeys

Passkeys use public/private key pairs under WebAuthn/FIDO. Biometrics can act as a local user verification method allowing the authenticator to use its private key. The server receives a signed assertion and verifies challenge, origin, RP ID, credential, and flags per protocol.

Distinguish:
- Biometric app unlock: unlocks local UI/data.
- Biometric-gated key: allows a key to perform an operation after local verification.
- Passkey: WebAuthn/FIDO credential used to authenticate to a relying party.
- Biometric data: OS-managed templates; never data the server should receive.

A passkey may require biometrics, a PIN, or another user verification method depending on the authenticator. Therefore, the server must check the user-verified flag and policy; never assume every passkey assertion used a fingerprint or face.

### 7.1. Synced passkeys vs. device-bound keys

Passkeys can sync through a credential provider ecosystem or remain bound to a device/security key. Synced models improve recovery and multi-device use; device-bound keys suit requirements for managed devices or non-exportable keys.

Never assume all passkeys are hardware-bound or all passkeys require biometrics. Relying parties must depend on protocol flags, attestation policies (if used), and defined assurance profiles.

### 7.2. Do not roll custom passkey protocols

Use maintained WebAuthn/FIDO libraries and platform credential APIs. Never send a biometric boolean from the app to the server and call it a passkey. Remote authentication requires cryptographic assertions bound to challenges and RP/origin per standard.

## 8. Fallbacks: device passcode, PIN, and recovery

Biometrics can fail due to wet fingers, sensor faults, facial changes, lighting, lockout, or the user disabling biometrics. Apps require explicit fallbacks.

Options:
- Device passcode/PIN via OS authentication policy.
- Account password if policy permits.
- Another passkey or security key.
- Recovery flow with suitable identity proofing.
- Controlled, audited support-assisted recovery.

Fallbacks are often the weakest link if easily abused. Never pair strong biometrics with a bypass via a fixed in-app PIN, weak email code, or unverified support override.

### 8.1. Distinguishing device credentials from account credentials

A device passcode protects the device and can be used by the OS to unlock keys. An account password authenticates to the service. Both belong to separate trust domains.

If an app accepts device credentials, the server must not automatically treat that as an account password or an independent server-verified MFA factor. Clearly distinguish local policy from remote proof.

### 8.2. Recovery when biometrics change

If a key is invalidated after an enrollment change:
1. The app detects the key is no longer usable.
2. The app asks the user to verify via the defined recovery policy.
3. The server evaluates session, risk, and required proofing.
4. The app generates a new key and registers the new public key.
5. The server revokes the old key and logs an audit event.
6. The app sends a change notification to a verified channel.

Do not allow simply opening the app with an old session to register a new key and delete the old one if the threat model requires independent verification.

## 9. Lockout, rate limiting, and session lifecycle

The OS usually manages biometric attempt limits and may demand the device passcode after repeated failures. Apps must respect API lockout states rather than rolling custom camera/fingerprint matching.

Principles:
- Respect OS-returned lockouts.
- Avoid infinite prompt loops.
- Enforce app-level cooldowns or limits for sensitive operations.
- Never count biometric failures against password failure counters.
- Distinguish user cancellation, sensor unavailable, not enrolled, and lockout.
- Never try resetting OS lockouts by switching screens or creating new contexts.
- Never keep sessions open indefinitely after a single biometric success.

### 9.1. Session timeouts

Biometric unlock must not turn a server session into a non-expiring session. The app can hold a protected refresh token or local session handle; the server still enforces access token expiry, refresh policies, idle timeouts, absolute timeouts, and revocation.

When the user unlocks the app locally, check:
- Account/session remains active.
- Tokens are unexpired or refreshable per policy.
- Device/key has not been revoked.
- App is not flagged compromised or pending recovery.
- Whether the current action requires server step-up.

### 9.2. App lifecycle

When the app backgrounds, suspends, process-terminates, or the device locks, decide whether to re-lock screens/data. Never rely on a long-lived in-memory boolean. Upon returning to the foreground after idle time or state changes, require re-verification per policy.

Never capture screenshots or log sensitive data during biometric prompts. Use platform preview-protection mechanisms where appropriate.

## 10. Privacy and biometric data

Biometric data is sensitive personal data. Apps should follow data minimization:
- Let the OS handle enrollment and matching.
- Never upload raw fingerprints, face images, or templates.
- Never store templates in app databases.
- Never send detailed biometric results to analytics.
- Never log images, sensor output, or credentials.
- Store only minimal state/capability flags needed for UX.
- Provide clear privacy notices explaining how biometrics are used.
- Let users disable biometric unlock and use another method.

Servers may store public keys, credential IDs, device registrations, key statuses, and appropriate audit records. These are not biometric templates, yet still require protection and retention policies.

### 10.1. Consent and user control

Users should understand what biometrics unlock. For instance, an app can explain that Face ID only unlocks a key on the device and the service never receives facial images. Avoid vague wording that leads users to believe facial data is sent to the server.

If the app drops support or the user disables biometrics, delete/revoke local keys per policy and transition to the designed fallback.

## 11. Threat model

| Threat | How it occurs | Control |
| --- | --- | --- |
| **Biometric spoofing** | Photo, video, mask, or mold fools sensor | OS biometric class, liveness/platform controls, device policy |
| **Local state bypass** | Attacker modifies unlocked boolean in app | OS key access control, server-side proofs, integrity checks |
| **Key extraction** | Malware/root attempts to extract private key | Keystore/Secure Enclave, non-exportable keys, hardware backing |
| **Biometric enrollment change** | Attacker adds their biometric to the device | Invalidate keys via current-set policy, re-enrollment, notifications |
| **Device theft** | Thief tries to unlock app | OS lockout, short sessions, device passcode, remote revocation |
| **Fallback downgrade** | Attacker picks recovery weaker than biometrics | Risk-commensurate recovery policy, re-proofing, audit |
| **Root/jailbreak** | Privileged attacker interferes with app/runtime | Device posture/risk, key protection, server validation |
| **Prompt confusion** | User tricked into confirming an unwanted prompt | Clear prompt text bound to action and transaction |
| **Signature replay** | Old challenge signature resubmitted | Nonce, expiry, single-use challenge, transaction binding |
| **Session theft** | Token/session exposed despite biometrics | Secure storage, token lifetimes, revocation, TLS |
| **Privacy leakage** | App/SDK collects images or templates | OS-only matching, data minimization, SDK audits |
| **Biometric lockout DoS** | Attacker deliberately triggers repeated failures | OS-managed lockout, safe fallbacks, rate limits |

### 11.1. Rooted and jailbroken devices

Root/jailbreak can weaken isolation, hook APIs, read memory, or tamper with apps. Detection is imperfect and attackers can evade it. Never treat root detection as sole proof for authentication.

For sensitive actions, combine platform device integrity/attestation, hardware-backed keys, short-lived tokens, and risk policies. The server must decide how to handle missing attestation or non-compliant devices.

### 11.2. Prompts must bind to actions

If a prompt merely reads "Authenticate," users cannot tell what they are authorizing. For sensitive actions, UI should state clear context like "Confirm using passkey to sign in" or "Unlock transaction signing key." Where possible, challenges should bind amount, destination, or transaction ID so a signature cannot be transplanted onto another transaction.

## 12. Designing secure local unlock

A local unlock pattern can work as follows:
1. User signs in remotely via the official flow.
2. App receives session/tokens per policy.
3. App creates or retrieves a local encryption key protected by biometric/device credentials.
4. App stores tokens/secrets in Keychain/Keystore with suitable access controls.
5. On app open, OS verifies the user before allowing key usage.
6. App checks session and token lifecycle.
7. If expired, app refreshes or prompts for login again.
8. If biometric enrollment changed and the key is invalidated, app runs recovery/re-enrollment.

Never store access tokens in plaintext just because the screen is gated behind biometrics. Biometric gating must protect the secret/key the app uses, not merely hide the UI.

### 12.1. Do not use booleans as security gates

Anti-pattern:

~~~text
if biometricSuccess:
    preferences.set("isUnlocked", true)

if preferences.get("isUnlocked"):
    showSensitiveData()
~~~

Booleans in app storage can be modified or replayed. Instead, protect keys/data via OS access controls and verify sessions/authorization independently.

### 12.2. Data encryption at rest

If an app caches sensitive data offline, use an encryption key protected by Keystore/Keychain. Biometrics or device credentials can be required prior to decryption. Separate:
- Keys encrypting local data.
- Private keys signing server challenges.
- Access/refresh tokens calling APIs.
- Session cookies or local session handles.

Never reuse a single key across all purposes. Enforce key separation and explicit metadata/purpose labels.

## 13. Designing remote proof with biometric-gated keys

When proving the user recently verified on the device, a private key can require user authentication before signing. The server registers the public key and issues per-transaction challenges.

~~~mermaid
flowchart TD
    A[User starts sensitive action] --> B[Server creates single-use challenge]
    B --> C[App receives challenge + transaction context]
    C --> D[OS requests biometric/user verification]
    D --> E{Verification succeeded?}
    E -- No --> X[Cancel or fallback per policy]
    E -- Yes --> F[OS authorizes private key usage]
    F --> G[Sign challenge and transaction digest]
    G --> H[Server verifies public key/signature]
    H --> I{Nonce, expiry, binding, and policy valid?}
    I -- No --> X
    I -- Yes --> J[Authorize action and audit]
~~~

Server checks required:
- Challenge is randomly generated, bound to principal and transaction.
- Challenge is unused, unexpired, and matches intended audience.
- Signature is valid for the registered public key.
- Key has not been revoked or replaced.
- Request corresponds to the exact action/resource.
- User verification property is backed by trusted credential enrollment/profile.
- Authorization still permits the action.

A valid signature only proves the private key was used. To conclude that user verification occurred, the server must trust how the key was provisioned, how access control was configured, and matching evidence/attestation. This cannot be deduced from a raw ECDSA signature alone.

### 13.1. Never reuse challenges

The server generates a fresh nonce per transaction, persists state, and consumes it atomically. If a client retries due to timeout, distinguish retrying the same transaction from initiating a new request. Business-layer idempotency keys help prevent duplicate side effects; nonces still prevent challenge replay.

### 13.2. Transaction binding

For payments, challenges should bind amount, currency, destination, transaction ID, and expiration. If a user approves one transaction and an attacker alters the body before submission, the server must detect the digest mismatch.

## 14. Fallback and recovery policies

Biometrics can become unavailable when:
- The user deletes or adds biometrics.
- The sensor fails.
- OS lockout triggers.
- The device is reset or replaced.
- Keys become invalidated.
- The app is reinstalled.
- The user modifies device passcode or security settings per platform policy.

Recovery must re-establish account control or register a new key proportionate to risk. Never allow a weaker fallback to bypass all protections.

A possible workflow:
1. Detect that the local key is unusable.
2. Explain the reason at an appropriate level of detail.
3. Require login/recovery via another registered credential.
4. Apply step-up or identity proofing if needed.
5. Revoke the old device key on the server.
6. Generate a new key and verify the new public key.
7. Notify of the change via a verified channel.
8. Log audit records and update device inventory.

Never ask users to upload face/fingerprint photos to restore biometrics if the app only uses platform biometrics. The OS manages enrollment; the app only needs to re-register keys or credentials.

## 15. Monitoring, auditing, and user notifications

Local biometric unlock need not report every matching result to the server. However, credential/key lifecycle events and remote proofs may require auditing.

What to log:
- Device/credential reference.
- Key ID and public key fingerprint/reference.
- Enrollment, activation, invalidation, rotation, and revocation.
- Remote challenge ID and transaction reference.
- Signature verification outcome.
- Asserted authentication context per policy.
- Minimal necessary OS/platform capability info.
- Timestamp, app version, and reason code.

What not to log:
- Fingerprint/face templates.
- Camera images or raw sensor data.
- Private keys.
- Raw access/refresh tokens.
- Biometric secrets or unnecessary sensitive data.

Notify users when new keys are registered, biometric enrollment changes invalidate keys, devices are revoked, or unusual remote authentications occur. Never include biometric content in notifications.

## 16. Example: unlocking a banking app

A banking app already signed in wants to let users re-open the app with Face ID. The app stores a key in Keychain/Keystore usable only after local user verification.

Flow:
1. User signs in via OIDC/passkey or account method per policy.
2. App creates a key protecting local token/session handles with suitable access control.
3. App enters the background and locks screens holding sensitive data.
4. User returns to the app.
5. App invokes `LocalAuthentication` or `BiometricPrompt`.
6. OS verifies Face ID/fingerprint and authorizes key use.
7. App retrieves tokens/secrets from secure storage and checks expiry/revocation per policy.
8. If tokens remain valid, app displays permitted data.
9. If tokens expired, app refreshes or prompts for login again.
10. If key was invalidated by a biometric enrollment change, app triggers recovery/re-enrollment.
11. For money transfers, app may require a remote challenge signed with a key enforcing user authentication.

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Banking App
    participant OS as Secure OS / Key Store
    participant API as Banking API
    U->>App: Re-open application
    App->>OS: Request biometrics to use local key
    OS->>U: Face ID / fingerprint prompt
    U->>OS: Verify
    OS-->>App: Authorize key operation
    App->>OS: Retrieve/decrypt local session material
    App->>API: Request with valid access token
    API->>API: Verify token and authorization
    API-->>App: Authorized data
    App-->>U: Display screen
~~~

Merely opening the app can use local biometric unlock. Transferring funds may require remote proof or transaction confirmation. Never automatically treat a recent local unlock as sufficient proof for every subsequent action.

## 17. Testing biometric unlock

| Test case | Expected result |
| --- | --- |
| Biometric enrolled and prompt succeeds | Unlocks only the permitted resource/key per policy |
| User cancels | Remains locked; allows retry or safe fallback |
| Biometric mismatch | Key operation not granted |
| Sensor unavailable | Displays policy-defined fallback |
| OS lockout | Respects lockout, no prompt loop |
| Device credential fallback | Logs exact auth context; never mislabeled as biometric |
| Biometrics not enrolled | Guides user to enrollment or defined fallback |
| Biometric enrollment changed | Key invalidation/re-enrollment works per policy |
| Key not hardware-backed when hardware required | Rejects or downgrades assurance per explicit policy |
| App process killed | Does not preserve replayable unlock boolean |
| App backgrounded too long | Re-locks per idle/session policy |
| Access token expired | Refreshes or requires re-login |
| Account/session revoked | Does not grant access merely because local biometric succeeded |
| Root/jailbreak signal | Risk policy applied; never relies solely on detection |
| Prompt canceled mid-flow | Does not sign challenge or perform side effects |
| Server challenge expired | Signature rejected |
| Challenge replayed | Rejected due to consumed nonce |
| Signature using revoked key | Rejected |
| Transaction body altered | Digest/binding mismatch |
| Key invalidated | Triggers recovery/re-enrollment, no silent fallback |
| Private key extraction attempt | Key remains non-exportable per platform guarantee |
| Biometric template inspection | App has no template API or template storage |
| Analytics/log inspection | Contains no biometric data, tokens, or private keys |
| iOS `biometryCurrentSet` change | Keychain item invalidated per configuration |
| Android `invalidatedByBiometricEnrollment` | Key invalidation handled per configuration |
| Multi-device enrollment | Each device/key managed and revoked independently |

## 18. Review checklist

| Question | Sign of good design |
| --- | --- |
| Is the biometric goal defined? | Local unlock and remote authentication are separated |
| Does the app collect templates? | No; OS manages matching |
| Are OS APIs used? | `BiometricPrompt`/`LocalAuthentication` |
| Is the security level appropriate? | Android strong or platform capability matched to risk |
| Does the key have access control? | Keychain/Keystore enforces user verification |
| Are remote proofs signed? | Challenges, key binding, and server validation |
| Are device credential fallbacks distinguished? | Accurate authentication context |
| Are enrollment changes handled? | Key invalidation and re-enrollment |
| Can keys be revoked? | Device inventory, key status, and server revocation |
| Do sessions still expire? | Local unlock does not create infinite sessions |
| Is recovery secure? | Proofing, step-up, and notifications |
| Is app lifecycle handled? | Re-locks on background/idle/process death |
| Is root/jailbreak evaluated? | Risk/attestation per policy, never a single signal |
| Are prompts bound to actions? | Users know what they are unlocking or signing |
| Is replay prevented? | Single-use challenges, expiry, and transaction binding |
| Is privacy protected? | No logging/uploading of biometric data |
| Are fallbacks and lockouts tested? | Cancel, unavailable, enrollment change, and recovery |
| Is the backend checked? | Tokens/sessions/authorization remain verified |

### Self-check scenarios

**Scenario 1:** An app succeeds at Face ID and sends `biometricSuccess=true` to the server. Can the server treat this as strong remote authentication?

**Answer:** No. An app-sent boolean is not cryptographic proof. It requires an OS-protected key, challenge signing, and server verification of the public key and transaction.

**Scenario 2:** Does the server need to know which finger the user scanned to verify?

**Answer:** No. The server typically only verifies a signature from the registered key. Biometric templates are managed locally by the OS.

**Scenario 3:** A user registers a new fingerprint. Should the app keep using the old key without evaluation?

**Answer:** Depends on access control. If the key is bound to the current biometric set, enrollment changes can invalidate the key; the app needs recovery/re-enrollment per policy.

**Scenario 4:** An Android device supports only `BIOMETRIC_WEAK`, while the app requires strong biometrics for key operations. Should it silently fall back to weak?

**Answer:** No. Reject or apply a policy-approved fallback and record the true assurance level. Never claim stronger protection than the device provides.

**Scenario 5:** The user just unlocked the app via biometrics. Can access token expiry be ignored?

**Answer:** No. Local unlock and token lifetimes are separate layers. The server still checks expiry, revocation, and authorization.

**Scenario 6:** The app uses Secure Enclave to sign challenges. Does the signature automatically prove Face ID was just used?

**Answer:** Not automatically. The key must be configured with access control requiring biometric/user verification, and the server must trust appropriate provisioning/evidence. A signature alone only proves the private key was used.

**Scenario 7:** A user loses Face ID capability. Should an unverified email link replace it immediately?

**Answer:** No. Recovery must have suitable assurance, verify account/session, revoke the old key, and notify via a verified channel.

## 19. Key takeaways

**Biometric unlock is normally local verification managed by the OS and device hardware.** Apps must not collect biometric templates. Unlocking local UI or data does not automatically become remote authentication proof; the server still needs valid tokens/sessions or a proof-of-possession produced by a key protected with user verification.

On Android, use `BiometricPrompt` with Android Keystore/`CryptoObject` when key operations are required. On iOS, use `LocalAuthentication` and Keychain/Secure Enclave access controls. Distinguish biometrics from device credential fallbacks, handle lockouts and enrollment changes, protect session lifecycles, provide secure recovery, and never rely on local booleans. For remote actions, use single-use challenges, signatures, and transaction binding; the server verifies public keys, freshness, revocation, and authorization. Privacy, key lifecycle, and physical device testing are essential parts of the design.
