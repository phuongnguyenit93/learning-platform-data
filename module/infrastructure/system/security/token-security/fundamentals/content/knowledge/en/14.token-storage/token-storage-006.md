# Mobile Secure Storage

In mobile applications, **access tokens**, **refresh tokens**, and keys used to prove device possession are **security assets**, not ordinary configuration strings. An OAuth 2.0 access token permits API calls within its granted `scope` and `aud`; a refresh token can mint new access tokens as long as the grant remains valid. If copied, anyone holding the token can abuse those permissions, especially with **bearer tokens**.

The **"Mobile secure storage"** lesson belongs to the **Token storage** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to understand how to protect tokens on **iOS and Android** across the lifecycle of issuance, JWT/opaque token validation, OAuth 2.0/OpenID Connect (OIDC), storage, revocation, and preventing theft/replay. The focus is not only "where to put the token," but also **who can access it, when, what happens on device lock/backup/restore, and what happens when a token leaks**.

**Principle:** use the operating system's secure storage or **non-exportable keys from Android Keystore to encrypt data**, enforce least privilege, never store tokens in easily readable areas, and **never treat secure storage as a substitute for OAuth/AS/API authorization**. Rooted/jailbroken devices or hijacked app processes remain at risk even when OS secure storage is used properly.

## 1. Which Assets Need Protection and Against Whom?

Before picking storage APIs, define a **threat model**. Consider a mobile app `orders-mobile` signing in via Authorization Code + PKCE, calling `Orders API`, and optionally keeping the session alive while the user is away from the app.

| Asset | Significance | If Compromised | Protection Direction |
|---|---|---|---|
| **Access token** | Credential for calling Resource Server per audience/scope/time | Replayed to call APIs if bearer and unblocked | Short-lived; keep in memory when sufficient; if persisted, use encryption/secure storage |
| **Refresh token** | Credential to request new access tokens at token endpoint | Can prolong access across repeated refreshes | Store in Keychain/Keystore-backed encryption, rotation/reuse detection, client/grant binding |
| **ID token (OIDC)** | Authentication info for the client; may hold personal claims | Information disclosure or misuse for wrong purpose | Retain only if needed, avoid logs/caches; never use to call APIs |
| **PKCE code_verifier** | Temporary secret for one authorization transaction | Used alongside stolen authorization code to swap for tokens | Short-lived, bound to transaction, deleted after callback or timeout |
| **DPoP private key** | Key signing proof-of-possession per design | Copied token + key could be abused | Prefer non-exportable keys and restrict signing via Keystore/Keychain/Secure Enclave per platform |
| **Client secret embedded in app** | **Must not be treated as secret** in public mobile clients | Anyone with the binary can extract it | Never rely on hardcoded secrets to authenticate mobile clients |
| **App sessions, cookies, user info** | User and session context | Session hijacking or PII exposure | Dedicated policies for sessions, cookies, and caches; store minimally |

**Protection must consider multiple adversaries:** malicious co-resident apps on the device, device loss, backups, debug/log/analytics leaks, clipboards, malware, runtime instrumentation, Android root, iOS jailbreak, and backend/AS compromise. No single storage mechanism solves all of these alone.

### Three Distinct Objectives

1. **Confidentiality at rest:** someone reading files/backups should not read plaintext tokens.
2. **Usage access control:** certain secrets/keys may require an unlocked device or user authentication; keys can be scoped to the app/device.
3. **Safety in use:** once the app is permitted to use a token, it puts the token in memory and HTTP requests. Malware or process hooks can steal the token at that moment.

**Never claim** "Keychain/Keystore guarantees tokens can never be extracted under any circumstance." Secure stores eliminate many attack paths, yet are not absolute shields against a compromised process or operating system.

## 2. Mobile OAuth Lifecycle and Suitable Storage Points

For standard native apps, use **Authorization Code + PKCE S256 via the system browser** per RFC 8252. The app must neither collect the user's password directly nor embed a client secret in its binary as a trusted secret.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant M as Mobile app
    participant B as System browser
    participant AS as Authorization Server
    participant S as OS secure storage
    participant API as Resource Server

    M->>M: Generate state, code_verifier, code_challenge
    M->>B: Open /authorize with PKCE
    B->>AS: User authentication / consent if needed
    AS-->>B: Redirect authorization code + state
    B-->>M: Redirect routed by OS back to app
    M->>M: Verify state and transaction
    M->>AS: /token with code + code_verifier
    AS-->>M: Access token (+ refresh/ID token if eligible)
    M->>S: Persist refresh token securely if issued
    M->>M: Keep short-lived access token in memory when feasible
    M->>API: HTTPS + right access token
    API->>API: Validate issuer, audience, scope, expiry, policy
    API-->>M: Authorized response
~~~

Redirect URIs must be registered and validated properly. Prefer **claimed HTTPS redirects** (Android App Links/iOS Universal Links) where practical; with custom URI schemes, understand the risk of another app registering the same scheme. PKCE protects against exchanging intercepted authorization codes, **not stored refresh tokens**.

### Which Tokens Need Persistence?

