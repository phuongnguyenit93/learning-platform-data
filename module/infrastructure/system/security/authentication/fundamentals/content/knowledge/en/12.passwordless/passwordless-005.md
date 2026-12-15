# Device-bound credential — Credentials bound to a device

A user can sign in without entering a password by using a cryptographic key held inside a device or authenticator. The server sends a random challenge; the device signs the challenge with a private key; the server verifies the signature using the registered public key. If the private key is generated and kept on a specific device and cannot by design be exported or synced to another device, you have a **device-bound credential**.

For example, an employee registers a passkey on a corporate laptop equipped with a TPM or Secure Enclave. The private key is protected in hardware; at login, the user unlocks the authenticator with a PIN or local biometrics. The server receives only the signed assertion and verifies it against the stored public key. If the laptop is lost, an administrator can revoke that device's credential and require the employee to enroll a new credential on a replacement machine.

Within the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, device-bound credentials are an implementation approach for passwordless authentication and stronger phishing resistance. They connect directly to passkeys/WebAuthn, hardware keys, device certificates, trust boundaries, workload identity, credential lifecycle, revocation, and account recovery. You must understand clearly what the credential proves, which device holds the key, and how far the system can trust the device's state.

## 1. What is a device-bound credential?

A **credential** is data or a key used as authentication proof for a subject. With asymmetric credentials, the device holds the private key while the server holds the public key and metadata linking the credential to an account or workload. In the device-bound model, the private key is generated and protected on a specific authenticator, and the design prevents exporting or syncing that private key to other devices.

The term "device-bound" is used in different senses across products. Sometimes it refers to a key tied to a device's hardware; other times it refers to a credential tied to a physical authenticator such as a USB/NFC security key. Therefore, specify clearly whether the credential is bound to a **host machine, endpoint device, hardware security module, or authenticator**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Device-bound credential** | Credential generated and kept on a specific device/authenticator with no mechanism to sync the private key to other devices | Non-backup-eligible passkey stored in Secure Enclave or a TPM-backed authenticator |
| **Synced / multi-device passkey** | Credential that can be securely synced across devices in a provider's ecosystem | Passkey synced via an OS account or password manager |
| **Roaming authenticator** | External authenticator usable across multiple hosts or computers while the private key stays inside the authenticator | USB/NFC FIDO2 security key |
| **Platform authenticator** | Authenticator built into the device or operating system | Windows Hello, Secure Enclave, Android platform authenticator |
| **Hardware-backed key** | Key generated/held in secure hardware such as TPM, Secure Enclave, or dedicated security silicon | Private key is non-exportable in plaintext under the hardware protection model |
| **Device identity / device posture** | Information about the device, management state, or integrity of the device | Device certificate, MDM compliance state, TPM attestation |

These concepts can overlap, yet they are not synonymous. A hardware security key is a roaming authenticator: it can be plugged into many computers even though the credential remains bound to that physical key. Conversely, a synced passkey can appear on multiple devices and is not strictly device-bound, even though the key is encrypted and protected inside the sync ecosystem.

### What does device-bound NOT prove automatically?

- It does not by itself prove legal identity or the real name of the person holding the device.
- It does not prove the entire operating system, application, or device is free of malware.
- It does not prove the user is authorized for every operation after sign-in.
- It does not guarantee the device was not stolen, unlocked improperly, or used while a session remained active.
- It does not guarantee every platform provides identical resistance to key extraction; protection strength depends on hardware, firmware, configuration, and supply chain.

Thus, a device-bound credential is **proof of key control** within a defined trust model. Drawing further conclusions about device state requires separate attestation or device management mechanisms.

## 2. Why bind credentials to a device?

Passwords are secrets that users can type into spoofed sites, reuse across services, or expose via phishing and credential stuffing. Device-bound credentials use asymmetric cryptography: the private key never goes to the server; at each authentication, the authenticator signs a fresh challenge. With properly implemented WebAuthn, assertions bind to the RP ID and origin, preventing a phishing site on another domain from reusing the real RP's credential.

