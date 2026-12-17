# Storing Credentials in Operating System Secure Storage

Mobile applications often need to retain credentials across app launches so users do not have to sign in repeatedly. In OAuth 2.0 and OpenID Connect (OIDC), the most important credential to protect is the refresh token; access tokens are usually short-lived and can be kept in memory while the app is running. Storing tokens in ordinary files, databases, or preferences allows backups, lost devices, malware, or logging bugs to expose credentials and let others call APIs on the user's behalf.

Mobile operating systems provide secure storage to protect secrets and cryptographic keys. On iOS, Keychain stores sensitive data such as refresh tokens. On Android, Android Keystore protects cryptographic keys; apps typically encrypt tokens and store the ciphertext in app-private storage. A proper design uses the right store, restricts access, handles backups/migrations intentionally, and deletes or revokes credentials on logout or device loss.

## 1. Identify Which Credentials Need to Be Stored

Not every token needs persistent storage. Classify them by purpose and lifetime:

| Credential/data | Usually appropriate handling | Reason |
|---|---|---|
| Access token | Keep in memory when possible; persist only if offline requirements or task recovery genuinely require it. | Usually short-lived; can be re-acquired using a refresh token. |
| Refresh token | Store in operating system secure storage. | May be long-lived and is used to obtain new access tokens. |
| ID token | Store only if the app has a specific need; avoid using it in place of an access token. | Used by the client to confirm the auth session and identity claims, not as an API-calling credential. |
| Client secret | Do not embed in mobile apps distributed to users. | Native apps are public clients and cannot keep shared secrets confidential. |
| Device private key | Generate and keep in Keystore/Secure Enclave when proof of possession or encryption is needed. | Keys can be non-exportable, reducing duplication risk. |
| User display info | Store minimal, non-sensitive, or reloadable data only. | No need to keep full tokens just to display a name or account. |

A stolen refresh token can let an attacker obtain new access tokens over a long period. Therefore, protect refresh tokens more strictly than ordinary access tokens. If the Authorization Server supports refresh token rotation and reuse detection, the app must replace the old token with the new one properly and handle concurrent refreshes.

## 2. What Does Operating System Secure Storage Provide?

OS secure storage helps restrict reading secrets and protects cryptographic keys using platform access controls. Depending on the device, keys may be hardware-backed by mechanisms such as Secure Enclave, Trusted Execution Environment (TEE), or StrongBox.

| Capability | iOS Keychain | Android Keystore |
|---|---|---|
| Storing secrets/tokens | Can directly store items such as refresh tokens. | Primarily manages cryptographic keys; tokens are typically encrypted and saved in app-private storage. |
| Key protection | Can integrate with Secure Enclave for supported key types and operations. | Keys can be protected by TEE or StrongBox if supported by the device. |
| Access control | Accessibility classes and access control, optionally requiring device unlock or user authentication. | Key authorization can bind operations to device state, user authentication, or biometrics. |
| Device binding | Supports `ThisDeviceOnly` options to prevent item migration via backup/restore. | Keystore keys are generally non-exportable; after restoring to another device, old ciphertext may be undecryptable. |
| Limitations | Not every item resides in the Secure Enclave; backup and sync policies must be chosen explicitly. | Keystore is not a general token store; software on a compromised device can still invoke the app to use keys within granted permissions. |

Do not make blanket claims that "tokens live in hardware." On iOS, Keychain can store tokens, but not every Keychain item is stored in the Secure Enclave. On Android, Keystore protects keys; apps normally use those keys to encrypt tokens before writing ciphertext to a private file or database.

## 3. Storing Credentials on iOS with Keychain

Keychain is an OS service for storing sensitive items such as passwords, tokens, and keys. Apps can associate items with a service/account, pick an accessibility class, and configure access controls.

Key decisions:

- **Accessibility:** defines when an item may be accessed, e.g., only while the device is unlocked.
- **ThisDeviceOnly:** use when credentials must not migrate to another device via backup/restore.
- **User presence/biometrics:** can require user authentication before reading or using an item, depending on requirements and recovery options.
- **Access group:** share items only among apps within a configured and trusted group; never widen sharing purely for convenience.
- **Synchronizable:** enable cross-device ecosystem syncing only when explicitly permitted by security policy and product requirements.

