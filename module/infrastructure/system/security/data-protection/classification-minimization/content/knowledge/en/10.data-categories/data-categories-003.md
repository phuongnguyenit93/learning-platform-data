# Authentication data

## 1. What is authentication data, and why must it be inventoried separately?

An online learning platform lets students sign in with a password, a multi-factor authentication (MFA) app, or an identity provider account. To operate, the system may process login emails, password hashes, passkey identifiers, one-time verification codes, session cookies, refresh tokens, failed login records, and account recovery information.

These items differ in sensitivity, purpose, and lifecycle. **Exposing an email address** can violate privacy and enable phishing; **exposing an active password or bearer token** can directly lead to account takeover; **improperly modifying an MFA status attribute or registered public key** can break authentication decisions even without reading any secret.

**Authentication data** is data collected, generated, or processed to **verify an assertion of identity or the validity of an accessing session/subject**. This category includes:

- **Secrets or authentication factors:** user-entered passwords, secret keys used by devices/services in protocols, and active OTP values.
- **Verifiers and references:** properly salted password hashes, passkey public keys, credential identifiers, and MFA enrollment metadata.
- **Session assertions and tokens:** session IDs, access tokens, refresh tokens, and device/session binding data.
- **Security metadata:** authentication timestamps, methods, outcomes, lock status, factor reset events, and necessary anti-abuse signals.
- **Recovery data:** one-time recovery codes, reset requests, and factors or workflows proving account control.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, inventorying and classifying this data category helps decide **which fields may be collected, which must be stored as verifiers rather than raw secrets, who can use them, what must stay out of logs, how long they are kept, and how they are handled in caches, copies, backups, and test environments**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **identity**, **authentication**, **authorization**, and **security audit** data, even though they often appear in the same flow.
2. Classify passwords, password hashes, tokens, sessions, MFA, passkeys, and federated identity data by secrecy level and modification impact.
3. Build an inventory and data flow for authentication data with owners, purposes, labels, sources/destinations, and retention.
4. Apply minimization so redundant secrets, biometrics, device histories, or personal info are not collected.
5. Design secure handling across registration, login, reset, MFA changes, sessions, SSO linking, and account closure.
6. Define safeguards for logging, telemetry, events, backups, data warehouses, and tests.
7. Assess risks of account takeover, authentication state tampering, token replay, and incomplete deletion/revocation.

## 2. Distinguishing Identity, Authentication, and Authorization

Three concepts are frequently conflated:

| Concept | Question | Illustrative Data |
| --- | --- | --- |
| **Identity** | Which subject is being referenced in the system? | `learner_id`, display name, linked account |
| **Authentication** | Is there sufficient evidence that the current subject controls the registered identity/credential? | Password verifier, passkey challenge, valid session/token |
| **Authorization** | What is the authenticated subject permitted to do on which resource in the current context? | Roles, scopes, policies, course/tenant permissions |

An email may serve as a **login identifier**, yet knowing the email alone does not prove the caller owns the account. A valid access token provides authenticated context, yet **does not automatically grant read access to every resource**. The backend must still enforce permissions per operation—for instance, ensuring students only view permitted profiles and progress.

### 2.1. Four Data Layers in a Login Event

```mermaid
flowchart LR
    USER["User / authenticator"]
    AUTH["Authentication service"]
    VER[("Credential verifier store")]
    SESSION[("Session / token state")]
    APP["Business API / policy"]
    AUDIT[("Filtered security audit")]
    USER -->|"username + authentication proof"| AUTH
    AUTH -->|"read verifier / credential metadata"| VER
    AUTH -->|"create or extend session"| SESSION
    SESSION -->|"trusted session context"| APP
    AUTH -->|"outcome, method, request ID"| AUDIT
    APP -->|"separate authorization check"| APP
```

This diagram is conceptual; not every system uses a separate credential store. What matters is that data paths are **purpose-restricted**: Business APIs do not need raw passwords; product analytics services do not need session tokens; audit systems should not store authentication factor values.

### 2.2. Credential, Authenticator, and Verifier

- **Authenticator:** a means or component used to prove control, such as a device holding a private key for a passkey, a TOTP-generating app, or a password known by the user.
- **Credential:** data binding an authenticator to an account, or proof verifiable under a protocol. The exact meaning depends on the mechanism.
- **Verifier:** the service or data needed to validate proof, such as a password hash, registered public key, or factor verification details.

Not every credential is a secret usable as a bearer token. A passkey public key can be stored to verify signatures, while the private key stays on the authenticator. Protection levels for **value confidentiality** and **integrity of the credential–account binding** must be evaluated separately.

## 3. Authentication Data Taxonomy

A practical inventory should subdivide into smaller groups instead of labeling everything `auth_data`.

