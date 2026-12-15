# Cross-tenant access

## 1. What is cross-tenant access?

**Cross-tenant access** is when an identity affiliated with tenant A is permitted to access a set of resources belonging to tenant B. This access may support partner collaboration, external audits, managed service providers, or integrations between two organizations.

In a SaaS system, a tenant is typically a customer or organizational workspace with its own data and administrative boundaries. In an identity platform, a tenant may be an identity directory. These two concepts do not necessarily map one-to-one: one enterprise directory can serve multiple SaaS workspaces, or a single workspace can admit users from multiple identity providers.

Therefore, an application must explicitly define which tenant is being referenced rather than using a single `tenantId` field for every purpose.

For example, Minh An Company uses a project management system and invites an auditor from Bac Hai Company to read documents belonging to project `audit-2027`. The auditor continues logging in with an identity managed by Bac Hai. Minh An grants read access to a subset of its resources for the duration of the contract. Logging in successfully does not make the auditor an administrator of Minh An.

The design objective is to open an approved access path across tenant boundaries while keeping those boundaries enforced for every resource outside the granted scope.

## 2. Separating source identity, access context, and target resource

A cross-tenant access decision must distinguish the following elements:

| Element | Meaning | Example |
|---|---|---|
| Home tenant | The principal's originating organization or identity domain under the defined model | Bac Hai |
| Issuer and subject | The verified identifier pair from the identity issuer | Issuer Bac Hai, subject `user-93` |
| Resource tenant | The tenant owning the accessed resource | Minh An |
| Local principal | Representation of the principal in the target system or tenant, if used by the model | Guest `guest-482` at Minh An |
| Grant | Permission record specifying scope, conditions, and duration | Read documents in project `audit-2027` |
| Resource owner | Tenant owning the specific object in the data store | `document.tenant_id = minh-an` |
| Actor | The identity actually making the call, distinct from the delegated user | Reporting app exporting on behalf of the auditor |

`subject` is not a global user ID independent of the issuer. Two issuers can emit the same subject value that refers to two different identities. Never auto-merge accounts by email, display name, or email domain: those attributes do not substitute for proof of identity control and account-linking workflows.

Some models create guests in the target tenant; others use federated principals directly without creating guest accounts in the same way. Access tokens may be issued by the home tenant or by an issuer trusted by the target tenant, depending on protocol and architecture. Accordingly, never infer the home tenant solely from `iss`, and never assume every claim named `tid` carries the same meaning.

Applications should normalize the verified identity into an internal context, such as:

```text
verifiedPrincipal = {
  issuer,
  subject,
  principalType,
  sourceOrganizationId,
  authenticationContext
}

accessContext = {
  actor,
  verifiedPrincipal,
  targetTenantId,
  effectiveGrantId
}
```

`sourceOrganizationId` must be established through configured and verified mechanisms. Headers, URL parameters, and user-entered input must never turn into verified identity attributes on their own.

## 3. Trust is only part of the allow decision

Tenant B may accept authentication outcomes from an identity provider associated with tenant A. That answers "does B accept this identity proof?" The remaining decision is "what is this principal allowed to do with which resources of B?"

A conceptual rule can be expressed as:

```text
ALLOW = validAuthentication
    AND acceptedExternalIdentity
    AND applicableOrganizationPolicies
    AND activeTargetGrant
    AND permittedActionAndResource
    AND satisfiedAccessConditions
```

Conditions must be evaluated in the exact target tenant context. Missing a grant, failing to determine the resource tenant, or failing to verify a required condition must result in denial.

Three distinct layers are easily confused:

1. **Authentication trust:** accepting an issuer, proof type, authentication strength, or certain signals from an external organization.
2. **Admission:** allowing an external organization, user set, or application to enter a collaboration relationship.
3. **Authorization:** granting specific permissions on the target tenant's resources.

For example, Minh An trusting Bac Hai's MFA claim does not mean every Bac Hai employee can read Minh An's documents. Only the auditor holding a matching grant gets access, and Minh An can still enforce additional requirements under its own policy.

In Microsoft Entra, outbound settings govern organizational users accessing external resources, inbound settings govern external users entering organizational resources, and inbound trust can accept certain MFA and device claims. That is a specific product's breakdown; align with the collaboration model when configuring it, rather than forcing that exact mechanism onto every SaaS application. [Microsoft Learn: Cross-tenant access overview](https://learn.microsoft.com/en-us/entra/external-id/cross-tenant-access-overview/).