| Requirement | Approach | Notes |
|---|---|---|
| User only uses app in foreground; re-login is acceptable | Short-lived access token in memory; no need to persist refresh token | Minimizes disk footprint |
| Keep session across app/process restarts | Store refresh token in secure storage, access token in memory | Grant/refresh token may still be revoked or expire at any time |
| Background sync | Evaluate refresh policy and availability while device is locked | Never downgrade protection across the entire store just for background jobs |
| App holds sensitive financial/admin privileges | Require user presence/re-authentication on sensitive actions | Biometric gating does not replace server-side authorization |
| Multi-account support | Separate storage entries and clear policies per account/tenant | Never let account A's token be used in account B |

**Access tokens do not have to be persisted by default.** With a valid refresh token, the app can obtain a new access token; however, rotation, network errors, rate limits, and UX must be handled. If persisting access tokens across processes is required, protect them equivalently and acknowledge residual risk.

## 3. Where Should Tokens Never Be Stored?

| Location / Method | Why Unsafe for Raw Tokens |
|---|---|
| Unencrypted Android `SharedPreferences` or DataStore | App-private storage is sandboxed, yet data can still leak via backups, misconfiguration, OS bugs, or device compromise |
| iOS `UserDefaults`, plists, or files in Documents/Caches | Not secret-management APIs; easily backed up, synced, or accessed unexpectedly |
| Plaintext SQLite/Room/Core Data | Just database engines; do not establish a secret boundary for tokens |
| External/shared storage, photo directories, clipboard | Readable by other apps, users, or companion devices |
| URL queries, deep links, crash reports, HTTP logs, analytics | Can leak to intermediaries, history, referrers, or support staff |
| Source code, `BuildConfig`, resources, hardcoded strings in binaries | Mobile packages are distributed; attackers can extract contents |
| Base64/Base64url encoding, "obfuscation," custom string XOR | Changes representation only; **not secret encryption** |
| One-way hashing access/refresh tokens intending to send the hash to APIs | Tokens must be presented per protocol; "hashed tokens" break valid presentation and create flawed designs |

**App sandboxing is necessary**, yet **insufficient to treat plaintext tokens as properly protected**. When using app-private files/SharedPreferences, **encrypt with protected keys**, use vetted mechanisms, and exclude sensitive data from backups as appropriate.

## 4. Comparing Storage Options on iOS and Android

| Platform | Suitable Mechanism | Where Does the Token Live? | What You Must Understand |
|---|---|---|---|
| **iOS/iPadOS** | Keychain Services (`SecItemAdd`, `SecItemCopyMatching`, `SecItemUpdate`, `SecItemDelete`) | Keychain item with accessibility class and access controls | Choose `kSecAttrAccessible`, entitlements, backup behavior, and user presence |
| **iOS/iPadOS** | Secure Enclave for suitable keys | Hardware-backed private keys/key ops, **not a place to stuff arbitrary JWT strings** | Secure Enclave primarily protects keys and crypto ops; tokens still generally live in Keychain |
| **Android** | Android Keystore + authenticated encryption, e.g. AES-GCM | Non-exportable key in Keystore; token ciphertext in app-private storage | Key protection differs from ciphertext storage; requires backup exclusion, proper IV/tag handling, and decryption error handling |
| **Android** | Hardware-backed Keystore/StrongBox where available and suitable | Key material in TEE/StrongBox depending on device/capabilities | Never assume every device has StrongBox or every key is hardware-backed |
| **Both** | Keep short-lived access tokens in memory when reasonable | Process memory | Limits data at rest, yet cannot prevent hooking/memory compromise |
| **Both** | Backend/session-oriented architecture if product supports it | More sensitive credentials live on backend; mobile holds minimal state | Backends do not eliminate all session/device/API risks; check the threat model |

**Cross-platform secure storage wrappers** in Kotlin Multiplatform, Flutter, or React Native are only safe if the underlying implementation actually uses proper platform APIs, never falls back to plaintext, configures backup/accessibility correctly, and has its lifecycle tested. A package named "secure storage" **is not proof of proper protection**.

## 5. iOS Keychain: Choosing Protection Classes by Need

Apple Keychain stores secrets such as passwords, keys, and tokens via `SecItem*` APIs. A key setting is **`kSecAttrAccessible`**, defining when the app can read the item, while certain values control migration across devices.

| Attribute | When Accessible? | Characteristics |
|---|---|---|
| `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` | While device is unlocked; suitable for foreground-only tokens | Does not migrate to a new device via restore |
| `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` | After first unlock since reboot; can support background work | Does not migrate to a new device; remains accessible while locked after first unlock |
| `kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly` | When a device passcode is set and device is unlocked | Unavailable without passcode; removing passcode deletes items in this class |
| `kSecAttrAccessibleWhenUnlocked` | While device is unlocked | May migrate via certain backup/restore flows per OS policy |
| `kSecAttrAccessibleAfterFirstUnlock` | After first unlock since reboot | May migrate during supported restores; commonly used for background needs |

For refresh tokens used only while the user interacts with the app, **`WhenUnlockedThisDeviceOnly`** is a tight, easily justified choice. For background sync needing access after an initial unlock, **`AfterFirstUnlockThisDeviceOnly`** can be considered, accepting the exposure window while locked after first unlock.

**Never use deprecated `Always` classes** to sidestep locked-device errors. Also do not enable **`kSecAttrSynchronizable`** by default to push refresh tokens to iCloud Keychain; syncing tokens across devices is an architectural decision requiring analysis, not a mere login convenience.

