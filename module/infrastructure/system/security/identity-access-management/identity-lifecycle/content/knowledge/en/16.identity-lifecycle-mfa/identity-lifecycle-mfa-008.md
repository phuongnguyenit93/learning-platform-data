# MFA Enrollment in IAM Identity Lifecycle Management

## 1. What is MFA enrollment?

**MFA enrollment** is the process of binding one or more **authenticators** to the right identity/account so the system can demand stronger authentication evidence when a user logs in or performs a sensitive action. In **Identity and Access Management (IAM)** lifecycle management, enrollment is a critical security step of **Joiner** and continues to be managed across **Mover–Leaver**.

**Multi-Factor Authentication (MFA)** typically relies on independent factor categories:

- **Something you know:** Memorized secret, e.g., password/PIN.
- **Something you have:** Enrolled device or security key capable of proving possession.
- **Something you are:** Biometric characteristics, often used as an unlock/protection step for an authenticator when permitted.

**MFA enrollment is not simply "flipping an MFA toggle."** The system must be able to answer:

1. Has this identity been established with a valid working relationship?
2. Who is requesting authenticator enrollment, through which session or channel?
3. Does the authenticator type meet risk policy and desired assurance levels?
4. Is the device/key genuinely under the registrant's control?
5. Has the authenticator been verified to work before marking it `ACTIVE`?
6. How is the authenticator used, replaced, recovered, and revoked throughout the entire lifecycle?

For example: an employee receives an IdP account, enrolls a FIDO2 security key, and completes a valid challenge. The IdP then binds the credential to the right identity and can require that key at login. Merely sending an email saying "please enable MFA" is not proof that enrollment is complete.

## 2. Distinguishing MFA, enrollment, authentication, and recovery

| Concept | Question | Output |
|---|---|---|
| **Identity proofing** | Is the person for whom an identity is created truly the claimed principal? | Sufficiently trustworthy identity verification result |
| **MFA enrollment** | Which authenticator has been bound to the right identity? | Credential and authenticator binding record |
| **MFA authentication** | Does the logging-in user prove current control of a valid authenticator? | Authentication result and session per policy |
| **Step-up authentication** | Does a sensitive action require stronger auth evidence than the current session? | Additional authentication for a specific transaction |
| **Authenticator replacement** | Should an old device/key be replaced with a new device/key? | Approved new authenticator; old credential revoked |
| **Account recovery** | How can a user who lost login methods regain their account? | Verified recovery with account-takeover risk controls |
| **Authorization (RBAC/ABAC)** | Which resources may the identity access? | Permissions granted per policy |

Enrollment and authentication are related yet occur at **two different points in time**. An unverified device should never become a trusted login factor merely because a client sends a device ID. Conversely, one successful MFA login does not automatically grant extra permissions to financial systems.

One must distinguish **IAL** (assurance about proofed identity), **AAL** (assurance about authentication method), and **FAL** (federated assertion assurance) if the organization applies this reference framework. Never infer that because an account uses strong MFA, its initial identity origin was necessarily well proofed.

## 3. Why is MFA enrollment a high-risk step?

An attacker can **take over an account without stealing existing MFA** if they find a way to enroll their own authenticator onto the victim's account. Common vulnerabilities include:

- A new user only knows a username and a shared temporary password yet can already add an MFA device.
- Helpdesk approves adding a new phone number based only on guessable questions or public info.
- An enrollment link in email is forwarded or stolen, lacking binding to the exact account and session.
- A user is logged in with an old hijacked session; the UI allows enrolling another authenticator without re-authenticating.
- Bootstrap tokens have no expiration, are not single-use, or get written into logs.
- A weak recovery channel can be used to remove strong MFA, rendering strong policies meaningless on paper.

**Enrolling a new authenticator alters an account's security attributes**, so it typically requires protection at least commensurate with replacing or recovering an authenticator. In particular, administrative accounts, payment privileges, and sensitive data require high-trust processes.

## 4. Commonly enrolled authenticator types

| Method | High-level operation | Phishing resistance | Enrollment considerations |
|---|---|---|---|
| **FIDO2/WebAuthn security key** | Key holds private key, registers public key with RP/IdP | Can resist phishing via RP/origin binding | Protect challenge, RP ID, origin, user verification, and device management |
| **Passkey** | WebAuthn credential created on device/platform; may sync depending on type | Has RP-binding traits, resists phishing when verified per protocol | Distinguish **device-bound** vs. **syncable** credentials per policy |
| **TOTP app** | App generates time-based codes from a shared secret | **Not phishing-resistant**: codes can be relayed to fake sites | Protect secret/QR, require entering code to confirm, anti-replay |
| **Push authenticator** | App receives prompt and user approves | Standard push is **not inherently phishing-resistant** | Prevent MFA fatigue, transaction binding, number matching if supported |
| **SMS/voice OTP** | Codes sent over telecom networks | Not phishing-resistant and carries SIM-swap risk | Consider restricting for sensitive systems per policy |
| **Recovery code** | Emergency code used when authenticator is lost | Does not replace primary MFA and can leak if mis-stored | Generate randomly, single-use, protect display and store verifier safely |
| **Certificate / enterprise device authenticator** | Private key or certificate tied to managed device | Depends on protocol design and policy | Manage issuance, devices, certificate revocation, key lifecycle |

