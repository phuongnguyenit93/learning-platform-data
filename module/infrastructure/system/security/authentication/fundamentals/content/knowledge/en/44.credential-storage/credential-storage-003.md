# Keychain and keystore

## Learning objectives

A mobile application often needs to keep refresh tokens, device-authentication private keys, encryption seeds, or service credentials. If these values are stored in configuration files, app databases, or directly readable storage, copying app data can expose credentials and allow attackers to impersonate users.

**Keychain** on Apple platforms and **Android Keystore** on Android are platform mechanisms for storing or using credentials, cryptographic keys, and sensitive data under operating system protection. They provide access boundaries, key usage policies, and on some devices hardware-backed protection. Applications can ask the OS to perform signing or decryption operations without ever pulling the raw private key out of the protected boundary.

Keychain and Keystore are not a silver bullet against all malware. They reduce the risk of data exposure when app files or backups are copied, but an application running under the user's privileges may still be permitted to use the credential. If a process is compromised, an attacker can invoke legitimate APIs, read data after decryption, or manipulate the UI to trick the user into authenticating.

This lesson belongs to the **Credential Storage** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Keychain and Keystore form the device-side storage layer protecting tokens, keys, and credentials throughout the authentication lifecycle.

After this lesson, you will be able to:

- Distinguish among secure storage, key management, encryption at rest, and hardware-backed key protection.
- Describe the roles of Apple Keychain, Secure Enclave, Android Keystore, and StrongBox.
- Choose which data types should be stored directly, encrypted before storage, or not stored on the device.
- Design storage for access tokens, refresh tokens, private keys, TOTP seeds, and recovery material.
- Configure access permissions based on device lock state, passcode, biometrics, and intended purpose.
- Understand access groups, app sandboxes, key aliases, key attestation, and backup/synchronization boundaries.
- Design enrollment, rotation, revocation, logout, and lost-device handling.
- Avoid hardcoding secrets or storing tokens in logs, local storage, or unprotected files.
- Write Swift and Kotlin/Java examples, along with test suites and implementation checklists.

## 1. What problems does credential storage solve?

A credential is data or an artifact carrying a secret/key that a system uses to authenticate or authorize an operation. On mobile devices, credentials can include:

- Refresh tokens or access tokens.
- Device private keys used to sign challenges.
- Client certificates or their corresponding private keys.
- TOTP seeds, recovery codes, or protocol secrets.
- Passwords saved under special app requirements (generally should be avoided).
- Local data encryption keys or key-wrapping keys.
- Session cookies in apps with embedded browsers or web views.

Risks do not stop at an attacker reading a file. Credentials can leak via backups, crash dumps, logs, analytics, the clipboard, screenshots, debug builds, rooted/jailbroken devices, third-party libraries, or overly broad diagnostic APIs.

### Protection goals

A credential storage design must consider:

1. **Confidentiality:** unauthorized parties cannot read secrets or private keys.
2. **Integrity:** attackers cannot alter credentials, metadata, or policies trusted by the app.
3. **Isolation:** other applications cannot read the app's data.
4. **Key non-exportability:** private keys can be used without being exported as raw bytes.
5. **Access control:** sensitive operations occur only when device/user conditions are met.
6. **Lifecycle:** credentials can be created, used, rotated, revoked, and deleted.
7. **Recovery:** device loss or app uninstallation does not create weak recovery paths.
8. **Auditability:** backend systems can detect replaced, revoked, or anomalously used credentials.

### Distinguishing protection layers

| Layer | What it protects | Example |
| --- | --- | --- |
| App sandbox | Isolates files and processes between apps | App A cannot read App B's private directory |
| Keychain/Keystore | Stores or operates on credentials/keys per policy | Storing refresh tokens, signing challenges |
| Secure Enclave/StrongBox | Protects specific operations and key material in hardware | Non-exportable private keys |
| File/data encryption | Encrypts app data before persistence | SQLite encrypted with a data key |
| Server-side control | Revokes and limits credential scope | Revoking a refresh-token family |
| Device integrity/attestation | Provides signals on device/app state | Verifying key attestation or app integrity |

No single layer replaces all others. Keychain/Keystore does not decide which orders a user is allowed to read; the backend must still verify tokens and authorization.

## 2. Choosing the right storage location

Not all data belongs in Keychain or Keystore. First classify data by value, recoverability, lifetime, and impact if compromised.

