# Digital identity

An application needs to know who is signing in, an API needs to know which service is calling, and an administrator needs to know which permissions must be revoked when an employee leaves. All three problems begin with **digital identity**: how a system represents an entity to identify, authenticate, authorize, and record the activities of that entity within a specific context.

A digital identity is not merely a username, an email address, or a row in a user table. It involves identifiers, attributes, data sources, evidence, and lifecycle. When these components are unclear, a system may authenticate the right credential yet bind it to the wrong person, grant permissions from untrusted attributes, or continue allowing access after the relationship with the organization has ended.

Within an IAM platform, the digital identity model connects account management, MFA, sessions, SSO, OAuth/OIDC, RBAC, ABAC, workload identities, and auditing. This lesson focuses on the common model so that all of those mechanisms refer to the exact same subject within the exact right scope.

## 1. What does a digital identity represent?

### 1.1. Entities and their representations

An **entity** is an object that a system needs to identify. An entity can be a person, an organization, a device, an application, a service, or a running workload.

A **digital identity** is the representation of an entity within a domain or context, through the identifiers and attributes that the system uses. This representation typically contains only the portion of information needed for the system's purposes.

For example, for the same person named Lan:

- The HR system cares about employee ID, department, and employment status.
- The invoicing application cares about the internal account, tenant, and invoice-processing permissions.
- A personal shopping app cares about the customer account and shipping details.
- A technical forum may only need a nickname and a confirmed contact address.

There is no reason for all four systems to share the same attribute set, the same level of verification, or the same public identifier.

Nor is a digital identity automatically equivalent to a verified legal identity. Some services allow nicknames; some require verifying an employment relationship; some workflows require a higher level of identity proofing. The verification level must fit the purpose and risk of the service.

### 1.2. Identity always has context

Context can be:

- An organization or management domain.
- A tenant in a multi-tenant system.
- An identity provider.
- An application or group of applications.
- An operating environment, such as staging or production.

The string `lan` only has meaning when you know which domain it belongs to. Two accounts with the same username in two organizations do not necessarily represent the same person.

Conversely, the same person can have multiple deliberately separated digital identities. Lan's work account and administrator account may require two distinct representations to separate permissions, access conditions, and audit trails.

> A digital identity is a representation within a context, not a comprehensive dossier on a human being.

### 1.3. The real person behind it is not always known

A forum can stably identify the account `member-872` without knowing the user's legal name. The system can still manage sessions, restrict behavior, and assign permissions to that identity.

This is a pseudonymous identity or one using a substitute identifier. It is not synonymous with absolute anonymity: the service provider may still be able to correlate activities with each other or hold data that enables identifying the user.

Therefore, two questions must be separated:

1. Can the system stably distinguish this subject from other subjects?
2. What facts has the system verified about that subject?

The answer to the first question does not automatically determine the answer to the second.

## 2. Distinguishing components commonly lumped together as "user"

| Component | Meaning | Example |
|---|---|---|
| Entity | Object being represented | Lan, report-export service |
| Digital identity | Representation of an entity within a context | Lan's employee identity in organization A |
| Identifier | Value used to identify or reference within a scope | `identity-7a2`, employee ID |
| Attribute | Characteristic attached to an entity or its relationships | Department, subject type, employment status |
| Account | Record managed by a system to support relationship and access | Lan's internal account on the invoicing application |
| Credential or authenticator | Evidence or means to participate in authentication under the mechanism used | Password, security key, private key |
| Principal | Identity recognized by a security mechanism to process a request or policy | Lan's principal in an API request |
| Session | Access context maintained across multiple interactions | Browser session after sign-in |
| Entitlement | Permission or access capability granted within a specific scope | Permission to read invoices in tenant A |

These concepts are related, but they do not have a mandatory one-to-one relationship in every system.

For example, an employee identity may be provisioned with accounts across multiple applications. An account may support multiple authentication methods. A session can be terminated without deleting the account. Replacing a security key does not necessarily change the identity's identifier.

In particular, **a credential is not an identity**. A credential helps prove control over an authentication factor or participate in authenticating an identity according to a workflow. If a credential is stolen, someone else can use it; the existence of a credential does not guarantee the person holding it is always the intended subject.

## 3. What information does a digital identity model need?

### 3.1. Stable identifier

An internal identifier should stably identify a record within the scope of the design. When a user changes their name or email, permission relationships and history must still reference the correct entity.