### Sharing and User Presence

- **Keychain Access Groups** allow sharing items across apps with matching entitlements. Enable only when genuinely required; misconfigured groups widen the set of processes with access.
- **`SecAccessControlCreateWithFlags`** can enforce policies like `userPresence` or `biometryCurrentSet` for secrets/keys needing user confirmation. This fits sensitive operations, yet **should not be forced onto a refresh token used continuously in the background** if the UX does not support it.
- **Face ID/Touch ID** enforces device-level access policy; it does not prove the user holds valid OAuth scopes at an API.
- With **`ThisDeviceOnly`**, losing or switching devices requires logging in again. This is the intended security behavior when policy forbids credential migration.
- Keychain items can survive some app uninstall/reinstall cycles; **never assume uninstall always wipes tokens**. Design cleanup flows and test behavior on target OS versions and devices.

## 6. Swift: Storing a Refresh Token in Keychain

Swift example using a **Keychain generic password item** for a single active account. Uses `WhenUnlockedThisDeviceOnly`, keeping tokens out of `UserDefaults` and logs.

~~~swift
import Foundation
import Security

enum TokenStoreError: Error {
    case keychain(OSStatus)
    case invalidUTF8
}

struct RefreshTokenKeychain {
    private let service = "com.example.orders.auth"
    private let account = "refresh-token"

    private var identityQuery: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
    }

    func save(_ token: String) throws {
        let tokenData = Data(token.utf8)

        // If item already exists: update only data,
        // preserving protection attributes of the existing item.
        let status = SecItemUpdate(
            identityQuery as CFDictionary,
            [kSecValueData as String: tokenData] as CFDictionary
        )

        if status == errSecSuccess {
            return
        }
        guard status == errSecItemNotFound else {
            throw TokenStoreError.keychain(status)
        }

        var addQuery = identityQuery
        addQuery[kSecValueData as String] = tokenData
        addQuery[kSecAttrAccessible as String] =
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly

        let addStatus = SecItemAdd(addQuery as CFDictionary, nil)
        guard addStatus == errSecSuccess else {
            throw TokenStoreError.keychain(addStatus)
        }
    }

    func load() throws -> String? {
        var query = identityQuery
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne

        var item: CFTypeRef?
        let status = SecItemCopyMatching(
            query as CFDictionary, &item
        )

        if status == errSecItemNotFound {
            return nil
        }
        guard status == errSecSuccess else {
            throw TokenStoreError.keychain(status)
        }
        guard let data = item as? Data,
              let token = String(data: data, encoding: .utf8) else {
            throw TokenStoreError.invalidUTF8
        }
        return token
    }

    func delete() throws {
        let status = SecItemDelete(identityQuery as CFDictionary)
        guard status == errSecSuccess
                || status == errSecItemNotFound else {
            throw TokenStoreError.keychain(status)
        }
    }
}
~~~

**Limitations and production hardening needed:**

1. This code does not handle token/refresh rotation, OAuth consent, network failures, or API authorization.
2. **Synchronize save/load/delete operations** across concurrent coroutines/tasks/threads; two simultaneous creations can throw `errSecDuplicateItem`. Retry carefully without losing the new refresh token.
3. Items **persisting from older app versions** may carry a different `kSecAttrAccessible`. `SecItemUpdate` only updates data and does not upgrade Keychain policies automatically; write tested migration logic to enforce the proper class.
4. On locked devices, APIs may return errors due to Keychain access restrictions; the app must never fall back to plaintext or silently accept invalid tokens.
5. For multiple accounts, use a safe account/tenant identifier as the **item key**—never put the raw token in `kSecAttrAccount`. Verify the active app session before fetching an item.
6. Deleting the local item on logout only clears on-device storage; you still need to **revoke the refresh token at the AS** per capability/policy and handle unexpired access tokens.
7. `String`/`Data` can linger temporarily in memory; full erasure of runtime/OS copies cannot be guaranteed. Keep lifetimes short and never print sensitive data.

## 7. Android Keystore: Protected Keys, Ciphertext in App-Private Storage

**Android Keystore** manages cryptographic keys and restricts exporting private/secret key material. An app can generate an AES key solely for encryption/decryption and use it to protect the refresh token before writing **ciphertext** to a file inside the app sandbox.

~~~mermaid
flowchart LR
    T["Refresh token received from AS"]
    K["Android Keystore\nnon-exportable AES key"]
    E["AES-GCM authenticated encryption"]
    F[("Private app file\nversion + IV + ciphertext/tag")]
    M["Access token in memory"]
    AS["Authorization Server / token endpoint"]
    API["Orders API"]

    T --> E
    K -->|"Crypto operation"| E
    E -->|"Write blob"| F
    F -->|"Read and decrypt via Keystore"| E
    E -->|"Refresh token when needed"| T
    T -->|"Refresh grant"| AS
    AS -->|"New access token"| M
    AS -->|"New refresh token if rotated"| T
    M -->|"API call to right audience"| API
~~~

**Make the right distinction:** Android Keystore is not a special `SharedPreferences` storing raw refresh token strings directly. It protects **key material**; the application must use that key to perform **authenticated encryption** on contents stored in files or preferences.

### Constraints to Enforce

