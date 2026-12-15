# Local identity

## 1. What is local identity?

A **local identity** is an identity created and managed within the identity domain of the system under consideration itself. With local sign-in methods, the system directly manages the authentication factors attached to the account, rather than relying solely on authentication results issued by an external identity provider.

For example, a portal allows users to register an account, set a password or passkey, recover access, and close the account right on that portal. The system is responsible for managing the local identity along with these authentication paths.

The word "local" must be understood relative to a **system boundary or administrative domain**. An account can be local to an identity provider, while an application using that provider views it through identity federation. Therefore, before classifying, you must clarify which system is under consideration.

Nor does a local identity necessarily reside on a single machine. An account store can be deployed across multiple servers or infrastructure regions while still belonging to the same administrative domain. Conversely, an application running on an organization's machine can still use externally authenticated identities.

In an operating system context, the term is often used for accounts managed by that machine, distinguished from accounts belonging to a shared identity domain. This lesson focuses on the IAM model in applications and services, where principles regarding identifiers, credentials, permissions, and lifecycle apply similarly.

After this lesson, you can identify local identities, model related components, separate authentication and authorization responsibilities, and assess risks when operating or migrating local accounts.

## 2. Distinguishing identity, account, and sign-in method

### 2.1. Identity is not identical to username

An identity represents a subject within the system's scope. An account is the record the system uses to manage that subject. A username is information that helps locate an account during sign-in.

An account should have a **stable internal identifier** to bind data and permissions. A username, email, or display name can change without turning the user into a new subject.

For example:

| Component | Illustrative value | Role |
|---|---|---|
| Internal identifier | `usr_781a` | Stable reference to the account |
| Account domain | `partner-portal` | Defines management scope and uniqueness |
| Username | `linh.nguyen` | Used to locate the account during sign-in |
| Contact email | `linh@example.test` | Communication, verification, or recovery per policy |
| Display name | `Nguyễn Linh` | Displayed in the UI |

The values in the table are examples. Permissions should not be inferred simply from a familiar-looking username or email.

### 2.2. Credentials are the means of authentication

A **credential** is the means used to prove the ability to use an identity. For local accounts, the system may manage password verifiers, passkey public keys, MFA factors, or other supported mechanisms.

One account can have multiple authentication methods. Deleting a lost passkey does not require deleting the account; changing a password should not create a new user identifier either.

Local identity is not synonymous with "username and password only." The system can still enforce MFA, public-key authentication, session controls, and step-up authentication requirements for sensitive operations.

### 2.3. A local user record is not enough to conclude local authentication

An application using SSO typically still stores a user record to attach orders, preferences, or business permissions. In that case, having a record in the application's database does not mean the application directly manages the user's login method.

For example, the application receives an OIDC sign-in result from an identity provider and maps the external subject to `usr_781a`. The application has a local account record, yet that sign-in relies on federated authentication.

If the same account also permits signing in with an application-managed password, it has an additional local authentication path. Each access path must be managed individually rather than setting one blanket flag and assuming the account is purely local or purely federated.

### 2.4. Successful authentication does not mean having permission

Authentication answers who the accessing subject is within the system's trust scope. Authorization decides which actions that subject may perform on which resources.

A local account with a valid password can still be suspended, have incomplete registration, or lack permission to view the requested document. APIs must check status and permissions per design, even while a login session exists.

## 3. Components a system must manage

A local identity design typically covers the following responsibilities:

| Component | Primary responsibility |
|---|---|
| Account store | Store identifiers, status, profile information, and management scope |
| Verifier | Validate evidence according to registered methods |
| Authentication method management | Register, modify, disable, and recover credentials |
| Session management | Create, renew, expire, terminate, and revoke sessions per policy |
| Permission management | Attach roles, groups, or attributes permitted for authorization |
| Access checks | Enforce policy on each action and resource |
| Lifecycle management | Create, activate, suspend, close, and handle accounts no longer needed |
| Auditing | Record sign-ins, credential changes, permission changes, and critical activities |

These responsibilities can be fulfilled by proven libraries or services. Owning local identities does not require the development team to design cryptographic algorithms or write every authentication mechanism from scratch.

### Conceptual local sign-in flow

```mermaid
sequenceDiagram
    actor User as User
    participant App as Application
    participant Auth as Local Auth Service
    participant Store as Account & Credential Store
    participant Session as Session Management
    participant API as Business API
    User->>App: Start sign-in
    App->>Auth: Execute supported authentication method
    Auth->>Store: Look up account and verify evidence
    Store-->>Auth: Verification result and relevant status
    Auth->>Auth: Apply policy, MFA, and attempt limits as needed
    Auth->>Session: Create session when conditions are met
    Session-->>App: Session establishment result
    App-->>User: Complete sign-in
    App->>API: Request with session context
    API->>API: Check permissions on action and resource
    API-->>App: Allow or deny
```

