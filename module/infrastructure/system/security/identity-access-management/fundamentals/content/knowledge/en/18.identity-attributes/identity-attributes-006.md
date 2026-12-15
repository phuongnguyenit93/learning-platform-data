# Tenant attribute

## 1. What is a tenant attribute?

A **tenant attribute** is an attribute used to represent the organizational scope or customer space that an identity, membership relationship, resource, or request is bound to. In a SaaS application, a tenant can be a customer company, a workspace, or an independently administered usage unit according to the application's design.

For example, an invoicing platform serves two customers:

~~~text
Tenant T-A: An Phu Company
Tenant T-B: Binh Minh Company
~~~

Alice may be invited to join both tenants. When Alice requests to read an invoice, the system needs to know not only "is this Alice?" but also:

- Which tenant is Alice operating in?
- Does Alice have an active membership in that tenant?
- In which tenant were the permissions under evaluation granted?
- Does the target invoice belong to that exact scope?

A `tenantId` field has security value only when the system clearly defines its meaning, issuing source, verification method, and enforcement mechanism.

In IAM, the tenant attribute connects identity with account management, RBAC/ABAC, SSO, membership provisioning, workload identity, and auditing. It helps establish permission boundaries; it does not replace the entire authorization policy by itself.

After this lesson, learners can:

1. Distinguish an identity provider's tenant from an application's business tenant.
2. Model users participating in multiple tenants without mixing permissions.
3. Distinguish client-selected tenant from server-verified tenant context.
4. Propagate and enforce tenant context across APIs, data stores, and background jobs.
5. Test cross-tenant access, membership changes, and context leakage.

## 2. "Tenant" does not always refer to the same kind of boundary

### 2.1. Common meanings

| Concept | Possible meaning in a design | Example |
| --- | --- | --- |
| Identity provider tenant | Directory or management scope at an identity provider | A Microsoft Entra tenant |
| Application tenant | Customer/workspace scope managed by the application | `T-A` in the invoicing platform |
| Resource tenant | Tenant owning a business resource | Invoice `INV-7` belongs to `T-A` |
| Active tenant | Tenant selected and verified for the current operation | Alice is working in `T-B` |
| Home organization | Origin organization of an account in a federated identity model | The company employing Alice |
| Infrastructure partition | Deployment or storage unit | A database, schema, or cluster |

These concepts can map one-to-one, but there is no reason to assume they always coincide.

One application tenant may allow users from multiple identity providers. Conversely, multiple application tenants may share one login provider. One database cluster may also store multiple tenants.

Therefore, before using an attribute named `tenant`, ask: "Whose system's tenant and which object's tenant is this?"

### 2.2. A tenant is not necessarily a legal entity or billing unit

One enterprise may have multiple independent workspaces. One tenant may include external collaborators outside the enterprise. Subscription plans, storage regions, and departments are not necessarily tenants either.

Do not directly use:

~~~text
tenantId = emailDomain
tenantId = department
tenantId = billingAccountName
~~~

unless the business model genuinely defines and enforces the corresponding relationship.

Even when an application uses domain names for organization discovery at login, that domain remains only a routing hint. Determining identity, membership, and permissions must follow the system's trust contract.

## 3. A user can belong to multiple tenants

### 3.1. Avoid a "one user has one tenant" model when business needs differ

Suppose:

~~~text
Alice:
    T-A -> ADMIN
    T-B -> VIEWER

Bob:
    T-A -> VIEWER
~~~

If you store only:

~~~text
user.role = ADMIN
user.tenantId = T-A
~~~

and then change `user.tenantId` to `T-B` on workspace switch, the application may keep the `ADMIN` role and accidentally grant admin rights in `T-B`.

A more suitable model for the example is:

~~~text
Subject
    subjectId

Membership
    tenantId
    subjectId
    state
    authorizationVersion

RoleBinding
    tenantId
    subjectId
    roleId
~~~

Alice's roles are resolved from membership and role bindings **within the evaluated tenant**, rather than from a global admin flag on the user profile.

### 3.2. Separate joinable tenants from the active tenant

Membership set and active tenant have different duties:

~~~text
Alice holds memberships in: {T-A, T-B}
Current request operates in: T-B
Current permissions come from: membership(Alice, T-B)
~~~

A `tenantIds` list should not automatically be interpreted as combined permissions across all tenants on every request.

For APIs reading data within one tenant, an explicit context helps avoid querying the wrong scope. If the business includes cross-tenant reporting, that must be a dedicated use case with its own policy, defining the permitted tenant set and how aggregated results are protected.

