# Smart Cards and Certificates Combined with PIN in Multi-Factor Authentication

## 1. Why Is Smart Card Plus PIN an MFA Method?

Imagine an employee needing to sign in to a computer managing sensitive data. The employee inserts a **smart card** into a reader, enters the **card's PIN**, and the system verifies the digital certificate and allows login. If an attacker knows only the PIN without the card, they cannot generate signatures with the private key residing on the card. If an attacker merely finds the card without knowing the PIN, a properly designed card will refuse to allow using the authentication key.

The two combined pieces of evidence are:

- **Something you have / control:** the card or cryptographic device holding the **private key**.
- **Something you know:** the PIN used to **activate key usage** on the card.

This is a classic example of a **multi-factor cryptographic authenticator**. It differs from entering an **account password + another PIN** across two screens: two memorized secrets do not automatically become two factor categories.

This lesson belongs to the **FIDO2, Passkeys, and Biometrics** chapter of general MFA security. The content focuses on **smart cards, X.509 certificates, and PINs**; comparing with FIDO2/passkeys/biometrics only when needed to understand mechanisms accurately. No specific programming language or platform is required.

**After this lesson, you will be able to:**

1. Distinguish card, PIN, private key, public key, and digital certificate.
2. Explain how **possession of a private key** is proved without revealing the key.
3. Describe the **card + PIN + certificate** login flow and conditions to genuinely achieve MFA.
4. Understand PKI, CA, trust chains, certificate purpose, expiration, and revocation.
5. Compare smart card/PIV/CAC with FIDO2/WebAuthn and passkeys.
6. Analyze weaknesses: shoulder-surfed PINs, lost cards, revoked certificates, malware-infected machines, verification misconfigurations, and session hijacking.
7. Establish policies for issuance, usage, backup, replacement, and revocation.

## 2. Five Components That Must Be Distinguished

| Component | Purpose | What Not to Misunderstand |
| --- | --- | --- |
| **Smart card** | Hardware with a cryptographic chip storing or using keys per access policy. | The plastic card's presence alone does not prove the rightful cardholder. |
| **Private key** | Cryptographic secret used to sign authentication responses; on compliant cards, auth keys cannot be exported off the card. | The private key is **not** sent to the server at sign-in. |
| **Public key** | Allows the verifier to check signatures created by the corresponding private key. | A public key is not a password to be kept secret. |
| **X.509 digital certificate** | Binds a public key to an identity/attributes within a scope attested by the issuing org; carries validity, purpose, CA signature. | Possessing a **public certificate file** does not prove possession of the private key. |
| **Card PIN** | Activation factor allowing the card to perform certain key operations after PIN check. | The PIN is typically **verified locally by the card**, not an OTP sent to the service. |

A **card reader** only provides a communication channel between computer and card; it does not become a third factor. Similarly, an **X.509 certificate** is public data for verifying keys and identities, not an independent authentication factor added to the factor count.

### 2.1. Activation PIN Differs from Account Password

A **login password** is typically verified centrally by the service over a protected channel. A **card activation PIN** is typically verified on the authenticator to authorize private key use.

This has three consequences:

- The service may **never receive the card's PIN**, yet still receive cryptographic authentication evidence from the card.
- Entering the PIN only unlocks key usage per policy; the **evidence sent to the service** is the result of the cryptographic operation.
- If a card supports multiple key slots, **not every operation on the card requires a PIN**. One must identify the **exact authentication key** and card mechanism being used.

Under NIST SP 800-63B, a PIN used to activate an authenticator is called an **activation secret**. A screen displaying the word "PIN" is insufficient to conclude the underlying mechanism verified multi-factor authentication.

## 3. X.509 Certificates and Public Key Infrastructure (PKI)

**PKI – Public Key Infrastructure** is the set of technologies and processes for issuing, managing, verifying, and revoking digital certificates.

A simple trust chain:

```text
Organization-trusted Root CA
    |
    +-- Intermediate CA authorized to issue certificates
            |
            +-- Employee's authentication certificate
                    |
                    +-- Public key matching private key on card
```

Roles:

- **CA (Certification Authority):** signs certificates within organizational policy scope.
- **RA (Registration Authority):** participates in verifying identity/issuance eligibility per workflow.
- **Cardholder:** person registered with the card and authentication credential.
- **Verifier / relying system:** service checking certificates, signatures, and identity mapping to decide whether to accept authentication.
- **CRL/OCSP:** mechanisms for checking certificate status, such as whether it has been revoked.

### 3.1. Fields Commonly Checked