**Two codes from the same app do not create two independent factors.** MFA must examine factor provenance and independence. A method can be considered a **multi-factor cryptographic authenticator** if its design combines possession with user verification such as PIN/biometrics protecting the key, though meeting a specific assurance level still depends on policy and authentication parameters.

### 4.1. Passkeys are not always equivalent to admin hardware keys

WebAuthn passkeys can be **synced across a device ecosystem** or **bound to a physical device**. Both have the advantage of binding login to valid domains, yet privileged account policies may require managed devices or non-exportable/non-syncable keys. Hence, verified authenticator properties must be recorded per platform capabilities rather than applying a blanket label "passkey = highest level."

### 4.2. TOTP and SMS are not phishing-resistant

Users can inadvertently type OTP codes onto fake pages where codes are used immediately on the real service. For high-risk apps, prioritize **phishing-resistant** methods matching IdP capabilities and organizational policy, rather than treating "one more code" as sufficient against every attack.

## 5. Prerequisites prior to enrollment

An MFA enrollment request should concurrently check **identity, business relationship, session strength, operation authorization, and risk**.

### 5.1. Identity and engagement relationship

- **HRIS/HCM** or authoritative contract source confirms the Joiner or current identity.
- **Identity proofing** has satisfied account-creation requirements per policy.
- Identity ID / worker ID is accurately mapped to the IdP account.
- The account is not blocked due to incident, suspension, or Leaver.
- Cases before start date or in `PRE_HIRE` may enroll only if allowed by policy, with business access still restricted until the proper time.

A valid HR record **does not yet prove the person holding the device is that employee**. Especially during remote initial MFA setup, the bootstrap process must bind the right human to the proofed identity.

### 5.2. Operation authority and re-authentication

- Target account comes from server-side authentication context or an authorized request; never trust browser-claimed `user_id`.
- If an authenticator already exists, adding a new one usually requires **recent re-authentication** with a sufficiently strong method or step-up.
- If **no MFA exists yet**, a bootstrap flow based on authoritative identity verification, protected enrollment tokens, and explicit risk conditions is required.
- For privileged accounts, consider enrollment on managed devices and additional checks per policy.
- When indicators of account compromise exist, never allow adding new authenticators based solely on suspicious sessions.

### 5.3. Session anti-forgery

- Use only protected HTTPS/TLS channels and official IdP domains.
- Enforce CSRF protection for cookie-based interfaces.
- Every enrollment session has a **request ID, challenge/nonce**, TTL, and binding to the exact identity.
- Rate-limit attempts to block brute force or verification spam.
- Never expose secrets, seeds, sensitive challenges, bootstrap codes, or tokens in URL queries, logs, or analytics.
- Re-check account status and policy **before commit**, preventing enrollment completion after an account was just locked.

## 6. General MFA enrollment workflow

A secure enrollment flow can be divided into steps:

1. **Initialize:** IAM/IdP identifies enrollment reason, identity ID, allowed methods, and risk policy.
2. **Assess bootstrap:** Does the user already have a trusted authenticator or is this initial enrollment? Pick the right verification path.
3. **Create controlled session:** Issue a short-lived challenge or enrollment transaction bound to the exact account.
4. **Initialize authenticator:** User performs credential creation on the device or receives seed/QR per the chosen protocol.
5. **Prove control:** Server verifies challenge response, signature, or valid OTP, not merely receiving registration payload.
6. **Check policy:** Do the method and authenticator traits meet requirements for the account type?
7. **Commit binding:** Persist credential ID, public key, or protected secret with needed metadata; transition to `ACTIVE` atomically.
8. **Provide backup option:** Enroll a second authenticator or controlled recovery to prevent lockout.
9. **Notify and audit:** Record timestamp, method type, outcome, context, and alert on new authenticator addition.
10. **Post-enrollment check:** Verify authenticator usability per workflow; continue monitoring anomalies.

```mermaid
flowchart TD
    A["Enrollment request from right identity"] --> B["Check HR/identity status and policy"]
    B --> C{"Trusted authenticator exists?"}
    C -->|Yes| D["Recent auth / step-up via existing authenticator"]
    C -->|No| E["Bootstrap from proofing / authoritative activation channel"]
    D --> F["Enrollment session bound to identity + challenge + expiry"]
    E --> F
    F --> G["Enroll FIDO2 / TOTP / push per policy"]
    G --> H["Verify proof of possession / user verification"]
    H --> I{"Satisfies policy?"}
    I -->|No| J["Do not activate, handle error/exception"]
    I -->|Yes| K["Store credential and metadata securely"]
    K --> L["Check account version; prevent duplicates/races"]
    L --> M["Transition ACTIVE, audit, and notify"]
    M --> N["Set up approved backup/recovery"]
    N --> O["Allow usage per AAL and JML policies"]
```

The diagram shows a general flow. Specific protocols vary significantly across WebAuthn, TOTP, and push apps. **Never apply a single generic challenge check across all methods.**

