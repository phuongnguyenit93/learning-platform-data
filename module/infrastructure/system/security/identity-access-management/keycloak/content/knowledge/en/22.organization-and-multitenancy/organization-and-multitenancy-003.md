# Organization Domains and Login Routing

## 1. Domains Help Find the Login Path, Not Prove Tenant Authorization

A B2B platform serving multiple enterprises can accept `lan@acme.example` and suggest logging in through Acme's identity provider. This saves users from having to choose manually among many login buttons.

However, the email string a user enters is a **routing hint**, not proof that the person is authenticated or is a member of the organization.

Three decisions must be kept separate:

| Decision | Question | Required Evidence |
| --- | --- | --- |
| Routing | Which flow or IdP should the user be directed to? | Accepted domain, organization, and context configuration |
| Authentication | Who returned? | Valid OIDC/SAML result from a trusted source |
| Tenant authorization | What can that person do in which organization? | Verified membership, roles, permissions, and tenant data |

Keycloak Organizations can participate in modeling organizations, domains, and identity provider links. Capabilities, field names, and identity-first login behavior must be verified against the deployed version and authentication flow.

This lesson focuses on designing routing with clear boundaries, avoiding turning a login convenience into an unintended permission-granting path.

## 2. Types of Domains Commonly Confused

In a multi-organization system, the word "domain" can refer to different things:

| Type | Example | Meaning |
| --- | --- | --- |
| Organization email domain | `acme.example` | Used for identification or routing by configured email domain |
| Keycloak hostname | `sso.platform.example` | Authentication service address trusted by applications |
| Tenant portal hostname | `acme.portal.example` | Application entry point associated with a tenant by configuration |
| Enterprise IdP hostname | `identity.acme.example` | Customer's upstream identity server |
| Realm issuer | `https://sso.platform.example/realms/b2b` | Identifier of the OIDC token issuing authority |

Adding `acme.example` to an organization's domains does not automatically create DNS records, TLS certificates, a dedicated login hostname, or a new realm.

Similarly, opening the portal at `acme.portal.example` does not prove the caller is an Acme member. The hostname can supply tenant context, but the application must still verify membership after authentication.

If multiple organizations reside in the same realm, they generally share the realm's issuer under that configuration. An organization does not become an independent issuer simply by having its own domain.

## 3. Domain, Organization, and IdP Mapping Model

An organization can own multiple domains and have one or more accepted login paths.

Design example:

```text
Organization: Acme
  Stable ID: org-acme
  Domains:
    acme.example
    acme.vn
  Linked identity providers:
    acme-oidc

Organization: Northwind
  Stable ID: org-northwind
  Domains:
    northwind.example
  Linked identity providers:
    northwind-saml
```

`org-acme` and the aliases here are illustrative names only. Distinguish a stable organization ID from a mutable display name or alias.

A routing table can be described logically as follows:

```json
{
  "domainRoutes": [
    {
      "domain": "acme.example",
      "organizationId": "org-acme",
      "identityProviderAliases": ["acme-oidc"]
    },
    {
      "domain": "northwind.example",
      "organizationId": "org-northwind",
      "identityProviderAliases": ["northwind-saml"]
    }
  ]
}
```

This is a design model, not a Keycloak admin request schema. Part or all of the mapping may live inside Organizations configuration and the appropriate flow rather than a separate application file.

Domains should have clear ownership and policy-driven conflict resolution. Do not allow two independent customers to be auto-selected from a single domain without a reliable disambiguation method. Check both Keycloak version constraints and the platform's administrative procedures.

## 4. Configuring and Verifying Domain Control

Before using a domain for enterprise login routing, define who is permitted to claim a domain for an organization.

An onboarding workflow may include:

