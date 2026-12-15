# Phishing-resistant authenticator

> **Chapter:** Phishing defense  
> **Topic:** Phishing-resistant authenticator

A **phishing-resistant authenticator** is an authentication method designed to prevent attackers from capturing reusable login proof when tricking users into visiting a spoofed site or relaying a login session through an intermediary server. The core principle is that authentication proof is bound to the intended relying party (RP), origin, or authentication channel, rather than relying solely on a secret a user could type into any website.

Passkeys and security keys based on FIDO2/WebAuthn are common examples. When a user authenticates at the genuine website, the authenticator signs a challenge bound to the RP ID; the browser supplies the page's origin; the server verifies the signature, challenge, RP ID hash, and protocol conditions. A phishing site on another domain cannot ask the authenticator to create a valid assertion for the real RP. Certificate-based authentication can also be phishing-resistant when the private key is used in properly configured mutual TLS or channel-bound protocols.

Not every method involving two factors, one-time codes, or push notifications is phishing-resistant. SMS OTP, email OTP, TOTP, and standard push approvals can be phished or relayed in real time. Effective protection also depends on enrollment, recovery, the verifier, domain/origin hygiene, key management, devices, and how the application consumes authentication results.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting passwords, MFA, passkeys, certificates, tokens, sessions, SSO, and recovery. The focus is understanding RP-binding mechanisms, selecting appropriate authenticators, performing proper protocol validation, and maintaining commensurate assurance across the entire identity lifecycle.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain phishing-resistant authentication and distinguish it from standard MFA.
2. Describe how FIDO2/WebAuthn binds assertions to RP ID, origin, and challenge.
3. Distinguish synced passkeys, device-bound passkeys, and physical security keys.
4. Explain user presence, user verification, authenticator data, and assertion signatures.
5. Identify why SMS OTP, email OTP, TOTP, and standard push can be relayed/phished.
6. Evaluate certificate-based authentication and conditions required to bind private keys to the right service.
7. Design enrollment, authentication, step-up, recovery, and revocation for phishing-resistant authenticators.
8. Validate tokens/assertions and authentication context before creating sessions or granting access.
9. Build threat models and test plans against lookalike domains, reverse proxy phishing, and credential relay.

## 2. What Does Phishing-Resistant Authentication Solve?

Phishing often tricks users into entering passwords, OTPs, or credentials on an attacker-controlled website. Some attacks use a reverse proxy to forward requests to the real website, capturing cookies or tokens after the user completes MFA. Because the user interacts with a site resembling the real service, secret-based methods can be tricked into supplying valid proof.

A phishing-resistant authenticator produces proof dependent on the identity of the RP or authentication channel. Users do not have to visually spot fake domains on every single login; the browser and authenticator participate in enforcing technical bindings.

### 2.1. Protection Goals

- Prevent credentials or assertions for the real RP from being generated for a fake domain;
- Reduce the attacker's ability to relay challenges/responses via an intermediary proxy;
- Prevent passwords or OTPs from being harvested and replayed on the real service;
- Support strong authentication for administrators and sensitive actions;
- Reduce reliance on users' ability to spot counterfeit UIs.

### 2.2. What This Method Does Not Solve on Its Own

Phishing resistance does not independently prevent:

- Malware or attackers controlling the user's device;
- Session cookies stolen after sign-in;
- XSS vulnerabilities or authorization flaws in the real application;
- Users being tricked into approving an action on the real application;
- Weak account recovery or social engineering of the helpdesk;
- Unauthorized passkey enrollment when an attacker already holds a session;
- Compromise of the endpoint or RP server.

Therefore, it must be combined with session protection, endpoint security, authorization, recovery controls, and behavioral monitoring.

## 3. Distinguishing Phishing-Resistant from MFA

MFA describes combining multiple authentication factors or methods. Phishing resistance describes the ability to resist an attacker tricking the user into supplying proof for a fake RP. The two concepts are related but not synonymous.

