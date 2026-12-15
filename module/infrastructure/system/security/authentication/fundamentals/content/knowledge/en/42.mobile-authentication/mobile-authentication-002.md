# Device binding — Linking devices to accounts and authentication sessions

## 1. What is device binding?

**Device binding** is the process of associating a device or a cryptographic key generated on a device with an account, application, or authentication session. Once bound, the server can require the device to prove control over the corresponding private key before permitting certain operations. The goal is to recognize a registered device and reduce the risk of an adversary merely copying a password or token and using it from another device.

For example, a user logs into a banking app using a passkey. The app generates a private/public key pair inside the operating system's secure storage. The server stores the public key alongside the account and a binding identifier. On subsequent visits, the server sends a challenge; the app asks the device to sign the challenge using the private key. The server verifies the signature and binding status before proceeding.

Within the **Mobile authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, device binding connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to understand the trust boundaries across the app, OS, key-protection hardware, server, and user, while defending against phishing, replay, device spoofing, and login abuse.

**Device binding does not by itself prove that the person holding the device is the account owner.** It proves that a party controls the bound key or authenticator, within the limits of what the system can trust. Users still require appropriate authentication, and applications still require per-action authorization.

## 2. How does device binding differ from device fingerprinting?

These two concepts are frequently confused:

| Concept | How it works | Security value and limitations |
| --- | --- | --- |
| **Device binding** | Associates an account with a cryptographic key/credential on the device; the device proves possession of the private key. | Provides verifiable cryptographic proof; depends on key protection, enrollment, and revocation state. |
| **Device fingerprinting** | Combines signals such as model, OS, browser, IP, fonts, or environment attributes to form a recognition marker. | Probabilistic signal only; mutable, spoofable, non-unique, and carries privacy risks. |
| **Device attestation** | Platform provides evidence about the app/device/key under an attestation mechanism. | Can increase confidence in the environment or key provenance; does not conclusively prove user identity or absence of compromise. |
| **Device posture** | Evaluates device management and security state, such as OS version or MDM policy. | Useful for risk policies if the posture source is verified; does not replace user authentication. |

Do not use fingerprints as a sole security identity key. IP, user agent, model, screen size, or advertising ID can change and do not prove control of a secret. Cryptographic key-based device binding is stronger, but still requires checking credential status, account status, and policy.

## 3. What problems does device binding solve?

A properly designed binding can help:

- Prove a request originates from the party holding the registered private key.
- Reduce the risk of a copied bearer token being used on another device, if the token or request is bound to the key.
- Recognize registered devices to enforce policies or reduce sign-in friction.
- Support re-verification prior to sensitive actions.
- Manage a device inventory and revoke keys when a device is lost.
- Distinguish personal devices, corporate devices, and workloads per policy.

Device binding does not by itself solve:

- Passwords phished before the device was bound.
- Malware controlling a legitimate app or device to sign requests on an attacker's behalf.
- Users tricked into approving operations on a registered device.
- Weak recovery allowing an attacker to bind their own device.
- Old sessions/tokens remaining valid after a binding is revoked.
- Privilege abuse inside the app after successful authentication.

Therefore, binding is one component of authentication architecture, not a replacement for MFA, authorization, session management, or incident response.

## 4. Trust boundary model

A device binding flow typically involves the user, mobile app, OS, key-protection hardware, and server:

~~~mermaid
flowchart LR
    U["User"]
    APP["Mobile app"]
    OS["OS keystore<br/>Keychain / Keystore"]
    HW["Secure hardware<br/>if available"]
    API["Binding API / Identity server"]
    DB[("Credential registry<br/>public key + status")]
    RP["Resource server"]
    U <--> APP
    APP <--> OS
    OS <--> HW
    APP <--> API
    API <--> DB
    APP -->|"Proof-of-possession request"| RP
    RP <--> DB
~~~

The mobile app orchestrates operations but should not read or export the private key. The OS provides key management APIs; secure hardware can execute signing inside a protected boundary. The server generates challenges, verifies proofs, and stores binding state.

Boundaries to evaluate:

- **App process:** can be instrumented, debugged, hooked, or controlled on a compromised device.
- **OS keystore:** protects keys according to platform capability and configuration; not every key is hardware-backed.
- **Secure hardware:** raises the difficulty of key extraction, but does not stop malware from requesting signatures while the device is active.
- **Network:** requests and responses must be protected by TLS; proofs must bind to the exact request.
- **Server registry:** is the authoritative source for public keys, status, owners, and policy.
- **User interaction:** users must understand when they are enrolling a device or approving a sensitive action.

Never trust a self-asserted binding flag like `trusted_device=true` sent by the app. The server must independently verify the proof and look up credential status.

## 5. Components of a device binding

A binding record may contain:

| Field | Purpose |
| --- | --- |
| Binding ID | Unique binding record identifier on the server. |
| Principal/subject | Account or identity owning the binding. |
| Tenant | Organizational scope in multi-tenant systems. |
| Credential/key ID | Selects the registered public key or credential. |
| Public key | Verifies proof-of-possession signatures. |
| Key algorithm/parameters | Specifies permitted algorithms and key types. |
| Platform/app metadata | Minimal necessary OS, app version, and app identifier. |
| Attestation reference | Attestation results or metadata if used by policy. |
| Created/last-used time | Supports lifecycle management and investigation. |
| Status/version | Pending, active, suspended, revoked, or replaced. |
| Risk/policy labels | Policy classifications, not absolute claims about the device. |

Never store private keys on the server. Never store raw biometric data. Minimize device metadata to avoid building an excessive user-tracking store.

## 6. Key generation on mobile devices

Apps should generate key pairs using platform cryptographic APIs and key stores rather than generating private keys manually and storing them in app files, preferences, or databases.

### Android

Android Keystore enables apps to generate and use keys whose private key material may not be exportable from the key management environment. Depending on device and configuration, keys may be protected by a software-backed keystore, Trusted Execution Environment (TEE), or StrongBox. Apps must inspect the actual security level rather than assuming every device has secure hardware.

Points to consider:

- Choose algorithms and key sizes supported by both platform and server.
- Explicitly set key purpose, digest, and padding allowlists.
- Configure user authentication requirements if policy requires user unlock for signing.
- Handle key invalidation on biometric/PIN changes according to the key policy.
- If attestation is needed, verify the certificate chain and security properties on the server per policy.
- Never export private keys or log key material in logs or crash reports.

### iOS

Apps can use Keychain and Secure Enclave for platform-supported key types. Secure Enclave can generate and use private keys that the app cannot read directly. Keychain access control can require a passcode or user presence/biometrics per policy.

Points to consider:

- Select an appropriate key type and access control.
- Consider `ThisDeviceOnly` when credentials should not migrate across backups/restores.
- Handle cases where keys become unavailable after passcode changes, biometric changes, or device changes.
- Distinguish keys used for device binding from ecosystem-managed passkeys/WebAuthn credentials.
- Do not treat Face ID/Touch ID as data sent to the server; biometric verification occurs locally, and only operation authorization is reflected via authenticator behavior.

### Not all keys are hardware-backed

Older devices, emulators, OS configurations, or differing APIs can provide different levels of protection. The server must receive and evaluate attestation/security levels if required by policy; absent proof, apply lower assurance or reject actions requiring hardware-protected devices.

Do not infer hardware backing solely from device model, OS version, or a client-reported flag.

## 7. Device binding enrollment process

A reference enrollment flow:

1. The user signs in with an existing method and completes step-up if required by policy.
2. The app asks the server to create an enrollment transaction bound to principal, tenant, session, purpose, and expiry.
3. The server returns a random challenge along with transaction details.
4. The app asks the OS keystore to generate a key pair; the private key stays in appropriate storage.
5. The app submits the public key, key metadata, and attestation if policy requires.
6. The server validates the transaction, challenge, app/platform evidence, and enrollment permissions.
7. The server stores the public key in a `pending` state.
8. The app signs the challenge or a possession-confirmation nonce using the private key.
9. The server verifies the proof, consumes the challenge, and activates the binding atomically.
10. The server notifies that a new device has been linked.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Mobile app
    participant K as OS keystore
    participant S as Binding server
    U->>A: Select link device
    A->>S: Start enrollment after step-up
    S-->>A: Transaction ID + challenge
    A->>K: Generate key pair
    K-->>A: Public key + key reference
    A->>S: Public key + metadata/attestation
    S->>S: Validate transaction and policy
    S-->>A: Possession-confirmation challenge
    A->>K: Sign challenge
    K-->>A: Signature
    A->>S: Proof-of-possession
    S->>S: Verify and consume challenge
    S->>S: Activate binding
    S-->>A: Binding active