- Generate an AES key in the `AndroidKeyStore` provider via `KeyGenParameterSpec`, restricting `PURPOSE_ENCRYPT`/`PURPOSE_DECRYPT`, `BLOCK_MODE_GCM`, and `ENCRYPTION_PADDING_NONE`.
- Use **AES-GCM** with a fresh IV/nonce per encryption. Let the provider **generate the IV on encrypt**, storing the IV alongside ciphertext/tag. Never reuse an IV with the same key.
- Keep ciphertext in **app-private storage**, never external/shared storage. Explicitly exclude the file from cloud backups/device transfers when device-bound keys cannot be restored.
- Never store the AES key in source code, preferences, `BuildConfig`, or plaintext alongside the ciphertext.
- Some devices provide TEE/hardware-backed Keystore or **StrongBox**. Availability varies; if hardware backing is required, check capability and define product behavior when unavailable. Never assume StrongBox is always present.
- Handle **key invalidation**, restored files missing keys, biometric changes if key policy binds them, or corrupted storage blobs. Safe behavior is deleting untrusted state and prompting re-login, never bypassing encryption.

### Regarding `EncryptedSharedPreferences`

AndroidX `EncryptedSharedPreferences` is marked **deprecated** in `security-crypto 1.1.0` Android docs, so avoid adopting old snippets as new architecture. The replacement is **not storing raw tokens in `SharedPreferences`**: you still need **encryption backed by proper key protection**, such as Android Keystore + authenticated encryption in an app-private file. For existing products, design and test migrations carefully to avoid leaking tokens or mass-logging out users.

## 8. Kotlin: Android Keystore + AES-GCM + Protected File Example

Kotlin example for **Android API 23+**. Uses `AndroidKeyStore` for the AES key and `AtomicFile` to store the encrypted blob. This covers **one account and one refresh token item**; OAuth authentication, rotation concurrency, and user error handling must be implemented externally.

~~~kotlin
import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.File
import java.io.FileNotFoundException
import java.nio.ByteBuffer
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

object RefreshTokenVault {
    private const val ALIAS = "orders.refresh.aes.v1"
    private const val BLOB = "orders-refresh-v1.enc"
    private const val VERSION: Byte = 1
    private val AAD = "orders.refresh.v1".toByteArray(Charsets.UTF_8)

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore")
        store.load(null)

        (store.getKey(ALIAS, null) as? SecretKey)?.let {
            return it
        }

        val gen = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore"
        )
        val spec = KeyGenParameterSpec.Builder(
            ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or
                KeyProperties.PURPOSE_DECRYPT
        )
            .setKeySize(256)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(
                KeyProperties.ENCRYPTION_PADDING_NONE
            )
            .setRandomizedEncryptionRequired(true)
            .build()

        gen.init(spec)
        return gen.generateKey()
    }

    private fun file(context: Context) =
        AtomicFile(File(context.filesDir, BLOB))

    fun save(context: Context, token: ByteArray) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        cipher.updateAAD(AAD)

        val ciphertextWithTag = cipher.doFinal(token)
        val iv = cipher.iv  // Fresh IV generated by provider

        val blob = ByteBuffer.allocate(
            2 + iv.size + ciphertextWithTag.size
        )
            .put(VERSION)
            .put(iv.size.toByte())
            .put(iv)
            .put(ciphertextWithTag)
            .array()

        val atomic = file(context)
        val output = atomic.startWrite()
        try {
            output.write(blob)
            atomic.finishWrite(output)
        } catch (e: Exception) {
            atomic.failWrite(output)
            throw e
        }
    }

    fun load(context: Context): ByteArray? {
        val blob = try {
            file(context).openRead().use { it.readBytes() }
        } catch (e: FileNotFoundException) {
            return null
        }

        require(blob.size >= 2 + 12 + 16) {
            "Invalid encrypted token blob"
        }

        val input = ByteBuffer.wrap(blob)
        require(input.get() == VERSION) {
            "Unsupported storage version"
        }

        val ivLength = input.get().toInt() and 0xff
        require(ivLength == 12 && input.remaining() >= 16 + ivLength) {
            "Invalid GCM parameters"
        }

        val iv = ByteArray(ivLength).also { input.get(it) }
        val ciphertextWithTag = ByteArray(input.remaining())
            .also { input.get(it) }

        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(
            Cipher.DECRYPT_MODE,
            key(),
            GCMParameterSpec(128, iv)
        )
        cipher.updateAAD(AAD)
        return cipher.doFinal(ciphertextWithTag)
    }

    fun delete(context: Context) {
        file(context).delete()
    }
}
~~~

**Security significance of this example:**

- `ciphertextWithTag` contains ciphertext and the GCM authentication tag; modifying data, IV, or AAD causes decryption to fail.
- A 12-byte IV matches the GCM configuration used here. When blob formats change, use explicit versions and controlled migrations; never decode blobs by "format guessing."
- `AAD` binds ciphertext to the app's storage purpose. For multi-account apps, design reliable context/account binding to prevent ciphertext swapping across accounts.
- `AtomicFile` lowers the risk of partial writes on crash. However, **atomic file writes do not provide atomicity with refresh token rotation at the AS**: you still must coordinate refresh requests, commit new tokens, and handle failures.
- If the file is restored to another device lacking the Keystore key, decryption fails. **Never fall back to plaintext or a hardcoded key**; delete the unreadable blob, notify, and restart the authorization flow.
- This example omits **auth-gated keys** to illustrate background-compatible storage; for sensitive operations needing user presence, enforce dedicated key policies and test locked-device behavior.
- Devices/OS versions may have algorithm, key size, or StrongBox limits; handle exceptions without silently downgrading algorithms. Data in `ByteArray` can also be copied in runtime memory.
- Perform I/O and Keystore operations on an appropriate background dispatcher/thread without blocking the main/UI thread; Keystore or hardware calls can take noticeable time.

