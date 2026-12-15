# Account, Principal, and Subject

In an Identity and Access Management (IAM) system, the question "who is accessing?" often has multiple layers of answers. An employee has a record in the HR system, has an account in the application, signs in through an identity provider, and sends requests using an authenticated session. When a request arrives at an API, the system may check permissions of the user, of the application calling on the user's behalf, or both.

The three terms **account**, **principal**, and **subject** help describe these layers. They are closely related, yet are not three interchangeable names across all contexts. Understanding them clearly is foundational for designing authentication, session management, RBAC, ABAC, SSO, and permission lifecycles under the least privilege principle.

## 1. Three core concepts

### 1.1. Account: a record managed by the system

An **account** is a record that a system creates and manages to represent a person, an application, a service, or another entity within that system's scope.

An account typically has:

- An internal identifier.
- An account type: user, service, privileged account, or other type.
- A status: pending activation, active, locked, disabled, or deleted.
- Profile information and links to external identities.
- Relationships with organizations, groups, roles, and granted permissions.
- Policies or references to authentication methods, if the account can sign in.

For example, the invoicing application has an internal account `acct-2048` for Lan. This record holds active status, business unit, and a link to Lan's account in the SSO system.

An account does not necessarily store a password. An application using SSO might only store an internal account ID alongside a link to the identity provider. An account may also exist before a user's first login or continue existing for audit trail purposes after access permissions have been revoked.

> In this lesson, "account" primarily means a user or service account within a management domain. Some platforms use the same word to refer to a resource container, organization, or billing scope. When reading product documentation, determine its specific meaning before applying the model.

### 1.2. Principal: the identity used in security processing

A **principal** is an identity recognized and used by the security system when handling authentication, authorization, or recording actions.

In an authenticated request, the principal is typically the identity the system has established after verifying authentication evidence. A principal can represent:

- A user.
- An application or service.
- A workload such as a process, pod, or scheduled job.
- An identity delegated to perform actions within a certain scope.

Examples:

```text
Principal: user:acct-2048
Principal: service:invoice-exporter
```

The prefixes `user:` and `service:` here are merely illustrative conventions to avoid confusing identity types; they are not mandatory IAM syntax.

Do not assume a principal is always an object that appears only after login. During policy configuration, a system may refer to a pre-declared identity as a principal even when no request is running. Some frameworks also use a default principal for anonymous access. Therefore, **having a principal in a data structure is insufficient to conclude a request is authenticated**; status and how the identity was established must be checked.

### 1.3. Subject: the entity the security context refers to

A **subject** is the entity that the security model treats as performing or requesting an action. In common authorization models:

```text
Subject + Action + Resource + Context → Permit or Deny
```

Example:

- Subject: Lan's account.
- Action: read invoice.
- Resource: invoice `inv-9001`.
- Context: current organization, session state, and authentication level.

The principal usually supplies the established identity used to construct the request's subject. A subject can include more information than a single identity ID: entity type, tenant, attributes, groups, and delegation relationships.

However, **the exact meaning of subject depends on the model or API**:

- In an authorization model, the subject is the party being evaluated.
- In a token, the `sub` field specifies the subject the token refers to per that token type's rules.
- In Java JAAS, a `Subject` can contain a set of `Principal` objects along with credentials; principal and subject are not identical objects.

Consequently, there is no universal rule that "subject always equals principal" or "subject is always the account record". Each system must clearly define the mapping between them.

### 1.4. Quick comparison table

| Concept | Main question | Example | Key point to remember |
|---|---|---|---|
| Account | Which record does the system manage? | Internal account `acct-2048` | Has a lifecycle of creation, provisioning, locking, and revocation |
| Principal | Which identity is recognized by the security mechanism? | `user:acct-2048` in an authenticated request | Must know identity type and trusted source |
| Subject | Which party is being evaluated or described? | Lan with tenant attributes in an invoice read decision | Meaning depends on model, framework, or token type |
| Credential | What evidence proves identity or calling authority? | Password, private key, access token | Evidence, not the account itself |
| Session | Which access context is maintained across requests? | Browser session after Lan logs in | Has its own lifetime and termination mechanisms |

