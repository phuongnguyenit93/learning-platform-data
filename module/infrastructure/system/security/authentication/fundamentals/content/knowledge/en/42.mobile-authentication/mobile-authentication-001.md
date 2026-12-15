# Mobile authentication

**Mobile authentication** is the process by which a mobile application, user, or device proves identity and control over a credential before being granted access to a service. A mobile flow can combine passwords, MFA, passkeys, OS authenticators, device certificates, OAuth/OIDC, tokens, and sessions. Secure design must consider the application, operating system, device, system browser, network, and backend.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication principles ranging from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Mobile authentication connects those topics in an environment with distinct characteristics: devices can be lost or shared, applications can be reverse-engineered, tokens can be copied from weak storage, deep links can be hijacked by other applications, and network connectivity frequently changes.

The core takeaway: **a mobile application cannot be treated as a confidential environment simply because it runs on the user's phone**. Stronger control can be achieved through standard APIs, system browsers, PKCE, secure storage, phishing-resistant authenticators, appropriate token lifetimes, and server-side authorization checks. Signals such as device ID, jailbreak detection, or app attestation are only part of a risk decision and do not replace identity authentication and backend access control.

## 1. What is mobile authentication?

Mobile authentication is the set of steps that verify a user, application client, or device before allowing access to resources. Three principals that may appear in a request must be distinguished:

- **User principal:** the signed-in user identified by an IdP or account system.
- **Application/client principal:** the mobile application registered with the authorization server, typically via client ID and redirect URI.
- **Device/workload principal:** the device or runtime component that can be proven via certificate, attestation, or workload identity.

A public mobile application generally cannot hold a static client secret reliably. Application binaries can be downloaded, analyzed, and extracted; therefore, a client ID is not a secret, and a shared secret embedded in the binary must not be used to prove that the app is a confidential client.

### 1.1. Common flows

| Flow | Purpose | Key components |
| --- | --- | --- |
| **Password + MFA** | User authenticates to the IdP or backend. | Password verifier, MFA challenge, risk policy. |
| **OAuth/OIDC Authorization Code + PKCE** | App receives tokens after the user authenticates at the authorization server. | System browser, redirect URI, state, PKCE. |
| **Passkey/WebAuthn** | Phishing-resistant authentication using a public-key credential. | OS authenticator, RP ID/origin, challenge. |
| **Local biometric unlock** | Unlocks local data or keys after the device verifies the user. | Face/fingerprint/PIN, Keychain/Keystore. |
| **Device certificate/mTLS** | Proves a device or managed app to the backend. | X.509 certificate, private key, CA/trust policy. |
| **Federated device identity** | Exchanges evidence from a device management platform for a scoped credential. | Device management, attestation, identity provider. |

Flows can be combined. For example, a user signs in with a passkey via the system browser, the authorization server issues an access token, the app stores the refresh token in secure storage, and requires local biometrics before using the key that decrypts the token.

### 1.2. Authentication, device trust, and authorization

A successful sign-in verifies a principal under a policy. It does not by itself prove that:
- The device has not been compromised.
- The application has not been modified.
- The user is authorized to access all data.
- The token has not been copied.
- The current request was sent by the exact original device.

The backend must verify the token, issuer, audience, expiration, and permissions on the resource. If policy requires device posture, evaluate it as an additional signal with clear provenance and freshness.

## 2. Threat model of a mobile application

Mobile devices have multiple OS-level protection layers, yet applications still operate in an environment where users can install other apps, enable developer mode, back up data, or connect the device to a computer.

### 2.1. Assets to protect

- Passwords, OTPs, recovery codes, and passkey enrollment transactions.
- Access tokens, refresh tokens, session cookies, and authorization codes.
- Private keys, client certificates, device keys, and encryption keys.
- Account identifiers, profiles, tenants, and personal data.
- Local databases, caches, downloaded files, and notifications.
- Deep links, redirect URIs, and app-to-app communication.
- Device enrollment, attestation results, and trust state.
- Logs, crash reports, analytics, and backups.

### 2.2. Adversaries and attack surface

The threat model should consider:
- Another person gaining physical access to an unlocked device.
- Malware or malicious apps on the same device.
- Spoofed apps, overlays, or accessibility abuse.
- Attackers reverse-engineering the binary and extracting configuration.
- Attackers controlling Wi-Fi, DNS, or network proxies.
- Rooted/jailbroken devices or outdated OS versions.
- Deep links registered or intercepted by another app.
- Backups or debug interfaces exposing tokens.
- APIs called directly, bypassing the UI and client checks.
- Users targeted by phishing or social engineering.

Do not assume every rooted/jailbroken device is compromised or every non-rooted device is safe. This is a risk signal, not absolute proof.

## 3. OAuth/OIDC for native applications

For native applications requiring federated sign-in, the common practice is the Authorization Code Flow with Proof Key for Code Exchange (PKCE), opening the authorization endpoint in an external user-agent/system browser and receiving the callback via a registered redirect URI.