This snippet does not replace a full production security library/architecture: you still need blob size bounds on read, serialized writes, rollback protection, backup exclusions, safe error tracking, and target-device testing. **Never run or treat this snippet as proof that an app meets production security standards.**

## 9. Backup, Restore, Device Migration, and App Reinstall

Mobile secure storage commonly fails by **losing keys after restore** or **retaining tokens longer than intended after uninstall**.

### iOS

- `ThisDeviceOnly` classes do not migrate Keychain items to another device via restore; the client must **log in again** for fresh credentials.
- Non-`ThisDeviceOnly` classes behave differently on backup/migration. Allowing tokens to migrate must be a deliberate decision.
- Keychain items can survive some app uninstall/reinstall cycles. On first launch, never grab an old refresh token blindly and bind it to a different user; enforce account/session identifiers and clear first-run/cleanup policies.
- With passcode-gated classes, disabling the device passcode can delete items. The app should transition cleanly to a login-required state instead of crashing in a loop.

### Android

- Android Keystore keys are bound to the installation/device environment; **never assume a key exists after app data restores onto a new device**.
- If a backup restores `orders-refresh-v1.enc` without the key, decryption fails. **Exclude token/ciphertext blobs from backups and device transfers** per applicable Android version configuration.
- On modern Android, audit **`dataExtractionRules`**, **`fullBackupContent`**, backup/transfer configs, and MDM/device channels. Simply setting `allowBackup=false` without verifying behavior across OS versions/devices is insufficient.
- When a Keystore alias is missing, invalidated, or the blob is corrupt, handle cleanly: wipe untrusted local state, revoke the grant if a valid opportunity exists, and prompt the user to sign in again.
- Never store tokens in external/shared storage or directories synced by external tools by default.

**Correct behavior does not necessarily mean "always stay logged in automatically after switching phones."** For sensitive credentials, requiring a new authorization flow is usually safer than migrating refresh tokens issued to a different device.

## 10. Biometric Gating Does Not Mean Tokens Cannot Be Abused

Face ID, Touch ID, and Android `BiometricPrompt` can require device-user verification **before accessing a key or authorizing a sensitive action**.

| Requirement | Reasonable Implementation | Pitfalls |
|---|---|---|
| Confirm user before money transfer/data deletion | BiometricPrompt/`SecAccessControl` for sensitive key/operation; server re-verifies as needed | Treating "biometric success" as a reason to skip API authorization |
| Unlock refresh token only in foreground | Suitable Keychain class or Android auth-bound key per policy | Failing to account for fallback when biometrics are unavailable |
| Background sync | Use storage secure enough without prompting interactively every time | Requiring biometrics on every decrypt breaks background jobs or invites bypasses |
| Device lacks secure hardware or biometrics | Product policy may restrict capabilities or require reauthentication | Silently falling back to plaintext keys to "keep working" |
| Biometrics changed or passcode removed | Account for key invalidation per chosen policy | App crashes or loses tokens without safe session recovery |

**Biometrics are a local device access-control mechanism, not OAuth authorization.** The Resource Server must still validate the access token, issuer, audience, scope, timestamps, user, and object permissions. If an attacker controls the process after the user unlocks it, signing/decryption operations can still be abused within the permitted window.

## 11. Refresh Token Rotation, Crash Safety, and Multiple Accounts

Refresh tokens generally outlive access tokens. When the AS enforces **rotation**:

~~~text
State before refresh:
    Local secure storage = RT1

Client sends RT1 to AS:
    AS verifies grant/client, invalidates RT1
    AS returns AT2 and RT2

State after successful refresh:
    Local secure storage = RT2
    Memory = AT2

If client reuses RT1:
    AS may detect reuse/replay
    and act on the token family per policy
~~~

Thus, mobile storage must solve **three problems simultaneously**:

1. **Single-flight refresh:** prevent two concurrent requests from reading RT1, both exchanging it, and triggering false reuse. Use a mutex/actor/serialized queue inside the app; if the app uses multiple processes, stronger cross-process coordination is required.
2. **Safe commit of the new token:** consider refresh successful only after RT2 is safely persisted. Plan for when the AS returns RT2 and the app crashes before saving: do not loop retrying RT1 endlessly; send the user to reauthenticate or use an AS-supported recovery mechanism.
3. **Account isolation:** partition items/keys for accounts A and B by trusted identifiers. Logout/account switching must target the right entry and clear corresponding in-memory access tokens; never send A's RT in B's session.

**Races are hard to eliminate completely:** when the server already rotated yet the app loses connectivity before saving RT2, the client may lack the fresh credential. Never fix this by retaining RT1 forever or permitting unlimited replay; use an AS-supported recovery policy or re-login.