## 7. WebAuthn/FIDO2 and passkey enrollment

**WebAuthn/FIDO2** uses asymmetric cryptographic key pairs. At registration, the authenticator generates a credential for a **Relying Party (RP)**; the server keeps the public key and credential identifier, while the private key must remain protected by the authenticator or corresponding platform.

### 7.1. Conceptual steps

1. User initiates enrollment at a **valid origin** of the IdP/RP.
2. Server generates an **unpredictable, short-lived, single-registration challenge** and configures RP ID, user handle, allowed algorithms, and user verification policy.
3. Browser/client calls the WebAuthn API to create the credential on the authenticator.
4. Authenticator generates keys and returns registration data, optionally including attestation per device and policy.
5. Server verifies **challenge**, ceremony type, origin, RP ID hash, data structure, algorithm, and relevant user presence/user verification flags.
6. If policy demands attestation or managed devices, evaluate evidence per that policy; never assume all devices supply trusted attestation.
7. Server binds **credential ID/public key** to the right identity ID and stores metadata.
8. Status becomes `ACTIVE` after commit; subsequent logins use fresh challenges and authenticator signatures.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / Client
    participant I as IdP / WebAuthn RP
    participant K as Key / Passkey Authenticator
    U->>I: Request to add authenticator
    I->>I: Verify session, enrollment authority, and risk
    I-->>B: registration options (challenge, rpId, user, UV)
    B->>K: WebAuthn create()
    K->>K: Create credential and perform UP/UV per policy
    K-->>B: Attestation / credential response
    B->>I: Send registration response
    I->>I: Verify challenge, origin, rpIdHash, type, flags, algorithms
    I->>I: Check policy and store credential ID/public key
    I-->>U: Enrollment succeeded, write audit