| Data | Common appropriate storage | Notes |
| --- | --- | --- |
| Short-lived access token | Memory when possible | Avoid long persistence; never log |
| Refresh token | Keychain or Keystore-backed encrypted storage | Pair with server-side rotation and revocation |
| Device private key | Generate and keep in Keychain/Secure Enclave or Android Keystore | Prefer non-exportable when appropriate |
| Public key | App database or server | Not a secret; still requires integrity and identity binding |
| TOTP seed | Protected secret store, often encrypted with a Keystore key | Only the verifying app should read it |
| Recovery code | Avoid long-term device storage; if needed, encrypt and restrict access | Prefer one-time display saved in user-controlled secure storage |
| Password | Generally do not store | Use password managers/OS autofill instead of holding plaintext |
| User profile/cache | App storage; encrypt if sensitive | Not every piece of data belongs in Keychain |
| Data encryption key | Keychain/Keystore/KMS depending on where data resides | Separate data keys from key-encryption keys |
| Shared API secret | Never embed in mobile apps | Secrets in apps can be extracted |

### Never store passwords for "auto-login"

Native apps should use OAuth/OIDC Authorization Code Flow with PKCE and browser/system authentication sessions where appropriate. After exchanging the authorization code, store the refresh token in secure storage; keep access tokens in memory if the architecture allows. When reauthentication is needed, use passkeys, system credential providers, or standard flows instead of saving user passwords.

### Never embed client secrets in public apps

Mobile and browser apps cannot keep long-lived client secrets hidden from users who control the device. Secrets embedded in APKs, IPAs, JavaScript bundles, or native binaries can be extracted. Use public clients with PKCE; confidential client credentials belong in a server-side secret manager.

## 3. What is Apple Keychain?

Keychain is the secure storage service on Apple platforms. Applications interact with Keychain via the Security framework, creating items with attributes and access controls. The OS manages storage, protection, and access control based on entitlements, access groups, and accessibility classes.

Keychain can store passwords, tokens, certificates, keys, and small sensitive data blobs. Private keys can be generated or used through cryptographic APIs; for certain key types and devices, private keys can be protected by the Secure Enclave.

### Keychain items

An item may include:

- Class: generic password, internet password, key, certificate, or identity.
- Account/service/server: attributes identifying the item.
- Access group: group of apps allowed to share the item per entitlements.
- Accessibility: when and under what device conditions access is permitted.
- Access control: user authentication conditions such as passcode or biometrics.
- Value data or key reference: protected data or key reference.

Do not use a single fixed service/account pair for all credentials if doing so causes different tokens or accounts to overwrite one another. Use clear namespaces, manage versions, and handle duplicate items.

### Accessibility classes

Accessibility classes specify when an item can be accessed, such as while the device is unlocked or after the first unlock following boot. "This device only" variants restrict items from migrating through backups/restores or syncing.

Common choices in Keychain Services include:

- **When unlocked:** accessible only while the device is unlocked.
- **After first unlock:** accessible after the user unlocks the device for the first time following reboot; suitable for certain background tasks, though risks must be weighed.
- **When passcode set:** requires the device to have a passcode configured and can combine with Secure Enclave/access control depending on key type.
- **This device only:** item is not migrated via backup/restore or synced under the semantics of the corresponding class.

Class names and valid combinations vary across API/platform versions. Select based on actual requirements rather than assuming the most convenient class is secure enough.

### Access groups and Keychain sharing

Multiple apps from the same developer can share Keychain items through a Keychain access group if granted matching entitlements. This creates a trust boundary among apps from the same development team.

- Share credentials only when there is a clear product requirement.
- Do not grant broad access groups to all apps merely for integration convenience.
- Verify entitlements during signing/provisioning.
- Do not treat matching bundle identifiers alone as sufficient proof for sharing.
- When removing or migrating apps, handle old items per policy; never assume uninstallation wipes Keychain items cleanly.

Keychain items may persist after an app is uninstalled in certain cases. If data must be purged when a user deletes an account or uninstalls an app, implement explicit deletion and server-side revocation; do not rely on uninstall as a credential-deletion mechanism.

## 4. Secure Enclave on Apple devices

The Secure Enclave is a hardware-based security subsystem isolated from the application processor. It supports generating and using specific key types under policy while protecting key material from direct extraction via standard APIs.

### Non-exportable private keys

With a private key protected by the Secure Enclave, an app can request data signing using a key reference. The app receives the signature, never the raw private key.

This reduces the blast radius if an attacker reads app files or memory from certain components. However:

- A compromised app can still invoke signing operations if policy permits.
- An attacker can control what gets signed if the app does not verify transaction/context details.
- The Secure Enclave does not replace server-side authorization.
- Algorithm/key type support depends on the device and API.
- Backup/restore does not turn a Secure Enclave private key into an exportable key.

### User presence and biometric access control

Applications can require user authentication via passcode or biometrics before operating on a key/item. Access controls can bind to biometric enrollment state, the current biometric set, or user presence requirements.

For example, a private key used to sign transactions may require biometric authentication on every use. When the biometric set changes, policy can invalidate the key and require re-enrollment.