### 3.1. Why use the system browser?

The system browser or an OS-managed browser tab helps:
- Reuse the IdP session without sharing the password with the app.
- Keep the authentication page within the IdP's origin.
- Leverage password managers, passkeys, and browser security mechanisms.
- Reduce the risk of an app building a fake WebView to spoof the login page.
- Allow users to inspect the authorization server's domain.

An app-controlled embedded WebView is generally unsuitable for federated sign-in because the app can observe user input, interfere with navigation, or mimic the IdP UI. Use an external user-agent per OAuth native app best practices.

### 3.2. Authorization Code + PKCE

General flow:

    Mobile app
       |
       | Generate random code_verifier and code_challenge
       |
       | Open system browser
       v
    Authorization server / IdP
       |
       | User authentication + consent/policy
       |
       | Redirect to registered URI with authorization code + state
       v
    Mobile app
       |
       | Verify state and transaction
       | Send code + code_verifier to token endpoint
       v
    Authorization server
       |
       | Verify PKCE and redirect/client context
       | Issue tokens per grant
       v
    Mobile app
       |
       | Store credentials per policy in secure storage
       v
    Resource API

The application generates a sufficiently random `code_verifier`, holds it for the current transaction, and sends `code_challenge` using the `S256` method. When exchanging the code, the app sends the verifier. The authorization server issues tokens only if the verifier matches the challenge bound to the authorization request.

PKCE prevents another app from intercepting the authorization code and exchanging it for tokens on its own. It does not replace TLS, `state`, redirect URI validation, or device protection.

### 3.3. State, nonce, and transaction binding

- **state** binds the callback to the authorization request initiated by the app and helps prevent login CSRF/callback injection.
- **nonce** in OIDC binds the ID Token to the authentication request and prevents flow-level replay/substitution.
- **code_verifier** proves that the app initiating the transaction controls the secret corresponding to the challenge.
- **redirect URI** specifies where the authorization response is delivered.

Each transaction requires random `state`/`nonce`/`verifier` values with sufficient entropy, a TTL, and single-use semantics. Store them temporarily in an appropriate location; do not reuse them across logins. Verify that the callback matches the expected scheme/host/path and a pending transaction.

### 3.4. Do not embed a client secret in the mobile binary

An application installed on a user's device is a public client. Secrets placed in source code, resources, native libraries, or behind obfuscation can still be extracted. Do not use a static client secret to distinguish legitimate apps.

A public client ID can be used together with PKCE and registered redirect URIs. If app/device proof is needed under a risk policy, use app attestation or device certificates with dedicated issuance and verification workflows; do not treat them as a client secret.

## 4. Redirect URIs, deep links, and secure callbacks

After the IdP completes authentication, the authorization response must return to the right application. On mobile, custom URL schemes, claimed HTTPS links (Universal Links/App Links), or loopback redirects (for certain local client types) may be used.

### 4.1. Custom URL scheme

Illustrative example:

    com.example.learning://oauth/callback

Custom schemes can be registered by multiple applications. If a malicious app registers the same scheme, it may receive the callback depending on how the OS handles dispatch. PKCE mitigates the risk of exchanging an intercepted authorization code, but the app must still validate `state` and never pass tokens directly in the URL.

Do not place access tokens or refresh tokens in the query or fragment of a redirect URI. Authorization codes have short lifetimes and are protected by PKCE; tokens should be obtained via the token endpoint.

### 4.2. Claimed HTTPS links

Universal Links on iOS and Android App Links allow a domain to confirm which app is authorized to handle links via an association file hosted on the official domain. They reduce the risk of another app hijacking callbacks compared to custom schemes, but require:
- An official HTTPS domain and an accurate association file.
- Matching bundle ID/package name and signing fingerprint.
- Validation of the callback path and `state` in the app.
- Asset links/association configuration updated alongside releases.
- Handling when the app is not installed or the link opens in the browser.

An association file does not replace PKCE. The app must still verify the transaction and authorization code.

### 4.3. Callback verification

When receiving a callback:
1. Parse the URL using the platform's standard parser.
2. Verify that scheme/host/path are in the registered allowlist.
3. Reject URLs with malformed structure or duplicate parameters.
4. Look up the pending transaction by `state` and check its TTL.
5. Ensure the transaction has not already been consumed.
6. Handle error responses according to contract.
7. Send the authorization code only to the configured token endpoint.
8. Do not log URLs containing `code`, `state`, or sensitive data.

Do not trust a deep link merely because the OS delivered it to the app. Another app can send a crafted intent or URL.

## 5. Secure storage on iOS and Android

Mobile apps often need to retain refresh tokens, private key references, or sensitive data across app launches. Never store bearer credentials where any app or backup can read them.

### 5.1. iOS Keychain and Secure Enclave

Keychain provides OS-managed storage for secrets and keys with access control. Secure Enclave can generate and use private keys in protected hardware on supported devices; the private key may be non-exportable.