```

### 7.2. Sample metadata structure

```json
{
  "identity_id": "identity-4821",
  "authenticator_id": "authn-209",
  "type": "WEBAUTHN",
  "credential_id_ref": "cred-5f2a",
  "public_key_ref": "pubkey-5f2a",
  "user_verification_required": true,
  "credential_policy": "PHISHING_RESISTANT_V2",
  "enrolled_at": "2026-11-23T09:10:00Z",
  "status": "ACTIVE"
}
```

This is an **illustrative record**, not a standard WebAuthn response. In real apps, store sufficient attributes for authentication and policy enforcement, such as key algorithm, signature counter when supported, and verified device/method details.

**The server never stores the private key of a WebAuthn authenticator.** Private keys must never be exported from an authenticator merely for administrative convenience. If a user loses a device, use a backup authenticator or controlled recovery.

### 7.3. Critical controls

- Verify exact **origin and RP ID** so credentials cannot be enrolled for another domain.
- Bind challenges to **exact session, person, and expiration**; prevent replay.
- Check **user verification** when required by policy; never equate user presence with user verification.
- Do not treat "no attestation" as registration failure in all cases; enterprise policy dictates whether it is mandatory.
- Distinguish **syncable** vs. **device-bound** credentials if device assurance is managed; never assert every passkey is non-exportable hardware.
- Be cautious with signature counters: synced devices may behave differently; this is a supporting signal rather than a standalone compromise indicator.
- Review duplicate, anomalous, or disallowed credential enrollments.

## 8. TOTP enrollment via authenticator app

**TOTP (Time-based One-Time Password)** uses **a shared secret** between verifier and code-generating app plus time to compute short-lived OTPs. A typical flow includes a QR code holding a configuration URI or a secret string delivered over a protected interface.

### 8.1. Proper workflow

1. User has passed bootstrap/re-authentication conditions.
2. Server generates a **sufficiently random secret** and stores it in `PENDING` state, linked to the exact account/enrollment session.
3. Authenticator app scans the QR or enters the secret via a protected mechanism.
4. User submits a TOTP code generated by the app.
5. Server validates the code, time window, and attempt rate limits; prevents reusing an already-accepted OTP per policy.
6. Only upon successful verification is the authenticator **activated** for the account.
7. Initialization code/QR must not remain displayed indefinitely; expired enrollment sessions are cleaned up securely.
8. Write audit and recommend enrolling a backup method.

### 8.2. Common mistakes

| Mistake | Risk |
|---|---|
| Marking `ACTIVE` as soon as QR is shown | Has not proven the user controls the app/secret |
| TOTP secret appears in URL logs or tickets | Others can generate codes like the account owner |
| Allowing unlimited code attempts | Increases brute-force feasibility |
| Overly wide time window or no anti-replay | Codes can be reused or attack window widened |
| Storing secret in uncontrolled plaintext | Easy to copy all seeds if database leaks |
| Treating TOTP as phishing-resistant | Codes can be relayed in real time |
| No lost-device plan | Users get locked out and helpdesk faces social engineering |

**TOTP secrets differ from password verifiers.** The verifier needs the secret to compute/check codes, so secrets typically must be **encrypted and access-controlled at rest** or protected via suitable cryptographic mechanisms; they cannot be replaced with a simple one-way hash while still verifying TOTP conventionally.

### 8.3. Sample secret-free status record

```json
{
  "identity_id": "identity-4821",
  "authenticator_id": "authn-210",
  "type": "TOTP",
  "state": "ACTIVE",
  "secret_location_ref": "vault-ref-opaque",
  "proof_of_possession_verified": true,
  "last_accepted_time_step": 18810023,
  "enrolled_at": "2026-11-23T09:15:00Z"
}
```

`last_accepted_time_step` merely illustrates tracking to prevent code reuse within an acceptance interval. Production designs must handle concurrency control and clock drift properly; never put real secrets or QR codes containing secrets into examples, audits, or logs.

## 9. Push MFA and more limited methods enrollment

Push apps can enroll a device using a key generated on the device, account binding, and challenge exchanges. **Some systems only send approve prompts**, while stronger systems supply number matching, transaction context, and on-device verification.

### 9.1. Push enrollment

- Prove the registrant is authorized to bind the device.
- Accurately bind the app instance/device key to the identity ID.
- Require **proof of control** over the device via a verified challenge.
- Rate-limit enrolling multiple devices in a short window or from unusual sources.
- Notify via a previously trusted channel when a new device is added.
- During login, curb **MFA fatigue** caused by attackers spamming approval prompts.

**Number matching reduces accidental approvals**, yet does not by itself turn every push MFA into a phishing-resistant method. Assurance depends on channel binding, cryptography, transaction context, and exact design.

### 9.2. SMS and voice OTP

SMS/voice OTP can be useful when devices lack support for stronger methods, yet carries **SIM swap, number porting, and code-phishing** risks. Adding or changing a phone number must be treated as a **sensitive authenticator change**, not just updating a phone field in an HR profile.

For sensitive systems, prioritize methods matching phishing-resistance needs. Where SMS remains necessary by policy, manage risk and maintain an upgrade roadmap.

## 10. Bootstrap: first-time MFA enrollment in the Joiner lifecycle

**Bootstrap** is challenging because a new hire **does not yet have a trusted MFA authenticator** to re-authenticate with. The system cannot demand "use your old MFA" when no MFA exists yet.

Example new-hire workflow:

1. HRIS emits an approved Joiner event with identity/worker ID, start date, and manager.
2. The new hire completes **identity proofing** per policy: remote or in-person, checked against authoritative sources.
3. IAM/IdP creates the account in a staged state without business permissions beyond needed activation scope.
4. The new hire receives an **invitation/enrollment transaction** via a verified channel—time-limited, single-use, and bound to the right account.
5. The user sets up their initial auth method and enrolls a permitted MFA type.
6. Server verifies proof of possession and authenticator policy before transitioning to `ACTIVE`.
7. The user sets up a governed **backup or recovery option**.
8. Once the engagement takes effect and permission conditions are approved, IAM grants/activates required accounts and entitlements.

### 10.1. Do not use a temporary password as sole proof

If a temporary password is sent to a compromisable email inbox, an attacker gets the password and can enroll their own MFA. Therefore, bootstrap flows must **combine identity proofing evidence and sufficiently trusted issuance channels**, rather than treating temporary-password knowledge as enough.

### 10.2. Pre-provisioning is not pre-authorization

Enterprises can prepare accounts prior to day one to issue devices and support new hires. Yet **completing MFA enrollment does not automatically activate business access** when the HR engagement has not taken effect or approvals are incomplete. Those conditions must be checked separately.

## 11. Adding a second authenticator and designing backups

Someone with only one MFA device easily gets locked out upon losing it. Organizations can encourage enrolling **an independent backup method** while still protecting the operation of adding new methods.

### 11.1. Adding a new device

A secure flow should:

1. Require a valid login session and **recent MFA/step-up** using a trusted authenticator per policy.
2. Resolve the identity server-side; never let the client specify someone else's account.
3. Create a fresh enrollment session with its own challenge, short TTL, and attempt limit.
4. Verify control of the new authenticator.
5. Check policy on device type, allowed count, and fraud signals.
6. Save to the authenticator list and send a security notification.
7. Let users view and recognize devices enrolled to their account.

**Adding a new authenticator must not weaken recovery or automatically delete an existing strong method.** When replacement is needed, verify the new one before revoking the old one where conditions allow.

### 11.2. Lost device

Options may include:

- Using an enrolled backup security key/passkey.
- Using a securely stored single-use recovery code.
- Using a recovery flow with identity verification and risk-based approval.
- Contacting support under a role-restricted workflow with auditing and anti-social-engineering controls.

**Losing a device is not a reason to skip all verification.** If account compromise is suspected, prioritize revoking suspicious sessions/credentials and investigating before allowing new devices to be added.

## 12. Recovery codes and secure recovery policy

Recovery codes handle situations where users cannot use their primary authenticator. Because they bypass part of the normal MFA flow, **recovery is one of the most targeted attack links**.

Design should:

- Generate codes with **sufficient randomness**, bounded quantity, each code single-use.
- Display only during controlled steps, encouraging storage in a password manager or other safe option.
- Never send codes in plaintext inside emails, tickets, or logs.
- Store **protected verifiers** instead of raw codes where design permits; check and mark used atomically.
- Limit attempts, alert on unusual use, and allow revoking codes.
- After recovery use, require binding a new authenticator via a sufficiently trusted flow.
- Never allow a used or expired recovery code to be reused.

### 12.1. Helpdesk-assisted recovery

Support staff can face **social engineering** to add an attacker's device. Workflows should have:

- Identity verification via approved methods, not merely guessable secret questions.
- Verification of ticket, scope, and recovery reason.
- Additional approval or separation of duties for privileged accounts.
- Detection and independent notification to the user regarding authenticator changes.
- Audit trail of approver, timestamp, outcome, and status of old authenticators.

Never **disable MFA indefinitely** just to help a user log in. If an exception is needed, require a reason, approver, expiration, and commensurate compensating controls.

## 13. MFA enrollment and Mover lifecycle

When a user changes roles, MFA enrollment usually **does not need to be repeated entirely** if existing authenticators still meet policy. However, new privileges and risk may require changes.

| Mover event | Question | Appropriate action |
|---|---|---|
| Moving from low-sensitivity group to finance | Does the authenticator satisfy the new access policy? | Require a stronger method or step-up if needed |
| Granted production admin privileges | Is a device-bound security key / managed device required? | Check authenticator type, device, and permission approvals |
| Switching to remote work | How do login and device risks change? | Evaluate contextual policy without granting extra permissions |
| Changing manager | Who holds authority to approve recovery/exceptions? | Update approval routing |
| Changing legal entity or tenant | Can credentials work at the new RP/IdP? | Evaluate federation and require separate enrollment if needed |
| Privileged account revoked | Is there a separate authenticator tied to privileged access? | Revoke privileges and sessions; manage credentials per policy |

**Adding strong MFA does not replace RBAC/ABAC or SoD checks.** A person with a strong authenticator still must not retain obsolete groups when changing roles.

### 13.1. Step-up vs. re-enrollment

- **Step-up:** Using an enrolled authenticator to re-prove control for a sensitive operation.
- **Re-enrollment:** Enrolling anew or replacing an authenticator, e.g., when the old device fails policy or is lost.
- **Re-proofing:** Re-verifying the human's identity if initial trust is insufficient or impersonation is suspected.

These three terms should not be used interchangeably.

## 14. MFA and Leaver: timely revocation

When an employee leaves or a contractor expires, the Leaver workflow must terminate access **no matter how strong their MFA was**.

A typical Leaver workflow:

1. Receive authoritative termination event from HRIS/VMS/sponsor.
2. Lock or disable the IdP account per effective time and risk level.
3. Revoke sessions, refresh tokens, and controlled access paths.
4. Revoke groups, roles, and direct permissions at the IdP and apps via SCIM/APIs or manual workflows.
5. Disable credentials/authenticators bound to the account per account and retention policies.
6. Handle local accounts, API keys, SSH keys, and independent credentials.
7. Reconcile state at target systems and store completion evidence.

### 14.1. Is deleting the authenticator enough?

**No.** Deleting a TOTP seed or WebAuthn credential prevents using that MFA method for new logins, yet:

- An SSO/app session may still be active.
- A refresh/access token may remain valid depending on system behavior.
- A SaaS local account may have its own password.
- Technical groups/roles/credentials still hold permissions.

Thus, **MFA de-enrollment is part of offboarding**, not a replacement for disabling accounts and revoking entitlements.

### 14.2. Multiple valid engagements

If an individual ends assignment A while keeping active contract B, do not automatically delete all authenticators merely because one source reported a termination. IAM must resolve identities/accounts linked to each engagement and corresponding policies. When access to a specific tenant or IdP expires, credentials in that tenant may require revocation without breaking another still-authorized account.

## 15. Service accounts and boundaries of MFA enrollment

**Service accounts, bots, CI/CD runners, and workload identities** are not humans holding a phone or security key to enter OTPs. For machine identities, use suitable authentication mechanisms:

- Platform-issued workload identities based on deployment environment and provenance evidence.
- Certificates, mTLS, cryptographic keys, short-lived tokens, or workload-to-workload federation.
- Secret manager/vault, rotation, and least privilege for workloads.
- Owners identified via service catalog, CMDB, or deployment systems.
- Revocation when the workload retires or owner/business engagement changes per policy.

Never use **a personal account with shared TOTP for multiple services** as a default solution; that makes secret protection hard, blurs accountability, and complicates offboarding.

Still, **humans administering service accounts** may need phishing-resistant MFA when accessing consoles, vaults, or credential-issuance operations. When an employee owner changes roles or leaves, IAM must transfer ownership and review administrative access without arbitrarily breaking workloads that must keep running.

## 16. IdP, SSO, SCIM, RBAC/ABAC, and MFA policies

Components of an IAM system carry distinct responsibilities:

| Component | Role regarding MFA enrollment | Must not be assumed |
|---|---|---|
| **HRIS / identity source** | Supplies relationship status, effective date, manager | HRIS itself verifies MFA devices |
| **Identity proofing** | Establishes trust in who is enrolling initially | Proofing automatically creates MFA credentials |
| **IdP** | Manages authenticators, authN, MFA policy, sessions | IdP knows every local permission across all SaaS apps |
| **SSO / SAML / OIDC** | Passes authN results across systems via assertions/tokens | MFA claim in token proves all enrollment workflows passed current policy |
| **SCIM / provisioning** | Creates/updates/disables users and groups in apps | SCIM is a universal MFA enrollment protocol |
| **RBAC / ABAC** | Decides permissions by role/attributes; may demand higher authN for resources | Strong MFA automatically grants more roles |
| **IGA / Access governance** | Approvals, reviews, SoD, JML tracking | Turning on MFA causes residual access to vanish automatically |
| **PAM** | Demands stronger authenticators for privileged tasks | All admin privileges are governed via a single IdP |

### 16.1. Communicating MFA information across federation

An application can require the IdP to prove a session met a specific **authentication context**. In OIDC or SAML, claims/attributes regarding method or assurance can be used under an explicit trust contract.

Never trust a mere client-asserted string like `mfa=true`. The recipient must verify **issuer, signature, audience, auth timestamp, and mapping policy**. A validly signed assertion that is too old or lacks the required context does not automatically satisfy a sensitive app's step-up requirement.

## 17. Data design for authenticator management

One identity can enroll **multiple authenticators** with different assurance levels and states.

| Logical attribute | Example | Purpose |
|---|---|---|
| `identity_id` / `account_id` | `identity-4821` | Link right principal and account |
| `authenticator_id` | `authn-209` | Internal key identifying authenticator |
| `type` | `WEBAUTHN`, `TOTP`, `PUSH` | Identify type and protocol |
| `enrollment_method` | `JOINER_BOOTSTRAP`, `STEP_UP` | Trace how device was added |
| `status` | `PENDING`, `ACTIVE`, `REVOKED` | Control usage eligibility |
| `credential_reference` | Key ID or protected secret location | Keep secrets out of audit |
| `policy_version` | `MFA-ENROLL-V3` | Explain approval conditions |
| `enrolled_at` / `last_used_at` | ISO 8601 time | Audit and review |
| `revoked_at` / `revocation_reason` | Timestamp and reason | Incident investigation and Leaver |
| `assurance_properties` | `phishing_resistant` if verified | Enforce appropriate policy |
| `device_management_ref` | Device reference if present | Enterprise device control |
| `risk_and_review_state` | `REQUIRES_REVIEW` | Handle anomalous enrollments |

### 17.1. Suggested states

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING: Passed bootstrap / re-auth
    PENDING --> ACTIVE: Proof of possession and policy PASS
    PENDING --> EXPIRED: Expired before completion
    PENDING --> REJECTED: Failed policy
    ACTIVE --> SUSPENDED: Risk / temporary lock
    SUSPENDED --> ACTIVE: Approved recovery
    ACTIVE --> REVOKED: Lost device / replaced / Leaver
    SUSPENDED --> REVOKED: Engagement ended / incident
    REVOKED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
```