The diagram does not detail a specific protocol. Password authentication and passkey authentication exchange evidence differently. The common thread is that the system manages the local authentication path and only creates a session after required conditions are satisfied.

## 4. Data model for local identity

### 4.1. Separate entities with different lifecycles

Combining identity, password, permissions, and sessions into one unwieldy record makes changing one component prone to causing errors in another. They can be modeled as separate data groups:

| Entity | Key data | Principle |
|---|---|---|
| Account | Internal identifier, domain, subject type, status | Stable identifier, never reused for another subject |
| Username | Display value, lookup value, uniqueness scope | Clear matching rules enforced consistently |
| Authentication method | Method type, verification data or reference, status | Can change without changing identity |
| Roles or authorization bindings | Account, role, resource or scope, expiration | Never accept authorization values directly from user self-asserted data |
| Session | Account, authentication timestamp, lifetime, status | Can expire and be revoked per design capability |
| External identity link | Domain or issuer, external identifier, target account | Create link only after verifying ownership relationship |
| Audit event | Acting subject, affected object, action, outcome, timestamp | Must not contain credentials usable for sign-in |

This is a model of responsibilities, not a requirement that every row map to a separate database table. Storage layout depends on architecture, yet relationships and boundaries must remain clear.

### 4.2. Example account record

```json
{
  "subject_id": "usr_781a",
  "realm_id": "partner-portal",
  "subject_type": "human",
  "login_name": "linh.nguyen",
  "display_name": "Nguyễn Linh",
  "status": "active"
}
```

This example represents only the account. Password verification data, authentication method keys, recovery tokens, and sessions must be managed per their own purposes with appropriate access controls. That data should not be returned in a user profile API.

### 4.3. Uniqueness requires scope

Two different organizations may both have a username `admin`. The system must determine whether they belong to two independent domains or one shared namespace.

If usernames are unique only within each domain, lookups must include both domain and username. The domain used for authentication must be established or checked from trusted context; do not allow an arbitrary parameter to switch a user into an account in another domain.

Rules on uppercase, lowercase, Unicode, and whitespace must be clearly defined for usernames, then applied consistently across registration, renaming, and sign-in. Unique constraints at the data layer prevent duplicates during concurrent requests.

Do not mechanically apply username rules to emails. Email address handling must be designed separately; do not arbitrarily strip dots, plus-addressing suffixes, or alter addresses based on assumptions about a specific mail provider.

### 4.4. Do not tie business data to mutable names

Orders, documents, and activity history should reference the account's internal identifier. When a username or email changes, relationships with data remain intact.

If a username is reassigned after an old account closes, the new account must receive a new identifier. It must not automatically inherit permissions and data from the old account merely because the name or email matches. Retaining historical data and deleting personal data must be handled by dedicated policies, not solved by reusing identities.

## 5. Local account lifecycle

### 5.1. Account creation

Accounts can be created through self-registration, invitation, or administrative action. Each path must define who is permitted to create accounts, activation conditions, and initial permissions.

A user self-declaring "I am an administrator" or sending `role=admin` is not grounds for granting permissions. Attributes affecting permissions must be established through a trusted source or process.

If registering with email, email verification proves ability to control the mailbox at the time of verification within the scope of that mechanism. It does not automatically prove an employment relationship, title, or ownership of an old account with the same email.

### 5.2. Lifecycle states

A system might choose a state model such as:

| Illustrative status | Meaning | Access behavior to define |
|---|---|---|
| `pending` | Account does not yet meet activation conditions | Allow only steps to complete registration if policy supports it |
| `active` | Account is eligible for use | Still must authenticate and check permissions on every request |
| `suspended` | Temporarily halted due to incident or administrative decision | Block access per policy; restore only via appropriate process |
| `closed` | Account has reached end of usage lifecycle | Disallow sign-in; handle data and trails per policy |

State names are defined by the system itself. What matters is defining behavior and state-transition permissions, including effects on credentials, sessions, and issued tokens.

Login attempt limits or temporary lockouts after repeated failures are an anti-abuse mechanism, not necessarily the same state as an account suspension decision. Separating the two concepts avoids inadvertently restoring a user after an administrative suspension simply because a temporary lockout timer expired.

### 5.3. Changing roles and contact details