| Method | Can be used as MFA? | Phishing resistance |
| --- | --- | --- |
| Password alone | No | No |
| Password + SMS OTP | Yes | No; OTP can be relayed or SIM-swapped |
| Password + email OTP | Yes | No; mailbox and code can be phished |
| Password + TOTP | Yes | No; TOTP codes can be proxy-phished in real time |
| Standard push approval | Yes | Not by default; vulnerable to push fatigue or social engineering |
| Push with number matching/context | Yes | Reduces some risks, not equivalent to FIDO/WebAuthn by default |
| Passkey/WebAuthn | Can be passwordless or combined with a local activation factor | Phishing-resistant via RP/origin binding |
| FIDO2 security key | Yes | Phishing-resistant via RP binding |
| Client certificate over mutual TLS | Yes | Can be phishing-resistant when private key, TLS endpoint, and mapping are properly bound |

### 3.1. One-Time Codes Can Still Be Phished

"One-time" only means the code is designed not to be reused under rules or time windows. It does not mean the code is bound to the real domain. An attacker can open a real login session server-side, prompt the victim to enter TOTP on a fake site, and immediately forward the code.

### 3.2. Push Does Not Automatically Resist Phishing

"Approve sign-in?" prompts can be spammed until the user taps approve. Number matching and contextual display mitigate push fatigue, yet one must still evaluate how the device verifies the transaction and whether the response is bound to the right RP/session.

## 4. Trust Model: RP, Browser, and Authenticator

In WebAuthn, three components cooperate:

- **Relying Party (RP):** the website/service registering credentials and verifying assertions;
- **Browser/User Agent:** enforces the page's origin and communicates with the authenticator;
- **Authenticator:** holds the private key and generates signatures for challenges scoped to the RP.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as RP server
    participant A as Authenticator
    U->>B: Open real website
    B->>R: Start sign-in
    R-->>B: Challenge and RP configuration
    B->>A: Request authentication for RP ID
    A->>A: Verify user presence/verification
    A-->>B: Signed assertion
    B->>R: Submit assertion and client data
    R->>R: Verify challenge, origin, RP ID hash, and signature
    R-->>B: Authentication successful
~~~

The private key is never sent to the website. The server stores the public key and necessary credential metadata. The browser derives the origin from the page context and the authenticator signs assertions for the valid RP ID.

### 4.1. Why Can a Fake Domain Not Use the Real Domain's Passkey?

A passkey is registered to a specific RP ID, such as the service's domain. When a fake page on another domain invokes WebAuthn, the browser prevents that page from using credentials belonging to the real RP. The authenticator also embeds the RP ID hash in authenticator data; the RP server verifies this value.

An attacker can build an identical-looking page, yet cannot via UI alone compel the authenticator to sign an assertion for the real RP ID from a fake origin.

### 4.2. Origin and RP ID

Origin consists of scheme, host, and port per the browser security model. RP ID is typically the current domain or an allowed parent domain per WebAuthn rules; it is not an arbitrary URL. The server must configure an exact RP ID and origin allowlist, avoiding accepting origins broader than necessary.

Never use arbitrary domain wildcards. If multiple subdomains share an RP ID, understand the trust boundary: compromising one subdomain can increase risk for other applications sharing the RP ID scope.

## 5. FIDO2, WebAuthn, and CTAP

**FIDO2** is a suite of public-key authentication technologies. Two primary components:

- **WebAuthn:** the API and protocol between websites/browsers and authenticators;
- **CTAP (Client to Authenticator Protocol):** communication between client/platform and roaming authenticators such as security keys.

Authenticators can be integrated into the device (platform authenticator) or external hardware (roaming authenticator).

### 5.1. Platform Authenticator

A platform authenticator resides in or is managed by the device, such as OS key protection mechanisms. Users can activate it with biometrics or a local PIN. The private key is protected by hardware/secure environments according to platform capabilities.

### 5.2. Roaming Authenticator

Physical security keys can connect via USB, NFC, or BLE depending on the device. Users carry the key across multiple machines. This is useful for administrators or environments requiring separate backup keys.

### 5.3. Role of PIN and Biometrics

