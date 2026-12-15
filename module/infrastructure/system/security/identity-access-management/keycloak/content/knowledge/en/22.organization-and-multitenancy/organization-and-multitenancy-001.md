# Choosing Multiple Realms or Multiple Organizations in One Realm

When building a platform serving multiple customers or partners, the first question should not be "how many realms to create", but rather "what must be independent between tenants". Identity, login policies, signing keys, administration, SSO experience, and business data may require different levels of isolation.

Keycloak provides a realm as a dedicated identity management space. Within a realm, the **Organizations** feature supports modeling organizations, membership, onboarding, and login context for B2B use cases. These two approaches address related needs but do not establish the same boundaries.

This lesson uses an example of a learning platform serving customers `Acme` and `Globex`. The Organizations capabilities section references the [Keycloak 26.8.2 documentation](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_organizations); when implementing, verify against the exact version in use because organization, group, and administration features have changed across releases. The content applies across platforms and does not depend on Java or Spring.

## 1. Tenant Is a Product Concept Before It Is a Keycloak Configuration

A tenant can be a paying customer, an enterprise, an operating unit, or a data domain within the product. Not every tenant is required to correspond one-to-one with a realm or an organization.

For example, an enterprise may have multiple units that all log in through a single IdP while using different data partitions. Conversely, a consultant may collaborate with multiple enterprises using a single personal account.

It is necessary to define clearly:

| Aspect | Design Question |
|---|---|
| Identity | Does one person have a single account across multiple tenants or separate accounts per tenant? |
| Authentication | To what extent do passwords, MFA, and IdPs need to be independent? |
| Authorization | Do the permissions of the same person differ across tenants? |
| Administration | Are customers allowed to manage members, login configuration, or the entire identity space? |
| Data | How do APIs, databases, files, and background jobs isolate tenants? |
| Operations | Are dedicated infrastructure, upgrade schedules, or deployment regions required? |

The realm-versus-organization decision only solves part of this picture. It does not automatically add a tenant condition to every data query in the application.

## 2. Multiple Realms: Separating Identity Spaces and Configurations

With the realm-per-tenant model:

```text
Keycloak deployment
├── realm acme
│   ├── users / clients / roles / groups
│   ├── login and IdP configuration
│   └── realm issuer, keys, and administration
└── realm globex
    ├── users / clients / roles / groups
    ├── login and IdP configuration
    └── realm issuer, keys, and administration
```

Example issuers:

```text
https://identity.example.org/realms/acme
https://identity.example.org/realms/globex
```

A realm manages its set of users, credentials, roles, groups, and related configurations. Different realms are separate identity spaces according to the Keycloak model. See [core concepts and terms](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_core_concepts_and_terms).

### 2.1. Strengths of the Realm Boundary

Each tenant can have its own client registrations, mappers, login policies, keys, and realm administration according to product capabilities. Changing a client or policy in the Acme realm is not editing the same configuration object as in the Globex realm.

The application recognizes different issuers and can map each trusted issuer to a tenant. An administrator granted permissions in one realm is not implicitly an administrator of another realm; server-level or master realm permissions must still be controlled.

This model fits when customers require a dedicated identity space with many independent configurations, or when user and client lifecycles differ significantly between tenants.

### 2.2. Costs to Accept

If the same suite of applications serves 500 realms, client registrations, mappers, policies, and callbacks must be managed across 500 configuration spaces. Automation, configuration versioning, and drift detection must be in place.

Realms also create multiple issuers, metadata endpoints, and key sets for APIs to accept. The system must manage trusted source lists, JWKS caching, and tenant mapping rules rather than enabling acceptance of any incoming issuer.

There is no single maximum number of realms suitable for every system. Login load, client count, user count, operational practices, and topology affect actual capacity; measure with a representative workload instead of choosing an architecture based on an arbitrary threshold.

### 2.3. A Realm Is Not Equivalent to an Independent Deployment

Two realms running on the same Keycloak cluster may still share processes, compute resources, databases, networks, and operations teams. An infrastructure incident or server-level administrative privilege can still affect multiple realms.

If the requirement is a separate Keycloak version, separate upgrade schedule, dedicated resources, or a separate infrastructure boundary, merely separating realms is usually insufficient. Deployment, data, and operational permissions must be evaluated accordingly.

## 3. Multiple Organizations in One Realm: Sharing an Identity Foundation

With a shared realm:

```text
realm learning-b2b
├── shared clients and realm policies
├── users in the realm identity space
├── organization acme
│   └── membership and applicable organization configuration
└── organization globex
    └── membership and applicable organization configuration
```

The shared issuer can be:

```text
https://identity.example.org/realms/learning-b2b
```

An Organization links realm users to one or more organizations depending on version capabilities, supporting onboarding, IdPs, and organization context. It helps represent B2B relationships without requiring the entire set of clients and realm configurations to be recreated for each customer.

### 3.1. What Is Shared

Organizations within the same realm share the realm space and issuer. They do not have a separate per-organization realm signing key set by default. Realm configurations that lack a per-organization override mechanism remain shared.

A configuration error at the shared layer, such as a client mapper or realm policy, can affect multiple organizations. Blast radius must be evaluated based on actual configuration, not on whether the UI lists organizations separately.

### 3.2. What Can Be Organization-Specific

The Organizations feature supports configurations and workflows tied to an organization, such as membership, domains, onboarding, IdP linking, and organization metadata. Newer versions also include capabilities related to organization groups and organization-scoped administration.

One should not conclude that "each organization cannot have its own IdP" or "separate administration strictly requires creating a realm" without checking the deployed version and requirement scope. However, these per-organization capabilities do not turn an organization into a full realm with every setting independent.

For different MFA or login condition requirements, check the actual flow/organization context configuration capabilities. If completely independent realm policies are required, do not assume every difference can be represented by an organization attribute.

### 3.3. Accounts Participating in Multiple Organizations

A realm user can have relationships with multiple organizations depending on the deployed model. This fits consultants working for multiple customers without needing completely separate local accounts.

The application must still select the correct permission context. Having administrative permissions in Acme does not mean having administrative permissions in Globex, even though the user subject is the same.

## 4. Comparison Across Boundaries

| Criterion | Multiple Realms | Multiple Organizations in One Realm |
|---|---|---|
| Issuer | Each realm has its own issuer | Shared realm issuer |
| Account space | Separated by realm | Users belong to a shared realm space, with organization memberships |
| Clients and mappers | Managed separately in each realm | Usually shared; organization context can be designed on top |
| Realm signing keys | Configured per realm | Shared realm key boundary |
| Authentication policies | Independent realm configuration space | Shared foundation; differences depend on supported organization/flow mechanisms |
| Tenant switching | Can switch issuer and realm transaction/session | Usually keeps issuer, switches organization context by design |
| Administration | Can separate realm administration | Requires organization permissions configured and verified with proper scope |
| Automation | Many configuration copies to synchronize | Fewer realm configuration copies, but more complex tenant context |
| Infrastructure incidents | Can still be shared if on the same deployment | Usually shares the same deployment and realm |
| Application data isolation | APIs and data layer must still enforce | APIs and data layer must still enforce |

This is an architectural comparison, not a guarantee that every feature in either column behaves identically across all versions.

## 5. SSO and User Identification Change by Model

### 5.1. One Person in Two Realms

Suppose Lan works with both Acme and Globex. With two realms, application identity must distinguish:

```text
(issuer acme, Lan's subject in acme)
(issuer globex, Lan's subject in globex)
```

Having the same email is not sufficient proof that these are the same account eligible for automatic merging. If the product requires a global profile, verified identity linking and separate lifecycle management must be designed.

An SSO session in one realm is not automatically the same local session in another realm. Two realms can broker to the same external IdP and thereby provide a smoother login experience, but their tokens and configuration spaces remain distinct.

### 5.2. One Person in Two Organizations

In a shared realm, Lan can keep the same issuer/subject pair while working across multiple organizations. Membership and permissions are evaluated according to the organization currently being operated on.

A "Switch to Globex" button must not merely change the UI theme or set an `X-Tenant: globex` header. The application needs to obtain the appropriate context, verify that Lan is an authorized member, and apply Globex permissions to the new request.

If a token was obtained for a specific organization, ensure that switching organizations does not continue using stale permission evidence from the wrong context. If a token contains multiple organizations, the API must likewise not default to merging all permissions into a single shared permission set.

## 6. Tokens and APIs Must Maintain the Tenant Binding

### 6.1. Multiple Realms: The Issuer Must Match the Target Tenant

Suppose the API trusts both the Acme and Globex issuers. A validly signed Acme token is not implicitly allowed to read data at route `/tenants/globex/courses`.

The API needs to match the token against a trusted tenant configuration table:

```text
Tenant acme   -> issuer registered for acme
Tenant globex -> issuer registered for globex
```

Depending on the architecture, it may also be necessary to validate the client, audience, grant, and permissions. Do not simply check "is the issuer in some allowlist" and ignore its relationship to the resource's tenant.

Likewise, do not read an arbitrary issuer from the request and dynamically fetch its discovery metadata. Trusted sources must be registered or onboarded through a controlled process.