For example:

```text
identity_id: identity-7a2
display_name: Nguyễn Lan
email: lan@example.test
```

In this model:

- `identity_id` is the internal identifier.
- `display_name` is used for display.
- `email` is used for contact or sign-in if the system allows it.

Do not use matching display names to merge identities. Nor should you assume an email is always immutable, unique across all sources, and never reassigned.

When an account is deleted and someone else registers with the same email, the new person must not automatically inherit the old person's identifier and permissions.

### 3.2. Subject type and management scope

Subject type indicates whether the system is referring to a human, service, device, or other entity type.

Management scope indicates which party manages the record and which rules apply. An internal code that is unique within tenant A may collide with a code in tenant B. If the design uses tenant-scoped identifiers, every lookup and binding must include the corresponding tenant.

Subject type should not be inferred from naming conventions, such as treating a username ending in `-bot` as a service. This must be explicitly managed information.

### 3.3. Attributes and relationships

Attributes may include department, job title, employment status, or contact verification level. Relationships may include membership in a tenant, manager, groups, or links to an external identity.

Not all data should be stored as a flat attribute on the identity. For example:

```text
Lan is an invoice approver in tenant A
Lan is a viewer only in tenant B
```

If you only store `role=approver` on the global profile, the application might wrongly apply permissions to tenant B. Membership and role assignments must preserve their scope.

Similarly, "workload owner" is an administrative relationship. It does not mean the workload inherits all personal permissions of its owner.

### 3.4. Provenance and verification level

Having an attribute value is not enough; you need to know where that information came from and how it was verified.

For example:

| Attribute | Source | What can be concluded? |
|---|---|---|
| Display name entered by user | Self-asserted | The user wants to be displayed by that name |
| Email that completed a confirmation challenge | Contact confirmation workflow | There is evidence of address control at the time of confirmation |
| Employee status | Authoritative HR system | There is a basis for the employment relationship under organizational processes |
| Department sent in request body | Client-submitted | Not sufficient basis to grant permissions |
| Workload identity from a trusted execution platform | Workload identity issuance mechanism | The workload can be mapped according to the configured trust relationship |

Confirming an email does not by itself prove a legal name, authority to represent a company, or administrative privileges. Each piece of evidence supports a conclusion only within its scope.

### 3.5. State and time

Identity data may be accurate at the time of collection yet no longer accurate at the time of authorization.

Useful timestamps may include:

- Creation or registration time.
- Time an attribute was verified.
- Time of update from an authoritative source.
- Time of the application's most recent synchronization.
- Expiration date of a contract relationship or membership.
- Time of deactivation or revocation.

Not every model is required to have the exact same set of fields. However, the system must have a way to interpret the source, freshness, and lifecycle of data used for security decisions.

## 4. Identification, identity proofing, authentication, and authorization

These four tasks may occur within the same user journey, yet they answer different questions.

### 4.1. Identification: which identity is being referred to?

The user enters an email or username so the system can look up the claimed identity.

```text
"I want to sign in with the account lan@example.test."
```

At this step, the system does not yet have sufficient grounds to conclude that the sender is authorized to use that account.

### 4.2. Identity proofing: what grounds exist for the association?

Identity proofing is the process of checking evidence to establish a level of confidence that the registrant corresponds to the claimed identity, aligned with the process's objective and assurance level.

Depending on the context, an organization also needs to verify specific relationships or attributes, such as whether the person is an active employee or authorized to represent a unit. A single relationship check should not be treated as having proven every fact about the person.

Not every application needs a high-assurance real-world identity proofing process. Requirements to collect additional data must have a specific purpose, rather than being treated as the default requirement for creating every account.

### 4.3. Authentication: what does the accessing party prove?

Authentication verifies evidence according to a supported method to establish the identity of the accessing party within the system's context.

For example:

- Verifying the account's password.
- Verifying proof of possession of a registered key.
- Receiving and verifying an authentication result from a trusted identity provider.
- Authenticating a workload based on a platform-issued identity under a trust relationship.

MFA combines authentication factors according to policy. It increases authentication assurance, but does not automatically fix an account link that was created incorrectly or re-verify all profile attributes.

### 4.4. Authorization: what is allowed in this situation?

Authorization decides whether a subject is permitted to perform an action on a specific resource.

```text
Authenticated identity
+ current status and membership
+ granted permissions
+ resource and context
→ allow or deny decision
```