| Certificate Field | Role During Verification |
| --- | --- |
| **Issuer** | CA that issued the certificate; must chain to an accepted *trust anchor*. |
| **Subject / Subject Alternative Name (SAN)** | Identity data conventionally used to map to an account. |
| **Public key** | Used to verify signatures generated by the corresponding private key. |
| **Serial number** | Certificate identifier within the issuing CA's scope; useful for revocation/auditing. |
| **Not Before / Not After** | Validity period of the certificate. |
| **Key Usage / Extended Key Usage (EKU)** | Restricts permitted certificate uses, e.g., client authentication when policy requires. |
| **Certificate Policies (OID)** | Indicates issuance/assurance policy; must be understood and trusted within scope. |
| **CA signature** | Lets the verifier check that the certificate was not altered and was issued by the appropriate CA. |

**A valid certificate alone is not enough to allow login.** The service must also verify **whether the user proved possession of the private key**, whether the certificate is permitted for this purpose, which account the identity maps to, and whether that account is authorized.

### 3.2. Certificates Need Not Be Kept Secret Like Private Keys

Copies of an X.509 certificate can generally be distributed publicly. If you merely download someone else's `.cer` or `.crt` file onto your machine, you **cannot** use it to forge the cardholder's signature, because the matching private key is missing.

Conversely, a `.p12`/`.pfx` file can contain **both the certificate and the private key** protected by a password. That is a software token with a protection model different from **non-exportable private keys inside a physical card**. Do not equate "has an X.509 certificate" with "using a hardware-protected smart card."

## 4. Card + PIN + Certificate Authentication Flow

Consider an enterprise application accepting employee cards issued via PKI.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Smart card
    participant E as Machine/reader
    participant V as Verifying service
    U->>E: Choose sign in with card
    E->>C: Read public certificate
    E->>V: Present certificate / start auth protocol
    V->>V: Verify CA chain, purpose, validity, revocation
    V-->>E: Challenge / request cryptographic proof
    U->>E: Enter PIN via trusted UI
    E->>C: Request key activation with PIN
    C->>C: Verify PIN and key access conditions
    C-->>V: Signature evidence over protected protocol
    V->>V: Verify signature and session binding
    V->>V: Map identity, check permissions
    V-->>U: Grant or deny login session
