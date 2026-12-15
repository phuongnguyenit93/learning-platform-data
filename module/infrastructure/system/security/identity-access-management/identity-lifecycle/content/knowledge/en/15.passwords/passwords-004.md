# Password Change in IAM Identity Lifecycle Management

## 1. What Is a Password Change?

A **password change** is the operation of replacing an **actively used authentication secret** with a new secret, typically initiated proactively by an existing account holder who still knows their current password. In **Identity and Access Management (IAM)**, this is an **authenticator** change operation, not an automatic change to identity, roles, or all access permissions.

For example, an employee signs in to the account management portal of an **Identity Provider (IdP)**, enters their current password, chooses a new password, and receives confirmation once the system updates it successfully. On subsequent password authentications, the IdP must verify against the new secret; the old password must no longer be accepted by that credential store.

A secure password change must satisfy all of the following simultaneously:

- **Right subject:** the requester is authorized to change the secret of that specific account.
- **Proper security conditions:** the system re-authenticates appropriately for the risk level rather than relying solely on a long-lived session.
- **Policy-compliant new secret:** sufficiently strong and absent from common or compromised password lists as checkable.
- **Secure update:** replaces the verifier through a protected mechanism without exposing raw passwords or leaving a half-old, half-new state.
- **Session control:** handles sessions, refresh tokens, and other login paths per policy, especially when account compromise is suspected.
- **Traceability:** logs who changed it, when, by which method, and the outcome; never logs password contents.

A password is **one authentication method**, not the entire IAM system. **IdP, SSO, SCIM, RBAC/ABAC, and Joiner–Mover–Leaver (JML) lifecycle management** work together to determine who can sign in and which resources they may use.

## 2. Distinguishing Password Change, Reset, and Access Revocation

Workflows that look similar in the UI carry different trust conditions:

| Operation | Starting Condition | Goal | Control Points |
|---|---|---|---|
| **Password change** | User knows the current password and holds a valid session | Replace the active secret with a new one | Re-authentication, policy check, notification, and session handling |
| **Password reset** | User forgot the password or the password no longer works | Restore ability to set a new secret | Independent recovery verification, single-use token, anti-takeover controls |
| **Admin-initiated reset** | Support/security holds a valid request | Force secret replacement during incident handling or support | Approval, operator authorization, audit, and verification conditions |
| **Forced change at next login** | Account issued a temporary secret or policy requires it | Force the user to set their own long-term password | Avoid shared default passwords; protect initial issuance channel |
| **Credential rotation** | Security policy or suspected secret exposure | Replace secrets used by systems or applications | Especially critical for service accounts, secrets, API keys |
| **Disable/deprovision** | Relationship or access is no longer valid | Block login and revoke access | Lock account, sessions/tokens, entitlements, and target apps |

**Changing a password does not mean revoking permissions.** If an employee has left, changing their password does not guarantee old sessions, SaaS accounts, API tokens, groups, or direct permissions have been invalidated. **Leaver requires a dedicated offboarding workflow.**

**Password reset should not be framed like an ordinary password change.** Once a user has forgotten their password, knowing the old password cannot serve as proof; a properly designed, strongly verified recovery method is required.

## 3. Where Are Passwords Managed?

Before changing a password, IAM must identify **which system actually verifies the password**.

| Architecture | Where Password Is Typically Verified | How Password Change Is Performed |
|---|---|---|
| **Centralized IdP** | The IdP or the identity store it uses | Direct user to the official change mechanism at the IdP |
| **Directory with integrated auth** | Directory or delegated password service | Use the source system's protocol/API and protection policies |
| **Application with local password** | The application's own credential store | Change inside that application if not centrally managed |
| **SAML/OIDC federation** | IdP/OP issuing authentication proof | Change at the authoritative authenticator, never by editing tokens |
| **Passwordless** | Passkey, security key, or other method | Manage corresponding authenticators; there may be no password to change |
| **Service/workload account** | Vault, secret manager, platform, or target service | Controlled rotation, usually not via a personal password-change UI |

**SSO (Single Sign-On)** does not mean every application stores the same password. A SAML/OIDC application may simply trust authentication outcomes from the IdP, while another application still maintains independent local accounts.