Lan can authenticate validly yet still be denied because she changed departments, her membership expired, or the request targets a resource in another tenant.

Identity proofing quality, authentication assurance level, and permission scope are separate dimensions. They should not be collapsed into a vague label like `trusted_user=true` and then used to allow every action.

## 5. Authoritative data sources and trust boundaries

### 5.1. There is no single source of truth for all attributes

An authoritative source is a source designated by the organization with responsibility for establishing or managing a type of information within a given scope.

For example:

- The HR system manages employment status.
- The contractor management system manages sponsoring unit and contract expiration date.
- The identity provider manages sign-in methods and authentication results.
- The invoicing application manages invoice-approval permissions in each tenant.
- The workload execution platform manages technical attributes used to issue an identity for that workload.

An identity provider may aggregate attributes from multiple sources. The fact that an attribute appears in a sign-in result does not make the identity provider the authoritative origin for every business domain.

### 5.2. A claim is an assertion that must be placed within a trust relationship

A claim is information that a party asserts about a subject, session, or context. Claims can be transmitted in a token or protocol message.

For example:

```json
{
  "iss": "https://login.example.test",
  "sub": "subject-19c",
  "department": "finance"
}
```

This is only a data illustration, not a complete token and not sufficient to authenticate a request.

To use a claim, the application needs to know:

1. Who issued it and what mechanism proves the issuer?
2. Is the message or token intended for this application or API?
3. Is it valid for the flow, time, and purpose being processed?
4. Is the issuer trusted to assert that attribute?
5. By what rules is the attribute mapped to internal data and policies?

A valid signature supports verifying the issuer and integrity under the mechanism used. It does not by itself guarantee that the issuer has authority to grant administrative privileges on the receiving application.

### 5.3. Distinguishing declared sources from decision sources

A client can send the tenant it wants to access. This is context-selection data; the server must still verify membership and the resource's tenant.

A user can update their display name. This may be valid profile data, yet not necessarily data used to verify an employee.

A token may contain a role from an external source. The application should apply that role only if it has defined the corresponding trust relationship, meaning, scope, and mapping rules. Do not automatically treat the string `admin` from every source as an internal administrative privilege.

### 5.4. Handling discrepancies and stale data

Suppose the internal profile lists Lan in the finance department, while the HR system has already moved Lan to operations.

A clear process needs to define:

- Which source determines the official value.
- Event-driven synchronization or periodic synchronization.
- Which update is newer.
- Which permissions depend on the changed attribute.
- When synchronization fails, which decisions may use stale data and for how long.
- When grounds are insufficient, which actions must be denied or require additional handling.

Do not apply a "last write wins" rule across all sources. A newer update from an unauthoritative source still must not replace the official state from an authoritative source.

## 6. Example identity model for an invoicing application

### 6.1. Identity profile and login links

Consider a multi-tenant application with enterprise SSO. An illustrative model might include:

```json
{
  "identity_id": "identity-7a2",
  "entity_type": "human",
  "realm_id": "workforce-main",
  "status": "active",
  "authoritative_references": [
    {
      "source": "hr-directory",
      "source_entity_id": "employee-2048"
    }
  ],
  "login_links": [
    {
      "issuer": "https://login.example.test",
      "subject": "subject-19c"
    }
  ],
  "attributes": {
    "employment_status": {
      "value": "active",
      "source": "hr-directory",
      "observed_at": "2026-10-01T08:00:00Z"
    },
    "department": {
      "value": "finance",
      "source": "hr-directory",
      "observed_at": "2026-10-01T08:00:00Z"
    }
  }
}
```

The field names and values above are illustrative choices, not a mandatory IAM schema. The profile's `active` status also needs a clear operational meaning in a real system.

This record does not contain passwords, session tokens, or private keys. It represents the identity and source references, rather than replacing a credential store or authentication mechanism.

Membership information can be managed separately:

```json
{
  "identity_id": "identity-7a2",
  "account_id": "account-31f",
  "tenant_id": "tenant-a",
  "membership_status": "active",
  "roles": ["invoice_viewer"]
}
```

Separating membership helps the application manage Lan's participation in tenant A without conflating that relationship with Lan's entire identity.

### 6.2. Mapping external identities to internal profiles

With OIDC, applications typically link external users via the issuer and subject pair, represented by `iss` and `sub`, after verifying the sign-in result properly.