The design must decide:
- Which Keychain accessibility class fits lock/unlock needs.
- Whether a device passcode is required.
- Whether user presence or biometric access control is required.
- Whether credentials may migrate via backup/device restore or must re-enroll.
- Which access groups are shared between the app and extensions.
- Behavior when the user changes biometric enrollment or passcode.

Do not assume all Keychain items receive the same protection; accessibility and access control settings significantly affect the protection level.

### 5.2. Android Keystore and hardware-backed keys

Android Keystore allows applications to generate and use keys whose private key material may never leave the keystore. On supported devices, keys can be protected by TEE or StrongBox. Apps can enforce user authentication requirements and restrict key usage purposes.

Requirements:
- Enforce key purpose, algorithm, digest, padding, and authentication policy.
- Use hardware-backed keys when the threat model requires them and the device supports them.
- Verify the attestation chain/claims if attestation is used.
- Have a fallback policy for devices without the corresponding hardware support.
- Do not assume all Android devices offer the same hardware protection.

### 5.3. Do not store tokens in easily readable locations

Avoid storing refresh tokens or private keys in:
- Plaintext SharedPreferences/UserDefaults.
- Unencrypted config files or databases.
- External/shared storage.
- Clipboard, screenshots, or notifications.
- Logs, crash dumps, and analytics.
- Source code, resource bundles, or build artifacts.

If a local database is needed, encrypt data with a key held in OS secure storage. Manage backup, restore, key rotation, and deletion. Encrypting a file with a key hardcoded in the binary creates no meaningful security boundary.

### 5.4. Backup and device migration

Backups can copy app data to a new device. For bearer tokens, this can create unintended copies of credentials. Explicitly define what data may be backed up:
- Non-sensitive preferences may be backed up.
- Do not back up refresh tokens or keys that must not migrate.
- Credentials requiring device binding must be re-created on the new device.
- After restore, require re-authentication or re-enrollment per policy.
- When an old device is lost, revoke sessions/credentials bound to that device.

Do not assume a successful restore means the new device should be trusted like the old one.

## 6. Biometrics and local user verification

Biometrics on mobile are typically used to verify the person holding the device before the OS lets the app use a key or unlock local data. This is local user verification; biometric data is usually managed by the OS and does not need to be sent to the backend.

### 6.1. A biometric prompt is not a password sent to the server

When an app invokes the OS biometric API:
- The OS displays a platform-controlled prompt.
- The sensor/secure subsystem processes the biometric sample.
- The OS returns a verification result or unlocks key usage per access control.
- The app continues local operations or uses the key to sign/decrypt.

The backend typically never receives fingerprint/face templates. The server only receives cryptographic proof or a token from a dedicated flow if the architecture is designed that way.

Do not collect, store, or transmit biometric templates to the server just to "authenticate mobile." Biometrics are sensitive and cannot be rotated easily like passwords.

### 6.2. Biometric-gated keys

One design pattern is creating a key in Keychain/Keystore with a policy requiring user presence or biometric/device credentials before use. The app can use the key to:
- Decrypt a refresh token stored as ciphertext.
- Sign a server-issued challenge.
- Unlock a local vault.
- Prove control over the key under a designed protocol.

If biometrics only unlock a boolean variable in the app, an attacker can bypass the logic via instrumentation or binary patching. Enforcement should reside in OS key access control, and the server should verify proof where needed.

### 6.3. Biometric enrollment changes

Users can add or remove fingerprints/faces in OS settings. Certain key access controls can be invalidated when the biometric set changes; behavior depends on the platform and selected policy.

The application should:
- Treat key invalidation as a state requiring re-auth/re-enrollment.
- Not silently downgrade to a weaker method without policy approval.
- Notify and guide users through secure recovery.
- Test adding/removing biometrics, changing passcodes, and restoring devices.

### 6.4. Fallbacks and accessibility

Not all users can or want to use biometrics. Provide protected fallbacks such as device passcode, passkey, security key, or re-authentication per policy. Do not let fallbacks excessively reduce assurance for sensitive actions.

## 7. Passkeys and WebAuthn on mobile

Passkeys can be synced within a platform ecosystem or bound to a security key/hardware authenticator. Mobile apps typically initiate passkey ceremonies via OS/browser APIs, while the RP server manages challenges and public key credentials.

### 7.1. Registration

Registration flow:
1. The user is already authenticated to the current account.
2. The RP server generates a random, single-use challenge with a TTL.
3. The app calls the platform credential manager/authenticator API.
4. The OS displays the account/biometric/device prompt.
5. The authenticator creates a credential key pair bound to the RP ID.
6. The app sends the attestation/credential response to the RP.
7. The server verifies the challenge, origin/RP ID, flags, credential ID, and public key per policy.
8. The server stores the public key and metadata; the private key stays in the authenticator.

Do not activate a new passkey merely because the app received a callback. The server must verify the ceremony and bind it to an authenticated account/session.

