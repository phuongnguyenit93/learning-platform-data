# Identity Boundary and Trust Boundary

## Lesson Objectives

An employee successfully signing into an internal portal does not mean every application must accept that person's session. A service running inside the corporate network is also not automatically allowed to read every customer's data. Both situations involve boundaries: within what scope does an identity have meaning, and which component is trusted to assert what?

In an Identity and Access Management (IAM) platform, understanding these boundaries enables consistent design of authentication, sessions, SSO, identity federation, user permissions, and workload permissions.

After this lesson, you will be able to:

- Distinguish identity scope from trust boundaries.
- Explain why the same identity must still be checked when crossing multiple components.
- Identify the authoritative source for an identifier, an attribute, and an access permission.
- Analyze flows across identity providers, applications, APIs, tenants, and background jobs.
- Place authentication, authorization, lifecycle, and auditing requirements at the right boundaries.

## 1. Identity boundary: within what scope does an identity have meaning?

**Identity boundary** describes the scope within which identifiers, identity management rules, and identity assertions are interpreted under a defined system of authority.

This term does not have a single universal division across all products. In this lesson, we use it as a design tool to answer four questions:

1. Who has authority to create, modify, and disable identities?
2. Which identifier uniquely distinguishes a subject within the scope under consideration?
3. Which source is authoritative for providing each attribute of the subject?
4. How must other systems map this identity to use it safely?

For example, user ID `u-123` from identity provider A and ID `u-123` from identity provider B may refer to two completely different people. Identical string values do not make two identities the same.

Even role names are scoped. `admin` in one tenant does not automatically mean platform-wide administration; a partner's `Finance` group does not automatically equate to the internal finance group.

An identity boundary may relate to an organization, an identity provider, a workload identity domain, an environment, or a tenant model. These scopes may nest or overlap. Do not assume every tenant always has its own identity provider, or that one identity provider serves only one tenant.

### Identifiers must accompany scope

In OIDC, the pair `issuer` and `sub` identifies the subject within the issuer's scope. Using only `sub` while ignoring `issuer` can cause collisions across issuing sources. Applications typically map verified external identities to a stable internal identifier:

```text
(trusted_issuer, verified_subject) -> local_principal_id

Illustrative data example:
(Issuer A, u-123) -> principal-801
(Issuer B, u-123) -> principal-916
```

Here, `trusted_issuer` must be confirmed via protocol verification procedures and trust configuration, not a client-supplied string trusted blindly by the application.

Email is useful for contact or display, yet it can change, be reassigned, or carry different meanings across sources. Do not automatically link two accounts or grant permissions just because they share the same email. Account linking requires clear verification procedures and policies. Some OIDC configurations also use different subjects for different applications; relationships between identities should not be inferred merely by string comparison.

## 2. Trust boundary: what changes when data crosses?

**Trust boundary** is a separation point between components or domains that have different trust assumptions, controls, or assurance levels. When data, messages, or actions cross that boundary, the receiver must decide what can be trusted, based on what evidence, and within what scope.

Familiar examples:

- A user-controlled browser sending requests to a server.
- An application receiving authentication results from an identity provider.
- An API gateway forwarding requests to a business service.
- One tenant's service requesting data belonging to another tenant.
- A CI/CD job requesting permissions to deploy to production.

A trust boundary does not necessarily coincide with a network boundary. Two processes on the same host can have different permissions and owners. Two services in the same cluster may still need workload authentication and separate permission checks. Conversely, a connection over a public network can carry valid identity evidence that the receiver is configured to accept.

"Trust" must bind to **a specific assertion**. An application may trust an identity provider to confirm a user logged in, yet trust only the HR system to confirm employment status, and trust only the internal permission store to determine who may approve invoices.

```text
Trusting source A on identity
does not automatically imply:
  trusting every attribute sent by A,
  accepting every token issued by A,
  or granting every permission suggested by A.
```

