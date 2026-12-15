# Designing an Identity Model for an Application

## 1. Practice Lab Objectives

An identity model describes the principals that an application recognizes, how they prove their identity, their relationship with organizations, and the basis for granting permissions. It is not merely a `users` table containing email, password, and role.

In this practice lab, learners design a model for a hypothetical application called **WorkHub**, where multiple enterprises manage projects and documents. The result needs to help answer:

- Who is performing the action: a human or a workload?
- Which login identifier has been linked to the internal principal?
- Which tenant is the principal operating in, and is that relationship still valid?
- Where do permissions come from, which resources do they apply to, and how are they revoked?
- When an incident occurs, what data can be used to explain an access decision?

This is a design option for a learning scenario. The entity names and states below are conventions of this lab, not a mandatory schema of any IAM protocol.

## 2. WorkHub Context and Business Requirements

WorkHub serves two tenants, A and B. Each tenant owns projects; each project has documents and reports.

Linh is an employee at A, and is also invited as a collaborator at B. Minh manages members of A. An automated report aggregation task runs for A.

Initial requirements:

1. Linh can edit documents of project Alpha belonging to A, but can only read documents of project Beta belonging to B.
2. Leaving A does not automatically terminate a valid collaboration relationship at B.
3. A member manager is not permitted by default to read all documents.
4. The automated task has its own identity and does not use Linh's account or session.
5. An email address can change; the application must not lose history or transfer permissions to the wrong person because of that.
6. Every permission grant, change, and revocation action has a source and an accountable actor.
7. Successful login does not automatically grant access to all tenants.

The exercise does not require building cryptographic algorithms or a new IdP from scratch. An existing authentication system can be used; the focus is the application's model and responsibility boundaries.

## 3. Separating Concepts Before Designing Tables

### Principals, Humans, and Accounts

A **Principal** is the security subject that the application includes in access decisions. It has a stable internal identifier and a principal kind, such as `HUMAN` or `SERVICE`.

A human principal is a subject record in WorkHub; it does not by itself prove an individual's civil identity. If the business requires identity proofing, the corresponding source and assurance level must be stored rather than inferred from the existence of a record.

An **Account** is the management aspect of system usability: active, suspended, or decommissioned. In this design, account state is stored directly on `Principal`; do not create an additional one-to-one table just to duplicate the same data.

### External Identities and Credentials

An **External identity** maps an identity verified by an IdP to an internal principal. For example, an OIDC identity is recognized by the issuer and subject pair within the application's authentication realm.

A **Credential** is a means or data used for authentication, such as a public key, an authenticator reference, or a password hash when the application actually owns local authentication. It is neither a personal profile nor an access permission.

If WorkHub uses SSO, WorkHub does not store the user's password at the IdP. Nor does it use an active access token as the primary key of an account.

### Memberships, Roles, and Permissions

A **Membership** is the relationship of a principal with a tenant. A **Role** groups several permissions into a function; a **role grant** is the assignment of a role to a membership within a specific scope.

A principal can have multiple memberships with different states and permissions. Therefore, `principal.role = ADMIN` is too coarse a representation for the WorkHub scenario.

A **Session** is an authenticated access context. A principal can have multiple sessions; ending one session does not mean deleting the principal or all memberships.

## 4. Choosing Stable Identifiers and Linking Rules

WorkHub issues an internal `principalId`, such as a UUID. Email, full name, phone number, or employee code are attributes with a source and scope, not used as primary keys for all relationships.

