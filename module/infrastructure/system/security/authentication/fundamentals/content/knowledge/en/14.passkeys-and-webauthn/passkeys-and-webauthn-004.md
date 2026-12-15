# Public Key Credentials

## 1. What Is a Public Key Credential?

A **public key credential** is a credential based on asymmetric cryptography. The credential binds an identity or account to a key pair: the **private key** is held by the subject or authenticator, while the **public key** is stored by the verifier to check proofs created with the private key.

In passkey/WebAuthn sign-in, the browser and authenticator use public key credentials to prove control over a private key registered with a relying party (RP). During registration, the authenticator generates the credential and the RP receives the credential ID and public key. During authentication, the RP issues a fresh challenge; the authenticator signs the authentication data with the private key; the RP checks the signature against the stored public key.

Crucially: **the private key is never sent to the RP in a normal WebAuthn flow**. The RP does not need to know or store a secret that could forge the authenticator's signature. If a database containing only public keys is leaked, an attacker cannot compute the private key from the public key under properly chosen algorithms and key sizes.

| Component | Role |
| --- | --- |
| **Private key** | Generates signatures or cryptographic proofs; must be protected in the authenticator/secure storage. |
| **Public key** | Verifies signatures; can be stored on the RP side. |
| **Credential ID** | Identifies the credential so the RP can find the matching public key and metadata. |
| **Authenticator** | Creates, stores, and uses the private key according to device policy. |
| **Relying party (RP)** | Registers credentials, issues challenges, and verifies responses. |
| **User/account binding** | Links the credential to the right account and tenant. |

A public key credential is not synonymous with an X.509 digital certificate. WebAuthn typically registers a public key directly with an RP using a credential ID and metadata. In traditional PKI, a public key may reside inside a certificate signed by a CA asserting identity attributes per certificate issuance policy. Both models use asymmetric cryptography, yet they differ in how identity is established, how keys are distributed, and how trust is managed.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, public key credentials form the cryptographic foundation of passkeys: they enable phishing-resistant authentication when the RP properly checks challenge, origin, and RP ID, while still requiring sound management of enrollment, sessions, authorization, and recovery.

## 2. Public-Key Model and Digital Signatures

Asymmetric cryptography uses a mathematically linked key pair. The holder of the private key generates a signature over data; anyone with the public key can verify that signature. For standards-compliant digital signatures:

- Only a party able to use the corresponding private key can produce a valid signature, assuming the key has not been compromised and the algorithm is secure.
- Any party holding the matching public key can verify the signature.
- The signature is bound to the signed content; altering the data causes verification to fail.
- A signature **does not encrypt the data**. The signed content may remain public.

~~~mermaid
sequenceDiagram
    participant A as Authenticator
    participant R as Relying Party
    Note over A: Holds private key
    Note over R: Stores public key
    R->>A: Challenge + authentication context
    A->>A: Sign data with private key
    A-->>R: Credential ID + assertion + signature
    R->>R: Verify signature with public key
    R-->>A: Accept or reject
~~~

This is a conceptual diagram; WebAuthn specifies the exact data structures and processing order. Do not sign an arbitrary challenge string and treat it as a WebAuthn assertion.

### 2.1. Why Can Public Keys Be Stored on the Server?

Public keys are designed to be shared. An RP can store the public key along with credential ID, user ID, tenant, algorithm, status, and metadata. If an attacker only reads a public-key record, they may learn some identifier/metadata fields, but they cannot generate valid signatures without the private key.

This reduces the blast radius of certain database leaks compared to storing passwords in a form testable by guessing. However, the database still requires protection because it may hold personal data, account links, credential IDs, and revocation state. An attacker with write access could swap a public key or remap a credential to another account if the application fails to protect integrity and write permissions.

### 2.2. Signatures Do Not Prove Legal Identity

A valid signature proves that the corresponding private key was used to sign that content. By itself, it does not prove who is physically holding the device in the real world, whether the private key was issued to the right individual, or whether the account has permission to perform every action.

To bind a public key to an account, the system needs a trustworthy **enrollment** process. If legal identity or employee status is required, identity proofing or an authoritative data source is also necessary. Public-key authentication and identity proofing are two separate concerns.

## 3. Public Key Credentials in WebAuthn

WebAuthn is the standard browser API enabling RPs to register and authenticate public key credentials. Credentials are created scoped to an RP ID; the browser enforces origin, and the authenticator holds the private key. FIDO2 commonly refers to the ecosystem encompassing WebAuthn and CTAP, where CTAP handles communication with external authenticators.