**SCIM (System for Cross-domain Identity Management)** is primarily for managing users, groups, and attributes. Although the SCIM model can represent certain password-related attributes, **do not assume every application supports it, never bulk-transmit raw passwords, and do not treat SCIM as a universal password-sync mechanism**.

### 3.1. Responsibility Diagram

```mermaid
flowchart LR
    U["User"] -->|"Request password change"| P["Account Management Portal"]
    P -->|"Protected session, re-auth"| I["IdP / Credential Service"]
    I -->|"Verify old secret"| V["Password Verifier Store"]
    I -->|"Securely store new verifier"| V
    I -->|"Credential changed event"| A["Audit / Risk Engine"]
    I -->|"Session handling policy"| S["SSO / Session Control"]
    S -->|"Related sessions or tokens"| R["Applications trusting IdP"]
    H["HRIS / IAM JML"] -->|"Valid identity status & permissions"| I
    H -->|"Provision/deprovision via SCIM/API"| R
```

Two governance tracks must remain distinct: **changing the authentication secret** at the password authority and **granting/revoking accounts and permissions** based on authoritative business sources and IAM policies.

## 4. When Is a Password Change Needed?

Password changes must sit within a **risk-based policy**, not merely a mechanical reminder calendar.

| Scenario | Assessment | Appropriate Action |
|---|---|---|
| User wants to change due to suspected exposure | Potential account takeover risk | Allow change via protected flow; review sessions and suspicious events |
| System detects password in breached lists | Signal that secret is no longer safe | Require replacement, step up verification per policy, handle sessions/tokens |
| Support confirms an account takeover incident | Attacker may still hold valid sessions | Controlled reset, revoke sessions, review MFA and permissions |
| Initial password was temporary only | Must transition to user-controlled secret | Force new password after user verifies identity |
| User changes role (Mover) | Permissions change, password not necessarily exposed | Focus on revoking/granting roles; change password only if warranted |
| User leaves company (Leaver) | Account is no longer permitted access | Disable/deprovision, revoke sessions/tokens/permissions; not just password change |
| Service account secret exposed | Secret may be used outside control | Rotate and handle old credential per workload workflow |
| Policy proposes periodic change for all | Does not always provide security benefit | Re-evaluate against current standards/policies and actual risk |

A modern security practice is **not forcing users to change passwords arbitrarily on short cycles** without risk justification or specific control requirements. Overly frequent forced changes push users toward predictable patterns or unsafe storage. When **signs of password exposure exist**, forcing a change is warranted and must include session controls.

## 5. Preconditions Before Allowing a Password Change

Changing a password alters sign-in capability, so the system cannot blindly trust an HTTP request saying "change the password."

### 5.1. Identify the Right Account and Action Authority

- Authenticate the request via a **valid session** or an IdP-approved channel.
- Derive the **account ID from the server-side authentication context**, never trusting a browser-submitted `user_id` field to change someone else's password.
- Verify the account is in an eligible state for changing; if locked due to risk or Leaver, never auto-reactivate via a password change.
- Distinguish **a user changing their own secret** from **an administrator requesting a reset**; apply distinct authorization policies.

### 5.2. Verify the Current Password

In a normal password change flow, the user supplies their **current password** so the system checks it against the stored verifier. This check reduces the risk that a stolen session alone suffices to change the secret.

However, if the current password itself has been exposed, knowing it **does not guarantee the requester is the account owner**. For sensitive privileges, anomalous signals, or stale sessions, **step-up authentication** with an independent factor—such as a passkey or appropriate MFA—may be needed.

### 5.3. Protect the Session and Request

- Use properly configured HTTPS/TLS; never transmit passwords in query strings or URLs.
- Re-authenticate on risky operations; verify authentication freshness per policy.
- For cookie-based UIs, enforce proper **CSRF protection** alongside SameSite and session policies.
- Limit current-password attempts using rate limits or anti-brute-force controls without creating trivial denial-of-service vectors.
- Never put passwords into logs, analytics, telemetry, error pages, or URL messages.
- Never rely solely on device fingerprints, IP addresses, or existing session presence to bypass required controls.

### 5.4. User Has Lost the Current Password

If the user cannot prove knowledge of the old password, do not create a fake "password change" that skips verification. Use a dedicated **password reset/account recovery flow** with its own proof and anti-takeover mechanisms.

## 6. Secure Password Change Workflow

