# Secure storage — Protecting credentials and sensitive data on mobile devices

> **Chapter:** Mobile authentication  
> **Topic:** Secure storage  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on how mobile applications store credentials, tokens, cryptographic keys, and sensitive data using OS protection mechanisms, while handling backups, device recovery, biometrics, key lifecycles, logout, and the limits of rooted/jailbroken devices.

## 1. What is secure storage?

**Secure storage** is the practice of storing credentials and sensitive data so that only authorized components, users, and device states can access them. On mobile, applications should leverage key stores and access controls provided by the operating system rather than creating a secret file and relying solely on making it hard to read.

For example, a banking app receives an access token and a refresh token after the user logs in. The short-lived access token can stay in memory when needed. The refresh token requires more durable persistence to maintain the session, so it should be placed in Keychain on iOS or encrypted using a key managed by Android Keystore. When the user logs out, the app clears local credentials and the backend revokes the refresh token/session per policy.

Secure storage is not just "encrypting a file." A sound design must answer:
- Which data actually needs to be stored on the device?
- Who or which process can read the data?
- Where are encryption keys generated, protected, and used?
- Is data backed up or transferred to another device?
- What happens when the device is locked, lost, rooted/jailbroken, or revoked?
- How are stale credentials, key invalidation, and logout detected and handled?

### Learning objectives

After this lesson, learners can:

1. Classify credentials, tokens, private keys, and sensitive data stored on mobile.
2. Distinguish Keychain, Secure Enclave, Android Keystore, TEE, and StrongBox.
3. Select accessibility and access control policies suited to the usage flow.
4. Encrypt large data with AEAD and protect encryption keys separately.
5. Gate sensitive operations with biometrics or device passcodes when appropriate.
6. Handle backup, restore, migration, reinstall, logout, and key invalidation.
7. Reduce risks from logs, caches, clipboards, screenshots, and process memory.
8. Understand the limits of root/jailbreak detection and device attestation.
9. Design secure key rotation, token revocation, and recovery.
10. Build tests for secure storage across target devices and OS versions.

## 2. Threat model for data on mobile

Mobile devices can be lost, lent, modified, rooted/jailbroken, or run other privileged apps. An attacker can:
- obtain an unlocked device;
- exploit OS or application vulnerabilities;
- read backups, cache files, or logs;
- extract data from a rooted/jailbroken device;
- analyze the binary for hardcoded secrets;
- hook APIs or read memory while the app is running;
- restore old data from backups;
- extract tokens from crash reports, clipboards, or telemetry;
- steal a device and attempt to keep using an existing session.

The threat model must identify assets and adversaries:
- **Assets:** refresh tokens, access tokens, private keys, client certificates, recovery secrets, personal data, and database encryption keys.
- **Adversaries:** device finders, malware, attackers with root/jailbreak access, insiders, or anyone with backup access.
- **Trust boundaries:** OS secure storage, app sandbox, backend, MDM, IdP, cloud backups, and other devices.
- **Impact:** account takeover, forged API requests, data exposure, replay, or inability to revoke sessions.

No single storage API protects an app in every scenario where the device itself is compromised. Secure storage increases attack cost and restricts access; the backend must still enforce expiry, revocation, authorization, and anomaly detection.

## 3. Data classification before storage

Not all data requires durable persistence or the same protection level.

| Data type | Examples | Handling approach |
| --- | --- | --- |
| User passwords | Login passwords | Do not store; transmit over TLS for server verification |
| Access tokens | Short-lived API tokens | Prefer memory; persist only when explicitly necessary |
| Refresh tokens | Tokens used to obtain new access tokens | Keychain/Keystore-backed secure storage; rotation and revocation |
| Private keys | Keys for request signing or client auth | Generate and keep in Keychain/Secure Enclave or Android Keystore where appropriate |
| Client certificates | Certificates and matching private keys | Certificates may be stored openly; private keys protected by OS key store |
| Encryption keys | Database/file encryption keys | OS key store/KMS; do not store alongside ciphertext in plaintext |
| Biometric data | Fingerprints/faces | Do not collect or store biometric templates; use OS APIs |
| Profile/cache | Names, images, downloaded content | Minimize, classify, encrypt if sensitive, and enforce retention |
| Recovery codes | Account recovery codes | Avoid storing if unnecessary; if stored, protect like strong credentials |

