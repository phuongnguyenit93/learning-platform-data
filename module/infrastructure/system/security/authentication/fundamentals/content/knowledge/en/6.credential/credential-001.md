# What Is a Credential?

## 1. Concept and Role of a Credential

In system security, a **credential** is data, a secret, or cryptographic material used in a security mechanism to **prove a claim about identity or access rights**. A credential may be a password, a cryptographic key, registration data for an authenticator, a certificate accompanied by proof of possession of a private key, or a token accepted according to policy. A credential only has authentication meaning when there is a **verifier** and clear verification rules.

For example, a user enters a password for an account; the server compares it against the stored password verifier. In another flow, the browser asks a passkey to sign a challenge; the server uses the registered public key to verify the signature. These are two different ways of presenting evidence, yet both serve the same question: **did this request truly originate from a party authorized to use the authentication method bound to the account?**

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the credential topic serves as the foundation for understanding passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Those mechanisms must be designed together with trust boundaries and defenses against phishing, replay, and login abuse.

> **Core point:** A valid credential shows that the requester has satisfied a specific authentication check; it **does not automatically prove legal identity**, does not guarantee that the account has not been compromised, and **does not automatically grant permission** to act on every resource.

### Learning Objectives

After this lesson, learners can:

- Explain how a credential, an authenticator, and a verifier differ.
- Identify credentials in the form of shared secrets, asymmetric keys, one-time codes, and tokens.
- Distinguish between **identifier**, **authentication evidence**, **login session**, and **authorization decision**.
- Describe the lifecycle of issuing/enrolling, using, storing, changing, revoking, and recovering a credential.
- Analyze the risks of phishing, secret exposure, replay, credential stuffing, and session hijacking.
- Sketch a secure authentication flow for user accounts or machine systems.

## 2. Distinguishing Commonly Confused Concepts

| Term | Meaning | Example |
|---|---|---|
| **Identity** | The entity recognized by the system under an identifier or profile | An internal user with ID `user_42` |
| **Identifier** | A value used to point to the subject or account being referenced | Username, account ID, `iss + sub` |
| **Credential** | Material/evidence accepted by an authentication or authorization mechanism | Password; private key; certificate and proof-of-possession; API key |
| **Authenticator** | The means or component that a user possesses/controls to generate evidence | TOTP app, FIDO2 security key, passkey on a device |
| **Authentication** | The process of checking evidence to confirm a claim about identity | Verifying a password or a WebAuthn signature |
| **Verifier** | The component that verifies evidence according to a protocol | Login service, assertion verification system |
| **Assertion** | An authentication message generated during a single authentication event | WebAuthn assertion signing a challenge |
| **Session** | State that allows maintaining context after authentication | Server-side session bound to a cookie |
| **Token** | A value carrying or referencing security information or access capability per a protocol | Access token, ID token, session token |
| **Authorization** | Deciding whether an action is permitted on a resource | A user is allowed to read their own documents |

Some names vary by protocol: in OAuth, a **bearer access token** is used as a credential to call an API; in password-based authentication, the password is the credential presented to the verifier; with WebAuthn, the registered key pair and signature evidence prove the right to use the authenticator. A single narrow definition should not be forced onto every protocol.

### An Identifier Is Not a Credential

An email `linh@example.com` or username `linh.nguyen` usually only helps the system **locate the right account record**. Knowing Linh's email does not prove that the sender of a request is Linh. Even a previously verified email does not inherently prove who currently controls the mailbox.

### A Credential Is Not Unlimited Access

Two users who both authenticate successfully can have different permissions. Someone authorized to read invoice A must still be denied when requesting to modify invoice B if policy does not allow it. Authentication answers "has evidence about the subject been verified?", while authorization answers "what is this subject allowed to do, on which resource, and under what circumstances?"

### Evidence Used to Log In Differs from Logged-In State

Passwords and passkeys are typically checked at login time, after which the system issues a session. A session cookie or access token can continue allowing system calls without requiring the password to be re-sent on every request. However, **the party holding a token is not necessarily the party who originally authenticated**: if a bearer token is stolen, someone else can reuse it before it expires or is revoked.

## 3. How Does a Credential Operate?

The general model has four roles:

1. **Claimant:** a user or workload claiming to be a certain identity.
2. **Authenticator/credential:** the means or data that helps produce evidence for the claim.
3. **Verifier:** the party that checks the evidence according to policy and protocol.
4. **Relying party / consuming service:** the application or API that trusts the authentication result within a defined scope.

```mermaid
sequenceDiagram
    participant U as User / workload
    participant C as Client / authenticator
    participant V as Authentication verifier
    participant R as API / application
    U->>C: Initiate login
    C->>V: Identity claim + protocol evidence
    V->>V: Verify credential/challenge and policy
    alt Evidence fails
        V-->>C: Reject or require next authentication step
    else Evidence succeeds
        V-->>C: Establish session / issue valid token
        C->>R: Send session cookie or access token
        R->>R: Verify session/token and check permissions
        R-->>C: Permitted result or denial
    end
```

**Trust boundaries to protect:**

- From **user/device to verifier**: inputs can be forged. The verifier must actually verify the credential; never accept a self-asserted `authenticated=true` flag sent by the client.
- From **verifier to application/API**: the application must only trust results coming from the configured authentication source, with the right audience, session, expiration, and required attributes.
- From **API to resource**: the API must enforce the authorization policy of the current operation, even when the token is valid.

Different protocols may combine these components onto the same server or separate them via an Identity Provider (IdP). Separating services does not remove the responsibility of checking the source and trust scope.

## 4. Common Credential Groups

### 4.1. Passwords — Shared Secrets

Passwords belong to the **something you know** factor category. Typically, the user enters a secret string; the verifier holds protected password verification data, such as a hash generated by a dedicated password-hashing function with a unique salt and appropriate computational cost.

Example:

```text
Account: user_42
User enters password
   -> Server retrieves user_42's verifier record
   -> Chosen password verification function verifies the input
   -> Valid: continue policy/MFA checks
   -> Invalid: reject; record signal for abuse prevention
```

Do not compare plaintext passwords stored in a database. A new implementation may consider **Argon2id** with appropriate parameters, or a well-reviewed and well-supported password-hashing solution such as scrypt/bcrypt when suitable for the system. Parameters must fit actual workload requirements, maintained libraries, and future upgradeability. Do not use plain SHA-256 as a password storage algorithm.

Key issues:

- Passwords are easily reused across websites; when one service suffers a data breach, attackers can try the same account/password pair on other services (**credential stuffing**).
- Phishing can harvest passwords; malware and client-side leaks can also capture secrets.
- Increasing password unpredictability, blocking breached passwords, rate-limiting login attempts, and supporting password managers help reduce risk.
- MFA or passkeys reduce reliance on passwords, but weak recovery flows can still be exploited to take over accounts.

**A password is entered during an authentication session; it should not be re-sent on every API request.** After login, the system should manage a session or token with appropriate lifetime, scope, and revocation mechanisms.

### 4.2. OTPs and Authenticator Apps

An OTP (*one-time password*) is a short code valid only under restricted conditions:

- **TOTP:** a code based on a shared secret and a time step, typically generated periodically by an authenticator app.
- **HOTP:** a code based on a shared secret and a counter.
- **Server-sent one-time codes:** such as codes delivered via email/SMS, typically randomly generated with a TTL and an attempt counter.

An OTP can serve as an additional authentication factor, but not all OTPs provide the same level of assurance. A valid TOTP code can still be captured by an attacker on a fake login page and immediately replayed on the real site. SMS codes also carry risks of SIM swapping, message forwarding, and subscriber account control.

To verify OTPs safely, the system needs to account for expiration, attempt limits, reuse prevention, time/counter synchronization where applicable, rate limiting, and binding the code to the right flow or account. For TOTP, configuring a reasonable verification time window is a trade-off between usability and replay protection; a code already recorded as used within the same validity interval should not be accepted if policy requires true single use.

**OTPs do not have origin-bound anti-phishing properties like WebAuthn.** Therefore, merely "having MFA" is not enough to conclude that a flow is phishing-resistant.

### 4.3. Passkeys and WebAuthn — Asymmetric Cryptographic Keys

A passkey is a credential using public-key cryptography, typically implemented via **WebAuthn/FIDO2**. During registration:

1. The server generates a challenge and binds the registration request to the appropriate session/context.
2. The client instructs the authenticator to create a key pair bound to the Relying Party ID (RP ID).
3. The private key is protected by the authenticator; the server receives the public key along with the credential data to store.
4. The server verifies the registration result per the protocol, including challenge, origin, RP ID, and relevant policy conditions.