Design-level choices example:

| Need | Configuration direction |
|---|---|
| Refresh token used only on the current device | Keychain item with device-only attribute, accessible only when the device is unlocked. |
| Background task needing access after first unlock | Choose an accessibility class suited to the threat model; recognize the device may be locked. |
| Sensitive action requiring user presence | Attach access control with user presence or biometrics per policy. |
| Multiple apps sharing credentials | Use a strictly scoped Keychain access group and assess blast radius if one app is compromised. |

Do not pick the broadest accessibility level merely to avoid "item unavailable" errors. If an item is only needed while the app is open and the device is unlocked, choose the matching accessibility level. If the app needs background work, consider a separate credential with suitable scope and lifetime rather than opening access across all states.

### Biometrics on iOS

Access control can be bound to the current biometric set or require user presence. For example, an option equivalent to `biometry-current-set` can make an item inaccessible when enrolled biometrics on the device change. This helps protect sensitive credentials, but requires a recovery flow prompting re-login.

Biometrics only unlock local access to an item or key. They do not replace OAuth authentication, do not prove to an API that the user just consented to an action, and do not turn a native app into a confidential client.

## 4. Storing Credentials on Android with Keystore

Android Keystore provides a facility to generate and use cryptographic keys with controlled access. Keys can reside in hardware protection if supported by the device. Apps generally cannot read raw key material; instead, the app asks Keystore to perform encryption/decryption or signing operations.

A common pattern for storing refresh tokens:

1. Generate a symmetric encryption key in Android Keystore.
2. If required, configure the key to be usable only after device unlock or user authentication.
3. Encrypt the refresh token using that key.
4. Store the ciphertext and minimal metadata in app-private storage.
5. When a refresh is needed, retrieve the ciphertext and ask Keystore to decrypt it.
6. Never write plaintext tokens or raw keys to files or logs.

Diagram:

~~~text
Refresh token
     |
     v
Android Keystore key
     |
     v
Encrypt token
     |
     v
Ciphertext in app-private storage
     |
     v
Decrypt through Keystore when needed
~~~

StrongBox can provide stronger hardware protection on supported devices, though not every device has it. Apps must check actual protection levels and handle cases where StrongBox is unavailable. Never silently downgrade to plaintext storage when hardware backing is absent; use Keystore/TEE per policy or require re-login.

Keystore protects keys and cryptographic operations, but does not completely block malware or a compromised process from requesting decryption while the app is running and access conditions are satisfied. App sandboxing, device controls, memory hygiene, and minimizing plaintext token lifetime remain necessary.

## 5. Do Not Store Tokens Like Regular App Data

The following locations are unsuitable for storing refresh tokens or private keys in plaintext:

- Regular shared preferences or user defaults.
- Unencrypted JSON files, SQLite, or databases.
- Caches, download folders, or shared directories.
- Clipboard, notifications, analytics events, or crash reports.
- Debug logs, network traces, or screenshots.
- Source code, config files, build variables, or distributed binaries.

On Android, app-private storage isolates data across apps but does not automatically encrypt all data. On iOS, the sandbox likewise does not replace Keychain for secrets. If encrypted token data must be stored, ciphertext must be protected by keys residing in OS secure storage.

Never roll your own cryptographic algorithms. Use standard platform cryptographic primitives and APIs with appropriate authenticated encryption modes such as AES-GCM or ChaCha20-Poly1305 where supported. Nonces/IVs must be generated properly and never reused with the same key per algorithm requirements.

## 6. Designing Item Identity and Namespacing

An app may support multiple accounts, multiple issuers, or multiple environments. Do not store all tokens under a single generic key like `refresh_token`, because logging out or switching accounts could delete or use the wrong credential.

Identify items by a verified tuple:

~~~text
credential_key = (
    issuer,
    client_id,
    subject_or_account_id,
    environment
)
~~~

Do not use email as a unique identifier if emails can change or are not unique across issuers. Use `issuer` combined with OIDC `subject` and the corresponding client registration. Never include tokens or secrets in item names.