**The first principle is data minimization:** if a credential does not need to be stored, do not store it. Do not store user passwords for auto-login; use token/session flows designed for mobile.

## 4. Secure storage does not mean encrypting everything blindly

An app can encrypt files and still remain insecure if:
- the encryption key is hardcoded in the binary;
- the key is derived from a device ID, username, or constant string;
- the key and ciphertext are stored in the same attacker-readable location;
- the app decrypts data too early and keeps plaintext in memory for long periods;
- tokens are written to logs or crash reports;
- the app fails to revoke tokens when a device is lost;
- backups restore ciphertext without the corresponding key.

Encryption helps only when key lifecycle and access controls are designed properly. Secrets need protection at rest, in use, and in transit.

## 5. iOS Keychain

**Keychain Services** is the OS mechanism for storing sensitive items such as passwords, tokens, keys, and certificates. Keychain manages access permissions, accessibility, and user authentication requirements.

Common item classes:
- generic password: raw data secrets/tokens;
- internet password: credentials associated with internet services;
- key: cryptographic keys;
- certificate and identity: certificates with matching private keys.

Keychain is suited for small secrets and credentials accessed via secure OS APIs. Never use `UserDefaults` or `.plist` files as a credential store.

### Keychain accessibility

Accessibility classes define when an item can be accessed, for example:
- **WhenUnlocked:** accessible only while the device is unlocked;
- **AfterFirstUnlock:** accessible after the first unlock since boot, suited for certain background tasks;
- **WhenPasscodeSetThisDeviceOnly:** requires a device passcode and does not migrate items to another device;
- **ThisDeviceOnly** variants: prevent items from migrating via backup/restore to another device.

Choose the strictest setting that allows the feature to function. For refresh tokens used only when the app is in the foreground, unlocked-only access is typically appropriate. Background tasks needing access after first unlock must have an explicit threat model and scope.

Do not pick `AfterFirstUnlock` simply to suppress errors when the device is locked. Accessibility policies directly govern when secrets can be used.

## 6. Keychain access control and biometrics on iOS

Keychain items can attach an access control policy via `SecAccessControl`. Depending on requirements, the policy may require:
- user presence;
- device passcode;
- biometrics;
- biometrics belonging to the currently enrolled set;
- combined conditions supported by the OS.

For example, an item requiring the current biometric set can become inaccessible when the user alters enrolled biometrics. This is a security behavior that must be handled as key/item invalidation, not a random error.

Considerations:
- whether biometrics fall back to the device passcode;
- which actions require re-authentication;
- whether the item is used in the background;
- how the app handles biometric enrollment changes;
- what alternative flow exists for users without biometrics.

The app never receives fingerprint or face templates from Keychain. The OS performs the check and permits or denies the operation per policy. Never store fingerprint images, face images, or biometric data yourself.

## 7. Secure Enclave on iOS

**Secure Enclave** is secure hardware in Apple devices that supports certain cryptographic key operations and protects private keys. With appropriate APIs, an app can generate a Secure Enclave-protected private key for signing or cryptographic operations without exporting the private key into app memory.

Secure Enclave is well suited when:
- a private key is needed to sign challenges or requests;
- key usage should be bound to user presence/biometrics/passcode;
- private key extraction risk must be minimized;
- the server can verify the registered public key.

Secure Enclave is not general-purpose storage for arbitrary data. Do not treat it like an encrypted disk for storing refresh tokens or databases. For byte-string secrets, use Keychain; for bulk data, use an encryption key protected by the OS key store.

Not all devices or algorithms support identical Secure Enclave capabilities. Apps must verify capabilities, provide suitable fallbacks, and avoid assuming every private key is hardware-backed.

## 8. Android Keystore

**Android Keystore** enables apps to generate and use keys through the system keystore. Key material can reside in hardware-protected environments such as TEE or StrongBox if supported by the device and properly configured.