During login, the authenticator creates a signature over authentication data bound to the challenge and context. The server uses the stored public key to verify the signature and checks required properties such as challenge, origin, RP ID, user presence/user verification per policy, and appropriate metadata.

```mermaid
flowchart LR
    S["Server generates fresh challenge"] --> B["Browser invokes WebAuthn"]
    B --> A["Authenticator holds private key and signs"]
    A --> C["Client returns assertion"]
    C --> V["Server verifies challenge, origin, RP ID, signature"]
    V --> D{"Valid?"}
    D -->|Yes| E["Establish authentication context"]
    D -->|No| F["Reject"]
```

A major advantage is that **the private key does not need to leave the authenticator** and the evidence is bound to the service's RP ID/origin. When implemented properly, this mechanism significantly reduces the risk of a credential being captured on a phishing page and then used on the real website.

Several details must be understood accurately:

- The public key stored on the server **is not a secret**, though it must be accurately bound to the credential ID, account, and metadata.
- Fingerprint or face verification typically **unlocks the authenticator locally on the device**; the server does not receive a copy of the fingerprint or face to match against.
- Synced passkeys can be used across multiple devices; one should not assume a credential always resides on a single physical device.
- Attestation, the user verification flag, and policies for managed devices have specific roles and must not be arbitrarily inferred simply from "using a passkey."
- Device loss, key syncing, unlinking, and recovery still require secure account lifecycle design.

### 4.4. Certificates and Private Keys

In authentication using **X.509 client certificates** or mutual TLS (mTLS), the connecting party can prove it controls the private key corresponding to an accepted certificate. A standalone public certificate **is not proof of possessing the private key**; the critical part lies in certificate validation and proof-of-possession within the protocol.

The verifier needs to check the trust chain, certificate key usage/purpose, expected identity, validity period, and revocation status per applicable policy. For workloads or service accounts, managing key issuance, rotation, storage, and revocation can be more critical than user login UIs.

For example, service `billing-worker` uses mTLS to call `invoice-api`. The API authenticates that the client certificate belongs to a trusted workload; it must still check whether that workload is authorized to perform the operation on the specific data type, tenant, and endpoint.

### 4.5. API Keys, Access Tokens, and Session Cookies

In an API context, an **API key** is commonly a bearer secret: anyone holding a valid key may be treated as the application or integration issued that key within policy scope. An API key alone does not prove which specific individual is acting. Keys should be issued per integration/workload, scoped narrowly, given an expiration/rotation process, and support revocation.

An **access token** can be an opaque token or a self-contained token such as a JWT, depending on the system. The API must verify the token using the proper mechanism. For accepted JWTs: verify the signature, algorithm, issuer, audience, expiration, and other required claims. Merely decoding the JWT payload to read `sub` or `scope` is **not** verification.

In OpenID Connect, an **ID token** is a message for the client to understand the login result per the protocol, with an audience intended for the client. Do not treat an ID token as an access token for an API. Permission to perform an API operation also depends on scopes, the account, policy, and the target resource.

A session cookie is a transport mechanism for sending a session identifier back to the server on subsequent requests. If the cookie is a bearer credential, any party holding the cookie can reuse it within the session's limits. When using session cookies, configure `Secure`, `HttpOnly`, and `SameSite` appropriately, protect against CSRF on state-changing operations, and defend against XSS.

| Type | Where Is the Secret? | Evidence Sent to Verifier/API | Prominent Risks |
|---|---|---|---|
| Password | User knows it; server stores secure verifier | Password string over protected channel | Phishing, stuffing, database breach |
| TOTP | Shared secret in authenticator and verifier | Short time-based code | Real-time phishing, replay within validity window |
| Passkey/WebAuthn | Private key managed by authenticator | Signed assertion bound to challenge/origin | Loss of control over synced device/account, implementation/recovery flaws |
| mTLS certificate | Client-side private key | Proof of key possession during TLS handshake | Private key leak, improper issuance, lack of revocation |
| API key | Integration party and verifier/validation store | Bearer key string | Leaks in code, logs, CI/CD |
| Bearer access token / session cookie | Client/device holding the token | Token or cookie value | Session hijacking, replay, overly broad scope |