Do not prompt for biometrics on every minor action if doing so harms UX. Choose policies proportional to impact: opening the app, viewing data, exporting data, changing authenticators, or signing transactions may warrant different rules.

### Biometrics are not a secret sent to the server

Face ID/Touch ID verify the user locally via the OS. The app typically receives permission to proceed or access the key, never raw biometric templates. Never send biometric data to the backend, and never claim the server authenticated a face or fingerprint merely because a local biometric prompt succeeded.

## 5. What is Android Keystore?

Android Keystore is a system enabling apps to create, store, and use key material via Android APIs. Keys can live in a software-backed Keystore or be protected by hardware such as a Trusted Execution Environment (TEE) or StrongBox where supported by the device.

Crucially, the app typically holds an alias/key reference while cryptographic operations are executed by the provider. Private keys can be non-exportable from Keystore; the app requests signing/decryption without reading key bytes.

### Aliases and key entries

Each key entry has an alias within the app's namespace. An alias is not a secret; it is a reference name. Protection lies in key access permissions, state, and policy.

- Create separate aliases per purpose, such as challenge signing vs. database encryption.
- Never reuse a single key across different cryptographic purposes.
- Include versions in aliases or metadata to support rotation.
- Verify the key still exists and remains usable after updates/restores.
- Handle devices that do not support hardware-backed keys.
- Never fall back to writing raw private key bytes to a file simply because Keystore is unavailable.

### TEE and StrongBox

A TEE is an execution environment isolated by hardware/firmware on some devices. StrongBox is a dedicated security environment with stricter protection guarantees when supported by hardware.

Hardware-backed keys reduce key extraction risks, though exact assurance depends on the device, manufacturer, Android version, and implementation. Apps must check security levels/attestation when required by policy, rather than inferring StrongBox solely because key generation succeeded.

### User authentication requirements

Android Keystore can configure keys to be usable only after user authentication via platform-supported mechanisms. Depending on API level and configuration, keys can require authentication on every operation or within a validity window.

Distinguish among:

- A hardware-protected key.
- A key requiring user authentication.
- Displaying a biometric prompt.
- A key bound to biometric enrollment or device credentials.

These are distinct properties. A key can be hardware-backed without requiring biometrics; a key requiring biometrics does not necessarily live inside StrongBox.

## 6. StrongBox and key attestation

StrongBox can provide a more isolated environment for storing and using keys than a TEE, with additional hardware protections. Not every Android device has StrongBox; apps must define a clear fallback policy.

### When to require StrongBox?

Require StrongBox for high-value private keys when:

- The device supports it.
- Performance and algorithms meet the use case.
- Product policy mandates a specific hardware protection level.
- A clear fallback or denial workflow exists when unsupported.

Do not mandate StrongBox across all devices if the business case does not require it and users would be locked out without an alternative.

### Key attestation

Android key attestation can provide evidence of key generation properties, security level, and boot/OS state in a platform-supported attestation structure. The backend must verify the attestation chain, challenge, timestamps, certificate status, and relevant extensions.

General workflow:

1. The backend generates a random, single-use challenge bound to an enrollment transaction.
2. The app creates a key pair in Android Keystore, passing the attestation challenge.
3. The app sends the certificate chain and public key to the backend.
4. The backend verifies the chain up to an appropriate trust anchor, confirms the challenge matches and has not been used.
5. The backend evaluates security level, application identity, verified boot, and policy attributes.
6. The backend binds the public key to the account/device per policy.
7. The backend consumes the challenge and completes enrollment.

Attestation does not prove a device is completely uncompromised. It is a point-in-time signal about the environment and key at creation; the backend still needs authorization, risk assessment, revocation, and behavioral checks.

### Never send private keys to the server

The server only needs the public key and protocol-defined attestation proof. If an app sends a private key to "register the device," the design defeats the primary benefit of Keystore.

## 7. Keychain vs. Keystore: similarities and differences

| Aspect | Apple Keychain / Secure Enclave | Android Keystore / StrongBox |
| --- | --- | --- |
| Purpose | Credential storage and key/access-control management | Key management and cryptographic operations |
| Secrets/tokens | Keychain items | Typically encrypt secret and store in app storage; protecting key resides in Keystore |
| Private keys | Can generate/use keys in Secure Enclave where supported | Can generate/use hardware-backed keys in TEE/StrongBox |
| Non-exportable keys | Yes, for supported key types and devices | Yes, for keys generated inside Keystore |
| User authentication | Keychain access control, passcode/biometric policy | Key authorization and user-auth requirements |
| App sharing | Keychain access groups/entitlements | App UID/sandbox; share via Android identity/IPC mechanisms, never arbitrary alias sharing |
| Backup/sync | Accessibility class, synchronizable flag, and iCloud Keychain semantics | Keystore key material is typically device-bound; app data backups need separate policies |
| Attestation | Mechanisms proving key/device properties via appropriate Apple APIs and ecosystem | Android key attestation with certificate chains |
| Hardware assurance | Secure Enclave on supported devices | TEE/StrongBox depending on device |
| Compatibility | Varies by OS/device/API | Varies by API level, manufacturer, and hardware |