~~~

Do not activate simply because the app submitted a public key. The server must verify that the sender controls the corresponding private key and that the transaction remains valid.

## 8. Challenges and proof-of-possession

Challenges must be generated via a CSPRNG, unpredictable, short-lived, and single-use. They should be bound to:

- Specific binding enrollment or request.
- Principal and tenant.
- Verified session.
- Purpose: enroll, authenticate, approve action, or recover.
- Intended audience/server.
- Expiration and transaction state.

Proof should cover the challenge alongside critical context. For example:

~~~text
proof_payload =
    protocol_version
    || challenge
    || transaction_id
    || principal_reference
    || tenant_reference
    || audience
    || purpose
    || timestamp

signature = Sign(device_private_key, proof_payload)
~~~

The server verifies the signature using the registered or pending-enrollment public key, then consumes the challenge atomically. Never accept the same challenge twice. Never allow the client to alter `purpose` or `audience` after the server has created the transaction.

In real requests, use explicit canonicalization and avoid placing unnecessary personal data inside signed payloads. Challenges need not remain secret once issued; their value lies in unpredictability, single-use semantics, and transaction binding.

## 9. Authenticating requests with a bound key

After enrollment, the server can require the app to sign requests or fresh challenges to prove possession. Proof-of-possession can cover:

- Key ID and binding ID.
- Session or token reference.
- HTTP method and canonical path.
- Body hash.
- Audience/resource.
- Sequence number or nonce.
- Timestamp.
- Purpose/action.

~~~text
canonical_request =
    key_id
    || binding_id
    || session_id
    || sequence_number
    || timestamp
    || method
    || canonical_path
    || audience
    || SHA256(body)

proof = Sign(device_private_key, canonical_request)
~~~

The server verifies the signature, credential status, timestamp/nonce/sequence, and authorization before processing. If sequence numbers are used, replay state must be persisted and updated atomically. If nonces are used, each nonce must be consumed once. Do not merely check the signature and accept the same request indefinitely.

## 10. Device binding and token/session binding

Bearer access tokens can be used by any party holding the token if the resource server accepts them. Device binding can add proof-of-possession to reduce the risk of plain token copying.

Implementation approaches include:

- **DPoP:** the client creates a proof JWT with its private key for requests/tokens per the DPoP profile; the server verifies the proof, method, URI, time, `jti`, and token binding.
- **mTLS-bound tokens:** tokens bound to a client certificate; better suited to certain workloads or environments with TLS client certificates.
- **Application-specific request signing:** the app signs requests with a registered key, using well-defined protocol canonicalization and replay defense.

Do not call a token device-bound merely because the app stores it in Keychain/Keystore. A token remains a bearer token if the resource server does not enforce the corresponding proof.

### Protecting the session

The app can keep the refresh token in OS secure storage and require a device-key proof when refreshing or calling APIs. The server must bind the token family to the binding/key ID and revoke it if the device is lost. Storing a token in secure storage alone does not stop malware from controlling the legitimate app to use the token.

## 11. Attestation: evidence about the app and device

Attestation is evidence generated by the platform or hardware to help the server assess key provenance, app instance, or environment state. Attestation is not synonymous with device binding, nor does it conclusively prove a device is uncompromised.

### Android

Android Key Attestation can supply an attestation certificate describing key properties and the key-generation environment. The server must verify the certificate chain, challenge, application identity, and security level per platform guidance, while handling root of trust, patch level, and device policies.

Google Play Integrity can provide verdicts on app/device integrity under its terms of service. Verdicts must be verified on the backend and interpreted under policy; never trust client-asserted payloads or cache verdicts indefinitely.

### Apple