In OIDC, `iss` and `sub` together provide a stable identifier that an RP can rely on. Email and username do not carry the same guarantees of uniqueness or immutability. This is specified in [OIDC Core — Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

This lab's design has one WorkHub authentication realm serving both A and B:

```text
ExternalIdentity:
    realmId
    issuer
    externalSubject
    principalId

Unique key:
    (realmId, issuer, externalSubject)
```

If a deployment has multiple independent realms, do not automatically merge them into a single trust domain. With pairwise subject identifiers, also do not assume the same person always has the same `sub` across all clients.

For example, Linh changes her work email while keeping the same linked SSO identity. WorkHub updates the contact attribute according to policy; `principalId`, memberships, and decision history remain intact.

Conversely, a new person who inherits Linh's old email must not automatically inherit Linh's permissions. WorkHub must recognize the external identity and execute the appropriate provisioning workflow.

Linking an additional IdP to an existing principal requires a flow that verifies control, authority, and auditing. Do not automatically merge two principals merely because `email` is identical, even when the `email_verified` claim is present.

## 5. Proposed Conceptual Model

```mermaid
erDiagram
    PRINCIPAL ||--o{ EXTERNAL_IDENTITY : "identified via"
    PRINCIPAL ||--o{ CREDENTIAL_BINDING : "owns"
    PRINCIPAL ||--o{ SESSION : "has"
    PRINCIPAL ||--o{ MEMBERSHIP : "participates in"
    TENANT ||--o{ MEMBERSHIP : "manages"
    MEMBERSHIP ||--o{ ROLE_GRANT : "granted"
    ROLE ||--o{ ROLE_GRANT : "used by"
    ROLE ||--o{ ROLE_PERMISSION : "includes"
    PERMISSION ||--o{ ROLE_PERMISSION : "grouped in"
    TENANT ||--o{ PROJECT : "owns"
```

The diagram shows the primary relationships. The project scope of `RoleGrant` is described by the data and constraints below; not all foreign keys are fully shown in the diagram.

| Entity | Core Data | Boundaries to Maintain |
| --- | --- | --- |
| Principal | id, kind, accountState, createdAt | Subject identifier and application-wide usability state |
| ExternalIdentity | realmId, issuer, externalSubject, principalId, state | Maps an external identifier to the right principal |
| CredentialBinding | principalId, kind, publicKeyOrSecretRef, state, expiresAt | Manages authentication factors by principal kind |
| Tenant | id, state, policyRef | Organizational boundary and policy |
| Membership | id, principalId, tenantId, relationType, state, validUntil | Relationship with its own lifecycle within a tenant |
| RoleGrant | membershipId, tenantId, roleCode, scope, state, validUntil | Permission grant with scope, source, and expiration |
| Session | id, principalId, authenticationSource, authenticatedAt, expiresAt, state | Authentication context, not a permanent source of permissions |
| Project | id, tenantId, state | Resource always belongs to a defined tenant |

`HumanProfile` can be separated to store display name or contact information. Actual secret keys must reside in an appropriate credential protection mechanism; the field `publicKeyOrSecretRef` does not mean storing plaintext passwords or API secrets.

`Role`, `Permission`, and `RolePermission` serve as the policy catalog. The exercise chooses shared sample roles, while each grant is always tied to a tenant's membership.

## 6. Invariants That Must Be Protected

A model with reasonable table names can still grant wrong permissions if constraints are missing. WorkHub needs to uphold these invariants:

1. An actively linked external identity cannot simultaneously point to two different principals within the same realm.
2. A membership always references an existing principal and tenant.
3. In this design, each `principalId, tenantId` pair has one current membership; changes are stored in history.
4. A role grant must not point to a membership belonging to a different tenant than the grant's tenant.
5. A PROJECT-scoped grant may only point to a project belonging to the same tenant.
6. A suspended principal has no access even if memberships remain ACTIVE.
7. An expired or terminated membership must not receive permissions from leftover grants.
8. Credential type and authentication flow must match the principal kind.
9. An expired or revoked permission must not be restored merely because the user logs in again.

Part of the constraints can be expressed using composite foreign keys:

```text
Membership:
    primary key (id)
    unique (principalId, tenantId)
    unique (id, tenantId)

Project:
    primary key (id)
    unique (id, tenantId)

RoleGrant:
    foreign key (membershipId, tenantId)
        references Membership(id, tenantId)

    foreign key (projectId, tenantId)
        references Project(id, tenantId)

    scopeType = TENANT  -> projectId must be null
    scopeType = PROJECT -> projectId must have a value
```

This is a constraint specification, not yet a complete SQL migration. Beyond the database, the backend must still verify authority to issue grants, expiration, roles allowed for the scope, and current state.

A tenant identifier sent by the client is only a tenant selection, not proof of permission. The backend must verify against the authenticated principal and current relationship. This principle is explained in [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html#1-tenant-identification--context-management).

## 7. Designing Permissions and Role Scopes

Start from specific actions, not from an `ADMIN` role that can do everything.

Example WorkHub catalog:

| Sample Role | Permissions | Applicable Scope |
| --- | --- | --- |
| TENANT_MEMBER_ADMIN | member.invite, member.disable | TENANT |
| PROJECT_EDITOR | document.read, document.write | PROJECT |
| PROJECT_READER | document.read | PROJECT |
| REPORT_WORKLOAD | report.read | PROJECT, SERVICE only |

In this exercise, `member.invite` only creates an invitation with approved default permissions; it does not allow self-granting PROJECT_EDITOR or administrative permissions. Assigning and changing roles is a separate administrative capability requiring an approval workflow and recipient restrictions.

Illustrative data:

```yaml
principals:
  - id: human-linh
    kind: HUMAN
    accountState: ACTIVE
  - id: human-minh
    kind: HUMAN
    accountState: ACTIVE
  - id: service-report-a
    kind: SERVICE
    accountState: ACTIVE

memberships:
  - id: membership-linh-a
    principalId: human-linh
    tenantId: tenant-a
    relationType: EMPLOYEE
    state: ACTIVE
  - id: membership-linh-b
    principalId: human-linh
    tenantId: tenant-b
    relationType: GUEST
    state: ACTIVE
  - id: membership-report-a
    principalId: service-report-a
    tenantId: tenant-a
    relationType: WORKLOAD
    state: ACTIVE

grants:
  - membershipId: membership-linh-a
    roleCode: PROJECT_EDITOR
    scope: PROJECT:alpha
  - membershipId: membership-linh-b
    roleCode: PROJECT_READER
    scope: PROJECT:beta
  - membershipId: membership-report-a
    roleCode: REPORT_WORKLOAD
    scope: PROJECT:alpha
```

The YAML only presents design data; it contains no credentials, tokens, or Minh's permissions. Minh needs separate memberships and grants when implementing member management features.

Roles provide sets of actions; tenant, project, and relationship state restrict where they can be performed. ABAC conditions such as document classification or sufficiently recent authentication can be added, provided the attribute source and enforcement method are defined.

The deny-by-default principle and per-request authorization checks are presented in [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default).

## 8. From Login to Tenant Context

Flow for Linh using SSO:

1. The protocol component verifies the IdP response against the trust configuration.
2. WorkHub uses the verified realm, issuer, and subject to look up `ExternalIdentity`.
3. `ExternalIdentity` resolves to the internal principal; the backend checks account state.
4. The backend creates a session context with authentication source and timestamp.
5. When Linh selects a tenant, the backend checks membership and that tenant's authentication policy.
6. Each operation continues to check permissions on the specific resource.

Do not use a `role=admin` claim from an arbitrary IdP to grant internal administrative permissions. If supporting group or claim mapping, accepted sources, tenant scope, and mappable roles must be configured.

Having a membership at B is also insufficient if B requires an authentication source that the current session does not satisfy. For example, B only allows guest accounts to log in through an agreed IdP connection. WorkHub must verify that condition when selecting a tenant or accessing resources.

For a previously unknown external identity, creating a principal pending registration completion may be allowed per policy. Do not automatically create an ACTIVE membership or sensitive grants merely because an SSO callback succeeded.

## 9. Access Decisions Must Use Trusted Data

Pseudocode for checking document read or edit permission:

```text
authorizeDocumentAction(authContext, selectedTenant, projectId, action, now):
    require authContext was produced by trusted authentication

    principal = principalStore.get(authContext.principalId)
    require principal.accountState == ACTIVE

    tenant = tenantStore.get(selectedTenant)
    require tenant.state == ACTIVE

    membership = membershipStore.get(principal.id, tenant.id)
    require membership.state == ACTIVE
    require membership.validUntil is absent or now < membership.validUntil

    require tenant.authenticationPolicy.accepts(
        principal.kind,
        authContext.authenticationSource,
        authContext.authenticationStrength,
        authContext.authenticatedAt
    )

    project = projectStore.getWithinTenant(projectId, tenant.id)
    require project exists and project.state == ACTIVE

    grants = grantStore.getEffectiveGrants(membership.id, now)
    require some grant:
        applies to project
        and role is allowed for principal.kind
        and role contains action

    return PERMIT
```

If no allowing condition is found, the result is deny. There is no default branch of "authenticated means read access".

`selectedTenant` and `projectId` from the URL are no more trustworthy than data in the request body. The repository must look up the project within the verified tenant; do not load an arbitrary project and forget the tenant verification step.

Fields in `authContext` must be produced by the trusted authentication component, not copied directly from client-supplied headers. Permission checks must also apply to file download, search, export, and background task APIs, not just UI pages.

When permissions are cached, the cache key must include sufficient principal, tenant, resource or scope, and relevant policy version. There must be a cache invalidation mechanism when memberships or grants change, preventing stale permissions after revocation.

## 10. Membership and Permission Lifecycle

A membership can transition through internal states:

```text
INVITED -> ACTIVE -> SUSPENDED
                 -> ENDED
INVITED -> EXPIRED
```

An invitation must be bound to a tenant, purpose, and expiration. Proving control of the invitation delivery address does not automatically grant permissions beyond what was approved.

When Linh leaves A:

1. An authoritative source terminates Linh's membership at A.
2. WorkHub revokes this membership's grants and invalidates cached permission data.
3. Sessions or credentials dedicated solely to A are terminated as designed.
4. New requests to A are denied even if an application-wide session remains active.
5. Membership at B is evaluated separately according to B's sources and policies.

Do not use an offboarding event at A to automatically lock the principal across all of WorkHub if A lacks that authority. Conversely, when an authorized security team suspends a principal due to account compromise, the block must take effect across all tenants.

If Linh returns to A, there must be a re-provisioning decision. Do not automatically restore all old roles just because the email or `principalId` still exists.

Event history needs to show where a change came from: HR source, tenant administrator, invitation workflow, or security system. A single `active=true` field across the entire model cannot adequately represent these distinctions.

## 11. Workload Identity and Ownership Accountability

The report aggregation task uses `service-report-a`; it does not borrow Linh's password or refresh token.

The model needs additional data for service principals:

```text
ServiceProfile:
    principalId
    ownerTeamId
    accountableOwnerPrincipalId
    purpose
    expectedWorkload
    reviewAfter
```

Credentials or workload identity mechanisms have their own lifecycle: issuance, expiration, rotation, and revocation. Prefer an environment-appropriate method instead of defaulting to an infinitely lived secret; the exercise does not force choosing a specific provider or technology.

The `REPORT_WORKLOAD` permission applies only to project Alpha reports at A. This principal must not open interactive user sessions, manage members, or edit documents.

When an individual owner leaves the organization, do not let the service principal become an unowned identity. The accountable team must take over ownership or stop the workload based on a recorded decision.

If a task runs on behalf of a user, both the service identity and the delegating user along with the delegation scope must be represented. Do not attach an arbitrary `userId` field to a request and treat it as a valid user action.

## 12. Attribute Sources, Auditing, and Privacy

Each attribute affecting access decisions needs an authoritative source and update authority. For example:

- Application-wide principal state is decided by the authoritative account management component.
- Employee relationship at A is provided by a source approved by A.
- Project permissions are decided by the tenant's access governance workflow.
- Email from an IdP is an attribute received from that source; it does not automatically become ownership over all resources sharing that email.

When two sources conflict, precedence and resolution rules are needed, rather than arbitrarily picking the latest record. Effective timestamps and versions should be stored to prevent late-arriving old events from reviving a terminated membership.

An illustrative audit event:

```json
{
  "eventType": "ROLE_GRANT_REVOKED",
  "actorPrincipalId": "human-reviewer",
  "targetPrincipalId": "human-linh",
  "tenantId": "tenant-a",
  "membershipId": "membership-linh-a",
  "scope": "PROJECT:alpha",
  "reasonCode": "MEMBERSHIP_ENDED",
  "source": "approved-offboarding-workflow",
  "correlationId": "change-84b1"
}
```

Actual events need additional timestamps, event IDs, and appropriate integrity protection. Do not store passwords, session tokens, refresh tokens, or private keys in audit logs.

Tenant A only needs to know Linh's relationships and activities within A. Using a shared internal principal must not allow A to enumerate Linh's memberships, profile, or activities at B.

## 13. Model Verification Scenarios

Learners need to create data and describe expected results for both allow and deny paths:

| Scenario | Expected Result |
| --- | --- |
| Linh edits Alpha document at A | Allowed when principal, membership, grant, and session meet policy |
| Linh edits Beta document at B | Denied because she only has PROJECT_READER |
| Linh sends tenant A with a project ID belonging to B | Denied, does not return project B data |
| Terminate membership A, keep membership B | Block A; B continues only if it meets its own policy |
| Suspend Linh's principal | Block all memberships even if grant records remain |
| Change Linh's email | Does not change principalId and does not transfer permissions |
| Another person reuses the old email | Does not receive Linh's principal or grants |
| IdP not accepted by tenant | Cannot use that session to bypass tenant policy |
| Workload calls document edit API | Denied because it may only read reports within granted scope |
| Stale grant event arrives after revocation event | Does not automatically restore terminated permission |
| Download file via direct path | Must still verify tenant, resource, and permission |
| Administrator of A views Linh's membership at B | Denied because it exceeds administrative scope |

These cases are criteria for the learning deliverable, not test results of an existing implementation.

## 14. Deliverables Learners Need to Hand Over

A complete design for the exercise includes an entity diagram, data dictionary, identifiers and uniqueness constraints; permission catalog with role assignment rules; sources and lifecycles of principals, memberships, and credentials; authorization checking algorithm; set of allow and deny scenarios; and open decisions still requiring confirmation.

Each decision should have a rationale. For example: using a stable `principalId` so email changes do not break links; placing permissions on memberships to isolate tenants; keeping service principals separate so workloads can be revoked without impacting human users.

At the end of the exercise, learners should be able to explain a specific request via the chain:

```text
Verified identity
    -> Active principal
    -> Correct-tenant and valid membership
    -> Correct-scope and action grant
    -> Contextual conditions satisfied
    -> Decision with audit evidence
```

If any link in the chain cannot be identified, the model is not yet clear enough to serve as the basis for authorization. The practice lab succeeds when permissions are granted and revoked within the right scope, and common changes such as changing emails, switching organizations, or changing workload owners do not break identity and access boundaries.