Do not build a naive abstraction assuming both platforms behave identically. You can define a shared interface like `SecureCredentialStore` or `DeviceKeyProvider`, but iOS/Android adapters must preserve platform-specific semantics for accessibility, biometrics, backups, attestation, and key lifecycles.

## 8. Storing tokens and credentials in native apps

Native apps must decide which tokens are persisted, which remain in memory only, and when they must be deleted.

### OAuth/OIDC for native apps

Standard flow:

1. Open the system browser or platform-provided authentication session.
2. Use Authorization Code Flow with PKCE.
3. Validate `state` and OIDC `nonce` per transaction.
4. Exchange the authorization code at the token endpoint with the PKCE verifier.
5. Verify the ID token using an OIDC client library.
6. Store the refresh token in Keychain/Keystore-backed storage.
7. Keep access tokens in memory where possible; refresh when needed.
8. Upon logout, delete local tokens and invoke appropriate revocation/logout endpoints.
9. Upon refresh-token reuse or credential compromise, follow server-side revocation policy.

Never use an embedded WebView to collect passwords when a platform/system browser flow is appropriate. Never parse OAuth protocols manually with string manipulation when standard libraries exist.

### Access tokens and refresh tokens

- Access tokens typically have short lifetimes and specific audiences.
- Refresh tokens carry higher value because they can mint new access tokens.
- Protect refresh tokens with secure storage and server-side rotation/reuse detection.
- If a refresh token is stolen, an attacker can maintain access until the token family is revoked.
- Never store tokens in unencrypted preferences, plaintext SQLite, or logs.
- Purge tokens from memory/caches upon logout or account switch.

### Cookies and WebViews

If an app uses web sessions, cookies should be managed by the platform's cookie store with appropriate Secure, HttpOnly, SameSite, and domain/path attributes. Never copy session cookies into custom preferences or JavaScript storage. Local logout must terminate the server session; deleting cookies is only a client-side step.

### Browser storage

For web apps, avoid storing long-lived bearer tokens in `localStorage` or `sessionStorage` because JavaScript running in the origin can read them if XSS occurs. Prefer a BFF/server-side session architecture or properly configured HttpOnly, Secure, SameSite cookies. Cookies automatically sent with requests require CSRF protection. No storage choice compensates for unmitigated XSS and CSRF.

## 9. Storing secrets and data keys on devices

Some apps must encrypt offline data such as notes, documents, or local databases. Keychain/Keystore can protect a key-encryption key while larger data is encrypted in files/databases.

### Envelope encryption

A common pattern:

1. Generate a random Data Encryption Key (DEK).
2. Encrypt data with the DEK using AEAD such as AES-GCM.
3. Wrap the DEK with a Key Encryption Key (KEK) held in Keychain/Keystore or KMS.
4. Store the ciphertext, nonce/IV, authentication tag, and version metadata.
5. When reading, obtain the KEK/key handle, unwrap the DEK, and verify the AEAD tag.
6. On KEK rotation, rewrap the DEK; on DEK rotation, re-encrypt the data.

Never encrypt all files directly with a static hardcoded key embedded in the app. If a key is hardcoded or stored alongside ciphertext, attackers can extract both from the app package.

### AEAD nonces

With AES-GCM, nonces/IVs must obey per-key uniqueness requirements. Reusing a nonce under the same key can break security guarantees. This nonce is an AEAD algorithm parameter; it does not prevent replay of a valid ciphertext on its own. If the app must reject stale data, maintain a separate version/counter or integrity-protected state.

### Never roll your own crypto

Use platform crypto APIs or maintained libraries. Never implement custom AES, RSA, PBKDF2, or key serialization routines. Configure algorithms, key sizes, modes, and padding to current platform profiles and threat models.

## 10. Biometrics, passcodes, and access policies

Biometrics provide convenient UX, but are not always the right gate for every credential.

### Choosing policies by operation

| Operation | Recommended policy |
| --- | --- |
| Reading non-sensitive preferences | Standard app sandbox |
| Retrieving refresh token to sustain a session | Secure storage; may require device unlocked |
| Signing high-value transactions | Non-exportable key, user presence/verification, and transaction binding |
| Adding/removing an authenticator | Strong reauthentication, notification, and audit |
| Reading sensitive offline data | Data encryption and appropriate key access policy |
| Recovering after device loss | Dedicated recovery ceremony; never rely solely on biometrics |