Apps typically use Keystore to:
- generate AES keys to encrypt local data;
- generate key pairs for signing or verification;
- require user authentication prior to key usage;
- restrict purposes, algorithms, block modes, and padding;
- inspect key security level information on supported Android versions.

Android Keystore is not arbitrary storage for secrets. Key material is managed by the system; the app calls APIs to perform cryptographic operations. To store tokens or data, the app encrypts them using a Keystore key and stores the ciphertext in app-private storage.

### TEE and StrongBox

- **TEE (Trusted Execution Environment):** an execution environment relatively isolated from Android userspace.
- **StrongBox:** dedicated secure hardware on certain devices offering stronger isolation for select key operations.
- **Software-backed Keystore:** may exist when the device lacks the corresponding hardware support.

Do not assume every Android device has StrongBox. If policy mandates hardware-backed keys, the app must check the security level or use attestation under the threat model; if unmet, deny or apply an approved degraded policy.

## 9. Generating AES keys in Android Keystore

Kotlin example illustrating AES-GCM key generation in Android Keystore. The key alias is a reference name, not key material:

~~~kotlin
val alias = "session-data-v1"

val keyStore = KeyStore.getInstance("AndroidKeyStore").apply {
    load(null)
}

if (!keyStore.containsAlias(alias)) {
    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        "AndroidKeyStore"
    )

    val spec = KeyGenParameterSpec.Builder(
        alias,
        KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
    )
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
        .setRandomizedEncryptionRequired(true)
        .build()

    generator.init(spec)
    generator.generateKey()
}
~~~

This example creates a key suitable for AES-GCM. In production:
- check whether the key already exists and matches expected algorithm/parameters;
- never export key material;
- manage aliases by version and purpose;
- handle key invalidation and keystore errors;
- never reuse the same key across unrelated purposes;
- test across multiple OEMs and Android versions.

## 10. Encrypting data with AEAD

For local data larger than a small secret, encrypt using **AEAD (Authenticated Encryption with Associated Data)** such as AES-GCM. AEAD provides confidentiality and an integrity/authentication tag for the ciphertext.

A stored record can include:
- format version;
- key alias/version;
- nonce/IV;
- ciphertext;
- authentication tag (often bundled in library output).

Kotlin example:

~~~kotlin
val cipher = Cipher.getInstance("AES/GCM/NoPadding")
cipher.init(Cipher.ENCRYPT_MODE, key)

val aad = "account:acct-42|purpose:refresh-token|v:1"
    .toByteArray(Charsets.UTF_8)
cipher.updateAAD(aad)

val ciphertextAndTag = cipher.doFinal(secretBytes)
val iv = cipher.iv

// Persist version + IV + ciphertextAndTag in app-private storage.
// The AES key remains in Android Keystore.
~~~

During decryption, supply the exact key, IV, and AAD. If AAD or ciphertext has been altered, AEAD verification must fail.

### Critical rules for AES-GCM

- Never reuse a nonce/IV with the same key.
- Use random IVs generated by standard crypto APIs; never set fixed IVs.
- Store the IV alongside the ciphertext, as IVs do not require secrecy.
- Never ignore the authentication tag or accept plaintext when tag verification fails.
- Bound data size and key usage counts per algorithm guidance.
- AAD can bind ciphertext to account, purpose, tenant, or version.
- Provide a clear migration path when changing formats or key versions.

Never substitute AES-CBC or homemade XOR for AEAD. If legacy encryption must be supported, use a separate protocol and independent integrity checks.

## 11. Storing small secrets vs. large data

Not all data should flow through the same mechanism.

| Need | iOS | Android |
| --- | --- | --- |
| Refresh token/small secret | Keychain | Encrypt with Android Keystore and store in app-private storage |
| Signing private key | Keychain/Secure Enclave where supported | Android Keystore/TEE/StrongBox where supported |
| Public certificate | Keychain or appropriate bundle/config | App-private storage or appropriate certificate store |
| Sensitive database | File protection + database encryption/key in Keychain | Database encryption/key in Keystore |
| Non-sensitive cache | App container with retention | App-private storage with retention |
| User password | Do not store | Do not store |

The key store protects keys and access policies; it does not automatically encrypt every app file. The app must explicitly design how ciphertext is stored and how keys are used.

