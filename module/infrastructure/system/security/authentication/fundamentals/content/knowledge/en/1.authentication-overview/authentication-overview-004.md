# Identity and Account

In authentication systems, the two terms *identity* and *account* often appear together, yet they answer two different questions:

- **Identity:** Who is the subject that the system is referring to or trying to recognize, within a specific scope and according to a defined set of information?
- **Account:** Through which record does the system manage that subject's access permissions, operational status, and resources?

Distinguishing these two concepts is foundational for designing login with passwords, MFA, passkeys, certificates, federation, sessions, tokens, and account recovery. A successful login only makes sense when authentication evidence is bound to the **right account**, within the **right trust scope**, and that account is still permitted to operate.

## 1. Core Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Subject** | The person, service, or device about which the system makes security decisions. | An employee; an automated sync job. |
| **Digital identity** | How a domain represents a subject using identifiers and attributes (claims). Does not automatically prove legal identity. | Subject `sub=8f42` issued by an identity provider. |
| **Identifier** | A value used to distinguish an entity within a defined scope. | `account_id`, `(issuer, subject)` pair. |
| **Account** | An internal record holding status, settings, identity links, and the basis for applying access permissions. | Account `a-123` in tenant `t-01`, status `active`. |
| **Credential** | Data or evidence used in proving control over an authenticator. | Password; secret key in a device; certificate bound to a key. |
| **Authenticator** | A secret, device, or mechanism controlled by a user to prove an identity claim. | Passkey, TOTP app, security key. |
| **Principal** | The security identity an application uses when evaluating permissions for an action. | `principal.account_id=a-123` in the context of an API request. |
| **Session** | State maintained after authentication, bound to a principal with time/scope limits. | Web session with a secure cookie, bound to account `a-123`. |

**An account is not a password.** One account can have multiple authenticators, migrate from passwords to passkeys, or sign in through multiple identity providers while retaining the same `account_id`. Conversely, knowing an account's email address does not mean someone is authenticated.

**A digital identity is not identical to a real-world human.** Verifying access to a mailbox only proves a party controlled that mailbox at verification time; it does not automatically verify legal name, employment status, or corporate account ownership. Real-world identity verification (*identity proofing*) requires separate processes and assurance levels depending on business needs.

## 2. Relationships Among Humans, Identity, and Account

There is no universal "one person = one identity = one account" rule. Relationships vary by application domain.

| Situation | Appropriate Understanding |
| --- | --- |
| An employee uses both an HR system and a learning system | The same person may have **two internal accounts**, one per service. |
| A person logs into one app using a corporate account or a passkey | **One internal account** may link to multiple authentication methods or external identities under clear policies. |
| Two people share a username and password | The system struggles to trace who performed an action. Shared accounts should be avoided; if unavoidable, separate accountability mechanisms are needed. |
| A background job calls an API | A **service account / workload identity** represents software and does not necessarily have an email, human name, or interactive login flow. |
| A person has accounts in two organizations on the same platform | Two accounts can belong to **two different tenants** with separate permissions and statuses, even when signing in via the same IdP. |

It is essential to define the *uniqueness scope* of each identifier type: system-wide, per-tenant, per-application, or per-identity-provider. In multi-tenant systems, the same email or external identity may map to different accounts depending on the model; this policy must be explicitly designed rather than inferred from email strings.

### End-to-End Example

Suppose Lan has account `account_id=9c81` in Company A's learning app. Lan logs in via an enterprise identity provider with `issuer=https://login.example.org/tenant-a` and `sub=user-457`. Her initial work email was `lan@old.example` and later changed to `lan@new.example`.

- `account_id=9c81` is the stable internal key used to reference learning data and authorization policies.
- The pair `(issuer, sub)` identifies Lan **within the IdP's domain**, after the app verifies the authentication message.
- Email is a contact attribute or login alias that can change. Email should not be used as the primary key for learning data.
- If Lan's account is disabled, a valid identity token from the IdP must not automatically re-enable access to the app.

This example shows the system needs both **external authentication** and **internal account and permission management**.