### Biometric enrollment changes

Some policies bind a key to the current biometric set. When a user adds or removes a biometric, the key/item may become inaccessible. The app should:

- Clearly inform the user when new enrollment invalidates credentials.
- Require reauthentication or recovery per policy.
- Never silently downgrade to a weak password without an explicit policy decision.
- Provide backup authenticators or recovery workflows.
- Revoke old keys on the server if the device is lost or compromise is suspected.

### Device passcode fallback

If policy allows device passcodes, users can access the key via passcode when biometrics are unavailable. This is an application assurance decision. Never describe a biometric prompt as "Face ID only" if the OS can allow passcode fallback.

## 11. Backup, restore, synchronization, and migration

Backup/sync is a common place where credential storage models break down. An item may be safe inside Keychain yet should never be copied to another device or cloud backup.

### Apple

- Accessibility classes and the `synchronizable` attribute govern access/sync behavior.
- Certain items can sync via iCloud Keychain per platform semantics.
- Items marked `this-device-only` are designed not to migrate across certain backup/restore paths.
- Private keys in the Secure Enclave are hardware-bound and are not restored like ordinary key bytes.
- When changing devices, require enrolling new credentials or using supported sync/recovery workflows.
- Never treat iCloud sync as proof that every app item is synchronized.

### Android

- Key material in Android Keystore is typically device-bound and is not backed up like normal app data.
- When an Android app is uninstalled, keys under the app's namespace/UID are typically wiped by the system; do not design assuming aliases survive reinstall.
- App data backups may copy ciphertexts, leaving the new device without the key to decrypt them.
- Backup/restore configurations must exclude sensitive data or implement intentional migration.
- Upon restore, the app must detect missing or unusable key aliases.
- Users should reauthenticate/re-enroll rather than trying to recover lost private keys.
- Never export private keys just to make backups work.

### Sync decisions

Answer these questions:

- Is data allowed to sync across devices?
- If synced, is it ciphertext or plaintext?
- By what mechanism are decryption keys synchronized?
- How must a new device authenticate to receive keys?
- How does a user recover if they lose all devices?
- Does revoking one device revoke other devices' ability to read data?

Synchronizing tokens or private keys is not secure by default. For device-bound credentials, it is usually better to enroll separate keys per device and store public keys on the server.

## 12. Lifecycle: enrollment, rotation, revocation, and logout

Secure storage is part of a lifecycle, not a write-once-and-forget action.

### Enrollment

- Generate the key inside Keychain/Keystore.
- Retrieve the public key or credential reference.
- Send the public key and required proof to the server.
- The server binds the key to the subject/device and policy.
- Store metadata on key ID, algorithm, createdAt, status, and attestation if available.
- Never send the private key to the server.

### Rotation

- Generate a new key version.
- Register the new public key with the server.
- Verify signing operations with the new key.
- Transition the client to the new key.
- Revoke the old key when safe.
- Delete old aliases/items per policy.
- Retain audit metadata.

### Revocation

When a device is lost, an app is removed from an organization, or a key is suspected compromised:

- The server revokes the device credential/public key.
- Revoke the refresh-token family and sessions tied to the device.
- Mark the device as no longer trusted.
- The app deletes local items if still accessible.
- The backend rejects assertions/challenges from the old key.
- Notify the account owner and write an audit entry.

Deleting a local item does not revoke the public key registered on the server. Server-side revocation is mandatory to stop attackers from using copied credentials.

### Logout

Logout should delete refresh tokens and session data from secure storage and call server-side revocation when online. If logging out offline, the app can delete local credentials and record pending status per design; never claim all sessions were revoked until the server confirms.

### Uninstalling the app

Do not rely on uninstallation to guarantee credential removal. Keychain items can survive app deletion; Android app data is usually removed on uninstall, yet backups, shared storage, or server credentials persist. Implement dedicated account removal/revocation actions.

## 13. Threat model and protection limits

Keychain/Keystore protects key material within a defined boundary. They do not turn a device into a completely trusted environment.

| Threat | How Keychain/Keystore helps | Additional controls |
| --- | --- | --- |
| App database copied | Keeps keys separate from app files or encrypts keys | Data encryption, backup policy |
| Another app reads data | Sandbox and access control | Entitlements, UID isolation |
| Private key extraction | Non-exportable/hardware-backed keys reduce feasibility | Attestation, server-side risk checks |
| Malware controlling the app | May not read key bytes, but can invoke valid APIs | Transaction binding, step-up, integrity signals |
| Rooted/jailbroken device | Can weaken sandbox and runtime trust | Risk policy, restrict actions, revoke |
| XSS/WebView injection | Secure storage does not stop JS from abusing sessions if tokens enter JS | HttpOnly cookies/BFF, CSP, input/output security |
| Backup exposure | This-device-only and backup exclusions reduce risk | Encrypt backups, exclude secrets from backups |
| Debug/log leakage | Keychain/Keystore does not protect already-logged data | Redaction, disable sensitive debug output |
| Social engineering user auth | Users may be tricked into approving biometric/passcode prompts | Display transaction context, anti-phishing |
| Server compromise | Weak protocols let rogue servers abuse device keys | Audience binding, challenges, authorization, key revocation |

