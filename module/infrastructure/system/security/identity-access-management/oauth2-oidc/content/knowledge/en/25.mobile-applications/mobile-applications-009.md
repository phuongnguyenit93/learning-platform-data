# Compromised Devices and Token Protection Limits

Mobile applications often store credentials to maintain sign-in across app launches. An access token grants API access for a limited period; a refresh token can obtain new access tokens and therefore generally holds longer-term value. When a device is rooted/jailbroken, infected with malware, tampered with at runtime, or lost, an attacker may attempt to read tokens, control the legitimate app, or invoke keys even without extracting the key material from hardware.

No single mechanism guarantees absolute token safety on a compromised device. Secure storage and hardware-backed keys raise the difficulty of credential extraction; PKCE protects the authorization code; DPoP or mTLS can bind tokens to a sender key; attestation provides signals about the application environment. Each measure protects a different part and has its own limitations.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson focuses on the mobile device threat model, protecting tokens and keys, the limits of anti-tampering controls, and procedures for handling lost or compromised devices. The content applies to cross-platform mobile apps and does not depend on Java, Spring, or Spring Security.

## Threat Model: What Can Happen on a Device?

Mobile apps run in an environment owned by the user. The operating system provides sandboxing, permissions, and secure key stores, yet devices can be reconfigured, exploited, or controlled by malicious software. When assessing risk, distinguish an attacker who merely holds a copied token from an attacker who controls the app process itself.

| Scenario | Attacker capability | Risk to tokens |
|---|---|---|
| Device lost while properly locked | Physical access; may attempt lock-screen or backup exploits | Attempts to retrieve stored tokens/credentials or use an active session |
| Root or jailbreak | Can bypass certain OS boundaries, read app data, or tamper with processes | Extract tokens, hook APIs, observe data after decryption |
| Malware or malicious app | Can abuse accessibility permissions, overlays, clipboard, notifications, or OS vulnerabilities | Trick users, harvest data, or drive app actions |
| Instrumentation/hooking | Attach debuggers; hook network, memory, or crypto APIs | Capture tokens in use or invoke keys on the app's behalf |
| Modified or repackaged app | Alter checks, endpoints, device controls, or auth logic | Bypass local checks, exfiltrate tokens to attacker servers |
| Insecure backup/logs/crash reports | Read data written to files, backups, or crash reports | Obtain tokens, keys, or session details residing outside protected areas |
| Unlocked device with signed-in user | Control the app with user privileges | Call APIs via the legitimate session without even extracting tokens |

A critical scenario is that an attacker does not need to extract the private key. If they control the app process or can drive the legitimate app, they can ask the OS to use the key to sign proofs and then send authenticated requests. Therefore, "non-exportable key" means raw key material is hard to read directly; it does not mean signing operations cannot be abused.

## OAuth/OIDC Defense Layers on Mobile

Mobile apps are typically **public clients** because users control the device and can inspect the installation package or runtime environment. Never embed a shared client secret in the binary, resources, configuration files, or environment variables of the app.

Recommended login flow:

1. Use the system browser or an external user-agent for the user to authenticate at the OpenID Provider.
2. Use the Authorization Code Flow with PKCE `S256`.
3. Generate a fresh random `code_verifier` and `state` for every transaction; use `nonce` for OIDC and verify the ID token.
4. Use a registered native app redirect URI and strictly validate callbacks.
5. Send `code_verifier` only to the token endpoint over TLS when exchanging the authorization code.
6. Store tokens per platform protection policy; avoid writing tokens to logs or URLs.

PKCE protects the authorization code from being exchanged by a party without the verifier. Once tokens are issued, PKCE does not stop malware from reading access tokens or refresh tokens from memory, storage, or logs. Separate post-issuance protections are required for tokens.

## Storing Tokens in OS-Protected Regions

Do not store refresh tokens in plaintext inside config files, SQLite, unencrypted shared preferences, the clipboard, logs, or ordinary backups. Use the OS-provided credential storage mechanism and choose appropriate access policies.

| Platform | Common mechanism | Key notes |
|---|---|---|
| Android | Android Keystore to create/manage keys; keys can encrypt stored credentials | Keys can be protected by TEE or StrongBox if supported by the device; not all devices offer identical hardware guarantees |
| iOS/iPadOS | Keychain Services to store credentials; Secure Enclave for certain private key operations | Secure Enclave protects supported keys, not arbitrary storage for every data type; choose appropriate accessibility and access controls |
| Cross-platform | OS security APIs accessed via a vetted integration layer | Verify the wrapper actually uses Keychain/Keystore; do not assume all storage libraries provide equal protection |