PINs/biometrics are typically used to unlock or activate the local authenticator. Biometric data is not sent to the RP like a password; the authenticator signals user verification status via a flag. Protection quality depends on device implementation, secure hardware, and platform policy.

## 6. Passkeys: Synced and Device-Bound

A passkey is a public-key credential managed so users can sign in without typing a password. Passkeys can sync across devices through a platform ecosystem or remain bound to a single authenticator/device.

### 6.1. Synced Passkeys

Synced passkeys can be securely synchronized through a platform provider's account. The benefit is that if a user replaces or loses a device, they can still use another synced device. Assurance depends on sync account security, encryption mechanisms, recovery, and trusted devices.

Do not assume all synced passkeys offer identical hardware protection or device binding across platforms. Evaluate the ecosystem's threat model and policy.

### 6.2. Device-Bound Credentials

Device-bound credentials store private keys without user-recoverable syncing to other devices. They suit strictly managed environments, yet increase lockout risk if a device is damaged or lost. Backup options and recovery procedures are necessary.

### 6.3. Backup Security Keys

For sensitive accounts, register at least two security keys or one primary passkey plus a backup key. Backup keys should be stored separately and tested periodically. Remove lost keys at the RP even when the private key cannot be wiped remotely from the device.

## 7. User Presence and User Verification

WebAuthn distinguishes two concepts:

- **User presence (UP):** an action proving a user is present, such as touching a security key;
- **User verification (UV):** the authenticator locally verifies the user via PIN, biometrics, or device-supported methods.

UP alone does not prove the person touching the key is the account owner. UV increases assurance that the user passed local verification. The RP can require UV based on sensitivity level.

### 7.1. UV Is Not Identity Proofing

UV indicates the authenticator verified the device user locally. It does not prove legal identity, job title, or tenant membership. Those require separate enrollment/identity proofing and authorization.

### 7.2. Do Not Over-Interpret Biometrics

The RP typically receives only a UV flag, not fingerprint/facial templates. Never infer that the device used a specific biometric modality if the protocol does not supply that proof.

## 8. WebAuthn Registration: Secure Enrollment

Registration binds a public key credential to an account and RP. This is a sensitive operation because an attacker could add their own credential if they already hijacked a session.

### 8.1. Registration Flow

1. User signs in with an existing, sufficiently trusted method.
2. RP checks account state and requires re-authentication/step-up if policy dictates.
3. RP generates a random challenge, stores a transaction with a TTL, and binds it to the account/session.
4. Browser calls the WebAuthn API with the RP ID and user context.
5. Authenticator creates a key pair; the private key stays on the authenticator.
6. Browser sends the attestation/registration response to the RP.
7. RP validates challenge, origin, RP ID hash, flags, and data structure.
8. RP verifies the credential ID is not bound to another principal per policy.
9. RP stores the credential ID, public key, and necessary metadata.
10. RP notifies the user and writes an audit record.

### 8.2. Attestation

Attestation can provide authenticator model/provenance information per format and policy. Not every application needs attestation; many consumer passkeys use `none` or anonymized attestation to reduce device tracking.

Attestation does not by itself prove user identity. If requiring managed authenticators, define attestation trust anchors, metadata, privacy impact, and handling for unrecognized devices.

### 8.3. Preventing Enrollment Hijacking

- Require re-authentication with an existing factor;
- Do not allow a new passkey to self-verify adding itself;
- Bind challenges to account, session, origin, and purpose;
- Send notifications to pre-registered channels;
- Maintain auditing and a way to revoke newly added credentials;
- For privileged accounts, consider approvals or cooldowns.

## 9. WebAuthn Authentication: Assertion and Validation

During sign-in, the RP generates a fresh challenge. The authenticator signs data bound to the RP and challenge; the server verifies the signature using the stored public key.

### 9.1. Key Components

- **challenge:** random, single-use value with TTL;
- **clientDataJSON:** contains `type`, `challenge`, `origin`, and client data;
- **authenticatorData:** contains RP ID hash, flags, and sign counter/extension data;
- **signature:** signature produced by the credential's private key;
- **credential ID:** identifies the corresponding credential public key;
- **userHandle:** can help identify the account in discoverable credential flows.