App Attest allows the server to verify an app instance via keys and Apple's attestation/assertion mechanisms. DeviceCheck provides device-level signals for a different purpose. Use the proper APIs, verify challenges and assertions server-side, and manage counters/anti-replay per specification.

App Attest is not a universal certificate proving every hardware property of the device. It assists in evaluating app instances and integrity within the scope of the service provided.

### Safe usage

- Verify attestation on the backend, not only on the client.
- Check challenge freshness and prevent replay.
- Pin trust roots/metadata per platform guidance with a rotation process.
- Handle unsupported attestation per policy without self-promoting assurance.
- Avoid collecting more metadata than necessary.
- Define strategies for emulators, older devices, enterprise devices, and accessibility environments.
- Periodically update verifiers when platforms change chains, APIs, or semantics.

## 12. Device binding does not replace user authentication

A bound device can be borrowed, stolen, or remotely controlled. Successful signing by the app proves the private key could be used, but does not necessarily prove the user is present or intends the operation.

Combine with:

- Local user verification via PIN/biometrics to unlock signing operations.
- Passkey/WebAuthn with user verification per policy.
- Re-authentication/step-up for sensitive actions.
- Transaction confirmation clearly displaying data the user is about to approve.
- Risk-based authentication and session freshness.

Biometrics are typically verified locally by the OS/authenticator. The server does not need and should not receive raw fingerprint images or facial data. The server receives the authentication protocol output or a proof produced after local authorization succeeded.

Do not treat a phone unlock from hours ago as sufficient proof for every transaction. Policy may require fresh user verification or re-authentication.

## 13. Mobile OAuth/OIDC and device binding

Mobile apps are typically **public clients**: binaries installed on user devices cannot hold static client secrets like confidential servers. For OAuth/OIDC:

- Use Authorization Code Flow with PKCE.
- Perform sign-in through an external user-agent per native app guidance.
- Use registered redirect URIs and verify `state`/`nonce`.
- Do not embed a client secret in the app.
- Protect tokens in OS secure storage and minimize retention when appropriate.
- Use sender-constrained tokens or request signing if supported by server and SDK.
- Bind the binding to the exact issuer, client, audience, and account.

Device binding does not replace PKCE. PKCE protects the authorization code during the OAuth flow; device binding proves control over a registered key for specific requests or sessions. The two mechanisms address different risks.

Do not place access tokens or refresh tokens in URLs, clipboards, analytics, or logs. Do not use custom embedded WebViews to collect IdP passwords. If the app uses a BFF or intermediary backend, clearly define bindings across mobile, backend, and resource servers.

## 14. Device binding in multi-device and multi-tenant setups

An account may link multiple devices. Each device should have its own binding/key so it can be revoked independently:

| Design | Pros | Risks/trade-offs |
| --- | --- | --- |
| One key per device/app installation | Per-device revocation and auditing. | Requires inventory and lifecycle management. |
| One shared key across devices | Simpler rollout in some systems. | Hard to pinpoint compromised device; large blast radius. |
| One binding per tenant/client | Separates organizational and app scopes. | Requires strict tenant membership and audience checks. |

Never share keys across users, tenants, or production/staging environments. A Key ID is not a secret, but must be bound to the right owner and scope on the server.

### Device inventory

Device management interfaces may display:

- User-assigned device name.
- Platform and app version at a minimal necessary level.
- Time linked and last used.
- Active/suspended/revoked status.
- Associated sessions or credentials if permitted by policy.

Do not expose full public keys, attestation certificate chains, or sensitive metadata to regular users unnecessarily. Allow users to revoke lost devices via an independent verification method.

## 15. Lost devices, device replacement, and reinstalls

Device binding requires a clear lifecycle:

### Lost device

1. User reports the loss via a still-trusted session or recovery channel.
2. Server verifies the request and suspends/revokes the specific binding.
3. Invalidate caches or broadcast events to all verifiers.
4. Evaluate sessions, refresh tokens, and access tokens issued from that binding.
5. Notify via a previously verified channel.
6. User enrolls a new device via a recovery flow with sufficient assurance.

If the private key might have been exposed, revoke and generate a new key. Do not resume the old key just because the user found the phone.

### Device replacement