```

The diagram shows **logical** steps; in practice, evidence flows through the computer, reader, and protocol, rather than the card connecting directly over the Internet to the service.

### 4.1. What Does the Service Actually Verify?

In principle, the service needs proof that:

1. The certificate was issued by a **trusted CA chain** and complies with policy.
2. The certificate is **currently valid** and not revoked per policy.
3. The public key inside the certificate **matches** the signature created by the authenticator for the current challenge/protocol.
4. The key-usage operation satisfied the **activation factor** requirement, if policy mandates MFA.
5. The identity in the certificate maps to the **right account**, which is permitted to sign in.

Never design a system like "user uploads a certificate and gets logged in": without checking **proof of possession** of the private key, anyone holding a public certificate copy can attempt impersonation.

### 4.2. Challenge Freshness Against Replay

If the card only signed a static string and the service accepted that signature forever, an attacker could record and replay it. Proper protocols must bind evidence to a **fresh challenge/session** and prevent replay.

In **client-authenticated TLS (mTLS)**, client authentication evidence is bound to the specific session's TLS handshake. For another challenge-signing protocol, design appropriate **nonce, context, and verifier checks**; do not infer every smart-card signing operation automatically resists phishing/replay.

## 5. Why Is This MFA, Even with Only One Card?

A card can be viewed as a **multi-factor cryptographic authenticator** if using the authentication key genuinely requires **two factor categories**:

- **Possession:** control of the card holding the private key.
- **Knowledge:** activation PIN known by the user, or an appropriate biometric factor in variants designed to support it.

| Situation | Can Be Considered MFA? | Reason |
| --- | --- | --- |
| Card holds private key + PIN mandatory to use auth key | **Possibly**, if protocol and activation checks meet policy. | Two factor categories combined inside one cryptographic authenticator. |
| Just inserting card into reader; key signs without activation | **Not by default** | May only prove possession. |
| Entering PIN without card/cryptographic key | **No** | Only knowledge factor present. |
| Presenting public certificate on screen | **No** | Does not prove private key possession. |
| Card + separate account password | **Possibly** | Possession + knowledge if both are verified properly; no need to assume card PIN was also used. |
| Card + PIN + fingerprint, all properly checked | **May provide more evidence** | Does not auto-reach high assurance if protocol or recovery is weak. |
| Card holds multiple certificates/keys for different uses | **Does not auto-add factors** | Multiple credentials on one physical item do not equal multiple factor categories. |

### 5.1. "Touching/Inserting Card" Differs from "PIN Verification"

Touching, inserting a card, or selecting a certificate only shows **presence or interaction** at some level. It does not by itself prove the user knows the PIN or passed biometric verification.

Some cards cache an **activated** state for a session or time window per policy, so users might not enter the PIN for every signing operation. This varies by card type, key slot, and configuration. When evaluating MFA, determine **when activation is required and whether the verifier has trustworthy evidence that requirement was enforced**.

## 6. PIV, CAC, and Other Certificate Cards

Common terms:

| Name | Description |
| --- | --- |
| **Smart card** | Broad term for chip cards; **not every smart card supports PKI or MFA**. |
| **PIV – Personal Identity Verification** | Card/credential system under **FIPS 201** for US federal government, with specific authentication and lifecycle mechanisms. |
| **CAC – Common Access Card** | Identification card in US defense environments; uses certificates and keys for authentication under dedicated processes. |
| **Enterprise PKI card** | Card issued or accepted by an organization under its own CA/policy. |
| **Electronic ID card** | Electronic card issued by an authority within a specific legal/technical ecosystem; **not equivalent by default to PIV or FIDO2**. |

### 6.1. Do Not Pick the Wrong Certificate on the Same Card

One PIV card can contain multiple **keys and certificates for different purposes**. For example:

- **PIV authentication key/certificate:** supports cardholder authentication with appropriate mechanisms.
- **Card authentication key/certificate:** may authenticate the **card** in another mechanism and does not necessarily require a PIN like **cardholder** authentication.
- **Digital signature key:** used to sign documents/messages per policy.
- **Key management key:** serves key establishment/exchange, not automatically a login key.

NIST FIPS 201-3 clearly describes **PKI-AUTH**: checking the PIV authentication certificate, requiring card activation via PIN or allowed mechanism, sending a challenge, and verifying the signature. The **PKI-CAK** mechanism using the *card authentication key* has different semantics, so do not treat every "card read" as cardholder multi-factor authentication.

**Design rule:** configure the system to accept the **exact certificate type, key usage/EKU, policy OID, and cardholder authentication mechanism** required by policy. Never take a document-signing certificate or key-management key and assume it shares the same activation conditions and assurance.

## 7. Smart Cards and FIDO2/Passkeys: Similarities and Differences

Both PKI smart cards and FIDO2/WebAuthn use **public-key cryptography**; the verifier does not need to keep a copy of the user's private key. However, the ecosystems and evidence-binding approaches differ.

| Criterion | Smart Card + X.509 Certificate + PIN | FIDO2/WebAuthn/Passkey |
| --- | --- | --- |
| **Registration** | PKI issues certificate for public key, establishing identity/issuance policy. | Service registers credential public key for RP; does not necessarily need X.509 PKI asserting user identity. |
| **Private key** | Usually held and used on managed hardware card. | Inside authenticator: security key, TPM/secure element, or sync mechanism depending on passkey type. |
| **Activation** | Card PIN or activation method supported by standard/device. | PIN, biometrics, or user verification method; RP checks UV requirement. |
| **Verifier side** | Checks proof of possession, CA chain, purpose, and certificate status. | Checks signature, challenge, origin/RP ID, and UP/UV state per policy. |
| **Phishing resistance** | Can resist phishing via **channel binding** when client-authenticated TLS is used properly. | Can resist phishing via **verifier name binding** based on RP ID/origin in proper WebAuthn. |
| **Revocation** | Uses certificate revocation, CRL/OCSP, or equivalent per policy. | RP manages registered/revoked credentials; does not by default share the same PKI/CRL model. |
| **Usability** | Requires card ecosystem, middleware, reader/port, and suitable PKI. | Browser/OS/authenticator support via WebAuthn; can use existing devices or external keys. |

**Do not say "smart card is FIDO2"** or "PKI cards are obsolete so always weaker than passkeys." They solve strong authentication through different models. Security levels depend on actual configuration, key protection, activation method, protocol, lifecycle, and recovery paths.

### 7.1. Can Biometrics Replace the PIN?

Some authenticators support **biometrics for activation**. However, a card with a fingerprint sensor or a workstation with facial sign-in does not automatically prove that **card certificate** authentication used a valid biometric factor.

Distinguish:

- Biometrics only unlock the **operating system**, while the card can sign under separate permissions.
- Biometrics are verified **on-card** and are an actual prerequisite for the authentication key to operate.
- Biometrics are used for **WebAuthn/passkeys** of another authenticator.

Check biometric template protection, failure handling, liveness/anti-spoofing, retry lockouts, and signals received by the verifier. Do not infer "device has fingerprint" means a factor was verified by the verifier.

## 8. When Is Card + PIN Phishing-Resistant?

NIST SP 800-63B identifies **client-authenticated TLS with PIV/CAC** as an example of a phishing-resistant method via **channel binding**. When the on-card key is used properly inside an mTLS mechanism, authentication evidence binds to the **TLS session** being established, making it hard for fake sites to replay evidence onto a session to the real service.

Conversely, card usages that **do not guarantee equivalence**:

- An app simply asks the user to type the **PIN into a webpage** and verifies the PIN as a secret string.
- An app allows uploading a **public certificate** without proof of possession.
- An unknown page sends **arbitrary data** for the user to sign with the card without proper verifier/session binding.
- A proxy accepts a "cardholder name" header from an external client without verifying mTLS at a trusted termination endpoint.

**Phishing resistance is a property of the full protocol and configuration**, not a magical property of the plastic card. Requiring the right PIN also does not make a spoofed web application safe.

### 8.1. TLS Termination and Reverse Proxies

In some architectures, mTLS terminates at an API gateway/reverse proxy, which then forwards identity to backend applications. In that case:

1. The proxy must check **certificate, trust chain, validity, revocation status, usage, and proof of possession**.
2. Backend applications must accept identity info **only from trusted proxies** over protected internal connections.
3. Client-supplied identity headers must be stripped/overwritten at the trusted edge, never used as an identity source.
4. Certificate → account and privilege mapping rules must be explicit, not just matching collision-prone display names or emails.
5. Post-mTLS sessions/tokens still require protection, expiration, and revocation.

If an application leaves another weaker login path open, having one strong mTLS endpoint **does not** automatically protect the whole system from bypass.

## 9. Verifying Certificates: Do Not Just Check "Not Expired"

A trustworthy verifier must evaluate certificates using **certificate path validation rules** and application policies, rather than merely reading the cardholder name and granting login.

| Check | Purpose | Example Faults to Reject |
| --- | --- | --- |
| **Trust chain** | Verify signatures and CA chain leading to an approved trust anchor. | Self-signed certificate or from an unapproved CA. |
| **Validity time** | Check `notBefore`/`notAfter` against trustworthy time. | Expired or not-yet-valid certificate. |
| **Revocation status** | Check CRL/OCSP or policy-permitted mechanism. | Lost card, certificate already revoked by CA. |
| **Intended usage** | Check `keyUsage`, `extendedKeyUsage`, and related policies. | Document-signing certificate misused for login. |
| **Issuance policy** | Verify `certificatePolicies`/policy OID when required by system. | Low-assurance certificate treated as high-assurance identity card. |
| **Identity mapping** | Link certificate identifier to the exact account and employment status. | Two people with matching display names granted shared privileges. |
| **Proof of possession** | Verify signature/challenge or cryptographic mechanism of current session. | Merely uploading certificate file or using a stale signature. |
| **Account status** | Check that the account is active and authorized to access. | Unexpired card belonging to a terminated employee. |

**RFC 5280** describes X.509 certificate path validation. On real systems, apply application-specific profiles and requirements; a certificate trusted for **email signing** is not trusted by default for **workstation logon**.

### 9.1. Revocation: CRL, OCSP, and Connectivity Loss

When a card is lost or stolen, the organization can **revoke the certificate** without waiting for expiration. Two common mechanisms:

- **CRL – Certificate Revocation List:** list of revoked certificates published by the CA, updated periodically.
- **OCSP – Online Certificate Status Protocol:** querying a single certificate's status via a configured responder service.

Both have operational limits: CRLs have update latency and freshness management needs; OCSP can suffer outages or timeouts. Verifiers need clear policies on **revocation data freshness, caching, timeouts, and behavior when status is unknown**.

For sensitive systems, never default to "if OCSP fails, treat every certificate as good." Conversely, rejecting all logins whenever CRL/OCSP glitches can cause widespread outages. This is a **risk- and availability-based policy decision** that must be designed upfront, tested in a lab, and monitored—not changed ad hoc during an incident.

**An unexpired certificate does not mean unrevoked.** And **revoking a certificate** does not automatically revoke all previously issued session cookies, tokens, or grants: manage sessions and permissions separately.

### 9.2. Mapping Certificates to Identities

A dangerous bug is assuming a person's name in `Subject` matching an account name suffices for authentication. Names can change, collide, or lack uniqueness.

Systems should use **policy-approved identifiers** such as identifiers in SAN/appropriate attributes, or map pre-registered certificates in an identity directory with CA checks and explicit bindings. Never use user-controlled emails or `CN` strings for privileged login authorization.

After identifying the account, **authorization remains a separate step**: being the rightful cardholder does not mean access to every resource.

## 10. Protecting the PIN and Card Operations

The PIN is the *knowledge* factor activating the key. If guessed or observed while the card is stolen, MFA benefits drop sharply.

### 10.1. PIN Must Be Protected at the Authenticator

Key measures:

- Users choose **unpredictable PINs**, avoiding `123456`, birthdays, or numbers printed on the card.
- Chip/card enforces **wrong-attempt limits** and locks upon exceeding thresholds.
- Never let applications log PINs into logs, clipboards, config files, command-line arguments, or monitoring tools.
- PIN is entered via a trusted UI where the user knows **which card is being activated, for what operation**.
- Never ask users to read PINs to support staff; unlock/reset procedures must not become impersonation opportunities.
- Where possible, use **readers with dedicated PIN pads** or well-protected PIN entry mechanisms to reduce opportunities for workstation malware to observe PINs.
- Manage activated PIN state: timeouts, card removal, screen lock, and user switching, per device/software capabilities.

In **FIPS 201-3**, PINs on compliant PIV cards have specific requirements, including **at least six digits** and retry limits. Those numbers/conditions apply **to PIV under FIPS 201**, and must not be copied blindly as claims about every commercial card.

Under NIST SP 800-63B, **activation secrets** have specific protection and retry-limit rules, distinct from server-verified passwords. When designing for compliance, use the exact applicable standard/version and authenticator type.

### 10.2. A PIN-Protected Card Is Not Safe Against Malware-Infected Machines

If the PIN is typed on a compromised computer keyboard, malware can capture the PIN. Even if the private key is non-exportable, malware can still **hijack the login session** or request the card to perform signing operations while activated, depending on mechanisms.

Therefore:

- Protect the operating system, browser, and card middleware.
- Limit key usage duration/conditions and which applications may invoke it.
- Require action confirmation when appropriate, especially for sensitive document/transaction signing.
- Do not equate "non-exportable private key" with "malware on the workstation cannot cause impact."

### 10.3. PIN Lockout, Unblocking, and Re-Issuance

A card may lock after repeated wrong PIN attempts. Valid recovery procedures may use an **admin/unblock key** or require issuer reset per policy. Methods vary by device, usually requiring strict authorization and identity verification.

Never tell users "keep trying PIN guesses just to be sure." When a card approaches its retry limit, stop guessing and contact official support workflows. **Resetting a PIN** does not necessarily rotate keys/certificates; if a card or key is suspected compromised, **revoking and re-issuing credentials** must also be considered.

## 11. Card and Certificate Lifecycle from Issuance to Revocation

Authentication strength comes not only from login execution; it depends on the organization **binding cards to the right people** and **ceasing trust at the right time**.

```mermaid
flowchart LR
    A["Identity verification / issuance approval"] --> B["Generate or provision key on card"]
    B --> C["CA issues certificate per policy"]
    C --> D["Hand over card + set secure PIN"]
    D --> E["Bind to account and test login"]
    E --> F["Use, monitor, renew"]
    F --> G{"Lost, expired, terminated, or suspected compromise?"}
    G -->|No| F
    G -->|Yes| H["Lock/revoke certificate and access"]
    H --> I["Revoke sessions; re-issue if eligible"]