### 9.2. Checks the Server Must Enforce

1. Challenge matches a pending transaction and has not been used;
2. `type` is `webauthn.get` for an assertion;
3. Origin is in an exact allowlist;
4. RP ID hash matches the configured RP ID;
5. Signature is valid under the registered public key;
6. User presence and user verification satisfy policy;
7. Credential ID belongs to the appropriate account/principal;
8. Transaction is unexpired, unconsumed, and bound to the right session/client;
9. Sign counter or metadata is handled according to authenticator characteristics.

Sign counters may not increment as expected on certain synced passkeys or distributed authenticators. Do not use the counter as the sole indicator to conclude cloning; understand device profiles and apply other checks.

### 9.3. Do Not Check Signatures Alone

A valid signature with the wrong challenge, wrong origin, or mismatched RP ID hash must still be rejected. Signature validation is only one part of protocol verification.

## 10. Certificate-Based Authentication

Certificate-based authentication can resist phishing when the client proves possession of a private key over a channel bound to the right server/service.

### 10.1. Mutual TLS

In mutual TLS (mTLS), the server requests a client certificate during the TLS handshake. The client signs handshake data using the corresponding private key. This proof is bound to the TLS connection to a server with a specific certificate/hostname; a phishing website on another hostname cannot simply receive a certificate assertion meant for the real hostname if trust and hostname verification are configured properly.

### 10.2. Protection Conditions

- Client private key is protected in a smart card, TPM, HSM, or appropriate keystore;
- Server verifies certificate chain up to configured trust anchors;
- Verify hostname/server identity and TLS handshake;
- Validate EKU, key usage, subject/SAN, and mapping to principal;
- Maintain certificate expiry, CRL/OCSP, or revocation policy processes;
- Disallow certificates from untrusted CAs;
- Protect private keys from export or duplication when policy requires.

### 10.3. Smart Card/PIV

Smart cards can hold private keys and require a local PIN for signing operations. They are useful in enterprise or administrative environments. However, certificate enrollment, PIN resets, card issuance, and revocation require trustworthy PKI workflows.

### 10.4. Limitations

Certificate-based authentication does not automatically guarantee every login page resists phishing. If an app exports private keys as files, uses an unbound challenge, accepts arbitrary CAs, or skips hostname validation, protection weakens. Evaluate protocol integration and browser/client behavior carefully.

## 11. Comparing Phishing-Resistant Authenticators

| Characteristic | Passkey/WebAuthn | Security key | Certificate/mTLS |
| --- | --- | --- | --- |
| RP/service binding | RP ID and origin | RP ID and origin | TLS server identity/channel |
| Private key | Authenticator/platform | Physical device | Smart card, TPM, HSM, or keystore |
| User verification | UV can be required | Depends on key and config | PIN/smart card policy can be used |
| Phishing resistance | Yes when implemented properly | Yes when implemented properly | Yes when mTLS/channel binding is right |
| Recovery | Synced passkeys or backup factors | Backup keys and replacement flow | Re-issue certificate/key via PKI |
| Operations | Browser/platform support | Key distribution and management | PKI, CA, revocation, client config |

Select methods based on users, devices, assurance levels, operational capability, and recovery. No single authenticator fits every environment.

## 12. AiTM Attacks and Credential Relay

Adversary-in-the-middle (AiTM) phishing places a proxy between the user and the real website. The user interacts with the attacker's domain; the proxy forwards requests to the real service and returns responses. With passwords and OTPs, the attacker can capture details or relay codes within their validity window, then grab session cookies.

### 12.1. Why Can TOTP Be Relayed?

TOTP is computed from a secret and time. The code is not bound to the real domain or a specific transaction. If the victim enters the code into the proxy while still valid, the attacker can forward it to the real website.

### 12.2. Why Does WebAuthn Resist Relay Better?

The browser only permits legitimate pages to invoke WebAuthn for allowed RP IDs. The authenticator generates an assertion containing RP-bound data; the RP checks origin and challenge. A proxy on another domain cannot compel a genuine passkey to generate a valid assertion for the attacker's origin.

