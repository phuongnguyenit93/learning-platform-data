# Organizations and Version-Supported Membership Models

## Objective and Context

A SaaS platform can serve multiple companies within the same Keycloak realm. Each company has its own members, email domains, and identity provider; a consultant may work for multiple companies. Organizations provide a model to represent these organizational relationships within the identity platform.

However, the capabilities of Organizations have evolved across versions. One should not take UI screenshots or `latest` documentation and assume every deployed Keycloak instance has the same features, defaults, and account lifecycle behavior.

After this lesson, learners will be able to:

- Distinguish between realm user, organization, membership, and business tenant.
- Choose managed or unmanaged membership based on identity lifecycle ownership.
- Identify capabilities that must be verified against the deployed version.
- Understand how onboarding and organization context flow into tokens.
- Design tenant authorization and offboarding without relying solely on email domains or a single shared role.

The content uses general UI and protocol concepts and does not depend on Java/Spring or any specific application framework.

## 1. What Does an Organization Represent in a Realm?

Suppose there is a realm `customers` with two customers, Acme and Globex:

```text
Realm customers
├── Organization acme
│   ├── Members
│   ├── Configured email domains
│   └── Linked identity providers
└── Organization globex
    ├── Members
    ├── Configured email domains
    └── Linked identity providers
```

Concepts to keep separate:

| Concept | Role |
|---|---|
| Realm | Identity administration domain and token issuer source |
| Realm user | Identity account managed within the realm |
| Organization | Organizational entity modeled within the realm |
| Membership | Relationship between an account and an organization, with lifecycle implications |
| Business tenant | Scope of data, configuration, and permissions in the SaaS application |
| Group | Member grouping structure; realm-scoped or organization-scoped depending on version capabilities |

An organization can be mapped to a business tenant, but that is an application decision. Keycloak does not automatically partition the SaaS system's invoice tables, document stores, or queues.

Organizations sharing a realm still reside within the same issuer domain. They do not automatically have all the isolation guarantees of using separate realms. If a customer requires separate identity policies, administration, or isolation boundaries, evaluate the corresponding architectural model rather than just creating another organization.

## 2. Lock Down the Version Before Finalizing the Model

Several official milestones for reference:

| Milestone | Design Significance |
|---|---|
| Keycloak 25 | Organizations introduced as a technology preview |
| Keycloak 26.0 | Organizations became a supported feature |
| Keycloak 26.6 | Added organization groups with a dedicated group tree per organization |
| Keycloak 26.7 | Added organization administration capabilities and assigning roles to organization groups |