Metadata should be minimal, such as token version, update timestamp, issuer ID, and account reference. There is no need to keep the entire ID token solely for account lookup if the verified subject and required display fields can be stored instead.

When the user switches accounts:

1. Select the exact credential namespace of the active account.
2. Never use another account's refresh token to fetch tokens.
3. Update the session/UI to the new subject after verification.
4. When removing an account from the device, delete only the items belonging to that issuer/client/subject.

## 7. Secure Refresh Token Workflow

Native apps typically use the Authorization Code Flow with PKCE via an external user-agent to sign in. After receiving tokens, the app stores the refresh token in secure storage. When the access token expires or is about to expire, the app uses the refresh token to obtain a new access token.

Secure workflow:

1. Retrieve the refresh token from Keychain or decrypt it using the Android Keystore key.
2. Send the token to the configured token endpoint over TLS.
3. Never send the token to APIs or hosts outside the expected issuer/resource.
4. If the AS supports rotation, receive the new refresh token and durably persist the new token before deleting/overwriting the old one per provider contract.
5. Update the access token in memory and keep it only as long as needed.
6. If `invalid_grant` or signs of reuse occur, clear local credentials and prompt for re-login per policy.
7. Avoid concurrent refresh tasks for the same token family; synchronize operations so an old refresh token is never reused.

When persisting a new token, handle crashes or power loss between receiving the token and writing to Keychain/Keystore-backed storage. The design must avoid states where the app keeps using an old token invalidated by rotation. Atomic updates or transaction states can track which credential remains valid.

Never assume all Authorization Servers enforce the same refresh token policy. Clients must follow the AS's issuance, rotation, reuse detection, expiry, and revocation policies.

## 8. In-Memory Access Tokens and Offline Storage

Access tokens are bearer credentials; anyone obtaining one can use it within its granted permissions and lifetime. When feasible, hold access tokens only in memory while the app is active and discard them on expiration or logout.

If the product needs to restore state after app closure or support an offline task, consider:

- Is persisting the access token genuinely necessary, or can it be re-acquired via a refresh token?
- If persistence is required, is the ciphertext encrypted with an OS-protected key?
- Are the access token's TTL and scopes narrow enough?
- Is the token deleted on account switch, logout, or device revocation?
- Is the token excluded from backups, logs, and telemetry?

Do not store an access token in shared preferences or plain files merely because it is short-lived. Short-lived tokens can still be abused throughout their valid window.

## 9. Backup, Restore, and Device Migration

Backups can copy app data to another device. If ciphertext is backed up while the device-bound decryption key is not migrated, the app will be unable to decrypt the token after restore. Conversely, if credentials are synced or backed up improperly, tokens can appear on unintended devices.

Policies should define:

| Scenario | Recommended behavior |
|---|---|
| App restore on the same device | Restore credentials only if backup policy and OS storage safely permit it. |
| Moving to a new device | Require re-login or use reauthorization/device enrollment mechanisms. |
| Ciphertext backed up without key | Exclude ciphertext from backup or treat it as an unrecoverable credential. |
| Old device lost | Revoke grants/sessions/device credentials from the management backend if available. |
| App reinstall | Clarify whether items persist in OS storage; do not assume install state controls the entire Keychain lifecycle. |

On iOS, the `ThisDeviceOnly` Keychain attribute prevents items from migrating via backup/restore to another device. On Android, Keystore keys are generally device-bound and non-exportable; ciphertext restored without its matching key must be treated as unusable. Apps need a flow to purge corrupted data and prompt for sign-in again.

Never use unencrypted backups to restore refresh tokens. Never automatically treat a new device as trusted merely because app data was restored.

## 10. Biometrics and Device Authentication

Biometrics or a device PIN can protect reading secrets or using keys. Define which actions require user presence:

- Opening the app.
- Retrieving a refresh token.
- Executing a sensitive operation.
- Decrypting local data.

Requiring biometrics on every refresh can degrade usability, whereas skipping user presence may fit low-risk background tasks. Choose according to the threat model and product policy.

Biometrics must not be treated as a full replacement for OP authentication. Devices may allow PIN fallback, biometric enrollments can change, and the OS may invalidate keys after security changes. Apps must handle key invalidation errors by clearing unusable credentials and prompting the user to re-authenticate.