## 2. Going from a human to an authorization decision

Consider the invoicing application of An Binh company:

1. Lan is a person in the organization.
2. The company's identity provider manages Lan's login identity.
3. The invoicing application has an internal account `acct-2048`, linked to that external identity.
4. Lan completes authentication at the identity provider.
5. The application verifies the login result, finds the right link, and establishes a session.
6. When Lan calls an API, the security layer restores the principal from the valid session context.
7. The authorization layer constructs the subject and checks permissions against the action, resource, tenant, and relevant conditions.

The following diagram illustrates a session-based flow, not a universal process for all token types:

```mermaid
flowchart TD
    A[Lan performs login] --> B[Identity provider authenticates]
    B --> C[Application verifies login result]
    C --> D[Map external identity to internal account]
    D --> E[Check account status and create session]
    E --> F[API receives request with valid session]
    F --> G[Establish principal and request subject]
    G --> H[Evaluate action, resource, and context]
    H --> I[Allow or deny]
```

There are two distinct decisions:

- **Authentication:** is the evidence sufficient to establish this identity?
- **Authorization:** is this subject permitted to perform the specific action on the specific resource under the current circumstances?

Successful authentication does not mean Lan can view all invoices. The account might still be disabled in the application, not belong to the invoice's tenant, or lack read permissions.

MFA can increase the assurance level of the authentication step or satisfy additional authentication conditions. MFA does not automatically grant the subject an administrative role.

## 3. Relationships between entities are not necessarily one-to-one

### 3.1. One person can have multiple accounts

Lan may have:

- A regular work account.
- An administrative account used for privileged tasks.
- An account in a separate testing environment.

All three relate to the same person, yet they are three accounts with different permission scopes and lifecycles. Separating accounts helps limit privilege usage in daily work and clearly records which actions used administrative rights.

For auditing, relationships from those accounts to the same HR record may be stored. That relationship must not automatically merge their permissions.

### 3.2. One account can support multiple authentication methods

Account `acct-2048` may allow signing in via SSO and a controlled fallback method. In each flow, the system must link the authentication result to the right account according to clear rules.

Do not create a new account just because a user replaces a security key, changes a password, or rotates a certificate. Credentials have their own lifecycle. Changing a credential usually does not require changing the account's stable identifier.

Conversely, multiple credentials do not equal MFA. MFA requires combining authentication factors according to an appropriate policy; two passwords remain the same factor type.

### 3.3. One account can bind to multiple external identities

An application may let the same account sign in via two different identity providers. Each external link must separately store the issuer and the subject identifier from that source.

Account linking must rely on proof of ownership and a controlled process. Do not automatically merge two accounts just because they share an email or display name. Emails can change, be reassigned, or carry different meanings across identity sources.

### 3.4. One person can have multiple memberships within the same application

In a multi-tenant application, Lan may be a viewer in tenant A and an invoice approver in tenant B.

A design could use one shared account for Lan and two memberships:

```text
acct-2048
  ├─ membership in tenant-a: invoice_viewer
  └─ membership in tenant-b: invoice_approver
```

This is a design choice, not a mandatory rule. Whether using one account or multiple accounts, authorization decisions still must identify the correct tenant and permissions within that tenant.

One cannot infer that Lan's permissions in tenant B apply to an invoice belonging to tenant A.

### 3.5. Workloads also have identities

A report export job may run without an interactive user. In that case:

- The account or identity management configuration records which service is allowed to operate.
- The request's principal is the workload identity.
- The evaluated subject is that workload, along with its attributes and limits.

Some platforms establish a workload's principal from trust relationships and identity configurations without needing a "user account" row in an application database.

This demonstrates that a principal does not have to map to a human account. IAM designs must distinguish human identities from workload identities, while managing ownership, purpose, and lifecycle for both.

## 4. Distinguishing identifiers, credentials, and permissions

A common mistake is treating every string related to login as "identity".