### Runtime compromise

If an attacker controls the app's process, they can call APIs to read Keychain items accessible to the app, ask Keystore to sign data, or grab tokens after the app decrypts them. Non-exportable keys prevent extracting key bytes, but do not stop the key from being abused as a signing oracle.

Therefore, for high-value actions, bind signatures to the transaction digest, audience, nonce, and action. The backend must verify the proof and enforce authorization; never treat "a valid signature from the device" as authorization for everything.

### Jailbreak/root signals

Never rely on a single root/jailbreak indicator. Detection can be bypassed and produces false positives. Combine multiple signals and apply risk-based decisions: require step-up auth, limit sensitive features, deny high-privilege operations, or revoke sessions when evidence of compromise exists.

## 14. Swift: storing a refresh token in Keychain

The example below illustrates adding, reading, and deleting a generic password item via the Security framework. Applications must manage service/account identifiers, accessibility, and duplicate/update errors. Never log tokens.

```swift
import Foundation
import Security

enum KeychainStoreError: Error {
    case unexpectedStatus(OSStatus)
    case invalidData
}

final class RefreshTokenStore {
    private let service = "com.example.auth"
    private let account = "refresh-token"

    func save(_ token: String) throws {
        guard let data = token.data(using: .utf8) else {
            throw KeychainStoreError.invalidData
        }

        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]

        let attributes: [String: Any] = [
            kSecValueData as String: data,
            kSecAttrAccessible as String:
                kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        ]

        let status = SecItemAdd(
            query.merging(attributes) { _, new in new } as CFDictionary,
            nil
        )

        if status == errSecDuplicateItem {
            let updateStatus = SecItemUpdate(
                query as CFDictionary,
                attributes as CFDictionary
            )
            guard updateStatus == errSecSuccess else {
                throw KeychainStoreError.unexpectedStatus(updateStatus)
            }
        } else if status != errSecSuccess {
            throw KeychainStoreError.unexpectedStatus(status)
        }
    }

    func read() throws -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]

        var result: CFTypeRef?
        let status = SecItemCopyMatching(query as CFDictionary, &result)

        if status == errSecItemNotFound {
            return nil
        }
        guard status == errSecSuccess else {
            throw KeychainStoreError.unexpectedStatus(status)
        }
        guard let data = result as? Data,
              let token = String(data: data, encoding: .utf8) else {
            throw KeychainStoreError.invalidData
        }
        return token
    }

    func delete() throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]

        let status = SecItemDelete(query as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else {
            throw KeychainStoreError.unexpectedStatus(status)
        }
    }
}
```

This is a minimal example. Production code must handle migrations/versioning, account switching, access groups, accessibility classes, concurrency, and locked-device errors. If a token requires biometric or passcode verification on every read, configure appropriate access control rather than accessibility alone. For refresh tokens, the server still requires rotation/reuse detection and revocation.

### Storing private keys in Secure Enclave

For keys signing challenges, generate the key pair via Security APIs and store only the key reference/metadata. Send the public key to the server; keep the private key non-exportable. Configure access controls per policy and validate server-issued challenges before signing. Never arbitrarily use this signing key to encrypt data if created solely for signing.

## 15. Kotlin/Java: generating keys in Android Keystore

The following Kotlin example generates an EC signing key pair in Android Keystore. Depending on Android version, device, and provider, supported algorithms/curves/StrongBox vary; check support and define a fallback policy.

```kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.Signature

class DeviceSigningKey(private val alias: String) {

    fun create() {
        val generator = KeyPairGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_EC,
            "AndroidKeyStore"
        )

        val spec = KeyGenParameterSpec.Builder(
            alias,
            KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY
        )
            .setAlgorithmParameterSpec(
                java.security.spec.ECGenParameterSpec("secp256r1")
            )
            .setDigests(KeyProperties.DIGEST_SHA256)
            .setUserAuthenticationRequired(true)
            .build()

        generator.initialize(spec)
        generator.generateKeyPair()
    }

    fun sign(challenge: ByteArray): ByteArray {
        val keyStore = KeyStore.getInstance("AndroidKeyStore")
        keyStore.load(null)

        val privateKey = keyStore.getKey(alias, null) as java.security.PrivateKey
        val signer = Signature.getInstance("SHA256withECDSA")
        signer.initSign(privateKey)
        signer.update(challenge)
        return signer.sign()
    }

    fun publicKeyEncoded(): ByteArray? {
        val keyStore = KeyStore.getInstance("AndroidKeyStore")
        keyStore.load(null)
        return keyStore.getCertificate(alias)?.publicKey?.encoded
    }
}
```