### 3.3. External identities must be mapped intentionally

In OpenID Connect, the `iss` and `sub` pair is the stable basis for identifying a user within an issuer's scope; email should not be used in place of an identity key. Emails can change or be reused. [Source: OpenID Connect Core, Section 5.7](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

The application can map:

~~~text
(externalIssuer, externalSubject)
    -> internalSubjectId
~~~

and then manage memberships via `internalSubjectId`.

If the same person appears with multiple federated identities, merging accounts must go through a separate verification workflow. Do not auto-merge merely because two accounts share an email and thereby inherit each other's memberships.

## 4. Data contract for the tenant attribute

### 4.1. Name by meaning

The following names are clearer than using a single `tenant` field everywhere:

~~~text
idpTenantId
applicationTenantId
resourceTenantId
requestedTenantId
resolvedTenantId
~~~

Not every system needs all these fields. The goal is avoiding confusion between a value used to look up login configuration and a value trusted enough to scope data.

### 4.2. Example contract for application tenant

In the lesson's hypothetical invoicing platform, one can choose the contract:

| Contract attribute | Example decision |
| --- | --- |
| Identifier | Immutable `applicationTenantId`, never reassigned to another tenant |
| Data type | Internal UUID; `T-A` and `T-B` are only readable shorthand in explanations |
| Display label | Tenant name and slug may change, never used as permission keys |
| Managing source | Application's tenant administration service |
| Status | `ACTIVE`, `SUSPENDED`, or `CLOSED` |
| Membership relation | Server-managed membership table |
| Scope per data request | Exactly one resolved tenant |
| Missing or conflicting tenant | Reject before accessing data |
| Multi-tenant access | Separate use case; never represent with an empty tenant value |

These are design choices for the example, not a standard field-naming specification applicable to all IAM systems.

### 4.3. Attributes need provenance and freshness

If a tenant attribute participates in permission decisions, you must know:

~~~text
What is the value?
Who issued or confirmed it?
Which identity/request/resource does it apply to?
When was it recorded?
Is it still valid under current policy?
~~~

A signed value is not always fresh. A membership valid yesterday may be revoked today. Data integrity and permission freshness are two distinct requirements.

## 5. Which source has authority to confirm a tenant?

### 5.1. Client-supplied tenant is a request selector

Common ways of selecting a tenant:

~~~http
GET /api/tenants/T-A/invoices
X-Tenant-Id: T-A
~~~

Or:

~~~text
an-phu.example.test
~~~

Path, header, and hostname can help route or choose a workspace. They do not prove the caller is a member of that tenant.

A semantically valid sequence is:

~~~text
Client requests tenant T-A
        ↓
Server verifies identity
        ↓
Server checks token binding and membership for T-A
        ↓
Server constructs verified tenant context
        ↓
Service uses only that context to access data
~~~

If multiple places are permitted to carry a tenant, define the canonical source and conflict-handling rules. Do not silently take the tenant from a header for queries while taking the tenant from the path for audit logging.

In this lesson's example, the path is the selector and the token is tenant-bound. If the two values do not match after mapping, the request is rejected.

### 5.2. Self-editable profile attributes are not permission evidence

A user profile containing:

~~~json
{
  "displayName": "Alice",
  "company": "An Phu",
  "tenantId": "T-A"
}
~~~

has no permission-granting value if the subject can edit `tenantId` without controls.

Separate display attributes from membership-management attributes. Changing a company name on a profile must never become a way to join a tenant or transfer data permissions.

### 5.3. Internal services also need a trust contract

If a gateway forwards `X-Resolved-Tenant` down to a service, the service needs to know who generated that header and where it could be overwritten.

Designs can protect this with service-to-service authentication, internal tokens with appropriate audience, or a controlled context-propagation mechanism. Gateways must sanitize or handle equivalent external headers under explicit rules; never let client-set headers be interpreted as internal confirmation.

An "internal" network does not make every tenant value automatically trustworthy. Services still need to bind the tenant to caller identity, service permissions, and target resources.

## 6. Tenant in tokens and identity federation

### 6.1. Do not apply one provider's claim semantics to all providers

Microsoft identity platform defines `tid` as the tenant the user is signing into; for work or school accounts, it is the immutable tenant identifier of that organization. Its documentation also requires evaluating this claim alongside other claims in authorization decisions. [Source: Microsoft — Access token claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference).

That does not mean every OIDC token has `tid`, or that every `tid` equals the business tenant key of any given application.