1. Confirming the customer administrator has authority over the organization.
2. Checking that the domain does not belong to a conflicting registration under policy.
3. Collecting evidence of domain control, such as a DNS challenge or appropriate business verification process.
4. Independently verifying the IdP configuration and trusted identity source.
5. Adding the domain to the organization and enabling required routing rules.
6. Testing with authorized users, non-organization users, and failure cases.
7. Recording an audit trail of who performed the action, when, and the basis for approval.

If a UI or API has a status such as domain verified, understand the actual mechanism behind that status in the version in use. Do not assume an administrative checkbox means Keycloak has automatically performed an external DNS challenge and verified ownership.

Proving DNS control also does not prove every address under that domain is an authorized user. It governs domain administration; membership and permissions must still be established by policy.

A mailbox like `admin@acme.example` or a verified email can be an input to a workflow, but should not automatically confer administrative rights over the entire organization without a proper authorization mechanism.

## 5. Normalize Domains Before Matching

Domain matching must be explicit and consistent across onboarding, login, and administrative components.

Practical principles:

- Parse addresses according to the email rules accepted by the application; do not infer domains from an arbitrary URL.
- Normalize the domain portion using appropriate DNS/IDNA rules; standardize how internationalized domain names are stored and compared.
- Handle whitespace, trailing dots, and invalid input according to a predefined policy.
- Do not alter the semantics of the local part of an email address merely to simplify routing.
- Enforce length limits and controlled input handling.

Example when the registered domain is `acme.example`:

| Input | Handling Considerations |
| --- | --- |
| `lan@acme.example` | Matches the registered domain |
| `lan@ACME.EXAMPLE` | Can match after domain normalization |
| `lan@dept.acme.example` | Should not auto-match without a subdomain policy |
| `lan@acme.example.attacker.example` | Must not match `acme.example` |
| `lan@notacme.example` | Must not match via substring search |
| A visually similar Unicode domain | Must compare normalized values, not visual appearance |

Do not use conditions like:

```text
email contains "acme.example"
```

If subdomains are permitted, enforce exact DNS label boundary rules and a scope confirmation process. A suffix comparison missing a delimiter can match unrelated domains.

Do not assume registering a root domain automatically authorizes all subdomains, nor treat a wildcard supported elsewhere as an Organizations wildcard domain.

## 6. Identity-First Login Flow

Identity-first login typically starts with an identifier such as an email or username, then determines the next login step.

```mermaid
flowchart TD
    START[User opens application] --> CTX[Determine organization context if present]
    CTX --> EMAIL[Receive initial login identifier]
    EMAIL --> LOOKUP[Match domain against trusted configuration]
    LOOKUP --> MATCH{Matching route?}
    MATCH -->|Yes| IDP[Select configured IdP or login step]
    MATCH -->|No| FALLBACK[Generic flow or controlled selection]
    IDP --> AUTH[Authenticate at trusted source]
    FALLBACK --> AUTH
    AUTH --> MEMBER[Verify identity and membership]
    MEMBER --> TENANT[Establish permitted tenant for application]
```

In Keycloak, using organization domains, linked identity providers, and auto-redirect options must align with the configured authentication flow. Do not simply add a domain and assume all clients and flows will automatically exhibit the same behavior.

Hints such as `login_hint` can help pre-fill or route, but do not authenticate the user. If using `kc_idp_hint`, it hints at an IdP alias configured in Keycloak, not an arbitrary IdP URL supplied by the caller.

Do not invent parameter names like `tenant_hint` and treat them as a standard feature automatically enforced by Keycloak. An application can have its own parameters, but must clearly document where they are processed and validated.

## 7. Preserving Organization Context Across the Login Transaction

A user may start at the Acme portal or from an invitation into Acme. The initial context must be stored in a trusted login transaction state.

Example:

```text
Login transaction:
  accepted issuer
  client ID
  expected organization ID
  state and nonce
  PKCE data
  validated return destination
  expiration
```

Do not store the organization ID solely in a parameter echoed back to the callback and trust it verbatim. `state` and the transaction store must bind the callback to the initiated context according to the library's capabilities.