## 3. From Identity Claims to a Trusted Principal

A form with an `email` field, an `X-User-Id` HTTP header sent by a client, or a self-declared ID in JSON is only a **claim**, insufficient to establish a principal. The system must authenticate the source of the information, verify linking relationships, and check account status.

```mermaid
flowchart TD
    A["Subject requests login"] --> B["Evidence from authenticator or IdP"]
    B --> C{"Authentication and evidence source check succeeded?"}
    C -- "No" --> X["Deny"]
    C -- "Yes" --> D["Obtain verified identity in the right domain"]
    D --> E{"Valid link to an account exists?"}
    E -- "Not yet" --> O["Register / link via verified workflow"]
    E -- "Yes" --> F{"Is account still permitted to operate?"}
    F -- "No" --> X
    F -- "Yes" --> G["Establish principal and bounded session"]
    G --> H["Check permissions per resource / action"]
```

This flow has critical trust boundaries:

1. **Client → authentication system:** Data from browsers or client apps is untrusted. Authentication evidence must be verified and protected against tampering, phishing, or replay according to the mechanism used.
2. **IdP → identity-consuming application (relying party):** The application only trusts tokens or responses from a configured IdP after full verification. With OpenID Connect, appropriate conditions such as signature, `iss`, `aud`, expiration, and `nonce` (in flows using nonce) must be verified.
3. **External identity → internal account:** Map only through validly created links; never auto-merge two accounts merely because emails match.
4. **Account → resource:** Successful authentication does not mean permission to view or edit all data. Authorization must check roles, tenant scope, objects, and policies on every operation.

Thus, "valid token" is not enough to answer "which account may this person use and what may they do." The token must also be meant for the right service and purpose, and must not replace account status or access control checks.

## 4. Designing Identifier Types

A system may need at least three distinct identifier layers.

### 4.1. Internal Account Key

`account_id` should be system-generated, unique within the chosen scope, stable, and devoid of personal meaning. UUID is a common choice. All business data, audit logs, and internal references should use this key or an equivalent internal key.

In multi-tenant apps, enforce `tenant_id` on every lookup and authorization check, even if account IDs are globally unique. An unpredictable ID does not replace access control.

### 4.2. IdP-Provided Identifiers

In OpenID Connect, `sub` identifies a subject within the scope of `iss`; therefore, **the `(iss, sub)` pair** is the proper identity reference key. Never take a standalone `sub` and assume it is unique across IdPs. Some IdPs may issue different `sub` values for the same user across different apps; do not assume equivalence.

When reading claims, rely on verified tokens from a trusted IdP. Never allow clients to pass arbitrary `iss` or `sub` parameters to create a session for the corresponding account.

### 4.3. Usernames and Contact Information

Email, phone numbers, and display names serve search, contact, or convenient login, yet they can be changed, revoked, reassigned, or mistyped. With emails, there are also differences in casing rules, Unicode, and provider-specific normalization. Define explicit handling and uniqueness policies, avoiding arbitrary transformations across all addresses.

Practical principles:

- Separate **`login_identifier`**, **`contact_address`**, and **`account_id`** directly in the data model.
- Record verification status and timestamp for contact addresses if workflows rely on them; past verification does not guarantee permanent ownership.
- Do not use email or phone numbers as foreign keys for business data, and never automatically transfer privileges when an address is reused by someone else.
- Declare uniqueness constraints in the database at the **correct tenant/provider scope**; handle conflicts inside transactions rather than only pre-checking at the application layer.
- Do not grant access rights to a subject solely based on display name, email domain, or client-asserted attributes.

## 5. Reference Data Model

The minimal design below separates internal accounts from external identity links. This is a conceptual example in PostgreSQL syntax, not a complete production schema.