This illustrates the basic flow; production code must handle user-auth validity windows, biometric prompt/crypto objects, key invalidation, hardware security levels, StrongBox fallbacks, attestation, and missing-key errors. Never sign arbitrary client-supplied challenges; challenges must carry expiry, nonces, audiences, and transaction binding verified by the backend.

### Distinguishing key generation from secret storage

Android Keystore primarily protects key material and cryptographic operations. To store a refresh token or string secret, typically generate an AES key in Keystore, encrypt the secret using AEAD, and store the ciphertext in app-private storage. When reading, use the Keystore key to decrypt. This design still requires managing nonce uniqueness, authentication tags, backup/restore, and key invalidation.

## 16. Testing and operations

Secure storage must be tested on real physical devices across lifecycle states. Emulators/simulators may not accurately model hardware, biometrics, or key attestation.

### Test matrix

| Case | Action | Expected outcome |
| --- | --- | --- |
| Save token | Save a new refresh token | Reads back exact token, nothing written to logs |
| Tampered token | Modify ciphertext or tag | Decryption fails |
| Missing item | Read initially or after deletion | Returns absent state without crashing |
| Duplicate item | Save with same service/account | Controlled update without competing items |
| Account switch | Log out user A, log in user B | Never returns A's token |
| Locked device | Read item requiring unlocked state | API returns appropriate error; app avoids weak fallbacks |
| Biometric enrollment changed | Add/remove biometric | Policy-bound key invalidated or recovery required |
| Biometrics locked out | Repeated failed auth attempts | Handled per OS policy without leaking tokens |
| App reinstall | Reinstall the app | Residual items handled per policy, account verified |
| iOS backup/restore | Restore onto another device | This-device-only items are not assumed to migrate |
| Android backup/restore | Restore ciphertext without Keystore key | App detects missing key and requires recovery |
| StrongBox unsupported | Generate key on non-StrongBox device | Falls back or denies per policy |
| Invalid key attestation | Invalid chain/challenge/identity | Backend rejects enrollment |
| Deleted key | Delete alias/item | App prompts re-enrollment, backend updates key status |
| Lost device | Admin/user revokes device | Backend rejects assertions and refresh tokens |
| Logout | Delete local token and revoke server-side | Session/token family handled within proper scope |
| Root/jailbreak | Run in high-risk environment | Risk policy applied without relying on a single signal |
| Debug build | Inspect logs/crash reports | No tokens, keys, or secrets |
| Memory/runtime compromise | Manipulate app process | Backend still enforces proof/context and authorization |
| Concurrent access | Multiple threads reading/writing tokens | Never returns stale token after account switch |
| Key rotation | Enroll new key and revoke old key | New key works; old key rejected |
| App data backup | Inspect backup files | No plaintext secrets or private keys |
| Access group | App lacking entitlement attempts item read | Keychain denies access |
| WebView/XSS | Script attempts to read token | Token does not reside in JavaScript storage |
| Refresh token reuse | Reuse already-rotated token | Server detects and applies family revocation policy |

### Observability

Safe metadata to record:

- Non-sensitive credential reference or key ID.
- Operation type: create, read, sign, refresh, revoke, or delete.
- Outcome and reason code.
- App version, OS version, and security level if permitted by policy.
- Timestamp, device reference, and correlation ID.

Never log tokens, passwords, private keys, TOTP seeds, recovery codes, plaintext secrets, biometric data, or full assertions. Avoid excessive collection of device fingerprints and environment data.