An example mapping could be:

~~~text
Microsoft Entra tid = E-100
        ↓ verified linking configuration
Application tenant = T-A
~~~

If an identity directory serves multiple application workspaces, the mapping needs additional information and selection policies. Do not infer an application tenant solely from a claim name.

With guest accounts or identity federation, the home organization and the accessed tenant can also differ. Use the claim meaning published by the provider rather than assuming a claim always indicates where the user is employed.

### 6.2. Verify tokens before using tenant claims

Decoding a JWT's JSON is not verifying the token. Resource servers must apply the appropriate token profile, including cryptographic verification, issuer, audience, expiration, and mandatory profile constraints.

RFC 8725 emphasizes verifying issuer/subject, audience, and using rules to distinguish JWT types to mitigate cross-context token substitution. [Source: RFC 8725, Sections 3.8–3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.8).

For an API designed to accept access tokens, do not automatically accept an ID token just because it also contains `sub` and a tenant claim.

Verification keys must belong to a trust relationship configured or discovered through a controlled process. Do not use an arbitrary issuer or key URL supplied inside an unverified token to expand the trusted issuer set.

### 6.3. Two distinct tenant-binding models

| Model | Input token/context | How tenant is selected |
| --- | --- | --- |
| Single-tenant-bound token | Token issued for `T-A` per app profile | Request for `T-B` is rejected; switching tenants requires getting the corresponding credential |
| Server-side membership selection | Credential authenticating the subject per a contract allowing this model | Server verifies membership for the chosen tenant in each required flow |

Do not mix the two models. If an endpoint requires a tenant-bound token and the tenant claim is missing, do not silently fall back to the second model to "keep things running."

A hypothetical claim excerpt for the first model:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "subject-81",
  "aud": "invoice-api",
  "app_tenant_id": "T-A",
  "membership_version": 12
}
~~~

This is only an illustrative data excerpt, not a complete or usable token. `app_tenant_id` and `membership_version` are example-defined claims; they require a contract between token issuer and API.

A token with the right tenant may still lack permission for a specific action. Under this lesson's model, the API also checks that the tenant is active, membership is active, and the corresponding permission exists.

## 7. Resolving tenant context through an explicit flow

### 7.1. Policy of the illustrative application

From this section onward, the invoicing application uses this model:

1. Access token has been verified and bound to exactly one application tenant.
2. Path contains the client-selected tenant.
3. Tenant in the path must match the tenant mapped from the token.
4. Tenant must be `ACTIVE` and membership must be `ACTIVE`.
5. Permissions come from membership within that exact tenant.
6. Resources must lie within the resolved tenant context.

In the example, `INVOICE_READ` permits reading invoices in that tenant. If an enterprise wants to restrict further by owner, department, or invoice sensitivity, those conditions must be added.

### 7.2. Do not use empty tenants to cross boundaries

The following branches are dangerous if they appear implicitly in a tenant data API:

~~~text
No tenant -> take the first tenant in the list.
Non-existent tenant -> fall back to a default tenant.
Empty tenant -> omit tenant condition from query.
role = ADMIN -> allowed to read every tenant.
~~~

An application may have a default tenant for UX convenience, yet the server must still verify membership and policy before using it. A default tenant is not a fallback path to bypass checks.

Tenant administrators and platform operators are also two distinct permission categories. Multi-tenant administrative access requires its own use cases, scope, and audits.

### 7.3. Distinguishing routing from authorization

A registry may map:

~~~text
resolvedTenantId -> database/schema/storage partition
~~~

This is a decision about where to access data. It must occur after the tenant is resolved under the trust contract, or be controlled so an unverified selector cannot open data access.

A dedicated database per tenant does not fix an application bug that picks the wrong database from a spoofed header. With shared storage, tenant conditions must be properly enforced at the query or data-control layer.

