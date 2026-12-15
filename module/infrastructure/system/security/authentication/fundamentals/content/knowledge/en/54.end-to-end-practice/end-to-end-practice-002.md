# Identifying Identity and Factors: Modeling Principals and Authentication Factors in an End-to-End Flow

A secure authentication system begins with two deceptively simple questions: **who is requesting access, and what proof shows that the request genuinely comes from that principal?** The first question identifies the identity and principal. The second question identifies the authenticator and authentication factor. Confusing these concepts can cause a system to mistake an email for an identity, treat an IP address as an authentication factor, or assume any two code-entry steps constitute MFA.

This practice guides learners through building an identity and factor model for a complete authentication flow. Learners will identify principals, choose stable identifiers, classify authenticators, evaluate factor independence, bind assurance levels to actions, and design enrollment, sign-in, step-up authentication, recovery, and revocation steps.

The scope belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module: studying identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. The focus of this lesson is modeling identity and factors before selecting technologies or writing login flows.

## Learning Objectives

After this practice, learners can:

- Distinguish a real-world entity, digital identity, account, identifier, principal, subject, credential, authenticator, and factor.
- Identify the types of principals to authenticate: human users, administrators, workloads, or federated identities.
- Choose a stable internal identifier and link external identities by issuer and subject.
- Classify proof into knowledge, possession, and inherence; recognize contextual signals that are not factors.
- Evaluate whether one or more authenticators genuinely form MFA.
- Compare resistance to phishing, replay, and compromise across passwords, OTP, push, passkeys, and certificates.
- Determine appropriate assurance levels for each action and risk.
- Model enrollment, authentication, step-up, recovery, and revocation of authenticators.
- Produce decision tables, flow diagrams, data models, and test suites for an authentication system.

## 1. Practice Problem

Imagine an online learning portal with learners, instructors, and operations staff. Users can sign in with an internal account or an account from an organization-approved identity provider. The system supports passwords, passkeys, and a fallback MFA method. Some sensitive operations require recent re-authentication.

Key actions:

| Action | Example | What the System Needs to Verify |
|---|---|---|
| Normal access | View learning pages, view schedule | The principal has a valid, authenticated account |
| Profile changes | Change email, recovery phone number | Legitimate account owner; session is fresh enough and may need step-up |
| Credential management | Add or remove passkey, change password, enroll MFA | The actor controls the account via existing proof |
| Sensitive data access | Download transcripts, export personal data | Principal is authorized and authentication level meets policy |
| Administration | Change permissions, manage users | Administrative identity verified at high assurance |
| System integration | A workload calls a data-sync API | Workload identity and workload permissions are verified |

The problem does not ask you to immediately pick an authentication vendor. First, answer:

1. What types of principals exist?
2. Which identifier represents each principal?
3. Which authenticators does the system rely on to verify the principal?
4. Which categories do those factors belong to, and are they independent?
5. Which actions require higher assurance?
6. When a credential is lost or compromised, how does the system recover and revoke it?

## 2. Distinguishing Identity, Account, and Credential

These terms are closely related but cannot be used interchangeably.

| Concept | Meaning | Example |
|---|---|---|
| Entity | A person, organization, device, or workload existing within the business scope | A student or a sync service |
| Digital identity | Set of attributes and relationships the system uses to represent an entity | Learner profile with internal ID and status |
| Account | An entity's record and permission set within a specific service | Account on the learning portal |
| Identifier | Value used to look up or reference an identity/account | Email, username, employee ID, subject ID |
| Principal | Entity brought into a security context by the system to evaluate access | User after successful authentication |
| Subject | Principal identifier in a token or access decision | Internal subject claim |
| Credential | Secret or proof used in an authentication mechanism | Password verifier, private key, TOTP secret |
| Authenticator | Device, application, or mechanism producing authentication proof | Passkey on phone, security key, TOTP app |
| Authentication factor | Category of attribute/proof the verifier relies upon | Knowledge, possession, inherence |
| Claim | Assertion about a principal transmitted or derived | Verified email, group, role, authentication time |
| Session | Interactive state maintained after authentication | Browser session with a session cookie |

### 2.1. Email Is Not an Identity

Email is usually an identifier or contact attribute. It can change, be forwarded, revoked, reassigned to someone else, or remain unverified. Two systems can also use the same email for two different accounts.

Therefore:

- Do not use email as an immutable primary key for identity.
- Do not automatically merge two accounts solely because their emails match.
- Distinguish user-declared email from verified email.
- When an email changes, update the attribute/identifier through a controlled process.
- Record the source and verification timestamp of attributes if policy requires.

A person may have multiple emails or change emails over time while remaining the same internal identity. Conversely, an email address can be recycled after a previous owner leaves an organization.

### 2.2. Choosing a Stable Internal Subject

The system should issue a stable internal identifier without mutable business meaning. Illustrative example:

~~~text
principal_id = usr_01J8M7K4...
~~~

This identifier links accounts, credentials, sessions, audit events, and permissions. Do not embed mutable emails or usernames into every data relationship as if they were permanent identifiers.

For workloads, use dedicated workload or service account subjects rather than impersonating humans. A service may have multiple deployment identities depending on the environment and required permissions.

### 2.3. Authentication Differs from Authorization

Authentication answers: “Is the proof sufficient to trust that the principal is the claimed subject?”

Authorization answers: “Which actions on which resources is this principal permitted to perform?”