## 3. Two related yet non-identical boundaries

| Criterion | Identity boundary | Trust boundary |
|---|---|---|
| Focus | Semantics, scope, and authority of an identity | Shift in trust assumptions between sender and receiver |
| Main question | By whom is this subject identified and managed? | What is the receiver permitted to trust from the sender? |
| Elements to examine | Namespace, issuer, subject, attributes, account mapping | Input data, evidence, channel, permissions, enforcement points |
| Example | Employee accounts and partner accounts managed by two sources | Browser sending a request to a company API |
| Typical controls | Scoped identifiers, account mapping, lifecycle management | Evidence verification, permission checks, input validation, and auditing |

One request can cross multiple trust boundaries while carrying the same user identity: browser calls API, API calls document service, service reads data store. Each receiver is responsible for checking what pertains to the resources it protects.

Conversely, identity federation between a company and a partner lets an application accept an identity managed by another organization. Trust is established between the parties, yet the two organizations retain separate authority over identity management and account lifecycles. Federation does not automatically merge those domains.

### Three scopes often confused

When analyzing a flow, separate three questions:

- **Issuer:** Who makes the assertion about identity or issues the credential?
- **Intended audience:** For which party was this token or evidence created?
- **Permission scope:** What may the subject do on which resources?

A validly signed token from a trusted source may still be intended for a different API. A token accepted by this API still may not permit reading a specific invoice. Issuer, intended audience, and access permissions must all match; they do not substitute for one another.

## 4. Example: invoice portal with employees and suppliers

Suppose a company builds an invoice portal with the following components:

- Employees sign in via an internal IdP.
- Suppliers sign in via an approved partner IdP.
- The application maps external identities to internal principals and corresponding tenants.
- The invoice API decides read, create, and approve permissions.
- The report export service runs using a separate workload identity.
- The data store holds invoices for multiple tenants.

**IdP** is the identity provider; **principal** is the subject representation the application uses to evaluate permissions.

The diagram below depicts processing relationships conceptually, not all OAuth/OIDC exchange steps:

```mermaid
flowchart LR
    subgraph External[Identity domains outside the application]
        A[Employee IdP]
        B[Partner IdP]
    end
    U[Browser] --> C[Login application]
    A -->|Protocol evidence| C
    B -->|Protocol evidence| C
    C --> D[Map principal and establish session]
    D --> E[Invoice API]
    E --> F[Check permissions and tenant]
    F --> G[Invoice store]
    W[Report export service] -->|Workload identity| E
```

There are at least four boundary groups to analyze in this design.

### 4.1. From browser to server

The browser is an environment the user can control. Fields like `userId`, `tenantId`, `role`, and `approvedBy` in a request do not become authoritative facts merely because the official UI generated them.

The server must authenticate the appropriate credential or session, validate inputs, and determine the principal itself. If the client selects an active tenant, the server must verify that selection against granted memberships. Cookie-based sessions also require appropriate controls for cookies and state-changing requests, including CSRF protection suited to the application model.

### 4.2. From external IdP to application

The application must know which IdPs it accepts, under which configuration, and for what purpose. Allowing an IdP to authenticate suppliers does not mean that IdP's `admin` group maps to platform administrator.

With OIDC, the application uses appropriate protocol libraries to verify responses and tokens per the flow, including issuer, audience, lifetime, and anti-substitution or anti-replay constraints per context. Do not treat a self-declared JSON snippet as login evidence. ID tokens serve the client application receiving the authentication result; do not default to replacing API access tokens with them.

Only after verification does the application map to an internal principal. Permissions and tenant memberships are decided by application policy, using accepted attributes from the right sources.

### 4.3. From API to multi-tenant data

A valid identity is only one input. The API must check permissions for the requested action and resource. A supplier belonging to tenant A must not read tenant B's invoices by altering the ID in the URL.