AWS also distinguishes tenant isolation from user authentication: successful authentication does not by itself prove resources are isolated across tenants. [Source: AWS — Tenant isolation](https://docs.aws.amazon.com/whitepapers/latest/saas-architecture-fundamentals/tenant-isolation.html).

## 8. Java example: creating context only after verifying relationships

The following Java 17 snippet illustrates resolving a tenant context for the single-tenant-bound token model. `VerifiedPrincipal` must be constructed by a server-side authentication component after the token has been verified and mapped to an internal identifier.

The repositories in the example are illustrative interfaces; they must not pull membership or permission facts directly from the request body.

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

final class TenantContextResolver {
    enum TenantState {
        ACTIVE, SUSPENDED, CLOSED
    }

    enum MembershipState {
        INVITED, ACTIVE, SUSPENDED, REVOKED
    }

    enum Permission {
        INVOICE_READ, INVOICE_WRITE, MEMBER_INVITE
    }

    record VerifiedPrincipal(UUID subjectId, UUID tokenTenantId) {
        VerifiedPrincipal {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(tokenTenantId);
        }
    }

    record Tenant(UUID id, TenantState state, long version) {}

    record Membership(
        UUID tenantId,
        UUID subjectId,
        MembershipState state,
        long authorizationVersion,
        Set<Permission> permissions
    ) {
        Membership {
            permissions = Set.copyOf(permissions);
        }
    }

    record ResolvedContext(
        UUID subjectId,
        UUID tenantId,
        long tenantVersion,
        long membershipVersion,
        Set<Permission> permissions
    ) {
        ResolvedContext {
            permissions = Set.copyOf(permissions);
        }
    }

    interface TenantDirectory {
        Optional<Tenant> findById(UUID tenantId);
    }

    interface MembershipDirectory {
        Optional<Membership> find(
            UUID tenantId,
            UUID subjectId
        );
    }

    static final class Denied extends RuntimeException {
        Denied(String reason) {
            super(reason);
        }
    }

    private final TenantDirectory tenants;
    private final MembershipDirectory memberships;

    TenantContextResolver(
        TenantDirectory tenants,
        MembershipDirectory memberships
    ) {
        this.tenants = Objects.requireNonNull(tenants);
        this.memberships = Objects.requireNonNull(memberships);
    }

    ResolvedContext resolve(
        VerifiedPrincipal principal,
        UUID requestedTenantId
    ) {
        if (principal == null || requestedTenantId == null) {
            throw new Denied("MISSING_TENANT_CONTEXT");
        }

        if (!requestedTenantId.equals(principal.tokenTenantId())) {
            throw new Denied("TOKEN_TENANT_MISMATCH");
        }

        Tenant tenant = tenants.findById(requestedTenantId)
            .orElseThrow(() -> new Denied("TENANT_UNAVAILABLE"));

        if (!requestedTenantId.equals(tenant.id())
                || tenant.state() != TenantState.ACTIVE) {
            throw new Denied("TENANT_UNAVAILABLE");
        }

        Membership membership = memberships.find(
            tenant.id(), principal.subjectId()
        ).orElseThrow(() -> new Denied("NO_ACTIVE_MEMBERSHIP"));

        if (!tenant.id().equals(membership.tenantId())
                || !principal.subjectId()
                    .equals(membership.subjectId())
                || membership.state() != MembershipState.ACTIVE) {
            throw new Denied("NO_ACTIVE_MEMBERSHIP");
        }

        return new ResolvedContext(
            principal.subjectId(),
            tenant.id(),
            tenant.version(),
            membership.authorizationVersion(),
            membership.permissions()
        );
    }

    static boolean canReadInvoice(
        ResolvedContext context,
        UUID invoiceTenantId
    ) {
        return context != null
            && context.tenantId().equals(invoiceTenantId)
            && context.permissions()
                .contains(Permission.INVOICE_READ);
    }
}
~~~

The example expresses several important decisions:

- Client-selected tenant must match the tenant from the verified credential.
- Tenant existence is not enough; tenant state must be permitted to serve requests.
- Membership is looked up using both tenant and subject.
- Permissions follow the retrieved membership rather than merging permissions across other tenants.
- Permission sets are copied immutably to limit accidental context mutation.
- Missing context or lack of valid relationships halts the flow before reading invoices.

This is not yet a complete authentication library. Names like `VerifiedPrincipal` or `ResolvedContext` do not create guarantees on their own; creation and usage paths of these values must be controlled in a real application.

Version numbers only record the snapshot used. If data changes after the context is created, having version fields does not make an old snapshot fresh. Services need re-check policies and consistency mechanisms appropriate to the action.

If the tenant or membership store fails, do not catch the error and create a default context. Infrastructure errors can be mapped to appropriate responses, but "unable to verify" must never turn into "permitted."

## 9. Tenant attributes on resources and in databases

### 9.1. Resources must carry their own tenant boundary

An invoice can carry:

~~~text
Invoice
    tenantId
    invoiceId
    status
    amount
~~~

If invoice IDs are only unique per tenant, `INV-7` can exist in both `T-A` and `T-B`. The logical key must include the tenant:

~~~text
(tenantId, invoiceId)
~~~

Even when `invoiceId` is globally unique, queries must still ensure the resource belongs to the tenant being authorized. ID uniqueness and access authorization are two different things.

### 9.2. Composite keys help bind relationships to the right tenant

An illustrative SQL schema, using strings to represent identifiers:

~~~sql
CREATE TABLE tenants (
    tenant_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(16) NOT NULL,
    authorization_version BIGINT NOT NULL
);

CREATE TABLE subjects (
    subject_id VARCHAR(64) PRIMARY KEY
);

CREATE TABLE memberships (
    tenant_id VARCHAR(64) NOT NULL,
    subject_id VARCHAR(64) NOT NULL,
    state VARCHAR(16) NOT NULL,
    authorization_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, subject_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id),
    FOREIGN KEY (subject_id) REFERENCES subjects(subject_id)
);