```text
(issuer, subject)
      ↓ controlled link lookup
internal identity_id
      ↓ find corresponding account and membership
application access context
```

Three false inferences must be avoided:

- Two issuers returning the same `sub` string means it is the same person.
- Two sign-in results having the same email means the accounts must be merged.
- Successfully signing in at the issuer naturally grants access to every tenant in the application.

Subjects can have different values across client contexts depending on how the issuer is configured, such as pairwise subjects. Therefore, linking across multiple applications or identity sources requires an explicit process, not assumptions about identifier strings.

If no link exists yet, the system may deny access, create an account under a sign-in provisioning policy, or direct the user into a registration workflow. That choice must be designed upfront; there is no single default behavior that is right for every application.

### 6.3. Processing flow from data to access permissions

```mermaid
flowchart TD
    A[Authoritative HR source] --> B[Internal identity profile]
    C[Verified SSO sign-in result] --> D[Issuer and subject link lookup]
    D --> B
    B --> E[Check identity and account status]
    E --> F[Resolve tenant membership]
    F --> G[Establish principal and request context]
    G --> H[Evaluate permissions for action and resource]
    H --> I[Record audit decision]
```

This diagram illustrates one implementation approach, not a requirement that every application have the same number of layers or the same data tables.

The key point is that data from the client or token must pass through appropriate validation and mapping steps before becoming trusted input for policy.

## 7. Digital identity lifecycle

Digital identity does not end at account creation. It must be managed throughout the entire time the entity has a relationship with the system.

### 7.1. Registration and initialization

At the initial step, the system needs to determine the subject type, management scope, minimum data, and required verification workflow.

For employees, the identity can be initialized from the HR source. For customers, the process may begin with self-service registration. For workloads, the identity can be established from deployment configuration and the platform's trust relationship.

A self-service registration source should not be allowed to self-assert that the subject is an active employee or an administrator.

### 7.2. Binding authentication methods

The system binds authentication factors or external identities to the appropriate profile.

This is a critical moment: if a security key, phone number, or SSO account is mistakenly bound to someone else's profile, subsequent authentications may be completely valid technically yet lead to the wrong internal identity.

Changing or recovering authentication methods also requires commensurate controls. The strength of everyday sign-in cannot compensate for a recovery workflow that allows account takeover too easily.

### 7.3. Account and permission provisioning

A new identity does not necessarily get every account or role immediately.

It is necessary to determine:

- Which applications need an account provisioned.
- Which memberships need to be created.
- Which roles can be granted by policy.
- Which permissions require approval, expiration, or additional conditions.
- Who is accountable for privileged access.

Identity answers "who are we talking about"; authorization answers "what are they allowed to do." Separating these two layers helps enforce the principle of least privilege.

### 7.4. Changes and reviews

When Lan changes departments, attributes must be updated and permissions dependent on her previous position must be reviewed.

Do not simply add new permissions while leaving all old permissions intact. This accumulation causes access scope to creep upward even though actual job duties have changed.

For contractors, contract end dates and sponsors need to be reviewed. For workloads, changes in owner, execution environment, or intended purpose can also require changing access policies.

### 7.5. Deactivation, revocation, and retention

When a relationship ends, the following must be considered simultaneously:

- Ability to authenticate and issue new sessions.
- Active sessions.
- Refresh tokens and issued access tokens.
- Accounts at connected applications.
- Remaining memberships, role assignments, and credentials.
- Copies of identity or permission data in caches and other systems.

Changing a status in one table does not automatically guarantee all systems have stopped accepting access. Revocation mechanisms and propagation delays must be designed, especially for components using data or tokens with their own lifetimes.

Disabling access does not mean all identifying data must be deleted immediately. The system may need to retain references for auditing under a retention policy, while restricting data and ending the ability to use permissions.

If a user returns, restoring or creating a new identity must follow an explicit verification process and policy. Do not automatically restore all previous permissions just because the same email appears.

## 8. Human identities and non-human identities

Identity types may share some principles but require different management approaches.

| Type | Characteristics to care about | Common mistake |
|---|---|---|
| Employee | HR source, role transfer, offboarding, privileged accounts | Only adding permissions when transferring roles |
| Contractor or partner | Sponsor, collaboration scope, expiration date | No one accountable for renewal or revocation |
| Customer | Registration, account recovery, personal data, login links | Collecting excessive data that serves no purpose |
| Workload or service | Purpose, owner, runtime environment, credential or trust relationship | Using a developer's personal credential for background jobs |
| Device | Device management, key binding, device state and permissions | Treating device name or network address as sufficient authentication evidence |

