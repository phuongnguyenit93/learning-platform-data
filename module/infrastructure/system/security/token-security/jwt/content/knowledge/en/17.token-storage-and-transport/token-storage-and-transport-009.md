# Mobile Applications, Desktop Applications, and OS Secure Storage

## 1. Why Do Native Applications Need a Dedicated Token Storage Strategy?

Mobile and desktop applications typically maintain login state across multiple launches. To preserve a session, an application may need to store a refresh token or equivalent credential. If tokens are stored in plaintext inside configuration files, databases, preferences, or shared data directories, anyone able to read the device or its backups can extract the token and use it as a bearer credential.

**A bearer token is a transferable secret:** anyone who obtains a valid token can use it within its granted permissions, unless the protocol binds the token to the sender. Therefore, token storage must minimize the ability to read, copy, and reuse tokens.

A sound strategy typically combines:

- Store only the tokens needed to maintain the session; prefer keeping short-lived access tokens in memory.
- Store refresh tokens or long-lived credentials in an OS-managed secret store.
- If a token must be stored in a file or database, encrypt it using a key protected by the OS keystore/secret store.
- Restrict which applications, OS users, and processes are permitted access.
- Implement expiration, rotation, revocation, and token deletion on logout or upon risk detection.
- Protect backups, logs, crash reports, memory, and token transport flows as well.

This lesson belongs to the **Storage and Transport** chapter of the **Security - JSON Web Token (JWT)** module (`SECURITY_TOKEN_SECURITY_JWT`). The content applies to native applications across operating systems; examples of storage facilities represent platform options and are independent of any specific programming language or framework.

## 2. Classify Tokens Before Deciding Where to Store Them

Not every token needs long-term storage.

| Data Type | Typically Appropriate Storage | Reason |
| --- | --- | --- |
| Short-lived access token | Process memory; persist only with an explicit requirement | Minimizes how long the token resides on the device |
| Refresh token | OS secure storage or data encrypted with an OS-protected key | Can mint new access tokens and thus typically carries high value |
| ID token | Process after verification; store only if genuinely required by the app | Contains identity claims and may expose personal data |
| Private key for DPoP or client authentication | OS keystore/hardware-backed key store | Private keys can be kept non-exportable when hardware supports it |
| Client secret | Do not embed in public native applications | Can be extracted from the installer package or runtime environment |

### 2.1. Prefer In-Memory Access Tokens

If the application can obtain fresh access tokens using a refresh token, keep the access token in memory and persist only the refresh token in secure storage. When the application closes or the process is terminated, the access token disappears with the process.

This does not eliminate all threats: malware can read memory while the app runs, debuggers or compromised devices can extract data, and the OS may generate crash dumps. Nonetheless, reducing persistent storage duration shrinks the theft window.

### 2.2. Protect Refresh Tokens More Strictly

Refresh tokens generally live longer than access tokens and can generate multiple new access tokens. If a refresh token is stolen, an attacker can sustain access longer.

Measures to consider:

- Store refresh tokens in the operating system's secret store.
- Use refresh token rotation if supported by the authorization server.
- Detect reuse of superseded refresh tokens and revoke the token family/session per policy.
- Bind refresh tokens to the client or device key when the protocol supports sender-constrained tokens.
- Enforce absolute lifetimes and inactivity timeouts.
- Delete local tokens and revoke server-side on logout or if device loss is detected.

Do not assume every refresh token is a JWT. Many systems use opaque refresh tokens; protection requirements at rest remain similar.

## 3. Operating System Secure Storage Facilities

Modern operating systems provide mechanisms for storing secrets, credentials, or cryptographic keys. These mechanisms can enforce access controls by user, app, entitlement, login state, or local user authentication.