Changing profile details should not automatically elevate privileges, unless it is an attribute designed for authorization with a trusted management source.

Changing the recovery email is a sensitive change. The system must verify permission to perform it, verify the new information per policy, and log the event. If an attacker hijacks a session and immediately changes the recovery email without additional controls, they can maintain control over the account.

When duties change, both new permissions and old permissions must be reviewed. Only adding roles without removing unneeded roles creates privilege accumulation.

### 5.4. Suspending or closing an account

Simply updating `status` in the account store does not necessarily terminate all access paths. You must examine:

- Are new sign-ins blocked?
- Do existing sessions re-check status?
- How long are issued tokens still accepted?
- Are API keys or secondary credentials revoked?
- Is the account linked to other sign-in methods?
- How will resources and work owned by the account be transferred?

If an API verifies self-contained tokens without online status checks, issued tokens may continue being accepted until expiration or until an additional revocation mechanism takes effect. Therefore, actual revocation latency must be determined rather than assuming updating the account instantly invalidates all tokens.

## 6. Protecting local authentication paths

### 6.1. Passwords

If passwords are supported, the system must protect password verification data and the entire related processing flow.

Key principles include:

- Use a dedicated password hashing function with unique salts and appropriate cost parameters; use trusted libraries rather than designing algorithms yourself.
- Never store plaintext passwords or decryptable forms merely to compare at sign-in.
- Transmit credentials over protected channels.
- Never write passwords into logs, error trackers, or analytics data.
- Support upgrading credential storage configurations as protection requirements evolve.
- Restrict access to password verification data and related backups.

A fast general-purpose hash function does not become a safe password storage mechanism merely because its output looks random. Human-chosen passwords are often guessable; the cost of testing each guess is a vital part of the protective design.

### 6.2. Passkeys and MFA

Local accounts can use passkeys or public-key-based methods. The system stores the public key information needed for verification; the private key is managed by the user's authenticator according to the corresponding mechanism.

MFA can be enforced by policy per account or for sensitive operations. However, factor enrollment, factor replacement, and recovery when a device is lost must all be managed. A weak recovery workflow can undermine the protection of a strong sign-in method.

Assurance level should not be inferred solely from a method label. The actual outcome also depends on configuration, how evidence is verified, and which fallback paths the account is allowed to use.

### 6.3. Defending against guessing and login abuse

The system must control login attempts and monitor anomalous behavior. Rate limits can combine account, origin, and context signals, rather than relying solely on a single IP address.

Indefinitely locking an account after a simple count of failures can be abused to deny legitimate users access. Password-guessing defenses must be balanced with recovery and user support capabilities.

Login or recovery messages should limit disclosing whether an account exists. This design must apply consistently across all related flows; fixing one message while letting other responses leak status does not fully solve the issue.

### 6.4. Account recovery

Recovery is a path to regain ability to use an identity, so it must be treated as part of the authentication system.

For recovery-link mechanisms, evidence must be unpredictable, time-limited, clearly scoped by purpose, and limited in usage. Consuming evidence must prevent reuse, including under concurrent requests. Never put intact recovery tokens in logs or distribute them through non-recovery channels.

Password reset, MFA reset, and changing recovery details are distinct operations. Completing one operation should not be treated as grounds to automatically disable all remaining controls.

After credential changes or account recovery, related sessions and factors must be handled according to risk. If account compromise is suspected, merely changing the password while letting an attacker's session continue operating may not be enough.

### 6.5. Administration and user support

Support staff may need to suspend accounts or assist with recovery, yet must not view current passwords. Sensitive support permissions must be separated, restricted, and logged.

For example, permission to view profiles does not inherently include permission to reset MFA; permission to reset credentials does not inherently include permission to grant administrative roles. A compromised support account can become a path to compromise many accounts if these permissions are bundled too broadly.

## 7. Sessions and authorization for local identity

### 7.1. Sessions have their own lifecycle

After authentication, the application usually establishes a session or uses tokens to associate subsequent requests with the account. A session is not the identity itself and does not necessarily remain valid until the account is deleted.

Inactivity timeout, absolute lifetime, re-authentication conditions, and sign-out behavior must be defined. For cookie-based sessions, cookie protections and request-forgery defenses appropriate to the architecture must be configured. Replacing or rotating session identifiers at sensitive moments also helps reduce risks of out-of-context session use.

Signing out of one session, signing out of all devices, and closing an account are three distinct actions. Both the UI and backend processing must reflect the exact scope of each action.

### 7.2. Permissions must be checked on the enforcement side