Binding keys to a device brings several additional benefits:

1. **Reduced credential copyability:** the private key resides in hardware or a protected enclave, making extraction harder than copying a secret from a file.
2. **Reduced phishing:** passkeys/WebAuthn produce proof bound to the RP/origin; users do not enter passwords or OTPs onto web pages.
3. **Reduced replay:** signatures cover fresh, expiring, single-use challenges; old assertions fail on new transactions.
4. **Device-scoped lifecycle control:** organizations can tie credentials to managed devices and revoke a credential when a device is lost or untrusted.
5. **Strong authentication support:** hardware can enforce a PIN or local biometrics before allowing private-key usage.

In trade, users can lose sign-in access if the device or authenticator breaks or goes missing. Organizations need replacement devices, backup credentials, or strong recovery. If recovery is weaker than primary login, attackers can bypass every benefit of device-bound keys.

## 3. Common implementation models

### 3.1. Non-synced passkeys/WebAuthn

In WebAuthn, the browser/app calls the authenticator to create a credential for a Relying Party (RP). The authenticator generates a key pair; the server receives and stores the credential ID and public key. At authentication, the server issues a challenge; the authenticator signs data containing the challenge and RP context; the server verifies the signature and protocol bindings.

A **device-bound** passkey typically exhibits these characteristics:

- The private key is generated and held on a specific authenticator.
- The credential is not flagged as eligible for backup/syncing to other authenticators.
- When the device is lost, the user needs another credential or recovery to enroll a new credential.
- Removing the credential on the server makes the server stop accepting that credential ID; it does not necessarily erase the physical private key from the device.

WebAuthn includes flags in authenticator data regarding backup capability. The **BE (Backup Eligibility)** flag indicates whether the credential is eligible for backup; the **BS (Backup State)** flag reports current backup status as asserted by the authenticator. A device-bound credential typically has `BE=0`; a synced credential typically has `BE=1`. Servers should evaluate these flags per specification and policy rather than guessing from product names or user agents. These flags do not by themselves prove the device is safe or uncompromised.

### 3.2. Hardware security keys

A FIDO2/WebAuthn security key is an external authenticator connecting over USB, NFC, or BLE depending on the device. Credentials live inside the key; users may need to touch the key or enter a PIN to confirm. The key works across many computers while the private key stays inside the physical device.

This model fits employees, administrators, or users needing credentials independent of a laptop. You must plan for lost keys, broken keys, multiple backup keys, and revocation workflows. Even when one key holds credentials for many accounts/RPs, each credential remains scoped to its RP per protocol; physical key possession must never imply blanket access across all services.

### 3.3. On-device hardware keys: TPM, Secure Enclave, and Android Keystore

Modern devices can provide protected key storage:

| Technology | Common role | Notes |
| --- | --- | --- |
| **TPM** | Generates/holds keys and performs cryptographic operations in hardware; may support measurement/attestation | Assurance depends on TPM version, firmware, policy, and OS usage |
| **Secure Enclave** | Hardware-protected key region and crypto processor on compatible Apple devices | Do not infer full system integrity solely because a key lives in Secure Enclave |
| **Android Keystore / StrongBox** | Key management API; depending on the device, backed by TEE or dedicated secure hardware | Verify security level and attestation per policy; never assume every device has StrongBox |
| **Windows Hello / platform authenticator** | Uses local unlock methods and built-in authenticator to produce proof | Distinguish local unlock from server-side authentication decisions and device management posture |

Hardware-generated keys resist extraction better than file-based keys, yet applications must still verify signatures, identity, expiration, and credential status. Attestation, when available, is supplementary evidence about the authenticator or key-creation environment, not an absolute guarantee that the device is currently uncompromised.

### 3.4. Device certificates and mTLS

In enterprise or service-to-service environments, devices or workloads can be issued X.509 certificates. Private keys reside in a TPM, secure element, or keystore; during an mTLS handshake, the client proves possession of the private key. The server verifies the CA chain, validity period, extended key usage, Subject Alternative Name (SAN), trust domain, and revocation status per policy.

