# Account Lifecycle

> **Chapter:** Account  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Scope:** Account management in authentication systems, from identity creation and attaching authentication methods to usage, modification, recovery, suspension, and account termination.

## 1. An account has a lifecycle, not just a login screen

An **account** is the record a system uses to represent a subject, binding together identifiers, authentication methods, status, and related permissions. A subject can be a user, a service, or a device. The **account lifecycle** is the set of states and transitions that the record goes through from creation until retirement.

An account that signed in securely today can still be taken over tomorrow via an email change, adding a new authentication method, or abusing the recovery process. A departing employee may no longer sign in, yet old sessions or tokens can continue accessing data if the system has not handled revocation. Therefore, protecting an account requires controlling its **entire lifecycle**.

### Learning objectives

After this lesson, learners can:

1. Distinguish between account, identity, username, credential, authentication method, session, and access permissions.
2. Describe the stages of account creation, verification, activation, usage, maintenance, recovery, deactivation, and deletion.
3. Design state-transition conditions and trust boundaries to prevent account takeover.
4. Apply principles to defend against phishing, replay, sign-in abuse, and recovery flow exploitation.
5. Identify the consequences for sessions, tokens, permissions, and data when account status changes.

## 2. Concepts that must not be conflated

| Concept | Role | Example |
|---|---|---|
| **Account** | Subject record and management state | Employee account with internal ID 824 |
| **Identity** | Set of attributes identifying a subject within a context | Employee of organization X; customer number 824 |
| **Identifier** | Value used to reference or locate an account | Internal ID, username, email address |
| **Credential / authenticator** | Secret or mechanism used to prove control over an identity | Password, passkey, TOTP app, certificate private key |
| **Authentication** | Verifying evidence presented by the requesting subject | Verifying a passkey or password plus MFA |
| **Session / token** | Mechanism to maintain or propagate authenticated context | Session cookie, access token, refresh token |
| **Authorization** | Deciding what a subject may do on which resources | Permission to view one's own invoices |

**Internal account IDs** should be stable, independent of mutable emails or usernames. An email can change hands, be reassigned, or be attached to multiple login relationships; thus it should not be assumed to be an immutable identifier key across the account lifecycle.

Three related but distinct lifecycles exist:

- **Account lifecycle:** creation, activation, active use, suspension, recovery, deactivation, deletion.
- **Credential lifecycle:** enrollment, usage, replacement, revocation of authentication methods.
- **Session/token lifecycle:** issuance, refresh, expiration, sign-out, revocation.

When an account is locked or disabled, merely flipping a flag in the database is usually **not enough**: sessions, tokens, permissions in other services, and recovery methods must also be addressed.

## 3. Map of stages

A system may use various states and names. The following diagram is a **reference model**, not a mandatory state set for every product:

~~~mermaid
stateDiagram-v2
    [*] --> PendingActivation: Register or provision account
    PendingActivation --> Active: Meet activation conditions
    PendingActivation --> Expired: Invitation expired / registration canceled
    Active --> Active: Change profile / credentials / permissions
    Active --> TemporarilyLocked: Risk response or temporary lock
    TemporarilyLocked --> Active: Review and unlock
    Active --> Suspended: Admin decision / incident
    TemporarilyLocked --> Suspended: Confirm incident
    Suspended --> Active: Authorized restoration
    Active --> Disabled: Offboarding / account closure
    Suspended --> Disabled: Terminate usage rights
    Disabled --> DeletedOrArchived: Eligible for data processing
    Expired --> DeletedOrArchived
    DeletedOrArchived --> [*]
~~~

