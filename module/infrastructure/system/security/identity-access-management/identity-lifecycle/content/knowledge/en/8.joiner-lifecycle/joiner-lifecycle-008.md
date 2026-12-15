# Credential Issuance in the Joiner Lifecycle

In **Identity and Access Management (IAM)**, a **credential** is data or an artifact used in an authentication mechanism to prove control over an identity or account. A credential may be a password, a private key tied to a passkey, a digital certificate, an API key, or an application secret. **Credential issuance** during the **Joiner** phase means organizing the registration, issuance, delivery, or activation of authentication means for a new subject so that the right person or workload receives the appropriate artifact at the permitted time.

This is a step within the **Joiner–Mover–Leaver (JML)** lifecycle model. A verified identity, a created account, and approved permissions are still insufficient for secure access if credentials are sent to the wrong person, activated prematurely, exposed in storage, or impossible to revoke. Conversely, **holding a valid credential does not mean access to every resource is allowed**: the system still requires authentication via **IdP/SSO** and authorization via **RBAC/ABAC** at the application.

## 1. How Do Credential, Authenticator, Session, and Permission Differ?

| Concept | Function | Example |
|---|---|---|
| **Identity** | Represents a person or workload managed by the organization | Employee with ID `EMP-2048` |
| **Account** | Specific account at the IdP or application | `linh@company.example` |
| **Credential** | Authentication data or cryptographic material used during verification | Password, private key, client secret |
| **Authenticator** | Device or mechanism controlled by the user to authenticate | Passkey on device, FIDO2 security key, TOTP app |
| **Access token/session** | Represents access rights or an established authenticated state over a period | OAuth access token, session cookie |
| **Role/entitlement** | Granted set of permissions or actions | `ticket-reader`, permission to call reporting API |

Products may use terminology differently. For example, a passkey is a credential based on a public/private key pair: the service stores the public key while the authenticator manages the private key. **Do not treat access tokens, passwords, and roles as the same type of object** simply because all of them affect access.

## 2. Types of Credentials Commonly Issued

| Subject / Purpose | Mechanism | Key Considerations |
|---|---|---|
| Employee daily login | Passkey/FIDO2 or password combined with MFA | Phishing resistance, secure enrollment and recovery workflows |
| Users needing physical devices | Hardware security key | Hand over to right person, manage loss and backup keys |
| Legacy enterprise apps | Initial password or time-bound activation link | Force change when appropriate, never deliver over unprotected channels |
| API-calling services | Workload federation, certificates, or cryptographic keys | Separate service identity, least-privilege scope, rotation |
| Systems lacking modern workload identity | API key / client secret | Store in secret manager, never embed in source code, set expiry/rotation cadence |
| High-privilege accounts | Phishing-resistant authenticators and privilege controls | Strong auth, on-demand access, and monitoring |

**Prefer phishing-resistant credentials** when supported by systems and appropriate to risk. In passkey environments, the private key is usually not generated and mailed directly by IAM to the user; instead, the user **enrolls an authenticator** through a verified workflow and the system stores the corresponding public key info.

## 3. Prerequisites Before Credential Issuance

The Joiner workflow requires clear input prerequisites:

1. **Authoritative source:** HRIS or contract system confirms the newcomer, relationship status, start date, and owner.
2. **Identity proofing/enrollment:** verify the recipient's identity to the required assurance level; link the right account to the person or workload.
3. **Account state:** IdP or application has an account for the right subject in a state permitting credential enrollment per policy.
4. **Access scope:** RBAC/ABAC and access approvals are evaluated independently; issuing credentials does not create unintended privileges.
5. **Effective date:** separate account preparation date from the date the newcomer is allowed to log in or access resources.
6. **Delivery channel:** verify the recipient, prevent replay of activation links, and avoid exposing secrets via email, logs, or support tickets.
7. **Recovery mechanism:** define how to handle lost devices, misplaced credentials, or interrupted initial enrollment.

If recipient data and account mismatch, do not "temporarily issue" credentials planning to fix the identity later. Misbinding at this stage can hand someone control of another person's account.