### 7.2. Authentication

Authentication flow:
1. The RP server generates a fresh challenge.
2. The app asks the platform authenticator to locate a credential for the RP ID.
3. The user verifies locally per policy.
4. The authenticator signs an assertion bound to the challenge and RP context.
5. The server verifies the signature, challenge, origin/RP ID, credential status, and flags.
6. The server establishes a session or issues tokens per policy.

Passkeys resist phishing because the credential is bound to the RP ID/origin. However, account recovery, device enrollment, and app/backend compromise still require separate controls.

### 7.3. Synced passkeys and device-bound credentials

Passkeys may be synced across devices through the platform provider's ecosystem. Some authenticators or security keys keep credentials bound to a device/hardware. Policy must understand:
- Whether credentials can sync.
- How the platform account used for syncing is protected.
- How a new device can recover passkeys.
- What metadata the RP receives and what it cannot know for certain.
- When a user loses a device, whether specific credentials need revocation.

Do not assume synced passkeys mean every device is managed by the organization. The RP should maintain a credential list, last-used metadata, and a revocation process.

## 8. Device identity, attestation, and device trust

An application may need to know whether requests originate from a legitimate app/device, for example to reduce abuse or protect sensitive APIs. Device identity and attestation can provide signals, but do not directly prove human identity.

### 8.1. App attestation and device integrity

Platforms provide mechanisms such as Apple App Attest/DeviceCheck and Google Play Integrity API. Depending on the API and configuration, the backend can receive evidence of the app instance, app identity, integrity verdict, or device environment.

Requirements:
- The backend verifies the token/attestation response using the platform's server-side mechanism.
- Bind a challenge to prevent replay.
- Bind the verdict to the app, environment, and critical requests.
- Check timestamps/nonces and policy version.
- Never trust a verdict submitted by the app as a plain boolean.
- Have a policy for unsupported devices or failed verdicts.

Attestation is not a perfect measurement. It can be constrained by platform, device, OS version, privacy policies, and threat models. A passing verdict does not prove the user owns the account or that a business request is authorized.

### 8.2. Device binding

A dedicated key pair can be generated for the app/device and its public key registered with the backend after a verification flow. Sensitive requests can require signing a challenge with that private key.

Device binding requires:
- Enrollment with account verification and risk policy.
- Storing the private key in Keystore/Secure Enclave where supported.
- The server storing the public key, device reference, and status.
- Challenges with nonces, expiry, and audience/action binding.
- Rotation/re-enrollment when the device changes.
- Revocation upon device loss or suspected compromise.

App-generated device IDs or hardware IDs can be spoofed, reset, or restricted by privacy policies; never use them as a secret authentication factor.

### 8.3. Jailbreak/root detection

Root/jailbreak detection, debugger detection, and runtime integrity checks can raise attack cost or supply risk signals. However, they suffer from false positives, can be bypassed, and may lock out legitimate devices.

Use them as an input to a risk-based policy:
- Sensitive actions may require step-up or be denied when multiple risk signals trigger.
- Less sensitive resources may be permitted with appropriate limits.
- Do not rely solely on a flag sent by the client app.
- Do not expose detection rule details in responses to attackers.

## 9. MFA and risk-based authentication on mobile

Mobile can use TOTP, push approval, SMS/voice OTP, passkeys, or hardware security keys. Each factor varies in phishing resistance and risk profile.

### 9.1. Push MFA and number matching

Push notifications are convenient but vulnerable to MFA fatigue: an attacker repeatedly sends login prompts hoping the user accidentally approves one. Number matching or displaying context such as location, device, and application helps users verify requests.

Even so:
- Never approve prompts you did not initiate.
- Never read a number-matching code to someone claiming to be support.
- The backend must rate-limit and detect push spam.
- Push payloads must not contain tokens or sensitive data.
- The app must verify the challenge and transaction before approving.

### 9.2. OTP and SMS

SMS OTP is exposed to SIM swap, SS7/interception, phishing relays, and SMS-reading malware. TOTP reduces carrier reliance but can still be captured in real time by a reverse proxy. Do not label OTP as phishing-resistant.

For sensitive actions, prefer passkeys/FIDO2 or an appropriate proof-of-possession method. If OTP is a fallback, restrict rate, lifetime, attempts, and transaction binding.

### 9.3. Transaction confirmation

For high-value actions such as money transfers, recovery changes, or admin privilege grants, merely verifying that the user is signed in may not suffice. Confirmation bound to transaction details may be required:
- Display the specific recipient, amount, resource, or change.
- The server generates a challenge bound to the transaction ID and payload digest.
- The authenticator or app signs/confirms the challenge per protocol.
- The server enforces single-use challenges and transaction state.
- Changing the payload after confirmation must require a new confirmation.

Do not display content different from what the server actually executes; if the user signs a string not bound to the transaction, confirmation does not protect transaction intent.