| Group | Examples | Role | Primary Risks |
| --- | --- | --- | --- |
| **User-entered secret** | Submitted password, presented recovery code | Proving control | Exposure allows guessing or takeover |
| **Stored verifier** | Salted password hash; algorithm and work factor metadata | Verifying future logins | Offline guessing if verifier store leaks; tampering enables takeover |
| **One-time challenge** | OTP, reset link, nonce/challenge | Proving control in a short-lived flow | Replay, reuse, code guessing, leakage via URLs/logs |
| **MFA credential** | Protected TOTP secret, MFA enrollment state, recovery code verifier | Additional authentication/recovery factor | MFA bypass or loss of recovery capability |
| **Public-key credential** | Public key, credential ID, passkey enrollment state | Verifying authenticator signatures | Binding wrong key to an account, unauthorized deletion/modification |
| **Session data** | Session ID, session cookie, login state, expiration timestamp | Maintaining an authenticated session | Hijacking, fixation, reuse, improper revocation |
| **Token data** | OAuth access token, refresh token, API token | Carrying access rights per protocol | Stolen bearer tokens and replay |
| **Federated identity metadata** | Issuer, subject, audience, auth time, required claims | Linking login from IdP/SSO | Trusting wrong issuer/subject, receiving excess claims, mishandling tokens |
| **Authentication events** | Successful/failed logins, MFA changes, account locks | Investigation and abuse detection | Exposing access history, falsified audits, excessive retention |
| **Risk signals** | IP, device, request cadence, anomaly indicators | Attack mitigation, risk evaluation | Over-tracking, flawed inferences, spreading sensitive data |

**Classification note:** this is a technical taxonomy, not a legal rule or fixed security label. For instance, IPs and device identifiers may be personal data in certain contexts; active tokens must be protected as access secrets; a public key may not be secret yet requires strong protection against modification.

## 4. Classifying Protection Levels by Confidentiality and Integrity

### 4.1. Do Not Apply a Single Label to Everything

An illustrative taxonomy might include:

- `PUBLIC`: data explicitly approved for public release.
- `INTERNAL`: operational data intended strictly for defined internal scope.
- `CONFIDENTIAL`: personal or business data requiring restricted access.
- `RESTRICTED`: access secrets and data with severe consequences if exposed or tampered with.

Final labels are determined by organizational policy. The table below highlights how **confidentiality impact** and **integrity impact** can differ.

| Data Item | Confidentiality Requirement | Integrity Requirement | Explanation |
| --- | --- | --- | --- |
| Raw password during processing | Very high | High | Exposure allows takeover; must restrict lifespan |
| Salted password hash | High | Very high | Exposure enables offline guessing; tampering alters login validation |
| Active refresh token | Very high | Very high | Can mint new access tokens unless otherwise constrained |
| Active session cookie/ID | Very high | High | Can be used to hijack a session |
| TOTP secret | Very high | Very high | Exposure weakens the second factor; tampering disables/hijacks auth |
| Unused recovery code | Very high | Very high | Can bypass standard MFA/recovery steps |
| Passkey public key | Not necessarily secret | Very high | Registering or binding the wrong key breaks authentication |
| Credential ID | Depends on linkability | High | Requires accurate binding across account, credential, and relying party |
| MFA change audit | Restricted per personal data | Very high | Altering/deleting trails hinders takeover detection |
| Account locked status | Medium or high by context | Very high | Tampering can allow unauthorized access or cause denial of access |

Do not automatically make public keys or credential IDs public simply because the public key itself is not a secret. Metadata can link users, devices, and activities. Conversely, encrypting data does not remove the duty to classify it and manage retention.

### 4.2. Authentication Control Metadata Is Also Sensitive

Attributes such as `mfa_enabled`, `credential_revoked_at`, `password_reset_required`, `session_version`, `failed_attempt_count`, and `trusted_device_state` can determine who gets to sign in. If modified without authorization, the system may bypass verification steps or falsely lock accounts.

Therefore, control **write** permissions and update sources, not just display masking. Enabling/disabling MFA, adding credentials, and resetting accounts typically require auditable proof, appropriate alerts, and risk-based re-authentication.

## 5. What Authentication Data Truly Needs to Be Collected?

Each authentication method should have a **purpose-bound data contract**, avoiding "collect every factor just in case we need it later."

### 5.1. Purpose–Data Matrix

| Purpose | Data to Consider | Data Not Collected by Default | When to Collect? |
| --- | --- | --- | --- |
| Password login | Login identifier, user-provided password for verification | Date of birth, home address, occupation | At login step |
| Password-based account creation | Account info, password to generate verifier | ID document unless specifically required | When choosing this method |
| Passkey login | Credential ID, registered public key, challenge, and verification result | App-specific password, user biometric images | At passkey registration and use |
| TOTP MFA | Factor enrollment details, protected secret, short-lived code for verification | Personal contents stored on device | When user enables MFA |
| Email magic link | Email address, expiring token/reference, usage state | Password if method does not require one | When user requests a link |
| SSO/OIDC | Issuer, subject, necessary claims, token validation result | Full profile/contacts from IdP | Upon federated login |
| Brute-force detection | Failed attempts, rate, limited technical metadata | Full request bodies, precise location history indefinitely | When security events occur |
| Account recovery | Risk-appropriate recovery proof | Unnecessary static secrets or default ID photos | When initiating recovery workflow |

A system may require more than one factor due to genuine risk or obligations; **minimization does not mean dropping MFA or removing essential security signals**. However, if a product uses SSO without local password login, do not collect a separate password simply because a library includes a password field.

### 5.2. Progressive Enrollment

Learners can create an account via email or an appropriate method, then enroll a passkey/MFA at an explicit step; the system does not necessarily need phone numbers, document photos, and security questions at initial registration.

When adding a new factor, explain its benefit, re-verify the account if needed, and provide a safe recovery path. Do not turn "collecting less" into "unable to recover an account" when a device is lost. **Recoverability and takeover resistance** must be balanced against the risk model.

### 5.3. Do Not Use Static Personal Info as Default Secrets