A typical self-service flow:

1. User visits the **official account management page** from the application or IdP.
2. System validates the session and determines the correct account ID.
3. User is prompted for the current password; high-risk scenarios may require MFA or recent re-authentication.
4. System **verifies the current password server-side**, with attempt limits and safe error messages.
5. User enters and confirms the new password; system validates secret policy.
6. Atomically update the password verifier and record the new credential version.
7. Apply policy to handle old sessions/tokens; rotate the current session when appropriate.
8. Send a security notification to a verified channel **without attaching the password**.
9. Log audit metadata and return a clear outcome without claiming every session was revoked if the system cannot guarantee it.

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant UI as Account Management UI
    participant IAM as IdP / Credential Service
    participant DB as Credential Store
    participant Sess as Session Control
    participant Log as Audit
    User->>UI: Request password change
    UI->>IAM: Protected session and request
    IAM->>IAM: Verify change authority and session conditions
    IAM-->>UI: Require current password and extra verification if needed
    User->>UI: Enter old and new passwords
    UI->>IAM: Submit over TLS
    IAM->>DB: Verify current password verifier
    DB-->>IAM: Result
    IAM->>IAM: Check new password policy
    IAM->>DB: Atomically replace verifier and credential version
    DB-->>IAM: New version recorded
    IAM->>Sess: Revoke/restrict sessions and tokens per policy
    IAM->>Log: Credential changed (no secrets)
    IAM-->>UI: Result and security guidance
    UI-->>User: Completion notice
```

If session handling fails after the password has changed, the system must **explicitly record the failure and continue remediation**, never silently claiming all sessions were terminated. You cannot arbitrarily roll back a password merely because one application does not support logout.

## 7. Validating the New Password: Prioritizing Unpredictability and Usability

The goal of password policy is to reduce guessability or reuse of exposed secrets while helping users choose sufficiently strong passwords.

| Policy | Appropriate Understanding |
|---|---|
| **Sufficient length** | Encourage long passwords or passphrases; specific limits follow assurance level and applicable policy |
| **Not in common/compromised lists** | Block known easy-to-guess secrets, including patterns with company name or username |
| **Allow password managers** | Support generating long, random, unique secrets per account |
| **Allow pasting passwords** | Avoid obstructing password managers and users |
| **Broad valid character support** | Do not arbitrarily restrict characters or truncate secrets unknown to the user |
| **Block reuse when warranted** | Can check historical verifiers per policy without storing plaintext |
| **Avoid mechanical formal rules** | Forcing one uppercase, one digit, one symbol can yield predictable patterns |
| **Avoid unmotivated periodic rotation** | Prioritize changing upon exposure, suspected exposure, or justified control mandates |

**Unsafe** example: passwords based on company name and current year or patterns like `Password123!`. A string appearing to have all character classes yet common remains easy to guess.

**Recommended** example: using a password manager to create a long, random, unique secret for the account; or a long passphrase not drawn from popular quotes or easily discoverable personal facts.

### 7.1. New Password Must Not Match Old Secret

At minimum, if the user enters a new password **identical** to the old one, the change flow should reject it since it produces no security change. Password history policies must verify against secure historical verifiers or an equivalent mechanism; **plaintext password lists must never be stored in the database**.

### 7.2. Unicode and Normalization Issues

If the system supports Unicode characters, frontend, API, and backend layers must apply **consistent** encoding, comparison, and normalization rules per policy. Never silently trim strings, change case, or strip characters at one stage unbeknownst to the user: doing so can cause future sign-in passwords to differ from what the user thinks was saved.

All length limits must be clearly stated and aligned with the password checker's capabilities. Never log secret contents to debug encoding errors.

## 8. Secure Password Storage: Never Store Plaintext

Password-managing applications must store a **password verifier** rather than retaining raw passwords for direct comparison.

A common pattern is a **dedicated, tunable-cost password hashing function** such as Argon2id, scrypt, or PBKDF2 configured to meet environment and standard requirements. A **unique, sufficiently random salt per secret** is required; a separately protected pepper may be added if architecture and operational procedures support it.

Avoid using fast hashes like plain SHA-256 directly for user passwords: they are not designed to make guessing resource-intensive the way dedicated password hashing does.

### 8.1. Verifier Update Rules

1. Verify the old password against the stored verifier and configured algorithm.
2. Evaluate the new secret against policy and blocklists.
3. Generate a suitable fresh salt and compute the new verifier with approved cost parameters.
4. **Atomically replace** the verifier record/credential version; do not let two secrets work simultaneously outside design.
5. Upon success, invalidate the old password in that authentication source.
6. Never return verifiers, sensitive internal policy salts, or the new secret in responses.
7. Log the credential change event without logging plaintext, hashes, or secret contents.

**Pseudocode** example, not a complete production implementation:

```text
function change_password(session, current_password, new_password):
    account = authorize_account_from_server_side_session(session)
    require_recent_authentication_if_policy_demands(account, session)
    enforce_rate_limit(account, session)

    record = credential_store.load_with_version(account.id)

    if not verify_password(current_password, record.verifier):
        record_failed_attempt_without_secret(account.id)
        return generic_invalid_current_password()

    if not password_policy.accept(new_password, account):
        return policy_feedback_without_echoing_secret()

    if verify_password(new_password, record.verifier):
        return reject_reuse_of_current_password()

    new_verifier = password_hash_kdf(
        new_password,
        fresh_random_salt(),
        approved_cost_parameters()
    )

    changed = credential_store.compare_and_swap(
        account.id,
        expected_version = record.version,
        new_verifier = new_verifier,
        new_credential_version = record.version + 1
    )

    if not changed:
        return retry_flow_with_fresh_authentication()

    session_service.apply_credential_change_policy(account.id)
    audit.emit_password_changed_without_secrets(account.id)
    return success()