A WebAuthn public key credential typically includes:

- **Credential ID:** byte string generated by the authenticator, returned at registration and used to select the credential during authentication.
- **Credential public key:** public key in `COSE_Key` format, containing key type, algorithm, and required key parameters.
- **Relying Party ID:** identifier of the service scope for which the credential was created.
- **User handle:** opaque identifier supplied by the RP to bind the credential to an account, especially useful for discoverable credentials.
- **Authenticator metadata:** e.g., AAGUID, transports, sign counter, backup eligibility/state, and other fields depending on the response.

The credential ID is neither the public key nor an authentication secret. Knowing the credential ID does not allow signing with the private key. However, credential IDs can leak signals about accounts or devices, so keep them out of unnecessary logs and UI exposures.

### 3.1. Discoverable and Non-Discoverable Credentials

WebAuthn supports credentials that an authenticator can locate by RP without the RP specifying credential IDs upfront, known as **discoverable credentials** (previously often called resident credentials). This enables sign-in without entering a username first: the authenticator offers matching credentials, and the RP uses the credential ID/user handle to identify the account.

With **non-discoverable credentials**, the RP typically needs to identify the account first and provide a list of permitted credential IDs in the request options.

| Type | Credential Selection Flow | Key Considerations |
| --- | --- | --- |
| Discoverable | Authenticator locates credentials by RP ID; user can pick an account. | Must handle user handle properly and prevent account information leaks. |
| Non-discoverable | RP identifies account first and provides matching credential IDs. | Must avoid account enumeration at the username entry step. |

Discoverable does not mean the credential is public or that any arbitrary RP can find it. The RP ID and authenticator mechanisms restrict usage scope.

## 4. Registering a Public Key Credential

Registration is the step of generating keys and binding the public key to the correct account. This is an especially sensitive point: if an attacker adds their public key to a victim's account, they can validly sign in later.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant RP as Relying Party
    U->>B: Request to add passkey
    B->>RP: Begin registration
    RP->>RP: Identify account, generate challenge and flow
    RP-->>B: Creation options + challenge
    B->>A: navigator.credentials.create()
    A->>A: Generate key pair, store private key
    A-->>B: Credential ID + public key + attestation data
    B->>RP: Registration response
    RP->>RP: Verify challenge, origin, RP ID, and structure
    RP->>RP: Store public key and link credential
    RP-->>U: Registration complete
~~~

General workflow:

1. Identify the target account from an authenticated session or a trusted onboarding/proofing flow.
2. Verify the user is authorized to add an authenticator; for sensitive accounts, require step-up authentication.
3. Generate a random challenge bound to the account, flow, and expiry; store state server-side.
4. Build registration options, including RP ID, non-sensitive user ID, username/display name, accepted algorithms, authenticator selection, user verification policy, and appropriate parameters.
5. Browser calls the WebAuthn API; the authenticator creates the credential and stores the private key per device policy.
6. RP verifies the response: client data type, challenge, origin, RP ID hash, attested credential data structure, algorithm, and attestation policy if required.
7. RP stores the credential ID, public key, user handle, and minimal metadata bound to the right account/tenant; consumes the challenge.

### 4.1. What Is Attestation?

**Attestation** can provide evidence about the provenance or type of authenticator and how the credential was created, depending on the attestation format and RP policy. It differs from an assertion used at sign-in: attestation appears in certain registration flows, whereas an assertion proves ability to use the credential during an authentication event.

Not every service needs attestation. Requiring overly specific attestation can reduce compatibility, create device fingerprints, and collect unnecessary data. The RP should request or verify attestation only when there is a clear assurance requirement, while adhering to privacy policies.

### 4.2. Storing the Public Key

An illustrative record:

~~~json
{
  "credentialId": "base64url-credential-id",
  "userId": "user_123",
  "tenantId": "tenant_a",
  "publicKeyCose": "stored-cose-key",
  "signCount": 0,
  "backupEligible": true,
  "backupState": true,
  "createdAt": "2026-11-22T10:00:00Z",
  "revokedAt": null
}
~~~

This is an illustrative application structure, not a mandatory WebAuthn schema. Real implementations must store proper binary/COSE types, schema versions, and metadata required by the library. Public keys do not need to be encrypted for confidentiality, though the data store must enforce write access controls, backups, auditing, and tenant isolation. Users must never be allowed to overwrite a registered credential's public key via a regular profile API.

## 5. Authenticating with a Public Key Credential