### 12.3. Remaining Risks

- An attacker controlling the browser/endpoint can manipulate the session post-authentication;
- XSS on the real origin can execute actions within the session;
- Users can be tricked into approving transactions inside the real application;
- Session tokens stolen after issuance;
- Weak enrollment or recovery allowing an attacker's credential to be added.

Therefore, phishing-resistant login must accompany session protection, CSP/XSS controls, authorization, and transaction confirmation.

## 13. Secure RP and Domain Deployment

Phishing resistance relies on domain/origin configuration and the verifier:

- Serve authentication exclusively over HTTPS;
- Configure the narrowest RP ID matching the architecture;
- Maintain exact origin allowlists by scheme/host/port;
- Never accept arbitrary client-supplied origins;
- Verify RP ID hash and challenge server-side;
- Protect subdomains sharing an RP ID against takeover;
- Do not route WebAuthn callbacks through undesigned intermediary domains;
- Keep staging/test environments separate from production RP IDs as needed.

### 13.1. Subdomains and Shared RP IDs

If the RP ID is a parent domain, eligible subdomains can share credentials within that scope. This is convenient across multiple applications, yet widens the trust boundary. One compromised subdomain increases risk for other applications sharing the RP ID.

Share an RP ID only with clear architectural justification, subdomain governance, and strict origin checks. Never treat sharing a registrable domain as reason enough for all subdomains to trust each other.

### 13.2. Domain Migration

When changing domains, existing passkeys do not automatically migrate to the new RP ID. Plan migration carefully: keep the old domain secure during transition, authenticate users, enroll new credentials for the new RP ID, and revoke old credentials when appropriate. Do not redirect the old domain to the new domain and assume RP binding shifts automatically.

## 14. Authentication Context and OIDC/SAML

In federated identity systems, the RP needs to know which method and assurance level the IdP used. Tokens/assertions must be protocol-validated, and claims interpreted strictly per configured contracts.

### 14.1. OIDC

OIDC can provide:

- **acr:** authentication context class;
- **amr:** reported authentication methods;
- **auth_time:** time of authentication;
- Parameters like `max_age` or `acr_values` depending on OP capabilities.

RPs should not blindly infer that any `amr` containing "mfa" means phishing-resistant. Establish explicit mappings between the OP, `acr`/`amr`, and internal policy; validate issuer, audience, signature, `nonce`, and timestamps before trusting claims.

### 14.2. SAML

SAML assertions can carry `AuthnContextClassRef` and `AuthnInstant`. The SP must know which context URIs signify phishing-resistant methods per agreement with the IdP. Do not accept a context string merely because its name sounds strong.

### 14.3. RP Remains Responsible for Authorization

The IdP authenticates the user, yet the RP still checks account state, tenant membership, resource ownership, and current permissions. Phishing-resistant authentication does not automatically grant administrative privileges.

## 15. Enrollment, Recovery, and Lifecycle

A system that resists phishing at login yet permits attackers to add credentials through a weak flow can still be compromised.

### 15.1. Enrollment

- Require re-authentication with an existing credential;
- Require step-up for sensitive actions;
- Bind challenges to account, session, origin, and purpose;
- Notify when a new authenticator is added;
- Display credential/device labels so users can recognize them;
- Provide individual credential revocation;
- Never let support add passkeys based solely on an email.

### 15.2. Recovery

Recovery must carry assurance commensurate with login. If phishing-resistant passkeys are primary, email/SMS-only recovery becomes a weak link. Consider backup security keys, recovery codes, identity proofing, or dual-control helpdesk procedures.

### 15.3. Revocation

When a device is lost or suspected compromised, the RP must immediately revoke the credential ID server-side and handle related sessions/tokens. The RP cannot remotely wipe private keys from the device; users may need to delete the credential from their authenticator or sync ecosystem.

### 15.4. Account Lifecycle

When an employee leaves the organization, revoke passkey registrations, certificates, sessions, tokens, API keys, and memberships per policy. Do not merely disable the password if other authentication methods remain active.

## 16. Step-Up for Sensitive Operations