### Stale Tokens and Rollbacks

An app might restore from an older app snapshot/backup/cached state and accidentally pick up an already-rotated RT1. **Storage encryption does not prevent server-state rollback.** The AS must track family/sequence/rotation and reject reuse; the client handles `invalid_grant` by stopping refreshes and routing the user through a valid authorization flow rather than unconditionally wiping all app data.

## 12. Transitioning from Access Token to Refresh Token and Error Handling

A sensible credential-management workflow:

~~~mermaid
flowchart TD
    A["App starts"] --> B{"Readable refresh token present?"}
    B -->|"No"| L["Authorization Code + PKCE"]
    B -->|"Yes"| C["Keep refresh token in secure storage"]
    C --> D{"Access token still valid locally?"}
    D -->|"Yes"| E["Send API request"]
    D -->|"No or expiring soon"| F["Single-flight refresh at AS"]
    F --> G{"Refresh succeeded?"}
    G -->|"Yes"| H["Save new RT safely if rotated"]
    H --> E
    G -->|"No, invalid_grant/revoked"| I["Clear state, require re-login"]
    G -->|"Transient network error"| J["Bounded retry, never log token"]
    J --> F
    E --> K{"API returns 401 invalid_token?"}
    K -->|"Yes"| F
    K -->|"No"| M["Proceed per response/policy"]
~~~

The diagram emphasizes: **never refresh infinitely on API 401 responses**. Distinguish clock skew, genuine expiration, revoked bearer tokens, wrong audience, insufficient scope, and network failures. If a refresh succeeds yet the API still returns 401, the cause may be issuer/audience misconfiguration or policy; do not keep refreshing endlessly.

On mobile, **refresh tokens belong at the AS token endpoint**. Never send an RT in `Authorization: Bearer` when calling a Resource Server. ID tokens belong to the OIDC client, never as API access tokens; a token's `scope` does not automatically authorize access to every record in a tenant.

## 13. Sender-Constrained Tokens: DPoP, mTLS, and Device Keys

At-rest protection reduces copying from storage. Yet if an access token is extracted intact, a **bearer token** can still be replayed until it expires or is rejected.

**Sender-constrained access tokens** add cryptographic key-possession binding:

- **DPoP (RFC 9449):** client signs a proof per request (method, URI, timestamp, `jti`, `ath` for APIs); AS/RS verify the key bound to the token, commonly via `cnf.jkt`.
- **mTLS certificate-bound access tokens (RFC 8705):** Resource Server validates certificate/key binding per contract; mobile implementations must manage certificates and TLS layers carefully.
- **Non-exportable keys:** proof-of-possession keys can be generated inside iOS Secure Enclave/Keychain or Android Keystore where algorithms/APIs/profiles are supported. The server must still validate proofs, replay protection, and token bindings.

**Do not equate "non-exportable key" with "cannot be misused."** If an attacker controls the app or OS, they can invoke signing APIs using the key still residing on the device. DPoP also does not authenticate users or replace refresh rotation, scope, audience, and revocation.

Example DPoP request:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

The key proof adds an additional layer to storage; **both access tokens and proofs must still be handled safely**. Never log DPoP proofs or raw keys for "debugging."

## 14. HTTPS, Logging, Deep Links, and Data Outside the Vault

Tokens can leak **even after safe storage** via transport or observability paths.

| Leak Vector | Prevention |
|---|---|
| Plain HTTP or disabled server certificate checks | Enforce HTTPS, validate certificates/hostnames, configure networking securely |
| `Authorization` header logged in client/network interceptors | Redact all bearer tokens, refresh tokens, client assertions, and session cookies |
| Crash reporters/analytics auto-attaching requests or responses | Configure secret and PII scrubbing before sending to third-party SDKs |
| Copying tokens to clipboard/debug console | Never provide copy-token features; use safe token references for support |
| URL queries/deep links containing access/refresh tokens | Never put tokens in URLs; code flows use only authorization codes with validated redirects and PKCE |
| WebView/JavaScript bridge reading mobile credentials | Use the system browser for OAuth; never pass secrets into untrusted web content |
| Logging JWT payloads because "it's just Base64url" | JWS payloads can contain PII; never log decoded claims outside allowlisted fields |
| Debug HTTP proxies | Enable debug tools only under strict controls; never put production credentials in debug builds |
| Screenshots/UI overlays/notifications displaying tokens | Never render tokens in UI; hide sensitive content in notifications/app-switcher previews when needed |

**Never use certificate pinning as a sole defense** or replace standard TLS validation with an "accept all" callback. Pinning carries operational and key-rotation trade-offs; apply it per threat model with carefully designed backup pins.

### Servers Must Still Perform Full Access Token Validation

Even when a mobile app has solid Keychain/Keystore usage:

- **JWT access tokens:** the Resource Server checks signature, `iss`, `aud`, `exp`, token type, and permissions; `scope` is trusted only from a verified token.
- **Opaque access tokens:** the Resource Server introspects/queries trusted state and validates `active`, audience, scope, and ACLs.
- **Revocation:** APIs need architectural revocation awareness (introspection, denylists, grant state, or short TTLs); deleting a local token does not invalidate external copies.

Secure storage is one layer of **defense in depth**, not a replacement for API-side authorization checks.