Date of birth, home address, parents' names, or easily looked-up fields may not be sufficiently strong proof for authentication. Collecting extra static security questions increases personal data exposure without providing commensurate protection.

If legacy systems still use such mechanisms, evaluate migrating to safer recovery methods per policy; do not invent a list of personal facts "only the account owner knows" when secrecy cannot be assured.

## 6. Lifecycle of a Password

### 6.1. Raw Passwords Are Not Data to Store for "Future Use"

Conceptual processing path:

```mermaid
flowchart LR
    CLIENT["Password entry UI"]
    TLS["Protected transport channel"]
    VERIFY["Auth service / password verifier"]
    STORE[("Password hash + salt/params")]
    RESULT["Authentication decision"]
    CLIENT -->|"ephemeral password"| TLS
    TLS --> VERIFY
    VERIFY -->|"read verifier"| STORE
    VERIFY --> RESULT
```

The application needs the raw value long enough to check the password, yet **must never store the raw value, send it to analytics, output it to logs, email it, or return it to clients**. Password resets should establish a new verifier through a verified flow rather than sending back the old password.

### 6.2. Password Hashing Differs from General Data Hashing

Do not store plaintext, reversible encryption capable of recovering passwords, or fast hashes lacking proper guessing resistance. Use **proper password hashing** per current security guidance, such as Argon2id or an organization-approved scheme, with unique per-password salts, suitable cost parameters, and an upgrade path when needed.

Key points to remember:

- **Salt** does not need to be secret; it differentiates verifiers across identical passwords and helps resist precomputed table attacks.
- **Work factor/cost** must align with system capacity, security guidelines, and risk; do not hardcode a permanent constant for every system.
- **Pepper**, if used, must be managed as an independent secret in a key/secrets manager; do not store it in the same password database.
- **Verifier comparison** should be handled by a library providing appropriate comparison behavior; avoid writing custom hash schemes or manual secret comparisons.
- **Credential store** requires minimal read/write access, controlled access logging, and a plan for algorithm migration when necessary.

In a Spring Boot application using Spring Security, an illustrative example of using the `PasswordEncoder` interface:

```java
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;

public final class PasswordExample {
    private final PasswordEncoder encoder =
            PasswordEncoderFactories.createDelegatingPasswordEncoder();

    public String createStoredVerifier(String rawPassword) {
        // Use only in authenticated registration/password-change flows.
        // Never write rawPassword or verifier values to logs.
        return encoder.encode(rawPassword);
    }

    public boolean verify(String rawPassword, String storedVerifier) {
        return encoder.matches(rawPassword, storedVerifier);
    }
}
```

This is an **API illustration**, not a complete deployment configuration. Check the actual default encoder of your library version, organization-approved algorithm/cost settings, caller authentication, brute-force controls, uniform error handling, and verifier upgrades. Do not assume using a factory completes password security.

### 6.3. Verifier Retention

Verifiers may need to exist while the account uses password login. When a user switches methods, resets, or closes an account, determine whether any purpose or obligation remains to retain old verifiers; do not accumulate password hash histories indefinitely "for investigation."

If policy requires preventing password reuse, evaluate the comparison method and lifecycle of that reference data separately without storing raw passwords. For locked or suspected compromised accounts, retention and forensic evidence may have governed exceptions, which should not turn into an excuse to keep all credentials forever.

## 7. MFA and Recovery Data

### 7.1. TOTP: Long-Lived Secrets vs. Short-Lived Codes

TOTP typically relies on a shared secret between the authenticator app and verifier. Because that secret can generate valid authentication codes, it requires **strong protection at rest**, restricted system/personnel access, and exclusion from analytics and logs.

The TOTP code entered by the user is valid over a short time window and is not data to retain long-term. The system must enforce attempt limits, acceptance windows, and replay prevention where required by protocol and risk; do not display the secret again after enrollment merely for convenience.

### 7.2. Recovery Codes and Backup Factors

Recovery codes restore access when users lose their authenticator. Because they can bypass regular authentication steps, treat them as high-value secrets:

- Generate using a secure random source, limiting count and scope.
- Display/deliver via a protected flow; never send automatically in logs or regular emails.
- Store an appropriate verifier instead of plaintext where the method allows.
- Enforce single-use rules; mark codes consumed atomically.
- Provide workflows to revoke and reissue code sets once account control is proven.

Never store recovery codes in reporting systems or data warehouses. For auditing, log the "recovery code used" event, account, timestamp, and outcome per policy—**never log the code value**.

### 7.3. SMS/Email OTP and Distinct Risks

Codes sent via SMS or email may fit certain constraints and practical scenarios, but their resistance to phishing, channel hijacking, SIM swapping, or compromised email differs from cryptographically bound methods and other authenticators. Do not present all MFA methods as having equal strength.

Choosing to use a phone number is also a personal data collection decision: is it necessary for the chosen method, are there suitable alternatives, and will the phone number be sent to unintended recipients?

### 7.4. Changing Authentication Factors Is a Sensitive Operation

Adding a new passkey, disabling MFA, changing recovery emails, or reissuing recovery codes can decide account control. Verify:

1. Has the current subject authenticated at an assurance level suited for a sensitive operation?
2. Is re-verification required via an independent factor or recovery mechanism?
3. Is the new credential bound to the right account and relying party?
4. Is a security notification sent via an appropriate channel?
5. Are audit logs and anomaly monitoring recorded without exposing secrets?

Never allow a request with `mfaEnabled=false` to alter MFA state without backend policy checks and verification.