| Stage | Condition or Goal | Notable Controls |
|---|---|---|
| **Creation** | Determine account provisioning source and scope | Prevent bulk creation, prevent identifier confusion/squatting |
| **Verification and activation** | Prove control over contact channel or identity at required level | Single-use verification codes, expiration, context binding |
| **Active** | Sign in and use authorized resources | Appropriate authentication, per-request authorization, session protection |
| **Maintenance** | Change email, password, passkey, MFA, attributes, and permissions | Re-authentication, intent verification, logging, and notifications |
| **Recovery** | Regain access when credentials are lost | Risk-proportionate assurance, anti-takeover protections |
| **Lock / suspension** | Block temporarily or by authorized decision | Block access, handle sessions/tokens, unlock procedure |
| **Deactivation** | Terminate ability to use the account | Revoke appropriate permissions, sessions, integrations, and credentials |
| **Deletion / archiving** | Handle data per business needs and applicable obligations | Data minimization, retention control, and ID reuse prevention |

**Temporary lock**, **suspension**, and **deactivation** should carry distinct meanings in policy. For example, a lock after repeated wrong password attempts can be lifted via controlled mechanisms; a suspension due to suspected compromise requires investigation; deactivation upon employee offboarding must permanently end long-term access. Also avoid turning automatic locking into a denial-of-service tool: an attacker should not be able to paralyze large numbers of accounts simply by submitting repeated wrong passwords.

## 4. Creation step: who has the authority to create an account?

Two common models:

**Self-registration:** users provide minimal information to create an account. Automated behavior must be rate-limited, identifier format and duplicates validated, and messages avoided that reveal whether an email already has an account if doing so creates risk. The system must not grant sensitive permissions just because an email address was entered into a form.

**Managed provisioning:** administrators, HR systems, or identity management platforms provision accounts upon joining an organization. Account provisioning authority must come from a trusted source, with clear role scope and reconciliation mechanisms. A record appearing in an HR roster does not mean the owner has completed their first authentication step.

### Distinguishing contact channel verification from identity verification

When a user clicks a link sent to an email address, the system has grounds to believe they **control the receiving mailbox** at that moment. This **does not automatically prove** they are a specific real-world person, hold a specific job title, or have authority over an organization. If higher identity assurance is required, an identity proofing process appropriate to the risk and context is needed.

An activation or invitation link should:

- Have a sufficiently unpredictable random value, be single-use, time-limited, and bound to the exact purpose/account.
- Be transmitted over an appropriate channel; never appear in logs, analytics tools, or external redirect URLs.
- Be processed server-side with status checks and atomic consumption to prevent reuse.
- Not automatically grant elevated privileges if identity proofing or approval is still incomplete.

For example, an administrator invitation accidentally sent to an email outside the organization **should not** immediately let the recipient access all data upon simply clicking the link. The workflow may require additional verification through the organizational identity system and appropriate approval.

## 5. Activation and attaching authentication methods

**Account activation** is the point where the system accepts a set of conditions before allowing access. Conditions may include email verification, invitation acceptance, authentication method enrollment, and completing an approval step. Do not use a single boolean to represent all conditions when those conditions carry different assurance levels.

| Method | Lifecycle Management Tasks | Typical Risks |
|---|---|---|
| Password | Set, change, check against leaked passwords, reset when lost | Reuse, password guessing, phishing |
| TOTP/MFA | Enroll device, verify working state, replace/revoke, backup codes | OTP phishing, lost device, weak MFA reset |
| Passkey/WebAuthn | Register public key, bind to correct domain, manage devices/credentials | Compromised device, unauthorized key addition, weak recovery |
| Certificate/mTLS | Issue, protect private key, renew, and revoke certificates | Key leakage, expired certificates, or misissued subject |
| API key/service secret | Issue with narrow scope, store secrets, rotate, and revoke | Leaked in source code, pipelines, or logs |

Passwords must be stored using a **dedicated salted password-hashing algorithm**, such as properly configured Argon2id, rather than plaintext or fast general-purpose hashes. Passkeys/WebAuthn use key pairs and domain-bound verification, giving stronger phishing resistance than relayable OTPs. Still, **adding a new passkey** must be carefully protected: if an intruder hijacks a session and registers their own key, they can maintain long-term access.

For backup methods, recovery codes should be sufficiently random, single-use, and stored in a way that minimizes exposure risk. The system must also provide a way to revoke old authentication methods when a user loses a device or compromise is detected.