This is an **illustrative state machine**. Real systems may need states per enrollment transaction and per credential. **Never transition `PENDING` to `ACTIVE` merely because the user viewed the QR or clicked "Done."**

### 17.2. Concurrency and failure states

If two sessions concurrently enroll devices, IAM must prevent overwriting authenticators or duplicating invalid activations. Use **transaction IDs, versioning, unique credential bindings, current-session checks, and atomic commits** as appropriate.

A request may time out after the server already committed the authenticator; clients should not endlessly create new credentials just because a success message was missed. Transaction status must be checked to allow safe retries.

## 18. Threats and control measures

| Threat | Attack mechanism | Risk-reduction control |
|---|---|---|
| **MFA enrollment hijack** | Attacker uses weak password or session to self-add authenticator | Recent auth/step-up, strong proofing, trusted-channel notification |
| **Enrollment token theft** | Invite link leaked or forwarded | Unpredictable token, short TTL, account/transaction binding, single-use |
| **QR/TOTP seed exposure** | QR shown in screenshots, logs, support tickets | Limit display, TLS, protect secrets, never log |
| **MFA fatigue** | Spam pushes until user taps approve | Rate limits, number matching, alerts, and blocking anomalous patterns |
| **Real-time OTP phishing** | Entering TOTP/SMS into fake site and relaying | Prioritize phishing-resistant authenticators |
| **SIM swapping** | Hijacking phone number to intercept OTP or recovery | Restrict SMS, control number changes, and evaluate risk |
| **Malicious helpdesk reset** | Impersonating employee to request MFA swap | Proofing, approval, SoD, and audit |
| **Stale session** | Old session retains ability to add authenticator after lock | Recheck source/account state prior to commit and revoke sessions |
| **Wrong identity linking** | Credential added to another user's colliding email | Server-side stable identity/account IDs |
| **Recovery bypass** | Recovery channel weaker than MFA policy | Sufficiently assured recovery, single-use codes, exception controls |
| **Overbroad device policy** | Allowing non-compliant devices on admin accounts | Classify device-bound/synced, risk-tiered policies |
| **Audit secret leakage** | Logging seeds/OTPs/challenges | Redaction, minimal audit metadata |