### Storing Access Tokens and Refresh Tokens Differently

- **Access tokens** are typically short-lived. Prefer holding them in memory while the app is active and discarding them when no longer needed.
- **Refresh tokens** have longer lifetimes and must be kept in OS-protected credential storage. If the provider supports rotation, the client must update replacement tokens safely.
- **Private keys** used for DPoP or proof-of-possession should be generated and kept in Keystore/Secure Enclave when supported by the platform; prefer non-exportable configurations.
- **Session metadata** such as issuer, client ID, expiry, and grant state can be stored separately, but metadata must never substitute for token verification.

If a refresh token is encrypted before storage, the decryption key must never sit next to the ciphertext in an easily readable file. Use OS-managed keys, restrict access permissions, and avoid exporting keys unnecessarily.

### Key Access Controls

Some platforms allow requiring user authentication or biometrics before using a key. This suits sensitive actions such as transaction signing or unlocking credentials. However:

- On-device biometrics do not replace user authentication at the OP.
- Biometric confirmation does not automatically prove to an API that the user approved a specific transaction; the app must bind confirmation to transaction details.
- If policy requires re-authentication, use appropriate OIDC flows such as `max_age`/`acr_values` per OP capabilities, not solely a local biometric prompt.
- User presence or biometric requirements can render keys unusable after biometric enrollment or device state changes; recovery procedures are necessary.

## Hardware-Backed Keys: Harder to Extract, Not Immune to Abuse

Hardware-backed keys are created or stored inside protected regions such as TEE, Secure Enclave, or StrongBox. Private keys can be kept non-exportable; the app only asks the hardware to perform permitted signing or decryption operations.

Benefits:

- Reduces the likelihood of directly extracting raw private keys from app files or memory.
- Can bind key operations to device state or user authentication.
- Can support key attestation on compliant platforms and devices.

Limitations:

- Not all devices have identical key-protection hardware; handle unsupported devices.
- Malware or a compromised process can invoke key APIs if it controls the app and satisfies access conditions.
- Hardware keys do not stop reading access tokens already residing in app memory.
- Non-exportable keys can still be abused as a "signing oracle" if an attacker controls the requests.
- Changing devices, restoring backups, or reinstalling apps can make old keys inaccessible.

Never market hardware-backed storage as absolute protection. Threat models must specify whether the protected asset is the private key, stored tokens, or token usage.

## Binding Tokens to Sender Keys with DPoP

DPoP (Demonstrating Proof of Possession) allows a client to create a proof JWT signed by a private key for each request. If supported by the authorization server and tokens are issued as sender-constrained, access tokens or refresh tokens can be bound to the device's key.

High-level flow:

1. The app creates a DPoP key pair, preferring a non-exportable key in hardware protection when supported.
2. When exchanging an authorization code or refresh token, the app sends a fresh DPoP proof to the token endpoint.
3. The authorization server verifies the proof and binds the token to the corresponding public key or thumbprint.
4. When calling a resource server, the app creates a fresh proof for the request matching the HTTP method, URL, and timestamp.
5. The resource server validates the access token and proof, confirming the token is bound to that key.

DPoP reduces the value of a standalone copied token: an attacker holding the token without the matching key cannot easily use it on another device. DPoP does not protect if an attacker can control the legitimate app to sign proofs, or if both the private key and the token are compromised.

Not every provider supports DPoP or permits binding refresh tokens. Clients must check the OP's capabilities and token binding configuration. Merely adding a `DPoP` header does not convert an already-issued bearer token into a sender-constrained token.

## mTLS and Certificates on Mobile

mTLS can bind tokens to a client certificate. The app proves possession of the corresponding private key during the TLS handshake; the resource server or authorization server validates the certificate per configuration.

On mobile, provisioning, renewing, and revoking certificates can be more complex than DPoP because it requires PKI management and connection setup. mTLS fits when an organization operates device certificate infrastructure and controls key lifecycles. Never embed a shared private key across all installations. Every device or workload needs its own individually revocable credential.

A client certificate does not by itself prove user presence, nor does it replace validating access tokens, audience, scopes, or resource permissions. If a certificate is copied or the device is controlled, an attacker can still attempt to use it.

## Attestation and Device Integrity Signals

Attestation provides structured evidence about the app or device environment. For example, Android offers the Play Integrity API; Apple offers App Attest. The app sends a challenge or nonce to the attestation service, receives a result, and forwards it to the backend for verification per platform documentation.

The backend can use attestation signals to evaluate:

- Whether the app was signed/distributed from a registered source.
- Whether the request is bound to a fresh challenge issued by the backend.
- Whether the device environment meets platform-reported integrity criteria.
- Whether signals show signs of tampering, replay, or app/session mismatch.

