# Identity Providers Linked to Organizations

In a B2B platform, customers often want employees to log in using corporate accounts rather than creating new passwords for each service. Keycloak can broker logins to a customer's identity provider and then place the user into the appropriate organization context within the realm.

Linking an **Identity Provider (IdP)** to an **Organization** connects two configuration types: an external authentication source and an organization membership relationship. Succeeding at IdP login, being added as a member, and being permitted to use a business feature are three distinct outcomes.

This lesson uses the Keycloak 26.8.2 model, which supports sharing an IdP across multiple organizations. Verify against your version when implementing because older releases have different limitations and configuration locations. The content applies across platforms and does not depend on Java or Spring.

## 1. Three Relationship Layers to Keep Separate

Suppose the `learning-platform` application serves the Acme organization. Acme employees log in via an enterprise OIDC system.

| Layer | Question | Example |
|---|---|---|
| External authentication | Which system verifies the account? | Acme's corporate IdP |
| Identity in Keycloak | Which realm user is the external account linked to? | User with subject `user-7c12` |
| Organization membership | Which organization does the user belong to, and under what relationship type? | Acme member, managed or unmanaged |
| Product authorization | What can the user do on tenant resources? | View Acme courses, not administer Globex |

A person may authenticate at the IdP without being automatically added to the organization if configuration does not allow it. Being an Acme member also does not automatically grant permission to administer all Acme data.

On the application side, tokens normally issued by Keycloak carry the Keycloak realm's issuer. The application does not implicitly accept the external IdP's token in place of a Keycloak access token merely because the user just logged in through that IdP.

## 2. IdPs Exist at the Realm Level; Organization Links Add Context

First, an administrator creates the IdP configuration at the realm level. For OIDC, configuration typically includes issuer/discovery, client registration at the external IdP, client authentication method, callback, and claim/attribute mapping. For SAML, corresponding metadata, signing, and identifier constraints must be configured properly.

Next, the IdP is linked to the organization from the organization management section. In the Keycloak 26.8.2 model:

- One organization can link multiple IdPs.
- One IdP can link to multiple organizations.
- Each link holds its own auto-membership and membership-type configuration.