| Platform | Commonly Used Mechanisms | Primary Role |
| --- | --- | --- |
| iOS / iPadOS | Keychain Services; Secure Enclave for certain private keys | Stores secrets/credentials and controls access; keeps private keys non-exportable where hardware supports |
| Android | Android Keystore; StrongBox on compatible devices | Generates and uses keys inside a protected boundary; apps can encrypt tokens before saving private files |
| macOS | Keychain Services; Secure Enclave on supported hardware | Stores credentials and keys per account/access context |
| Windows | DPAPI, Credential Manager, CNG/TPM depending on case | Protects data or stores credentials per user/machine; manages keys via suitable providers |
| Linux desktop | Secret Service API (e.g., GNOME Keyring), KWallet; TPM depending on system | Stores secrets in a keyring unlocked with the desktop session; hardware may protect keys |
| Headless/server Linux environments | Deployment environment's secret manager, TPM, or secrets service | Must clearly define unlocking, access permissions, and secret lifecycle |

No single unified API is implemented identically across all platforms. Cross-platform applications often need an abstraction layer, yet that layer must preserve each OS's security properties and handle cases where the secure store is unavailable.

## 4. iOS and iPadOS: Keychain and Secure Enclave

### 4.1. Keychain for Storing Credentials

**Keychain Services** provides storage for passwords, tokens, keys, and other secrets. Applications can store refresh tokens directly as Keychain items instead of writing to preferences or regular files.

When designing a Keychain item, configure:

- **Access group:** which app or app group is permitted to access the item.
- **Accessibility class:** whether the item is available while the device is unlocked, only after the first unlock since boot, or under another suitable condition.
- **Access control:** whether user authentication, Face ID/Touch ID, or passcode is required for reads.
- **Synchronizable behavior:** whether the item syncs across the account ecosystem or stays device-local, per requirements and data policy.

Select the accessibility class based on actual usage. For instance, a refresh token used only while the app is active can be protected to allow access only when the device is unlocked. Background tasks needing to read tokens while locked may require another option, yet impact upon device loss must be carefully assessed.

### 4.2. Secure Enclave Is Not a Store for Every Token Type

Secure Enclave is a hardware-isolated region protecting certain operations and private keys on supported devices. It is suited to holding non-exportable private keys, such as DPoP signing keys or client authentication keys.

Do not treat Secure Enclave as a direct store for arbitrary refresh token strings. A common pattern is:

1. Generate an encryption key in Keychain/secure hardware per platform capabilities.
2. Use that key to encrypt token data before writing to private storage.
3. Store ciphertext in the app container.
4. When needed, ask the OS to perform decryption under the app's permissions.

If Keychain can store the token directly with suitable access controls, that approach is usually simpler. Add file-level encryption only when specific requirements exist and key lifecycles are well understood.

### 4.3. Biometric Protection and User Experience

Requiring Face ID/Touch ID on every access increases protection when users open the app, yet also impacts background refreshes, notifications, and automated tasks.

Decide explicitly:

- Must the token be readable while the app runs in the background?
- Is re-prompting the user for authentication after an interval acceptable?
- If biometric enrollment changes or the user deletes biometrics, does the item remain accessible?
- If the device lacks biometrics, does fallback allow passcode or deny access?
- Does logout delete the item and associated keys?

Do not enable biometric gating by default for every token without examining usage flows. Nor should you weaken protection merely to make background tasks convenient if the token holds high privileges.

## 5. Android: Keystore and StrongBox

### 5.1. Android Keystore Protects Keys

Android Keystore allows applications to generate and use cryptographic keys whose key material may never leave the protected environment. On supported devices, keys can be backed by a TEE or StrongBox.

Important point: **Keystore primarily manages keys, not arbitrary refresh token strings like a database.** A common implementation pattern:

1. Generate an AES key in Android Keystore.
2. Use that key to encrypt the refresh token.
3. Store the ciphertext and IV/nonce in app-private storage.
4. When a refresh is needed, retrieve ciphertext and request Keystore to decrypt.
5. Keep plaintext in memory only for the duration required.

Use authenticated encryption such as AES-GCM with proper nonce rules. Never invent custom encryption or reuse nonces with the same key.

### 5.2. StrongBox and Hardware Backing

StrongBox Keymaster is a hardware-backed key protection implementation on compatible devices. Not every Android device has StrongBox, and support depends on hardware/system versions.

Applications should:

- Check support before requesting StrongBox.
- Define an explicit fallback policy when unsupported.
- Never assume all keys are hardware-backed.
- Verify key status and attributes when high assurance is required.
- Handle errors when keys become unusable after restore, reinstall, or device state changes.

If policy mandates hardware-backed keys, never silently fall back to software-backed keys while reporting the system meets the same protection level.

### 5.3. App-Private Storage Still Needs Protection

App-private directories reduce access by other apps, yet do not turn tokens in files into completely safe secrets. Data can surface in backups, rooted devices, debug builds, logs, or app-created copies.

If using files/databases for ciphertext:

- Place files in app-private storage.
- Exclude sensitive data from backups unless a secure recovery design exists.
- Never store encryption keys alongside ciphertext files.
- Protect keys in Keystore and constrain key usage operations.
- Handle lost or inaccessible keys by prompting re-login.

## 6. macOS: Keychain and Hardware Key Protection

macOS provides Keychain to store passwords, tokens, certificates, and keys. Desktop applications can store refresh tokens in Keychain items or use keychain-protected keys to encrypt local data.

Control points:

- Item access permissions and which applications may request the secret.
- User-scoped keychain boundaries and keychain lock states.
- Access authorization prompts when the application or its code signature changes.
- Update, uninstall, and credential deletion workflows.
- Keychain synchronization if enabled and aligned with policy.

On supported hardware, Secure Enclave can hold non-exportable private keys. As on iOS, this provides key protection for cryptographic operations; tokens themselves are typically stored in Keychain or encrypted using protected keys.

Avoid creating overly permissive keychain items shared across multiple apps without an explicit credential-sharing justification.

## 7. Windows: DPAPI, Credential Manager, and TPM

### 7.1. DPAPI

Windows Data Protection API (DPAPI) protects sensitive data using keys tied to a user account or machine scope depending on how it is invoked. Applications can use DPAPI to encrypt a blob containing a refresh token before writing to a private file.

Notes:

- Choose user scope versus machine scope according to the user and service model.
- User scope typically fits desktop apps running under a specific user account.
- Machine scope may allow multiple accounts/processes on the same machine to decrypt if suitably privileged; avoid when per-user isolation is needed.
- Protect ciphertext files with ACLs and store in appropriate profile or data directories.
- Understand implications of roaming profiles, backups, restores, and migrating data to another machine.

DPAPI does not protect an application from malware running under the same account that can invoke decryption APIs in that context. While the user session is unlocked, processes with matching privileges can access protected data.

### 7.2. Credential Manager

Windows Credential Manager provides per-user credential storage. It can be suitable for storing authentication details or secrets an application must retrieve later.

Distinguish a credential store from a complete JWT session management system. The application must still manage issuer, audience, expiration, refresh rotation, logout, and server-side token revocation.

### 7.3. TPM and Windows Hello

A TPM can protect cryptographic keys and support non-exportable key operations. Windows Hello provides user authentication experiences and can bind to hardware-protected keys per configuration.

Do not treat a TPM as a general-purpose token store. A common design uses a TPM-protected key to wrap a token encryption key; ciphertext is stored in the user's profile. Design fallback and recovery if the TPM is reset, hardware changes, or keys become inaccessible.

## 8. Linux Desktop: Secret Service, Keyrings, and TPM

Linux desktops vary widely in environments and secret management. The **Secret Service API** is a standard interface for apps to access secret stores; GNOME Keyring and certain other environments provide implementations. KWallet is another option in the KDE ecosystem.

Points to evaluate:

- Is the keyring unlocked automatically at login or does it prompt separately?
- Can the application access secrets via D-Bus in the current session?
- Does the desktop environment implement Secret Service?
- How does secret storage behave when running headless or under a service account?
- Does the keyring lock on logout or desktop lock?
- Are secrets synced or backed up in any way?

Do not assume every Linux distribution shares the same keyring or always has an active desktop session. For headless applications, use an environment-appropriate secret manager, strict file permissions, and/or TPM by design. Never fall back to plaintext files simply because Secret Service is unavailable.

## 9. Designing Token Storage with Envelope Encryption

If an application must store tokens in files or databases, envelope encryption can be used:

```mermaid
flowchart TD
    A[Refresh token] --> B[Encrypt with DEK]
    K[Random DEK] --> B
    K --> W[Protect DEK with OS-protected key]
    B --> C[Token ciphertext]
    W --> D[Encrypted DEK]
    C --> S[App-private storage]
    D --> S
    S --> R[Read when needed]
    R --> U[OS keystore unwraps DEK]
    U --> V[DEK decrypts token]
    V --> P[Refresh token in memory]
```

Components:

- **DEK (Data Encryption Key):** random data key used to encrypt the token.
- **OS-protected key/KEK:** key or mechanism protected by the OS, used to wrap the DEK.
- **Ciphertext:** encrypted token, storable in a file or database.
- **Metadata:** IV/nonce, tag, version, and algorithm details needed for decryption.

Implementation principles:

1. Use standard cryptographic libraries and AEAD such as AES-GCM.
2. Generate DEKs and nonces with a CSPRNG.
3. Never reuse a nonce with the same AES-GCM key.
4. Use AAD to bind ciphertext to metadata such as account ID, token purpose, or record version when appropriate.
5. Wrap the DEK with an OS-protected key; never store plaintext DEKs next to ciphertext.
6. Store algorithm version metadata to support future migration.
7. Decrypt into memory only when refresh is genuinely needed.
8. When tokens are rotated or revoked, delete ciphertext and related metadata per policy.

Envelope encryption adds complexity. If the OS secure store can directly store refresh tokens with proper access controls, prefer that simpler approach. Use file/database encryption only when size, querying, backup, or storage architecture creates specific needs.

## 10. Per-User and Per-Process Isolation on Desktop

Desktop apps frequently run on multi-user operating systems. One machine may have multiple accounts, app profiles, or background processes.

Avoid:

- Storing one shared refresh token in a common directory for all accounts.
- Placing tokens in configuration files readable by all users.
- Running background processes with excessive privileges capable of reading multiple users' credentials.
- Sharing keychain items or secret store entries across apps outside the same trust boundary.
- Leaving logs or crash dumps containing tokens in folders accessible to other users.

Recommended:

- Store credentials per user profile or in the user's secret store.
- Apply ACLs and least-privilege file permissions.
- Isolate data by account/tenant and environment.
- If a background service is used, define which account it runs under and why it needs decryption privileges.
- Avoid machine-wide secrets when only a single user needs access.
- Clear credentials for the exact profile when a user logs out or removes an account.

A process running under the same user can typically leverage that user's permissions. Thus, OS secure storage primarily isolates across apps/users and protects data when devices are locked or files are copied; it does not create a perfect barrier against malware that has compromised the logged-in account.

## 11. Backup, Restore, Reinstall, and Device Migration

Backups are a frequent leakage vector because data can be copied off the device without user awareness.

### 11.1. What to Evaluate

- Are tokens included in automatic OS backups?
- Is ciphertext backed up without transferring the decryption key?
- Do Keychain items sync via cloud accounts?
- Can hardware-backed keys be restored onto a new device?
- After reinstall, can the app still access old credentials?
- When users change passwords, reset the TPM, delete biometrics, or wipe/restore devices, how is previously encrypted data handled?

No universal backup rule fits every OS or item type. Verify platform-specific policies and app configurations.

### 11.2. Do Not Back Up Tokens by Default

Unless session continuity across restores is required, the safer default is excluding tokens and token ciphertexts from backups. After reinstalling or switching devices, users re-authenticate to obtain fresh credentials.

If business requirements demand session restore, design explicitly:

- Keys can be recovered securely or tokens re-issued via an authentication workflow.
- Tokens bound to an old device are not copied to a new device as unbound bearer credentials.
- Backups are encrypted and access-controlled.
- Old device sessions can be revoked when activating a new device.
- Unrecoverable keys are handled cleanly: wipe unusable ciphertext and prompt re-login.

### 11.3. Reinstalls and Key Loss

If a token is encrypted with a non-exportable key in the OS keystore, uninstalling the app or changing devices can render the key inaccessible. Old ciphertext can then no longer be decrypted. This may be desirable when binding credentials to an installation/device.