```sql
CREATE TABLE accounts (
    tenant_id    UUID NOT NULL,
    account_id   UUID NOT NULL,
    status       TEXT NOT NULL
                 CHECK (status IN ('pending', 'active', 'suspended', 'closed')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE identity_links (
    tenant_id    UUID NOT NULL,
    issuer       TEXT NOT NULL,
    subject      TEXT NOT NULL,
    account_id   UUID NOT NULL,
    linked_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, issuer, subject),
    FOREIGN KEY (tenant_id, account_id)
        REFERENCES accounts (tenant_id, account_id)
);
```

In this example, a subject from an IdP maps to only **one account in a tenant**, while one account can hold multiple identity links. If a product requires different rules, modify constraints deliberately and assess risks of collisions or account takeover. Authenticaton methods, personal profiles, permissions, and authentication history should be managed separately as needed.

Pseudocode for the IdP identification step:

```text
login(tenantId, idToken):
    claims = verifyIdTokenFromTrustedIssuer(idToken)
    # Check signature/issuer/audience/expiration/nonce per OIDC flow.

    link = findIdentityLink(tenantId, claims.iss, claims.sub)
    if link is absent:
        return requireExplicitOnboardingOrAccountLinking()

    account = loadAccount(tenantId, link.accountId)
    if account.status != "active":
        return denyAccess()

    return issueBoundedSession(account.tenantId, account.accountId)
```

`requireExplicitOnboardingOrAccountLinking()` must not silently search for an account by `email` and attach the identity. Linking an additional login method requires a workflow proving the requester controls the target account—such as an active login session plus re-authentication for high-risk actions—and proving control of the new identity. Linking operations must resist request forgery, be logged, and execute atomically when concurrent requests occur.

## 6. Account and Identity-Link Lifecycle

An account has its own lifecycle separate from credentials, external identities, and login sessions.

| Stage | Questions to Answer | Related Measures |
| --- | --- | --- |
| **Provision / account creation** | Who may create it, in which tenant, and what establishes ownership? | Verify invitations, provisioning sources, registration policies, and anti-abuse controls. |
| **Pending / awaiting activation** | Has contact information been verified? Is additional identity proofing needed? | Do not grant sensitive privileges before required steps complete. |
| **Active** | Which account maps from login evidence? Which permissions are in effect? | Verify link, status, permissions; monitor anomalous logins. |
| **Suspended** | How are new logins and existing sessions handled? | Block new session issuance; invalidate or revoke sessions/tokens per risk level and system capability. |
| **Recovery** | Is the requester genuinely authorized to regain the account? | Independent verification matching risk; notify of changes; avoid relying solely on lost or reassignable factors. |
| **Closed and archived** | How are data, audit logs, IdP links, sessions, and keys handled? | Revoke access, remove links appropriately, apply data retention/deletion policies. |

Changing an email, changing a password, or adding a passkey normally **does not** create a new account. Removing an IdP link also does not automatically delete learning data or close the account. Conversely, when an employee leaves, the application must have appropriate mechanisms to terminate access; you cannot assume the IdP will immediately revoke every session or token already issued to the application.

For service accounts, the lifecycle usually includes an accountable owner, least privilege, credential rotation/revocation, monitoring, and deprovisioning when the job is retired. Do not use an employee's personal account as a long-lived identity for automated processes.

## 7. Common Security Mistakes

| Mistake | Risk | Safer Design |
| --- | --- | --- |
| Auto-linking accounts when emails from two IdPs match | An attacker controlling a recycled email or a weak IdP can take over the old account. | Map by verified `(issuer, subject)`; link new identities via verified procedures and explicit approval. |
| Using `email` as primary key and foreign key | Email changes break references and increase cross-user data mix-ups. | Use a stable account key; separate email into an attribute with history or verification state. |
| Using `sub` without binding `iss` | Identifier collisions across providers map to the wrong account. | Validate allowed issuers and look up by issuer-subject pair within the proper tenant. |
| Trusting `user_id` or roles sent by the client | Identity spoofing or privilege escalation (IDOR). | Build the principal from authentication evidence; enforce server-side per-object permissions. |
| Relying only on IdP authentication, ignoring local account status | Locked users can still access internal resources. | Check account status when creating sessions and performing sensitive actions; have a session revocation strategy. |
| Relying solely on email/SMS codes to recover privileged accounts | Compromised mailbox or recycled phone number leads to takeover. | Use risk-appropriate recovery flows, additional verification, and notifications for sensitive changes. |
| Returning detailed "email exists" messages on public endpoints | Exposes account lists, aiding enumeration and login attacks. | Rate-limit, monitor, and craft responses to limit account enumeration while still assisting users. |
| Omitting tenant checks when reading accounts or data | Exposing or modifying another organization's data even when validly logged in. | Bind tenant throughout the principal, data queries, and authorization checks. |