A successful login does not mean the user is allowed to view everyone's transcripts. Similarly, a token containing a role claim does not replace per-resource permission checks. Identity and factors provide context for access decisions; authorization policy must still be evaluated separately.

## 3. Identifying Principal Types

Before choosing factors, determine who or what is accessing the system.

| Principal | Example | Common Recognition Mechanism | What to Watch |
|---|---|---|---|
| End user | Learner, instructor | Internal account, passkey, password, MFA, or federation | Needs recovery experience and phishing protection |
| Administrator | Operations staff | Workforce identity, passkey/security key, strong MFA | High privilege; needs step-up and clear audit |
| Workload | Sync service, background job | Workload identity, certificate, managed identity, or short-lived key | No personal passwords; manage machine credential lifecycle |
| Application client | Web app, mobile app, CLI | Client ID and appropriate client authentication mechanism | Client ID alone proves neither identity nor permissions |
| Federated identity | User authenticated by external IdP | IdP issuer and subject mapped to internal principal | Must verify tokens/assertions and linking rules |
| Delegated principal | App acting on behalf of a user | Token with actor/delegation context | Must distinguish originating user and acting app |

### 3.1. Users and Workloads Do Not Share Credential Models

Users may use passwords, passkeys, OTPs, or user certificates. Workloads typically use certificates, managed identities, workload federation, or short-lived credentials.

Do not:

- Embed an employee's password in a cron job.
- Share a single API key across multiple services.
- Grant a workload permissions equivalent to a personal admin account.
- Use an operator's email as the subject of a service account.
- Allow a user's token to be reused as a machine identity without a delegation policy.

For workloads, the key questions are which workload it is, where it runs, which trust domain issued its credential, and which APIs it is allowed to call.

## 4. Linking Identities from Multiple Sources

A user might sign in with an internal account today and a federated account tomorrow. The system must link both methods to the same principal without creating account takeover opportunities.

### 4.1. Using Issuer and Subject for External Identities

In OIDC, the pair of issuer and subject identifies a single identity within that issuer's scope:

~~~text
external_identity_key = (issuer, subject)
~~~

Example:

~~~text
issuer  = https://idp.example.edu
subject = 00u8abc123
~~~

A subject is meaningful only within the trust domain of that issuer. Never assume subjects from two different issuers are the same person even if the strings match.

For SAML, use the NameID or subject identifier per the federation agreement and consider the scope/persistence of the issued identifier. Do not pick an arbitrary display attribute as a linking key if the federation contract does not guarantee uniqueness and stability.

### 4.2. Why Not Auto-Link by Email Alone?

Suppose an internal account has email `learner@example.edu`. An external IdP sends an assertion with the same email. If the system auto-links solely by email, an email verification flaw, domain reassignment, or IdP misconfiguration could allow an external account to take over the internal account.

A safe linking workflow should:

1. Require the user to already be signed into the target account using an existing authenticator.
2. Have the user explicitly initiate linking another IdP or account.
3. Redirect to the official IdP and verify the response.
4. Validate issuer, audience, signature, expiry, state/nonce, and federation conditions.
5. Confirm the external identity is not already linked to another principal per policy.
6. Record the link and send a notification.
7. Allow the user to view and revoke links in account management.

If linking must be supported when the user no longer has an old authenticator, use a recovery/identity-proofing process with commensurate assurance. Never treat a matching email as sufficient proof.

### 4.3. Identity Attributes Need Provenance

For every claim or attribute, record:

- Who issued it?
- How was it verified?
- Can it change?
- Does it expire or require re-verification?
- Is it used for sign-in, contact, authorization, or display only?
- Is it permitted to overwrite internal attributes?

For example, an email sent by an IdP might only be a contact attribute. Administrative roles must come from a trusted authorization source, not automatically from an uncontracted claim.

## 5. Recognizing Authentication Factor Categories

A common model divides authentication factors into three categories:

| Factor Category | Question | Example |
|---|---|---|
| Knowledge — something the user knows | What secret does the principal know? | Password, PIN, passphrase |
| Possession — something the user owns/controls | Which device or key does the principal control? | Security key, private key, OTP-generating authenticator |
| Inherence — biometric characteristic | Which biological trait does the principal have? | Fingerprint, face, voice in a suitable verification mechanism |

Classification must inspect the actual mechanism, not just the product name. A phone may hold a passkey and require a PIN or biometric to unlock. In that case, the authenticator can combine possession with user verification on the device.

### 5.1. Knowledge Factors

Knowledge factors are secrets the user must remember or know:

- Password.
- Passphrase.
- PIN used to verify against a specific system.
- Certain shared secrets used in authentication procedures.

Strengths are ease of deployment and no special hardware required. Weaknesses include phishing, guessing, reuse, keylogging, or leaks via other breaches.

Security questions like school name, birth date, or pet name typically have low entropy, are easily found on social media, and are hard to rotate. They should not be used as standalone authentication factors for important accounts.

### 5.2. Possession Factors

Possession factors rely on controlling a device, key, or credential carrier:

- FIDO2 security key.
- Private key inside an authenticator.
- App generating TOTP using a shared secret.
- Smart card or certificate token.
- Phone receiving OTP via SMS, with lower assurance and reliance on mobile networks.

Merely having a device listed in an account profile does not prove the user controls that device at sign-in time. The system needs challenge-response or another possession verification mechanism bound to the transaction with replay protection.