A device certificate can identify a managed device or workload, but it does not by itself prove who the human operator is. If a request acts on behalf of a user, the application must still authenticate the user and enforce corresponding authorization. Also distinguish a **device certificate** (device identity) from a **user certificate** (human identity under PKI policy).

## 4. Registration and authentication flows for device-bound passkeys

### 4.1. Credential registration

Before registering, the system must verify the account and permission to add an authentication method. Never let an unauthenticated session or one backed only by a weak password freely attach new authenticators to a sensitive account.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Server / RP
    participant A as On-device Authenticator
    U->>B: Choose to register passkey
    B->>S: Request registration options + authenticated session
    S->>S: Verify subject, permissions, step-up, and create challenge
    S-->>B: Challenge + RP ID + user handle + options
    B->>A: Create credential for RP
    A->>A: Generate key pair and protect private key
    A-->>B: Attestation / credential response
    B->>S: Send registration response
    S->>S: Verify challenge, origin, RP ID, attestation per policy
    S->>S: Store credential ID, public key, subject, and metadata
    S-->>B: Registration succeeded
```

Key control steps:

1. The server generates a strong, short-lived random challenge bound to the session, subject, RP ID, and `REGISTER_CREDENTIAL` action.
2. The browser calls the WebAuthn API; the authenticator creates the credential and returns the credential ID, public key, and attestation/authenticator data.
3. The server uses a maintained WebAuthn library to verify challenge, origin, RP ID hash, client data/authenticator data structure, and policy-mandated attributes.
4. If attestation is required, the server verifies it against published formats and trust policies. If not required, the server must still verify core WebAuthn properties and bind the public key to the right subject.
5. The server stores the new credential record, status, creation time, authenticator type, and relevant flags, and sends a notification about the newly added authentication method.

**Never store passkey private keys on the server.** The server stores the public key and metadata needed to verify assertions. Also never use a client-supplied `userId` to decide which account owns the credential; the subject must come from the verified session.

### 4.2. Authenticating with a registered credential

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server / RP
    participant A as Authenticator
    B->>S: Start sign-in
    S->>S: Create single-use challenge, store transaction
    S-->>B: Challenge + RP ID + allowCredentials if applicable
    B->>A: Request assertion
    A->>A: Confirm user presence/verification per policy
    A-->>B: Signed assertion
    B->>S: Assertion + transaction ID
    S->>S: Look up public key by credential ID
    S->>S: Verify challenge, signature, origin, RP ID, flags
    S->>S: Check credential/account state
    S-->>B: Success and issue fresh session if valid
```

The server must verify at least:

- The challenge matches the pending transaction, is unexpired, and has not been consumed.
- `origin` is in the allowed origin list; RP ID hash matches the expected RP ID.
- The signature is valid under the registered public key for that credential ID, with an acceptable algorithm and key type.
- User Presence (UP) and User Verification (UV) satisfy policy. UV may be a PIN, biometrics, or another local method; the server receives verification flags, never raw biometric data.
- The credential is `ACTIVE` and unrevoked; both account and tenant remain permitted to sign in.
- BE/BS flags and authenticator info are evaluated per policy if the application must distinguish syncable credentials from device-bound ones.

The signature counter can serve as a signal to detect cloned credentials on certain authenticators, but it is not a reliable anti-cloning mechanism across all cases. Some authenticators do not maintain a monotonically increasing counter; synced credentials may keep counter at 0 or behave differently from single devices. Do not reject legitimate users merely because a counter did not increment if the authenticator type does not guarantee monotonicity; treat the counter as a contextual signal per specification and threat model.

## 5. Attestation: what do you learn about the authenticator?

**Attestation** in WebAuthn can provide evidence of the provenance or model of the authenticator that generated a credential, depending on format and policy. Attestation can help organizations restrict enrollment to approved authenticators, subject to clear limits:

- Attestation does not by itself verify the user's legal identity.
- Attestation does not guarantee the device is malware-free or that the OS was not compromised after registration.
- Attestation can raise privacy concerns because certain types include model identifiers or data that can correlate devices.
- Attestation is not always available or appropriate; many consumer services have no need to collect detailed attestation.
- Trust metadata, root certificates, and acceptance policies must be managed, updated, and reviewed across vendor lifecycles.

In enterprise settings, you may require attestation or device compliance when granting access to sensitive data. Still, keep concerns separate: **credential authentication** proves authority to use a key; **device attestation/posture** provides evidence about device provenance or state; **authorization** decides whether resource access is allowed.

### TPM quotes and device state

A TPM can produce a quote signed by an attestation key containing PCR measurements per policy. A verifier can compare measurements against a baseline to assess certain boot-chain properties. This differs from a WebAuthn assertion: a quote attests platform state, whereas an assertion proves possession of an RP credential. Never interpret a TPM quote as proving the entire application is safe; measurement scope, reference values, and measurement timing must all be defined.

## 6. Trust boundaries and threat model

Device-bound credentials change which secret needs protection, but they do not eliminate all attack surfaces.

| Boundary | Threat | Control |
| --- | --- | --- |
| User <-> device | Someone else uses an unlocked device; social engineering to enroll a new key | PIN/UV, screen lock, re-authentication before enrollment, new-credential alerts |
| App <-> authenticator | Wrong RP/origin check, challenge replay, buggy verifier library | Standard WebAuthn library, origin/RP ID allowlists, single-use challenges, and flag checks |
| Software <-> secure hardware | Malware drives signing APIs even without extracting the key | OS patching, hardening, device posture/attestation where needed, least privilege |
| Device <-> server | Network interception, spoofed endpoints, broken TLS | Strict hostname TLS, certificate validation, mTLS on appropriate channels |
| Server <-> credential store | Public key tampering or credential remapped to another subject | Database access controls, change auditing, transactions, administrative privilege separation |
| Credential <-> account recovery | Attacker exploits weak recovery to enroll their own credential | Assurance-matched recovery, alerts, cooldowns/risk reviews, and revocation |
| Device <-> sync ecosystem | Credential gets backed up/synced even when assumed device-bound | Inspect BE/BS flags and platform policies; communicate clearly to users |
| Device <-> enterprise admin | Device is lost or employee leaves organization | Inventory, MDM/IdP lifecycle, credential and certificate revocation |

### Attack scenarios to consider

1. **Lost or stolen device:** an attacker holds the device without knowing the PIN or passing user verification. If the device is unlocked or an active session persists, risk remains.
2. **Malware controlling the device:** malware can invoke authenticator APIs or act inside the user's session even when the private key is non-exportable.
3. **Unauthorized credential registration:** an attacker hijacks an existing session and adds their own passkey; the new credential is valid cryptographically yet violates owner intent.
4. **Recovery bypass:** an attacker cannot steal the hardware key, so they exploit weak email/phone or customer support workflows to recover the account and register a new key.
5. **Server-side mapping attack:** a bug mapping credential ID -> subject allows an assertion from account A to create a session for B.
6. **Attestation trust compromise:** mismanaged trust anchors or metadata cause the server to accept unapproved authenticators.
7. **Device replacement/ownership transfer:** a device is sold, loaned, or reassigned while old credentials and sessions remain active.

## 7. Comparing device-bound and synced passkeys

No single choice is optimal for every user. Device-bound limits credential copying or syncing, whereas synced passkeys reduce user lockout when a single device is lost.

| Criterion | Device-bound credential | Synced / multi-device passkey |
| --- | --- | --- |
| Private key | Held on the creating authenticator/device by design | Can be securely synced across devices in an ecosystem |
| Cross-device usability | Usually requires separate credentials or re-enrollment | Usable across synced devices or cross-device flows |
| Device-loss risk | Can lose sign-in access if no backup exists | Recoverable via the sync ecosystem; depends on sync account security |
| Enterprise control scope | Easier to bind to specific devices and managed-device policies | Depends on sync platform, backup policies, and personal/enterprise controls |
| Phishing resistance | WebAuthn still binds RP/origin; device-bound is not the sole source of this | WebAuthn also resists phishing; syncing does not break origin binding |
| Operations | Requires inventory, backups, revocation, and device-replacement workflows | Requires understanding sync provider, sync account protection, and backup status |
| Best fit | Privileged accounts, tightly managed devices, non-exportable key mandates | General consumers needing multi-device convenience and smoother recovery |