At sign-in, the RP issues a fresh challenge and the client asks the authenticator to produce an assertion using a registered credential. The authenticator never sends the private key; it returns the credential ID, authenticator data, client data, and signature.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant RP as Relying Party
    U->>B: Choose sign in with passkey
    B->>RP: Request authentication options
    RP->>RP: Generate fresh challenge and store flow
    RP-->>B: Request options
    B->>A: navigator.credentials.get()
    A->>A: Verify user per policy
    A->>A: Sign authenticator data and client data hash
    A-->>B: Assertion
    B->>RP: Credential ID + authenticatorData + clientDataJSON + signature
    RP->>RP: Look up public key and verify response
    RP->>RP: Check credential/account status and consume challenge
    RP-->>B: Authentication result
    RP-->>U: Issue session per policy
~~~

The RP must perform comprehensive verification, not just check the signature:

1. Client data type matches the operation, typically the WebAuthn assertion type.
2. Challenge matches the value issued by the RP, belongs to the right flow, is unexpired, and has not been used.
3. Origin belongs to the RP's allowed origin list; enforce cross-origin/top-origin policies if applicable.
4. RP ID hash in authenticator data matches the expected RP ID.
5. Credential ID is registered, and the public key belongs to the right account and tenant.
6. Signature is valid over the WebAuthn-specified data, typically `authenticatorData` concatenated with the SHA-256 hash of `clientDataJSON`, using the algorithm associated with the public key/COSE key.
7. The UP (User Presence) and UV (User Verification) flags satisfy policy.
8. Account status, credential status, expiry, and current risk permit sign-in.

A server-side WebAuthn library should handle parsing, signature verification, and specification rules. Never write custom parsers or skip origin/challenge checks just because a simple test passed.

## 6. Key Formats and Algorithms

WebAuthn represents public keys using **COSE_Key**, a CBOR-encoded structure specifying key type, algorithm, and parameters. Common algorithms include:

| Family | Example | Notes |
| --- | --- | --- |
| Elliptic Curve | ES256 (ECDSA with P-256 and SHA-256) | Must verify the exact curve and algorithm declared by the credential. |
| RSA | RS256 (RSASSA-PKCS1-v1_5 with SHA-256) | Requires appropriate key length and policy; never guess algorithms from raw byte formats. |
| Edwards curve | EdDSA, e.g. Ed25519 in supported environments | Use only when client, authenticator, and verification library support it per spec/policy. |

The RP should accept only algorithms vetted and supported by its target ecosystem. Never allow the client to pick a weak algorithm or alter algorithms during verification. Public keys must be parsed from the standard format and validated for parameters rather than accepting arbitrary key strings.

ECDSA signatures may follow protocol/format-specific encodings, and libraries must convert properly when calling underlying crypto libraries. Never process raw signature bytes assuming every algorithm shares the same encoding.

## 7. User Presence, User Verification, and Assurance Levels

Two flags commonly found in authenticator data:

| Flag | Meaning | Limitations |
| --- | --- | --- |
| **UP** | Evidence of user presence/interaction with the authenticator. | Does not necessarily prove a specific user was verified. |
| **UV** | Authenticator performed local user verification via its capability, e.g., PIN or biometrics. | Does not prove legal identity, intent for every transaction, or that biometric data was sent to the RP. |

The RP can require UV for high-risk accounts or sensitive operations. If policy requires UV and the assertion fails to meet it, the RP must reject or invoke a policy-approved alternative.

Do not label a simple security key tap as MFA without analyzing the factors. A passkey with local user verification can satisfy strong authentication requirements per policy, yet MFA classification and assurance level still depend on how credentials, devices, and workflows are deployed.

## 8. RP ID Scope and Phishing Resistance

A key advantage of WebAuthn public key credentials is that credentials are created for an **RP ID**, while client data includes the **origin** of the page performing the operation. The browser and authenticator coordinate to constrain credentials to valid scopes.

Example:

- The real site has origin `https://login.example.com` and RP ID `example.com`.
- An attacker creates `https://example-login.test` and prompts the user to sign in.
- The fake site's origin is outside the valid origin scope of the real RP.
- The browser prevents using `example.com`'s credential in a way a fake site could relay like an OTP.

This protects against credential-relaying phishing, though it does not solve:

- XSS or malware acting directly on the legitimate origin.
- Session cookie/access token theft after sign-in.
- Attackers compromising the platform account used to sync passkeys.
- Weak recovery or new-credential enrollment workflows.
- Users being tricked into approving unintended transactions.