## 4. Credential Issuance Workflow for Human Identities

```mermaid
flowchart TD
    A[HR confirms Joiner and effective date] --> B[Proofing and linking right identity]
    B --> C[Create IdP or application account]
    C --> D[Select authenticator type per policy]
    D --> E[Initiate protected enrollment flow]
    E --> F[Recipient verifies and enrolls authenticator]
    F --> G[Verify binding and test authentication]
    G --> H{Enrollment valid?}
    H -->|No| I[Cancel faulty flow, additional verification]
    I --> E
    H -->|Yes| J[Activate on time and record audit]
```

### Step 1 — Select Mechanism by Subject and Risk

Standard users may be required to use passkeys or appropriate MFA. Users holding admin privileges, handling sensitive data, or accessing remotely require stronger authentication per policy. Never use the same shared initial password for multiple employees.

### Step 2 — Invite Enrollment via Controlled Channel

Enrollment invitations must bind to the **right identity, right account, short lifespan, and specific purpose**. An activation link should limit use count, be protected in transit, and invalidate after completion or expiry. Users should be trained to spot spoofed requests.

Never send permanent passwords, private keys, or recovery codes in regular email. If legacy workflows force temporary passwords, control first login, force password change as appropriate, and never expose the same secret across multiple unprotected channels.

### Step 3 — Bind Authenticator to Account

Passkey or security key registration must bind the operation to a protected enrollment session. The system stores the credential ID and required public key info, verifies the user completed the cryptographic challenge, and never trusts a UI success response without server-side verification.

For TOTP, the setup secret must be protected throughout issuance and storage. TOTP improves security over passwords alone, yet **lacks phishing resistance like FIDO2/WebAuthn**; select based on risk level and system capability.

### Step 4 — Verify, Activate, and Audit

After enrollment, verify that the auth method works, account status is accurate, and activation timing is respected. Audits should record identity/account, authenticator type, enrollment timestamp, verification method, success/failure status, and correlation ID; **never store passwords, OTPs, recovery codes, private keys, or raw tokens in logs**.

Business authorization checks remain the responsibility of the application or policy enforcement point. For example, Linh logs in via SSO with a security key, yet can only access tickets belonging to the assigned team.

## 5. Credentials for Service Accounts and Workload Identities

Workloads do not have humans holding devices to type OTPs. Therefore, Joiner for **service identities** must focus on verifying deployment source, owner, environment, and API calling purpose.

An appropriate workflow includes:

- Create a dedicated workload identity; never use an engineer's personal account.
- Verify trusted deployment sources, binding the identity to a specific runtime environment or workload.
- Prefer **workload identity federation** and short-lived credentials where platforms support them, avoiding long-lived static secrets.
- If client secrets, API keys, or certificates are unavoidable, issue via secret manager or managed PKI, restricting scope, access permissions, and lifespan.
- Record owner, authorized target apps, rotation plan, and revocation mechanism when the service is retired.

For example, service `nightly-report` only needs to read report data. The service receives a dedicated identity to obtain tokens with matching audience and scope, without needing `database-admin`. If long-lived API keys are used, they must sit in a secret manager, support rotation without unnecessary disruption, and be revoked when the app stops running.

**Technical credentials do not equal entitlements:** a workload holding a valid certificate is still allowed to invoke only APIs permitted by RBAC/ABAC or relevant policies.

## 6. Relationship with IdP, SSO, SCIM, and RBAC/ABAC

| Component | Role Related to Credential Issuance | Limitations |
|---|---|---|
| HR / partner source | Confirms subject and Joiner event | Does not directly prove all credentials were delivered safely |
| Identity proofing/enrollment | Establishes identity basis and initial binding | Does not replace authentication on every session |
| **IdP** | Manages authenticator enrollment, authentication, and sometimes SSO sessions | Does not automatically authorize all app resources |
| **SSO** | Conveys login outcome to federated apps | Apps must still enforce authorization |
| **SCIM/connector** | Creates/updates/disables accounts and groups per integration | SCIM is not a secure password or private-key transport protocol for every app |
| **RBAC/ABAC** | Determines access based on roles and context | Successful credential enrollment does not grant privileges |
| Audit/IGA | Tracks enrollment, access grants, reviews, and revocation | Must not log secrets |