## 5. Authentication Factors: Why Multiple Credentials Are Not Necessarily MFA

In authentication, evidence is commonly categorized into:

- **Knowledge factor — something you know:** passwords, secret PINs depending on the applicable model.
- **Possession factor — something you have/control:** security keys, apps holding an OTP secret, devices managing cryptographic keys.
- **Inherence factor — biometric characteristics:** fingerprints, facial characteristics, when used by the authentication system through an appropriate mechanism.

**MFA (multi-factor authentication)** requires factors from **at least two different categories** in a way that provides additional assurance. Two passwords do not become MFA just because they must be entered twice. A password and a code from a TOTP app can constitute two factors if the authenticator and verification process satisfy the designed model. A passkey with local user verification can exhibit multi-factor characteristics when the authenticator meets requirements for device possession and local activation; the appropriate WebAuthn flags and policies must be verified rather than assumed.

A **phone unlock PIN** and an account password do not necessarily form two independent factors if the server cannot verify that the device performed the PIN check under a trustworthy protocol. Using the same channel to recover both factors also degrades protection effectiveness.

### Authentication Strength Does Not Determine Permissions

A user with a phishing-resistant passkey still must not view another customer's data if they lack authorization. Conversely, a user with a valid role may be required to perform fresh authentication with a strong method before a sensitive operation. The system must decide separately:

1. **What evidence has been verified?**
2. **Is the authentication context still valid and sufficiently fresh?**
3. **Does the account have permission on the requested resource?**

## 6. Lifecycle of a Credential

A credential is a component with a lifecycle, not a string of data created once and used forever.

```mermaid
flowchart TD
    A["Enrollment / issuance"] --> B["Bind credential to subject, policy"]
    B --> C["Storage and protection"]
    C --> D["Use to prove identity"]
    D --> E{"Still valid and secure?"}
    E -->|Yes| D
    E -->|Due for change / suspected leak| F["Rotate or replace credential"]
    E -->|No longer trusted| G["Revoke / disable"]
    F --> B
    G --> H["Unlink / clean up per policy"]
```

| Stage | Design Questions |
|---|---|
| Enrollment / issuance | Who is allowed to create a credential? Have they proven control of the existing account? |
| Binding | Which account ID, organization, client, or workload does the credential belong to? Are mis-bindings or overlaps prevented? |
| Storage | Where do the private key, secret, or password verifier reside? Are read permissions, backups, and encryption properly restricted? |
| Usage | How are challenges, issuers, audiences, lifetimes, retries, and replay verified? |
| Monitoring | Are issuance, anomalous usage, changes, and failures logged without logging secrets? |
| Rotation / replacement | Can secrets/keys be rotated without major disruption? How long does the old credential remain usable? |
| Revocation | Upon compromise, lost device, offboarding, or account lock, what is the invalidation mechanism? |
| Recovery | If all credentials are lost, what evidence is sufficient to re-establish control of the account? |

### Issuing a New Credential Is a Sensitive Operation

An attacker who obtains a session cookie for a few minutes may try to add their own passkey, change the recovery email, or disable MFA to maintain account control. Therefore, **adding, removing, or changing credentials must be protected server-side**, typically requiring *reauthentication*, risk-based step-up, session state checks, audit logging, and notification via an appropriate channel. Never rely solely on the fact that the user opened the "Security Settings" page.

### Recovery Must Not Become the Weakest Bypass

If login requires a passkey, yet "forgot passkey" only requires an easily hijacked SMS code to reset all credentials, effective security may be bounded by the SMS channel. Backup recovery codes, a secondary credential, vetted support verification, or other recovery methods must be chosen according to account sensitivity. Recovery should also handle existing sessions, send notifications, and record audit events.

### Transferring Account Ownership Is Not "Handing Over Credentials"

In an organization, transferring administrative rights over a workspace or resource to another person should be performed via audited and verified authorization rules. Handing over passwords, private keys, or personal tokens to a new person destroys traceability and makes revoking access difficult.

## 7. Designing Authentication Against Phishing, Replay, and Abuse

### Phishing

A fake login page can harvest a password and OTP and immediately relay them to the real site. Using HTTPS remains necessary, but **does not inherently protect users from fake websites**: a fake site can also have valid TLS. Methods that bind evidence to the website origin, such as WebAuthn, reduce the ability to reuse a credential on a spoofed domain.