## 10. Token and session lifecycle in mobile apps

After OAuth/OIDC, an app may receive an access token, a refresh token, and sometimes an ID Token. Each has a different consumer, lifetime, and storage requirement.

### 10.1. Access tokens

An access token is sent to a resource server with a matching audience. It should typically have a short lifetime per risk policy. Apps must not send an ID Token to an API in place of an access token and must not alter JWT payloads.

Keep access tokens in memory where appropriate; if persistence is necessary, use secure storage and limit lifetime. Never log `Authorization` headers or tokens in crash reports.

### 10.2. Refresh tokens

A refresh token can obtain new access tokens and is therefore usually higher value. Protect it with:
- OS secure storage with appropriate access controls.
- Rotation and reuse detection when supported by the authorization server.
- Sender constraints such as mTLS/DPoP when architecture and platform permit.
- Idle/absolute lifetimes.
- Revocation on logout, account disablement, or compromise.
- No backup/migration outside policy.
- No sharing across apps outside the same trust boundary.

If an app is uninstalled, the server may not receive a logout signal. Refresh tokens therefore need expiry/revocation policies and server-side session/device inventory.

### 10.3. Token refresh and network races

An app may have multiple concurrent requests hitting `401` due to an expired access token. A refresh coordinator is needed to avoid parallel refreshes:
1. Requests wait on a single shared refresh operation.
2. The client records the auth-state generation before refreshing.
3. Only one refresh request consumes the current refresh token.
4. When the response arrives, verify the generation and account state.
5. Persist the new tokens atomically.
6. Retry requests once if policy allows.
7. If refresh fails due to reuse/revocation, clear state and require re-authentication.

Logout must increment the generation or cancel the refresh transaction so stale responses cannot resurrect the session.

### 10.4. Account switching

If the app supports multiple accounts:
- Store tokens separately per account/client/issuer.
- Never let account A's refresh overwrite account B's session.
- Clear sensitive in-memory data on switch.
- Scope caches/resources to the account and tenant.
- Provide per-account logout and sign-out-all per policy.
- Do not use a single global token slot if the app supports multiple identities.

## 11. Certificates and mTLS on mobile

Some enterprise, banking, or device-managed apps use client certificates to authenticate the device or app to a gateway/API.

### 11.1. Client certificate enrollment

Certificates can be provisioned via MDM, SCEP/EST, private PKI, or a verified enrollment flow. Requirements:
- Verify account/device enrollment.
- Generate the private key in a hardware-backed keystore if supported.
- Submit a CSR or proof of possession.
- Validate CA, SAN, EKU, and policy.
- Store certificate references and private key handles.
- Configure lifetime, renewal, and revocation.
- Do not export private keys to files unnecessarily.

### 11.2. mTLS and TLS termination

When the app connects directly to an API via mTLS, the server validates the client certificate and maps it to a principal. If TLS terminates at a gateway/load balancer, the backend must trust certificate metadata verified by the gateway only over a protected internal channel. Never trust client-supplied certificate headers from external callers.

### 11.3. Certificate pinning

Certificate/public key pinning can restrict which CAs/keys the app accepts, but introduces outage risk during certificate rotation or CA changes. Pinning does not replace standard TLS validation and should not be deployed with a single pin lacking a backup/rotation plan.

If using pinning:
- Maintain primary and backup pins per procedure.
- Plan pin updates before certificate changes.
- Have telemetry and safe rollback.
- Do not disable hostname verification.
- Assess impact on enterprise proxies, certificate renewal, and incident response.

Never use a custom trust-all certificate handler to "fix SSL errors."

## 12. Offline authentication and local data

Some apps must operate without network connectivity. Offline unlock may allow opening locally cached data, but does not mean the backend has validated the current session or permissions.

### 12.1. Local unlock

Biometrics/device credentials can unlock a key protecting a local database. When offline:
- Allow only cached data permitted by policy.
- Do not mint new access tokens without valid authority.
- Do not execute actions requiring server-side authorization.
- Limit offline duration and sensitive data exposure.
- Revalidate status when back online.

Local biometric unlock proves the OS accepted user verification for a local key under policy; it does not prove the account has not been disabled on the server.

### 12.2. Offline tokens and grace windows

If the system requires offline access, define:
- Which resources may be accessed.
- Maximum token/cache lifetime.
- Whether revocation can be learned while offline.
- Which actions are blocked.
- How local data is encrypted and wiped.
- What happens when the device reconnects after account revocation.

Do not extend expired credentials indefinitely just because a device is offline. Grace windows must be bounded and approved under the threat model.

## 13. App lifecycle, background execution, and notifications

Mobile OSes can suspend apps, kill processes, restrict background execution, or delay notifications. Do not design authentication assuming the app is always running.

### 13.1. Background refresh

Background tasks can fail due to network, battery policies, or the OS scheduler. Refresh tokens should not be called continuously just to keep a session alive. Follow the authorization server's idle/absolute lifetimes and refresh policies.