Phishing-resistant authenticators are particularly valuable for:

- Adding/removing authenticators or recovery factors;
- Changing email, phone number, or password;
- Granting administrative roles;
- Creating API keys or certificates;
- Exporting sensitive data;
- Approving payments or irreversible actions;
- Linking/unlinking IdPs.

The RP can require recent authentication or a specific assurance level. Upon receiving the result, the server must check `auth_time`, `acr`/`amr`, or verified WebAuthn status; never simply trust a client reporting "MFA complete".

Step-up results should bind to subject, session, purpose, resource/transaction, and TTL. One authentication to add a passkey must not automatically authorize granting admin roles or exporting data.

## 17. Session Protection After Phishing-Resistant Login

Phishing-resistant authentication reduces credential harvesting via fake domains, yet post-login sessions can still be stolen.

### 17.1. Cookies and Tokens

- Session cookies must use Secure, HttpOnly, and appropriate SameSite;
- Never place access/refresh tokens in URLs;
- Protect tokens in client storage;
- Enforce CSRF protection on state-changing requests;
- Implement TTLs, rotation, and revocation;
- Revoke sessions upon detecting compromise;
- Restrict permissions of newly created post-recovery sessions.

### 17.2. XSS and Endpoint Compromise

WebAuthn does not replace CSP, output encoding, dependency security, or endpoint protection. XSS on the real origin can execute requests using the user's session. Malware can manipulate browsers or steal data after sign-in.

### 17.3. Transaction Confirmation

For sensitive transactions, display the details to confirm and bind the challenge to the transaction. If recipient, amount, or resource changes after confirmation, issue a new challenge. Requiring a passkey without binding transaction details does not protect against all transaction manipulation.

## 18. Architecture Example: School Admin Portal

An administrative portal holds student records and grades. The organization requires staff to use passkeys or security keys; admin accounts require user verification.

~~~mermaid
flowchart TD
    U["Staff member"] --> B["Browser on device"]
    B --> W["WebAuthn API"]
    W --> A["Platform authenticator / Security key"]
    A -->|"Challenge-signed assertion"| B
    B --> R["RP authentication service"]
    R --> V["Verify origin, RP ID hash, challenge, signature, UV"]
    V --> S["Create session"]
    S --> P["Authorization policy"]
    P --> D["Tenant, role, resource checks"]
    D --> X["Portal / API"]
    X --> L["Audit and monitoring"]
~~~

### 18.1. Sign-In

1. Browser opens the portal's official domain over HTTPS.
2. RP generates a random challenge and transaction with TTL.
3. Authenticator enforces user verification per policy.
4. Browser sends assertion to server.
5. Server validates challenge, origin, RP ID hash, signature, credential, and UV.
6. Server maps credential to principal, verifies active account, and creates session.
7. Authorization service verifies tenant membership and current role.

### 18.2. Granting Admin Roles

When staff request an admin role, the system requires step-up via passkey/security key with UV, independent approval, and JIT expiration. Role assignments are audited and APIs verify current permissions.

### 18.3. Lost Security Key

The user uses a backup passkey or an appropriately assured recovery flow. Admin revokes the lost credential ID, revokes related sessions if necessary, notifies, and enrolls a new key. Email alone must never bypass policy.

## 19. WebAuthn Assertion Verification Pseudocode

~~~text
verify_webauthn_assertion(response, transaction, credential):
    require transaction.status == PENDING
    require now < transaction.expires_at
    require transaction.purpose == AUTHENTICATION

    client_data = parse_client_data_with_size_limits(response.client_data)
    require client_data.type == "webauthn.get"
    require client_data.challenge == transaction.challenge
    require client_data.origin in configured_origin_allowlist

    auth_data = parse_authenticator_data(response.authenticator_data)
    require auth_data.rp_id_hash == sha256(configured_rp_id)
    require auth_data.user_present == true
    if transaction.requires_user_verification:
        require auth_data.user_verified == true

    require response.credential_id == credential.id
    verify_signature(
        credential.public_key,
        auth_data || sha256(response.client_data)
        || response.signature
    )

    atomically_consume(transaction)
    return verified_principal(credential.account)