## 17. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing refresh tokens in plaintext preferences | Tokens exposed if app data is copied | Keychain/Keystore-backed storage |
| Hardcoding API secrets in binaries | Attackers extract secrets from the app | Never embed confidential secrets in public clients |
| Saving private keys as files | Keys can be copied | Generate non-exportable keys in platform store |
| Thinking Keystore stores raw strings directly | Misused APIs or plaintext tokens | Encrypt secrets using a Keystore key |
| Reusing one key for all purposes | Key compromise affects multiple features | Dedicated keys per purpose and usage |
| Ignoring accessibility/access controls | Credentials accessible in improper states | Choose policies aligned with threat model |
| Assuming biometrics are always available | Users locked out on biometric changes | Provide fallback/recovery with matching assurance |
| Trusting hardware-backed keys blindly | Runtime malware can still invoke keys | Transaction binding, attestation, and backend checks |
| Sending private keys to the server | Defeats non-exportable protection | Send only public keys and attestation |
| Trusting attestation without verifying chain | Accepts forged keys or replayed challenges | Verify chain, challenge, and policy server-side |
| Treating uninstall as Keychain wipe | Items can persist | Delete/revoke credentials explicitly via lifecycle |
| Backing up ciphertext without key management | Restores cannot decrypt | Backup policies and recovery/migration flows |
| Unlimited device credential syncing | Losing one cloud account impacts many devices | Distinguish synced vs. device-bound keys |
| Putting bearer tokens in localStorage | XSS can steal tokens | BFF/HttpOnly cookies or appropriate secure storage |
| Failing to clear tokens on account switch | User B can use User A's session | Account-scoped keychain items and logout cleanup |
| Deleting locally without server revocation | Attackers continue using registered tokens/keys | Server-side revocation |
| Logging errors with secrets | Credentials leak into telemetry | Redaction and minimal metadata |
| Failing to handle key invalidation | App crashes or weak fallbacks | State machines and re-enrollment |
| Unified wrapper erasing platform semantics | Backup/biometric/accessibility nuances overlooked | OS-specific adapters |
| Skipping real-device testing | Hardware/provider differences missed | Physical device/OS test matrix |

## 18. Keychain and Keystore design checklist

Before release, answer:

1. **Data inventory:** Which items are secrets, tokens, private keys, public keys, or ordinary data?
2. **Purpose:** Is each key used for signing, encryption, wrapping, or authentication?
3. **Storage:** Is the secret stored directly in Keychain or encrypted using a Keystore key?
4. **Non-exportability:** Is a non-exportable private key needed? What protection level does the device support?
5. **Hardware:** Are Secure Enclave, TEE, or StrongBox required, or treated as supplementary signals?
6. **Access control:** When can the key/item be accessed? Are passcode, biometrics, or user presence required?
7. **Fallback:** How is recovery handled when biometrics change, devices lack support, or keys are invalidated?
8. **Token lifecycle:** How are refresh tokens rotated/revoked? How long do access tokens remain in memory?
9. **Backup/sync:** Which data is backed up/synced? Which keys are device-bound? How are restores handled?
10. **App boundary:** Are access groups, UIDs, entitlements, and IPC strictly scoped?
11. **Runtime:** If the app process is compromised, how could an attacker read or invoke keys?
12. **Server binding:** How is the public key bound to subject/device? Do challenges have nonces, audiences, and expiry?
13. **Revocation:** What does the backend revoke if a device is lost or a credential compromised?
14. **Logout/account switch:** How are local items, cookies, caches, and server sessions handled?
15. **Logging:** Are tokens, seeds, private keys, and sensitive data stripped from telemetry?
16. **Testing:** Have you tested locked devices, biometric changes, backup/restore, key invalidation, root/jailbreak, and app reinstall?

## 19. Practical exercise

A financial app on iOS and Android stores access tokens and refresh tokens in a preferences file. The app creates an RSA private key saved as a file to sign money transfer requests. When users enable Face ID or fingerprint authentication, the app checks only the UI prompt result and still reads the private key from the file. On logout, the app deletes preferences without calling server revocation. Automatic backups copy the entire app data directory. The backend verifies only the signature without binding the challenge to the transaction details.

**Requirements:**

1. List the risks of the current token and private key storage approach.
2. Design refresh token storage using Keychain on iOS and Keystore-backed encryption on Android.
3. Propose generating non-exportable private keys in Secure Enclave/Android Keystore; state conditions for StrongBox and fallbacks.
4. Design access controls requiring biometrics or device credentials at signing time.
5. Describe public key enrollment, key attestation, and how the backend verifies challenges.
6. Bind signatures to nonce, audience, action, recipient, and transaction amount.
7. Design backup/restore and account recovery when users switch or lose devices.
8. Design logout and server-side revocation for sessions/refresh-token families/keys.
9. Write tests for backup restore, biometric enrollment changes, app reinstall, root/jailbreak, key invalidation, and transaction replay.

**Self-assessment hints:** UI biometric prompts do not protect a private key if the app still reads the key from a file. Private keys must be created and used inside the platform keystore; the server receives only the public key. Tokens must use secure storage, yet logout still requires server-side revocation. Signatures must bind to a transaction digest and a single-use challenge so they cannot be replayed for another transaction.

---

**Key takeaway:** Keychain and Keystore provide OS-managed boundaries for storing and using credentials. Secure design requires **classifying data, keeping private keys non-exportable where appropriate, applying risk-based access controls, managing backups/sync and lifecycles, and revoking credentials server-side**. Hardware-backed keys reduce extraction risk but do not stop a compromised process from calling the key; backends must still verify challenges, transaction binding, and authorization.