The new device generates a new key pair and performs a separate enrollment. Do not copy private keys from the old device via backup or QR if the architecture is not designed for key migration. Once the new device is active, the user can revoke the old binding.

### App reinstall

After uninstalling and reinstalling the app, keys may persist or disappear depending on platform, storage type, and backup policy. The app must check whether the key reference remains usable; if not, initiate re-enrollment. Do not treat a new installation ID as proof of the same device.

### Backup and migration

If keys are backed up or synced, platform semantics and threat models must be understood. For device-bound credentials, consider excluding backups or using non-migratable keys. For synced passkeys, that is a different credential model requiring appropriate policy; do not describe it as a private key existing solely on one device.

## 16. Suspending, revoking, and replacing bindings

Common states:

| Status | Verifier behavior |
| --- | --- |
| Pending | Authentication not yet accepted. |
| Active | Proof can be accepted if other checks pass. |
| Suspended | Temporarily reject proof; can resume after review. |
| Revoked | Permanently reject; requires new enrollment. |
| Replaced | Old binding superseded; do not reactivate automatically. |
| Expired | Rejected per expiration or policy. |

Suspension can be appropriate when a user reports a missing device and the organization needs further verification. If the private key is compromised, revocation is the right choice. Resumption requires evidence and risk-based approval; never let the client reactivate its own status.

When a binding is revoked, review:

- Pending challenges/authentication transactions.
- Sessions and refresh tokens tied to the binding.
- Sender-constrained access tokens or token families.
- API keys/certificates or credentials issued from the device.
- Account/tenant links established during the same timeframe.

Revoking a binding does not automatically invalidate already-issued bearer tokens if resource servers do not check status. Appropriate TTLs, introspection, denylists, or security epochs are required.

## 17. Attacks targeting device binding

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Binding hijack** | Attacker uses a weak session to register their public key on the victim's account. | Step-up, transaction binding, notification, and authorization checks. |
| **Private key extraction** | Malware/root exploit extracts key if exportable. | OS keystore, hardware-backed keys where needed, attestation checks. |
| **Authorized signing abuse** | Malware controls legitimate app to sign requests. | User verification, transaction confirmation, risk checks, action limits. |
| **Proof replay** | Attacker replays observed signature/challenge. | Single-use challenge/nonce/sequence, request binding, atomic consume. |
| **Device cloning** | Copying app data or key material to another device. | Non-exportable keys, policy attestation, per-installation keys. |
| **Root/jailbreak/instrumentation** | Runtime is hooked or controlled. | Integrity signals, risk policy, action limits, step-up; never treat detectors as infallible. |
| **Attestation replay** | Resubmitting an old attestation object. | Fresh challenges, backend verification, freshness/counter checks per spec. |
| **Token theft** | Bearer token extracted from storage or logs. | Secure storage, redaction, sender-constrained tokens, revocation. |
| **SIM swap/recovery abuse** | Attacker hijacks recovery channel to bind a new device. | Independent recovery assurance, cooldowns, notifications to old channels. |
| **Stale binding cache** | Node keeps trusting a revoked key. | Status versions, invalidation, TTLs, and propagation SLAs. |
| **Device sharing** | Another person uses an unlocked bound device. | Local user verification, session policies, and transaction confirmation. |
| **Privacy overcollection** | Collecting excessive fingerprints/attestation data. | Data minimization, retention limits, purpose limitation, access control. |

Root/jailbreak detection is only a risk signal. It can be bypassed and can also falsely flag legitimate devices. Never rely solely on a client-sent integrity flag.

## 18. Pseudocode: enrollment and proof verification

The following pseudocode illustrates conceptual check ordering and does not replace vetted keystore, attestation, or signature libraries:

~~~text
beginDeviceBinding(session):
    principal = requireActivePrincipal(session)
    require recentStepUpIfPolicyRequires(principal)

    tx = createOneTimeTransaction(
        principalId = principal.id,
        tenantId = principal.tenantId,
        sessionId = session.id,
        purpose = "device_binding_enroll",
        challenge = secureRandomChallenge(),
        expiresAt = shortExpiry()
    )
    return tx.publicOptions