| Component | Function | Does it prove access rights by itself? |
|---|---|---|
| `account_id` | Points to an internal account | No |
| Username or email | Helps find an account or display information | No |
| `principal_id` | Points to an identity within a security domain | No, requires trusted context |
| Password or private key proof | Participates in proving identity per authentication mechanism | Meaningful only when verified by the proper mechanism |
| Session cookie or access token | Allows the system to restore or verify access context by design | Must be validated and still requires authorization |
| Role or permission | Describes granted permission or permission set | Must bind to the right subject, scope, and status |

Knowing ID `acct-2048` does not prove the sender is Lan. An API must not trust a client-supplied `accountId` field and establish a principal from that value.

For example, in the request:

```http
GET /api/invoices/inv-9001
X-User-Id: acct-2048
```

the `X-User-Id` header is merely sender-supplied data if the API allows clients to set it directly. A system with a trusted gateway might forward identity information via headers, yet must protect the channel, authenticate the gateway, and prevent clients from spoofing or bypassing the gateway. A header name does not create trust on its own.

Similarly, a resource ID in the URL only identifies the requested resource. It does not prove the subject has permission to access that resource.

## 5. Stable identifiers and identifier scoping

### 5.1. Identifiers must accompany a meaningful domain

The string `42` does not suffice to identify a user if two identity providers both have a subject with value `42`.

An external link key should contain at least information about the issuer and the identifier within that issuer. With OIDC, the `issuer` and `subject` pair is typically represented by the two claims `iss` and `sub`:

```text
Identity link:
  issuer: https://login.example.test
  subject: usr-7f31
  local_account_id: acct-2048
```

Do not use a bare `sub` as a unique key across all accepted issuers.

If the system supports multiple federation configurations, multiple protocol types, or identity domains with different rules, the data model may also need a key for the federation configuration. Identifier rules of the respective protocol and provider must be followed.

### 5.2. Subject in OIDC is not an email

In a valid OIDC ID token, `sub` identifies the user at the issuer within the context issued by that issuer. It is not:

- An email address.
- A username.
- A session ID.
- A role.
- A mandatory internal application account ID.

An issuer may use pairwise subjects, causing the same person to receive different `sub` values across different client groups. Therefore, do not assume applications always see the same `sub`, even when they share a login system.

Links should only be used after the application has verified the authentication result per the OIDC flow. Reading `iss` and `sub` strings from JSON is insufficient to trust that the sender holds that identity.

### 5.3. Subject in an access token depends on token type

Do not apply the meaning of `sub` in an ID token to all access tokens or all JWT systems.

In an access token, the subject can be a user or an application/workload, depending on the flow and conventions of the issuing system. Some access tokens are opaque strings that the API must look up through a supported mechanism rather than decoding locally like a JWT.

The API must clearly define:

- Which token types are accepted.
- Which issuers are trusted and which APIs tokens are issued for.
- Which claims or lookup results determine the subject and client.
- When the subject is a user versus when it is a workload.
- How scopes, permissions, and delegation relationships are interpreted.

OIDC ID tokens serve the authentication result at the client; do not use them as API access tokens merely because they contain user information.

### 5.4. Do not reuse internal identifiers for new entities

Suppose account `acct-2048` is deleted, and later Lan's email address is assigned to another employee. The new account must have a different internal identifier.

If `acct-2048` were reused, the system could mistakenly assign:

- Uncleaned permissions.
- Resource ownership.
- Links to external systems.
- Action history of the previous person.

Stable identifiers allow tracking an entity throughout its lifecycle. That identifier must not be transferred to another entity simply because of a matching email or username.

## 6. Subject, principal, and actor in delegation flows

An application calling an API on behalf of a user is the case most prone to confusion.

Suppose Lan authorizes a reporting app to read a portion of invoice data. When the reporting app calls the API, we must distinguish:

- **Represented user:** Lan.
- **Calling client or actor:** the reporting app.
- **Mapped internal account:** Lan's account in the invoicing application.
- **Delegation scope:** the subset of permissions the application is allowed to use.
- **Target resource and tenant:** the specific data being requested.

A context model might look like:

```text
Request context:
  subject_type: human
  subject_account_id: acct-2048
  client_id: reporting-app
  tenant_id: tenant-a
  delegated_permissions:
    - invoices:read
```