**No single control is sufficient alone.** Phishing-resistant authentication eliminates one class of attacks, yet enrollment still needs protection over credential-binding rights, recovery channels, and admin-performed changes.

## 19. Auditing and operational metrics

The MFA process requires auditing to answer: **who enrolled which method, via which trusted workflow, and when was it activated or revoked?**

### 19.1. Audit data to include

| Field | Meaning |
|---|---|
| `event_id` / `request_id` | Transaction lookup key |
| `identity_id` / `account_id` | Exact bound principal |
| `event_type` | `MFA_ENROLLMENT_REQUESTED`, `MFA_ENROLLED`, `MFA_REVOKED` |
| `authenticator_id` / `method` | Logical method and device/credential |
| `enrollment_context` | Bootstrap, step-up, recovery, or admin-assisted |
| `verification_result` | Whether proof of possession/UV and policy passed |
| `policy_version` | Basis of applied policy |
| `requested_at` / `verified_at` | Latency and decision timestamps |
| `initiator` / `approver` | Operator or exception approver |
| `risk_signals` | Required security signal codes, no excessive PII |
| `result` / `correlation_id` | Link processing steps, support investigations |

Sample audit record **containing no TOTP seed, passkey private key, SMS OTP, or recovery code**:

```json
{
  "event_id": "mfa-event-2026-0141",
  "event_type": "MFA_ENROLLED",
  "identity_id": "identity-4821",
  "account_id": "idp-user-4821",
  "authenticator_id": "authn-209",
  "method": "WEBAUTHN",
  "enrollment_context": "JOINER_BOOTSTRAP",
  "verification_result": "PASSED",
  "policy_version": "MFA-ENROLL-V3",
  "verified_at": "2026-11-23T09:10:00Z",
  "result": "SUCCESS",
  "correlation_id": "request-8910"
}
```