### 5.3. Inherence Factors

Inherence factors use biological traits such as fingerprint or face. On passkey platforms, biometrics are typically used locally to unlock the authenticator or perform user verification.

Distinguish clearly:

- The website receives a verification result from the authenticator per the protocol.
- The website typically does not receive and need not store raw fingerprint/facial images.
- Biometrics may not be changeable like passwords if compromised.
- Biometric sensors and matching processes have limits, false accepts, and false rejects.
- Biometrics do not automatically resist phishing unless coupled to an origin-bound authentication protocol.

Do not call every Face ID or fingerprint prompt an independent server-side MFA factor. If biometrics only unlock a private key on the device, accurately describe its role as local user verification of the authenticator.

### 5.4. Signals That Are Not Factors

| Signal | Proper Role | Why Not a Factor on Its Own |
|---|---|---|
| IP address | Context/risk signal | Can change, be shared via NAT/VPN, or be spoofed at some layers |
| Geographic location | Context/risk signal | Does not prove the principal controls a secret or authenticator |
| User-agent/browser | Context/risk signal | Easily spoofed or identical across many people |
| Device fingerprint | Recognition/risk signal | Not strong proof of possession; mutable and privacy-invasive |
| Email address | Identifier/contact attribute | Knowing an address does not prove mailbox control |
| Phone number | Identifier/contact channel | Knowing a number does not prove SIM or device control |
| CAPTCHA | Anti-automation control | Does not prove user identity |
| Session cookie | Session bearer credential | Represents session state; if stolen, can be replayed |

Context can trigger policy to require step-up or deny access. Never add IP, browser, and location together as “three MFA factors.”

## 6. An Authenticator Is Not the Same as a Factor

An authenticator is the device or mechanism that produces proof. One authenticator may use one or more factors.

| Authenticator | Associated Factor or Attribute | Notes |
|---|---|---|
| Password | Knowledge | Secret verified against a server-side verifier |
| TOTP app | Possession | App holds seed; time-limited code, but vulnerable to phishing/relay |
| SMS OTP | Possession via phone number/SIM control | Risks of SIM swap, forwarding, SS7, and phishing |
| FIDO2 security key | Possession; may have user verification | Signature bound to RP ID/origin and challenge |
| Passkey on phone | Possession; may combine local PIN/biometric UV | May sync or be device-bound depending on credential type |
| Smart card + PIN | Possession + knowledge | PIN unlocks private key; assurance depends on implementation |
| Client certificate + private key | Possession | Requires verifying chain, purpose, subject mapping, and certificate status |
| Biometric unlock of passkey | Device-local inherence combined with authenticator possession | Server receives assertion, not necessarily biometric data |

Do not count screens, button taps, or entered codes to determine factor count. Identify the independent proof categories each step genuinely requires.

## 7. When Is a Flow Truly MFA?

MFA (multi-factor authentication) requires at least two factors from distinct categories used to verify the same session or transaction under a meaningful policy.

Examples:

| Flow | Is It MFA? | Explanation |
|---|---|---|
| Password + PIN using the same password store | Not by default | Both may be knowledge |
| Password + TOTP app | Yes, if TOTP authenticator is independently controlled | Knowledge combined with possession |
| Password + SMS OTP | Usually treated as two categories, but SMS possession carries high risk | Must evaluate SIM swap, phishing, and recovery |
| Password + security key | Yes | Knowledge + possession |
| Passkey requiring user verification on authenticator | May satisfy multiple attributes in one ceremony | Must evaluate how the authenticator enforces UV and policy assurance |
| Two OTP codes sent over two channels | Not automatically MFA | Both are usually channel-based possession; check for genuine independent factors |
| Password + familiar IP address | No | IP is context, not a factor |
| Password + CAPTCHA | No | CAPTCHA is an anti-automation control |
| Security key + same security key unlocked by PIN | May be possession + knowledge within one authenticator | Must rely on authenticator properties and attestation/assurance |
| Password + secret question | Should not be considered strong MFA | Both are knowledge and questions are usually weak |

### 7.1. Factor Independence

Two factors must be sufficiently independent that losing one does not automatically expose the other.

Ask:

- Are both factors stored in the same place?
- Can an attacker controlling one device obtain both?
- Can the same phishing page capture both proofs?
- Can a weak recovery workflow bypass both?
- Do both rely on the same key or the same protection channel?
- Does a single unlock operation expose both password and OTP?

For example, password and TOTP on the same phone may be convenient, but risk depends on how the app stores secrets and protects the device. Co-location on one device does not automatically negate MFA, yet independence and shared compromise must be analyzed.

### 7.2. MFA Does Not Equal Phishing-Resistant

MFA reduces risk when a password leaks, yet remains vulnerable to real-time phishing. An adversary-in-the-middle phishing site can relay both password and OTP to the real website and steal the session cookie or token.

Phishing-resistant authentication binds proof to the verifier/origin or a trusted channel, such as properly configured FIDO/WebAuthn. SMS OTP, email OTP, and TOTP generally do not provide phishing resistance comparable to passkey/WebAuthn.

## 8. Evaluating Authenticators by Attack Resistance