## 12. Where not to store credentials

Avoid storing refresh tokens, client secrets, or private keys in:
- plaintext `UserDefaults` or `SharedPreferences`;
- unencrypted JSON/plist files in the app container;
- SQLite databases lacking proper encryption;
- cache directories;
- temporary files;
- clipboard;
- notification payloads;
- analytics events;
- crash reports;
- URL query strings;
- source code, build configs, or container/app bundles;
- `logcat`, `NSLog`, `print`, or debug consoles.

The app sandbox isolates app data under normal OS operation. It does not replace secure key storage and does not protect against all malware or rooted devices.

## 13. Refresh tokens, access tokens, and sessions on mobile

Mobile apps typically use OAuth/OIDC Authorization Code Flow with PKCE via the system browser or a platform-supported browser tab. Native apps are public clients; never embed a static client secret in the binary because an attacker can extract it.

Recommendations:
- Short-lived Access Tokens, kept in memory if possible.
- Refresh Tokens stored in secure storage.
- Use refresh token rotation and reuse detection if supported by the AS.
- Bind tokens to the client/device according to capability and policy.
- Never use an ID Token as a bearer token to call APIs.
- Never store tokens in URLs or logs.
- On logout, clear local tokens and call the revoke/logout endpoint.
- When an account is disabled or a device is lost, the backend must revoke sessions/tokens.

Storing a refresh token in Keychain/Keystore does not expire or self-revoke it. If an attacker can interact with an unlocked app/process, they may cause the OS to decrypt or use the token. Server-side expiry, revocation, and risk controls remain essential.

## 14. Biometrics and device passcodes

Biometrics can require user presence before unlocking keys or performing sensitive operations. They are not secrets that apps should collect themselves.

### iOS

Apps can use `LocalAuthentication` and Keychain access controls to require biometrics or device passcode. Policies such as `biometryCurrentSet` can invalidate item/key access when biometric enrollment changes.

### Android

Apps can use `BiometricPrompt` and bind the prompt to a `CryptoObject`. Keystore keys can be configured to require user authentication before use; validity duration and authenticator types must be chosen per API level and policy.

### UX and fallback

- Provide device passcode or recovery fallbacks when biometrics are unavailable.
- Never silently downgrade to a weaker password without policy approval.
- Distinguish biometric enrollment changes from server-side credential revocation.
- Require re-authentication for sensitive actions rather than every app open when appropriate.
- Never persist biometric success as a permanent boolean flag in preferences.

A client-stored boolean like `biometricPassed=true` can be tampered with or become stale. The server must not trust such a flag as standalone proof; if assurance is required, use cryptographic proofs and protocols designed for that purpose.

## 15. Backups, restores, and device migration

Backups can copy ciphertext to a new device while the old key does not migrate, rendering the data undecryptable. Conversely, backing up plaintext tokens or key material lets an attacker extract credentials from backups.

Principles:
- do not back up access/refresh tokens or private keys without an explicit credential-sync design;
- on iOS, consider Keychain accessibility classes with the `ThisDeviceOnly` suffix for device-bound credentials;
- configure file protection and exclude sensitive files from backups where appropriate;
- on Android, configure Auto Backup/Data Extraction Rules to exclude secrets/ciphertext that cannot be safely restored;
- after a restore, if keys are missing or invalidated, require re-authentication/re-enrollment;
- never generate a new key and try to decrypt old ciphertext with it;
- test migration from older OS/device versions to newer ones.

If the product needs cross-device credential sync, use platform-supported sync mechanisms or verified account-based re-enrollment; never copy private keys/tokens over unprotected cloud backups.

## 16. Reinstalls and application lifecycle

Key/Keychain behavior after uninstall and reinstall can vary by platform, API, configuration, and OS version. Never build security guarantees on the assumption that "uninstalling definitely deletes all credentials."

The application must:
- handle cases where Keychain items survive a reinstall;
- maintain an installation marker or proper account binding if distinguishing fresh installs is needed;
- verify server-side session/token status at startup;
- revoke refresh tokens on logout or account closure;
- never treat reinstall as logout;
- delete local data and keys per policy when the user explicitly logs out;
- provide a recovery flow if keys are deleted or invalidated.