## 8. Passkeys/WebAuthn and Biometric Data

Passkeys rely on public-key cryptography and standardized authentication protocols. In a WebAuthn flow, the relying party typically stores the **public key and required metadata**; the authenticator holds the private key and performs operations that may require unlocking the device.

**A crucial misconception:** signing in with a passkey may use a fingerprint, face, or PIN on the device, yet the web application typically **does not need to receive or store fingerprint images or facial templates** to verify a WebAuthn signature. Local user verification on the authenticator and the data received by the relying party are two distinct layers.

### 8.1. Minimal Inventory for Public-Key Credentials

| Attribute | Purpose | Notes |
| --- | --- | --- |
| `user_id` | Links credential to account | Control ownership and access |
| `credential_id` | Looks up registered credential | Linkable; do not make public by default |
| `public_key` | Verifies assertion/signature | Requires very high integrity |
| `created_at` and status | Manages adding/revoking credentials | Collect only genuinely used metadata |
| `sign_count` or protocol metadata if present | Evaluates certain signals per spec and device | Do not assume all authenticators increment counters identically |
| `transports`/`aaguid` if needed | Supports specific operations or policies | Assess necessity and linkability |
| `last_used_at` if used | Credential management and anomaly detection | Clear retention and purpose required |

Do not store every detail about devices, sensors, or user-identifying attributes simply because the protocol can supply metadata. Respect privacy limits and binding properties across authenticator types.

### 8.2. Key Flow and Checks

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Authenticator
    participant RP as Relying Party
    participant DB as Credential store
    U->>RP: Request authentication
    RP-->>B: Challenge and protocol options
    B->>B: Authenticator verifies user if needed
    B-->>RP: Assertion with signature and verification data
    RP->>DB: Fetch registered public key
    DB-->>RP: Verifier and metadata
    RP->>RP: Verify challenge, origin, RP ID, signature, policy
    RP-->>U: Outcome and policy-based session
```

In practice, use a trusted WebAuthn implementation library compliant with protocol specifications rather than writing a simple signature check yourself. **Unauthorized replacement of a credential ID or public key** can compromise account binding even if no private key is exposed.

## 9. Sessions, Access Tokens, and Refresh Tokens

### 9.1. Distinguishing the Three Groups

- **Session ID/cookie:** an identifier or proof allowing the server to look up a session; if it is a bearer credential, its holder may be recognized as that session.
- **Access token:** proof of resource access per scope/audience/expiration and server-verified conditions.
- **Refresh token:** permits requesting new access tokens per protocol; typically has a different lifecycle and risk impact than an access token.

A readable JWT structure does not mean the data inside is encrypted. **Standard signed JWTs have readable payloads**; do not place passwords, OTPs, document numbers, or unnecessary personal data in claims. If payload confidentiality is required, design a dedicated protection mechanism.

### 9.2. Claim Minimization Rules

| Claim/Metadata | When Needed | Do Not Infer |
| --- | --- | --- |
| `sub` | Identifies subject per issuer | Do not use as global default access permission |
| `iss` | Verifies token issuer | Do not trust tokens from arbitrary issuers |
| `aud` | Identifies intended recipient | Do not accept service A's token at service B |
| `exp`, `iat`, `nbf` if applicable | Manages time validity | Do not skip clock/validity window checks |
| `scope` or necessary permission claims | Constrains requested operations | Does not replace backend resource authorization |
| `jti` or designed ID | Correlation/revocation/dedup if needed | Do not collect unbounded identifiers without purpose |
| Email, name, groups, roles | Only when the consumer truly needs and is authorized for them | Do not stuff entire personal profiles |

Every consumer must verify tokens using **trusted configured algorithms, keys/signatures, issuer, audience, timestamps, and protocol conditions**, rather than merely decoding JSON. Avoid mechanisms that dynamically select algorithms from unverified headers.

### 9.3. Protecting Tokens on Client and Server

In web applications, consider cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes when using cookies; evaluate CSRF risks and mitigations suited to your architecture. Do not treat `HttpOnly` as protection against all XSS or as permission to skip content security controls.

On the backend:

- Restrict audience, scope, and expiration by purpose.
- Protect stored tokens/secrets; consider storing only verifiers/reference IDs where appropriate.
- Refresh token rotation and reuse detection can be applied per approved design; test race conditions and multi-device sessions.
- Upon logout, password change, credential revocation, or suspected takeover, define how related sessions and tokens are invalidated. Do not assume all access tokens vanish immediately when a database state changes.
- Tokens must not appear in URLs, logs, analytics, error reports, test files, or support messages without strictly controlled justification.

### 9.4. API Keys and Service Keys

API keys, client secrets, and workload credentials are also authentication data or access secrets. Never hardcode them in source code or shared configuration files. Use secrets management, least-privilege scopes, rotation/revocation, and appropriate auditing.

If an API key must be shown once to a user at creation, store a verifier rather than the raw value if the protocol and architecture allow. Design a way for users to identify keys (such as a non-secret prefix) and revoke them; do not store full keys in support tools just so agents can read them back.

## 10. SSO and Federated Data from Identity Providers

Federated login spares the application from handling passwords for another provider. In return, the application receives identity assertions/tokens from the Identity Provider (IdP).

### 10.1. Do Not Collect All Claims Simply Because the IdP Sends Them

For instance, a learning platform may only need to know which account a user maps to. It may need `issuer` and `subject`, plus a few attributes for display or contact flows. Claims like date of birth, address, organization, phone number, or broad group memberships do not automatically need storage.

An important distinction:

- **Token received for verification:** processed sufficiently to validate the protocol.
- **Claims needed for features:** extracted and used per purpose contract.
- **Unneeded claims:** not stored, not placed in long-lived sessions, and not logged.

### 10.2. Account Linking Must Match the Right Identity

Do not link two accounts solely on matching emails without evaluating email verification status, issuer, and trust conditions. In protocols like OIDC, **`iss` combined with `sub`** is the primary identifier within a provider's scope; use official libraries to verify tokens and login flow protections like `state`/`nonce` where applicable.

When a user stops using SSO or unlinks an account, determine which federation data must be revoked/deleted, which sessions remain active, and whether the user still has a safe authentication/recovery path.

## 11. Data Flow and Inventory for Authentication Data

### 11.1. Lifecycle Model

```mermaid
flowchart TD
    A["Account / auth method registration"]
    B["Verify and create verifier/credential metadata"]
    C[("Authentication data store")]
    D["Login or re-authentication"]
    E["Create scoped session / token"]
    F["Business API checks authorization"]
    G[("Filtered security audit")]
    H["Change, revoke, recovery, logout"]
    I["Retention / deletion / backup handling"]
    A --> B --> C
    C --> D --> E --> F
    D --> G
    H --> C
    H --> E
    G --> I
    C --> I
    E --> I