CREATE TABLE invoices (
    tenant_id VARCHAR(64) NOT NULL,
    invoice_id VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id)
);

CREATE TABLE invoice_lines (
    tenant_id VARCHAR(64) NOT NULL,
    invoice_id VARCHAR(64) NOT NULL,
    line_id VARCHAR(64) NOT NULL,
    description VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id, line_id),
    FOREIGN KEY (tenant_id, invoice_id)
        REFERENCES invoices(tenant_id, invoice_id)
);
~~~

The composite foreign key on `invoice_lines` forces invoice lines to reference an invoice in the same tenant. However, this schema does not know by itself what a caller may read; the application still needs to authorize access.

This is a minimal schema fragment to illustrate boundaries. State constraints, role/permission tables, indexes, and specific data types must be added according to the database engine and real business logic.

For custom per-tenant roles, role bindings also need to constrain to the exact tenant of the membership and role. Do not join Alice's role in `T-A` and apply the result to `T-B` membership just because `subjectId` matches.

### 9.3. Queries must receive the tenant from the resolved context

~~~sql
SELECT invoice_id, status
FROM invoices
WHERE tenant_id = :context_tenant_id
  AND invoice_id = :requested_invoice_id;
~~~

Before the query, the service must already have verified permission for the action. `context_tenant_id` comes from `ResolvedContext`; `requested_invoice_id` is request data supplied by the client.

Inserts also need tenant binding:

~~~sql
INSERT INTO invoices (tenant_id, invoice_id, status)
VALUES (:context_tenant_id, :new_invoice_id, 'DRAFT');
~~~

Do not bind the new record's `tenant_id` directly from a body field that the caller can freely edit.

When joining tables with tenant-local IDs:

~~~sql
SELECT i.invoice_id, l.line_id, l.description
FROM invoices i
JOIN invoice_lines l
  ON l.tenant_id = i.tenant_id
 AND l.invoice_id = i.invoice_id
WHERE i.tenant_id = :context_tenant_id
  AND i.invoice_id = :requested_invoice_id;
~~~

Omitting the tenant condition in the join can mix objects sharing the same local ID.

### 9.4. Data isolation does not live only in the main table

The same tenant semantics must apply to:

- Listings, search, counts, and aggregate statistics.
- Exported files, previews, and attachments.
- Search indexes or data replicas.
- Caches and intermediate computation results.
- Batch read, update, and delete paths.

If the main table filters correctly while the search endpoint returns results across all tenants, the boundary is still broken.

Data-layer mechanisms like row-level policies or separate databases can reinforce enforcement. Verify actual connection-account privileges, partition selection, and access paths that might bypass those mechanisms; do not rely merely on the name of a feature.

## 10. Switching tenants in a session and multi-tab UIs

### 10.1. Switching tenants changes the permission context

With Alice holding `ADMIN` in `T-A` and `VIEWER` in `T-B`, switching workspaces must cause subsequent requests to use `T-B`'s permissions.

In the tenant-bound token model, a flow might be:

~~~text
1. Alice requests switching to T-B.
2. Server verifies Alice still has a valid membership in T-B.
3. An authorized component issues or sets a credential appropriate for T-B.
4. Client updates context for subsequent requests.
5. API continues matching tenant selector against credential on every request.
~~~

Do not modify the `app_tenant_id` claim by decoding the JWT and replacing the string on the client. Credential issuance must belong to an authorized component and follow the system's authentication profile.

Switching tenants does not necessarily require re-entering a password in every product. Re-authentication requirements depend on the session, action sensitivity, and policy; what is mandatory in the example design is that the new context must be verified.

### 10.2. Beware of a global active tenant shared across all tabs