Never store user fingerprint templates, face data, or PINs inside the app. Use OS authentication APIs and consume only the platform-provided result or access authorization.

## 11. Rooted or Jailbroken Devices

OS secure storage raises the protection bar but cannot guarantee absolute safety when a device is rooted/jailbroken, the boot chain is compromised, or the app runs under malicious instrumentation.

Attackers can:

- Hook app APIs to capture tokens right after decryption.
- Read process memory while tokens are in plaintext.
- Invoke OS APIs on the app's behalf once they control the execution context.
- Patch the app or verification logic to bypass local checks.
- Intercept requests before tokens are sent over TLS if controlling the endpoint or runtime.

Mitigation layers:

- Keep access tokens in memory briefly and restrict scopes/audiences.
- Use refresh token rotation and reuse detection if supported by the AS.
- Consider sender-constrained tokens or proof-of-possession when supported by the ecosystem and required by the threat model.
- Use device/app attestation as an additional risk signal, not absolute proof.
- Detect anomalies and allow administrators to revoke sessions/devices.
- Require re-authentication or step-up authentication for sensitive actions.

Do not automatically lock out all devices on an uncertain root/jailbreak signal alone. Decisions should account for false positives, organizational policy, and risk severity. Attestation does not replace access token validation at the Resource Server.

## 12. Logout and Local Credential Deletion

Logout on the device must address both app state and stored credentials:

1. Transition the app to a signed-out state and block new requests using old tokens.
2. Clear access tokens from memory and caches.
3. Request revocation of the refresh token/grant at the AS if possible and per policy.
4. Delete the refresh token from Keychain or delete the ciphertext/associated keys on Android.
5. Clear sensitive data from local caches and databases per policy.
6. End the local session and update the UI.
7. If the revocation endpoint is unreachable, still delete local credentials and record the state for follow-up if required by policy.

Deleting tokens from the device does not mean tokens are revoked at the AS. If a token was already copied, an attacker can still use it until it expires or the RS/AS blocks it. Therefore, combine logout with revocation whenever possible.

If the user removes only one account in a multi-account app, delete only credentials belonging to that issuer/client/subject. Never wipe the entire Keychain or all Keystore keys used by other accounts.

## 13. Local Data Encryption and Key Management

If the app must persist sensitive data outside the token store, use data keys protected by OS storage:

~~~text
Plaintext sensitive data
        |
        v
Authenticated encryption (AEAD)
        |
        +---- Key protected by Keychain/Keystore
        |
        v
Ciphertext in app-private database
~~~

Principles:

- Use standard cryptographic libraries and authenticated encryption modes.
- Give each record or data block a proper nonce/IV per algorithm rules.
- Bind associated data to account, issuer, or record type when appropriate to prevent ciphertext swapping across contexts.
- Version ciphertext formats and support key rotation procedures.
- Never log keys or plaintext.
- When deleting an account, delete the keys or related key material so ciphertext cannot be decrypted by design.
- Avoid a single key for all purposes if key separation limits blast radius.

Key deletion/crypto-erasure is meaningful only if no copies of keys or plaintext remain elsewhere. Control backups, crash dumps, and data copies before claiming data is unrecoverably erased.

## 14. Example Refresh Token Storage Architecture

A mobile app uses the Authorization Code Flow with PKCE and an external user-agent. After a valid callback, the app receives an access token and a refresh token:

~~~text
Authorization Code + PKCE
          |
          v
       Token set
          |
          +---- Access token --> memory cache (short-lived)
          |
          +---- Refresh token
                    |
           +--------+---------+
           |                  |
        iOS app            Android app
           |                  |
        Keychain         Encrypt with
           |             Keystore key
           |                  |
      Secure item       Ciphertext in
                        app-private storage
~~~

When calling an API, the app reads a valid access token from memory. If expired, the app uses the refresh token at the token endpoint. If the refresh token is revoked, rotation detects reuse, or the key becomes inaccessible, the app clears the invalid credentials and prompts the user to sign in again.