## 6. Active state: sign-in is only the beginning

In the active state, users authenticate using registered credentials. The system must additionally evaluate account status, request risk, and resource access conditions.

~~~mermaid
flowchart LR
    C["Untrusted Client"] -->|"Credential / challenge response"| A["Authentication Service"]
    A --> V{"Valid evidence and account status?"}
    V -->|"No"| D["Deny and record event"]
    V -->|"Yes"| S["Issue bounded session/token"]
    S -->|"Resource request"| P["Trusted API"]
    P --> Q{"Session/token valid and authorized?"}
    Q -->|"No"| R["Deny"]
    Q -->|"Yes"| T["Execute action"]
~~~

Several controls for the active phase:

1. **Sign-in abuse prevention:** multi-signal rate and attempt limiting, credential stuffing detection, anomaly checks, and account enumeration prevention. Use appropriate error responses to limit disclosing username/email existence.
2. **Phishing resistance:** prioritize phishing-resistant methods for high-risk resources; do not treat all MFA types as having equivalent protection.
3. **Replay protection:** use TLS, protocol-compliant challenges/nonces, expiration limits, and replay defenses where needed; never reuse single-use links or codes.
4. **Session protection:** web cookies should have `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; protect against session fixation, XSS, and CSRF per context; keep tokens out of URLs/logs.
5. **Continuous authorization:** every API request must identify the subject and check permissions on the specific resource; a valid account does not mean access to all data.
6. **Step-up authentication:** require fresh or stronger evidence before operations like changing recovery email, adding authentication methods, or transferring funds.

### How does account status affect tokens?

Suppose a user holds an access token with 20 minutes remaining, but the account was just suspended. If APIs only verify the JWT's signature and expiration, the token **may still be accepted** while unexpired, depending on architecture. Systems requiring fast revocation must consider short token lifetimes, server-side status/session checks, revocation lists, or equivalent mechanisms.

Do not confuse an OpenID Connect **ID token** with an **access token** used to call APIs. APIs must validate the proper token type, issuer, audience, expiration, scope, and access permissions. For server-side sessions, invalidating session state can block subsequent requests faster, provided services sharing that state receive updates.

## 7. Account maintenance: changes can be more sensitive than sign-in

While an account is active, the subject may change passwords, contact addresses, trusted devices, passkeys, MFA factors, display names, or organizational roles. Not all changes carry the same risk level.

| Change | Security Conditions to Consider | After the Change |
|---|---|---|
| Change display name | Valid session and edit permission | Keep history if business requires |
| Change password | Re-authenticate when appropriate; protect new password | Consider revoking old sessions/refresh tokens and notifying |
| Change primary email | Verify control of new email; step-up for sensitive actions | Notify via old channel if appropriate; review recovery mechanisms |
| Add passkey or MFA device | Prove strong account control, confirm intent | Record credential and send change notification |
| Remove last MFA method | Prevent downgrade flow from bypassing policy | Ensure controlled replacement/recovery option exists |
| Grant admin permissions | Authorized approval and scope check | Update permissions and existing sessions/tokens per policy |
| Link new identity provider | Re-authenticate target account and verify proof from linked provider | Record link, provide secure unlinking mechanism |

In particular, **an email address is not immutable proof of the same human being**. An organization can reassign an email when an employee leaves. When linking an account to an identity provider (IdP), rely on a stable identifier within the issuer's scope—such as OpenID Connect's **issuer + subject (`iss`, `sub`)** pair—after properly validating the token. Automatically merging two accounts solely because emails match can introduce account takeover vulnerabilities.

### Boundaries when linking accounts

For example, someone signed in with a password wants to link their Google account or corporate IdP. The application must confirm **that person controls the current account** and **controls the new identity**, then record the linking intent. A matching email sent from an external provider is not authorization to merge two profiles.

## 8. Recovery: the fallback path must be protected

Users may forget passwords, lose security keys, change phones, or lose access to email. **Account recovery** is the process of restoring the ability to sign in; therefore, if abused, it can be equivalent to **granting account control to a new subject**.

### Reference password reset flow

1. User requests recovery. Responses avoid revealing whether the account exists; rate-limit and monitor abuse.
2. Server generates a sufficiently strong random code bound to the exact account and recovery purpose, short-lived and single-use. It may be stored hashed to reduce damage if storage leaks.
3. Code is sent over a policy-permitted channel. The system must recognize that email control does not always provide high identity assurance.
4. Server validates the code, account status, and risk, then allows resetting credentials per policy. Consumption of the code must be marked **atomically** so two concurrent requests cannot reuse the same code.
5. After recovery, the system notifies via appropriate channels, revokes or reviews old sessions/refresh tokens, and inspects recently added authentication methods.

For high-risk accounts, **an email link alone** may not provide sufficient protection. Pre-issued recovery codes, another active authentication method, controlled identity verification, or supervised support workflows may be needed. Never email a new password in plaintext or let support staff directly view users' passwords.

### Frequently overlooked recovery flaws

- Removing MFA based solely on a phone request or easily discoverable personal info.
- Allowing recovery email additions without re-authentication.
- Recovery tokens that live too long, are reusable, or appear in logs.
- Resetting a password while keeping the attacker's sessions or newly added credentials alive.
- Relying on security questions whose answers can be found online.
- Recovering a suspended account through standard flows, bypassing an administrator's decision.

**Principle:** recovery and support mechanisms must achieve assurance commensurate with the resources the account can access. Strong MFA loses much of its value if it can be bypassed via a weak recovery procedure.

## 9. Lockout, suspension, and incident response

Do not lump all inactive states into one operation. The system must define:

| Situation | Potentially Appropriate State/Response | Points to Verify |
|---|---|---|
| Repeated wrong password attempts | Rate limiting, stepped-up challenges, or temporary lockout per policy | Prevent attackers from mass-locking other users' accounts |
| Session detected from anomalous source | Require re-authentication or temporarily suspend session | Revoke suspicious sessions, preserve logs |
| User reports lost MFA device | Revoke lost credential; use secure recovery flow | Do not allow enrolling a new device on unverified claims alone |
| Evidence of account compromise | Suspend/restrict access and investigate | Review sign-in methods, tokens, permission changes |
| Employee offboarding | Deactivate per HR workflow | Revoke permissions, sessions, linked accounts, and API keys |
| Long-inactive account | Assess risk, notify, lock, or delete per policy | Check retention obligations and legitimate recovery needs |

When an incident occurs, a standard flow includes: **halt ongoing access → verify ownership → revoke exposed evidence → fix configuration and permissions → controlled restoration → monitor for recurrence**. Changing a password alone may not suffice if an attacker already added a passkey, minted a refresh token, or linked a new IdP.

Unlocking must have **conditions**: timer expiration, re-authentication, anti-abuse checks, or authorized approval. Never allow users to restore an incident-suspended account back to active simply through “forgot password.”

## 10. Deactivation, deletion, and retention

### Deactivation

A deactivated account typically can no longer authenticate or use resources. Depending on architecture, you must:

1. Block new sign-ins and unauthorized recovery operations.
2. Revoke server sessions, refresh tokens, API keys, and relevant credentials or certificates as needed.
3. Address unexpired access tokens, permission caches, SSO sessions, and dependent services.
4. Revoke roles, groups, delegations, and data access permissions.
5. Record who/what mechanism performed it, basis, timestamp, and outcome; protect logs.

**Signing out of one application** does not necessarily sign out of the identity provider or other services. Deactivation events must propagate to linked systems per appropriate protocols and policies; any sync latency must be acknowledged and managed.

### Deletion or archiving

Account deletion may include removing identifying data, links, stored tokens, dependent records, and secrets. However, some business data or logs may need to be retained for periods permitted or mandated by applicable policy/law. Design must separate **sign-in capability**, **data that must be retained**, and **data eligible for deletion**.

Do not reuse deleted internal account IDs to represent someone else; business tables, audit records, and legacy references could inadvertently point to the new subject. Define how data is handled in backups, caches, analytics systems, and external providers.

**Reactivating** a deactivated account is a sensitive action. The operator must have authority, verify the source state, refresh credentials per policy, and re-evaluate permissions instead of automatically restoring all old privileges.

## 11. Trust boundaries and invariants to preserve

In design, an **invariant** is something that must always hold regardless of which API or flow initiates a change.

| Invariant | Why It Matters |
|---|---|
| An account not in a permitted state cannot be issued a new session | Prevents signing in with old credentials of a disabled account |
| Credentials must bind to the right account and have valid status | Prevents misusing revoked credentials or another user's credentials |
| Sensitive credential/identifier changes require appropriate proof and intent | Prevents takeover via settings pages or CSRF |
| Recovery, activation, and invitation tokens are purpose-bound and single-use | Prevents replay and context confusion |
| A valid account still requires resource-level authorization checks | Prevents accessing others' data |
| Deactivation must affect sessions/permissions per system requirements | Prevents DB state and actual access capability from contradicting |
| State transitions leave an audit trail and resist concurrent overwrites | Aids investigation and reduces race conditions |

A client can send a request saying “set account status = active,” but the server must never trust client-supplied values. **Authority to transition state** must be evaluated from identity, roles, event source, and current state; updates must be atomic when required.

### Pseudocode for state transitions

~~~typescript
// Pseudocode illustrating policy, not a production implementation.
async function activateAccount(actor, accountId, proof) {
  return transaction(async (tx) => {
    const account = await tx.getAccountForUpdate(accountId);
    if (!account || account.status !== "PENDING") {
      return { ok: false, reason: "invalid_transition" };
    }

    const verified = await tx.consumeActivationProof({
      accountId,
      proof,
      purpose: "ACTIVATE",
    });
    if (!verified) return { ok: false, reason: "invalid_proof" };

    if (!(await mayActivate(actor, account, verified))) {
      return { ok: false, reason: "not_authorized" };
    }

    await tx.setAccountStatus(accountId, "ACTIVE");
    await tx.appendAuditEvent({
      action: "ACCOUNT_ACTIVATED",
      accountId,
      actorId: actor?.id ?? "self-service",
    });
    return { ok: true };
  });
}
~~~

This example uses a transaction to prevent double activation and explicitly checks source state, evidence, permissions, and logging. In real implementations, account for error handling, idempotency, concurrency locking, and sending notifications only after the transaction commits. Do not copy this pseudocode verbatim as a complete authentication mechanism.

### Minimal data for control

A data model typically separates the following objects:

~~~text
Account
  id                  // immutable internal ID
  status              // PENDING, ACTIVE, SUSPENDED, DISABLED...
  createdAt, updatedAt, disabledAt

AccountIdentifier
  accountId, type, value, verifiedAt

Authenticator
  id, accountId, type, state, enrolledAt, revokedAt

Session / RefreshTokenRecord
  id, accountId, createdAt, expiresAt, revokedAt

AccountLifecycleEvent
  accountId, actorId, action, reason, occurredAt
~~~

This is a conceptual diagram; actual fields depend on technology. Never store plaintext passwords or secret tokens in such records; minimize sensitive information in audit events. Services using self-contained access tokens may additionally require a state version, introspection, or appropriate revocation mechanisms.

## 12. Special cases: service accounts and federated sign-in

### Service accounts

Service accounts do not have a human typing a password every day, yet they still have an account lifecycle: provisioned by an authorized owner, assigned a machine identity/certificate or key, scoped with minimal permissions, rotated for secrets, and revoked when the application retires. Prefer managed ephemeral workload identities where supported by the platform to reduce long-lived secrets.

Avoid sharing one administrative account across multiple services whenever possible: it impairs traceability, per-system revocation, and least privilege. When an operator leaves, audit the secrets, accounts, and integrations they owned or managed.

### Federated sign-in (federation/SSO)

In SSO, the application relies on an identity provider for authentication while remaining responsible for the **local account, identity mapping, and resource authorization**. Handle events such as users being added to groups, changing departments, changing email, being disabled at the IdP, or having permissions revoked in the application.

Do not assume logging out of the application has revoked all IdP sessions. Nor may two accounts from two organizations be auto-merged merely because they share a display name or unverified email.

## 13. Practical scenario: employee transfers departments then offboards

**Context:** A company operates an internal portal. Employee Lan is provisioned an account upon joining, signing in with SSO and a passkey. Lan transfers from sales to finance, and later leaves the company.

| Moment | Lifecycle Transition | System Actions to Consider |
|---|---|---|
| Onboarding day | Provisioned → pending activation | Attach exact employee identifier, verify invitation, enroll passkey |
| First sign-in | Pending activation → active | Verify IdP/passkey and initial role-appropriate permissions |
| Department transfer | Active, permission change | Remove sales data access, grant finance permissions upon approval |
| Lost phone | Credential replacement/recovery | Re-verify subject, revoke lost method, issue new method |
| Offboarding | Active → disabled | Block SSO entry to app, revoke sessions/tokens and permissions across linked systems |
| Retention end | Disabled → deleted/archived | Process data, replicas, and logs per policy |

**Two design flaws to spot:**

1. Sales permissions are hardcoded inside a JWT still valid after Lan moves to finance. APIs do not re-check policy, so Lan continues accessing old data. Appropriate token lifetimes and permission refresh/revocation strategies are needed to match change requirements.
2. After the account is disabled, the “forgot password” link still allows reactivating the account and issuing a new session. The recovery flow is bypassing authorized state transitions. Account status must be checked before permitting recovery.

### Short exercise

Draw the state sequence for a customer account with password + TOTP as they: (1) create an account, (2) verify email, (3) lose their phone, (4) reset their password, and (5) request account closure. At each step, answer:

- Who initiates the action, and what do they use to prove control?
- Which state transitions does the server permit?
- Must old sessions, tokens, or authenticators be revoked?
- If the same request arrives twice or two requests arrive concurrently, what must remain invariant?
- Which events must be logged and what notifications should the user receive?

There is no single workflow suited to every system; justify your choices based on account sensitivity and the resources it accesses.

## 14. Account lifecycle review checklist

- [ ] Account status is clearly separated from credential status and session/token status.
- [ ] Internal ID does not depend on reassignable or mutable emails or usernames.
- [ ] Creation, activation, and user invitations have conditions, expiration, and abuse limits.
- [ ] Email verification is properly understood as contact channel control, not inherently real-world identity.
- [ ] Registering, replacing, and revoking passwords/MFA/passkeys/certificates checks authorization and intent.
- [ ] Sign-in defends against phishing, replay, credential stuffing, and account enumeration at an appropriate level.
- [ ] Every resource request checks both session/token state and server-side authorization.
- [ ] Changing email, adding authenticators, linking IdPs, and granting elevated roles require appropriate re-authentication/step-up.
- [ ] Recovery provides no weak path to bypass MFA or suspension states.
- [ ] Lockout and suspension have authorized unlock procedures and resist abuse as a denial-of-service vector.
- [ ] Deactivation includes a plan to revoke sessions, refresh tokens, API keys, permissions, and related integrations.
- [ ] Data, replicas, and logs are deleted/archived per policy; old IDs are never reused.
- [ ] State transitions prevent double-use of single-use codes, concurrent overwrites, and include audit logs.

## Takeaways

The account lifecycle connects **humans or services**, **authentication evidence**, **sessions/tokens**, **access permissions**, and **administrative state**. At every transition, define: **who requests**, **what evidence is strong enough**, **which state transition the server permits**, **which permissions/sessions must change**, and **which events must be recorded**.

A well-protected account does not merely sign in securely. It must also be created for the right person, bound to the right credentials, maintain valid permissions, recover under strict control, and terminate access on time.