Suppose:

~~~text
Tab 1: Alice is editing an invoice in T-A.
Tab 2: Alice switches the UI to T-B.
Tab 1: Sends a save request, but uses the newly changed global activeTenant.
~~~

If requests do not bind resource, tenant, and credential properly, the user can operate in the wrong scope.

You can design tenant context per route and per-request credential, or use another session contract that explicitly handles multi-tab usage. In all cases, the server must verify the resource belongs to the request's verified tenant.

The UI should display the active tenant on important screens, yet display labels are not access controls. A buggy or tampered client must still be unable to exceed server limits.

## 11. Tenant and membership lifecycles

### 11.1. Two independent lifecycles

An active tenant does not mean every account that ever joined still has permissions. A membership record still stored in data also does not mean the tenant remains allowed to serve requests.

| Object | Example transition | Impact to define |
| --- | --- | --- |
| Tenant | `ACTIVE -> SUSPENDED` | Which data APIs must be blocked? |
| Tenant | `SUSPENDED -> ACTIVE` | Are all prior permissions restored? |
| Membership | `INVITED -> ACTIVE` | When does an invitation become active membership? |
| Membership | `ACTIVE -> SUSPENDED` | How long may old credentials and caches remain usable? |
| Membership | `ACTIVE -> REVOKED` | How are delegated jobs and subsequent access handled? |
| Role binding | `ADMIN -> VIEWER` | How are permission versions and cached decisions updated? |

In the Java example, only `TenantState.ACTIVE` and `MembershipState.ACTIVE` are accepted for data APIs. Tenant recovery, billing, or operational APIs may have different policies, which must be defined separately.

### 11.2. Invitations and provisioning must have authoritative sources

An invitation workflow needs to bind the invitation to the right tenant, invitee or acceptance mechanism, expiration, and intended role. The recipient must not be able to edit the tenant or escalate the role during acceptance.

With synchronization from identity management systems, connectors must be restricted to the tenants they are authorized to manage. Do not let a provisioning source for `T-A` create memberships or assign roles in `T-B` simply by sending a different tenant ID.

First-time SSO logins also need explicit join policies. "Issuer trusted to authenticate" and "all accounts from issuer join this tenant with this role" are two separate decisions.

### 11.3. Closing a tenant is not just changing a UI label

When a tenant ceases operations, sessions, memberships, jobs, webhooks, export files, workload credentials, and data may need handling per the application's operational workflow.

If a tenant is deleted and another tenant is created, do not reassign old security identifiers to the new entity. An old token, grant, or link still lingering could be interpreted as pointing to the new tenant.

Display names or slugs may be changed per product policy. However, a link using an old slug must not automatically grant access to a different tenant that later acquires the same slug.

### 11.4. Versions help detect staleness; they do not revoke permissions by themselves

A membership has `authorizationVersion = 12` when a token is issued. After a role downgrade, server data moves to `13`.

The API can compare versions if the system designs that mechanism. However, if the API does not read fresh data or a cache has not updated, the number `12` in the token remains only a snapshot.

Avoid resetting versions in ways that make old data look valid again. If deleting and recreating a membership, a membership generation ID or a version mechanism that prevents unintended reuse may be needed.

For revoking concurrently with an in-flight operation, define the effective point and consistency mechanism. A membership check at the start of a request does not guarantee subsequent permission changes block the transaction before commit.

## 12. Propagating tenant context across services and background tasks

### 12.1. Each hop must preserve context semantics

A flow can pass through multiple components:

~~~mermaid
flowchart LR
    A[Client selects tenant] --> B[API verifies credential and membership]
    B --> C[Resolved tenant context]
    C --> D[Business service]
    D --> E[Data store within tenant]
    D --> F[Job with tenant and requesting subject]
    F --> G[Worker verifies job scope]
    G --> H[Result and audit bound to right tenant]
~~~

Tenant context passed to another service must be protected per inter-service trust relationships. Receivers must verify audience, caller identity, and the scope the context is allowed to represent under the chosen mechanism.

Do not treat a plain tenant string in an HTTP header as a complete authorization mechanism.

### 12.2. Workload identity and tenant scope are two different things

A service account may be permitted to connect to a shared database. That does not mean every job run by the service account is permitted to read every tenant.

For an invoice-export job on behalf of a user, a server-created envelope might contain:

~~~json
{
  "jobId": "J-201",
  "tenantId": "T-A",
  "requestedBy": "subject-81",
  "action": "INVOICE_EXPORT",
  "selection": ["INV-7", "INV-9"]
}
~~~