The app embeds no client secret. PKCE protects the authorization code during native login; OS secure storage protects tokens after issuance. Both mechanisms address different stages and must be used together.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Storing refresh tokens in preferences/plaintext files | Tokens can be extracted via backups, malware, or file access. | Keychain or encryption with a Keystore key. |
| Assuming Android Keystore stores tokens directly | Flawed storage design; tokens may still sit in plaintext files. | Use Keystore to protect keys and encrypt tokens before persisting. |
| Assuming every Keychain item is inside the Secure Enclave | Misjudges hardware protection level. | Distinguish Keychain storage from Secure Enclave key operations. |
| Embedding a client secret in mobile binaries | Secret can be extracted from distributed apps. | Native apps are public clients; use Authorization Code + PKCE. |
| Storing access tokens for too long | Extends the window of abuse if exposed. | Keep in memory and use refresh tokens to obtain new ones. |
| Not handling refresh rotation | Old tokens may be reused and trigger reuse detection. | Synchronize refreshes, persist new tokens in order, and handle `invalid_grant`. |
| Backing up ciphertext without its key | App cannot decrypt after restore. | Exclude data from backup or prompt controlled re-login. |
| Using a single shared key across all accounts | Deleting or compromising one account affects others. | Namespace credentials and keys by issuer/account/client where appropriate. |
| Treating biometrics as OAuth authentication | API receives no proof of OP session or authorization. | Use biometrics to unlock local keys; still verify OAuth/OIDC tokens. |
| Deleting only local tokens on logout | Copied tokens can remain active. | Call revocation and enforce server-side token/session controls. |
| Ignoring root/jailbreak and runtime compromise | Tokens can be captured during decryption or active use. | Minimize plaintext exposure, scope tokens, and monitor risk. |
| Logging tokens to analytics/crash logs | Credentials leak into observability pipelines. | Redact headers/bodies and test the logging pipeline. |

## 16. Mobile Credential Protection Checklist

Before releasing the app, confirm:

- Native app uses Authorization Code Flow with PKCE via an external user-agent; no embedded client secret.
- Refresh tokens are stored in Keychain or encrypted with keys protected by Android Keystore.
- Access tokens are persisted only with clear justification; kept in memory by default.
- Tokens are namespaced by issuer, client, and subject/account.
- Cookies, tokens, and keys never appear in logs, analytics, clipboard, or crash reports.
- iOS Keychain accessibility and device-only policies match online/background needs.
- Android Keystore keys have appropriate access policies and hardware protection; StrongBox unavailability is handled.
- Backup/restore and device migration behave cleanly; undecryptable ciphertext does not trap the app in an endless error loop.
- Biometrics gate local access to secrets/keys only, not replacing OP authentication.
- Refresh token rotation and reuse detection are handled with synchronization.
- Logout clears local credentials and requests revocation at the AS per policy.
- When a device is lost or an account is disabled, a server-side path exists to revoke sessions/grants.
- Tested against root/jailbreak, instrumentation, backup, app reinstall, and multiple accounts.

## 17. Key Principles to Remember

1. Refresh tokens are long-lived credentials; protect them in OS secure storage.
2. iOS Keychain can store secrets directly; Android Keystore primarily protects keys used to encrypt tokens.
3. Secure Enclave, TEE, and StrongBox enhance key protection but do not guarantee all app data or operations stay inside hardware.
4. Access tokens should generally remain in memory and be short-lived; persist only when specifically required.
5. Native mobile apps are public clients; never embed client secrets in the binary.
6. Namespace credentials by issuer, client, and subject to prevent cross-account misuse or accidental deletion.
7. Backup/migration must account for device-bound keys; when safe decryption fails, require re-login.
8. Biometrics protect local access to secrets/keys and do not replace OAuth/OIDC authentication and authorization.
9. Logout must clear local credentials and revoke tokens/grants at the AS when possible.
10. Rooted/jailbroken devices can capture tokens while in plaintext; secure storage lowers risk rather than eliminating every threat.

Operating system secure storage is the foundation for protecting credentials on mobile devices, yet it is effective only when the app chooses what to persist, restricts when items can be accessed, and manages the token lifecycle properly. Keep refresh tokens in Keychain or protected by Keystore keys, minimize how long access tokens reside in memory, and coordinate logout/revocation with the Authorization Server so lost credentials cannot continue granting access.