This is an illustrative model, not a standard OAuth claim set.

In this case, the allow decision must simultaneously consider Lan's permissions on the resource, the permissions actually delegated to the application, and current conditions. An application's scopes should not automatically expand the user's inherent permissions.

If the same application calls using its own identity to run a background task, the subject can become a workload. In that case, an assumed human user must not be artificially attached to the request.

It is also necessary to distinguish **delegation** from **governed impersonation**. A support feature to "act as user" must record both the real actor and the represented person. If logs record only the effective subject, the organization may not know who triggered the action.

Not every token or framework fully represents the actor chain. If a product needs that information for authorization or auditing, the design must provide a trusted way to store and transmit it.

## 7. Data model and request context

### 7.1. Separate relationships with different lifecycles

A simple model might include:

| Component | Illustrative data | Purpose |
|---|---|---|
| Account | ID, type, status | Manage internal entity |
| External identity link | Issuer, subject, account ID | Link authentication results to an account |
| Tenant membership | Account ID, tenant ID, status | Determine relationship with each organization |
| Role assignment | Grantee subject, role, scope, expiration | Manage permission grants |
| Session | Account ID, authentication time, expiration, status | Maintain and terminate access |
| Workload identity configuration | Service identity, owner, trust relationship | Manage workload access |

Each row in the table does not necessarily require its own SQL table. The important point is not collapsing them into one ambiguous `user` field and using that same field for every purpose.

For example:

- Changing a display name does not alter the account ID.
- Expiring membership in tenant A does not require deleting the global account.
- Revoking a role does not necessarily close all sessions.
- Disabling an account must affect access according to the designed revocation policy.

### 7.2. Server-side security context

Pseudocode example:

```text
function readInvoice(request, invoiceId):
    auth = authenticateRequest(request)
    if auth is invalid:
        rejectUnauthenticated()

    account = resolveAccount(auth.trustedIdentity)
    if account is missing or account.status != ACTIVE:
        deny()

    invoice = loadInvoice(invoiceId)
    membership = loadActiveMembership(account.id, invoice.tenantId)
    if membership is missing:
        deny()

    subject = buildSubject(
        accountId = account.id,
        accountType = account.type,
        tenantId = invoice.tenantId,
        trustedAuthenticationContext = auth.context,
        trustedDelegationContext = auth.delegation
    )

    decision = authorize(
        subject = subject,
        action = "invoice.read",
        resource = invoice,
        context = currentRequestContext()
    )

    if decision != PERMIT:
        deny()

    recordAudit(subject, auth.actor, "invoice.read", invoice.id, decision)
    return invoice
```

The goal of the pseudocode is to clarify boundaries:

1. Authentication verifies evidence and establishes trusted identity information.
2. Account mapping identifies the internal record and its status.
3. Tenant and resource establish the decision scope.
4. Authorization evaluates the actual request.
5. Auditing records the subject, actor if any, action, and resource.

In real implementations, error responses, resource retrieval, and logging must also align with the application's security, performance, and observability requirements.

### 7.3. Do not turn the principal into the entire user profile

A principal typically only needs information relevant to security processing. Putting an entire HR profile, personal data, or every permission relationship into a session or token can cause:

- Unnecessary information leakage.
- Stale permission data persisting long after changes.
- Increased payload size in transit.
- Confusion between display data and data permitted for making permission decisions.

Keep stable identifiers and information needed for the mechanism in use. For mutable attributes or rapid revocation requirements, define the data source, refresh timing, and staleness tolerance clearly.

## 8. Applying to RBAC, ABAC, and the least privilege principle

### 8.1. In RBAC

RBAC assigns permissions through roles. A role must bind to a specific subject or membership within a defined scope.

Example:

```text
Assignee: user:acct-2048
Role: invoice_viewer
Scope: tenant-a
```

Identical role names across two tenants do not mean a role assignment in one tenant takes effect in the other.

Do not use email as the unique key for role assignments. When an email changes or is reassigned, permissions could follow the wrong entity.

### 8.2. In ABAC