Supporting measures include not asking users to read OTPs to others, detecting anomalous logins, preferring phishing-resistant methods where appropriate, and maintaining a policy for handling suspected compromised credentials.

### Replay

Replay occurs when an attacker records valid evidence or a bearer value and re-sends it to be accepted. Examples: reusing an OTP code not yet marked as consumed, replaying a signed request not bound to a nonce, or reusing a stolen cookie.

Depending on credential type, countermeasures include:

- **Fresh, random, single-use challenge/nonce** for challenge-response protocols; verify exact context, expiration, and audience/origin per protocol.
- **Short-lived OTPs with attempt limits and reuse prevention** where feasible.
- **Tokens/sessions with bounded lifetime, revocation capability**, and limited scope; where supported, use sender-constrained token mechanisms instead of pure bearer tokens.
- **Replay protection for sensitive requests** via idempotency keys, nonces, transaction binding, or protocol-appropriate mechanisms. Preventing duplicate transactions and proving identity are two related but distinct problems.

Do not assume that merely verifying a token signature prevents a stolen bearer token from being copied and replayed; a signature only proves the token was issued and its contents have not been tampered with.

### Credential Stuffing and Brute Force

Attackers can try large numbers of breached passwords or guess weak values. Systems must defend with rate limiting, automation detection, per-account and per-source failure tracking, breached-password checks, and appropriate anti-abuse strategies. Error messages should limit disclosing whether an account exists; logs must not contain raw passwords, OTPs, session cookies, or access tokens.

### Data Exposure and Storage

Never place credentials in source code, URLs, publicly committed configuration files, logs, chat messages, or screenshots. Workloads should use a secret store, machine identity mechanism, or appropriate key management environment with least-privilege read access and secret rotation capability.

For user passwords, store a **password hash** using a dedicated library with proper settings. For server-issued API keys, if recovering the original key is unnecessary, store an appropriately designed verification value such as a hash; ensure sufficient entropy because weak API keys remain vulnerable to offline guessing. For WebAuthn public keys, storing the public key is normal; registration data and account mappings must still be protected against unauthorized modification.

## 8. Data Model and Verification Flow Example

Do not cram every credential type into a single `password` column or represent "login succeeded" via a client-supplied boolean. Metadata and acceptance conditions can be modeled as follows:

```java
import java.time.Instant;

enum CredentialType {
    PASSWORD, TOTP, WEBAUTHN, CLIENT_CERTIFICATE, API_KEY
}

enum CredentialStatus {
    ACTIVE, SUSPENDED, REVOKED
}

record CredentialRecord(
    String id,
    String accountId,
    CredentialType type,
    CredentialStatus status,
    Instant enrolledAt,
    Instant lastUsedAt
) {}

record VerifiedAuthentication(
    String accountId,
    Instant authenticatedAt,
    String method
) {}
```

This is strictly a **metadata model** for thinking about design; it contains no real passwords, private keys, TOTP secrets, or tokens. Verification of passwords, TOTP, WebAuthn, and certificates must be carried out by components implementing the exact algorithms and protocols properly. After the verifier succeeds, it can construct `VerifiedAuthentication` from **server-determined** data. The client must never submit a `VerifiedAuthentication` object and expect the server to trust it.

An endpoint verifying a password and MFA can follow this conceptual logic:

```text
1. Receive request over a protected channel; normalize identifier per policy.
2. Apply anti-abuse controls before/during verification.
3. Look up the account and password verifier server-side.
4. Verify the password using a dedicated password-hashing library.
5. If policy requires MFA, create a challenge bound to the
   authentication transaction; verify the second factor and prevent replay.
6. Only when all conditions pass, establish a session with the
   server-determined account ID.
7. When an API is called, verify the session/token and then evaluate
   authorization for the specific resource and action.
```

A real-world flow must mitigate account enumeration through response timing/error messages, protect temporary authentication state, enforce attempt limits, and apply sensible lockout/throttling policies. Additional steps depend on risk and implementation choices.

### Example: One Account, Multiple Credentials

Account `acc_105` registers:

- One password stored as a verifier; nobody can read back the original password.
- Two passkeys on different environments, each with its corresponding credential ID and public key.
- A set of recovery codes stored securely for use if primary login methods are lost.