completeDeviceBinding(txId, publicKey, keyMetadata, attestation, proof):
    tx = loadPendingTransaction(txId)
    require tx.status == "pending"
    require tx.notExpired
    require tx.sessionIsStillValid
    require tx.principalAndTenantStillMatch
    require publicKeyUsesAllowedAlgorithm(publicKey)
    require verifyAttestationIfRequired(attestation, tx.challenge)
    require verifyProofOfPossession(publicKey, tx.challenge, proof)

    atomically:
        consumeChallenge(tx)
        ensureKeyNotAlreadyBoundIllegitimately(publicKey)
        storeBinding(
            principal = tx.principalId,
            tenant = tx.tenantId,
            publicKey = publicKey,
            metadata = minimized(keyMetadata),
            status = "active"
        )
        markTransactionConsumed(tx)

    notifyAccountOwner("new device linked")
    return bindingCreated()

authorizeBoundRequest(request):
    binding = loadBinding(request.keyId)
    require binding.status == "active"
    require binding.principal == request.session.principal
    require binding.tenant == request.session.tenant
    require request.audience == configuredResource
    require verifyRequestProof(binding.publicKey, canonicalRequest(request))
    require atomicallyConsumeNonceOrSequence(binding, request)
    require currentAuthorizationAllows(binding.principal, request.action)
    return executeWithIdempotencyPolicy(request)
~~~

In real implementations:

- Never send private keys to the server or store them in app preferences.
- Challenges and proofs must bind the exact transaction, principal, tenant, purpose, and audience.
- Attestation is verified on the backend per trust configuration; never trust client-asserted verdicts.
- State transitions and challenge consumption must be atomic.
- Check binding status close to session/token creation or action commit.
- If a key becomes invalid after reinstall/OS update, require re-enrollment per recovery policy.

## 19. Practical scenario: binding a new device after losing a phone

A user has a mobile app bound to an old phone. The phone is lost during a business trip. The user has a backup passkey on a physical security key and wants to bind a new phone.

### Assessment

| Component | Status | Decision |
| --- | --- | --- |
| Old phone | Reported lost | Suspend binding and assess compromise. |
| Old private key | No longer under physical control | Revoke if exposure is possible; do not resume casually. |
| Backup passkey | Active | Use to verify recovery and sign in. |
| Old session | May still be active | Inspect and revoke per binding/session policy. |
| Refresh token | Stored on old phone | Revoke token family if takeover is suspected. |
| New phone | Unregistered | Generate a new key pair and run a separate enrollment. |

### Handling flow

1. User signs in with the backup passkey and completes step-up.
2. Server creates a new enrollment transaction bound to principal, tenant, and session.
3. App on the new phone generates a key pair in the OS keystore.
4. Server verifies the challenge, proof-of-possession, and attestation if policy requires.
5. The new binding is stored as `active` after atomically consuming the challenge.
6. The old binding is revoked; caches and verifiers receive the updated status.
7. Associated sessions/refresh tokens are revoked per incident policy.
8. User receives notification via a previously verified channel.

If the user has no backup passkey, account recovery with suitable assurance must be used. Do not allow simply installing the app on a new device and binding via weak email or SMS.

## 20. Testing device binding

| Scenario | Expected result |
| --- | --- |
| Enrollment with valid session/step-up | Pending transaction can be created. |
| Expired or already used challenge | Reject proof. |
| Public key submitted without proof-of-possession | Do not activate binding. |
| Invalid signature or tampered payload | Reject. |
| Proof belongs to different principal/tenant | Reject due to transaction binding mismatch. |
| Attestation wrong challenge or untrusted chain | Reject or assign lower assurance per policy. |
| Client sends `trusted=true` flag | Ignore; use only server-verified status. |
| Suspended/revoked binding | Reject proof even if signature is valid. |
| Two requests try to consume the same challenge | Only one request succeeds. |
| Replayed request proof | Reject via nonce/sequence state. |
| Device key not hardware-backed | Apply defined policy; do not assume high assurance. |
| App reinstall loses key | Require re-enrollment; do not auto-bind using installation ID. |
| Device backup/migration | Handle per key portability semantics; do not assume private keys are always device-bound. |
| Root/jailbreak signal | Risk policy evaluates; never rely on a single flag. |
| Binding revoked while cache still active | Invalidation/version/TTL limits stale acceptance window. |
| Bearer token stolen from storage | Revocation/rotation or sender-constrained policy limits reuse. |
| User biometrics change | Handle key invalidation per access-control policy; require recovery/re-enrollment if needed. |
| Notification service fails | Log and retry; do not transition binding to an incorrect state. |