The A → B relationship is directional. B admitting A's users does not automatically permit B's users to access A, and A → B plus B → C does not create A → C access. Every traversal across a new boundary requires its own basis.

## 4. Choosing an authorization model for collaboration needs

| Model | Representation | What to control |
|---|---|---|
| Guest or external membership | Target tenant creates a representation and assigns local roles | Sponsor, guest status, roles, and lifecycle |
| Resource-level sharing | Grant bound to a specific document, project, or object set | Prevent privilege expansion to the whole tenant |
| Scoped external role | Role owned by target tenant, constrained to a specific scope | Avoid directly mapping source admin roles |
| Workload integration | Application or service principal granted access to target tenant | Audience, credentials, app permissions, and tenant binding |

A user may hold memberships across multiple tenants. When they select a tenant in the UI, the system must establish or re-verify the permission context for that tenant. A `project-editor` permission at A must not operate as `project-editor` at B merely because the role names match.

If A's resource is allowed to appear in B's workspace, explicitly model sharing permissions, the owning tenant, and the consuming tenant. Never alter `resource.tenant_id` to B just to bypass a tenant filter. Granting view access and transferring ownership are two different business operations.

For multi-customer managed service providers, a central operations account also needs separate grants per customer. Platform administration, if it exists at all, must be designed as a dedicated privileged path with approval and auditing, never hidden inside a "skip tenant check" branch.

## 5. Designing an informative grant

A grant should answer who is authorized, who approved it, where the permissions apply, and when it expires. The example below is an illustrative application schema, not a configuration format of a specific IAM provider:

```yaml
grantId: grant-482
targetTenantId: minh-an
externalPrincipal:
  issuer: https://id.bac-hai.example
  subject: user-93
  sourceOrganizationId: bac-hai
principalType: HUMAN
permissions:
  - document:read
resourceScope:
  type: PROJECT
  id: audit-2027
validFrom: 2027-01-10T00:00:00Z
expiresAt: 2027-02-10T00:00:00Z
requirements:
  authenticationProfile: partner-auditor-mfa
sponsorId: employee-17
approvedBy: security-approver-6
status: ACTIVE
```

The name `partner-auditor-mfa` references an application-managed policy; it is not a standard value carrying intrinsic meaning inside a token. The enforcement point must know which evidence satisfies the policy, which issuer may assert that evidence, and when step-up authentication is required.

Grants should be tied to a specific principal or a clearly managed set of principals. Granting to groups simplifies operations, but requires knowing who may alter group membership and how changes propagate into active access.

Do not grant `tenant-admin` just so an auditor can download reports. For read needs, restrict by project, action, and time window. Sensitive permissions such as editing IAM config, creating API keys, inviting users, or re-sharing must be evaluated separately.

If both local roles and grants participate in decisions, define how they combine: which permissions are additive, which conditions are mandatory, and whether explicit deny takes precedence. One broad grant must not inadvertently disable a target tenant's deny policy.

## 6. Access flow from login to resource

```mermaid
sequenceDiagram
    participant U as Bac Hai User
    participant I as Accepted Identity System
    participant A as Application/API
    participant P as Minh An Policy & Grants
    participant D as Minh An Data Store
    U->>I: Authenticate via configured flow
    I-->>U: Proof/token for appropriate context
    U->>A: Request to read document in Minh An tenant
    A->>A: Verify token and normalize principal
    A->>P: Check relationship, grant, action, scope, conditions
    P-->>A: Permit or Deny
    alt Permit
        A->>D: Query with verified tenant and scope
        D-->>A: Document in right tenant, right scope
        A-->>U: Permitted result
    else Deny
        A-->>U: Deny per response policy
    end
```

At the API, a valid signature is only one part of token verification. Check accepted issuer, audience for the API, expiration, token type, and constraints of the protocol in use. Never use an ID token as an API access token just because both can share the JWT format.

RFC 8725 specifies validating issuer/subject and audience to avoid accepting JWTs in the wrong context. That forms the baseline for token verification; cross-tenant authorization still requires application policy. [RFC 8725, Sections 3.8 and 3.9](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8).

Never extract an issuer from an unverified token and arbitrarily fetch metadata or keys from that address. The verifier must use a controlled registry or discovery mechanism that binds the issuer to approved keys and configuration.