The envelope must be protected against unauthorized tampering. The worker verifies the job source, tenant, selection scope, and permission rules at the execution point required by business logic.

There are two distinct job types:

| Job type | Subject and scope to evaluate |
| --- | --- |
| Executed on behalf of a user | Requester, membership, tenant, and delegated action |
| System task | Authorized workload, target tenant, and system task scope |

Do not automatically convert a user-delegated job into a system job when the requester's membership is no longer valid.

If a job runs long, specify whether permissions are evaluated at creation, at start, per batch, or before exporting results. There is no single timing choice suitable for all business cases; the choice must be stated explicitly and enforced.

Output files continue belonging to one tenant and need corresponding download policies. `jobId` or a file path is not proof of permission by itself.

### 12.3. Multi-tenant jobs must partition scope cleanly

A system task processing multiple tenants can split work into explicit units:

~~~text
Work item 1 -> tenant T-A
Work item 2 -> tenant T-B
Work item 3 -> tenant T-C
~~~

Each unit carries its own tenant, audit trail, and processing state. Never reuse a leftover tenant context from the previous loop iteration.

For multi-tenant administrative reports, the permitted tenant set must come from authoritative policies and data. Do not accept a client-sent list as though every tenant in it were authorized.

## 13. Caching, asynchronous flows, and tenant context leakage

### 13.1. Cache keys must reflect data scope

If `INV-7` exists in multiple tenants, the following cache key is incomplete:

~~~text
invoice:INV-7
~~~

Data keys must at least distinguish tenant boundaries per the identifier model:

~~~text
invoice:T-A:INV-7
invoice:T-B:INV-7
~~~

If returned content also depends on the viewer or field permissions, adding only tenant is still insufficient for safely reusing responses. You can cache underlying data and then check permissions and select fields when returning, or design response caches keyed by all factors that actually affect the outcome.

Authorization-decision caches must also distinguish subject, tenant, action, and relevant version data. Never cache `isAdmin(subject-81)` and apply it to all tenants.

### 13.2. ThreadLocal does not follow every task automatically

A `ThreadLocal` variable can hold context on the current thread, but it does not solve propagating context across executors, reactive pipelines, or callbacks.

Two errors can occur:

- The new task does not receive the tenant context.
- A pooled thread retains the previous request's context and is reused for a later request.

If using thread-bound context mechanisms, explicitly design setup, restoration, and cleanup. For asynchronous tasks, passing immutable context explicitly often makes boundaries clear.

Never use "missing context" as a signal to skip tenant filtering.

Similarly, if the database uses session variables to enforce tenant scope, connection pooling requires proper setup and reset routines. Never let a tenant A connection be used for tenant B with stale state.

### 13.3. Tracing does not replace isolation

Attaching tenant to logs or traces helps investigation. It does not automatically add a tenant predicate to queries.

When logs record `T-A` while the actual query reads `T-B`, the system both leaks data and leaves a misleading trail. Take audit data from the resolved context and execution results rather than copying unverified headers directly.

## 14. Intentional cross-tenant access

Some products have consultants, managed service providers, or operations teams working across multiple customers.

That need does not mean removing the tenant attribute. Instead, explicitly model the delegation relationship, such as:

~~~text
actor = support-17
targetTenant = T-B
allowedActions = {DIAGNOSTIC_READ}
validUntil = expiration timestamp
approvalReference = appropriate approval
~~~

Scope may be further restricted by resource, time, or purpose.

`ADMIN` permission in `T-A` does not automatically turn into support access for `T-B`. An `isInternal` flag or a special tenant named `system` should not implicitly bypass all data filters either.

For sharing resources outside a tenant, a separate policy must specify which tenant still owns the resource and what external subjects may do. Do not merge memberships, transfer resource ownership across tenants, or treat tenant checks as always skippable.

The same-tenant query examples in this lesson are policies of the illustrative application. Cross-tenant use cases need a separate explicitly defined contract, not an exception branch arbitrarily triggered by callers.

## 15. Auditing and public information

An audit event can record:

~~~text
actorSubjectId
callingWorkloadId
resolvedTenantId
resourceTenantId
action
decision
internalReason
membershipVersion
tenantVersion
requestId
occurredAt
~~~

`resolvedTenantId` shows the context accepted by the server. `resourceTenantId` helps spot resource mismatches when that information is loaded and permitted in internal audits.