Device-bound is not automatically safer in every setting. Without reliable recovery, users get locked out or employees try to circumvent policy. When synced passkeys are protected by an ecosystem with strong authentication and proper encryption, they can be a solid choice for many scenarios. Choose according to your threat model and operational capacity.

## 8. Device-bound credential lifecycle

### 8.1. Enrollment and approval

- Verify the account and require an appropriately assured session for registration; require step-up before adding credentials to sensitive accounts.
- Bind challenges to subject, tenant, action, and expiration; consume challenges once.
- If managed devices are required, check MDM/attestation state from trusted sources against device policy; never accept client-sent `isManaged=true`.
- Store public key, credential ID, authenticator metadata, registration timestamp, status, and friendly label (e.g., "Work Laptop") while avoiding excessive data collection.
- Notify the account owner and write audit logs to detect unexpected enrollments.

### 8.2. Usage and device evaluation

At each authentication, the server verifies the assertion and credential state. In enterprise applications, you can also check device posture (still managed, disk encrypted, OS supported) before granting access. Posture checks must carry timestamp, source, and freshness TTL; stale device status must not persist indefinitely. When posture fails, request remediation or limit access rather than automatically deleting the credential.

### 8.3. Device loss, replacement, and revocation

When a user reports a lost device:

1. Verify the requester via a backup credential or appropriately assured recovery.
2. Identify the exact lost credential ID and device; avoid needlessly revoking all of the user's credentials.
3. Transition the credential to `REVOKED` server-side; reject any new assertions from it.
4. Revoke or evaluate sessions/refresh tokens originated from that device per policy and risk.
5. If a device certificate exists, revoke it at the CA/verifier and update device trust status.
6. Enroll a new credential on the replacement device via standard enrollment; record audit logs and send notifications.

Removing the credential server-side is the critical cutoff step. Never assume the server can wipe the private key from an offline device. If the device reconnects, device management may remote-wipe data per policy, but that is a supplementary administrative control that may fail.

### 8.4. Synchronizing revocation with sessions and permissions

A valid assertion may already have minted a session cookie or access token before the device was reported lost. Therefore, track relationships among `credential_id`, sessions, refresh tokens, and accounts:

- Record the authentication method/credential used in authentication events or session metadata when needed for investigation and selective revocation.
- Revoke sessions created from the lost credential if policy requires; when account compromise is suspected, revoke all sessions.
- Self-contained access tokens may stay valid until `exp` if APIs do not check status. Use short TTLs, introspection, account/session state checks, or suitable revocation mechanisms.
- When an account is locked or deleted, do not revoke only passkeys—also handle other credentials, tokens, sessions, and sign-in links.

## 9. Recovery: never let backups be weaker than primary keys

Device-bound credentials trade portability for stronger key control. Consequently, **recovery is part of the security model**, not an afterthought.

### Recovery options

| Option | Benefit | Risks / prerequisites |
| --- | --- | --- |
| Backup credential on a second device | Alternative method when primary device is lost | Must protect and inventory the backup device; avoid single failure mode losing both |
| Backup hardware security key | Isolated from primary device and storable safely | Needs physical safekeeping, PIN, and revocation if lost |
| Recovery codes | Works when authenticators are lost | Codes must have high entropy, be single-use, stored safely, and unphished |
| Enterprise IdP / help desk | Supports organizationally verified workflows | Requires identity verification, separation of duties, audits, anti-social-engineering, and approvals |
| Synced passkeys | Can recover via ecosystem account | Sync account security enters the trust boundary; needs strong provider MFA and recovery |

Never allow recovery via email or SMS alone if the account requires high phishing resistance. If a recovery workflow bypasses a device-bound credential via an easily social-engineered support call, attackers will target the help desk instead of breaking hardware keys.