### Operational and privacy testing

- Measure propagation delay from revocation to all verifiers.
- Test attestation chain/key rotation and platform API changes.
- Verify keys do not appear in backups/logs/crash reports outside policy.
- Test older devices, emulators, accessibility devices, and enterprise devices.
- Evaluate false-positive rates of root/jailbreak and integrity signals.
- Limit device metadata, retention, and inventory access permissions.
- Verify users can view and revoke bindings for lost devices.

## 21. Device binding design checklist

- [ ] Distinguish device binding, fingerprinting, attestation, and device posture.
- [ ] Define the threat model and actions requiring proof-of-possession.
- [ ] Generate device key pairs using the appropriate OS keystore/Keychain.
- [ ] Never export private keys or store keys in standard preferences/files.
- [ ] Evaluate hardware-backed security from actual evidence, not model assumptions.
- [ ] Enrollment requires session/step-up and a transaction bound to principal, tenant, purpose, challenge, and expiry.
- [ ] Verify proof-of-possession before activating the binding.
- [ ] Verify attestation on the backend with a policy for unsupported devices.
- [ ] Proof covers audience, purpose, session, and required request context.
- [ ] Prevent replay using nonces/sequences and atomic state updates.
- [ ] Isolate bindings/keys by device, tenant, client, and environment.
- [ ] Do not treat device binding as user authentication or authorization.
- [ ] If binding tokens, resource servers must actually enforce sender proofs.
- [ ] Manage device loss, reinstalls, migration, backups, suspension, revocation, and replacement.
- [ ] Revoke associated sessions/tokens per policy when a binding is compromised.
- [ ] Maintain cache invalidation, status versioning, and a propagation SLA.
- [ ] Minimize metadata and protect device privacy.
- [ ] Test root/jailbreak, key invalidation, replay, races, stale caches, and recovery.

## 22. Self-check questions

**Q1.** How does device binding differ from device fingerprinting?

**Hint:** Binding uses cryptographic keys and proof-of-possession; fingerprinting uses probabilistic signals that can change or be spoofed.

**Q2.** Why does device binding not by itself prove the person holding the phone is the account owner?

**Hint:** Devices can be borrowed, lost, or controlled by malware; separate user authentication/verification and authorization are required.

**Q3.** Why must the server verify proof-of-possession after receiving a public key?

**Hint:** Anyone can submit a public key. Proof demonstrates that the registering party controls the matching private key.

**Q4.** Do hardware-backed keys prevent malware from requesting signed requests?

**Hint:** Not completely. Private keys are harder to extract, but malware can still hijack the legitimate app to ask the device to sign while the key is unlocked.

**Q5.** Does attestation prove a device is completely secure?

**Hint:** No. Attestation provides evidence within the platform's scope; the server must verify freshness, trust chains, and policy while evaluating residual risk.

**Q6.** Does revoking a device binding automatically invalidate already-issued bearer tokens?

**Hint:** No. Token/session revocation policies or sender-constrained validation at the resource server are required.

**Q7.** Why should an app reinstall not automatically be treated as the same device?

**Hint:** Keys may be deleted or rotated; an installation ID is not cryptographic proof. Key usability checks or re-enrollment are needed.

## 23. Key takeaways

**Device binding links an account or session to a device-managed cryptographic key so the server can require proof-of-possession.** Secure design requires generating keys inside an appropriate OS keystore/Keychain, keeping private keys unreadable to the app, verifying challenges and proofs server-side, binding enrollments to the exact principal/tenant/session, and preventing replay via atomic nonce/sequence state. Attestation can supply supplemental evidence about the app or environment, but does not conclusively prove device safety or user presence. Device binding does not replace user authentication, authorization, or PKCE; the system must also manage device loss, reinstalls, migration, suspension/revocation, sessions/tokens, and privacy across the entire lifecycle.