An app supporting SSO may not support SCIM; an app supporting SCIM may not use the same authenticators as the IdP. Joiner design must clarify each system's boundaries and operational accountability for local credentials if an app lacks centralized auth integration.

## 7. Managing Credentials Post-Joiner: Mover and Leaver

**Mover:** when a user changes departments, identity and credentials can usually stay unchanged if no new risk arises, whereas **roles and access permissions** must change. However, when moving to privileged accounts, changing auth factors, switching devices, or encountering incidents, IAM may require step-up authentication, enrolling new authenticators, or rotating related credentials.

**Leaver:** when a relationship ends, simply removing roles is insufficient if the account or credentials retain other access paths. Disable the account, revoke applicable authenticators/credentials, terminate sessions, handle refresh tokens, app tokens, and local accounts. Some access tokens cannot be revoked prior to expiry if architecture lacks support; check when permissions actually become ineffective at the application.

**Returning personnel:** never automatically reactivate old credentials or permissions. Evaluate the current relationship, account condition, re-verification needs, recovery mechanisms, and new permission set.

## 8. Common Risks and Controls

| Risk | Consequence | Control |
|---|---|---|
| Issuing credentials to wrong person | Account takeover right from Joiner | Proofing, recipient-to-account binding |
| Sending secrets via regular email/chat | Credential leakage, hard to trace | Protected enrollment, secret manager, and time limits |
| Using shared default passwords | One leaked secret compromises many users | Unique method per account, anti-reuse |
| Activating before start date | Ineligible person gains access | Account status and effective-date controls |
| Missing MFA for sensitive access | Phishing and account compromise risk | Phishing-resistant authenticators and auth policy |
| Lacking recovery path | Users locked out or helpdesk bypasses verification | Controlled recovery workflow, backup devices |
| Using long-lived service keys | Hard-to-detect and hard-to-revoke leaks | Short-lived credentials, federation, rotation |
| Failing to revoke on Leaver | Credentials or tokens remain usable | Target system reconciliation, session/token revocation where supported |

Useful operational metrics include rate of Joiners successfully enrolling authenticators, time from account creation to auth readiness, expired activation invitations, accounts missing appropriate MFA, ownerless service credentials, and revocation latency post-Leaver.

## 9. Practical Scenarios

**Scenario A – Newcomer issued a password:** Help desk sends an initial password to a personal email without forcing a change. Is this safe? **Not aligned with credential protection practices.** Use a protected activation flow, verify the right recipient, and require strong authentication.

**Scenario B – Has passkey but lacks access:** Lan successfully enrolls a passkey and logs in via SSO, yet cannot view tickets. Is this a credential issuance failure? **Not necessarily.** Credentials handle authentication; inspect RBAC/ABAC permissions and application provisioning.

**Scenario C – Service needs an API:** An engineer proposes using a personal token to run a continuous reporting job. Should this be approved? **No.** Issue a dedicated service/workload identity with an owner, least privilege, and appropriate credential mechanism.

**Scenario D – Departing employee:** The IdP locked the account, yet an old access token can still call the API. Is Leaver complete? **No.** Check token revocation or expiration mechanisms on the target system and remaining effective permissions.

**Scenario E – Lost security key:** A new employee loses their hardware key right after registration. Should a replacement be issued over an unverified phone call? **No.** Require a risk-appropriate identity verification recovery flow, disable the old registration as needed, and record an audit.

## Key Takeaways

**Credential issuance** in the Joiner lifecycle is the process of bringing a verified subject to a state with appropriate authentication means, bound to the right account and activated at the right time. Prefer phishing-resistant credentials or short-lived workload credentials where feasible, protect enrollment/handover flows, manage recovery, and audit. **IdP/SSO** handles authentication, **SCIM** supports account lifecycle, **RBAC/ABAC** controls permissions; upon **Mover/Leaver**, organizations must review or revoke corresponding credentials, sessions, and permissions to limit residual access.