### 13.2. Push notifications

Push notifications can signal activity or prompt the user to open the app. Never put access tokens, refresh tokens, OTPs, or sensitive content in notification payloads. Push providers and lock-screen previews are separate data boundaries.

If using push approval:
- Payloads contain a challenge/reference, not a bearer secret.
- The app fetches transaction details from the backend over an authenticated channel.
- The user views accurate context before approving.
- The server verifies approval bound to the challenge and expiry.
- Prevent replay and push fatigue.

### 13.3. App reinstall and device restore

App reinstall may wipe local keys or secure storage items depending on platform/accessibility. The backend may still retain refresh tokens/device registrations. Define:
- Which credentials are revoked when uninstall cannot be directly detected.
- Whether new enrollment requires step-up.
- How stale device records are cleaned up by inactivity/expiry.
- Whether backup restore may recover credentials.
- How a user reporting a lost device can revoke the device/session from another channel.

## 14. Deep links and app-to-app authentication

An app may launch another app for authentication, payments, or callbacks. This is an inter-app trust boundary.

Principles:
- Use Universal Links/App Links or registered redirect URIs.
- Validate scheme, host, path, `state`, and transaction.
- Do not pass tokens or secrets in deep links.
- Do not trust extras/intent parameters as proof of user identity.
- Verify caller/app identity when the platform provides reliable mechanisms.
- Restrict exported activities/components.
- Prevent another app from invoking privileged internal components.
- Handle duplicate, late, or out-of-transaction callbacks.

If an app receives a link containing an account ID or action, the server must still verify the user's authorization on that account/resource. Deep links only route into the app; they do not grant permissions.

## 15. Privacy and mobile data

Mobile apps may collect device model, OS version, IP, locale, app version, device token, and telemetry. Collect only data necessary for security, operations, or disclosed functionality.

Avoid:
- Using persistent hardware identifiers to track users unnecessarily.
- Sending biometric templates to the server.
- Writing tokens, codes, credentials, or private keys to logs.
- Putting PII in push payloads.
- Using device fingerprints as immutable unique identifiers.
- Retaining device/location history indefinitely.

Device identifiers can be reset or restricted by platform privacy rules. Prefer app-scoped random identifiers or managed credential references with clear purpose and retention.

## 16. Threat model for mobile authentication

| Threat | How it happens | Impact | Control |
| --- | --- | --- | --- |
| **Embedded WebView phishing** | App renders login page or observes input. | Password/MFA disclosure. | External user-agent/system browser and OIDC native flow. |
| **Authorization code interception** | Another app captures custom scheme callback. | Code exchanged for tokens. | PKCE S256, `state`, redirect URI, and one-time code. |
| **Callback injection** | Attacker sends crafted deep link or replays callback. | Login CSRF or session substitution. | `state`/`nonce`, transaction TTL, callback validation, consume once. |
| **Token at rest theft** | Token stored in files/preferences/logs/backups. | Account takeover. | Keychain/Keystore, encryption, and backup exclusion. |
| **Token leakage in logs** | Debug/crash/analytics logs `Authorization` header. | Bearer credential exposed. | Pre-storage redaction and logging tests. |
| **Refresh token replay** | Token copied and used from another device. | Attacker maintains access. | Rotation, reuse detection, sender constraint, and revocation. |
| **Deep link hijacking** | Another app registers scheme or intercepts intent. | Callback/data hijacked or spoofed. | Claimed HTTPS links, PKCE, and `state`. |
| **Root/jailbreak abuse** | Runtime instrumented or storage read. | Key/token leak or client control bypass. | Hardware-backed keys, server-side policy, and risk signals. |
| **Biometric bypass** | App relies only on client boolean or weak fallback. | Local user verification bypassed. | OS key access control and server verification when needed. |
| **Device loss** | Device lost while refresh token remains active. | Prolonged unauthorized access. | Device/session inventory, out-of-band revocation, short lifetimes. |
| **App attestation replay** | Stale verdict or challenge not bound to request. | Spoofed app accepted. | Server-side verification, nonce/challenge, and freshness. |
| **Push fatigue** | Attacker floods push login requests. | User approves by mistake. | Rate limit, number matching, context, phishing-resistant MFA. |
| **Offline stale access** | App keeps using cache after account revocation. | Stale data/permissions still accessed. | Offline window, data minimization, online revalidation. |
| **Certificate pinning outage** | Pins not updated when certificate/CA rotates. | App loses service connectivity. | Backup pins, rotation plan, and rollback. |

## 17. Mobile login architecture and pseudocode