## 15. Logout, Lost Devices, and Suspected Token Compromise

When a user logs out or a device is lost/compromised, separate **local cleanup** from **server-side revocation**.

~~~text
Valid app logout:
    1. Stop active requests/refreshes if possible.
    2. Target the exact active account and grant.
    3. Send revocation request for refresh token/grant when AS supports it.
    4. Delete local secure storage and memory tokens.
    5. Clear sensitive app session/caches and switch to signed-out state.
    6. Monitor revocation errors per policy instead of claiming
       every API token was immediately invalidated.

Lost or suspected compromised device:
    1. User/admin uses a trusted management channel to revoke sessions/grants.
    2. AS blocks unauthorized refreshes or token issuance.
    3. APIs enforce rejection of unexpired access tokens if needed.
    4. Audit token references and accessed data scope.
    5. Re-issue credentials only after securing the device/account.
~~~

Example RFC 7009 revocation request (a public client per AS policy may send an appropriate request, e.g. with `client_id` and applicable auth/binding conditions, with no hardcoded client secret):

~~~http
POST /revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

token=<REFRESH_TOKEN>&token_type_hint=refresh_token&client_id=orders-mobile
~~~

**An HTTP 200 response does not guarantee already-issued JWT access tokens are blocked instantaneously across all APIs.** The AS can stop issuing new tokens, yet a Resource Server validating JWTs locally may continue accepting tokens until `exp` without revocation state. Applications must understand the system's revocation/propagation SLA.

For multi-device apps, logout may revoke only the **current device's grant/session** or all devices depending on product policy. Never wipe other devices' tokens implicitly without explicit requirements; conversely, on device loss, provide administrative revocation targeting that specific device/grant record.

## 16. Case Study: Order App with Long-Lived Sign-In

Suppose `orders-mobile` uses OAuth Authorization Code + PKCE and receives:

- **Access token AT1:** signed JWT, `aud=https://orders-api.example.test`, `scope=orders:read`, 10-minute lifetime.
- **Refresh token RT1:** opaque, AS enforces rotation per policy, valid only at the token endpoint.
- **ID token I1:** OIDC token for client user verification at login, never sent to Orders API.

On iPhone, the app saves RT1 in **Keychain `WhenUnlockedThisDeviceOnly`**; on Android, the app saves **AES-GCM ciphertext** in app-private storage with the key in Android Keystore. AT1 stays only in memory when sufficient.

### Timeline

| Time | Event | Handling |
|---|---|---|
| 09:00 | User logs in via system browser + PKCE | AS issues AT1/RT1 per grant |
| 09:01 | App stores RT1 securely and calls Orders API with AT1 | API still verifies signature/audience/scope/ACL |
| 09:08 | AT1 nears expiration, app needs a fresh token | Single-flight refresh using RT1 |
| 09:08:01 | AS returns AT2 and RT2, invalidates RT1 | App commits RT2 to secure storage; never reuses RT1 |
| 09:09 | App killed/restarted | In-memory access token lost; RT2 readable when OS allows |
| 09:10 | Android device restored to new phone; encrypted RT2 file exists without Keystore key | Decryption fails; no plaintext fallback, prompts re-login |
| 09:11 | User taps logout | Deletes local RT2 and requests AS revocation per policy |
| 09:12 | Copy of AT2 suspected leaked before logout | API may need denylist/introspection/TTL to block; local deletion is insufficient |

### Four Architectural Decisions

1. **Never store raw tokens in `SharedPreferences`/`UserDefaults`** merely to avoid writing a secure storage layer.
2. **Never treat Keychain/Keystore as an eternally valid login session**: refresh tokens can be revoked, users can lose roles, or grants can be removed.
3. **Never run uncontrolled parallel refreshes** because rotation turns two legitimate requests into a reuse event.
4. **Never treat post-migration unreadable keys as a bug to fix by "disabling encryption"**; requiring re-login is the safer behavior.

## 17. Mobile Secure Storage Testing Matrix

| Test | How to Verify on Staging/Test Device | Expected Result |
|---|---|---|
| **T1 — Data at rest** | Inspect app-private files/preferences/databases | No plaintext raw access/refresh tokens |
| **T2 — Keychain accessibility** | Lock/unlock and reboot iOS; read item | Matches selected class; no insecure fallback |
| **T3 — iOS backup/migration** | Restore to another device with `ThisDeviceOnly` | Item does not migrate; app prompts valid login |
| **T4 — iOS uninstall/reinstall** | Uninstall and reinstall app on target OS | Does not reuse old tokens for another user/tenant; policy-compliant cleanup |
| **T5 — Android backup/restore** | Restore app-private ciphertext without key | Decryption fails safely; never saves plaintext |
| **T6 — Android key invalidation** | Simulate missing/invalidated Keystore alias | No crash loop; wipes corrupted state and reauthenticates |
| **T7 — AES-GCM tampering** | Flip a byte in IV/ciphertext/tag or AAD in test blob | Decryption fails; rejects tampered data |
| **T8 — Refresh rotation** | RT1 -> RT2 and restart app right after commit | Uses RT2; RT1 is never resent |
| **T9 — Concurrent refresh** | Trigger multiple requests hitting 401/expiry simultaneously | Single-flight, no false reuse or loop |
| **T10 — Crash between response and save** | Simulate crash before RT2 commit | Safe recovery or re-login; no infinite replay |
| **T11 — Multi-account** | Switch between accounts A/B | Tokens never cross over; logout wipes only targeted entry |
| **T12 — Background locked device** | Run job while device is locked | Matches accessibility/auth policy; never drops protection |
| **T13 — Biometrics changed** | Change biometrics/passcode on test device | Key/item invalidation handled cleanly |
| **T14 — Logging/analytics** | Use synthetic canary token values in test environment | Absent from unauthorized logs/crash/analytics/network traces |
| **T15 — Deep link interception** | Attempt callback with wrong state/code/redirect | Rejected; exchanges code only after PKCE/state validation |
| **T16 — Lost device** | Revoke grant/refresh at AS, test with synthetic tokens | AS rejects refresh; RS meets revocation SLA |
| **T17 — DPoP proof** | Send bound token without key/proof | API rejects per profile |
| **T18 — Root/jailbreak analysis** | Analyze on authorized test device | Document protection boundaries; never claim crypto defeats all runtime hooks |