You do not need to log entire access tokens to prove the tenant. Tokens, document contents, and membership lists can contain sensitive data. Audits must also be protected from unauthorized reading or tampering.

An API listing a user's tenants should disclose only tenants and metadata the user is authorized to know. An endpoint checking slugs or tenant IDs also needs an appropriate response contract; do not assume anyone knowing a tenant ID may view its member list.

Tenant IDs are often known to clients for navigation. Knowing an ID does not mean having permission. At the same time, the fact that an ID is not a password does not mean all accompanying metadata is public.

## 16. Test matrix

Prepare test data in an authorized environment:

~~~text
T-A: ACTIVE
T-B: ACTIVE
T-C: SUSPENDED

Alice:
    T-A: ACTIVE, has INVOICE_READ, INVOICE_WRITE, MEMBER_INVITE
    T-B: ACTIVE, has INVOICE_READ only

Bob:
    T-A: ACTIVE, has INVOICE_READ only

INV-7 exists in both T-A and T-B.
~~~

Cases to verify under the example's policy:

| Scenario | Expectation |
| --- | --- |
| Alice uses T-A token, selects T-A, and reads T-A invoice | Permitted if action has sufficient permissions |
| Alice uses T-A token but selects T-B | Rejected due to tenant binding mismatch |
| Alice uses T-B token and reads T-B invoice | Permitted per T-B read permission |
| Alice uses T-B token to invite T-B member | Rejected; T-A invite permission does not apply |
| Bob edits selector to T-B | Rejected; no valid context for T-B |
| Valid credential missing required claim in token-bound model | Rejected; do not silently switch models |
| Token has wrong audience or untrusted issuer | Rejected at authentication step |
| Tenant T-C is suspended | No data API context created per example policy |
| Membership transitions to REVOKED | Subsequent requests follow defined revocation policy |
| Client sends another tenant in invoice creation body | No data created outside verified tenant |
| Two tenants both have INV-7 | Queries and caches do not mix results |
| Worker receives T-A job right after processing T-B | Does not reuse T-B context |
| Request has no tenant context | Cannot read global dataset |
| Search or count endpoints | Reflect only authorized data scope |
| Alice opens two tabs in two tenants | Requests maintain right tenant/resource/credential binding |
| Delete and recreate tenant or membership | Old credentials and permissions do not become valid again |

Verify the entire execution path, not only the resolver function:

1. Endpoints read tenant from the exact documented source.
2. Repositories receive tenant from the resolved context.
3. Role permissions are not joined or cached outside tenant scope.
4. Export files and download endpoints enforce the same appropriate boundary.
5. Membership-store failures do not open permissions.
6. Rejected requests leave no unauthorized data or side effects.
7. Revocation and concurrency guarantees match committed consistency levels.

This is a matrix for learners to build tests for their own applications, not a report claiming code snippets in the document were run on a real system.

## 17. Misconceptions and practice exercise

| Misconception | More accurate understanding |
| --- | --- |
| Having `tenantId` in the request is enough | Selectors must be verified against credentials and permission relations |
| IdP tenant is always the application tenant | Requires mapping per contract between the two systems |
| Same email domain means same tenant | Joining a tenant must follow authoritative policy |
| One user has one role | Roles usually bind to membership and specific scope |
| ADMIN in tenant A is ADMIN platform-wide | Tenant admin and platform operator rights must be separated |
| Separate databases solve all isolation | Database selection and permission grants must still match tenant |
| Adding tenant to cache keys is always enough | Responses may also depend on subject and field permissions |
| Signed token means membership is always fresh | Signatures protect integrity; they do not update permission changes |
| Missing context falls back to default tenant | Use default only if contract permits and it is verified |
| Workload can read the DB so it can read all tenants | Must also check authorized job scope |

Exercise: design a project platform where users belong to multiple workspaces. One person can administer workspace A, only view workspace B, and be an external collaborator in workspace C.

Determine:

- Which tenant identifier is immutable and who manages it?
- How is an external identity pair mapped to an internal subject?
- Do roles live on the user or on membership?
- Does the API use tenant-bound tokens or server-side membership selection?
- If path, token, and body have different tenants, how does the server handle it?
- How do projects, files, caches, jobs, and audits preserve tenant context?
- When revoking membership or closing a workspace, when do old permissions expire?
- How does cross-tenant support access define its separate scope and approval?

A sufficiently clear design must describe the path from **requested tenant**, through **authoritative confirmation source**, to **verified context** and **actual accessed data**. Every place using the tenant attribute must preserve that exact meaning and boundary.