| Method | Phishing | Replay | Revocation/Replacement | Notes |
|---|---|---|---|---|
| Password | Easily captured by fake sites | Can be replayed if leaked | Change password and revoke sessions | Needs password hashing, rate limit, and blocklist |
| SMS OTP | Vulnerable to relay/phishing | One-time, short-lived codes reduce replay after use, but can be relayed before expiry | Change number or method; SIM processes carry risk | Should not be sole method for high-risk actions |
| Email OTP | Phishable if mailbox is compromised | Must be single-use with TTL | Change email channel and revoke tokens | Mailbox is often the recovery channel, not an independent factor by default |
| TOTP | Vulnerable to real-time relay | Time step limits window, yet server must prevent reuse per policy | Reset enrollment and rotate seed | Protect seed and prevent brute force |
| Push approval | User can be tricked into approving | Challenge/number matching reduces some abuse | Revoke device or enrollment | Prevent push fatigue; display clear transaction details |
| Passkey/WebAuthn | Strong phishing resistance via origin/RP ID binding | Fresh one-time challenge and request-bound signature | Revoke credential ID; enroll another authenticator | Must verify challenge, origin, RP ID, signature, and UV |
| Client certificate | Harder to phish than passwords if private key is protected and TLS binding is sound | TLS handshake has freshness; must check policy and status | Revoke certificate/rotate key | Requires PKI management, identity mapping, and revocation |

This table is a high-level comparison. Configuration, implementation, device, protocol, and recovery processes can substantially alter actual assurance.

### 8.1. Challenges and Replay Prevention

In challenge-response mechanisms, the server generates a random challenge bound to the session or transaction, time-limited, and accepted only once. The authenticator signs or computes a response to that challenge.

A sound challenge should be:

- Sufficiently random and unpredictable.
- Bound to the right principal or credential context.
- Given a short TTL appropriate to the protocol.
- Marked consumed atomically.
- Never reused across transactions.
- Verified together with origin, RP ID, or audience per protocol.

TOTP uses time instead of a per-request challenge. The server must constrain the time window, rate limit attempts, and consider tracking state to prevent the same code from being accepted multiple times within the same window if policy requires.

### 8.2. Phishing-Resistant Does Not Eliminate All Risks

Passkeys resist phishing during authentication because assertions are bound to the RP ID/origin. Even so, you must still protect:

- The device and OS hosting the authenticator.
- Enrollment and account recovery flows.
- Sync keys and cloud accounts of the passkey provider.
- Session cookies and access tokens after login.
- Customer support and factor replacement workflows.
- Authorization policies for sensitive actions.

If a session token is stolen after successful passkey authentication, an attacker can continue using the session until it is revoked or expires. Phishing-resistant login does not replace session security.

## 9. Selecting Authentication Level per Action

Not every operation requires the same assurance. Set requirements based on the impact of account compromise, data involved, reversibility, and usage context.

| Action | Reference Requirement | Policy Example |
|---|---|---|
| View public learning content | Low | Valid session, account not locked |
| View personal content | Basic | Successful login, valid session |
| Change email or recovery number | Medium/high | Step-up with existing authenticator; change notification |
| Add or remove passkey/MFA | High | Recent re-authentication; confirm with existing factor; notify |
| Download sensitive data | High | MFA or passkey with user verification; session freshness |
| Change admin permissions | Very high | Phishing-resistant authenticator, step-up, audit, and approval if needed |
| Workload accessing sensitive API | Per trust policy | Workload identity, short-lived credential, narrow audience and scope |

This is an illustrative matrix, not a certified assurance standard. Organizations must set policies based on threat models, legal obligations, and required assurance.

### 9.1. Context Influences Decisions Without Adding Factors

A risk engine can evaluate:

- New or unseen device.
- Unusual IP/ASN and location.
- Login behavior deviating from baseline.
- Unusual request timing or velocity.
- Session elapsed time since last authentication.
- Recent changes to email, password, or recovery factor.
- Signals from threat intelligence or endpoint protection.

These signals help decide whether to require step-up, restrict permissions, or deny. Do not call them a second factor. A familiar IP does not turn password-only into MFA.

### 9.2. Freshness and Step-Up

A session established hours ago with strong authentication is not necessarily sufficient for key changes or privilege grants. Policy may require:

- Re-authentication within a defined time window.
- Using a specific authenticator for the operation.
- Verifying transaction details.
- Checking the session is not flagged for risk.
- Creating an audit event linked to the request and principal.

Freshness is a temporal property of authentication, not a new factor.

## 10. Designing the Authenticator Lifecycle

An authenticator does not appear only on the login screen. It has a lifecycle from enrollment through use, replacement, revocation, and deletion.

### 10.1. Enrollment — Registering an Authenticator

A secure enrollment flow requires:

1. Identifying the principal and target account.
2. Requiring existing authentication or appropriate identity proofing.
3. Generating a fresh challenge or enrollment transaction.
4. Binding the new credential to the right account.
5. Verifying the response before saving active status.
6. Storing required metadata without exposing private keys or secrets.
7. Notifying the account owner about the new authenticator.
8. Providing a way to revoke it if they did not perform the enrollment.

Do not allow a weak session or one freshly recovered via a hijackable channel to add a high-assurance authenticator without additional controls.

### 10.2. Authentication — Using an Authenticator

On every sign-in, the system must:

- Identify the intended principal/account.
- Select an authenticator accepted by policy.
- Issue a challenge or create a new authentication transaction when the protocol requires.
- Verify the proof, credential status, and transaction binding.
- Check that the account is active and the authenticator is not revoked.
- Build the authentication context for the session.
- Issue the session/token with appropriate expiry, scope, and assurance context.