Uninstalling cannot replace server-side logout. If a device is lost or the app is deleted while tokens remain active, the backend still needs a revocation mechanism.

## 17. Key invalidation and credential recovery

Keys can become unusable when:
- the user modifies biometric enrollment;
- the device is reset or restored;
- the passcode changes per key policy;
- the key is deleted or Keystore/Keychain encounters an error;
- an OS migration alters protection conditions;
- the key expires or is revoked;
- an app update changes key aliases/formats incompatibly.

When a key is invalidated:
1. Never fall back to a hardcoded key or plaintext.
2. Delete undecryptable ciphertext per policy.
3. Identify which account/session is affected.
4. Prompt the user to re-authenticate via the server flow.
5. Revoke old credentials/tokens if compromise is suspected.
6. Generate a new key and store fresh data.
7. Audit the reason code without logging secrets.

Do not automatically assume key invalidation means compromise, but fail closed on encrypted data and require appropriate re-authentication.

## 18. Root/jailbreak and the limits of secure storage

Root/jailbreak can grant attackers access to read the app container, hook APIs, inspect memory, or alter runtime behavior. Hardware-backed keys may remain non-exportable, yet attackers can hijack the legitimate app to invoke decrypt/sign operations.

Therefore:
- secure storage does not provide absolute protection when runtime is controlled;
- root/jailbreak detection can be bypassed;
- never rely solely on a single filesystem or package indicator;
- device/app attestation can serve as a risk signal;
- the backend must evaluate context and may restrict sensitive actions;
- tokens should be short-lived with revocation and rotation;
- minimize sensitive data kept on the device;
- for high-risk threat models, require managed devices or hardware-backed key proofs.

Never claim an app is "root-proof." Accurately document the threat model and responses when risky devices are detected.

## 19. Device attestation is not secure storage

Device attestation helps the server assess whether an app or device satisfies specific integrity properties. For example, Android offers the Play Integrity API; the Apple ecosystem offers App Attest/DeviceCheck according to their respective purposes and capabilities.

Attestation can assist with:
- deciding whether to permit credential enrollment;
- assessing risk before issuing tokens;
- restricting high-risk transactions;
- detecting app binaries or environments failing policy.

Attestation does not store secrets in place of Keychain/Keystore. Nor does it conclusively prove a device is malware-free or that the user owns the account. Attestation tokens must be verified server-side with nonces/challenges and anti-replay per the corresponding API.

## 20. Key lifecycle: create, use, rotate, and revoke

A secure key requires lifecycle governance:

1. **Generate:** use CSPRNG or OS/KMS key generation APIs.
2. **Bind:** associate the key with purpose, account, app, tenant, and algorithm.
3. **Protect:** enforce access control, hardware backing if needed, and least-privilege usage.
4. **Use:** call crypto APIs; minimize export and plaintext lifetime.
5. **Rotate:** create a new version and migrate ciphertext/token signing to the new key.
6. **Revoke:** invalidate the key upon compromise, device loss, or account closure.
7. **Delete:** remove keys and dependent data once retention expires.
8. **Audit:** log key reference/version and events, never key material.

Never reuse the same key for encryption, MAC, signing, and unrelated purposes without proper key derivation/profiles. Domain separation and key purpose must be explicit.

## 21. Local database and file encryption

If an app stores substantial sensitive data, use database encryption or file encryption with a data-encryption key (DEK). An envelope encryption model:
- generate a random DEK to encrypt data with AEAD;
- use a key in Keychain/Keystore to wrap or protect the DEK;
- store ciphertext and the wrapped DEK in app-private storage;
- on app launch, ask the OS key store to unwrap the DEK per access policy;
- during rotation, rewrap the DEK or re-encrypt data as designed.

Never persist plaintext DEKs long-term in preferences. Never use a shared hardcoded key across installations. For large databases, verify encryption coverage of pages/files, WAL, journals, temporary files, and backups; encrypting only the main database file may be insufficient.

## 22. Memory, clipboard, screenshots, and logs