These measures must be combined with appropriate authentication controls: phishing resistance (preferring phishing-resistant methods when high assurance is required), password-guessing limits, replay prevention, cookie/token protection, and anomalous login detection. An accurate identity/account model ensures these controls apply to **the right subject and the right account**.

## 8. Scenario Analysis Exercise

**Context:** Minh has account `A1` in an internal app with work email `minh@company.example`. After Minh leaves the company, that email address is reassigned to another employee. The app has a "sign in with new provider" feature and automatically links accounts if the email in the token matches the email stored on the account.

1. **Where is the vulnerability?** The app uses a reassignable email attribute to decide account ownership. Email is insufficient proof that the new subject is authorized to take over `A1`'s data.
2. **What could happen?** The recipient of the new email gets linked into `A1` and can view data, history, or permissions Minh previously held. This is an *account takeover* vulnerability caused by insecure identity linking.
3. **How to fix it?** When authenticating via an IdP, verify issuer and subject, look up existing links, and check account status. Unlinked identities must go through explicit onboarding or verified linking; never auto-merge by email.
4. **What should the offboarding process do?** Disable the account / revoke access per policy, handle existing active sessions, retain data per regulations, and avoid assuming permanent email uniqueness.

**Self-design exercise:** A learning platform has two tenants `T1` and `T2`. One person has the same identity from IdP `I`, yet was provisioned account `A1` in `T1` and `A2` in `T2`. Determine the lookup key for identity links, which data must be scoped to a tenant, and how to prevent `A1`'s session from reading `A2`'s data. With the SQL model above, one solution is using `(tenant_id, issuer, subject)` to locate the link; all business queries must check `(tenant_id, account_id)` and resource permission policies.

## 9. Checklist When Designing a Login Feature

- [ ] Clearly define subject, account, principal, and uniqueness scope of each identifier.
- [ ] Have a stable account key independent of email, phone number, and display name.
- [ ] External authentication evidence is fully verified before mapping identity.
- [ ] Linking or unlinking an identity requires evidence of account control commensurate with risk.
- [ ] Create sessions using the internal account after checking status and tenant; authorization still happens at the point of resource use.
- [ ] Handle locked accounts, offboarding, lost authenticators, email changes, and already-issued sessions.
- [ ] Log key events such as login, identity linking, factor changes, recovery, and permission revocation; avoid logging secrets/tokens.
- [ ] Test cases for recycled email, colliding subjects across two issuers, same identity across two tenants, and concurrent linking requests.

## 10. Knowledge Check

1. **A user just changed their email address. Does `account_id` need to change?** Usually no. Email is a mutable attribute; account ID is a stable internal identifier.
2. **An IdP returns `email_verified=true`. Can the app automatically merge with an account sharing that email?** No. That claim does not prove control over the internal account; a verified linking mechanism is needed.
3. **Why not look up OIDC identities by `sub` alone?** Because `sub` is scoped per issuer; only the `(iss, sub)` pair identifies the identity within federation.
4. **Does successful authentication mean permission to access resources?** No. The account must be active and each action must pass permission checks appropriate for the tenant and resource.
5. **Must a service account be tied to an employee?** Not necessarily. It needs an accountable owner and governance policy, but the principal can be a workload or service.

**Key takeaway:** Identity lets the system identify a subject within a trust domain; an account is the internal entity the application uses to manage state, links, and access permissions. Proper linking keys, clear tenant boundaries, and consistent lifecycle management are prerequisites for every authentication mechanism above them to operate safely.