Attestation is a risk signal, not absolute proof that a device is clean. Results may be unavailable on some devices, affected by OS versions or platform policies, and limited against deeply compromised devices. The backend must verify signatures, chains, challenges, expirations, and audiences per official guidance; never trust a boolean flag sent by the app itself.

Do not rely solely on root/jailbreak detection or attestation to decide every request. Combine multiple signals: app state, device lock, login history, location/anomaly risk, request rate, and operation sensitivity. When signals are weak or absent, the system can prompt re-authentication, limit sensitive operations, or route to support workflows; policies should avoid wrongly locking out legitimate users.

## Root/Jailbreak Detection and Anti-Tampering

Apps can inspect indicators of root/jailbreak, debuggers, instrumentation, binary modification, or emulators. These checks can help spot risky environments, but can often be bypassed via hiding techniques or app patching.

Therefore:

- Treat detection results as one signal, never as the sole security boundary.
- Never rely solely on a file path, process name, or local flag to conclude a device is safe.
- Never keep all authorization policy on the client; the backend/resource server must enforce permissions.
- Reduce sensitive capabilities or require step-up authentication when risk is elevated.
- Monitor app versions, attestation statuses, and anomalous events on the backend.
- Avoid leaking detection details in client logs or overly specific error messages to attackers.

Obfuscation, anti-debugging, and anti-tampering increase analysis cost, yet do not replace credential protection, permission boundaries, or server-side verification.

## Minimizing Token Leakage Outside Secure Storage

Even when tokens reside in Keychain/Keystore, an app can accidentally copy tokens elsewhere:

- App logs, HTTP debug logs, analytics, or crash reports.
- Clipboard, notifications, screenshots, or lock-screen previews.
- URLs, deep links, query strings, or custom schemes.
- Device backups or app-created backups.
- Temporary files, caches, databases, or synced data.
- Process memory and crash/debug dumps.

Controls to apply:

1. Redact or strip `Authorization` headers, access tokens, refresh tokens, and DPoP proofs from logs/traces.
2. Never put tokens in URLs or deep links; callbacks carry only authorization codes and `state` per protocol.
3. Never place tokens in the clipboard, notifications, or lock-screen-visible content.
4. Configure backups so sensitive credentials are not copied to uncontrolled locations; on restore, require re-login if original keys are gone.
5. Clear temporary data and tokens from memory on logout or session revocation.
6. Minimize how long access tokens live in memory; avoid unnecessary copies.
7. Audit third-party libraries that might collect logs, telemetry, or crash data.

TLS is mandatory when transmitting tokens. Certificate pinning can add protection in apps capable of operating pin rotation and certificate incident response, but does not replace standard TLS validation and cannot stop an attacker who already controls the app process. Misconfigured pinning can break app connectivity during legitimate certificate rotation.

## Limits of Token Protection Mechanisms

| Mechanism | Helps mitigate | Does not protect against |
|---|---|---|
| PKCE | Interception or injection of authorization codes in callbacks | Access/refresh tokens after issuance |
| Keychain/Keystore | Credential extraction from ordinary files or storage | Malware controlling the legitimate app or tokens read at runtime |
| Hardware-backed keys | Extraction of raw private keys | Abuse of signing APIs when the process/device is controlled |
| DPoP | Use of copied tokens without the matching key | An attacker controlling the legitimate client or compromising both key and token |
| mTLS | Token usage without the bound certificate/private key | Copied certificates/keys or a fully controlled device |
| Attestation | Detecting some app/device states failing criteria | Proving absolutely that a device is free of malware or exploits |
| Root/jailbreak detection | Identifying certain risky environment indicators | Detecting every root/hiding/hooking technique |
| Obfuscation/anti-tampering | Raising binary analysis and patching cost | Protecting tokens or API permissions when the backend skips checks |
| Short access token TTL | Reducing the window of abuse for leaked tokens | Instant revocation of already-issued tokens |

Mechanisms must be combined according to the threat model. The backend must still verify the access token, issuer, audience, expiration, scopes, and per-resource permissions. Never assume a request is legitimate merely because the app reports the device is safe.

## Refresh Token Rotation and Per-Device Session Management

If the provider issues refresh tokens to mobile public clients, use rotation or sender constraints per authorization server capabilities and policy. With rotation:

1. The client sends the current refresh token to the token endpoint.
2. The provider verifies the token, grant, and any binding.
3. The provider invalidates the old token and issues a replacement token.
4. The client safely saves the new token and proceeds only after a successful update.
5. If the old token is reused, the provider can detect replay and revoke the token family.