Never attempt recovery by backing up plaintext keys in a backup file. Treat key loss as a normal re-authentication flow.

## 12. Protecting Tokens in Memory, Logs, and UI

Secure storage protects data at rest, yet tokens must enter memory when the application uses them.

Controls required:

- Keep access tokens and refresh tokens in memory only as long as needed.
- Never copy tokens to the clipboard or notifications.
- Never put tokens in URLs, query strings, or deep links.
- Never write tokens to logs, analytics, telemetry, crash reports, or exception messages.
- Never include tokens in screenshots, debug UIs, or OS notifications.
- Clear references and buffers when feasible after completing operations; recognize that managed runtimes or OSes may retain memory copies beyond full app control.
- Disable sensitive debug logging in release builds.
- Restrict memory dumps and debugging permissions on production devices.
- Use TLS/HTTPS with proper certificate verification when transmitting tokens to authorization/resource servers.

Physically erasing every copy of a token string from RAM cannot be guaranteed by a single operation across all languages/runtimes. Design to minimize residency duration, copy count, and memory access privileges.

## 13. Native App Login Flows and PKCE

Native applications are public clients: users can download the installer and inspect app code. Therefore, never embed a static client secret in an app and treat it as confidential.

With OAuth 2.0, native apps should typically:

1. Initiate authorization requests via an external user-agent (typically the system browser).
2. Use the Authorization Code Flow with PKCE.
3. Validate redirect URIs and `state` strictly per protocol.
4. Exchange authorization codes for tokens over TLS.
5. Store refresh tokens in OS secure storage.
6. Hold short-lived access tokens in memory.
7. Use refresh rotation or sender-constrained tokens if supported by the authorization server.

PKCE protects the authorization code during the grant flow; it does not automatically encrypt tokens stored on the device. OS secure storage is still required to protect refresh tokens.

For apps needing device-bound tokens, consider DPoP or equivalent sender-constraining if both server and client support it. Proof-signing private keys should reside in the OS keystore/hardware-backed key store; never store exportable private keys alongside tokens.

## 14. Logout, Revocation, and Lost Device Handling

Logout must be handled on both the device and the server.

A typical workflow may include:

1. Call the authorization server's revocation or logout endpoint if supported by the protocol.
2. Revoke the refresh token or token family per policy.
3. Clear access tokens from memory.
4. Delete refresh tokens, encrypted token blobs, and metadata from the OS secure store/app storage.
5. Delete session-specific encryption keys if envelope encryption is used and the key is no longer needed.
6. Clear sensitive session-related caches.
7. Record logout state without logging tokens.

If a device is lost:

- Revoke refresh tokens/sessions server-side as quickly as possible.
- Disable or revoke device keys if sender-constrained credentials are used.
- Require re-authentication on the new device.
- Consider remote wipe per device management policy; never rely on remote wipe as the sole safeguard.
- Audit for anomalous usage and handle still-valid access tokens within system capabilities.

Deleting local tokens does not guarantee previously issued access tokens are invalidated immediately. If an access token is a self-contained JWT and the resource server checks only signatures and `exp`, the token may remain accepted until expiry unless introspection, denylists, session versions, or sender constraints exist.

## 15. Common Storage Options and Risk Levels

| Storage Approach | Assessment | Recommendation |
| --- | --- | --- |
| Plaintext refresh token in file/preferences | High risk if file or backup is read | Avoid |
| Plaintext token in local database | High risk if database is copied | Avoid |
| Unencrypted token in app-private storage | Limits access from other apps, still exposed if device/root/account is compromised | Do not use for long-lived credentials |
| Token in OS secure storage | Often the preferred choice for small secrets | Apply appropriate access controls and scope |
| Ciphertext in app storage, key in OS keystore | Suitable when file/database storage or custom backup policies are needed | Use AEAD, separate keys, and manage lifecycle |
| Short-term in-memory token | Minimizes persistent storage | Suitable for short-lived access tokens |
| Token in logs, URLs, or clipboard | Easily copied to many locations | Prohibit by policy |

## 16. Pseudocode for Managing Tokens in Native Applications