```

The exact order of event emission and session updates must be fault-tolerant: production systems may need an **outbox or durable queue** so session revocation events are not lost if a process crashes after updating the verifier. Never deploy this pseudocode verbatim without handling session management, transaction failures, and real APIs.

### 8.2. Why Are Atomic Updates and Versioning Needed?

Two browser tabs or two devices might submit password change requests concurrently. If both verify the old verifier and then overwrite unchecked, the final state becomes unpredictable and one change can silently clobber the other.

**Optimistic concurrency**, versioning, or appropriate transactional mechanisms ensure only one update against a specific verifier version succeeds. On conflict, the system should require re-authentication against the new state instead of silently overwriting.

## 9. Sessions, Tokens, and MFA After a Password Change

One of the most dangerous misconceptions is: **"The password changed, so every other session automatically expires."** That is untrue in many architectures.

| Access Path | What Might a Password Change Affect? | Additional Controls |
|---|---|---|
| **New password logins** | New verifier is used, old password rejected | Verify successful change |
| **SSO session at IdP** | May persist depending on policy | Revoke or re-authenticate sessions per risk |
| **Application session cookies** | Apps may maintain independent sessions | Application logout/revocation or coordinated mechanism |
| **Issued OIDC access tokens** | Token contents do not change automatically | TTL, introspection, revocation where supported, dynamic permission checks |
| **Refresh tokens** | May continue obtaining new tokens if unrevoked | Revoke/rotate per authorization server capabilities |
| **API keys / SSH keys / PATs** | Typically independent of interactive passwords | Inventory and revoke upon signs of risk |
| **MFA authenticators** | Usually remain bound to the account | Review unfamiliar devices or replace MFA if takeover is suspected |

### 9.1. Risk-Based Handling

- **Voluntary change, trusted session:** policy may keep the current session after re-authentication, while usually controlling or revoking other sessions based on risk.
- **Suspected account takeover:** prioritize revoking all revocable sessions and tokens, reviewing MFA, recovery factors, and anomalous permission changes.
- **Change due to system incident/widespread leak:** execute incident response procedures and protect corresponding sessions/tokens.
- **Privileged accounts:** may require stronger authentication, revoking admin sessions, and checking PAM.

Do not claim "signed out of all devices" if the system cannot control independent application sessions. UI and audits must accurately reflect what was actually performed.

### 9.2. Changing a Password Does Not Remove MFA

If an attacker already enrolled their own MFA device onto the account, changing the password alone will **not automatically remove that device**. When takeover is suspected, **registered authenticators, recovery channels, trusted devices, and active sessions** must all be reviewed per security procedures.

## 10. Password Changes in SSO and Federation Environments

An enterprise may use a centralized IdP for employees, SaaS apps via SAML/OIDC, and some legacy local apps.

### 10.1. Password at Centralized IdP

When a user changes their password at the IdP, applications using only SAML/OIDC for authentication **usually do not need to receive the new password**. Applications continue trusting assertions/tokens issued by the IdP per configuration; what must be evaluated are **existing sessions, permission claims, and logout mechanisms**.

### 10.2. Applications with Local Passwords

If an application maintains its **own password store**, changing the password at the IdP **does not necessarily change the local password**. Organizations must identify local accounts and decide whether to disable local password login, bind to SSO, or manage changes separately per policy.

**Do not sync a shared plaintext password to multiple applications** as a default solution. Broadly sharing secrets expands the attack surface, creates connector dependencies, and introduces secret storage/transit risks.

### 10.3. Third-Party Federation

With **federated identity**, contractor accounts may be authenticated at a partner's IdP. The resource-providing organization **lacks authority and should not try to alter passwords at a partner IdP** without an explicitly agreed mechanism. What it controls are access conditions, local accounts, groups, roles, and sessions in its own systems.

## 11. Password Changes and the Joiner–Mover–Leaver Lifecycle

### 11.1. Joiner: Initial Password and Account Activation

When a new employee joins:

1. **HRIS or authoritative source** confirms the relationship and effective date.
2. **Identity proofing** binds the right human to the provisioned identity.
3. IAM/IdP creates the account or prepares an unactivated account.
4. The new hire **sets their own** first secret via a secure flow; any temporary secret must be restricted and require change.
5. The IdP sets up MFA, passkeys, or authenticators per policy.
6. RBAC/ABAC and approvals determine permissions; SCIM/API provisions accounts/groups to apps.
7. IAM verifies account and permission status at the eligible effective time.

Do not issue a **shared default password** across cohorts of employees. Any invitation or bootstrap token needs expiration, scoping, replay protection, and delivery solely over controlled channels.

### 11.2. Mover: Role Changes Do Not Automatically Mandate Password Changes

An employee transferring from Sales to Finance typically needs:

- Permission updates based on current role/department/project.
- **Revocation of old permissions**, including directly assigned and time-bound grants.
- Granting new permissions after approval, checking Separation of Duties (SoD).
- Evaluating old sessions/tokens if sensitive permissions changed.

**Role transfers do not inherently expose passwords.** Never use password changes as a substitute for revoking entitlements. However, if privileged access changes or an incident occurred, the organization may require **step-up authentication** or rotation of specific credentials.

### 11.3. Leaver: Disable and Deprovision, Do Not Merely Change Passwords

When a user leaves or a contract ends, process:

1. Disable or block IdP login based on effective time and risk.
2. Revoke sessions and tokens as supported by system capabilities.
3. Remove group memberships, roles, and direct permissions.
4. Deprovision at applications via SCIM/API or controlled workflows.
5. Revoke independent credentials (PATs, SSH keys, local accounts, or personal secrets) as relevant.
6. Reconcile effective permissions and record completion evidence per target.

**Changing a password at Leaver** can be a supplementary technical action in special cases, but **cannot replace** disabling accounts and revoking permissions. In systems with multiple contracts/assignments, verify whether other valid relationships remain before locking the entire identity.

## 12. Service Accounts and Non-Interactive Passwords

For **service accounts, bots, CI/CD runners, and workload identities**, secrets may be passwords, client secrets, API keys, private keys, or certificates. Secret replacement is normally called **credential rotation**, and should not mimic an employee password-change UI.

A controlled rotation workflow:

1. Confirm workload, owner, and permission scope in the **service catalog/CMDB or authoritative technical source**.
2. Inventory components using the old credential, environments, and dependent apps.
3. Generate a new credential securely and store it in an appropriate **secret manager/vault**.
4. Distribute via a secure channel and update consumers; verify the workload operates using the new credential.
5. Revoke the old credential on schedule, never leaving two secrets active indefinitely.
6. Audit, verify no clients depend on the old secret, and update owner/rotation schedules.

If a target system **allows only one active credential**, schedule a cutover or maintenance window to prevent outages. If **two credentials are supported during transition**, the overlap window must be short and controlled.

When an employee owning a workload **changes roles or leaves**, IAM must transfer ownership, review permissions, and consider secret rotation if personal access risk remains. **Never automatically delete an active workload merely because its human owner became a Leaver.**

## 13. Reset and Recovery Flows When the User Does Not Know the Old Password

Although this lesson focuses on **password change**, understanding the boundary with **password reset/account recovery** is essential.

A secure reset flow typically:

- Allows users to initiate requests without revealing whether an account exists via exploitable messages.
- Verifies the requester via **registered, controlled recovery methods**, with risk-appropriate assurance.
- If using a recovery token, ensures it is **unpredictable, time-limited, single-use, and bound to the right account/purpose**.
- Never sends a new password via email or support channels; lets the user set it directly in a trusted interface.
- Throttles retry attempts and prevents token replay after completion.
- Controls sessions, MFA, and recovery factors per takeover-response policies.
- Logs audits and security notifications over verified channels without secrets.

**Email or phone number is not absolute proof of identity.** If an attacker compromised the recovery channel, the reset flow can become an account takeover path. Privileged accounts and fraud-flagged cases normally require stronger recovery workflows, potentially including independent identity checks.

## 14. Error Handling, User Experience, and Data Protection

### 14.1. Error States to Distinguish

| Scenario | Appropriate Response |
|---|---|
| Current password is incorrect | Report failure to verify current secret; disclose no verifier details |
| New secret fails policy | Explain helpful policy rules without echoing back the password |
| User has not re-authenticated when policy requires | Redirect to official re-authentication/step-up flow |
| Two concurrent change requests | Block overwrite; prompt retry against the new credential version |
| Request timeout after DB already updated | Safely verify business state; avoid wrong responses or auto-restoring the old password |
| Verifier updated but session revocation failed | Log the error clearly, continue revocation tasks, and notify appropriately |
| IdP temporarily unavailable | Do not buffer temporary secrets in logs/queues; allow safe retry |
| Account locked due to incident or Leaver | Never reactivate via a password change action |
| Auth policy blocked due to repeated failures | Provide recoverable notice and safe support channel, avoiding permanent lockout |

A good UI lets users **use password managers, paste passwords, toggle character visibility, and receive clear feedback**. Pay attention to accessibility, reasonable attempt limits, and lost-MFA procedures; discourage users from sending passwords to support staff.

### 14.2. Never Expose Secrets in Supporting Systems

Never log passwords into:

- Server access logs, URL queries, error traces, or APM attributes.
- Event queues, dead-letter queues, message buses, or password-change webhooks.
- Audit logs, experience analytics, support screens, or internal chats.
- Notification emails, push notifications, and audit reports.

A `PASSWORD_CHANGED` event needs only account ID, timestamp, method, risk level, outcome, and correlation ID; it must never contain plaintext, verifiers, or old passwords.

## 15. Password Change API and Transaction Design

A self-service API can accept the old and new passwords in a **request body sent over TLS**, after session and CSRF checks pass. Below is a **conceptual interface sample**, not a standard API contract:

```http
POST /api/v1/me/change-password HTTP/1.1
Host: identity.example.org
Content-Type: application/json
Cookie: <secure-session-cookie>
X-CSRF-Token: <valid-csrf-token>