~~~

This is conceptual pseudocode, not a complete library implementation. A vetted WebAuthn library must properly handle full CBOR/COSE parsing, extensions, attestation/assertion formats, algorithms, backup flags, counter semantics, and parser errors.

## 20. Testing Phishing-Resistant Authenticators

Test in staging with test RP IDs, origins, authenticators, and accounts. Never use production credentials.

| Category | Scenario | Expected result |
| --- | --- | --- |
| Valid origin | Assertion from exact origin | Verified if all other checks pass |
| Lookalike domain | Fake page on different domain requests real RP passkey | Browser does not provide real RP credentials |
| Wrong origin | `clientData` origin not in allowlist | Server rejects |
| Wrong RP ID | RP ID hash mismatch | Server rejects |
| Challenge mismatch | Assertion uses old/wrong challenge | Server rejects |
| Replay | Resubmit consumed assertion/transaction | Server rejects |
| Signature tampering | Modified authenticator data or signature | Server rejects |
| Missing UP | Assertion lacks user presence when required by policy | Server rejects |
| Missing UV | Action requires UV but flag is absent | Server rejects |
| Wrong credential | Credential ID belongs to another account | Server rejects |
| Enrollment hijack | Regular session attempts to add new passkey | Requires re-authentication/step-up |
| Subdomain trust | Unpermitted subdomain origin | Server rejects |
| Domain migration | Old passkey used for new RP ID | Not automatically accepted; runs migration flow |
| Synced passkey | Credential synced across devices per policy | Verifies right RP and account |
| Certificate | Client cert from untrusted CA | TLS/client auth rejects |
| Certificate revoked | Cert is revoked | Relying party rejects per revocation policy |
| AiTM proxy | Password/TOTP relayed in simulation test | Weak method detected; WebAuthn assertion invalid on fake origin |
| Session theft | Cookie copied after login | Session controls/revocation mitigate; do not assume passkeys stop this |
| Recovery bypass | Email alone tries to replace passkey | Cannot bypass recovery policy |
| Step-up purpose | Proof for add-passkey used to export data | Rejected due to purpose mismatch |
| Authorization | Valid passkey but user lacks role | Authentication succeeds; authorization DENY |
| Logging | Debug/trace enabled | Never logs private keys, tokens, or sensitive data |

### 20.1. Security Invariants

- Assertions are valid only for the exact RP ID, origin, challenge, and credential;
- Server verifies signatures and flags per policy, not merely decoding responses;
- Challenges are consumed once;
- User verification is enforced for actions requiring that assurance level;
- Enrollment/recovery are never weaker than login policy;
- Certificate trust and revocation are verified accurately;
- Phishing-resistant authentication does not automatically grant roles or resource access;
- Sessions still require independent TTLs, revocation, and protection.

## 21. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling SMS/TOTP phishing-resistant | Attackers relay codes in real time | Use FIDO/WebAuthn or proper channel-bound mechanisms |
| Checking only WebAuthn signature | Assertions with wrong origin/challenge slip through if checks are missing | Verify full RP ID, origin, challenge, and flags |
| Overly broad RP ID | Expands trust across many subdomains | Choose narrow RP ID and manage subdomains |
| Not requiring UV for sensitive actions | User presence only when policy demands local verification | Set `userVerification` required |
| Treating attestation as identity proofing | Confuses device provenance with user identity | Separate authenticator attestation from identity proofing |
| Skipping step-up when adding passkeys | Hijacked session can install attacker credential | Re-authentication, purpose binding, and notifications |
| Email-only recovery | Mailbox takeover bypasses passkeys | Independent recovery factors and commensurate assurance |
| Not revoking lost credentials | RP still accepts assertions from old keys | Revoke credential ID server-side |
| Ignoring session protection | Stolen post-login cookies remain usable | Cookie hardening, TTL, rotation, and revocation |
| Trusting `acr`/`amr` without mapping | RP misjudges IdP assurance | Explicit context contract and token/assertion validation |
| Skipping hostname/CA checks on certs | Client certs accepted across wrong trust boundaries | Proper mTLS and PKI validation |