### 19.2. Useful metrics

- **Enrollment completion rate:** Share of users completing verified enrollment.
- **Time to enrollment:** Time from approved Joiner to active authenticator.
- **Phishing-resistant coverage:** Share of accounts holding policy-compliant phishing-resistant methods.
- **Authenticator backup coverage:** Share of accounts with valid backup options.
- **Enrollment anomaly rate:** Enrollment requests from risky sessions, devices, or locations.
- **Recovery/re-enrollment rate:** Re-enrollment rate due to lost devices or incidents.
- **Suspicious device additions:** Devices added under unusual conditions.
- **Leaver credential revocation time:** Delay in revoking authenticators/credentials after Leaver.
- **Audit completeness:** Share of events containing identity, method, policy version, and verification result.
- **Helpdesk override rate:** Exceptions needing admin-assisted enrollment and approval.

Never optimize solely for MFA enablement rate. **A phishable MFA method enrolled through a weak bootstrap flow still leaves significant risk.**

## 20. Practical scenario: remote employee issued a passkey

Suppose **Linh** is hired as an analyst, worker ID `W-4821`, start date 01/12. Linh works remotely and accesses reporting systems via SSO.

### Phase A — Joiner and proofing

HRIS confirms contract, manager, and start date. IAM creates identity ID `identity-4821` and a staged IdP account. Linh completes identity proofing via an approved channel to prove she is the hired person.

### Phase B — MFA enrollment

IdP creates a new passkey enrollment transaction with its own challenge and expiration. Browser and authenticator perform WebAuthn registration. IdP verifies origin, RP ID, response, and user verification per policy, then saves Linh's public key and credential ID.

Linh enrolls a policy-accepted backup method. The system **never asks Linh to share passwords, private keys, TOTP seeds, or recovery codes with the helpdesk**.

### Phase C — Activation and initial permissions

On the effective start date, IAM checks HR status, proofing outcome, and MFA enrollment. IdP permits login per policy. SCIM/API provisions accounts or groups into collaboration tools; RBAC/ABAC limits reporting permissions to Linh's projects.

**Having enrolled a passkey does not mean receiving admin privileges.** Business entitlements still require approval.

### Phase D — Mover to sensitive privileges

A year later, Linh is assigned tasks requiring access to sensitive financial data. Policy may require a **managed, device-bound security key**, depending on risk. If the existing credential does not meet it, IAM runs an additional enrollment via recent MFA/step-up and related approvals.

Old project permissions must still be revoked. A strong MFA key does not make stale permissions valid.

### Phase E — Lost device

Linh loses her phone. Linh uses a backup key or controlled recovery; IdP revokes the authenticator bound to the lost device and requires sufficiently strong verification to enroll a new device. If device compromise is suspected, related sessions and credentials are also handled.

### Phase F — Leaver

When Linh's contract ends, HRIS emits a Leaver event. IAM disables the IdP account, revokes related permissions and sessions in applications, disables credentials per policy, and **reconciles actual state**. Linh having previously enrolled strong MFA does not permit retaining access after departure.

## 21. Important test scenarios