If tenant filters are used, filter conditions must rely on server-verified context and apply consistently across single reads, lists, searches, updates, and exports. Row-level security or database separation can help, yet effectiveness still depends on configuration and the actual accessing identity.

A tenant is an isolation scope that must be explicitly modeled. Keeping multiple tenants in the same database does not prove they are isolated; nor must every tenant have a separate database.

### 4.4. From workload to API

The report export service has its own identity and must be granted the exact permissions needed. Do not use an employee's admin account as a shared credential for background jobs.

If the workload acts on behalf of a user, the system needs both the direct caller and the represented subject. If it runs on a schedule under system permissions, that scope must also be described and granted explicitly. Do not arbitrarily attach a `userId` to a request and interpret it as authority to act for that user.

## 5. Processing flow at an API boundary

For an API protected by access tokens, processing can be organized into steps:

1. Receive the request over a protected channel and extract credentials from the designated location.
2. Verify credentials against the trust configuration for that API and token type.
3. Identify the verified external identity and map it to an internal principal.
4. Retrieve account status, permissions, tenant, and required attributes from authoritative sources.
5. Evaluate permissions on the specific action and resource.
6. Enforce the decision, including mandatory conditions, and record appropriate audit facts.

Illustrative pseudocode:

```text
function readInvoice(request):
    verifiedIdentity = validateAccessToken(
        token = request.bearerToken,
        acceptedIssuers = serverConfiguredIssuers,
        expectedAudience = invoiceApiAudience
    )

    principal = findMappedPrincipal(
        verifiedIdentity.issuer,
        verifiedIdentity.subject
    )

    if principal is absent or principal.status != ACTIVE:
        denyAccess()

    tenantContext = resolveAuthorizedTenant(
        principal,
        request.selectedTenant
    )

    invoice = loadInvoiceInTenant(
        tenantContext.id,
        request.invoiceId
    )

    requirePermission(principal, "invoice:read", invoice)
    recordAccessDecision(principal, tenantContext, invoice)
    return permittedInvoiceView(invoice)
```

`validateAccessToken` represents the complete verification process per token protocol and format, not merely decoding the payload. Signed tokens must have signatures verified with keys from a configured trusted source; opaque tokens have corresponding verification mechanisms. Do not take an arbitrary URL from an unverified token as the place to fetch trusted keys.

`resolveAuthorizedTenant` and `requirePermission` must rely on authoritative data sources. For protected resources, missing credentials, unverifiable issuers, unmapped subjects, or insufficient permissions must never turn into allow. Specific error responses depend on whether the case is authentication, authorization, or a service failure.

## 6. Gateways and internal networks do not erase trust boundaries

A common pattern has a gateway authenticate callers and forward `X-User-Id` to the backend. This pattern is trustworthy only with a clear chain of controls:

- Clients cannot assign authoritative values to that header themselves; the gateway strips or overwrites same-named inputs.
- The backend authenticates the sender as an approved gateway.
- Bypass paths directly into the backend are also controlled.
- Forwarded context maintains integrity and is bound to the request per design.
- The backend still enforces necessary business permissions and resource scopes.

If the backend exposes another port allowing direct access and trusts any `X-User-Id` header, callers can bypass the gateway. Prefixing a header name with `X-` does not make it trusted data.

Similarly, mTLS can help authenticate workloads at both ends of a connection per certificate configurations and trust domains. It does not authenticate end users on its own, does not prove which user a service represents, and does not grant permission to read every record.

When service A calls service B, select a credential forwarding or exchange method suited to the audience and permission scope. Do not blindly pass a token intended for A along to B and expect B to accept it. "A trusts B" and "B trusts C" also do not automatically create permissions or direct trust between A and C.

## 7. SSO, MFA, and roles across boundaries

**SSO** reduces repeated logins across applications with appropriate trust relationships. It does not erase each application's permission boundary. Someone with a valid SSO session may still lack an account or permissions to use a specific application.