```

Storage, transit, and decision paths differ across passwords, MFA, passkeys, and IdPs. Avoid bundling all fields into one `User` object serialized across every service.

### 11.2. Asset Checklist to Review

| Asset | Related Data | Illustrative Owner | Key Checks |
| --- | --- | --- | --- |
| Credential store | Password verifiers, public keys, MFA metadata | Identity team | Write permissions, encryption/secret protection, backups |
| Session store | Session IDs or references, expiration, status | Identity platform | TTL, revocation, session hijacking resilience |
| Token issuer | Signing keys, issuer/audience config, token metadata | Security/identity | Key management, rotation, issuance permissions |
| Notification provider | Recipient address, necessary verification content | Identity integration owner | Payload limits and lifespan |
| Security log | Outcome, request ID, event type, status | Security operations | No secrets/tokens, integrity protection |
| Analytics | Login counts, aggregate failure trends | Analytics owner | Avoid unnecessary user-level auth data |
| Helpdesk | Recovery tickets and verification status | Support owner | Staff cannot view passwords/OTPs; social engineering defenses |
| Backup / snapshot | Copies of credential store and metadata | Infrastructure owner | Encryption, restore permissions, post-restore revocation status |
| Dev/test | Mock credentials, test accounts | Engineering | No production secrets, no arbitrary copying of real verifiers |

A system may rely on an external authentication provider instead of self-managed assets. Even then, inventory data flows and vendor responsibilities rather than assuming "outsourced means no authentication data remains."

### 11.3. Per-Field Catalog Template

```yaml
authentication_data_catalog:
  owner: identity-team
  items:
    - field: password_verifier
      category: stored_authentication_verifier
      purpose: verify_password_login
      classification: RESTRICTED
      allowed_recipients: [authentication_service]
      raw_secret_logged: false
      retention_policy: credential_lifecycle
      review_trigger: [authentication_method_changed, account_closed]

    - field: passkey_public_key
      category: public_key_credential
      purpose: verify_webauthn_assertion
      classification: AUTH_INTEGRITY_CRITICAL
      allowed_recipients: [webauthn_verifier]
      retention_policy: registered_credential_lifecycle
      review_trigger: [credential_revoked, account_closed]

    - field: session_reference
      category: session
      purpose: maintain_authenticated_session
      classification: RESTRICTED
      allowed_recipients: [session_service]
      retention_policy: session_expiration_and_revocation
      raw_secret_logged: false