| Test scenario | Expected outcome |
|---|---|
| Joiner has valid HR record but no proofing yet | Disallow enrollment/activation beyond what policy permits |
| New hire receives expired invite link | Reject and require fresh bootstrap transaction |
| Enrollment token reused | Reject replay; do not create duplicate authenticator |
| User submits someone else's account ID | Server prevents binding credential to unauthorized account |
| Old hijacked session requests adding MFA | Blocked without appropriate recent auth/step-up |
| WebAuthn challenge mismatch | Do not create ACTIVE credential |
| Wrong WebAuthn origin or RP ID | Reject registration |
| WebAuthn missing user verification when policy mandates | Reject or keep pending |
| Authenticator lacks attestation when policy does not require | Do not reject merely for lacking attestation |
| Policy requires device-bound key, client uses syncable credential | Accept only if compliant with policy; otherwise choose another method |
| TOTP QR displayed without valid OTP entered yet | Keep `PENDING`, do not activate |
| TOTP OTP replayed or guessed repeatedly | Reject, rate-limit, record audit trail |
| Push MFA spammed continuously | Rate-limit, alert, and defend against MFA fatigue |
| Anomalous SMS number change | Additional verification; never update recovery channel from self-declared data alone |
| Admin adds device for privileged account | Approval, proofing, and audit per policy |
| User loses all devices | Independent recovery, no indefinite MFA disable |
| Recovery code reused | Reject second attempt |
| Adding MFA while HR emits Leaver mid-transaction | Block commit, do not resurrect account |
| Mover needs higher authenticator level | Require appropriate method; do not auto-grant extra permissions |
| App session persists after de-enrollment | Do not mark all access revoked; handle sessions/tokens |
| Service account needs machine-to-machine login | Use workload identity/secret rotation; do not force personal TOTP |
| Two concurrent sessions enroll same credential | Enforce uniqueness/transaction and avoid invalid state |
| Audit log emitted after enrollment | Contains no secret/OTP/recovery code/private key |

## 22. Common mistakes to avoid

| Mistake | Consequence | Remediation |
|---|---|---|
| Needing only a temporary password to enroll first MFA | Attacker with temp password easily takes over account | Secure proofing/bootstrapping and session binding |
| Marking TOTP active just by clicking "QR scanned" | User has not proven control of secret | Require and verify valid OTP |
| Not verifying WebAuthn origin/challenge/RP ID | Insecure credential binding | Verify ceremony server-side |
| Treating all MFA as phishing-resistant | Still vulnerable to OTP phishing or push fatigue | Prioritize phishing-resistant when needed |
| Letting new authenticators be added without recent auth | Hijacked session opens long-term login path | Step-up and risk assessment |
| Using SMS as highest method for all accounts | SIM swap and code phishing | Assess risk, use stronger methods |
| Lacking secure backups or recovery | Users losing devices get locked out, helpdesk forced to bypass | Backup methods and controlled recovery workflows |
| Logging QR seeds, OTPs, or recovery codes in audit | Authentication secrets exposed | Store only permitted metadata and redact |
| Only removing MFA for Leaver without disabling account | Sessions or other permissions remain valid | Offboard IdP, sessions, tokens, and entitlements |
| Mover only elevates MFA without revoking old permissions | Residual access keeps growing | RBAC/ABAC, access reviews, reconciliation |
| Treating MFA policy as a boolean flag | Unknown method, strength, and status | Store authenticator metadata and policy version |
| Enrolling MFA using an email colliding with another user | Credential bound to wrong identity | Server-side stable identity/account IDs |
| Using a human's TOTP for bots or CI/CD | Shared secrets hard to govern, personal dependency | Workload identity and secret manager |
| Uncontrolled helpdesk resets | Social engineering can defeat all MFA | Approvals, proofing, SoD, and auditing |

## 23. Principles to remember

**MFA enrollment is the process of establishing a justified link between an identity and an authenticator**, enabling subsequent authentications to reach higher assurance. To deploy effectively in the IAM lifecycle:

1. **Verify the right person and authoritative relationship:** Especially during initial Joiner and recovery.
2. **Protect the enrollment action itself:** Recent auth/step-up, short-lived bootstrap tokens, CSRF/replay protection, and attempt limits.
3. **Verify control of the authenticator before activation:** WebAuthn challenge, TOTP OTP, or appropriate proof-of-possession mechanism.
4. **Prioritize phishing-resistant methods** when risk demands; understand limitations of OTP, SMS, and push.
5. **Manage multiple authenticators with lifecycles:** Additional enrollment, backups, states, revocation, lost devices, and secure recovery.
6. **Never weaken MFA via recovery:** Helpdesk and reset channels need commensurate controls.
7. **Connect JML:** Joiner enrolls securely, Mover raises assurance when needed while revoking old permissions, Leaver blocks access and disables credentials.
8. **Distinguish IdP/SSO, SCIM, and authorization:** MFA proves authenticator control, not business entitlements.
9. **Handle machine identities separately:** Use workload identities and credential lifecycles, not personal OTP enrollment flows.
10. **Verify actual state and log safely:** Never confirm completion solely from a button click, API response, or an `mfa_enabled` flag.

**Conclusion:** MFA enrollment truly improves security only when **the right person enrolls the right authenticator through a trustworthy workflow**, and when those authenticators continue to be managed, revoked, and reconciled alongside the entire identity lifecycle. This is an important layer of defense, yet **does not replace** RBAC/ABAC, auditing, deprovisioning, or reducing **residual access**.