A path like `/tenants/minh-an/documents/doc-41` is only a client request. The API must verify the caller has authority in `minh-an`, then retrieve the document within that exact tenant. An unguessable UUID does not replace authorization checks.

## 7. Backend enforcement example

The following Java-style pseudocode illustrates where checks belong. Types and services represent hypothetical application components; this is not runnable library code.

```java
DocumentView readDocument(
        String bearerToken,
        TenantId requestedTenant,
        DocumentId documentId,
        Instant now) {

    // Verifier validates token against trusted configuration, not just decoding JWT.
    VerifiedPrincipal principal = tokenVerifier.verifyForThisApi(bearerToken);

    // Request tenant must resolve to an active tenant in the system.
    Tenant target = tenantRegistry.requireActive(requestedTenant);

    ExternalRelationship relationship = relationships.requireActive(
            principal.sourceOrganizationId(), target.id());
    organizationPolicy.requireAccessAllowed(principal, target, relationship);

    // Query document solely within target tenant, never globally.
    Document document = documents.findByTenantAndId(target.id(), documentId)
            .orElseThrow(NotFound::new);

    CrossTenantGrant grant = grants.requireApplicable(
            principal.stableKey(), target.id(), "document:read",
            document.projectId());

    grant.requireActiveAt(now);
    authenticationPolicy.requireSatisfied(principal, grant.requirements());
    resourcePolicy.requireAllowed(principal, grant, document, "document:read");

    audit.recordPermit(principal, target, grant, document.id());
    return document.toView();
}
```

Denial paths must also emit events through a common mechanism rather than logging only successes. The API may choose to return `404` for out-of-scope resources to limit existence disclosure, or `403` in suitable contexts; internal logs must still distinguish the cause.

An illustrative query pattern for a system where a project belongs to a single tenant:

```sql
SELECT id, tenant_id, project_id, title
FROM document
WHERE tenant_id = :verified_target_tenant
  AND project_id = :authorized_project
  AND id = :document_id;
```

`:verified_target_tenant` and `:authorized_project` must be bound to the verified authorization decision. Never accept a client-submitted project list as the authorized scope. Even a tenant-filtered query is insufficient if the caller is not permitted to access that tenant.

For data updates, enforce tenant and scope constraints directly within the write operation, check affected row counts, and avoid gaps between permission check and mutation. If data or permissions can change concurrently, apply versioning, transactions, or conditional checks appropriate to business requirements.

## 8. Tenant switching, caches, and background tasks

Cross-tenant access commonly breaks where stale context is reused.

**UI tenant switching.** After switching from A to B, the UI must refresh data and corresponding permissions. The backend still evaluates every request against the verified target tenant; never trust that the user selected the right tenant because the UI displays B's name.

**Authorization decision caching.** A key containing only `userId` and `action` can carry A's permissions into B. A proper key must reflect the normalized principal, target tenant, action, resource scope, and policy attributes that alter decisions. Grant/policy versions can be combined with short TTLs and invalidation. Cache TTLs must never keep an expired grant effective.

**Data caching.** A key like `document:41` easily collides when IDs are unique only within a tenant. Cache keys and every read layer must preserve tenant context. Even CDNs or pre-signed download URLs require appropriate scope and expiration; revoking a grant does not automatically invalidate issued URLs if the storage layer does not support it.

**Queues and background tasks.** An export job must carry the target tenant, principal/actor identifiers, job scope, and grant reference established from a verified request. Consumers must not blindly trust this data from an arbitrary source. Under models requiring permissions to remain valid at execution time, background workers must re-check the grant when running rather than relying on permissions held at enqueue time.

When one process handles multiple tenants sequentially, pass context explicitly and clear context after each unit of work. Tenant state in globals, thread-locals, or connection pools can cause subsequent requests to inherit the wrong tenant if mismanaged.

## 9. Distinguishing user permissions from workload permissions

A partner application reading reports on a schedule may use a dedicated workload identity instead of a user account with stored passwords.

Two patterns must be distinguished:

- **App-only:** the application accesses using permissions granted to itself at the target tenant. No user is present during individual calls.
- **Delegated:** the application acts on behalf of a user. The relationship among the application actor, the user, and effective permissions must be preserved.