The snippet below illustrates abstract operations. Function names do not represent APIs of any specific OS or library.

```text
// SUCCESSFUL LOGIN
tokens = oauth.exchangeAuthorizationCodeWithPKCE(
    code = authorizationCode,
    verifier = pkceVerifier
)

// Access token stays in memory only.
sessionMemory.setAccessToken(tokens.accessToken)

// Refresh token stored via OS secure storage.
osSecureStore.put(
    key = "refresh-token:account-42",
    value = tokens.refreshToken,
    accessPolicy = "current-app-and-user"
)

// WHEN ACCESS TOKEN EXPIRES
refreshToken = osSecureStore.get("refresh-token:account-42")

newTokens = oauth.refresh(
    refreshToken = refreshToken
)

// If the server uses refresh token rotation, persist the new token
// before discarding the old one from app state.
osSecureStore.put(
    key = "refresh-token:account-42",
    value = newTokens.refreshToken,
    accessPolicy = "current-app-and-user"
)

sessionMemory.setAccessToken(newTokens.accessToken)

// LOGOUT
oauth.revokeIfSupported(refreshToken)
sessionMemory.clearAccessToken()
osSecureStore.delete("refresh-token:account-42")
clearSensitiveSessionCache()
```

Pseudocode must be adapted to the actual protocol. If refresh token rotation is enabled, network error handling and token updates must avoid reusing stale invalidated tokens. Never log old or new tokens during retry handling.

## 17. Mobile and Desktop Token Protection Checklist

- [ ] Classified access tokens, refresh tokens, ID tokens, and private keys.
- [ ] Short-lived access tokens kept in memory only unless persistence is strictly needed.
- [ ] Refresh tokens stored in OS secure storage or ciphertext encrypted with an OS-protected key.
- [ ] No plaintext tokens stored in preferences, config files, databases, or shared folders.
- [ ] Appropriate user/app/access-group scope and secret read permissions selected.
- [ ] Evaluated hardware-backed keys, Secure Enclave, StrongBox, or TPM when supported by platform and required by policy.
- [ ] Did not confuse keystores managing keys with direct storage for arbitrary token strings.
- [ ] Handled cases where the OS secure store is locked, unavailable, or keys are lost.
- [ ] Defined whether tokens/ciphertexts are backed up, synced, or restored.
- [ ] Encryption keys and ciphertexts are not stored together with equivalent access permissions.
- [ ] Desktop credentials isolated per user profile; avoid machine-wide secrets unless required.
- [ ] Tokens excluded from logs, telemetry, crash dumps, URLs, clipboards, and notifications.
- [ ] TLS/HTTPS used when transmitting tokens, with native app redirect flows secured.
- [ ] Authorization Code Flow with PKCE used for OAuth native apps; no static client secrets embedded.
- [ ] Refresh token rotation or sender-constrained tokens enabled if supported by the server.
- [ ] Logout deletes local tokens and calls server-side revocation where available.
- [ ] Procedures exist to revoke sessions/keys if a device is lost or compromised.
- [ ] After decryption, plaintext and keys stay in memory only as long as necessary.

**Conclusion:** Mobile and desktop applications should prioritize OS-managed secret stores for refresh tokens and keys while keeping short-lived access tokens in memory whenever possible. iOS Keychain, Android Keystore, macOS Keychain, Windows DPAPI/Credential Manager, and Linux Secret Service provide distinct mechanisms; understand each platform's protection scope, backup behavior, and limitations. Secure storage reduces data-at-rest theft risk, yet does not protect an app from malware that has compromised an unlocked running process. Token protection must combine access controls, PKCE, rotation, server-side revocation, backup controls, and post-decryption protection.

### Standards and Platform References

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain_services)
- [Apple — Secure Enclave](https://developer.apple.com/documentation/security/certificate_key_and_trust_services/keys/protecting_keys_with_the_secure_enclave)
- [Android — Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [Microsoft — Data Protection API (DPAPI)](https://learn.microsoft.com/windows/win32/secauthn/data-protection)
- [freedesktop.org — Secret Service API](https://specifications.freedesktop.org/secret-service/latest/)