A report-export service needs its own identity, permissions tailored to its task, and a dedicated credential management or platform identity mechanism. When the developer who wrote the service leaves, the system still needs to know what that workload is and who takes over ownership.

It is also necessary to distinguish a service's logical identity from its running instances. Multiple instances can share the same controlled logical identity; if fine-grained tracing is needed, logs can include an instance identifier. Do not automatically create a permanent account for each short-lived process if that does not fit the operational model.

When a service calls on behalf of a user, it may be necessary to preserve both the represented user's identity and the calling application's identity. Storing only a single `user` field easily loses information about delegation and accountability.

## 9. Data minimization and activity linkability

### 9.1. Collect only information that serves a purpose

Just because an application needs to know which tenant a user belongs to does not mean it needs their date of birth, home address, or identity documents.

For each attribute, it should be specified:

- Intended purpose.
- Providing source.
- Parties permitted to read or modify it.
- Required verification level.
- Retention period.
- What happens when the attribute is missing or changes.

Collecting more data does not automatically make an identity more trustworthy. A profile with many self-asserted fields can still have low assurance for critical decisions.

### 9.2. Do not pass the entire profile in tokens and logs

Tokens or session contexts should contain only the information required by the corresponding mechanism. Do not pack the entire HR profile into a token merely for every application's "convenience."

This reduces exposed data if a token appears unexpectedly and reduces reliance on attributes that can become stale.

Logs need to be sufficient to explain actions, yet should not contain passwords, private keys, session cookies, or full bearer tokens. For sensitive information, the recording purpose and access permissions must be clearly defined.

### 9.3. Identifiers can also be sensitive data

A random code that does not directly contain a person's name can still be used to correlate that person's activity across multiple systems.

Therefore:

- Do not assume replacing names with codes eliminates all privacy risks.
- Do not expose internal identifiers if an application only needs a different reference code.
- Consider identifier scope and cross-system correlation needs.
- Control data exports containing identity-mapping relationships.

Reducing linkability does not mean abandoning auditability. Access to mappings can be restricted while still retaining the stable references needed for authorized investigations.

## 10. End-to-end example: Lan transfers departments

Lan works in the finance department and has permission to read invoices in tenant A. Later, Lan transfers to operations, changes her work email, and no longer has invoice-processing duties.

### 10.1. Before the change

```text
Internal identity: identity-7a2
Login link: issuer X + subject Y
Application account: account-31f
Department: finance, from HR system
Tenant A membership: active
Role in tenant A: invoice_viewer
```

### 10.2. When the department transfer event occurs

An appropriate workflow might execute:

1. Receive the change from the authoritative HR source.
2. Update the department attribute and contact data according to their respective sources.
3. Preserve the identity's identifier if it is still the same person and the same managed relationship.
4. Re-evaluate permissions derived from the finance department role.
5. Revoke roles that are no longer appropriate and grant new permissions if justified.
6. Determine the impact on sessions, tokens, and permission data stored elsewhere.
7. Record the change and the source that triggered it.

There is no need to create a new identity just because the email changed. At the same time, invoice permissions must not be kept just because the old account still exists.

### 10.3. When Lan continues signing in

Lan may still authenticate successfully via SSO. That is appropriate if Lan remains an employee and is allowed to use other services.

However, a request to read invoices must be evaluated using the post-change status and appropriate permissions. If the permission has been revoked, the application needs to deny the request according to its designed mechanism and update time bounds.

This example shows:

- An identity can remain continuous even when attributes change.
- The authentication method may remain unchanged.
- Permissions can be revoked independently.
- Revocation must propagate to the point where authorization decisions are made.

### 10.4. When the old email is reassigned

If Lan's old email is assigned to someone else, the system must not rely on that email to link the new person to `identity-7a2`.

The new person must have an identity or account established through their own onboarding process. Lan's bindings, ownership, and history must continue referencing the original entity.

## 11. Scenarios to test the model

### 11.1. Two people with the same display name

Two employees both named Nguyễn Lan sign in to the same application.

**Handling:** each person has a distinct identifier and distinct source bindings. Display names help humans read the UI, but must not be used as authorization keys or merge keys.

### 11.2. Two identity providers with the same email