After authentication:

1. Verify the OIDC/SAML result per protocol.
2. Identify the stable identity, not merely reading the display email.
3. Verify membership or the appropriate invitation acceptance workflow.
4. Confirm the selected organization is one the subject is permitted to use.
5. Only then establish the tenant context for the application session.

If the token contains organization information via configured client scopes or mappers, the application must understand that claim's contract accurately. Do not assume every token has the same structure or contains the exact organization the caller picked in the URL.

If claims are insufficient for a decision, use a trustworthy membership source or an explicitly designed verification step. Do not populate an organization onto the principal solely from the domain of the email just entered.

## 8. External-Domain Users and Multi-Organization Users

Domain routing does not cover every B2B relationship.

### Guests Using a Different Domain Email

A consultant using `consultant@partner.example` may be invited into Acme. If policy permits, the email not belonging to `acme.example` does not invalidate a properly established membership.

Provide an appropriate entry path such as an invitation or post-authentication organization selection. This path must still enforce permission checks, not act as a "bypass tenant" exception.

### One Person Belonging to Multiple Organizations

An account can hold multiple memberships depending on the deployed model. An email domain may suggest one organization, but does not determine all organizations that person is permitted to work in.

The application can let the user select an organization from the permitted set after authentication. When switching organizations, re-verify membership and permissions; do not merely swap a `tenantId` variable in the browser.

### Public or Shared Domains

Do not use a public email domain as grounds to automatically place all users into the same customer. Shared domains require another disambiguation mechanism, such as invitations or verified organization context.

If there is no unique route, present a controlled selection or use a generic flow. Do not pick a random customer or take the first record in the result set.

## 9. IdP Linking Does Not Mean Trusting Every Upstream Email

An enterprise IdP must be configured and verified independently: issuer or entity ID, keys/certificates, endpoints, audience, and protocol verification rules.

Then decide which claims are used for account linking, email, and membership. Do not treat every `email` value in an assertion or token as organizational proof if the issuing source has not been properly verified.

Even a verified email does not describe business roles. Someone controlling a mailbox in the domain is not necessarily a tenant administrator or approver.

Account linking should rely on trusted identity relationships per the broker model. Do not automatically merge distinct accounts solely on matching email, especially when changing IdPs or switching domains.

If an organization has multiple IdPs, define when each is selected or let the user choose. Do not let a caller-modified hint switch to an unaccepted IdP for that context and automatically retain tenant privileges.

Applications should also not dynamically discover issuers from email domains by calling arbitrary guessed URLs. Trusted IdP configurations must be governed to avoid sending users or authentication data to uncontrolled destinations.

## 10. Failed Routing Must Have a Stopping Point

The following situations require explicit behavior:

| Situation | Handling Approach |
| --- | --- |
| Unknown domain | Generic flow, organization selector, or appropriate message |
| Disabled organization | Stop per policy; do not continue via stale routes |
| Multiple IdPs could match | Selection or defined rule; do not pick arbitrarily |
| Authenticated user lacks membership | Deny tenant or process invitation; do not auto-grant permissions |
| Upstream IdP error | Message or approved fallback; do not open a weaker login path by default |
| Missing or mismatched organization context | Terminate transaction or require controlled re-selection |

A missing-membership error should not redirect back to the same IdP in a loop. The user may have authenticated successfully yet not be permitted into the selected organization.

If fallback from an enterprise IdP to a local account is permitted, assess the impact on the customer's authentication policy. Fallback must not accidentally bypass MFA, identity-source requirements, or other mandatory rules.

Error messages and response timing should also be designed to limit customer or account enumeration beyond product needs. Generic messages and rate limiting can be used instead of returning the full domain/IdP mapping to every caller.

## 11. Domain Changes Are a Lifecycle Event