Never issue a session merely because the client submits a flag like `authenticated=true`. The server must independently verify the result from the authenticator or trust provider.

### 10.3. Step-Up — Elevated Authentication

When a user performs a sensitive action:

1. Policy evaluates principal, action, resource, session freshness, and risk context.
2. If current assurance is insufficient, the server demands step-up.
3. Step-up challenge binds to the exact session and action.
4. User completes verification with an accepted authenticator.
5. Server verifies the response and records timestamp, method, and assurance.
6. Only the bound action is allowed to proceed.

Do not let a single step-up grant indefinite permission for unrelated operations. Transaction binding or scoping permission to a specific action may be necessary.

### 10.4. Recovery — Recovering an Authenticator

When a user loses a device or authenticator:

- Verify identity via a dedicated recovery process.
- Assess whether recovery factors are weaker than original factors.
- Apply waiting periods or restrict high-risk actions when appropriate.
- Notify via previously verified channels.
- Revoke the old authenticator if lost or suspected compromised.
- Enroll the new authenticator via the enrollment process.
- Review existing sessions, tokens, and recovery methods.
- Record an audit event and preserve decision evidence.

Recovery is part of the authentication boundary. A system with strong passkeys that permits changing the recovery email using only a secret question creates a weaker bypass path.

### 10.5. Revocation — Revoking an Authenticator

Revocation must be supported when:

- A device is lost or stolen.
- The user no longer controls the private key/seed.
- The credential shows signs of cloning or anomalous usage.
- An employee leaves the organization or a workload is decommissioned.
- A certificate expires, is revoked, or its private key is at risk of exposure.
- The user proactively removes the authenticator.

After revocation, verify that all related verifiers, sessions, and tokens have updated states. Removing a credential from the UI does not necessarily stop the credential from working on the server.

## 11. Identity and Authenticator Data Model

A clear data model prevents mixing up identifiers, credentials, and factors.

### 11.1. Principal and External Identity

Illustrative conceptual structure:

~~~yaml
principal:
  id: usr_01J8M7K4
  type: human
  status: active
  created_at: 2026-01-12T09:00:00Z
  identifiers:
    - type: email
      value: learner@example.edu
      verified: true
      primary: true
  external_identities:
    - issuer: https://idp.example.edu
      subject: 00u8abc123
      linked_at: 2026-02-02T10:30:00Z
~~~

This is an illustrative model. In real implementations, email and subject must follow schema, uniqueness constraints, and change policies. Do not store an IdP token as a long-term identifier in place of the issuer/subject pair.

### 11.2. Authenticator Registry

Illustrative metadata structure:

~~~yaml
authenticators:
  - id: authn_001
    principal_id: usr_01J8M7K4
    type: webauthn_passkey
    factor_categories:
      - possession
    user_verification: true
    phishing_resistant: true
    status: active
    created_at: 2026-02-02T10:35:00Z
    last_used_at: 2026-03-10T08:12:00Z

  - id: authn_002
    principal_id: usr_01J8M7K4
    type: totp
    factor_categories:
      - possession
    user_verification: false
    phishing_resistant: false
    status: active
    created_at: 2026-02-02T10:40:00Z
~~~

Do not store a passkey's private key in the application registry. For WebAuthn, store the credential public key, credential ID, and required protocol metadata. For TOTP, shared secrets must be protected via encryption and access control; never put seeds into logs or displayed records.

### 11.3. Store Verifiers, Not Raw Secrets

| Credential | Typical Server-Side Data Needed | Must Not Do |
|---|---|---|
| Password | Password hash/verifier with salt and KDF parameters | Store plaintext passwords |
| Passkey/WebAuthn | Credential ID, public key, counter/needed metadata | Request or store private keys |
| TOTP | Protected secret, enrollment state, and replay policy | Log seeds or OTPs |
| Client certificate | Trust chain, subject/SAN mapping, certificate status per policy | Trust certificate just because client sent a subject string |
| SMS/email OTP | Hash/verifier of temporary code, TTL, attempt count, purpose | Store codes in plaintext or allow unlimited reuse |
| Recovery code | Code verifier, used/revoked status | Store or redisplay codes after generation |

### 11.4. Separating Identity, Authenticator, and Session

One principal can have many authenticators. An authenticator can be revoked while the account remains. A session is created from one or more authenticators and has its own authentication context.

Conceptual relationships:

~~~text
Principal
  ├── Identifiers
  ├── External identity links
  ├── Authenticators
  │     ├── Credential metadata
  │     └── Factor capabilities
  ├── Sessions
  │     ├── Authentication time
  │     ├── Authentication methods
  │     └── Assurance context
  └── Authorization assignments
~~~

Do not collapse everything into a single `login_type` field. Distinguish authentication method, factor category, authenticator ID, authentication time, issuer, and granted permissions.

## 12. Decision Table for the Learning Portal Problem

Suppose the learning portal supports internal users and instructors. Create an illustrative policy:

| Principal/Action | Accepted Authenticator | Additional Conditions |
|---|---|---|
| Learner views content | Passkey or password; MFA if policy requires | Active account, valid session |
| Learner changes email | Passkey or password + MFA | Recent authentication, notify old and new email |
| Instructor exports transcripts | Passkey with UV or approved MFA | Step-up, proper scope, audit event |
| Admin changes permissions | Phishing-resistant authenticator | Re-authentication, fresh session, audit and approval per policy |
| Workload syncs data | Workload identity/certificate | Narrow audience and scope, short-lived credential |
| User recovers account | Verified recovery flow | Restrict sensitive changes during waiting period if policy requires |

When finalizing the table, explicitly record which methods are fallbacks, under what conditions a fallback no longer suffices for assurance, and who approves exceptions.

## 13. Overview Diagram of the End-to-End Flow

~~~mermaid
flowchart TD
    A[User or workload requests access] --> B[Identify principal and account]
    B --> C{Identity linked and active?}
    C -->|No| D[Enrollment or identity proofing flow]
    D --> E[Link identifier and authenticator]
    C -->|Yes| F[Select authenticator per policy]
    E --> F
    F --> G[Challenge or verify credential]
    G --> H{Proof valid?}
    H -->|No| I[Rate limit, log event, and handle error]
    H -->|Yes| J[Create authentication context]
    J --> K{Action needs higher assurance?}
    K -->|Yes| L[Step-up with suitable authenticator]
    L --> M{Step-up succeeded?}
    M -->|No| I
    M -->|Yes| N[Evaluate authorization]
    K -->|No| N
    N --> O{Allowed?}
    O -->|No| P[Deny and audit]
    O -->|Yes| Q[Execute action and maintain session]
~~~

The diagram separates identifying the principal, verifying the authenticator, evaluating assurance, and authorization. Each step may belong to a different service, yet data contracts and trust boundaries must remain clear.

## 14. Detailed Flows: Enrollment and Login

### 14.1. Passkey Enrollment

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as Application
    participant A as Authenticator
    U->>RP: Already signed in and requests to add passkey
    RP->>RP: Step-up and generate fresh challenge
    RP-->>U: PublicKeyCredentialCreationOptions
    U->>A: Select authenticator and verify user
    A-->>U: Credential response
    U->>RP: Submit credential response
    RP->>RP: Verify challenge, origin, RP ID, user verification
    RP->>RP: Store credential public key and metadata
    RP-->>U: Notify passkey registered
~~~

Points to verify:

- Fresh challenge bound to session with expiry.
- Correct origin and RP ID.
- User handle bound to internal principal.
- Public key and credential ID stored securely.
- Credential not registered twice against policy.
- User receives notification and has a revocation path.

### 14.2. Login with Passkey

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as Application
    participant A as Authenticator
    U->>RP: Start sign-in
    RP->>RP: Generate random challenge
    RP-->>U: PublicKeyCredentialRequestOptions
    U->>A: Select passkey and verify user
    A-->>U: Signed assertion
    U->>RP: Submit assertion
    RP->>RP: Verify challenge, origin, RP ID, and signature
    RP->>RP: Verify credential active and account status
    RP-->>U: Create session with authentication context
~~~

If verification fails, do not create a session. Client responses should be helpful enough for the user to retry or use recovery without disclosing sensitive details about the account or credential.

## 15. Threat and Trust Boundary Analysis

Use the following table to identify where identities/factors can be attacked:

| Trust Boundary | Asset | Threat | Controls to Review |
|---|---|---|---|
| User ↔ browser | Password, OTP, passkey interaction | Phishing, malware, shoulder surfing | Clear origin, WebAuthn, device protection |
| Browser ↔ website | Credential, session cookie | XSS, CSRF, form injection, session theft | TLS, CSP, CSRF, cookie flags, input semantics |
| Website ↔ IdP | Assertion, ID token, access token | Wrong issuer/audience, replay, redirect abuse | Signature, issuer, audience, state, nonce, PKCE |
| App ↔ database | Password verifier, TOTP secret, public key | Data breach, privilege escalation | KDF, encryption, least privilege, audit |
| CI/CD ↔ artifact registry | Signing key, build credential | Dependency compromise, artifact substitution | Short-lived credentials, provenance, signature verification |
| Service ↔ service | Workload identity, certificate, token | Token theft, confused deputy, overbroad scope | Audience, mTLS/workload identity, rotation |
| Recovery channel ↔ account | Recovery token, email/phone | SIM swap, mailbox takeover, social engineering | One-time token, TTL, step-up, notification, delay |

### 15.1. Common Threats

- **Account enumeration:** differing responses disclose whether an account exists.
- **Credential stuffing:** using passwords leaked from other services.
- **MFA fatigue:** sending repeated pushes so the user approves reflexively.
- **OTP relay:** attacker forwards OTPs during a real-time phishing session.
- **Replay:** reusing an already accepted response or code.
- **Account linking abuse:** linking an external identity to a victim's account.
- **Authenticator enrollment abuse:** adding an attacker's factor after compromising a weak session.
- **Recovery bypass:** recovery workflow weaker than normal authentication.
- **Session theft:** stealing cookies or tokens after strong authentication.
- **Workload impersonation:** misusing client IDs or shared secrets to impersonate another service.

## 16. Step-by-Step Practice Exercise

Complete the exercise like a design review. You do not need to build a full application; you need to produce testable decisions.

### Step 1 — List Principals

List all principals that can access the system. At minimum include:

- Learner.
- Instructor.
- Administrator.
- Data-sync workload.

For each principal, record type (human/workload), account owner, identity source, and permission scope.

### Step 2 — Choose Identifiers