With delegated access, application permissions must not implicitly elevate beyond the user or target grant when the authorization model requires that intersection. With app-only access, never fabricate a user context to pass checks meant for human users.

Workload grants should be bound to a verified application identity, customer tenant, target API, and specific action set. A single credential usable across multiple customers widens blast radius if leaked; risk can be reduced via separate identities or credentials, narrow permissions, and per-customer revocation.

Never forward an access token meant for API A to API B simply because both APIs share a provider. If token exchange or on-behalf-of flows are required, use configured mechanisms and verify audience, subject, actor, and scope at each hop. Onward delegation rights must also be explicitly granted.

## 10. Lifecycle and permission revocation

A cross-tenant access provisioning workflow may include these steps:

1. Verify the partner and business need; identify the target tenant, principal, and accountable sponsor.
2. Approve permissions with explicit scope and expiration; check admission criteria for the external identity.
3. Provision the guest or grant per chosen model; test one permitted case and one denied case.
4. Monitor usage, conduct periodic access reviews, and handle staff, project, or contract changes.
5. Upon completion, revoke the grant, stop derived privileges, and verify revocation took effect.

Do not treat deleting a user in the source organization as proof that every permission in the target organization has disappeared. Guest accounts, local memberships, application sessions, and issued tokens have independent lifecycles. Even when identity synchronization is deployed, understand its propagation lag and revocation scope.

Revoking a grant requires checking remaining access paths: login sessions, access tokens, refresh tokens, decision caches, queued jobs, derived API keys, and share links. Not every system can immediately revoke self-contained access tokens; know the remaining validity window and choose appropriate mitigations such as online grant checks, short token lifetimes, or supported session controls.

Once documents have been downloaded, revoking future access cannot erase copies already outside the system. Distinguish access control from data-usage governance and information-sharing agreements.

For partner-wide suspension, the target tenant needs the ability to block a partner relationship or associated grants while preserving internal accounts required for operations and recovery. Suspension operations should have an accountable actor, reason, and audit trail.

## 11. Auditing and test cases to verify

An access event should answer: who acted, originating from which organization, accessing which tenant, under which grant, and why it was permitted or denied.

Illustrative event example:

```json
{
  "event": "cross_tenant_access",
  "requestId": "req-702",
  "principalId": "external-principal-93",
  "sourceOrganizationId": "bac-hai",
  "actorId": "reporting-client-8",
  "targetTenantId": "minh-an",
  "resourceId": "doc-41",
  "action": "document:read",
  "grantId": "grant-482",
  "decision": "DENY",
  "reason": "GRANT_EXPIRED",
  "policyVersion": "v19"
}
```

Never log raw access tokens, refresh tokens, passwords, or application secrets. For identifiers and resource names, log only what is necessary and apply appropriate log-reading permissions and retention periods.

| Scenario | Expected outcome |
|---|---|
| Correct principal, target tenant, resource, and active grant | Allowed per granted permissions |
| Keep token but modify target tenant in URL | Re-evaluate access; deny if no matching grant exists |
| Keep target tenant but swap document ID to another tenant | Does not return another tenant's data |
| Same subject under a different issuer | Not treated as the same principal without verified linking |
| Admin role in home tenant but read-only grant in target tenant | Read-only within grant scope |
| Validly signed token with audience not meant for this API | Reject token |
| Grant revoked while cache remains populated | Blocked within designed revocation mechanism and lag limits |
| Job created before grant expired, runs after expiration | Apply defined re-check rule; do not blindly keep stale permission |
| Source org sends MFA claim without established inbound trust | Do not consider target tenant MFA requirement satisfied |
| A → B and B → C permissions exist | Do not infer A → C permission |
| Partner is suspended | Access paths within suspension scope are blocked and audited |

Verify APIs, file downloads, search, exports, caches, and background tasks alike. Proper tenant filtering on a list page does not prove detail retrieval or report download endpoints enforce permissions properly.

## 12. Key takeaways

Cross-tenant access requires simultaneously identifying a verified identity, the resource-owning tenant, and specific permissions accepted by the resource side. Authentication trust enables using external identities; target-tenant grants and policies determine access scope.

A sound design preserves tenant context from token verification, principal resolution, and grant checks down to data queries, caches, and background jobs. Grants with accountable owners, clear conditions, expiration dates, and verifiable revocation paths enable cross-organization collaboration while upholding least privilege.