Enterprises may rebrand, acquire additional domains, split companies, or retire an email domain. Changing domain routing is not automatically equivalent to migrating or deleting existing memberships.

A change process should consider:

1. Evidence of control over the new domain.
2. Conflicts with other organizations.
3. Mapping to the old or new IdP.
4. Existing accounts and identity links.
5. Unused invitations and links carrying old context.
6. Application sessions, tokens, and caches created before the change.
7. Retirement timing for the old route and rollback capability on error.

Do not automatically move a user's tenant just because their email attribute changed. Membership must be managed through separate policies and workflows.

When a domain leaves an organization, decide how to prevent another party from claiming the domain and inheriting a stale mapping. Re-verify control, review links, and maintain an audit trail of changes.

Replacing or recreating an IdP under a familiar alias is also a trust change. Do not treat an identical alias name as proof that the identity source is unchanged.

## 12. APIs Must Not Use Routing as Data Authorization

After login, a request might carry:

```http
GET /invoices/INV-1042 HTTP/1.1
Host: api.platform.example
Authorization: Bearer <access-token>
X-Tenant-Id: org-acme
```

A caller-supplied tenant header is only a selection or context request. The API must verify the token, check that the subject has permissions in that organization, and verify the invoice's tenant.

Do not infer that because the user came through `acme.portal.example`, all subsequent requests belong to Acme. Do not trust proxy headers or caller-constructed hostnames unless they come from a properly configured trust chain.

If the application uses organization claims in tokens, validate issuer, audience, and claim semantics against the contract before use. A role with the same name across two tenants does not necessarily have the same scope.

List endpoints, exports, background jobs, and downstream service calls must also preserve proper tenant context. Domain routing only helps select an entry point; it does not create automatic data isolation across the system.

## 13. Login Routing Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Email in configured Acme domain | Selects the correct Acme flow or IdP |
| Uppercase domain or IDNA equivalent per policy | Matched consistently |
| Domain containing an Acme-like string but different DNS label | Not misidentified |
| Unapproved subdomain | Does not auto-match root domain |
| Unknown domain | Clear fallback; no arbitrary membership granted |
| Guest with different domain but valid membership | Allowed according to guest policy |
| Same-domain user not yet granted permissions | Does not gain tenant roles or data outside policy |
| User belonging to multiple organizations | Can only select organizations within permitted set |
| Caller modifies organization or IdP hint | Does not bypass membership and trust-source constraints |
| Acme context but authenticated as an identity outside Acme | Does not create an Acme tenant session |
| IdP returns claims not meeting contract | Rejected or handled as an error per policy |
| Retired domain or organization | Stale routes and active permissions handled per plan |
| Replayed callback or invalid state | Does not establish a valid session |
| Valid login calling another tenant's API | API rejects cross-tenant access |
| Domain change while stale tokens or caches still exist | Effective enforcement matches lifetime policy |

Test from a real browser to observe identity-first login, IdP redirects, and callbacks. Also call APIs directly to prove that altering URLs, hints, or headers does not escalate privileges.

## 14. Operational Criteria for a Trustworthy Domain Route

For each route, maintain:

| Information | Purpose |
| --- | --- |
| Normalized domain and organization ID | Avoid confusing display names or lookalike domains |
| Verification basis and accountable owner | Govern authority to claim domains |
| IdP alias and trusted source identifier | Preserve accurate authentication binding |
| Guest and multi-membership policy | Handle cases outside corporate email |
| Permitted fallback | Avoid opening a weaker authentication path |
| Test date and configuration version | Reproduce behavior after upgrades |
| Domain change or revocation workflow | Manage lifecycle and stale mappings |

Logs should record routing outcomes and appropriate organization or link identifiers without leaking tokens, assertions, or unnecessary full personal data.

Organization domains are a tool for organizing the login experience. They provide value when paired with verified configurations and identity sources, while membership and tenant permissions remain independently verified after authentication and at the data-owning API.