A mobile login flow can cleanly separate orchestration in the app from verification at the authorization server.

    beginLogin():
        transaction.state = secureRandom()
        transaction.nonce = secureRandom()
        transaction.verifier = secureRandomHighEntropy()
        transaction.challenge = BASE64URL(SHA256(transaction.verifier))
        transaction.createdAt = nowUtc()
        savePendingTransactionSecurely(transaction)

        authorizationUrl = buildAuthorizationRequest(
            trustedIssuer = configuredIssuer,
            clientId = publicClientId,
            redirectUri = registeredRedirectUri,
            responseType = "code",
            codeChallenge = transaction.challenge,
            codeChallengeMethod = "S256",
            state = transaction.state,
            nonce = transaction.nonce
        )

        openSystemBrowser(authorizationUrl)

    handleCallback(callbackUrl):
        callback = parseWithPlatformUrlParser(callbackUrl)
        require callback.matchesRegisteredRedirect()
        transaction = loadPendingTransaction(callback.state)
        require transaction exists and not expired
        require not transaction.consumed

        if callback contains authorizationError:
            consumeTransaction(transaction)
            showSafeLoginError()
            return

        require callback contains authorizationCode
        markTransactionConsuming(transaction)

        tokenResponse = exchangeCodeAtConfiguredTokenEndpoint(
            code = callback.authorizationCode,
            verifier = transaction.verifier,
            redirectUri = registeredRedirectUri,
            clientId = publicClientId
        )

        verifyIssuerAudienceNonceAndTokenProfile(tokenResponse, transaction)
        storeTokensInOSSecureStorage(tokenResponse)
        consumeTransaction(transaction)
        clearTemporaryVerifier(transaction)

This is illustrative pseudocode, not a copy-paste implementation. A vetted native OIDC library should handle protocol details, discovery, PKCE, callbacks, and token validation. Do not roll naive URL builders or JWT parsers; never log transaction secrets.

### 17.1. What the backend must still verify

An API must not trust that a request is safe merely because it came from the mobile app:
- Validate the access token as a resource server.
- Check issuer, audience, expiry, token type, and scope.
- Verify sender constraints/device proof if required by policy.
- Check account, tenant, resource ownership, and authorization.
- Apply rate limiting and abuse detection.
- Verify attestation server-side if used.
- Support token/session/device revocation.
- Never trust app-supplied user IDs, roles, or device-trust booleans.

## 18. Testing mobile authentication

Testing must cover platform behavior, protocol compliance, secure storage, callbacks, and server policy. Do not test only the happy path on a single device.

| Test case | Expected result |
| --- | --- |
| Authorization Code + PKCE S256 succeeds | Code is exchanged only with the transaction's verifier. |
| Intercept authorization code from custom scheme | Another app cannot exchange the code without the verifier. |
| Callback `state` mismatch | Rejected and no session created. |
| Replayed or expired callback | Consumed/expired transaction is rejected. |
| Redirect URI wrong host/path | Callback is not processed as a valid login. |
| Login via embedded WebView | Flow does not use an app-managed WebView to collect credentials. |
| Token stored in plaintext preferences/files | Security test detects and requires remediation. |
| Token appears in logs/crash reports | Redaction test must fail if any secret is logged. |
| Device lacks hardware-backed keys | Approved fallback policy is applied. |
| Biometric enrollment changes | Key invalidation is handled and requires re-auth/re-enrollment. |
| App reinstalled or backup restored | Credentials are not recovered outside policy. |
| Refresh response arrives after logout | Terminated auth state is not restored. |
| Device reported lost | Backend revokes session/refresh token/device binding per policy. |
| Attestation nonce invalid or stale | Backend rejects replayed/stale verdict. |
| Root/jailbreak signal | Risk policy acts consistently rather than trusting a client boolean alone. |
| Push approval without user intent | User can deny; server rate-limits and audits. |
| Deep link from another app | State/PKCE/callback validation prevents transaction spoofing. |
| Offline cache after account disablement | Server-side actions blocked; offline access stays within defined limits. |
| Expired certificate or pin mismatch | Connection rejected per policy with recovery runbook. |
| Multi-account switch | Tokens, caches, and data remain isolated across accounts. |

Test on target OS/browser versions, physical devices, and backup/restore environments. Simulate flaky networks, process kills, app backgrounding, and delayed callbacks.

## 19. Practical scenario: lost phone with an active refresh token

**Scenario:** Employee An uses a mobile app to access an internal portal. The app signs in via OIDC, stores the refresh token in secure storage, and uses biometrics to unlock refresh operations. The phone is lost while unlocked. Whoever finds the device may be able to continue using the app.

**Analysis:**

1. A biometric prompt increases protection but does not guarantee the device locks before someone picks it up.
2. The refresh token can remain active even though the user no longer controls the device.
3. Uninstalling the app or powering off the phone does not ensure the server receives a logout.
4. If the backend only waits for tokens to expire, an attacker can maintain access through refreshes.
5. A device ID alone is insufficient to revoke the right credentials.

**Response and design:**

