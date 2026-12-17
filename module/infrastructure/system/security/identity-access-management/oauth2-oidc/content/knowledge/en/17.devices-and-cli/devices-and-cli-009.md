# Keeping Credentials Secure on User Devices

Native applications and command-line interface (CLI) tools often need to retain authentication material after a user signs in so they can continue calling APIs or maintain sessions across runs. This data may include access tokens, refresh tokens, ID Tokens, and account-related metadata. If tokens are stored in plaintext configuration files, logs, shell history, or unprotected synced folders, others can copy and use them to access resources as the user.

Under OAuth 2.0 and OpenID Connect (OIDC), applications on user devices are typically **public clients**: they cannot hold a fixed `client_secret` as a trustworthy secret. Therefore, use the right flow for native apps, protect authorization codes with PKCE, and store credentials in an operating-system-provided secure vault. This lesson falls within `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, applying to desktop, mobile, and CLI applications; the principles are independent of Java, Spring, or any specific framework.

## 1. Identify Which Credentials Need Protection

Not all tokens serve the same purpose or require identical storage.

| Data | Purpose | Client-side handling |
| --- | --- | --- |
| `client_id` | Identifies the registered application; generally not a secret. | May be stored in application configuration. |
| Authorization code | Short-lived, single-use code exchanged for tokens. | Hold only briefly; never log or store long-term. |
| PKCE `code_verifier` | Proves the client exchanging the code initiated the authorization request. | Keep in memory or protected temporary storage for that exact transaction; delete upon completion. |
| Access token | Accesses resource servers/APIs per granted audience and permissions. | Prefer keeping in memory; persist only if UX demands it and secure storage is used. |
| Refresh token | Obtains new access tokens without re-prompting the user, per AS policy. | High-value credential; store only in OS secure storage and protect rotation. |
| ID Token | Contains authentication claims for the OIDC client. | Used to verify sign-in; never use instead of an access token to call APIs. Store only if truly needed. |
| `state`, `nonce` | Binds authorization responses to the transaction and prevents CSRF/replay per respective role. | Generate randomly per transaction, hold temporarily, and consume once. |

The principle of minimization is to store only necessary data. If an application can obtain fresh access tokens via a protected refresh token, there is no need to persist multiple old access tokens. If the app does not need to keep the user signed in after closing, omit persisting the refresh token and ask the user to sign in on the next launch.

## 2. Native Apps and CLIs Are Public Clients

Desktop, mobile, and CLI applications are installed or run on devices controlled by the user. The user or software running with the same privileges can inspect binaries, memory, configuration files, and environment variables. Consequently, a secret bundled inside the application cannot be treated as confidential to the client.

For native apps, common practice is to:

- Use the Authorization Code Flow with PKCE (`S256`).
- Open the system browser or an external user-agent for the user to authenticate at the OP.
- Never embed a static client secret in binaries, app bundles, installer scripts, or source code.
- Use platform-appropriate redirect URIs, such as claimed HTTPS URIs, private-use URI schemes, or loopback IP for desktop apps per native app guidance.
- Verify `state`, `nonce` when using OIDC, PKCE, and the entire ID Token before creating a session.
- Store refresh tokens in OS secure storage if session persistence is needed.

A CLI can open the default browser and receive callbacks via a loopback listener, or use the Device Authorization Grant when the device/terminal cannot conveniently open a browser or accept login inputs. Regardless of flow choice, the CLI remains a public client and must never rely on a shared `client_secret` installed for all users.

### Device Authorization Grant Is Not a Token Storage Mechanism

The Device Authorization Grant (RFC 8628) lets browser- or input-constrained devices display a code so the user can complete authentication on another device. This grant addresses how authorization starts; after receiving tokens, the device must still protect those tokens under the same storage principles.

Never write `device_code`, `user_code`, or token responses to terminal logs. `device_code` is a sensitive temporary credential; keep it in-process only while the flow is running and stop polling once the user finishes, denies, or the transaction expires.

## 3. Prefer the Operating System's Credential Store

An operating system's credential store typically protects data with encryption, per-user or per-application access controls, and integration with secure key storage. This is the preferred choice for saving refresh tokens and credentials that must persist across runs.

| Platform | Available mechanisms | Key considerations |
| --- | --- | --- |
| Windows | Windows Credential Manager, DPAPI, or platform-supported credential protection mechanisms. | Scope data to user/machine accounts as needed; verify ACLs and roaming/backup behavior. |
| macOS | Keychain Services. | Use appropriate access controls, restrict which apps may read, and evaluate iCloud Keychain sync against data policy. |
| Linux desktop | Secret Service API with a keyring such as GNOME Keyring or KDE Wallet when available. | Handle unlocked/locked keyrings, headless environments, and non-desktop sessions. |
| iOS/iPadOS | Keychain Services; optionally paired with Secure Enclave for suitable keys. | Choose accessibility classes matching device-lock, backup, and sync requirements. |
| Android | Android Keystore, often combined with app data encryption. | Private keys may be non-exportable; control key protection, backups, and app/user lifecycle. |

Exact API names vary across OS versions and platforms. Applications should use official OS libraries or APIs and review documentation on access rights, backups, and sync behavior. Never roll a custom file "vault" by encrypting tokens with a key hard-coded in the same binary; an attacker can extract both the ciphertext and the key.

### Secure Vault Configuration Principles

- Bind credentials to the right user account and application; avoid a shared store readable by every user on the machine.
- Restrict which applications, processes, or users can read credentials.
- Require device or user re-authentication when appropriate for the sensitivity level.
- Choose intentional backup/synchronization policies; tokens should not silently enter unprotected backups.
- Explicitly handle cases where the keychain/keystore is locked, deleted, reset, or unavailable.
- Never treat encryption at rest as sufficient if malware running under the same user can invoke decryption APIs or read tokens once unlocked by the app.

## 4. Never Store Tokens in Config Files, Shell History, or Logs

The following locations are generally unsuitable for storing refresh tokens or access tokens:

- `.env` files, YAML/JSON config files, or dotfiles in the home directory in plaintext.
- Git repositories, including private ones.
- Command-line arguments, as they can appear in process listings or telemetry.
- Shell history, e.g., commands like `tool login --token ...`.
- Terminal transcripts, CI logs, debug logs, crash reports, or telemetry.
- Cloud-synced directories, shared folders, or uncontrolled backups.
- The clipboard or temporary files lacking clear deletion policies.

Specifically, discourage passing tokens directly after flags such as `--access-token` or `--refresh-token`. If a CLI must ingest a credential, use an interactive sign-in flow or controlled stdin, then store it in the OS credential store. Never echo tokens to the terminal.

If forced to use a file in a headless environment lacking an OS credential vault, treat the file strictly as a risk-reduction fallback, not equivalent to secure storage. On Unix-like systems, restrict file and directory permissions to the owning user (e.g., mode `0600` for files, `0700` for directories); on Windows, apply ACLs limiting access to the exact user/service identity. Protect disks, backups, temporary files, and process read permissions. Never place tokens in files shared across multiple users.

## 5. Separate Metadata from Secrets

An application may need to record which account and issuer a token belongs to. Non-sensitive metadata can be stored separately, for example:

```json
{
  "issuer": "https://identity.example.com",
  "client_id": "desktop-cli-42",
  "subject": "user-184",
  "account_label": "work-account",
  "scopes": ["openid", "profile", "files.read"],
  "created_at": "2026-12-04T10:00:00Z"
}
```

This example contains no access token or refresh token. The application can use metadata to list accounts, pick an issuer, or locate the matching credential entry. Still, metadata must be validated and must never be used to self-authenticate a user. Never trust `subject` or `issuer` from a modified file to bypass token verification.

When storing multiple accounts, key each entry uniquely by verified issuer, client, and subject. Avoid overwriting Account A's tokens with Account B's tokens simply because both share the same client ID.

## 6. Managing Access Tokens and Refresh Tokens

Access tokens are typically short-lived and sent to resource servers. Applications can keep access tokens in memory and fetch new ones only when nearing expiration. Refresh tokens usually live longer and therefore demand stricter protection.

Recommended workflow:

1. After authorization code exchange, verify the ID Token if using OIDC and validate the token response.
2. Store the refresh token in the OS credential vault if persistent login is needed.
3. Keep the access token in memory; if disk caching is necessary, enforce the same protection level and short eviction TTLs.
4. When the access token nears expiration, use the refresh token over TLS to request a new token per AS policy.
5. If the AS uses refresh token rotation, save the new token atomically before discarding the old one.
6. If refresh returns `invalid_grant`, the token is revoked, or the account is no longer valid, delete related credentials and require re-authentication when the user initiates action.
7. On logout, delete local credentials per policy and call the revocation endpoint if server-side token revocation is needed.

### Handling Refresh Token Rotation

With rotation, the AS may issue a new refresh token each time the old one is used. Clients must update tokens safely to avoid losing sessions or reusing old tokens:

- Allow only one process to refresh a given credential at a time; a CLI may have multiple terminals or processes running concurrently.
- Use synchronization locks or compare-and-swap mechanisms to stop two processes from refreshing the same token simultaneously.
- Write the new token to the secure store as an atomic operation where supported by the platform.
- Mark the old refresh token replaced only after the new token is saved successfully.
- If a response is lost after the AS has rotated the token, do not blindly retry with the old token; handle per the AS's reuse-detection policy, which may require signing in again.

Never write old or new tokens to logs while troubleshooting errors. Log non-sensitive request IDs, error codes, issuer, client ID, and timestamps.

## 7. Protecting Sessions on Shared Devices

Shared machines, kiosks, lab terminals, or shared OS accounts elevate the risk of credentials being recovered by someone else. Applications must provide clear logout controls and ensure refresh tokens do not linger in the store after a user ends their session.

Controls:

- Store credentials per OS user profile rather than machine-wide unless explicitly justified.
- On logout, delete the entry matching the exact account and issuer; do not merely clear the in-memory access token.
- If the user selects "Sign out from all devices" or "Disconnect," invoke the logout/revocation mechanisms supported by the OP.
- Never keep credentials inside temporary profile folders or home directories cloned for subsequent users.
- Automatically lock the interface or require re-authentication after inactivity for sensitive data.
- Provide UI/commands to view and remove signed-in accounts from the CLI/native app.

Local logout does not automatically revoke grants at the OP. Conversely, revoking a grant at the OP does not guarantee every already-issued JWT immediately becomes invalid if APIs do not check token state. The application must address local credentials, server-side tokens, and login sessions using their respective mechanisms.

## 8. Backups, Sync, and Device Recovery

Backups can cause tokens to outlive their intended lifetime or appear on another device. Explicitly decide which credentials may be backed up, which may sync, and under what conditions recovery occurs.

- Do not include tokens in unencrypted application backups or user-shared backups.
- Check OS and secure storage backup policies; never assume all keychain/keystore entries are automatically excluded from backups.
- If tokens sync across devices, evaluate whether a second device should be permitted to share the same session.
- If a device is lost, use the OP's session/grant/token revocation mechanisms if available and remove the device from trusted lists.
- After restoring from backup, verify whether credentials remain valid; if secure keys were not restored alongside data, require signing in again.
- Purge credential data from older backups according to retention policies when required.

Never encrypt tokens using a key stored inside the same backup. If an attacker obtains both the data and the decryption key, encryption ceases to protect the credential.

## 9. Protecting CLIs and Headless Environments

CLIs run across diverse contexts: interactive terminals, SSH, build hosts, containers, cron jobs, or CI/CD. Each environment offers different credential storage capabilities.

| Environment | Appropriate approach |
| --- | --- |
| Desktop terminal with browser | Use Authorization Code + PKCE via system browser; store refresh token in OS credential vault. |
| Terminal without browser | Use Device Authorization Grant if supported by AS; user finishes login on another device. |
| SSH into a user machine | Run an appropriate login flow or device flow; store tokens under the target machine's user account without passing tokens in SSH commands. |
| Containers/automated jobs | Prefer workload identity/federation instead of user refresh tokens or long-lived secrets. |
| CI/CD | Use short-lived identity tokens from the CI platform and trust policies bound to repository/workflow/environment. |
| Headless machine without vault | Minimize credentials, use permission-restricted files as a last resort, enforce TTLs, rotation, and logout/wipe instructions. |

Never use the password grant to avoid opening a browser or have a CLI collect user passwords directly. Never ask users to paste access tokens onto the command line. For non-user automation, adopt an appropriate M2M/workload identity model rather than reusing personal refresh tokens.

## 10. Distinguishing Credential Storage from Encryption Key Protection

Some applications encrypt tokens themselves before writing to a file. This helps only when the encryption key is protected independently. If the key resides in the same file, same directory, or is hard-coded in the binary, an attacker can grab both.

If application-layer encryption is necessary:

- Generate a dedicated encryption key and store it in an OS keystore or protected KMS.
- Use modern AEAD algorithms and vetted cryptographic libraries; never invent custom algorithms or cipher modes.
- Bind associated authenticated data (AAD) with account/issuer/client to prevent ciphertext swapping across entries.
- Version the data format to support key rotation and migrations.
- Delete ciphertext on logout and delete keys when credentials are no longer needed.

If the OS credential vault already protects the value directly and meets requirements, do not add a homegrown encryption layer. Multiple layers of encryption do not automatically improve security if key management is weak.

## 11. Handling Exposed Credentials or Lost Devices

When token exposure is suspected, assume an attacker can use the token until it expires or is invalidated. Act in an order aligned with OP capabilities:

1. Identify the affected issuer, client, subject, and token types; never put full tokens into tickets/logs.
2. Use the OP's revocation endpoint or session management features to revoke refresh tokens/grants where possible.
3. End application sessions and delete credentials from the secure store on devices still under control.
4. If a device is lost, use the account management page to disconnect the app or revoke sessions remotely.
5. Inspect OP and API audit logs for anomalous activity.
6. Assess issued access tokens: self-verifying JWTs may still be accepted until `exp` if APIs lack introspection or revocation checks.
7. Require re-authentication and issue fresh credentials once the device/application is secured.

If a device is rooted/jailbroken or malware is running under the same user, secure storage may fail to protect tokens while the app is actively using them. Combine device risk detection, short token lifetimes, minimal scopes, step-up authentication for sensitive actions, and server-side revocation capabilities.

## 12. Example: CLI Signing Into a File Management Service

A CLI named `filesctl` lets users list and download files from a work account.

1. The user runs `filesctl login`; the CLI launches the system browser and begins the Authorization Code Flow with PKCE.
2. The CLI generates unique `state`, `nonce`, and `code_verifier` values for the transaction; it never prompts the user for a password in the terminal.
3. After callback, the CLI checks `state`, exchanges `code` with `verifier`, and verifies the ID Token if the `openid` scope was requested.
4. The CLI stores the refresh token in the OS user's credential vault; the access token stays in memory.
5. When the user runs `filesctl list`, the CLI retrieves a valid access token and calls the API over TLS.
6. When the access token expires, the CLI synchronizes the refresh so only one process uses the refresh token; the new token is saved atomically if the AS rotates it.
7. The user runs `filesctl logout`; the CLI clears local credentials and sends a revocation request if supported by the OP.
8. If the refresh token was revoked from the OP account page, the next refresh fails; the CLI deletes the stale entry and asks the user to sign in again.

Account metadata such as issuer, subject, and account label can be stored so the user can choose the right profile, while secret tokens stay solely in the secure store. If a user maintains multiple profiles, each profile needs its own entry and tokens must never mix across issuers or accounts.

## 13. Checklist for Storing Credentials on User Devices

- [ ] Classify the application as a public client; never embed a static client secret in an app or CLI.
- [ ] Use Authorization Code + PKCE or Device Authorization Grant as appropriate for the device.
- [ ] Use an external user-agent for native apps; never collect OP passwords directly.
- [ ] Store only required tokens; keep access tokens in memory when feasible and refresh tokens in the OS credential vault.
- [ ] Distinguish ID Tokens from access tokens; never use ID Tokens to call APIs.
- [ ] Use Windows Credential Manager/DPAPI, macOS/iOS Keychain, Android Keystore, or Linux Secret Service where supported.
- [ ] Bind credentials to the exact user, app, issuer, client, and account profile.
- [ ] Never write tokens to config files, source code, shell history, command-line arguments, the clipboard, logs, or crash reports.
- [ ] If files are unavoidable, restrict file/folder permissions and ACLs; protect backups, disks, and multi-user environments.
- [ ] Handle refresh token rotation atomically and prevent concurrent refreshes across processes.
- [ ] Implement clear local logout, OP-side revocation, and account disconnection flows.
- [ ] Review backup/sync behavior and revocation capabilities for lost devices.
- [ ] Establish procedures for handling exposed tokens and auditing anomalous activity.
- [ ] For automated workloads, prefer workload identity/federation over long-lived stored user tokens.

Keeping credentials secure on user devices requires both the right OAuth/OIDC flow and proper storage mechanisms. When applications use PKCE, avoid embedding secrets in public clients, store refresh tokens in the OS secure vault, minimize persisted data, and provide clear logout/revocation workflows, the risk of tokens being stolen from files, logs, or runtime environments drops significantly.