**Never use real production tokens for extraction tests, canary logging, or instrumentation on test devices.** Use synthetic/staging credentials and test only in authorized environments.

## 18. Pre-Release Implementation Checklist

1. **Classify credentials:** access, refresh, ID token, code verifier, DPoP key, and session; never store all under one generic policy.
2. **Standards-compliant native OAuth:** Authorization Code + PKCE S256, system browser, validated callback/`state`, no hardcoded client secret.
3. **Minimize data at rest:** short-lived access tokens in memory if sufficient; persist only what is truly needed.
4. **iOS Keychain:** use `SecItem*`, pick `kSecAttrAccessible` per foreground/background needs, evaluate `ThisDeviceOnly` and Keychain Access Groups.
5. **Android Keystore:** create non-exportable keys, use authenticated encryption like AES-GCM, keep ciphertext in app-private storage, never plaintext preferences.
6. **Avoid deprecated patterns for new code:** check `EncryptedSharedPreferences` status and migrations; protect data regardless of storage API.
7. **Backup/restore:** define device migration behavior, exclude blobs if keys do not follow, handle key loss/restore via re-login.
8. **Key lifecycle:** handle rotation/invalidation, passcode/biometric changes, and missing hardware-backed/StrongBox capabilities.
9. **Refresh rotation:** serialize requests, commit new tokens safely, handle crashes/network failures/`invalid_grant`, and prevent rollback.
10. **Multi-account:** key storage entries to authenticated account/tenant identifiers; never use A's token in B's session.
11. **Biometrics in the right role:** gate sensitive operations when needed; never equate prompts with server permissions or force background tasks to bypass security.
12. **Protection in use:** TLS, zero token logging, no URL/clipboard/debug leaks, never inject credentials into WebViews/JavaScript bridges.
13. **Sender constraints where suitable:** protect DPoP/mTLS keys and validate proofs at the API, not merely storing keys safely.
14. **Server validation:** API verifies issuer, audience, timestamps, token purpose, scope, and object/tenant policy; Keychain/Keystore do not replace this.
15. **Logout and lost devices:** clear locally, revoke grant/refresh token at AS per policy, block unexpired access tokens if required, never confuse logout with instant revocation.
16. **Test on real devices:** lock/reboot, background, backup/restore, uninstall, device migration, root/jailbreak threat, races, and crashes.
17. **Protect audits:** log only token/grant references and reason codes; never store bearer tokens, refresh tokens, client secrets, or private keys.
18. **Document the threat model:** state assumptions about malware, OS compromise, hardware-backed support, and residual risks.

**Conclusion:** Mobile secure storage is more than picking Keychain or Keystore. A reliable design must **classify tokens**, minimize persisted credentials, **protect keys and data at rest**, handle **backup/restore, biometrics, background work, and refresh rotation**, and enforce **AS/Resource Server revocation** upon device loss or leaks. **Keychain/Android Keystore substantially lowers storage-layer leakage risk, yet every access token must still be verified by the AS/API and constrained by scope, audience, lifetime, and grant status.**

### Standards and Platform Documentation

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): system browser/external user agents and native client redirects.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization code exchange.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh rotation, OAuth protection, and token replay.
- [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token revocation and state verification.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens with key proofs.
- [Apple — Restricting Keychain Item Accessibility](https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility): `kSecAttrAccessible` classes, device-only, and background access.
- [Apple — Keychain item attributes](https://developer.apple.com/documentation/security/item-attribute-keys-and-values): Keychain Security attributes.
- [Android Developers — Android Keystore System](https://developer.android.com/privacy-and-security/keystore): key management and hardware-backed/StrongBox.
- [Android Developers — KeyGenParameterSpec](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec): usage restrictions and Android encryption config.
- [Android Developers — EncryptedSharedPreferences API](https://developer.android.com/reference/androidx/security/crypto/EncryptedSharedPreferences): deprecation status and backup notes.
- [OWASP MASTG — Android Data Storage](https://mas.owasp.org/MASTG/0x05d-Testing-Data-Storage/): protecting sensitive data stored on devices.
- [OWASP MASVS — Mobile Application Security](https://mas.owasp.org/MASVS/): mobile security design and testing criteria.