Even when stored securely, an app can leak secrets during use:
- keeping access tokens in memory longer than necessary;
- printing tokens to logs;
- copying OTPs/recovery codes to the clipboard;
- displaying sensitive data in notifications;
- capturing screenshots or screen recordings;
- including secrets in analytics/crash reports;
- leaving data in recent-app snapshots;
- writing plaintext to temporary files.

Controls:
- allowlist-based log redaction;
- never log `Authorization` requests or token responses;
- clear/zeroize mutable secret buffers where feasible;
- bound in-memory token lifetimes and scopes;
- mask sensitive data in UI snapshots when appropriate;
- apply expiring clipboard policies and warnings;
- audit crash/analytics SDKs;
- never place tokens in URLs or deep links.

Zeroization in managed runtimes does not always guarantee removal of every memory copy. Reducing copy counts and exposure duration is often more practical.

## 23. Logout and credential revocation

Mobile logout should combine client-side cleanup and server-side revocation:
1. Call the revoke/logout endpoint when connected and per protocol.
2. Server revokes the refresh token/token family and session within the requested scope.
3. Delete tokens from Keychain/secure storage and memory.
4. Clear account-scoped caches/data per policy.
5. Delete keys or key-wrapping material if data must become inaccessible after logout.
6. Update UI and clear remembered-account state if required by policy.

When offline, the app can delete local secrets immediately, though the server has not yet confirmed revocation. Do not display "logged out of all devices" when only local tokens were cleared. Once connectivity returns, an idempotent revoke operation can be sent if the token/reference remains protected and policy allows.

Logout does not necessarily wipe all business or audit data. Separate credentials/sessions from data subject to retention.

## 24. Multi-account and app extensions

Apps may support multiple accounts, widgets, share extensions, or background workers. Prevent key/token mix-ups across accounts.

Design:
- include account reference and purpose in Keychain item/service names;
- separate Android key aliases per account or data key version;
- never use a single global token slot across multiple tenants;
- grant app extensions access only to needed Keychain access groups;
- restrict access groups and entitlements;
- supply background workers only the credentials required for their task;
- logging out one account must not accidentally delete another account's data;
- guard against races when switching accounts during in-flight requests.

Do not share refresh tokens with an extension merely because they share an app group; evaluate whether the extension actually needs the token and which scope.

## 25. Backups, exports, and synced data

Some business data may require backup or sync; authentication credentials generally require separate policies.

- Encrypted work-data backups may be allowed if key management supports secure recovery.
- Refresh tokens and device private keys generally should not be blindly restored to a new device.
- Export files must not contain tokens, private keys, or wrapped keys usable outside policy.
- Cloud sync requires explicit encryption, access control, device binding, and recovery models.
- Restores must verify account and device before re-issuing credentials.

If a user switches devices, they should normally sign in again and enroll new credentials. Never try to recover an old device's private key solely from a backup file.

## 26. Observing and auditing secure storage

What can be recorded:
- key alias/reference and version;
- key generation/rotation/invalidation events;
- access control policy type;
- secure storage operation outcome as reason codes;
- biometric/passcode requirement outcomes (never biometric data);
- token issue/refresh/revoke event references;
- backup/restore detection;
- minimal necessary device/app integrity verdicts.

Never log:
- tokens, passwords, OTPs, or recovery codes;
- private keys, DEKs, or HMAC secrets;
- decrypted plaintext payloads;
- raw biometric data;
- entire Keychain/Keystore contents.

Metrics:
- secure storage read/write failures;
- key invalidation rates;
- token refresh/revoke failures;
- biometric cancellations/failures;
- restores finding ciphertext without a key;
- app integrity/attestation failures;
- logout cleanup completion;
- key rotation lag.

Telemetry requires data minimization, access control, and retention limits. Do not collect fingerprints or device identifiers beyond defined needs.

## 27. Pseudocode for securely storing refresh tokens on Android

Condensed Kotlin example: token encrypted via AES-GCM; key managed by Android Keystore; ciphertext and IV stored in app-private storage.

~~~kotlin
data class EncryptedValue(
    val version: Int,
    val iv: ByteArray,
    val ciphertextAndTag: ByteArray
)