```

### 11.1. Initial Issuance

1. **Identity proofing:** matched to the trust level of the card type and issuing organization.
2. **Key generation:** prefer generating authentication keys directly inside the approved card/hardware, prohibiting private key export when required by policy.
3. **Certificate issuance:** CA validates the request and signs the certificate with the right purpose and identity.
4. **Delivery:** confirm the right recipient; never distribute public default PINs or print PINs on the card.
5. **Account binding:** register the right certificate or matching attributes to the account and verify privileges.
6. **Practical test:** confirm the right card, right PIN, and service acceptance of the certificate.

**A card issued to the right person whose certificate is mapped to the wrong account is still an identity failure.** Auditing the person–card–certificate–account match must be a verifiable step.

### 11.2. Certificate Renewal and Card Replacement

- **Expired certificates:** must be issued/renewed per policy and updated in certificate-accepting systems.
- **End-of-life or lost cards:** typically require replacing the physical token; new key pairs and new certificates may be generated.
- **Key rotation:** if private keys are suspected compromised or rotation policy requires it, do not merely reissue a cert for the same key.
- **Trust store updates:** when CAs change or policies evolve, manage transitions carefully to avoid trusting an unauthorized CA.

Never renew or re-issue while skipping identity verification, especially when the requester claims their card is lost and cannot perform the old authentication method.

### 11.3. Offboarding, Card Loss, and Incident Handling

When a user no longer holds access rights:

- Disable or revoke **account and privileges** per HR/offboarding processes.
- Revoke **authentication certificates** and cards within required scope.
- Revoke **active sessions**, tokens, and related access methods.
- Check whether individual applications still accept the revoked certificate.
- Retain issuance/revocation logs, approvers, and effective timestamps.

Do not just wait for certificate expiration: a lost card may remain valid for months. Also do not merely revoke the certificate while leaving previously issued API tokens or sessions unchecked.

## 12. Threats and Controls

| Scenario | Why Is It Dangerous? | Key Controls |
| --- | --- | --- |
| **Found card** | Attacker holds one possession factor. | Mandatory PIN/activation, retry lockouts, loss reporting, and early revocation. |
| **Knows PIN without card** | Lacks private key to prove possession. | Non-exportable keys, card governance, no PIN-only login fallback. |
| **Card lost and PIN exposed** | Both factors may be compromised simultaneously. | Revoke certificate/account, check logs, replace card/keys, revoke sessions. |
| **Malware-infected machine** | PIN can be captured; card/session actions abused. | Endpoint protection, secure PIN entry, risk-based confirmation, session monitoring. |
| **Expired or revoked certificate** | Account may be locked out, or buggy systems accept old credentials. | Validity and CRL/OCSP checks, renewal planning, clear failure policies. |
| **Untrusted CA added to trust store** | Out-of-policy certificates may be accepted. | Root/intermediate CA management, EKU, policy OID, and mapping configs. |
| **Public certificate copied** | Certificate copy used to attempt impersonation. | Mandate proof of possession; a raw certificate copy is never enough. |
| **Reverse proxy trusts client-sent headers** | Identity spoofing bypasses mTLS authentication. | Terminate TLS at trusted proxy, sanitize headers, protect proxy–app path. |
| **Signing un-bound challenges** | Attacker can trick user into signing data and relay it. | Protocols with channel/name binding and session-matched challenge checks. |
| **Post-login cookie/session hijacking** | Card is not needed again if app accepts issued tokens. | Appropriately short sessions, revocation, monitoring, step-up for sensitive actions. |
| **Weak PIN/MFA reset workflow** | Attacker bypasses primary authentication. | Identity proofing, support authorization, approvals, and auditing. |
| **Uncontrolled backup card issuance** | Increases number of credentials capable of taking over accounts. | Card inventory, issuance controls, backup storage, and periodic review. |

**Evaluation principle:** hardware tokens limit key copyability, yet do not replace endpoint security, CA policies, privilege management, and session management.

## 13. Authentication Assurance Levels (AAL) and Limits of Conclusions

In **NIST SP 800-63B**, authentication assurance levels are determined by a **set of technical and operational requirements**, not merely the name of a token.

- **AAL1** may allow single-factor authentication within standard scope.
- **AAL2** requires multi-factor authentication via appropriate combinations, including a compliant multi-factor cryptographic authenticator.
- **AAL3** imposes stricter requirements on cryptography, key protection, phishing resistance, and hardware/procedural properties under the applicable standard.

**One cannot conclude "card + PIN = AAL3"** without evidence on key protection, cryptographic modules, activation method, phishing-resistant protocol, identity mapping, verifier, re-authentication, and lifecycle. Nor can one claim system-wide compliance merely because cards carry a PIV/CAC label or certificates signed by a reputable CA.

Three evaluations must be separated:

1. **Authentication factors:** are possession and knowledge/inherence genuinely verified?
2. **Phishing resistance:** does the mechanism bind evidence to the right verifier/channel?
3. **Assurance & operation:** does it meet specific standard requirements, lifecycle management, and commensurate recovery?

These three answers are related, yet **do not replace one another**.

## 14. Common Deployment Models

### 14.1. Workstation or Enterprise Domain Logon

Systems can use cards and certificates to authenticate users logging into corporate computers. For instance, Windows domains may use **Kerberos with X.509 certificates**; other environments have equivalent mechanisms.

What to check: reader/middleware support, account mapping, domain/CA trust, certificate types, revocation status, card-removal lock behavior, and backup login paths. **Removing a card does not automatically revoke all sessions or lock the screen** unless a corresponding policy is configured.

### 14.2. VPN or Internal Access Gateways

A VPN may require a **client certificate from the card** plus a PIN to activate the key; the gateway verifies mTLS or a supported protocol, then applies group/access policies.

What to check: proper trust chain and EKU verification, revocation, session binding, account-level authorization, and behavior when CRL/OCSP providers are unreachable. Never treat "client has a certificate" as sufficient to grant access to all networks/privileges.

### 14.3. Document Signing and Login Authentication Are Two Different Purposes

A card can be used to sign documents to ensure **signer identity and document integrity**. Yet a document signature does not prove someone is signing in to a service per MFA requirements.

A system must not use a **digital signature** key for login simply because both use digital signatures. Certificates and keys have distinct purposes, operational requirements, activation conditions, and approval workflows.

## 15. Common Errors and Troubleshooting

| Symptom | Causes to Distinguish | Resolution Path |
| --- | --- | --- |
| **Card not detected** | Reader, driver/middleware, connection, damaged card. | Check approved hardware, reader, and card-recognition subsystem. |
| **Card detected, no matching certificate shown** | Wrong slot/applet on card, certificate lacks required purpose. | Verify right cert type/Key Usage/EKU and card middleware. |
| **Wrong PIN or card locked** | Mistyped PIN, retry limit exceeded, activation policy. | Stop guessing; use verified unblock/reset workflow. |
| **Certificate untrusted** | Missing CA/intermediate or misconfigured trust store. | Inspect trust chain against policy; do not arbitrarily trust CAs just to "make it work." |
| **Certificate expired** | Not renewed, old certificate still on card. | Issue/renew per workflow and retry with new certificate. |
| **Revocation check failed** | CRL/OCSP outage, proxy/network misconfiguration. | Fix infrastructure and follow approved failure-handling policy. |
| **Valid certificate yet rejected** | Account mapping error, wrong purpose, policy OID, or permissions. | Check each verification step and authorization. |
| **Signed in yet removing card leaves session open** | Card-removal lock/logout policy not configured. | Add appropriate session controls; do not blame certificate error. |
| **Works in one browser, fails in another** | mTLS support, middleware, different certificate selection. | Check client environment and right auth path. |
| **Works directly, wrong privileges behind proxy** | Reverse proxy forwards identity untrustworthily or maps wrongly. | Audit mTLS termination, header trust, and internal path protection. |

During investigations, never ask users to **send PINs, private-key files, or usable credential copies**. Use policy-compliant public certificate metadata and appropriate technical logs to pinpoint causes.

## 16. Acceptance Checklist for a Card + PIN Method

Use the following table when reviewing designs or preparing to deploy the authentication method:

| Check Group | Passing Criteria |
| --- | --- |
| **Right factors** | Proves key possession on card and **PIN/activation verified** when MFA is required, not just seeing a reader or certificate. |
| **Key protection** | Auth keys generated/stored per policy, non-exportable if hardware assurance required; approved algorithms and key lengths. |
| **Right certificate** | Verifies right auth certificate, appropriate `keyUsage`/`EKU` and policy OID, not mistaking a doc-signing cert. |
| **Trusted PKI** | Valid CA chain, unexpired certificate, verifiable revocation status per policy. |
| **Cryptographic session** | Proof of possession and anti-replay challenge/session; phishing resistance met via appropriate protocol. |
| **Identity mapping** | Certificate linked to a unique account under trusted rules; account active with least privilege. |
| **PIN** | PIN never sent to verifier like a regular password; retry limits, secure PIN entry, activation rules, and card lockout handling exist. |
| **Endpoints** | Readers/middleware/OS managed; endpoint protected and card-removal behavior defined. |
| **Lifecycle** | Cards issued to right people, handover logged, renewed, revoked on loss/offboarding, and revoked certs verified actually rejected. |
| **Backup/recovery** | Backup card or method matching assurance level; PIN/card resets require identity proofing and audit. |
| **Access sessions** | Cookies/tokens have lifetimes and revocation; privileged actions may require re-authentication. |
| **Alternate paths** | No weaker account/login path automatically bypasses mandatory smart-card MFA policy. |
| **Auditing** | Logs issuance, renewal, revocation, certificate used, and auth outcomes **without logging PINs or private keys**. |

Some checks must be executed in an **authorized test environment**, not just checked off on paper: test revoked cards, PIN-unactivated cards, wrong-purpose certificates, disabled accounts, and logins through proxies. For lost physical cards, drill the report–revoke–reissue workflow and assess the exposure window before certificates are blocked.

## 17. Practice Scenarios and Self-Assessment Questions

### Scenario A – Card Stolen While PIN Remains Unexposed

An employee reports losing their card right before work. The certificate remains valid for three months and the user has a managed backup method.

**Questions:**

1. Why might the attacker still be unable to sign in with the card alone?
2. Why must the certificate still be **revoked** early instead of waiting for expiration?
3. Should previously issued sessions/tokens be reviewed?
4. How can the employee continue working without simply turning off MFA?

**Hint:** PIN and wrong-attempt lockout are barriers, yet a lost card remains a possession incident; credentials, sessions, and backup methods must follow procedure.

### Scenario B – Public Certificate Copied

Someone sends IT a colleague's `.cer` file and asks to sign in under the identity in that certificate.

**Questions:**

1. Why does a `.cer` usually lack the secret needed to sign?
2. What evidence must the verifier require besides checking the CA chain?
3. Why must a `.p12` file containing a private key be managed differently from a `.cer`?
4. If the app only checks the name in `Subject`, what could happen?

**Hint:** certificates hold public keys and attributes; proof of possession, account mapping, and authorization are separate checks.

### Scenario C – Revocation Check Connectivity Lost

A VPN gateway can still read the certificate and verify the signature, yet the OCSP server is unresponsive.

**Questions:**

1. Does the verifier know for sure the certificate is not revoked?
2. How do **fail-open / fail-closed** policies affect security and availability?
3. Can a sufficiently fresh CRL or backup OCSP route be used per policy?
4. What metrics/alerts should the operations team collect?

**Hint:** never alter policy mid-incident without approval; check freshness and sources of revocation data.

### Scenario D – PKI Card or Passkey?

An organization uses PIV cards for workstations, yet wants employees to access a new web service from mobile browsers.

Compare **keeping PKI smart cards via client-authenticated TLS** versus **registering FIDO2/WebAuthn passkeys** across: hardware/compatibility, credential provisioning, identity binding, user verification, channel/name binding, revocation, backup devices, and session governance. Never assume one side is universally stronger in every system.

### Non-Sensitive Design Exercise

Create a **hypothetical authentication workflow table** with roles: user, card, reader, PKI service, and application. Map from issuance to login verification, marking:

- Which data is **public**: certificate, public key, and some metadata.
- Which data must be **protected**: private key, PIN, and sensitive provisioning details.
- Which step proves **private key possession**.
- Which step checks **certificate/revocation** and **account mapping**.
- Which mechanism prevents signature replay and access via a fake site.
- Upon card loss or offboarding, **which items must be revoked**.

Never enter, record, or share **real users' PINs, private keys, `.p12` key files, recovery info, or session cookies**. This is a design review exercise, not instructions to access an unauthorized system.

### Review Questions

1. How do smart cards, X.509 certificates, public keys, and private keys differ?
2. Why can "card + PIN" be MFA even though the user only uses one token?
3. How does a card activation PIN differ from a password sent to a server for verification?
4. Why is merely holding a `.cer` file insufficient to impersonate the private key holder?
5. What must a verifier check beyond a valid signature?
6. What roles do `Key Usage`, `EKU`, and `certificatePolicies` play?
7. Why must a PIV card's card authentication key (not requiring a PIN) not be confused with cardholder PKI-AUTH?
8. How do client-authenticated TLS and WebAuthn resist phishing via different binding mechanisms?
9. If the private key is non-exportable, what risks can workstation malware still pose?
10. Why might an unexpired card need to be denied login?
11. Why does removing a card not automatically revoke all login sessions?
12. What controls are needed in PIN reset, card replacement, or backup card issuance?
13. Can AAL3 be concluded automatically just because a card has a PIN and a CA-signed certificate?

## 18. Official References and Conclusion

The standard sources below should be consulted in the version applicable to the organization when drafting real policies:

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): multi-factor cryptographic authenticators, activation secrets, phishing resistance, assurance levels, and authenticator management.
- [NIST SP 800-63B – Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): specific requirements for cryptographic keys, activation PINs, protocols, and phishing-resistant binding mechanisms.
- [NIST FIPS 201-3 – Personal Identity Verification](https://pages.nist.gov/FIPS201/FIPS201.html): PIV card architecture, keys/certificates, PINs, and issuance lifecycle.
- [NIST FIPS 201 – PIV Cardholder Authentication](https://pages.nist.gov/FIPS201/authentication/): descriptions of PKI-AUTH, PKI-CAK, certificate verification, card activation, and challenge signatures.
- [IETF RFC 5280 – Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://datatracker.ietf.org/doc/html/rfc5280): certificate paths, X.509 fields, and CRL processing.
- [IETF RFC 8446 – TLS 1.3](https://datatracker.ietf.org/doc/html/rfc8446): TLS protocol, including certificate-based client authentication.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): public-key authentication and RP ID/origin binding for comparison with smart card mechanisms.
- [Microsoft Learn – Smart cards](https://learn.microsoft.com/en-us/windows/security/identity-protection/smart-cards/smart-card-windows-smart-card-technical-reference): examples of smart card logon deployment and differences among workstation mechanisms.

**Key takeaway:** **a digital certificate is not a secret key, a PIN is not an OTP, and inserting a card alone does not prove MFA**. A trustworthy card + PIN method must verify **private key** possession and **PIN** activation, validate **CA chain – purpose – validity – revocation – identity**, use a protocol with **session binding and replay protection**, and protect **issuance, recovery, and issued sessions**.

A truly secure system does not stop at asking **"are the card and PIN right?"**—it also asks: **"how are keys protected, which CAs does the system trust, are revoked cards detected, and if a card is lost or a session is hijacked, does the response path preserve the desired assurance level?"**