## 22. Production Checklist

1. **Threat model:** Does the method resist phishing/relay at the intended RP, or merely add an OTP?
2. **RP identity:** Are RP ID, origins, and HTTPS narrowly and accurately configured?
3. **Subdomains:** Have shared RP IDs and subdomain takeover risks been assessed?
4. **Authenticator:** Are platform, synced passkeys, or security keys aligned with user/device policy?
5. **User verification:** Do sensitive actions require UV?
6. **Registration:** Does enrollment enforce re-authentication, challenge binding, and notifications?
7. **Assertion:** Does the server verify type, challenge, origin, RP ID hash, signature, credential, and flags?
8. **Key lifecycle:** Are public keys/credential IDs stored and revoked individually, and private keys protected on authenticators?
9. **Certificates:** Are CA, chain, hostname, EKU, revocation, and private key protection complete?
10. **Federation:** Are `acr`/`amr`/`AuthnContext` mapped per contract with the IdP?
11. **Step-up:** Are proofs bound to subject, session, purpose, resource, and TTL?
12. **Session:** Do cookies/tokens enforce hardening, expiry, rotation, and revocation?
13. **Recovery:** Are backup authenticators/recovery flows strong enough without creating bypasses?
14. **Account lifecycle:** Do offboarding and device loss revoke related credentials/sessions/tokens?
15. **Authorization:** Does authentication avoid automatically granting tenant memberships or roles?
16. **Operations:** Are auditing, monitoring, key rotation, domain migration, and support procedures in place?
17. **Testing:** Have lookalike origin, replay, wrong RP ID, missing UV, enrollment hijack, and recovery bypass been tested?

## 23. Scenario Exercise

A company deploys password + TOTP MFA for all staff. An admin group is repeatedly hit by reverse proxy phishing; attackers capture passwords, TOTP within the validity window, and session cookies. The company plans to migrate to passkeys, intending to share an RP ID across all subdomains, allow the helpdesk to add new passkeys via corporate email alone, and keep existing sessions alive after changing authenticators.

**Requirements:**

1. Identify at least **eight risks** across the current MFA, domain design, enrollment, recovery, and session lifecycle.
2. Design WebAuthn deployment for the admin portal with appropriate RP ID/origins.
3. Specify when user verification is required and define backup methods.
4. Design passkey enrollment with re-authentication, auditing, and notifications.
5. Propose a recovery/helpdesk flow that does not turn email into a bypass path.
6. Define how sessions/tokens are handled after changing authenticators or suspected compromise.
7. Write tests for lookalike domains, wrong origin, RP ID mismatch, replay, enrollment hijack, and recovery bypass.

**Reference guidance:** TOTP does not resist relay; RP ID should not exceed the necessary trust boundary; helpdesk requires proofing/dual control; adding passkeys requires step-up; revoke old credentials and sessions per policy; server performs full assertion verification and separate authorization.

## 24. Key Takeaways

- **Phishing-resistant authenticators** bind authentication proof to the right RP/origin or protected channel, making relay from fake domains difficult or impossible to forge into valid assertions.
- FIDO2/WebAuthn passkeys and security keys are common examples; certificates/mTLS can resist phishing when private keys and TLS server identities are properly bound.
- MFA does not automatically imply phishing resistance. SMS OTP, email OTP, TOTP, and standard push can be phished or relayed.
- WebAuthn requires checking challenge, origin, RP ID hash, signature, credential ID, and user presence/verification per policy.
- User verification is local verification by the authenticator; it is not identity proofing and does not grant permissions.
- Enrollment, recovery, and helpdesk must carry commensurate assurance; if weaker than login, they become bypass paths.
- Phishing-resistant login does not prevent all session theft, XSS, malware, or authorization flaws; sessions and applications still require separate protections.

A strong phishing-resistant system does not merely pick a strong authenticator. It also ensures **the right RP is authenticated, the right credential is registered, the right assertion is verified, and every enrollment, recovery, session, and authorization path preserves trust boundaries**.