```

The labels and policies here are **examples**. `AUTH_INTEGRITY_CRITICAL` illustrates an integrity-impact tag, not a built-in level in every organization's taxonomy. The metadata catalog should store **field names, owners, flow paths, and rules**—never actual passwords, tokens, or secrets.

## 12. Minimization in Logs, Metrics, and Anti-Abuse

### 12.1. Do Not "Log Everything for Easy Debugging"

A common mistake:

```java
// Avoid: request may contain passwords, MFA codes, or bearer tokens.
log.info("login request: {}", loginRequest);
```

Replace with a security event containing only allowlisted fields:

```java
log.info(
    "authentication_attempt requestId={} method={} outcome={} reasonCode={}",
    requestId,
    method,
    outcome,
    safeReasonCode
);
```

Identifiers and timestamps can still allow tracing individual activity; restrict access and retention accordingly. If storing `user_id` for attack detection, define the purpose, scope, and viewers rather than exposing it to all analytics teams by default.

Do not write to logs or analytics:

- Raw passwords, OTPs, recovery codes, or TOTP seeds.
- Session cookies, refresh tokens, or active bearer access tokens.
- Full `Authorization` headers, URLs containing reset tokens, or login bodies.
- Private keys, signing secrets, or client secrets.
- Sensitive identity statuses or contents not serving a defined investigation purpose.

**Do not filter solely in business code.** Reverse proxies, APM, tracing, exception handlers, request logging middleware, API gateways, and customer support tools must also be inspected.

### 12.2. Balancing Risk Signals

Failed login statistics, attempt rates, and network or device attributes can be necessary for brute-force prevention, credential stuffing defense, and takeover detection. However, that data can also build a surveillance history:

| Purpose | Attributes Potentially Needed | Minimization Questions |
| --- | --- | --- |
| Login rate limiting | Failure counts, appropriate identifier key, time window | Must every detailed request be stored, or just TTL counters? |
| Anomaly detection | Device/network change signals and access context | Is a long-term fingerprint or exact GPS truly required? |
| Takeover investigation | Event ID, account, action, timestamp, outcome | Is raw payload needed, or only structured audit? |
| Auth health reporting | Hourly successful/failed login counts | Can aggregate counts be emitted instead of user-level events? |

Do not collect every device attribute "just in case of fraud." When specific security signals are needed, document the risk, effectiveness checks, retention period, and access limits. Applicable personal data and data-transfer rules must also be reviewed.

## 13. Retention, Revocation, and Deletion of Authentication Data

### 13.1. One Duration Does Not Fit All Types

| Type | Key Lifecycle Events | Actions to Evaluate |
| --- | --- | --- |
| Password verifier | Password change, method removal, account closure | Replace, invalidate, or delete per policy; never retain plaintext |
| OTP/reset token | Consumed, expired, reset canceled | Invalidate, prevent reuse, remove temporary copies |
| TOTP seed | MFA disabled, authenticator replaced | Revoke/remove old secret, audit copies |
| Recovery code | Used, revoked, code set reissued | Invalidate individual codes/sets per rules |
| Passkey credential metadata | Passkey deleted or account closed | Reject assertions using revoked credentials |
| Session | Logout, expiry, password change, or risk event | Invalidate related sessions per policy |
| Access/refresh token | Expiry, logout, rotation, reuse/compromise | Restrict usage and revoke per architecture |
| Security audit | Investigation/retention period ends | Delete or de-identify per policy, noting valid exceptions |
| Risk signal | Detection/reconciliation window ends | Purge expired counters and granular details |

Specific rules depend on the authentication mechanism, architecture, security requirements, and obligations. Avoid citing fixed day counts or promising "all tokens deleted immediately" when self-contained tokens may remain valid until expiration or revocation mechanisms take effect.

### 13.2. Logout, Revoke, and Delete Are Different

- **Logout:** ends the user's active session per design.
- **Revoke:** causes a credential/token/session to no longer be accepted by verification logic.
- **Delete:** removes or disposes of stored data in the system per policy.

Deleting a database row does not guarantee all copies of a bearer token stop being accepted by other services; changing a password does not automatically invalidate all tokens without mechanisms such as session versions, revocation lists, or short expirations.

When an account is suspected of compromise, procedures may require invalidating multiple sessions, rotating credentials, revoking refresh tokens, and inspecting MFA factor changes. These actions require auditing without logging secrets.

### 13.3. Backups and Post-Restore Revocation State

This risk is easily missed: old backups contain verifiers or credential states **from before they were revoked**. Restoring a snapshot without reconciling subsequent changes can allow revoked credentials back in or resurrect closed accounts.

Design for:

1. Determining the age and trustworthiness of backups.
2. Verifying backup integrity and post-restore data invariants.
3. Reconciling/replaying revocations, password changes, MFA removals, account locks, and deletion requests occurring after the snapshot.
4. Restricting access to the restored system before exposing it publicly.
5. Tracking expired backups, export files, caches, and test environments holding old credentials or verifiers.

Do not assume "encrypted backups" suffice; you must control **restoring an outdated security state**.

### 13.4. Account Deletion Requests and Security Evidence

Upon a valid deletion request, determine which stores hold authentication data, which tokens need revocation, which IdP links need handling, which public-key credentials must be removed, and whether any security logs still have a policy/obligation basis for retention.

Each category may follow different rules. Do not arbitrarily delete required evidence or claim completion while backups/partners retain unresolved state. Conversely, do not invoke "security log retention" to keep all authentication secrets or full account histories indefinitely.

## 14. Authentication Data in Development and Testing

### 14.1. Never Use Real Credentials as Fixtures

Never place real passwords, tokens, MFA seeds, private keys, or production copies containing real verifiers in repositories, notebooks, test reports, or shared files. Tests should use:

- Accounts and secrets **dedicated solely to testing**, with no access to real environments.
- Mock tokens or tokens issued by test systems with isolated audiences/scopes.
- Public/private key pairs dedicated exclusively to testing, with proper lifecycle management.
- Synthetic account data omitting real IDs, emails, or devices unless required.
- Failure cases simulating resets, expirations, revocations, and replays without using real user info.

If real credentials are discovered in source code or logs, execute the appropriate incident response: **revoke/rotate and investigate scope**, rather than merely deleting the line in a new commit. Repository history and downstream copies may still hold the secret.

### 14.2. Key Test Case Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Valid/invalid password | Produces only auth decision; raw value never logged |
| Multiple failed attempts | Policy rate-limiting/monitoring controls cannot be bypassed |
| Expired or already-used OTP | Rejected; cannot be reused |
| Recovery code used twice | Second attempt fails |
| TOTP seed replaced/disabled | Old verifier no longer accepted |
| Revoked passkey | Assertions from old credential rejected |
| Token with wrong `iss`/`aud`/signature/`exp` | Cannot be used for access |
| Logout / refresh token revocation | Refresh flows and sessions honor invalidation policy |
| Old snapshot restored | Revoked permissions are not restored outside policy |
| Log/analytics inspection | Contains no passwords, OTPs, tokens, or seeds |
| Unverified MFA update API call | Modification denied |
| Consumer receives duplicate account provisioning event | Does not create duplicate credentials or corrupted state |

Security testing must use authorized environments and data. Never run password-guessing tests against real user accounts outside authorized scope.

## 15. Practice Scenario: Learning Platform with Password, MFA, and SSO

### 15.1. Context

The application currently has:

- `learners`: `learner_id`, `email`, `display_name`.
- `password_credentials`: verifier, algorithm/metadata, and status.
- `mfa_credentials`: MFA type, enrollment info, protected verifier/secret.
- `sessions`: session reference, status, expiry, and necessary technical metadata.
- `auth_events`: logins, resets, MFA changes, account locks.
- SSO login via an organization-approved Identity Provider.
- A reporting store tracking login counts to monitor system stability.

The product team proposes copying the entire account object, credential list, and historical IPs into the data warehouse "for convenient analysis." The support team wants to read back passwords or MFA codes when students lock themselves out.

### 15.2. Classification and Minimization Decisions

| Proposal | Assessment | Better Approach |
| --- | --- | --- |
| Let helpdesk view old passwords | Unnecessary and systems should not be able to retrieve plaintext | Verified reset/recovery workflow without exposing secrets |
| Send verifiers and TOTP seeds to warehouse | Exceeds system stability reporting purpose | Aggregate login counts, errors, and method types only if needed |
| Store exact IPs of every session forever | Lacks specific purpose and retention | Define needed anti-abuse signals, window, and permissions |
| Store passkey private keys on backend | Violates intended authentication model | Store only necessary public key/metadata at the relying party |
| Store all IdP claims | Fails to justify necessity of all claims | Retain only issuer, subject, and genuinely needed business attributes |
| Log `Authorization` header for debug | Creates bearer token exposure risk | Log event ID, request ID, outcome, and safe error codes |
| Use production passwords in tests | Creates credential leak path | Separate test identities/credentials, synthetic data |
| Keep revoked tokens in backups without restore plan | Risks re-enabling revoked access | Backup expiration, reconcile revocations post-restore |

### 15.3. Designing Isolated Flows

```mermaid
flowchart LR
    USER["Learner"]
    AUTH["Identity service"]
    CRED[("Credential store")]
    SESS[("Session store")]
    AUDIT[("Auth audit")]
    METRIC["Metrics aggregator"]
    BI["Dashboard"]
    IDP["Trusted IdP"]
    USER -->|"password/passkey proof/MFA per method"| AUTH
    IDP -->|"tokens/claims for verification"| AUTH
    AUTH <-->|"verifiers/metadata, no raw passwords"| CRED
    AUTH -->|"scoped session"| SESS
    AUTH -->|"event type, outcome, request ID"| AUDIT
    AUDIT -->|"de-identified stats"| METRIC
    METRIC -->|"hourly/method counts"| BI