fun encryptToken(token: ByteArray, key: SecretKey): EncryptedValue {
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(Cipher.ENCRYPT_MODE, key)

    val aad = "mobile-app|refresh-token|v1"
        .toByteArray(Charsets.UTF_8)
    cipher.updateAAD(aad)

    val encrypted = cipher.doFinal(token)

    return EncryptedValue(
        version = 1,
        iv = cipher.iv,
        ciphertextAndTag = encrypted
    )
}

fun decryptToken(value: EncryptedValue, key: SecretKey): ByteArray {
    require(value.version == 1)

    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        GCMParameterSpec(128, value.iv)
    )

    val aad = "mobile-app|refresh-token|v1"
        .toByteArray(Charsets.UTF_8)
    cipher.updateAAD(aad)

    return cipher.doFinal(value.ciphertextAndTag)
}
~~~

This is a conceptual example. The key-lookup function must resolve the exact alias from Android Keystore; never create a new key when decryption fails. Production code must handle key invalidation, nonce uniqueness, serialization/versioning, atomic writes, backup exclusion, and sensitive buffer clearing.

## 28. Keychain pseudocode on iOS

For small secrets like refresh tokens, use Keychain items rather than plaintext files. Exact attributes depend on UX and background access requirements.

Conceptual configuration example:
- class: generic password;
- service: application identifier and purpose;
- account: opaque account reference;
- value data: token bytes;
- accessibility: `WhenUnlockedThisDeviceOnly` if needed only while unlocked and migration is unwanted;
- access control: require user presence/biometrics when actions require step-up.

When adding an item, the app should:
1. Define a stable service/account key without unnecessary PII.
2. Set accessibility and access control per threat model.
3. Handle existing items with controlled updates.
4. Disable `synchronizable` if the token must stay device-bound.
5. Handle `errSecItemNotFound`, interaction-not-allowed, and authentication failures distinctly.
6. Delete items by account/purpose on logout.

Never silently downgrade accessibility or drop biometric requirements on error without appropriate policy and user consent.

## 29. Testing secure storage

| Test case | Expected result |
| --- | --- |
| Token written to secure storage | Does not appear in plaintext in preferences, files, or logs. |
| App process restart | Token is read per chosen access policy. |
| Device locked | Item is inaccessible if policy requires unlocked state. |
| Biometric enrollment changed | Items/keys tied to current biometric set are invalidated per policy; re-auth/re-enrollment required. |
| Device passcode removed/changed | Handle invalidation/accessibility per platform policy. |
| Android device without StrongBox | Fallback or reject per policy; do not assume hardware-backed. |
| Keystore key deleted | Ciphertext is not decrypted with a new key; recovery flow triggers. |
| Ciphertext tampered | AEAD authentication tag fails; no plaintext returned. |
| IV reused | Tests/static review catch it; each encryption uses a fresh IV. |
| AAD account/purpose mismatch | Decryption fails. |
| Backup/restore to new device | Device-bound secrets are not recovered outside policy. |
| Android Auto Backup | Sensitive tokens/keys/ciphertext excluded or handled per restore design. |
| iOS `ThisDeviceOnly` item | Does not migrate per chosen accessibility behavior. |
| App reinstall | Do not rely on uninstall as proof of server logout; account/session verified. |
| Root/jailbreak | Risk policy applied; do not claim absolute secure storage. |
| Runtime API hooking | Backend/token TTL/attestation reduce impact; sensitive actions protected. |
| Online logout | Server revokes and local secrets deleted. |
| Offline logout | Local cleanup completes; pending server revocation represented accurately. |
| Multi-account | Account A tokens/keys cannot be read by or overwrite account B. |
| App extension | Accesses only items within granted access groups. |
| Crash/analytics review | No tokens, passwords, keys, or sensitive plaintext present. |
| Memory inspection | Minimize token lifetime and copy count; never log buffers. |
| Key rotation | Ciphertext migrated safely or re-auth required; no silent data loss. |
| Token refresh rotation | Old token handled per reuse detection and server policy. |
| Lost device | Server can revoke tokens/sessions even when app is unreachable. |

### Testing on real devices