Release sources: [Keycloak 25.0](https://www.keycloak.org/2024/06/keycloak-2500-released.html), [Keycloak 26.0](https://www.keycloak.org/2024/10/keycloak-2600-released), [Keycloak 26.6](https://www.keycloak.org/2026/04/keycloak-2660-released), and [Keycloak 26.7](https://www.keycloak.org/2026/07/keycloak-2670-released).

This table does not mean every patch in a branch has the same bug fixes or defaults. For commercially supported distributions, also consult the documentation and support lifecycle of that exact distribution.

Deployment profiles should record:

```text
Product/distribution:
Full version and running image:
Is the Organizations feature available on the server:
In which realms is Organizations enabled:
Version-matched documentation:
Verified multi-organization membership capability:
Required IdP, groups, token mapper, and delegated administration capabilities:
```

In supported releases, realm configuration typically has an Organizations toggle in Realm Settings; enabling the feature for the realm exposes the corresponding management section. Server feature status and realm configuration are two steps to verify per version, especially when upgrading from preview releases.

Do not infer that seeing an Organizations menu item means the system supports every capability shown in newer documentation.

## 3. Members Are Still Identities in the Realm

Model-wise, an organization member is linked to an account in the realm. Current documentation describes a user being able to link to one or more organizations, managed from either the organization's members page or the user's page.

Multi-organization participation must be verified on the deployed version, including UI, API, login flows, and token mapping. Do not bake a one-person-one-organization assumption into the application schema if the product requires users to work for multiple customers.

Example:

```mermaid
flowchart LR
    R[Realm customers] --> U1[User Minh]
    R --> U2[User Lan]
    U1 -->|Membership| A[Organization acme]
    U1 -->|Membership| G[Organization globex]
    U2 -->|Membership| A
    A --> TA[Acme data tenant in SaaS]
    G --> TG[Globex data tenant in SaaS]
```

This diagram is a business model, not a representation of Keycloak's internal database. Minh's two memberships do not create two independent users just because there are two organizations.

The application should identify the principal by the verified issuer and subject. And the organization–tenant link requires explicit keys and a mapping table; do not rely solely on the company's display name.

## 4. Managed and Unmanaged Describe Lifecycle, Not Privilege Level

This is the most critical distinction when designing membership:

| Criterion | Managed Member | Unmanaged Member |
|---|---|---|
| Lifecycle relationship | Account is tied to the lifecycle of the organization managing it | Account can exist independently of the organization |
| Deleting membership/organization | Can result in deleting the account from the realm under the managed model | Removes the organization relationship while keeping the realm account |
| Typical fit | Identities owned and managed by the organization under onboarding agreements | Existing accounts, consultants, or identities that must persist |
| Automatically grants admin rights? | No | No |

Definitions and account deletion consequences are stated in [Keycloak's Managing organization members](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-members.adoc).

### 4.1. Managed Example: The Organization Owns the Identity

Lan is onboarded under a configuration where Acme is the identity lifecycle owner. When Lan's membership in Acme is designated as managed, removing the member is no longer a simple link change: it can delete Lan's account from the realm.

This fits if the organization truly owns the identity and the product intends the account to terminate with the organization. However, if that account also participates in other organizations or has important business references, the impact across the entire account must be assessed.

Being a managed member does not mean "the user has been granted all Acme permissions". Roles, scopes, and resource permissions must still be defined separately.

### 4.2. Unmanaged Example: Independent Membership Relationship

Minh already had a realm account before being added to Acme, and later joined Globex. An unmanaged model allows removing the Acme membership without intentionally deleting Minh's identity from the realm.

However, the continued existence of the account does not mean Minh may still access Acme data. The application must update tenant permissions and handle already-issued tokens/sessions according to the revocation policy.

### 4.3. Do Not Infer Membership Type Solely from the Onboarding Path

Documentation in earlier stages described users arriving through an organization-linked IdP as typically becoming managed. In current documentation, an IdP–organization link can configure the membership type per association. See [Managing identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-identity-providers.adoc).

Therefore, do not write an invariant rule like "IdP login is always managed" into designs across all versions. Check the association configuration and actual membership outcome on the supported release.

Similarly, invitations for existing account holders and invitations leading to new account creation must be verified separately. Do not use a single "invited" label to infer whether an account will be deleted on offboarding.

If the version supports changing membership type, that is an account lifecycle policy change. Switching to managed may cause a subsequent member removal to delete the account; switching to unmanaged does not automatically create local credentials if the account previously logged in only via an IdP.

## 5. Onboarding Paths and Decisions Requiring Governance

Common paths include:

| Onboarding Path | Must Be Determined Upfront |
|---|---|
| Adding an existing realm user | Exact subject, exact organization, resulting membership type |
| Inviting an existing user | What the recipient confirms, which email is matched, membership outcome |
| Inviting a new user | Registration method, bound email, identity source, and new account lifecycle |
| Logging in via an organization's IdP | Auto-membership conditions, domain, broker flow, and membership type |

A conceptual onboarding workflow:

1. Identify the organization and corresponding business tenant.
2. Identify the person or system authorized to add members.
3. Choose the required identity source and lifecycle type.
4. Perform the add/invite/link via the version-appropriate UI or API.
5. Verify the created membership, account state, and token data.
6. Grant application permissions only according to approved onboarding policy.

An invitation is a step in the lifecycle, not yet an accepted membership. Handle expiration, resending, and cancellation according to version capabilities; do not grant permissions merely because an email was sent.

This lesson only describes the workflow; it does not send invitations or modify users on a live system.

### Email Domains and IdPs Do Not Replace Membership Checks

An email domain can participate in login routing and onboarding conditions. However, a self-declared `@acme.example` string from a caller is not sufficient to grant access to Acme data.

Verify the email source, verification status, and account/IdP linking rules. Configuring a domain in Keycloak also does not replace the organizational process of confirming authority to use that domain.

Capabilities for linking one IdP to multiple organizations, configuring auto-membership, and domain routing evolve across versions. When using a shared IdP, verify that users are not automatically added to every organization just for coming through the same provider.

For federated user sources such as LDAP, also verify membership limitations for the specific federation/import mode. Do not assume accounts from every user storage provider participate identically in Organizations.

## 6. Organization Context Must Be Included in Tokens Intentionally

Membership in the management store does not mean every token contains all of a user's organizations. Clients must request the scope and configure the mapper appropriate for the version/configuration.

Current documentation describes the following scope forms:

| Form | General Meaning |
|---|---|
| `organization` | Single-organization context; when multiple memberships exist, selecting an organization may be required |
| `organization:acme` | Requests context for the organization with alias acme |
| `organization:*` | Requests information on the organizations of which the user is a member |

Some versions support requesting multiple specific organizations using multiple corresponding scopes. Scope mixing behavior and behavior when an alias does not exist or has no membership must be verified against the exact version.

The Organization Membership mapper controls what data is placed in tokens. IDs and attributes should not be assumed to appear by default. See [Mapping organization claims](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/mapping-organization-claims.adoc).

Example claim when the mapper is configured to put the organization ID in the access token:

```json
{
  "iss": "https://id.example.test/realms/customers",
  "sub": "user-minh",
  "aud": ["billing-api"],
  "organization": {
    "acme": {
      "id": "org-acme-id"
    }
  }
}
```

This is an abbreviated illustrative payload. It is not a valid signed token and does not guarantee every Keycloak configuration emits the exact same claim set.

Key points to keep clear:

- The alias used in a scope is not an independent permission proof self-issued by the frontend.
- Organization context does not replace the API's audience.
- APIs use a validated access token, not an ID token as an access credential.
- A token containing multiple organizations does not allow accessing all data without checking the target tenant.
- Request only the memberships/attributes needed for functionality to limit information exposure and token size.

If the application needs one active tenant at a time, clearly define how context is selected and when a new context-scoped token is required. A tenant-switching dropdown in the UI does not automatically alter the contents of the token already in use.

## 7. Membership and In-Tenant Permissions Are Two Different Layers

Minh being a member of Acme does not mean Minh can approve Acme invoices. He may only be allowed to view reports. In Globex, the same Minh identity might hold administrative rights for a different module.

An application decision should evaluate:

```text
Allow = valid access token for the API
        AND subject has appropriate membership for the target tenant
        AND has permission for the action within that tenant
        AND the resource actually belongs to the target tenant
        AND business conditions are satisfied
```

Pseudocode:

```text
principal = verifyExpectedAccessToken(request.authorization)
tenant = resolveTenantFromRoute(request.route)
organization = trustedTenantOrganizationMapping(tenant.id)

requireMembership(principal, organization)
requireTenantPermission(principal, tenant, "invoice:read")

invoice = loadInvoice(request.invoiceId)
require(invoice.tenantId == tenant.id)
return permittedInvoiceFields(invoice)
```

This is an application specification, not a built-in Keycloak library or endpoint. `requireMembership` must rely on a verified token or a governed membership source with an explicit freshness policy.

Do not take `X-Organization-Id` and treat it as an authenticated organization. A header or route can express a tenant selection request, but membership and actual permissions must still be verified.

For caches, keys need to distinguish issuer, subject, tenant/organization, and the relevant action. Caching a single `isAdmin=true` value per user ID can leak Acme privileges into Globex.

## 8. Organization Groups and Roles Must Be Read Against Version Milestones

Starting from the milestone supporting organization groups, each organization can have its own group tree. For example, both Acme and Globex can have `/Finance/Reviewers`, yet those are two distinct groups within two organizational contexts.

At milestone 26.7, assigning realm/client roles to organization groups was expanded. This does not mean every 26.0 release had the same capability, or that a role name inherently carries a tenant boundary.

For example, `invoice-approver` inherited from an Acme group must retain sufficient context when the application interprets permissions. If the application only reads a flat realm-wide role and allows approval across all tenants, multi-organization membership can cause unintended privilege exposure.

Verify the actual mapper and token structure, specifically whether group/role data sits at the top level or scoped per organization. Do not add new capabilities to an API contract if older clients do not yet handle them properly.

Organization groups and realm groups also have integration differences. Current documentation notes that organization groups cannot be used directly in Authorization Services group policies like realm groups. See [the Organization Groups introduction](https://github.com/keycloak/keycloak-web/blob/main/blog/2026/org-groups.adoc).

Therefore, if the permission model requires group policies in Authorization Services, verify a supported integration path rather than assuming every group shown in the UI is interchangeable.

## 9. Offboarding: Removing Membership Differs from Deleting Identity and Deleting SaaS Data

Operations have different consequences:

| Operation | What to Check |
|---|---|
| Remove unmanaged member from Acme | Account remains, but Acme permissions are lost per policy |
| Remove managed member | Realm account may be deleted per managed lifecycle |
| Disable organization | Login behavior for managed/unmanaged members and token metadata per version |
| Delete organization | Memberships, managed accounts, and IdP links; application data needs a separate workflow |
| Revoke role | Action permissions change, but does not implicitly remove membership |
| Delete realm account | Impact across other memberships and related business references |

Removing an organization from future tokens does not automatically invalidate all already-issued access tokens. Token lifetimes, caches, application sessions, and permission revocation requirements must be designed to match acceptable latency.

If a managed account is deleted and later recreated, the application should not automatically treat the new account as the same principal simply because the email matches. Ownership references, audits, and business history must rely on trustworthy identifiers.

Deleting an organization in Keycloak does not automatically delete invoices, files, analytics data, or backups in the SaaS. Maintain a cross-system offboarding workflow with explicit actions and evidence, rather than treating identity deletion as a command to purge all data.

Before any operation that could delete an account, inspect the membership type and impact on other organizations. This is a lifecycle decision that can affect multiple users and applications, not a display-label edit.

## 10. Verifying Capabilities Before Upgrading or Opening to Customers

The following cases are verification criteria; this lesson has not been executed against a specific deployment.

| Case | What Must Be Proven |
|---|---|
| Enable Organizations in realm | UI/API appears according to the deployed version's feature |
| Add existing realm user | Membership has the right organization and lifecycle type |
| Invite existing and new users | Both flows yield appropriate membership and email verification outcomes |
| Onboarding via IdP | Added only to permitted organizations per association/domain configuration |
| One user joining two organizations | Login, context selection, tokens, and APIs do not mix permissions |
| Request `organization:acme` without membership | No unauthorized Acme context is granted |
| Mapper puts ID/attributes/groups in token | Only configured data is present; no reliance on unverified defaults |
| Remove unmanaged member | Account is retained while tenant permissions are removed as designed |
| Remove managed member | Account deletion impact is defined and controlled |
| Disable or delete organization | Does not leave unintended login paths or lingering application permissions |
| Upgrade with custom browser/broker flows | Organization flow and MFA continue to meet requirements |
| Use organization groups in permission model | Only integration capabilities supported by the deployed release are used |

Keep a regression suite alongside full version configuration details. After an upgrade, test both actual tokens and API authorization, not merely confirming that the Organizations menu still renders.

A complete design must answer: which organization owns the identity lifecycle, whether the account may exist independently, which organizations the user belongs to, which context is active, and how the API enforces that context against tenant data. Organizations supports this identity model; data isolation and business permissions must still be enforced explicitly by the application.