Hiding an admin button in the UI does not replace permission checks at the API. Callers can still send requests directly to an endpoint if it is unprotected.

For example, document-viewing permission may simultaneously require:

```text
Account is permitted to operate
AND authentication or session context satisfies policy
AND holds read permission for this resource type
AND has a valid relationship with the requested document or tenant
```

This is an illustrative logical expression, not implementation code. A generic role like `member` is not enough to conclude the user can view every document. The API must check the specific resource and handle denial cases.

### 7.3. Profile attributes are not implicitly authorization attributes

RBAC organizes permissions by role; ABAC can examine attributes and context. For local identity, the system must distinguish attributes users can self-edit from attributes used for authorization decisions.

If a user can self-edit `department` to `finance` and policy grants financial permissions based on that field, permissions have been placed under the control of the very person meant to be restricted. Authorization attributes need trusted management sources and change processes.

## 8. Comprehensive example: partner document portal

Suppose a company provides a document portal for partners without a shared SSO relationship. The portal creates local identities via invitation and has roles `viewer`, `editor`, and `partner-admin`.

### 8.1. Account creation and activation

An authorized administrator invites a person into partner organization A. The invitation is bound to a defined scope and expiration. The recipient completes verification steps and sets up a supported authentication method.

The system creates an internal identifier, attaches membership to partner A, and grants initial permissions per workflow. It does not take a role self-submitted by the recipient as the final decision.

If the account already exists, the system must verify that the recipient controls that exact account before attaching additional relationships. A matching email in the request is not enough to bypass that process.

### 8.2. Accessing documents

A user signs in successfully and requests to read a document belonging to partner B. The API must check the relationship to the document, not merely check that the account holds the `viewer` role.

If the user belongs to partner A and has no permitted relationship with B, the request is denied. This is resource-scoped authorization; using local identity by itself does not guarantee isolation between partners.

### 8.3. Changing roles or leaving a partner

When a person switches from editor to viewer, edit permissions must be removed, including handling permissions stored in sessions or tokens. When that person leaves partner A, membership is revoked according to workflow.

If an account can belong to multiple organizations, removing the relationship with A does not necessarily close the entire account. The model must separate account lifecycle from individual membership lifecycles. Conversely, closing an account globally must be checked across all relevant scopes.

### 8.4. Audit trail

A permission-change event should answer who performed it, which account was affected, which scope changed, and what the outcome was.

```json
{
  "event": "membership.role_changed",
  "actor_subject_id": "usr_admin_24",
  "target_subject_id": "usr_781a",
  "organization_id": "partner-a",
  "previous_role": "editor",
  "new_role": "viewer",
  "result": "success",
  "request_id": "req_6d92"
}
```

Field names are defined by the system itself. Actor and scope data must come from verified context, not merely copying a client-declared value. Logs should not contain passwords, session tokens, or usable recovery codes.

## 9. When is the local model appropriate and what are the trade-offs?

Local identity can be appropriate when a product directly manages its relationship with users, lacks a suitable external identity domain, or needs to support a user group independent of internal HR systems.

In return, the operating team assumes full responsibility for credential protection, MFA, recovery, anti-abuse, account lifecycle, sessions, and incident support. This is an ongoing operational responsibility after the login feature is built.

| Aspect | Local authentication at the application | Federated authentication with an identity provider |
|---|---|---|
| Party managing sign-in methods | The local system under consideration | Identity provider under a trust relationship |
| Source of account creation and changes | Local workflow or designed provisioning integration | Can have external source, with mapping at the application |
| Cross-application experience | May require separate accounts and sessions | Can support SSO per configuration |
| Access revocation | Must handle accounts, credentials, and sessions within local scope | Must still handle external identity, mapping, and application sessions per design |
| Business permissions | Application is responsible for enforcement | Application remains responsible for enforcement |
| Operational dependencies | Account store, verifier, recovery, and local components | Adds trust relationship and identity provider availability |

Independence from an SSO provider does not mean the system has zero dependencies. Databases, mail services, MFA factors, and session infrastructure can still impact sign-in or recovery availability.

When multiple applications serve the same user base, maintaining separate accounts everywhere easily creates inconsistent policies and makes complete revocation difficult. That is when shared IAM capabilities or identity federation should be considered based on real needs.

## 10. Migrating from local accounts to federated sign-in

Migration must preserve the correct relationships between users, data, and permissions. It should not be treated merely as replacing a login form with an SSO button.

A conceptual sequence includes:

1. Inventory accounts, credentials, sessions, permissions, and local sign-in paths.
2. Determine which domains or identity providers will be accepted.
3. Design mappings from external identities to stable internal accounts.
4. Verify ownership relationships before linking or merging accounts.
5. Verify permissions, resources, and sessions after linking.
6. Decide which local sign-in paths are closed and which remain as exceptions.
7. Monitor unmigrated accounts and verify revocation on both sides.

With OIDC, issuer and subject identifier are critical data in mapping. Do not assume email is a unique key or that `sub` is identical across all clients. Mapping must adhere to the semantics guaranteed by the identity provider in the active configuration.

If local sign-in remains enabled alongside SSO, policies covering both paths must be defined. An account disabled at the identity provider that can still sign in with a local password can create an unintended bypass path.

## 11. Local identity for workloads and emergency access

### 11.1. Local service accounts

A system can also create local service accounts for applications or automated jobs. These identities must be distinguished from human identities and have a clear owning team.

Do not let jobs use personal accounts merely because those accounts already have enough permissions. Workloads need credentials and permissions tailored to their own duties, along with appropriate change, rotation, and revocation workflows. A human using MFA to create a job's credential does not mean every time the job uses that credential, MFA was performed.

In supported environments, short-lived credential issuance or workload identity federation can be used to reduce the need to store long-lived secrets. Regardless of how credentials are issued, target APIs must still check permission scope.

### 11.2. Emergency accounts

Some systems maintain local accounts for recovery when normal access paths are unavailable. These accounts require a clear purpose, restricted scope, credential protection, usage alerts, and periodic review processes.

Emergency accounts should not be used as daily working accounts or shared without control. Actions using them must be traceable; after an incident, credentials must be reviewed and handled according to defined procedures.

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Having a users table means local authentication." | The table may only store profiles and permissions for externally authenticated identities. |
| "Local identity only works on a single machine." | Locality refers to management scope; physical deployment can be distributed. |
| "Local identity requires using passwords." | Passkeys, MFA, or other suitable methods can be supported. |
| "A verified email proves all user attributes." | It only provides evidence of address control within the verification mechanism's scope. |
| "Successful sign-in grants access to all resources." | Permissions and relationships to specific resources must be checked. |
| "Changing email means getting a new identity." | Internal identifiers can stay the same; changes must be controlled. |
| "Locking an account immediately invalidates all tokens." | Behavior depends on status checks, lifetimes, and revocation mechanisms. |
| "Switching to SSO eliminates managing local records." | Mappings, sessions, permissions, and business data still have lifecycles to manage. |
| "Service accounts have no human signing in so they are low risk." | Their credentials and permissions can still be abused, sometimes at large scale. |

## 13. Scenario self-check

**Scenario 1:** An application uses an external identity provider yet still has an accounts table in its database. Can you conclude users are signing in locally?

No. You must check which party verifies evidence and manages sign-in methods. The local record may simply represent external subjects to attach data and permissions.

**Scenario 2:** An old account closes, and later someone else registers with the same email address. Should the new person receive the old account's documents?

Never automatically based on matching email. The new account needs its own identifier; any data transfer or account linking must follow a verified, authorized workflow.

**Scenario 3:** A user edits their profile from sales to finance and immediately gains permission to read financial reports. Where is the flaw?

The system is using a self-asserted attribute as an authoritative source to grant permissions. Self-editable profile data must be separated from attributes and relationships used for access decisions.

**Scenario 4:** An administrator suspends an account, yet an already issued access token can still call the API. What does this show?

Revocation has not been designed or enforced to take immediate effect on that access path. You need to examine token lifetimes, how the API verifies tokens, and additional blocking capabilities. Simply updating account status does not prove all access has been blocked.

**Scenario 5:** After migrating to SSO, the application keeps password sign-in open for everyone for troubleshooting convenience. What needs to be clarified?

You must define the purpose, eligible subjects, authentication policy, lifecycle, and revocation approach for the remaining local path. Otherwise, someone blocked in SSO might still use this path unexpectedly.

## 14. Key takeaways

- Local identity is understood within a specific administrative boundary; the system under consideration must be clearly stated.
- Internal identifiers, usernames, credentials, sessions, and permissions are components with distinct roles and lifecycles.
- A local account record does not by itself prove that authentication methods are also managed locally.
- Owning local sign-in paths means operating credential protection, MFA, recovery, anti-abuse, and auditing.
- Valid authentication must still be paired with authorization on actions, resources, and organizational scope.
- Status or credential changes must account for remaining sessions, tokens, and access methods.
- When linking or migrating identities, preserve relationships with data using stable identifiers and verified mappings.