Secure storage behavior can vary across OS versions, OEMs, hardware, and device states. Test at minimum:
- lowest and highest supported OS versions;
- devices with and without hardware-backed keys;
- biometrics enabled and disabled;
- devices with and without passcodes;
- backup/restore, reinstall, and device migration;
- background tasks while the device is locked;
- key invalidation and storage corruption.

Do not rely solely on simulators/emulators to conclude that hardware-backed protection works as in production.

## 30. Case study exercise

A mobile app stores refresh tokens in `SharedPreferences` for convenience. Tokens also appear in crash logs when API calls fail. The app encrypts SQLite with AES, but the key is hardcoded in source code. When users change phones, the app restores both the database and tokens from cloud backups. The backend does not rotate refresh tokens and lacks per-device revocation.

**Analysis prompts:**

1. Which places are exposing credentials?
2. Why does AES not help if the key is hardcoded?
3. How should Keychain and Android Keystore be used?
4. Which tokens should live in memory vs. secure persistence?
5. How should backup/restore and device migration behave?
6. How should refresh token rotation and per-device revocation be designed?
7. If the device is rooted/jailbroken, what controls does the backend need?
8. Which tests prove logout and key invalidation work?

**Analysis guide:** Remove tokens from `SharedPreferences`/logs; use Keychain or ciphertext encrypted with an Android Keystore key. Never hardcode database keys; use envelope encryption and AEAD. Keep short-lived access tokens in memory; protect and rotate refresh tokens in secure storage. Never blindly restore device tokens/private keys; new devices must re-authenticate/enroll. The backend manages token families and per-device sessions for revocation. Root/jailbreak is a risk signal, not sole proof; server-side controls, expiry, attestation, and authorization remain necessary.

## 31. Review checklist

- [ ] Maintain a data inventory and threat model for mobile credentials/data.
- [ ] Do not store user passwords or hardcode secrets in binaries.
- [ ] Persist access tokens only when necessary; protect refresh tokens with OS secure storage.
- [ ] iOS uses Keychain with appropriate accessibility/access control.
- [ ] Secure Enclave is used only for supported key operations, never treated as a file store.
- [ ] Android uses Keystore; hardware backing/StrongBox verified when policy requires.
- [ ] Keys and ciphertext are stored separately.
- [ ] Bulk data uses AEAD; unique nonces/IVs and AAD binding purpose/account/version.
- [ ] Avoid custom crypto, concatenated-secret hashes, or hardcoded keys.
- [ ] Biometric/passcode gating configured at OS key access, not merely a stored boolean.
- [ ] Clear fallbacks and handling for biometric/key invalidation.
- [ ] Backup/restore/migration do not expose or restore credentials against policy.
- [ ] Reinstall is never treated as server logout.
- [ ] Root/jailbreak detection is not the sole defense layer.
- [ ] Attestation is verified server-side and used as a signal under the threat model.
- [ ] Tokens/keys never appear in logs, analytics, crash reports, clipboard, or URLs.
- [ ] Logout deletes local secrets and revokes server sessions/tokens within scope.
- [ ] Multi-account, extensions, and background tasks have isolated access scopes.
- [ ] Key lifecycle covers generation, binding, protection, rotation, revocation, deletion, and audit.
- [ ] Tested on physical devices, multiple OS/OEMs, and lock/backup/reinstall states.

## 32. Key takeaways

**Secure storage on mobile combines data minimization, OS key stores, proper encryption, access control, and credential lifecycle management.** iOS Keychain stores small secrets and enforces accessibility/access controls; Secure Enclave protects select private keys and cryptographic operations. Android Keystore manages keys and can use TEE or StrongBox depending on the device; larger data is encrypted with AEAD and stored in app-private storage.

Never hardcode keys, never store tokens in preferences/logs, and never assume backups or uninstalls handle credentials as desired. Biometric gating does not replace server authorization; root/jailbreak detection does not guarantee a safe device. When reviewing, ask: **Which data truly needs storing? Where does the key live and who can invoke it? Is ciphertext bound to account/purpose? Can backup or reinstall carry credentials to another device? Upon logout, device loss, or key invalidation, can the backend revoke the session and tokens?**