Origin and RP ID must be configured accurately. RP ID is not a full URL; origin consists of scheme, host, and port per browser rules. Do not use wildcards or overly broad origin lists without an evaluated need.

## 9. Device-Bound, Synced Passkeys, and Backup Flags

Public key credentials can be managed under several models:

- **Device-bound credential:** the private key is tied to a specific authenticator and generally does not sync like standard passkeys. Losing the device may render the credential unusable.
- **Synced passkey:** the credential is synced across devices via a provider ecosystem. The user can recover it on a new device per platform policy.

WebAuthn defines flags for backup eligibility (BE) and backup state (BS). The RP can store these flags to understand certain credential properties. However:

- BE indicates the credential is eligible for backup under protocol definitions, not independent proof that the key has been securely synced.
- BS reflects the backup state reported by the authenticator at authentication time; do not treat it as an immutable guarantee regarding all copies of the key.
- Syncing shifts the trust boundary: security of the platform account, signed-in devices, recovery mechanisms, and sync encryption all matter.

For accounts requiring dedicated devices or physical control, device-bound security keys may fit better. For consumer services prioritizing accessibility and recovery, synced passkeys can offer a better experience. Choices should be grounded in threat models and policy rather than marketing labels.

## 10. Sign Counter and Detecting Cloned Credentials

Authenticator data can include a **sign counter**. Under the traditional model, the counter increments with each use, and the RP compares it against the stored value to spot anomalies such as two copies of an authenticator both signing with one credential.

However, not every authenticator provides a monotonically incrementing counter. Some synced passkeys may return a counter of 0 or not guarantee increments like the legacy model. Therefore:

- The RP should store the counter per specification and policy.
- A non-incrementing counter can serve as a risk signal, not definitive proof of a cloned private key.
- Do not reject all synced passkeys merely because their counters do not increment.
- Combine with other signals such as credential backup state, login behavior, device state, and risk-based step-up.

## 11. Managing the Public Key Credential Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Created: Authenticator generates key pair
    Created --> Registered: RP verifies and stores public key
    Registered --> Active: Credential ready for sign-in
    Active --> Used: Assertion verified
    Used --> Active: Continued use
    Active --> Suspended: Suspicious or needs review
    Suspended --> Active: Re-verification succeeded
    Active --> Revoked: User/admin revokes
    Suspended --> Revoked: Risk confirmed
    Revoked --> [*]
~~~

The RP should support:

1. **Registration:** create credentials after verifying the target account and enrollment permissions.
2. **Listing:** display authenticators bound to the account, creation dates, and last-used timestamps.
3. **Naming:** let users assign nicknames to recognize devices; nicknames are not trusted security data.
4. **Authentication:** verify assertions, credential status, and current policy.
5. **Revocation:** stop accepting credentials upon device loss, suspected compromise, or user deletion.
6. **Replacement:** add a new credential after appropriate re-verification, then revoke the old one.
7. **Notification:** alert on credential addition/removal and major security changes.

Adding or removing public keys can alter long-term access. Never let a weak session add an attacker-controlled key and delete all of the owner's keys. Require step-up authentication, risk checks, or additional approval workflows.

## 12. Sessions and Authorization After Public Key Authentication

A WebAuthn assertion proves a credential was used for a single authentication event. It is not a long-lived session. After successful verification, the RP typically creates a fresh session ID or issues tokens per policy.

Subsequent layers of defense:

- Web cookies need appropriate `Secure`, `HttpOnly`, `SameSite` attributes and CSRF protection for state-changing operations.
- Sessions/tokens need expirations, logout, and revocation when accounts are locked or credentials suspected compromised.
- APIs must enforce authorization on every action, resource, and tenant.
- High-risk actions may require step-up or transaction confirmation bound to the actual payload.
- Bearer tokens can still be replayed if stolen; passkeys do not automatically protect issued sessions.

Therefore, never use "signed in with a passkey" as the sole condition for reading all data or performing all operations.

## 13. Recovery and Identity Linking

Users can lose devices, lose security keys, lose access to sync accounts, or get locked out of all authenticators. Recovery must maintain assurance commensurate with the login flow:

- Encourage registering backup credentials where appropriate.
- Provide random, single-use recovery codes stored and consumed securely if supported by the service.
- For organizational accounts, use support/identity proofing workflows with independent approvals.
- Never rely on easily guessed security questions or public information as sole proof.
- After recovery, evaluate revoking old sessions/tokens and old credentials, notify of changes, and record audit events.