- An uses another verified device/channel to open the session management page or contact helpdesk per recovery policy.
- The server revokes the refresh token family, application session, and device binding of the lost device.
- Already-issued access tokens are handled via lifetime, introspection, or resource server state checks.
- Review login history, token exchanges, account modifications, and authenticator enrollments after the time of loss.
- If credentials or private keys are suspected compromised, rotate/revoke within scope; do not just delete the device record.
- The new device performs fresh authentication and enrollment; generate a new key pair in secure hardware if available.
- Notifications go through an independent verified channel, and audit logs retain references without logging tokens.

**Exercise:** If the user only changes their password, are old refresh tokens guaranteed to be invalidated? Not automatically. The authorization server needs an explicit policy for token/session revocation on password reset or account compromise; the backend must execute revocation and check state.

## 20. Mobile authentication design checklist

- [ ] Distinguish user identity, public client identity, and device/workload identity.
- [ ] Build a threat model covering app, OS, browser, storage, deep links, network, backups, and backend.
- [ ] Use OAuth Authorization Code Flow with PKCE S256 for native public clients.
- [ ] Open federated login in the system browser/external user-agent; avoid embedded WebViews.
- [ ] Use random `state`, `nonce`, and `code_verifier` with short TTLs and single-use consumption.
- [ ] Register exact redirect URIs; prefer Universal Links/App Links where appropriate.
- [ ] Do not pass access/refresh tokens or secrets in URLs/deep links.
- [ ] Do not embed static client secrets in the mobile binary.
- [ ] Store refresh tokens/key references in Keychain/Keystore with appropriate access control.
- [ ] Use hardware-backed keys when supported and required by the threat model; understand fallbacks.
- [ ] Exclude sensitive credentials from backups, logs, crash reports, clipboard, and notifications.
- [ ] Separate local biometric verification from server-side authentication; never send biometric templates.
- [ ] Gate keys with biometric OS access controls rather than client booleans.
- [ ] Manage passkeys via WebAuthn ceremonies and server-side challenge verification.
- [ ] Use attestation/device integrity as risk signals; verify server-side, challenge-bound, and fresh.
- [ ] Never use device ID, IP, or root flags as sole identity proof.
- [ ] Manage access/refresh token lifetimes, rotation, reuse detection, and revocation.
- [ ] Handle refresh/logout races, background tasks, process kills, and multi-account isolation.
- [ ] Provide session/device inventory and revocation workflows for lost devices.
- [ ] Use mTLS/client certificates only with clear PKI lifecycle, trust mapping, and rotation.
- [ ] Never disable TLS/hostname validation; if pinning, maintain backup pins and a rotation plan.
- [ ] Bound offline access; local unlock does not equal server authorization.
- [ ] Never put tokens or sensitive data in push payloads.
- [ ] Audit deep links, exported components, intents, and app-to-app trust.
- [ ] Backend always validates tokens and authorization; never trust UI or client-supplied roles.
- [ ] Test callback injection, PKCE interception, token theft, attestation replay, device loss, and offline stale access.

## 21. Self-check questions

**1. What is mobile authentication?**  
It is the process by which a user, app client, or device proves identity/credential control to access a service in a mobile environment.

**2. Why are native apps usually public clients?**  
Because the binary is distributed to user devices and embedded secrets can be extracted; a client ID is not a secret.

**3. Why use Authorization Code Flow with PKCE?**  
PKCE binds the authorization code to a transaction verifier, reducing the risk of another app intercepting the code and exchanging it for tokens.

**4. Why use the system browser instead of a custom WebView?**  
The system browser keeps authentication on the IdP's origin, supports SSO/password managers/passkeys, and reduces the app's ability to observe credentials.

**5. What are the roles of state, nonce, and PKCE verifier?**  
`state` binds the callback to the request; `nonce` binds the ID Token to the authentication transaction; the verifier proves the app holds the secret matching the challenge.

**6. What do Keychain/Keystore protect?**  
They provide OS-managed storage and usage for secrets/keys, potentially supporting hardware-backed protection and user authentication policies; protection depends on configuration and device.

**7. Does mobile biometrics send fingerprints/faces to the server?**  
Normally no. The OS verifies locally and may authorize key usage; the backend receives proofs/tokens under a dedicated flow if designed.

**8. Does app attestation prove the user owns the account?**  
No. It supplies platform signals regarding app/device integrity; user authentication and authorization must still be verified separately.

**9. If a phone is lost, is changing the password alone sufficient?**  
Not necessarily. Refresh tokens, sessions, and device bindings must be revoked, post-incident activity reviewed, and issued access tokens handled per policy.

**10. Does local biometric unlock prove the account is still active on the server?**  
No. It only verifies local user presence under OS policy; the backend must still check tokens, account status, and authorization.

**Key takeaway:** Mobile authentication must protect user, app, and device within an environment that cannot be considered fully trusted. Use the system browser and Authorization Code + PKCE, callbacks with `state`/`nonce`, OS secure storage, passkeys or suitable authenticators, revocable token lifecycles, and clear device recovery. Biometrics and attestation are scoped signals and controls; the backend remains the authority that verifies tokens and makes final access decisions.