{
  "currentPassword": "<current-secret>",
  "newPassword": "<new-secret>"
}
```

Values in the example are **placeholders**; never copy them as real secrets.

### 15.1. What the Server Must Decide Independently

- Derive the target account from the **authenticated session**, never accepting an arbitrary `accountId` from the client.
- Accept requests only over HTTPS and protected channels/endpoints.
- Validate current password, session freshness/MFA, and new password policy server-side.
- Rate limit by context appropriately; write audit records without secrets.
- Write the new verifier atomically and prevent update races.
- Revoke or restrict sessions/tokens per policy; use durable retries for failed post-processing.
- Never return plaintext, hashes/verifiers, or information aiding secret guessing.

**Avoid building a single "change any user's password" API** and merely hiding the account ID field in the UI. Separate self-service APIs from administrative APIs with distinct authentication, authorization, approvals, and auditing.

## 16. End-to-End Example: Employee Proactively Changing Password

Suppose **Ha** is an employee with account `identity-2051` at the corporate IdP and uses SSO to access a document application.

### 16.1. Before Changing

Ha receives an alert that an old password may have appeared in a data breach at another service. Ha opens the **official account management portal** from a known corporate URL, avoiding unfamiliar links.

The IdP checks her session and prompts for her current password and an appropriate MFA method because this is a risk-flagged situation. Ha uses a password manager to generate a random, unique password meeting policy.

### 16.2. Replacing the Credential

The IdP verifies the current password, rejects known-weak patterns, and stores the new verifier with an appropriate salt and password hashing algorithm. The old password can no longer sign in to the IdP.

The IdP logs a `PASSWORD_CHANGED` event, handles old sessions, and notifies Ha via a verified channel. Ha is instructed to review unfamiliar sessions and registered authenticators if account takeover is suspected.

### 16.3. Impact on SSO and Applications

The SSO-enabled document application **does not need to receive the new password**. However, an already open document session might remain valid depending on the app's session mechanism. IAM/IdP must enforce logout/revocation and assess residual risk according to component capabilities.

Ha's permission to view documents **does not change** simply because her password changed. RBAC/ABAC continues relying on roles, assignments, and business approvals.

### 16.4. If Ha Transfers Departments or Leaves

When Ha becomes a **Mover**, IAM updates roles/groups and revokes old permissions based on the HR event; the new password can continue being used if still safe. When Ha becomes a **Leaver**, IAM disables the account and revokes permissions/sessions across targets; **never treat Ha having changed her password as a reason to retain access after departure**.

## 17. Auditing Password Change Events

Audit information must support fraud detection, incident investigation, and compliance proof without creating another secret store.

| Audit Field | Meaning |
|---|---|
| `event_id` | Identifier of the password change event |
| `identity_id` / `account_id` | Subject and account modified |
| `event_type` | E.g., `PASSWORD_CHANGED` or `PASSWORD_CHANGE_FAILED` |
| `initiator_type` | Self-service user change, admin reset, system-enforced |
| `auth_context` | Type of re-authentication/MFA used, containing no secrets |
| `credential_version` | New version after change, if supported by the system |
| `occurred_at` | Processing timestamp |
| `session_action` | Sessions/tokens revoked or not yet revocable per policy |
| `risk_reason` | Voluntary, suspected exposure, recovery, incident response |
| `result` / `correlation_id` | Outcome and correlation with other events |

**Metadata-only** JSON example:

```json
{
  "event_id": "pwd-change-2026-0042",
  "event_type": "PASSWORD_CHANGED",
  "identity_id": "identity-2051",
  "account_id": "idp-user-2051",
  "initiator_type": "SELF_SERVICE",
  "risk_reason": "USER_SUSPECTED_COMPROMISE",
  "credential_version": 7,
  "session_action": "REVOKE_OTHER_IDP_SESSIONS_REQUESTED",
  "session_action_verified": true,
  "occurred_at": "2026-11-23T08:30:00Z",
  "result": "SUCCESS",
  "correlation_id": "req-9017"
}
```

`session_action_verified=true` in the example **confirms only the scope verified by the IdP**; it does not prove every independent application session across the entire system was destroyed.

### 17.1. Metrics to Monitor

- **Password change success rate:** percentage of verified operations succeeding.
- **Failed current-password attempts:** number of wrong current-secret entries prior to change.
- **Suspicious change attempts:** changes exhibiting anomalous signals requiring review.
- **Session revocation coverage:** scope of sessions/tokens revoked or controlled after change.
- **Recovery vs change ratio:** ratio of resets due to lost secrets vs. changes while knowing the secret.
- **Helpdesk override rate:** number of admin resets, with reason/approval.
- **Credential-related incident follow-up:** whether change events in exposure contexts are investigated and closed.

Never set a KPI of "more password changes equals greater security." Measure **account protection quality and incident handling**, not raw secret replacement counts.

## 18. Key Test Cases

| Scenario | Expected Outcome |
|---|---|
| Valid user, knows old password, new secret meets policy | Succeeds; old password can no longer authenticate |
| Incorrect current password entered | Rejected, appropriately rate-limited, verifier unchanged |
| Stolen session without knowing old password | Cannot change via standard flow; risk-based step-up enforced |
| New password matches current password | Not accepted as a valid change |
| New password is common or in breached list | Rejected per policy |
| User pastes long string from password manager | System processes consistently without silent truncation |
| Two tabs submit concurrent requests | No unchecked overwrite; consistent credential version |
| DB update succeeds but response times out | System does not auto-restore old verifier or store plaintext |
| Change succeeds but session revocation fails | Clear error state/alert and continued remediation |
| App session persists after IdP change | Do not assume revoked; verify application capabilities |
| Recovery token reused | Rejected; cannot reset a second time |
| User forgot old password | Redirect to verified reset/recovery, never skip current-password check |
| Leaver user | Cannot change password to reactivate account |
| Mover transfers departments | Change roles/permissions via IAM; do not treat password change as authorization |
| Account has rogue MFA added by attacker | Response workflow inspects and revokes suspicious authenticators |
| App uses SSO with no local password | Do not push password sync into the app |
| Legacy app still has local password | Record independent credential source; do not promise IdP change updated app |
| Service account rotation after suspected exposure | Consumers cut over to new secret; old secret revocation verified |
| API logs or errors contain secrets | Tests detect and block exposure |
| Admin reset lacks authority/approval | Rejected and audited |
| HTTP request uses someone else's account ID | Server prevents cross-account change |

## 19. Common Mistakes to Avoid

| Mistake | Impact | Remediation |
|---|---|---|
| Allowing password change solely via an old session cookie | Hijacked session can change the secret | Re-authenticate and step up by risk |
| Skipping current password in change flow | Blurs into weak recovery | Separate change and recovery with distinct standards |
| Enforcing only rigid character rules | Users pick predictable patterns | Encourage length, block common/compromised passwords |
| Forcing frequent changes without reason | Adds burden and unsafe behaviors | Risk-based and control-mandated policy |
| Storing or sending plaintext passwords | Secret exposed across multiple systems | Dedicated password hashing, TLS, and redaction |
| Using plain SHA-256 for passwords | Speeds offline guessing if verifier leaks | Password hashing with proper cost and unique salt |
| Non-atomic verifier updates | Concurrent overwrites or undefined states | Versioning, transactional/CAS updates |
| Keeping all old sessions after an incident | Attacker can maintain access | Revoke sessions/tokens and review recovery/MFA |
| Assuming SSO syncs passwords to every app | Misses independent local accounts | Inventory credential-owning systems |
| Changing passwords instead of Leaver offboarding | Roles, sessions, PATs, and groups remain | Disable/deprovision and reconcile permissions |
| Admin reset via unverified tickets | Vulnerable to social engineering and takeover | Approvals, identity verification, and audit |
| Forcing new passwords through helpdesk | Adds another party knowing the secret | Self-service and secure reset channels |
| Service account rotation without consumer control | Workload outage or continued old-secret use | Vault, distribution, verification, and planned secret revocation |

## 20. Principles to Remember

**Changing a password is changing one account authentication secret**, not changing an identity or automatically revoking all IAM permissions.

To implement properly in enterprise systems:

1. **Identify the password authority:** IdP, directory, local app, or secret manager; never equate with SSO/SCIM.
2. **Distinguish password change, reset, and account recovery:** each flow requires different verification proof and action authority.
3. **Protect the change step:** secure session, current password verification, re-authentication, MFA/step-up, CSRF, and risk-based rate limits.
4. **Prioritize unpredictable new secrets:** long enough, not common/breached, password-manager friendly; avoid counterproductive formal rules.
5. **Store verifiers, never plaintext:** dedicated password hashing, unique salts, atomic updates, and versioning.
6. **Handle sessions/tokens realistically:** changing an IdP password does not automatically destroy all app cookies, access tokens, and independent credentials.
7. **Integrate with JML:** Joiners establish initial secrets; Movers update permissions; Leavers disable/deprovision and revoke access paths.
8. **Manage service accounts via proper rotation**, with owners and consumer cutover plans, never mechanically copying human workflows.
9. **Log audits safely:** store only necessary metadata; never log passwords, verifiers, or secrets.
10. **Test failure modes:** concurrent changes, timeouts, failed session revocation, local apps, and residual access.

**Conclusion:** a solid password-change workflow protects users from secret hijacking, updates authentication credentials securely, and coordinates with the IdP and session controls. To reduce **residual access**, full identity lifecycle management, RBAC/ABAC, provisioning, reconciliation, and JML event-driven revocation remain essential.