If passkeys sync through a platform account, the RP must recognize that the platform account's recovery mechanism is part of the trust boundary. Never automatically treat matching email addresses as sufficient proof to link two accounts; use stable subject/issuer identifiers or internal IDs along with a verified linking process.

## 14. Public Key Credentials vs. Passwords and Certificates

| Criterion | Password | WebAuthn Public Key Credential | Certificate-Based Credential |
| --- | --- | --- | --- |
| Client-side secret | User remembers and enters password. | Authenticator holds private key. | Client holds private key matching certificate. |
| Server-side data | Salted password verifier hash. | Credential ID, public key, and metadata. | Certificate/chain or public key and trust metadata. |
| Proof at authentication | Knowledge secret over login protocol. | Assertion/signature over challenge and context. | Protocol signature or proof-of-possession, often combined with TLS. |
| Phishing resistance | Depends on domain awareness, MFA, and protocol. | Origin/RP ID binding per WebAuthn. | Depends on client cert selection, server verification, and policy. |
| Trust management | Resets, hashing, MFA, rate limits. | Enrollment, public key, credential lifecycle, RP scope. | CA, chains, expiry, revocation, key usage, and identity mapping. |
| Recovery | Password reset and recovery channels. | Add authenticators/secure recovery. | Re-issue certificate and protect private key. |

WebAuthn is not a traditional PKI certificate. An RP typically trusts a public key because it was registered in a valid ceremony for that specific RP, not because a public CA signed a user's certificate. Attestation can supply additional authenticator info, but it does not turn every WebAuthn credential into a legal identity certificate.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing private key on server instead of only public key | Increases impact of database compromise. | Follow the WebAuthn model; authenticator holds private key. |
| Checking only signature, skipping challenge/origin/RP ID | Valid assertions misused in wrong flow or origin. | Full specification verification via server library. |
| Letting client specify user ID or public key freely | Misbinding credentials to other accounts. | Derive account from trusted session/policy and control enrollment. |
| Adding passkeys from a weak session | Attackers can register their own keys. | Step-up, risk checks, and credential change notifications. |
| Treating credential ID as secret or public key as credential ID | Flawed protection and mapping design. | Distinguish credential identifier, public key, and private key. |
| Trusting all attestation or over-requiring attestation | Broken trust model or degraded privacy/compatibility. | Choose attestation policy based on clear requirements. |
| Treating UV as identity proofing | Over-inferring from local verification. | Separate identity proofing, authentication, and authorization. |
| Rejecting passkeys when sign counter fails to increment | Falsely rejecting valid synced authenticators. | Interpret counter per credential properties and policy. |
| Failing to revoke lost keys | Old credentials continue signing in. | Credential registry, revocation, and status checks across all nodes. |
| Recovery weaker than enrollment | Attackers swap credentials via recovery path. | Recovery with appropriate proofing/step-up, approvals, and audit. |
| Assuming passkeys protect post-login sessions | Stolen session tokens can still be replayed. | Manage sessions, tokens, XSS/CSRF, and authorization independently. |

## 16. Public Key Credential Design Checklist

Before deploying, answer:

1. How are credentials bound to the right account, tenant, and RP ID?
2. Where are private keys generated and held? Can they be exported from the authenticator?
3. How are public keys, credential IDs, and metadata stored with read/write controls?
4. Are registration challenges fresh, time-limited, and bound to the flow/account?
5. Does the server verify challenge, origin, RP ID hash, credential ID, algorithm, public key, and attestation policy thoroughly?
6. Do assertions verify signatures over the exact WebAuthn data, UP/UV flags, and credential status?
7. Are discoverable credentials, user handles, and account enumeration handled safely?
8. Are device-bound and synced passkeys evaluated for risk, privacy, and recovery?
9. Are sign counters and backup flags interpreted accurately without over-extrapolation?
10. Are there mechanisms to add, list, revoke, and replace credentials and notify on security changes?
11. Do post-login sessions/tokens have appropriate expiry, revocation, and abuse protections?
12. Do APIs still verify resource/tenant authorization and confirm sensitive transactions?
13. Is recovery sufficiently strong, audited, and free from easily guessed information?

**Conclusion:** A public key credential binds an account to a registered public key and enables the authenticator to prove private-key usage without sending the private key to the RP. In WebAuthn, challenge, origin, and RP ID bind assertions to the exact authentication event and service, forming the basis of phishing-resistant passkeys. For complete account protection, systems still require trustworthy enrollment, credential management and revocation, secure sessions, independent authorization, and strong recovery.