This relationship is described in [Keycloak 26.8.2 Managing identity providers](https://github.com/keycloak/keycloak/blob/26.8.2/docs/documentation/server_admin/topics/organizations/managing-identity-providers.adoc).

```mermaid
flowchart TB
    R[Realm learning-b2b] --> I[IdP corporate-oidc]
    R --> A[Organization Acme]
    R --> G[Organization Globex]
    I -->|Link A: membership rules A| A
    I -->|Link G: membership rules G| G
```

A shared IdP has a single connection configuration at the realm level. Changing the issuer, credentials, endpoints, or shared provider settings can affect every organization using it. Changing an attribute on Acme's link does not mean Globex's link was changed.

## 3. Distinguishing Application Clients from Broker Clients

A system can simultaneously have two client relationships:

```text
Application -> Keycloak
Keycloak -> External IdP
```

In the first relationship, the application is a client of Keycloak with a callback at the application. In the second, Keycloak acts as a relying party/service provider to the external IdP with a broker callback at Keycloak.

For an OIDC IdP with alias `acme-oidc`, the broker callback typically has the form:

```text
https://identity.example.org/realms/learning-b2b/broker/acme-oidc/endpoint
```

This is an example; use the URL displayed in the provider configuration and the real public hostname/context path. Do not register the application's callback at the external IdP when that IdP needs to return results to Keycloak.

Keep broker credentials in the Keycloak backend and an appropriate secrets management system. Browsers or public applications do not need to receive this secret. When sharing an IdP across organizations, clearly define who is allowed to modify credentials or the destination to which those credentials are sent.

## 4. Choosing Auto-Membership and Account Lifecycle

### 4.1. Auto-Membership Differs from Auto-Redirect

These two options are frequently confused:

| Configuration | What It Controls |
|---|---|
| Auto redirect in domain routing | Which IdP the user is sent to within a matching login flow |
| Auto membership on the IdP–organization link | Whether an authenticated user is automatically granted membership when passing the conditions |

An IdP can be used for login convenience without allowing automatic organization joining. Membership is then managed via invitations or appropriate administrative operations.

Conversely, enabling auto-membership does not mean every login is automatically redirected; it is an onboarding decision executed after authentication and relevant checks.

### 4.2. Managed and Unmanaged

For new links per the 26.8.2 documentation, auto-membership is enabled by default and the default membership type is **Unmanaged**. Do not rely on defaults for security decisions; record the intended value in each organization's configuration profile.

- **Unmanaged:** the account can exist in the realm independently of organization membership.
- **Managed:** the account lifecycle is bound to the organization; removing membership or deleting the organization affects the account under this model.

Managed does not mean the user holds administrative privileges. It is a lifecycle relationship type, not a business role.

In the shared IdP model, Keycloak restricts at most one organization to receive the managed type for a given IdP and requires auto-membership for a managed relationship. This prevents multiple organizations from claiming account lifecycle ownership through the same provider.

If users need to collaborate across multiple organizations, analyze the consequences when one organization ends the relationship. Do not choose managed simply to enforce login through an IdP; those are two different requirements.

## 5. Domain Routing Helps Find the Login Path

In the 26.8.2 model, selecting the IdP for a domain and configuring auto-redirect reside on the organization's domain configuration. This is the routing layer; IdP connection details remain at the realm level, while auto-membership resides on the link.

Example:

| Organization | Domain | Routed IdP | Auto Redirect |
|---|---|---|---|
| Acme | `acme.example` | `corporate-oidc` | Enabled |
| Globex | `globex.example` | `corporate-oidc` | Enabled |

Two organizations can use the same provider while having separate domains and link rules. When a user enters an email address, identity-first login can determine the context and select the appropriate authentication path.

The address the user just entered is not yet proof that they own the mailbox. Typing `alice@acme.example` can help the system pick an IdP, but does not by itself establish Alice's identity or access to Acme.

Govern the authority to declare organization domains within the customer onboarding process. A domain field in the configuration UI does not replace the full process of verifying who is authorized to use that domain in the product.

### 5.1. A Hidden Provider Is Not Equivalent to a Disabled One

Options to display or hide an IdP on the login page serve UX and provider selection purposes. Do not treat hiding a button as a mechanism that blocks all authentication paths through that provider.

Similarly, hint parameters like `kc_idp_hint` or organization context are flow selection inputs. Clients must not decide membership solely by passing a provider name or organization name.

### 5.2. Linking Does Not Automatically Force Every User Through the IdP

Realm users with local credentials or other login paths may behave differently from a newly brokered account. If a customer requirement is to accept authentication exclusively via the corporate IdP, design and verify the authentication flow along with all alternative paths.

Do not conclude the requirement is met just because email matching worked in one new-login test. Check existing accounts, users with passwords, accounts linked to multiple IdPs, and recovery or account-linking paths.

## 6. From Authentication to Membership: Verification Gates

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak
    participant I as External IdP
    participant A as Application
    U->>K: Start login in application/organization context
    K->>K: Determine appropriate flow and organization
    K-->>U: Redirect to IdP
    U->>I: Authenticate
    I-->>K: Protocol authentication result
    K->>K: Verify response and handle user linking
    K->>K: Check onboarding, domain/email, and membership rules
    K-->>A: Configured login/token result
    A->>A: Verify token and target tenant permissions
```

In automatic onboarding paths, there must be a trusted provider, a valid link, and corresponding membership conditions. When multiple organizations share an IdP, selecting the IdP alone is insufficient to place the user into all organizations.

The [Authenticating members](https://github.com/keycloak/keycloak/blob/26.8.2/docs/documentation/server_admin/topics/organizations/authenticating-members.adoc) documentation describes resolving organization context, checking individual links, and enforcing the domain gate.

### 6.1. Organizations with Domains

In 26.8.2, domain-based auto-membership requires a matching email that is verified according to provider/Keycloak rules. If verification at Keycloak is needed, SMTP and onboarding completion steps must work.

Do not enable Trust Email merely to bypass an email delivery error. Only trust it when the IdP genuinely establishes address ownership under an accepted model. An OIDC provider returning `email_verified=false` still does not establish a verified email merely by enabling Trust Email; emails modified during a profile review step must also be handled properly.

The [26.8.2 upgrade guide](https://www.keycloak.org/docs/26.8.2/upgrading/#_migrating_to_26_8_2) describes changes to email verification checks and notes that existing memberships are not automatically re-evaluated by this change.

### 6.2. Organizations Without Domains

An organization without declared domains lacks the corresponding email-domain matching barrier in the auto-membership path. When that organization is an eligible candidate and auto-membership is enabled, user admission via the provider can be much broader.

This may suit a community or collaboration group not tied to corporate emails. It should not be used as a workaround for misconfigured domain routing on a tenant requiring isolation.

With a shared IdP, explicitly test organizations without domains, especially during logins that do not specify an organization upfront. Do not infer that sharing an IdP means every onboarding path shares the same restrictions.

### 6.3. Invitations Are a Separate Onboarding Path

Invitations specify the target organization and follow different rules from domain-based auto-membership. In the referenced model, users completing an invitation are added as unmanaged; conclusions from the domain gate should not be mechanically applied to this flow.

Therefore, permission to invite members, target organization, recipient address, expiration, and invitation lifecycle all require management. Disabling auto-membership does not mean disabling the ability to join via a validly issued invitation.

## 7. Account Linking Must Avoid Confusing Users

When someone with an existing local account logs in via an IdP for the first time, the system may need to link the external account to the existing user. This is a sensitive operation: wrong linking can let an external identity take over another person's account.

Do not automatically merge accounts solely because emails match without trustworthy evidence and an appropriate verification flow. Consider who can change emails at the IdP, verified-email status, and the checks in the first broker login flow.

Keep the distinction clear:

```text
Provider alias / external identity
    -> linked realm user
    -> organization membership
    -> application tenant and permissions
```

Do not use the provider alias as a sole tenant ID: one provider can be shared across multiple organizations. Do not use email as a permanent account key if emails can change or be reassigned.

If client registration at the external IdP, issuer, or subject rules change, assess the impact on existing identity links. Seeing the same email for a user does not guarantee the provider still returns the same external protocol identifier.

## 8. Claim Mapping and Permissions Must Preserve Organization Scope

An IdP may send groups, departments, or attributes used to map roles/groups in Keycloak. Identify which source is authoritative for each attribute and what happens when values change or disappear.

A mapper granting a broad administrative role from an external claim has a much larger blast radius than adding membership. Do not treat mapper configuration as a simple profile display change.

In a shared IdP model, a mapper targeting an Acme group must identify the exact organization; it must not accidentally apply the same privilege to Globex just because both share the authentication source. Verify the mapper capabilities and group permissions of the version in use.

Sync modes such as import or force also affect existing data differently. If an onboarding attempt needs to retry after email verification, do not assume mappers configured to run only on import will automatically re-run like the first attempt.

### 8.1. Organization Claims Do Not Replace API Checks

Applications need to receive a verified access token and check the appropriate organization/tenant context. If the client requests the organization scope and the mapper is configured, the token can carry organization information per contract.

Illustrative excerpt of verified data:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    }
  }
}
```

Whether IDs and specific attributes are included depends on the mapper; do not treat the example structure as every system's default output.

The API must still map the organization to the business tenant, check the action, and enforce data constraints. A token carrying Acme membership must not permit reading Globex documents just because the API also trusts the same realm.

## 9. Workflow for Configuring an Enterprise Organization

Reference workflow for Acme:

1. **Define identity source requirements.** Which provider is authoritative, who may be onboarded, which emails/groups are trusted, and whether accounts live independently of the organization.
2. **Create the IdP in the realm.** Configure protocol, issuer/metadata, callback, and appropriate credentials; verify response and claim validation.
3. **Create or select the organization.** Record the mapping to the business tenant and domains per verified onboarding procedure.
4. **Link the IdP.** Deliberately choose auto-membership and managed/unmanaged for this link.
5. **Configure domain routing.** Choose the IdP for the domain and decide on auto-redirect; do not conflate it with auto-membership.
6. **Review the authentication flow.** The realm or custom flow in use must contain the required organization steps; do not merely flip the feature toggle and assume old flows suffice.
7. **Control account linking and mappers.** Define user matching conditions, group/role mappings, and sync mode.
8. **Configure tokens and APIs.** Choose which organization data goes into tokens and how APIs enforce tenant context.
9. **Test multiple entry paths.** New accounts, existing accounts, invitations, shared providers, and cases missing verified email.

This is a design workflow, not a script to apply verbatim to every version. Creating links and domain routing should be automated through the version-appropriate UI/API when the system serves many customers.

## 10. Changing, Unlinking, and Disabling Do Not Have the Same Scope

| Operation | Scope to Evaluate |
|---|---|
| Edit auto-membership on a link | Auto-onboarding behavior for that organization; does not retroactively alter all existing memberships by default |
| Unlink IdP from an organization | Removes that relationship; the realm provider and other organization links can continue functioning |
| Disable or delete provider at realm | Can affect every organization and user relying on the provider |
| Remove membership | Consequences depend on managed/unmanaged type and account lifecycle |
| Delete organization | Affects members and related configuration data; requires a separate plan |

Unlinking should not be treated as immediate revocation of all issued sessions or tokens. If the goal is to block a user from a tenant's data, control membership/application permissions and the corresponding token/cache windows.

When a provider is shared, changing credentials or endpoints must list all affected organizations. A fix intended for Acme can break Globex logins if a shared realm object is modified.

If unlinking and reusing a provider for another organization, review old mappers and group mappings. Do not assume all previously granted roles or user links are automatically cleared to match the new intent.

## 11. Layered Observability and Troubleshooting

Logs and audits should correlate provider, realm user, organization, and business tenant, with appropriate data boundaries. Do not log external tokens, client secrets, cookies, or full assertions in support logs.

| Symptom | Checkpoints |
|---|---|
| Email matches but does not redirect | Domain routing, auto-redirect, bound flow, whether account has local credentials, and provider status |
| IdP login succeeds but no membership | Auto-membership on the exact link, target organization, domain gate, email verification, onboarding steps |
| Membership added to unexpected organization | Shared IdP, domainless organization, invitations, or unresolved context |
| New user created instead of linking account | External identifier, first broker login flow, linking conditions, provider/client changes |
| Has membership but API denies access | Token scope/mapper, audience, tenant context, action permissions, or resource data |
| Only some organizations fail after credential change | Shared provider scope, flow differences, domains, and link configuration |
| Email verified yet onboarding incomplete | Authentication session, retry via correct IdP account, timeouts, and relevant sync mode |

Separate external authentication results from onboarding results. "IdP returned success" is insufficient to conclude the user was authorized to join the organization.

## 12. Scenarios to Verify on Deployment

- New users with a verified email and matching domain join the expected organization.
- Unverified emails or emails modified during profile review are not accepted as arbitrary domain proof.
- A provider shared between Acme and Globex does not broadly admit users outside the rules.
- Domainless organizations have approved behavior and do not inadvertently become an open admission path.
- Disabled auto-membership still yields proper login behavior without automatically adding membership through that path.
- Invitations operate according to the defined context and membership type.
- Existing local accounts, new accounts, and multi-source linked users are not mis-merged.
- Managed/unmanaged differences are understood before removing membership or deleting an organization.
- Unlinking one organization does not break other organizations sharing the IdP; realm provider changes have a dedicated scope plan.
- Tokens and APIs enforce the right tenant when users switch organizations or membership is revoked.

A thoroughly designed IdP–organization link must account for authentication source, admission conditions, account lifecycle ownership, and data access permissions. Keeping these four factors distinct enables enterprise SSO while preserving boundaries between organizations within the same realm.