### Recommended recovery workflow

1. Intake the request and identify the target subject/account without over-disclosing information.
2. Verify the requester via a backup credential or risk-assessed recovery workflow; require extra approvals for privileged accounts.
3. Log the event, timestamp, approver, and verified evidence; avoid storing unnecessary secret data.
4. Revoke the lost device's credential and risky sessions; consider cooldowns and notifications to previously verified channels.
5. Enroll a new credential via standard flow; ask the user to review active credentials.
6. Monitor post-recovery sign-ins and account changes; provide a reporting path if the user did not initiate the action.

## 10. Pseudocode: verifying assertions and mapping the right subject

The example below shows server-side verification ordering. This is **Java pseudocode** and does not replace a vetted WebAuthn library or authentication protocol implementation.

```java
LoginResult finishPasskeyLogin(String transactionId, Assertion assertion) {
    // Challenge must be stored server-side, short-lived, and single-use.
    PendingLogin tx = pendingLogins.consumeOnce(transactionId);
    if (tx == null || tx.isExpired(clock.instant())) return DENY;

    RegisteredCredential credential = credentials.findById(
        assertion.credentialId()
    );
    if (credential == null || credential.state() != ACTIVE) return DENY;

    // Never accept subject/tenant from request body.
    if (!credential.tenantId().equals(tx.expectedTenantId())) return DENY;
    if (tx.expectedSubjectId() != null
            && !credential.subjectId().equals(tx.expectedSubjectId())) {
        return DENY;
    }

    WebAuthnResult verified = webAuthnLibrary.verifyAssertion(
        assertion,
        credential.publicKey(),
        tx.challenge(),
        tx.expectedOrigin(),
        tx.expectedRpId(),
        tx.requireUserVerification()
    );
    if (!verified.isValid()) return DENY;

    Account account = accounts.findActive(
        credential.tenantId(), credential.subjectId()
    );
    if (account == null) return DENY;

    // Evaluate BE/BS, attestation metadata, and device posture
    // per policy; never treat them as absolute trust.
    if (!policy.acceptsCredential(credential, verified, tx)) return DENY;

    Session session = sessions.createNew(
        credential.subjectId(), credential.tenantId(),
        verified.authenticatedAt(), "webauthn", credential.id()
    );
    return issueSecureSessionCookie(session);
}
```

Implementation guarantees to enforce:

- `consumeOnce` must be atomic so two requests cannot reuse one challenge to mint multiple unintended sessions.
- The WebAuthn library must validate client data, authenticator data, signature, RP ID hash, origin, and flags per policy.
- Credential ID must resolve to the exact record and subject; never look up solely by email or username.
- Account/credential state must be checked close to session issuance to avoid races with revocation.
- New sessions need fresh IDs, TTLs, and revocation support; never issue a session if persisting session state fails.
- If device posture is evaluated, results must come from an authenticated, fresh source; never trust client-asserted metadata.

## 11. Selecting policies by risk level

| Scenario | Recommended design direction | Why |
| --- | --- | --- |
| General consumer users | Syncable passkeys or platform authenticators; user-friendly yet protected recovery | Reduces phishing and lowers lockout risk across device upgrades |
| Administrative accounts | Device-bound passkey or hardware security key, backup credential, step-up, and approved recovery | Limits key copying and protects high-impact operations |
| Employees on corporate devices | Device-bound credentials combined with MDM/device posture and HR lifecycle revocation | Ties access to managed devices |
| Workloads/services | mTLS or workload identity with protected keys, short-lived certs/tokens, and narrow audience | Avoids static passwords in images or long-lived environment variables |
| Shared devices/kiosks | Per-user authentication and short sessions; avoid leaving personal credentials cached uncontrollably | Reduces risk of the next user reusing prior sessions or authenticators |
| High device-loss environments | Multiple backup credentials, inventory, remote disablement, controlled help-desk workflows | Minimizes downtime without opening weak recovery paths |

Do not mandate a single device or authenticator type for every user if the product cannot support it. Policies should specify target assurance and qualifying methods while clearly explaining accepted devices and replacement steps upon loss.