### 6.2. Organization Claims Are Input Data, Not an Automatic Data Filter

In the organization model, Keycloak can include organization information in the token when the client requests the appropriate scope and mappers are configured. Illustrative claim excerpt:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    }
  }
}
```

Do not assume the claim always includes the ID or all attributes: their inclusion depends on mappers and configuration. Scope forms such as `organization`, `organization:<alias>`, or `organization:*` serve different context requirements. See [Mapping organization claims](https://www.keycloak.org/docs/26.8.1/server_admin/#_mapping_organization_claims).

After verifying the access token, the API maps the organization to a business tenant using explicit rules. A display name or an arbitrary string sent by the caller should not become an access control key by itself.

A conceptual verification flow:

```text
identity = verifyAccessToken(request.token)
tenant = resolveRequestedTenant(request)

requireTenantIsKnownAndActive(tenant)
requireIdentityIsAllowedInTenant(identity, tenant)
requirePermissionWithinTenant(identity, tenant, action, resource)

executeDataOperationWithTenantConstraint(tenant, resource)
```

This pseudocode does not assume all information is present in the token. The system needs to choose the appropriate data source and freshness for each condition.

### 6.3. Data Constraints Are Still Required at the Application Layer

Parameterized query example:

```sql
SELECT id, title
FROM courses
WHERE tenant_id = :authorized_tenant_id
  AND id = :course_id;