**MFA** adds authentication evidence. If an application requires a high authentication level for an operation, it must accurately interpret information about method, timestamp, and authentication assurance level from an accepted source. A self-declared `mfa=true` string does not satisfy that requirement. Reliance on MFA claims is also part of the agreement between the application and the IdP.

**RBAC** and **ABAC** help describe permissions once identity and attributes have clear semantics. External role assignments need controlled mapping; attribute-based evaluation needs clarity on who may assert those attributes.

| Fact | Authoritative source in example | Usage |
|---|---|---|
| Employee identity | Configured internal IdP | Map to internal principal |
| Supplier identity | Approved partner IdP | Map to partner principal |
| Permitted tenants | Application membership and grant store | Restrict request scope |
| Invoice approval rights | Application policies and permission store | Evaluate approve action |
| Invoice-owning tenant | System-managed invoice data | Verify which scope the resource belongs to |
| Calling workload | Accepted workload identity mechanism | Check service rights and delegation rights if any |

This is an illustrative design, not a rule that every attribute must reside inside the application. An organization may use external sources for tenant membership or permissions, provided authority relationships and verification mechanisms are clearly defined.

## 8. Identity lifecycle must also cross boundaries

A partner disabling their account does not guarantee the company's application session terminates immediately. Deleting a group in the IdP does not guarantee permission caches in every API update instantly.

An IAM design must determine:

- Who creates and owns local accounts after first login or initial provisioning.
- Which source decides active status and how changes synchronize.
- When sessions, tokens, caches, and workload permissions expire.
- How federated accounts are handled when contracts, partnerships, or employment end.
- How special permissions granted in each system are reviewed and revoked.

Automated provisioning, directory sync, or SCIM can assist in propagating lifecycle changes when deployed appropriately. However, workflows still need to handle sync failures, orphaned accounts, and latency. Actual revocation time must be measured across the entire access path, not only where an administrator clicks "disable".

Workload identities also need owners, usage scopes, credential lifetimes, and revocation mechanisms. Test environments must not gain production permissions merely for sharing the same service name. Special permissions should be scoped by purpose, extent, and required duration.

## 9. Auditing to trace identities across domains

When a request traverses an application, gateway, and multiple services, logging only the user's display name is usually insufficient for investigation. Appropriate records may include:

- Internal principal and verified identity source.
- Direct calling workload identity and represented subject if any.
- Tenant, action, and resource identifier.
- Permission check outcome, reason code, and policy version when available.
- Timestamp and correlation ID linking events within the same flow.

Do not log raw passwords, access tokens, refresh tokens, or session cookies. Logs containing identities and actions also require appropriate access controls, retention periods, and integrity protection.

Tracing helps explain boundary crossings, yet does not replace blocking invalid requests right at those boundaries.

## 10. Analyzing scenarios yourself

| Scenario | What to check |
|---|---|
| Two IdPs both have user `u-123` | Are identifiers bound to their issuers and mapped separately? |
| Employee logs in via SSO yet cannot open the app | Has the app provisioned an account, status, and appropriate permissions? |
| Token is validly signed yet intended for another API | Does the receiver check the expected audience? |
| Partner sends group `platform-admin` | Does the app map external claims beyond permitted scope? |
| Client changes `tenantId` and sees another customer's data | Are tenant context and resource permissions verified server-side? |
| Backend trusts `X-User-Id` from any connection | Are identity forwarder origins and direct access paths controlled? |
| Workload uses mTLS and accesses every tenant | Was service authentication mistaken for data access permission? |
| Source account is locked yet local session remains active | What is the change propagation mechanism and cross-system revocation window? |

When drawing an IAM architecture, annotate beside each arrow: who is calling, what evidence is sent, who has authority to assert it, what the receiver checks, and how far permissions are scoped. Identity boundaries prevent misinterpreting identity; trust boundaries identify where assumptions must be verified and enforced before permitting access.