An organization allows sign-in from two issuers. Both send the same email in the sign-in result.

**Handling:** first treat these as two separate external identities. Mapping them to the same account requires evidence and a controlled linking process. Do not rely solely on matching email strings.

If policy allows automatic linking within a managed domain, the policy must clearly specify which source is authoritative, the verification conditions, and the applicable scope. This is a specific trust decision, not a general rule for all issuers.

### 11.3. Client self-submits department

A request contains:

```json
{
  "department": "finance",
  "requested_action": "invoice.approve"
}
```

**Handling:** `department` submitted by the client is not a trustworthy identity attribute for granting permissions. The server retrieves the needed data from the authenticated context or authoritative source, then checks permissions against the actual resource and tenant.

### 11.4. Background job using personal credentials

A developer uses their own credentials for a nightly report-export job. When that person leaves, the job stops running or the credentials are kept to avoid disruption.

**Handling:** establish an appropriate workload identity with an operational owner, least-privilege permissions, and a dedicated credential management mechanism or trust relationship. Workload accountability is an administrative relationship; personal accounts should not be turned into long-lived service execution identities.

### 11.5. Account is locked but token is still valid

The internal profile is deactivated, yet the API still accepts the old token.

**Handling:** review how identity and account status affect access decisions. Status checks, revocation, lifetimes, refresh, or other measures suited to the architecture must be designed. Termination of access cannot be inferred simply from one changed status field.

## 12. Common modeling mistakes

| Mistake | Impact | Improvement |
|---|---|---|
| Equating identity with email | Changing or reassigning email breaks links | Use a stable identifier; manage email as an attribute |
| Omitting identifier scope | Mixing subjects from different tenants or sources | Preserve the corresponding namespace, issuer, or domain |
| Treating all profile attributes as verified | Policies rely on self-asserted data | Record source, verification semantics, and authority |
| Treating successful SSO as sufficient permission | Access outside membership or duties | Check status, resource, and internal permissions |
| Letting global roles replace tenant-scoped relationships | Permission leakage across organizations | Bind permission grants to a specific scope |
| Only adding permissions on role change | Accumulation of unneeded privileges | Review and revoke old permissions |
| Sharing one identity across multiple people | Cannot attribute accountability to individuals | Use individual identities and appropriate groups/roles |
| Having no owner for a workload identity | No one responsible for review and revocation | Manage owner, purpose, and related lifetimes |
| Collecting every available piece of data | Increases exposure and unnecessary correlation | Minimize data according to purpose |
| Deleting or reusing identifiers arbitrarily | Loss of history or misgranting old permissions | Maintain a lifecycle policy and preserve references |

## 13. Design questions that must be answered

When building an identity model for an application, the development team should concretely answer the following questions:

1. **Who is represented?** Which subject types are supported, and within what scope?
2. **How are they identified?** Which identifiers are stable, which can change, and in which domain are they unique?
3. **Where is data trusted from?** Which source is authoritative for each attribute or relationship?
4. **What has been proven?** What conclusions do verification and authentication processes allow?
5. **How is mapping performed?** By what rules do external identities link to internal profiles and accounts?
6. **What is the permission scope?** Which tenants, resources, and conditions are memberships, roles, and permissions bound to?
7. **How do changes propagate?** When changing roles, ending contracts, or locking accounts, where are data and permissions updated?
8. **How long does revocation take?** Which sessions, tokens, or caches might still accept old state?
9. **Who is accountable?** Who manages data sources, approves bindings, and reviews workload identities?
10. **Does this data need to be stored?** What are the purpose, access permissions, and retention period for each data type?
11. **Are decisions explainable?** Do logs help identify the subject, actor if any, tenant, action, resource, and relevant data sources?

The answers should become data rules and system behavior, rather than remaining only in each developer's private understanding.

## 14. Key takeaways

A digital identity represents an entity within a context using appropriate identifiers, attributes, and relationships. It is not automatically synonymous with a verified legal identity, is not a credential, and is not an access permission.

A usable IAM model must keep identifier scope, data provenance, verification level, freshness, and lifecycle clear. Successful authentication establishes only part of the basis for handling a request; authorization must still evaluate the subject, action, resource, and actual conditions.

When identity is modeled clearly, implementing MFA, SSO, RBAC, ABAC, session management, workload identities, and auditing can rely on the same frame of reference, while keeping permissions at the necessary level and revoking them on time.