```

`:authorized_tenant_id` must be the authorized tenant, not a raw value from the request. For writes, background jobs, search indexes, caches, or file storage, corresponding constraints must also be maintained.

Organization membership does not automatically add this SQL condition. Separate realms also do not automatically prevent an API from using a shared connection or querying the wrong tenant.

## 7. User Permissions and Administrative Permissions Are Two Different Layers

Someone with a business role `tenant-admin` in the product is not necessarily permitted to call the Keycloak Admin REST API. Conversely, Keycloak administrative permissions can be far broader than permissions in the customer UI.

### 7.1. When Using Separate Realms

Appropriate administrative permissions can be granted within the customer's realm. However, do not grant broad master/server permissions just so customers can self-manage members.

Even within a single realm, `realm-admin` is a very powerful permission. If the need is only to invite or disable a subset of users, evaluate narrower permission scopes instead of granting full realm administration by default.

### 7.2. When Using Organizations in a Shared Realm

Check to what extent the deployed version supports delegated organization administration and which operations are covered. Keycloak has added Organizations to its fine-grained admin permissions mechanism; the [FGAP for Organizations introduction](https://www.keycloak.org/2026/05/org-fgap) explains the goal of scoping permissions per organization.

Do not assume a role named `manage-organizations` only applies to the organization of which the recipient is a member. Broad administrative roles and per-resource permissions are different mechanisms; verify the actual scope in both the Admin Console and the API.

If building a tenant admin portal backed by a service account, the backend must verify which organizations the administrator is allowed to act on before exercising its privileged credentials. Do not let the caller pick an organization ID and have the backend forward the administrative request verbatim.

### 7.3. Roles Must Carry Proper Context

A role name `admin` does not sufficiently represent the tenant. In the realm model, the issuer helps distinguish spaces; in the organization model, it is necessary to preserve which organization a permission belongs to according to the designed token structure or permission source.

Per-organization group/role capabilities and mappers depend on the version. Do not assume organization groups can replace every type of group or be used in every policy engine. When evaluating architecture, verify the actual mechanism rather than relying on feature names.

## 8. Organization and Account Lifecycles Can Determine the Choice

When a customer leaves the platform, determine what actions must happen:

- Block access to tenant data.
- Revoke memberships, invitations, and administrative permissions.
- Handle sessions, tokens, and caches according to freshness requirements.
- Retain or delete the account if that person still works with other tenants.
- Clean up business data, integrations, and mappings according to product policy.

In the organization model, understand Keycloak's distinction between managed and unmanaged members. How a user is onboarded can affect whether the account exists independently of the organization or is bound to the organization's lifecycle. Do not perform bulk deletions based on the assumption that "removing membership always only drops a link".

In the realm model, deleting a realm is also a broad-scope operation: accounts, clients, and identity configurations inside it can be affected. Do not use this operation as a way to temporarily suspend a subscription if the actual workflow requires recovery or history retention.

In both models, disabling a tenant in the product should have an explicit business access control point. Do not rely solely on waiting for all old tokens to expire if access prevention needs to take effect sooner.

## 9. Operations and Blast Radius

### 9.1. Multiple Realms Require Managing Configuration Like a Product Fleet

Maintain templates and versioning for shared components: clients, scopes, mappers, flows, roles, and required policies. Track which realm has received which version and how intentional exceptions are handled.

A single redirect URI change for a shared application may require updating many realms. If only a subset is updated, login failures will appear per customer and be hard to catch from a single generic test.

Adding a realm also requires an onboarding process for the issuer across APIs, gateways, and observability systems. Removing a realm must remove the corresponding trust entries when no longer needed, avoiding orphaned configurations.

### 9.2. One Realm with Multiple Organizations Requires Controlling Shared Changes

Shared configuration reduces repetition, but a bad mapper or modified shared flow can impact many customers immediately. Verify against different organization profiles before rolling out changes.

Caches must include tenant context in the key whenever data or decisions depend on the tenant. A cache keyed solely by subject can cause Acme's permissions to be reused erroneously when the user switches to Globex.

Heavy load from one organization can affect other organizations if resources are shared without proper controls. Separating organizations does not automatically create independent CPU, connection, or rate-limit quotas.

### 9.3. Tenant-Aware Observability Without Exposing Data

Logs should correlate issuer, subject, business tenant, organization/realm mapping, and relevant authorization outcomes. This data helps distinguish platform-wide configuration errors from customer-specific errors.

Do not log raw tokens or all organization attributes by default. If attaching tenant identifiers to metrics, evaluate cardinality and how observability data is filtered by operations team permissions.

## 10. Three Selection Scenarios

### 10.1. Shared-Product SaaS Where Users Collaborate Across Multiple Customers

Customers use the same application with a mostly shared login experience; a single person needs to participate in multiple organizations with context-dependent permissions.

Organizations in one realm is worth evaluating because it reduces identity configuration duplication and supports shared-account membership relationships. Prerequisites are that APIs maintain proper tenant context, organization administration is scoped, and any differences are supported by the deployed version's features.

### 10.2. Customers Requiring Independent Identity Spaces

Each customer needs to manage its own clients, keys, realm policies, and account lifecycles, with a level of independence beyond per-organization configuration.

Multiple realms are better suited to represent those spaces. Budget for automation, multi-issuer handling, and the user experience for individuals participating in multiple realms.

If separate infrastructure or upgrade schedules are also required, evaluate separate deployments rather than stopping at realm separation.

### 10.3. Hybrid Model

One group of customers shares a realm using Organizations; certain customers with special requirements use dedicated realms or dedicated deployments. This approach can serve multiple segments but increases the number of integration paths.

The application needs a unified tenant configuration layer, such as mapping a tenant to its issuer, client/audience, and organization context where applicable. Do not scatter customer-name exceptions throughout business logic.

The hybrid model only makes sense when the operations team is ready to maintain multiple onboarding, verification, and incident-response paths; it is not a free way to get the benefits of both models.

## 11. Recording Architecture Decisions Using Verifiable Criteria

A decision record should capture:

```text
Tenant unit in the product:
Chosen model: multiple realms / organizations / hybrid
Identity and issuer boundary:
Configurations customers can self-manage:
Differential requirements for login and IdPs:
How users participate in multiple tenants:
Permission source and tenant context at the API:
How access is blocked after revocation:
Required infrastructure isolation level:
Verified Keycloak version and features:
Accepted limitations:
```

Do not choose solely based on customer count or the claim that "Organizations is lighter". Verify the scenarios that determine fit:

1. One person in two tenants with different permissions.
2. A tenant A token used to call tenant B resources.
3. A tenant A administrator attempting to view or edit tenant B through both UI and API.
4. Changing a policy or IdP for one customer and observing the blast radius.
5. Revoking membership, disabling a tenant, or deleting an organization while the user retains other relationships.
6. Warm caches, multiple replicas, and old tokens still valid after permission changes.
7. Restoring configuration or migrating a tenant to a different model.

## 12. Preparing a Migration Path When Requirements Change

Whichever model is chosen, use a stable business tenant ID and store the mapping to the realm or organization rather than using the configuration name directly as the core data key.

Migrating from an organization to a dedicated realm usually changes the issuer and may change the subject, client, session, and permission structure. Do not merge accounts solely by email, and do not assume existing credentials or sessions transfer verbatim to the new space.

A plan is needed for verified identity linking, updating API trust sources, updating data mappings, verifying permissions, and handling rollback. A transition period allowing two issuers in parallel must still enforce tenant bindings; it must not turn into broad acceptance of any token during migration.

Choose multiple realms when independent identity configuration boundaries are needed. Choose Organizations when B2B relationships and a shared identity foundation fit verified requirements. In both cases, multi-tenant protection is only complete when identity, permission context, data, and operations all enforce the product's boundaries.