```

Points to verify at implementation: no tokens/secrets in logs; ACLs on the credential store restricted to minimal workloads; credential states protected for integrity; dashboards receive only appropriate data; deletion and revocation flows update sessions, backups, and downstream systems.

### 15.4. Two Simulated Incidents

**Incident A — Token appears in error logs.** An exception handler logs raw HTTP headers. When a request fails, an access token is sent to a third-party APM platform.

Response steps: identify the log stream and affected subjects, restrict log access, revoke tokens if needed and still active, configure sensitive header filtering upstream of the sink, evaluate retention/deletion at the log provider, and add regression tests. Do not declare the issue resolved solely by patching logging code; existing generated logs must be remediated.

**Incident B — Old passkey works again after restore.** A learner revoked a passkey, but an old snapshot was restored after a database outage. The system missed revocation events occurring after the snapshot timestamp.

Response steps: block authentication against unreconciled state, reapply trusted revocation changes/events, verify active credentials, inspect issued sessions, and add restore tests. This is an **authentication state integrity** issue, not just backup confidentiality.

### 15.5. Suggested Implementation Plan

1. Inventory all authentication methods and related assets, including SSO providers, caches, logs, backups, and email/SMS providers.
2. Assign purposes and owners per field; classify confidentiality and integrity.
3. Review input/output schemas per flow; strip unnecessary secrets from payloads.
4. Configure credential verification and sessions/tokens using organization-approved libraries/protocols.
5. Establish controls for MFA changes, credential issuance/revocation, recovery, and auditing.
6. Select necessary security monitoring metrics; restrict granularity and retention.
7. Test replay, token expiry, account takeover, and restore cases.
8. Document workflows for deletion requests, closed accounts, and exposed credentials.

## 16. Common Design Pitfalls

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "Password hashes aren't secrets, so they can be public." | Vulnerable to offline guessing; still contains account linkage | Protect verifiers and use proper password hashing |
| "Plain SHA-256 is enough to store passwords." | Fast hashes are not designed to resist password guessing | Use dedicated password hashing with salt and cost factor |
| "Encrypting passwords so we can decrypt and send them to users is most convenient." | Application holds recoverable plaintext vulnerable to leakage | Use one-way verifiers and verified reset flows |
| "All MFA protects equally against phishing." | Some channels can be hijacked or codes phished | Assess strength by protocol and context |
| "Passkeys use fingerprints, so the server must store fingerprint templates." | Collects excessive biometric data and raises risk | Relying parties typically need only public-key credentials and protocol proofs |
| "Public keys aren't secret, so anyone can update them." | Maliciously bound credentials can grant unauthorized access | Protect integrity and write access to credential stores |
| "Signed JWT means the payload is encrypted." | Claims can be read directly from the token | Keep unnecessary sensitive data out of claims |
| "Decoding a JWT means authentication succeeded." | May accept forged tokens or wrong audiences | Verify signatures and protocol conditions |
| "Logout automatically revokes every access token." | Self-contained tokens may stay valid until expiry | Design clear revocation/session semantics |
| "Changing a password doesn't affect existing sessions." | Compromised sessions can remain active | Evaluate invalidating sessions/tokens per policy |
| "To debug easily, just log the whole login request." | Leaks passwords, OTPs, tokens, and secrets | Log safe metadata; filter at every layer |
| "Storing device fingerprints indefinitely makes things safer." | Over-tracking and unnecessary personal data accumulation | Collect only justified signals; retain within limits |
| "Restoring an old DB is enough to restore auth." | Revoked credentials can become active again | Reconcile change/revocation events after the snapshot |
| "Using real tokens in tests makes them more realistic." | Creates an access path from test into production | Fully isolate authentication data and environments |

## 17. Self-Practice Exercise

An enterprise deploys an internal learning portal for employees and partners. Employees sign in via SSO; partners use email and password, with TOTP depending on policy options. Upon login, the system issues a browser session and access tokens for several APIs. Support wants a daily login error report broken down by user group.

**Tasks:**

1. List at least 12 authentication-related data types and group them into secrets, verifiers, credential metadata, sessions/tokens, identity claims, and audits.
2. Identify who genuinely needs stored password verifiers and why SSO employees do not necessarily need local passwords.
3. Assess confidentiality and integrity impact separately for: TOTP seed, refresh token, passkey public key, `mfa_enabled`, and reset events.
4. Draw a data flow from browser/IdP to auth service, credential store, session store, API, and audit.
5. Define minimal data for the login failure dashboard without copying tokens, verifiers, or individual emails.
6. Draft a concise policy for enabling/disabling MFA, changing recovery methods, and locking sessions after incidents.
7. Design test cases for wrong-audience tokens, OTP reuse, event replay, credential revocation, and old snapshot restore.
8. Describe how to respond if production tokens are found in APM logs and test environments.
9. Propose distinct retention triggers for reset tokens, sessions, security audits, and revoked credentials.
10. List data that **should not be collected** even when the system is technically capable of capturing it.

**Reference guidance:** data for **making login decisions** differs from data needed for **auth activity reporting**. Dashboards typically need counts, methods, and statuses by period—not tokens, seeds, or verifiers. Public keys are not secrets like private keys, yet require integrity protection. When revoking a method, inspect sessions/tokens, caches, backups, and downstream states rather than deleting a single credential row.

### Authentication Data Inventory and Protection Checklist

- [ ] Distinguished identity, authentication, authorization, and security audit data.
- [ ] Inventoried all login methods, MFA, recovery, SSO, API keys, and workload credentials.
- [ ] Assigned owner, purpose, source, destination, sensitivity level, and retention per field.
- [ ] Excluded raw passwords, OTPs, recovery codes, private keys, and tokens from logs and analytics.
- [ ] Password verifiers use dedicated hashing; no plaintext or unsuitable fast hashes stored.
- [ ] Public keys and credential states have integrity protection and least-privilege write access.
- [ ] OTPs/reset tokens have expiration, replay protection, and single-use enforcement.
- [ ] MFA enrollment/disable/recovery requires verification and audits sensitive actions.
- [ ] Tokens/sessions enforce audience, scope, expiry, and architecture-appropriate revocation.
- [ ] APIs perform separate authorization checks instead of inferring rights from login alone.
- [ ] IdP claims are validated and only feature-necessary fields are retained.
- [ ] Risk signals are collected and stored purposefully without excessive tracking.
- [ ] Logs, APM, gateways, queues, backups, and exports reviewed for secret leakage paths.
- [ ] Test/dev use dedicated credentials; no arbitrary copying of production verifiers/secrets.
- [ ] Incident procedures exist for exposed credentials, rotation, session revocation, and backup/restore checks.
- [ ] Account deletion, retention expiration, and authorized retention exceptions are verified.

## 18. Key Takeaways

**Authentication data is not a uniform category.** Passwords, verifiers, public keys, MFA secrets, bearer tokens, sessions, federation data, and audits differ in usage, secrecy needs, modification risks, and lifespans. A secure design must protect **secrets that must stay confidential**, **integrity of credentials and authentication states**, and avoid collecting or sharing unrelated data.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, follow the chain: **inventory credentials and auth flows -> classify by confidentiality/integrity -> define purpose and minimal data -> reduce secrets stored/received -> limit sharing and logging -> manage sessions/revocation -> enforce retention, deletion, and backup/test verification**. If a field is unnecessary for authentication decisions, security operations, or specific obligations, evaluate removing it or processing it with less detail.

**Directional references:** NIST SP 800-63 on digital identity and authentication; OWASP Authentication Cheat Sheet, Password Storage Cheat Sheet, Session Management Cheat Sheet, and Logging Cheat Sheet; WebAuthn and OAuth 2.0/OIDC specifications for respective methods; NIST Privacy Framework for personal data risk governance. Examples, labels, and code in this lesson are for educational purposes; real implementations must verify applicable standard versions, security guidance, and organizational policies.