For each principal:

- Choose an immutable internal principal ID.
- List login identifiers and contact attributes.
- Record issuing source and verification status.
- Identify which attributes may change.
- Choose external identity keys if federated.

Do not use email as the primary key. If using OIDC, record the issuer/subject pair.

### Step 3 — Classify Authenticators

List supported authenticators:

- Password.
- TOTP.
- SMS OTP or email OTP if policy allows.
- Passkey/WebAuthn.
- Client certificate or workload identity for services.

For each type, note factor category, phishing resistance, replay resistance, revocation method, and recovery.

### Step 4 — Define Assurance per Action

List at least five actions. Mark which actions require session freshness, MFA, phishing-resistant authentication, or approval.

### Step 5 — Draw Enrollment and Login Flows

Draw diagrams or write sequences for:

- User enrolling a passkey.
- User signing in with password + TOTP.
- User performing step-up to change email.
- Workload calling an API with certificate/managed identity.

### Step 6 — Design Recovery

Describe how to handle when:

- User loses the phone holding their passkey.
- User loses their TOTP seed.
- Recovery email is changed.
- Administrator loses their security key.
- Workload certificate is compromised.

For each case, specify alternative proof, approvers, waiting period, notifications, and revocation actions.

### Step 7 — Create Test Matrix

Write at least eight positive and negative test cases. Must include:

- Valid and invalid credentials.
- Expired challenge.
- Already used challenge.
- Token with wrong issuer or audience.
- Passkey with wrong origin/RP ID.
- Locked account or revoked authenticator.
- Identity linking using matching but unverified email.
- Recovery after losing a factor.

### Step 8 — Review Consistency

Check that identifiers, factors, sessions, and authorization are not mixed together. A good decision explains why the proof is sufficient, which actions are permitted, and how to revoke during an incident.

## 17. Worksheet for Recording Results

Use the following table as a decision record.

| Field | Value to Record |
|---|---|
| Principal type | Human / workload / client / delegated |
| Internal principal ID | Stable ID, independent of email |
| Account source | Internal / federated / provisioned |
| Identifier | Username, email, employee ID, or subject |
| Identifier issuer | System issuing the identifier |
| Identifier verified | How and when verified |
| Authenticator | Password, TOTP, passkey, certificate... |
| Factor category | Knowledge / possession / inherence |
| Factor independence | Shared-dependency analysis |
| Phishing resistance | Yes/no/limited level and rationale |
| Replay protection | Challenge, TTL, one-time consume, counter, or policy |
| Enrollment proof | Proof prior to binding authenticator |
| Recovery method | Fallback method and assurance |
| Revocation path | How to invalidate authenticator/session |
| Allowed actions | Permitted resources and actions |
| Step-up requirement | Conditions and freshness |
| Audit evidence | Event ID, actor, timestamp, outcome |

### 17.1. Sample Entry for One Principal

~~~yaml
principal:
  id: usr_learner_1042
  type: human
  account_status: active
  identifiers:
    - kind: email
      value: learner@example.edu
      verified: true
      issuer: internal-account-service
  authenticators:
    - kind: webauthn_passkey
      factor_categories:
        - possession
      user_verification: true
      phishing_resistant: true
      status: active
    - kind: password
      factor_categories:
        - knowledge
      status: active
  policy:
    normal_access: passkey_or_password_plus_mfa
    sensitive_action: recent_phishing_resistant_authentication
~~~

The sample illustrates expression, not a standard schema. Real systems must specify data types, uniqueness checks, encryption, read/write permissions, and migration rules.

## 18. Acceptance Test Suite

| ID | Scenario | Expected Result |
|---|---|---|
| IDF-01 | User signs in with valid internal principal ID | Server maps to the right account |
| IDF-02 | Two accounts share an unverified email | Not automatically merged |
| IDF-03 | Two issuers share the same subject string | Creates two distinct external identities |
| IDF-04 | Email changes after verification | Principal ID unchanged; identifier updated per policy |
| IDF-05 | Valid password but locked account | No session created |
| IDF-06 | Valid password + TOTP | MFA completes per policy |
| IDF-07 | Password + familiar IP address | Not counted as MFA |
| IDF-08 | Already used OTP resubmitted | Rejected per replay policy |
| IDF-09 | Passkey assertion has wrong origin | Rejected |
| IDF-10 | Challenge exceeds TTL | Rejected |
| IDF-11 | Revoked authenticator | Cannot authenticate |
| IDF-12 | User adds passkey from old session | Step-up required per policy |
| IDF-13 | User recovers via recently changed email | Policy delay/controls applied; factor not bypassed automatically |
| IDF-14 | Workload uses another workload's credential | Rejected due to subject/audience/scope mismatch |
| IDF-15 | ID token sent to API as access token | API rejects due to wrong audience/token type |
| IDF-16 | User role claim comes from untrusted issuer | No permissions granted based on that claim |

### 18.1. Testing Factor Independence

Beyond functional tests, ask these questions:

- If the phone is compromised, can the attacker get both password and TOTP?
- If the mailbox is compromised, can the attacker reset both password and MFA?
- If the session cookie is stolen, can the attacker add a new authenticator?
- If a recovery code is leaked, can it be used multiple times?
- If an IdP is breached, are internal accounts automatically linked?

If answers show a single point of failure can bypass all factors, revise the design or document the risk and mitigations.