ABAC evaluates attributes of the subject, resource, and context.

Illustrative policy example:

```text
Allow invoice.read when:
  subject.membershipStatus == ACTIVE
  and subject.tenantId == resource.tenantId
  and subject.department == resource.department
  and subject has invoice.read permission in that tenant
```

Subject attributes must come from an authoritative source or a proper verification mechanism. Do not accept `department=finance` in a request body as proof that the caller belongs to the finance department.

Also do not assume every attribute from an identity provider is permitted for granting access. The system must know which issuer is authoritative for which attributes, how they map, and how fresh the data is.

### 8.3. With workloads and privileged accounts

An invoice-export account only needs to read and export data within its job scope. It should not be granted user administration rights simply because both functions run in the same system.

Similarly, Lan's administrative account must be controlled separately from her regular work account. Temporary permission grants, additional authentication, and auditing can rely on accurately distinguishing the active principal.

The clearer the identity, the more specific the permission boundaries and accountability tracking.

## 9. Account lifecycle is not identical to access lifecycle

An account can be disabled in a database while previously issued sessions or tokens continue to be accepted by other systems.

Example:

1. At 09:00, Lan signs in and receives access.
2. At 09:10, an administrator disables the account.
3. At 09:12, Lan sends an unexpired token to an API.
4. If the API only checks token validity without appropriate status updates or revocation mechanisms, the request may still be accepted.

Therefore, access termination policies must explicitly specify impacts on:

- Account and membership.
- Sessions.
- Refresh tokens and the ability to issue new tokens.
- Already issued access tokens.
- API keys, certificates, or workload credentials.
- Replicated permissions and status in federated systems.

SSO does not guarantee that locking an account in one place terminates all access across all applications immediately. Latency depends on how applications check status, revocation mechanisms, token lifetimes, caches, and account provisioning synchronization.

At the platform design level, one must be able to answer: **after revocation, for at most how long can an old request still be accepted, and what mechanism enforces that limit?**

Do not delete all identifier trails merely to block access. Retaining records or identifier references per retention policies may be necessary, while isolating and terminating authentication, session issuance, and permission usage.

## 10. What does auditing need to store?

Useful audit records must answer "who did what, on which object, in what context, and with what outcome".

Illustrative example:

```json
{
  "event": "authorization_decision",
  "subject_type": "human",
  "subject_account_id": "acct-2048",
  "identity_issuer": "https://login.example.test",
  "identity_subject": "usr-7f31",
  "actor_client_id": "reporting-app",
  "tenant_id": "tenant-a",
  "action": "invoice.read",
  "resource_id": "inv-9001",
  "decision": "DENY",
  "reason": "MISSING_PERMISSION",
  "request_id": "req-c82a"
}
```

This is an illustrative event structure; real systems need timestamps and fields appropriate to operational goals.

Several principles:

- Log stable identifiers rather than only display names.
- Distinguish the effective subject and the actor/client in delegation flows.
- Log the tenant or scope necessary to explain the decision.
- For workloads, record the workload identity and ownership information through the identity management system.
- Do not log passwords, private keys, session cookies, or full bearer tokens.
- Log only necessary identity and attribute information, with proper access controls and retention periods.

An event saying "Lan read an invoice" is insufficient if multiple people share the same name or the actual call was made by an application on Lan's behalf.

## 11. Common design errors

| Error | Consequence | Better design approach |
|---|---|---|
| Equating account with email | Changing or reassigning email breaks permission links | Use stable account ID; treat email as an attribute |
| Trusting client-supplied `userId` | Callers can choose someone else's identity | Obtain principal from trusted authentication mechanism |
| Using `sub` without issuer | Two identity sources can collide | Map by source and scoped identifier |
| Auto-linking accounts by matching email | Can wrongly merge identities or enable account takeover | Use linking workflows and proof of ownership |
| Treating successful authentication as sufficient permission | Users access outside granted scope | Check subject, action, resource, and context |
| Merging user and client into an ambiguous string | Cannot explain delegation and accountability | Keep subject, client/actor, and delegation scope clear |
| Sharing one account among multiple people | Loses individual accountability | Use personal identities and grant permissions via groups/roles |
| Using admin account for all tasks | Widens impact if session is compromised | Separate daily tasks and privileged tasks |
| Locking account while ignoring sessions/tokens | Granted access can continue | Design revocation across relevant components |
| Trusting client-declared tenant without checking | Cross-tenant access | Verify membership and resource's tenant |