## 12. Security testing device-bound credentials

| Scenario | Expected result |
| --- | --- |
| Assertion created for a different origin | Server rejects due to origin/RP ID mismatch |
| Stale or already-used challenge | Server rejects replay |
| Credential is `REVOKED` yet signature is valid | Server rejects credential |
| Client sends `userId` differing from credential subject | Never creates session for client-supplied user ID |
| Credential lacks required UV | Rejected when policy mandates user verification |
| Credential has `BE=1` under a device-bound-only (`BE=0`) policy | Rejected or another method required per policy; never infer from platform name |
| Device lost and reported for revocation | Credential rejected; related sessions/tokens handled per policy |
| Hijacked session attempts to register a new passkey | Enrollment requires step-up; generates audit/alert and enables remediation |
| Attestation missing or outside trust policy | Enforces policy accurately: reject or allow unattested if permitted by model |
| Counter fails to increment on non-monotonic authenticator | Never conclude cloning from counter alone; handle per authenticator type and other signals |
| Device sold/reprovisioned | Old credentials and sessions revoked; device data wiped per procedure |
| Recovery via help desk | Verification, approval, and auditing aligned with risk; never rely solely on easily hijacked email |
| Private key non-exportable yet malware controls device | Testing demonstrates device binding does not replace endpoint protection/posture |
| Sign-in on a different device | Succeeds only via separate credential, synced passkey, or permitted recovery; never assume device-bound keys roam automatically |

### Practice scenario

An organization requires all administrators to use passkeys. The security team wants passkeys to work only on managed laptops and not sync to personal devices. When a laptop is lost, staff need emergency access to handle incidents. Currently, the help desk only needs confirmation from a corporate email to delete old credentials and enroll a new key.

**Task:** propose a credential and recovery model satisfying both account protection and operational continuity.

**Solution guide:**

1. Use device-bound credentials on approved platform authenticators or hardware security keys; inspect WebAuthn credential properties, and require attestation/device compliance if the threat model demands it.
2. Issue at least one securely stored backup authenticator or a multi-party-approved recovery process for privileged accounts.
3. On laptop loss, revoke the credential ID and sessions/tokens from that device; invalidate its device certificate/MDM identity if present.
4. Help desk must not rely on email alone. Verify requesters via an independent method, check HR/device management records, enforce approval and auditing, and apply cooldowns/alerts where appropriate.
5. New devices must undergo standard enrollment, compliance checks, fresh credential generation, and owner notification.
6. Test attacker email compromise, active sessions, offline devices, and emergency recovery requests.

## 13. Self-check questions

1. **How does a device-bound credential differ from a synced passkey?** Device-bound keeps the private key in a specific authenticator/device without syncing by design; synced passkeys can be backed up or used across devices via a sync ecosystem.
2. **Can a hardware security key work across multiple computers while still being a hardware-bound authenticator?** Yes. The key can roam across computers while the private key stays inside the physical device.
3. **What does attestation prove?** It can provide evidence of authenticator type or provenance under a trust policy; it does not by itself prove who the user is or that the device is currently malware-free.
4. **Why must origin and RP ID be checked when authenticating passkeys?** To bind the assertion to the exact relying party, preventing a phishing site on another origin from using proof against the real RP.
5. **Does revoking a credential on the server delete the private key from an offline device?** No. The server stops accepting the credential; remote wiping is a separate management mechanism and may fail while offline.
6. **Why must recovery provide assurance commensurate with primary login?** Because if recovery is weak, attackers can bypass device-bound credentials by hijacking the recovery channel or social-engineering the help desk.

**Key takeaway:** Device-bound credentials prove control over a key held inside a specific authenticator/device, reducing copyability and enabling phishing-resistant authentication when protocols like WebAuthn are used properly. Secure design still requires **origin verification, device protection, controlled enrollment, scoped attestation, session/token revocation, and strong recovery**. Binding a key to a device is one part of the trust model, not a guarantee that the whole device or user is always safe.