Apps should maintain per-device session state on the backend when the product needs device management. Grants/sessions can be tied to a random device identifier, a public-key thumbprint, or verified registration details. A Device ID is only a label for management and auditing; it is not a secret and does not prove a device is genuine.

Never share a single refresh token across multiple devices. Each login/device should have its own grant or session when supported by the provider and architecture. That allows users to revoke a lost device individually without necessarily signing out all other devices.

## Handling Lost or Compromised Devices

Response workflows should be initiated from the backend or an administrative channel independent of the suspected compromised device:

1. Identify the account, device, client registration, session/grant, and last activity timestamp.
2. Mark the device session revoked on the backend to block new requests per policy.
3. Call the revocation endpoint to revoke associated refresh tokens or grants if supported by the provider.
4. If using DPoP/mTLS, invalidate bindings or revoke keys/certificates per provider and platform capabilities.
5. Update resource servers via introspection, denylists, session versions, or revocation events; note that self-contained JWTs may remain valid until `exp` without state checks.
6. Require re-authentication on remaining devices when account risk is high; rotate credentials if exposure is suspected.
7. When the old device reconnects, the app deletes old tokens/keys and does not restore the revoked session.
8. Audit the actor, device, revocation scope, and outcome; never log tokens or private keys.

Deleting tokens inside the app on a lost device is not a reliable response because the user may no longer have access to the device. Grants/sessions must be invalidated on the server side. If resource servers only validate JWTs locally, old access tokens can remain usable until `exp`; factor that window into TTL design and revocation mechanisms.

## Example: Banking App on a Rooted Device

A banking app detects signals indicating the device may be rooted and instrumented:

1. The app sends an attestation challenge to the backend service using a platform-supported workflow.
2. The backend verifies the attestation result and combines it with device history, app version, DPoP key, and request behavior.
3. Policy classifies the device as high risk; the app may still allow viewing basic info while blocking fund transfers or requiring stronger re-authentication.
4. Access tokens carry minimal scopes and short TTLs; sensitive operations require separate transaction confirmation.
5. If evidence shows credential exposure, the backend revokes the refresh token/grant, invalidates the device session, and updates state at the resource server.
6. The user signs in again on a trusted device and enrolls a new key if permitted by policy.

This example does not treat root detection as sole proof of fraud. Device signals feed into risk evaluation; final decisions rest on server-side policies and action sensitivity.

## Implementation Checklist

- [ ] Register the mobile app as a public client; never embed a client secret.
- [ ] Use the system browser and Authorization Code Flow with PKCE `S256`.
- [ ] Generate fresh `state`, verifier, and `nonce` per transaction as appropriate.
- [ ] Store refresh tokens in Keychain/Keystore or equivalent protected credential storage.
- [ ] Never store plaintext tokens in ordinary files, databases, backups, or shared preferences.
- [ ] Prefer hardware-backed, non-exportable keys when DPoP or proof-of-possession is needed and supported by the platform.
- [ ] Recognize that non-exportable keys can still be abused if the process is controlled.
- [ ] Use refresh token rotation or sender constraints per provider capability.
- [ ] Never share refresh tokens across multiple devices; manage sessions/grants separately where possible.
- [ ] Use attestation and root/jailbreak detection as risk signals, not absolute guarantees.
- [ ] Protect tokens from logs, clipboard, notifications, URLs, crash reports, and backups.
- [ ] Restrict access token scopes, audiences, and TTLs.
- [ ] Validate tokens and permissions at the backend/resource server; never trust client-side authorization decisions.
- [ ] Maintain a remote revocation workflow when a device is lost or compromised.
- [ ] Analyze the window during which access tokens remain valid after revocation and use introspection/denylists when needed.

## Self-Check

1. Why can a rooted/jailbroken device expose tokens even when the app uses secure storage?
2. Which part of the OAuth flow does PKCE protect, and what does it not protect after tokens are issued?
3. What risk do hardware-backed non-exportable keys mitigate, and why can malware still abuse the key?
4. How does DPoP bind tokens to a device? What happens if an attacker controls the app process?
5. How do attestation and root/jailbreak detection differ, and why should they not be treated as absolute proof?
6. Why is a device ID not a credential or proof of a trustworthy device?
7. When a device is lost, why must grants/sessions be revoked on the server side rather than just deleting local tokens?
8. Why might a JWT access token continue to be accepted after its refresh token has been revoked?

Learners master this lesson when they can build a threat model for mobile apps, select suitable defense layers, explain the limits of secure storage/DPoP/attestation, and design per-device revocation workflows when credentials face compromise.