Shared accounts sometimes exist due to legacy system limitations. In such cases, control who may use them, how credentials are retrieved, and access trails; having an operational reason does not restore individual differentiation lost at the target system.

## 12. Practice scenarios

### Scenario A: One person, two roles across two tenants

Lan uses the same account across two organizations:

```text
tenant-a → invoice_viewer
tenant-b → invoice_approver
```

Lan requests to approve an invoice belonging to tenant A.

**Analysis:** the principal remains Lan's identity. The decision's subject must bind to tenant A's context. Approval rights in tenant B do not satisfy requests in tenant A. The system must deny if Lan lacks appropriate approval permissions in tenant A.

### Scenario B: Overnight report export job

A job running at midnight calls an API to export a report authorized by the organization.

**Analysis:** the principal can be the workload `service:invoice-exporter`. Assuming a signed-in human user is unnecessary. The system grants permissions to the workload according to its purpose, tenant, and granted resources, while managing its owner and credentials or trust relationships.

The person who created the job may be recorded as administrative or configuration-step actor metadata. That person does not automatically become the subject of every subsequent background call.

### Scenario C: Two issuers share the same subject

Two identity providers both return `sub=usr-100`.

**Analysis:** there is insufficient basis to treat these as the same person. Each issuer–subject pair must be distinguished and linked to the same account only via a valid workflow. Matching identifier strings do not establish trust between two domains.

### Scenario D: Lan changes email

Lan's email changes from `lan.old@example.test` to `lan.new@example.test`.

**Analysis:** if it remains the same account and valid identity link, the account ID does not need to change. Role assignments, ownership, and logs continue referencing the stable identifier. The new email is updated as an attribute from the authoritative source.

### Scenario E: Reporting app calls on Lan's behalf

The application has delegated scope to read invoices, yet requests to delete an invoice.

**Analysis:** both Lan's permissions and the scope delegated to the application must be checked. That Lan has delete permission does not automatically grant delete permission to the reporting application. The API must deny when the delegation scope does not cover the action.

## 13. Self-check questions

1. Must an account using SSO store a password?
2. Why might the same person have two different principals across two access attempts?
3. Is an Account ID in the request body sufficient to establish the caller's identity?
4. In OIDC, why should email or bare `sub` not be used as a universal linking key across all issuers?
5. When an application calls on behalf of a user, which parties must be distinguished?
6. Why does a role in tenant A not automatically apply in tenant B?
7. When an account is disabled, what additional access components must be examined?
8. Must the principal of an automated task be a human account?

Answer hints:

1. No. An account can link to an identity provider and not authenticate with a local password.
2. That person might use a regular account, an administrative account, or an identity belonging to another domain; association with the same human does not merge permissions.
3. No. That is client-supplied data; the principal must be established via a trusted mechanism.
4. Email can change or be reassigned; `sub` is scoped to the issuer and may also differ under pairwise configurations.
5. The represented subject/user, the calling client or actor, as well as the delegation scope and conditions.
6. Role assignments are scoped. Authorization must check against the resource's exact tenant.
7. Sessions, refresh tokens, access tokens, credentials, and permission or status data in related systems.
8. No. Workloads can use their own identities and must have appropriate lifecycle, ownership, and permission management.

## 14. Key takeaways

Account is the managed record; principal is the identity recognized by the security mechanism; subject is the entity a model, decision, or token is describing. The mapping among them must be defined per specific system.

Good design preserves stable identifiers, distinguishes authentication evidence from identity, separates users from workloads and actors, and binds every permission decision to the actual resource and scope.

From this foundation, MFA controls authentication assurance; SSO and identity federation resolve cross-domain mapping; RBAC and ABAC decide permissions; and session, privilege, and account lifecycle management maintain or revoke access per policy.