When the user changes their email, the **account ID does not change**. When a device is lost, they can sign in using the remaining credential, reauthenticate per policy, and revoke the lost passkey. If no methods remain, they require a dedicated recovery flow; simply receiving email at an address must not be treated as absolute proof of account ownership.

## 9. Choosing the Right Credential for a System

| Scenario | Common Choice | Considerations |
|---|---|---|
| End-user web application | Passkey; or password with appropriate MFA | Device support, phishing, recovery, and user experience |
| Employees accessing sensitive systems | SSO with a trusted IdP, phishing-resistant MFA | Device management, step-up, organizational policy, and offboarding revocation |
| Workloads calling internal APIs | Workload identity, mTLS, short-lived tokens | Key issuance, audience, least privilege, rotation/revocation |
| Third-party integrations | Scoped OAuth 2.0 access token or API key | Per-client permissions, key/token lifecycle, avoiding shared long-lived secrets |
| Devices without a password-entry UI | Device key, certificate, or controlled provisioning flow | Key extraction resistance, device authentication, onboarding workflow |
| Account recovery | Backup credential, recovery codes, or appropriately assured process | Avoid a fallback path much weaker than primary authentication |

There is no single best credential type for every scenario. The decision depends on the **subject being authenticated**, ability to protect keys/secrets, data risk, client environment, anti-phishing needs, revocation capability, and recovery workflow.

## 10. Case Study Exercise

A project management application has three login methods: password, TOTP code, and passkey. The system allows users to add new credentials from the settings page. A developer proposes three ideas:

1. "Having a valid session cookie is enough to allow adding a new passkey."
2. "If the email from social login matches an internal email, automatically merge the two accounts."
3. "The JWT has `sub` and `role`, so the API only needs to decode the payload without verifying the signature."

Identify the flaw in each idea:

- **Idea 1:** A stolen session can be used to add an attacker's passkey and gain long-term control. Adding a credential requires reauthentication/step-up policy, session state checks, auditing, and appropriate notification.
- **Idea 2:** Email alone is insufficient proof that two identities belong to the same person. There must be a linking workflow initiated by someone controlling the existing account, proving ownership of that account and verifying the issuer/identifier of the new IdP.
- **Idea 3:** Reading the payload does not prove the JWT was issued by a trusted source. The API must verify the signature and required claims, and then check specific permissions on the target resource.

An additional question: if a user's TOTP is phished but their passkey is not compromised, should the system automatically treat every credential on the account as compromised? There is no fixed answer for every system: it depends on **which credential was exposed**, whether any sessions/tokens were hijacked, risk level, event history, revocation rules, and the ability to require the user to reauthenticate with a trusted method.

## 11. Checklist When Designing and Using Credentials

- [ ] Clearly separate identifier, credential, authenticator, session/token, and authorization.
- [ ] Every credential type has a defined verification protocol and trusted source.
- [ ] Secrets never appear in logs, URLs, source code, or public configuration.
- [ ] Passwords are verified using dedicated password hashing with anti-abuse protections.
- [ ] Challenges/OTPs are properly context-bound, time-limited, and protected against replay.
- [ ] WebAuthn verifies signature, challenge, origin, RP ID, and relevant protocol conditions.
- [ ] Certificates/keys/tokens are checked for validity, issuer, scope, and revocation where applicable.
- [ ] Processes exist to add, replace, rotate, and disable credentials and handle existing sessions.
- [ ] Credential changes or recovery channels have stronger protection than ordinary actions.
- [ ] API services perform separate authorization after authenticating the request.
- [ ] Testing covers phishing, replay, stuffing, session hijacking, and improper identity linking.

## 12. Summary

**A credential is material or evidence used by a system to verify a claim about identity or access rights under a specific protocol.** Passwords, OTPs, passkeys, certificates, and tokens represent different mechanisms for holding secrets, generating evidence, and performing verification. Consequently, one must never equate "possessing a secret string" with "definitely being the right person," or "authenticated" with "allowed to do anything."

Secure authentication design requires viewing a credential across its **entire lifecycle**: enrolling the right subject, protecting it in storage, verifying across trust boundaries, preventing phishing/replay/abuse, and handling revocation, sessions, and recovery. Understanding these properties is the first step toward choosing passwords, MFA, passkeys, certificates, and tokens suited to each system's risk profile.