## 19. Common Modeling Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using email as primary key | Email change breaks links or confuses identities | Use immutable principal ID |
| Auto-linking accounts by email | Account takeover via untrusted claims or recycled email | Use issuer+subject and verify target account |
| Calling IP a factor | Misjudged MFA | Classify IP as context/risk signal |
| Counting password + PIN as two factors | Fake MFA | Treat both as knowledge if same nature |
| Assuming all OTP resists phishing | Vulnerable to real-time phishing relay | Use passkey/WebAuthn when phishing resistance is needed |
| Assuming passkeys solve recovery | Account still hijacked via weak recovery | Protect enrollment and recovery |
| Not distinguishing authenticator and factor | Wrong assurance and policy recorded | Store authenticator type and factor capabilities separately |
| Mixing users and workloads | Shared credentials, unclear audit | Separate principal types and credential policies |
| Creating session before full verification | Unauthorized session | Issue session only after server verifies |
| Removing authenticator only in UI | Credential still accepted | Revoke at verifier/server and test propagation |
| Using one MFA for all actions | Step-up privilege persists too long | Bind freshness and transaction context |
| Recovery weaker than login | Attacker bypasses strong factors | Design recovery per threat model and assurance |

## 20. Required Deliverables

A practice submission is complete when it includes all of the following artifacts:

1. **Principal inventory:** list of principal types and entities.
2. **Identity map:** internal principal ID, identifiers, issuers, and external identity links.
3. **Authenticator matrix:** authenticator types, factor categories, independence, phishing resistance, and revocation.
4. **Action assurance matrix:** actions and required authentication levels.
5. **Enrollment/login flow:** diagrams or sequence diagrams with challenges and trust boundaries.
6. **Recovery plan:** replacement methods, delays, notifications, and revocation.
7. **Test matrix:** positive/negative tests covering replay, phishing, identity linking, and recovery.
8. **Decision record:** rationale, assumptions, residual risks, and owners.

Merely listing “password + OTP + passkey” is not acceptable. Learners must explain which principal uses which credential, which factor category it belongs to, where proof is verified, and which actions policy permits.

## 21. Self-Check Questions

**Question 1.** Why should email not be an immutable primary key for identity?

**Hint:** Emails can change, be revoked, or be reassigned to someone else. Use a stable internal principal ID and store email as an identifier with verification status.

**Question 2.** In OIDC, why must external identities be linked by issuer and subject?

**Hint:** Subject is meaningful only within the issuer's scope. Two different issuers can assign the same subject string to two different people.

**Question 3.** Is password + familiar IP address MFA?

**Hint:** No. Password is a knowledge factor; IP is only a context/risk signal and proves neither possession nor inherence.

**Question 4.** Under what conditions can password + TOTP be considered MFA?

**Hint:** When password is knowledge, the TOTP authenticator proves possession, both factors are verified in the same transaction, and policy handles replay, rate limits, and enrollment appropriately.

**Question 5.** Why can OTP be phished despite a short lifetime?

**Hint:** An attacker can relay the code while it is valid and obtain a session from the real website. Short TTL reduces the replay window but creates no origin binding.

**Question 6.** How can passkeys use biometrics without the website storing biometric data?

**Hint:** The authenticator performs local user verification and signs the assertion. The website verifies the assertion and user verification flag per protocol without receiving biometric images.

**Question 7.** Why is step-up required when adding a new authenticator?

**Hint:** If a weak session is compromised, an attacker could attach their own authenticator to the account and maintain access. Step-up and notifications protect the binding process.

**Question 8.** If a user loses the phone containing their passkey, is automatically falling back to email sufficient?

**Hint:** Not by default. Recovery must be evaluated against assurance and account risk; email can be a weaker contact channel and requires additional controls.

**Question 9.** Is a client certificate with a subject matching the username sufficient for authentication?

**Hint:** Not yet. You must verify the chain, issuer/trust anchor, validity period, key usage/EKU, proof of private-key possession, revocation policy, and mapping of subject to principal.

**Question 10.** Does a successful login automatically grant administrative privileges?

**Hint:** No. Authentication verifies the principal; authorization policy determines which actions the principal may perform.

## 22. Principles to Remember

1. Identity represents the entity; account is the relationship with a service; identifier merely helps look up or reference.
2. Use a stable internal principal ID; with federation, link external identities by issuer and subject.
3. An authenticator is the device/mechanism producing proof; a factor is the category of attribute the proof relies on.
4. Knowledge, possession, and inherence are standard factor categories; IP, location, browser, and CAPTCHA are context or anti-abuse signals.
5. MFA requires factors from distinct categories with sufficient independence; multiple steps or multiple codes do not automatically make MFA.
6. OTP can be relayed; passkey/WebAuthn helps resist phishing when challenge, origin, and RP ID are properly verified.
7. Enrollment, step-up, recovery, and revocation are parts of the authentication lifecycle, not secondary features.
8. Authentication context does not replace authorization; every action still requires checking permissions and scope.
9. Do not store raw secrets when a verifier or public-key metadata suffices; protect secrets according to credential type.
10. A good identity/factor model must explain the principal, the proof, trust boundaries, assurance level, actions, and revocation mechanism.

The outcome of this practice is a reviewable and testable model: every principal has a clear identifier, every authenticator has a defined factor and lifecycle, every action has an appropriate assurance requirement, and every enrollment/recovery path is treated as part of the attack surface.
