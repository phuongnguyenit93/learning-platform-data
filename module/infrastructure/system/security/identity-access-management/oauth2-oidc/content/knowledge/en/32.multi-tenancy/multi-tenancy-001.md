# Single Issuer vs. Multiple Issuers for a Multi-Tenant System

A multi-tenant SaaS system can use a single shared OpenID Provider (OP)/authorization server for all organizations, or connect to different issuers per tenant. Both models can support sign-in and authorization, but they establish different trust boundaries, identity management approaches, client configurations, and operational requirements.

An **Issuer** identifies the authorization server or OpenID Provider that issues responses and tokens. A **Tenant** identifies an organization, data space, or administrative scope within the application. One issuer can serve multiple tenants; a single tenant can also use its own dedicated issuer or federate multiple identity providers. Therefore, tenant ID and issuer are not interchangeable terms.

The right choice depends on the identity model, isolation level, identity provider federation requirements, consent governance, tenant lifecycle, and operational capabilities. Regardless of whether you choose one or multiple issuers, clients and resource servers must still verify the issuer, audience, scopes, tenant context, and permissions on each resource. A tenant claim in a token does not automatically guarantee data isolation if the API fails to validate it on every relevant operation.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson focuses on OAuth 2.0/OIDC architecture for multi-tenant applications, from issuer selection to token verification and permission separation. The principles apply generally to web, mobile, and services; they do not depend on Java, Spring, or Spring Security.

## Distinguishing Issuer, Tenant, Client, and Subject

These concepts are related, yet they represent distinct entities.

| Concept | Meaning | Example |
| --- | --- | --- |
| Issuer | Authorization server/OP that issues tokens and is identified by an issuer identifier. | https://login.identity.example/ |
| Tenant | Organization or administrative/data space within the application. | tenant-acme |
| Client | OAuth/OIDC application registered with an authorization server. | web-portal |
| Subject | User or workload represented by the token. | user-742 |
| Resource server | API that receives access tokens and enforces permissions. | Orders API |
| Audience | Intended recipient of the token per the issuance contract. | https://api.example.com/orders |

A shared issuer can issue tokens for users belonging to Acme, Beta, and Gamma. In that case, the **iss** value may be identical, while the tenant context is represented by a claim or authorization context defined by the system's own contract.

Conversely, if each organization has its own OP, each token may carry a different issuer. The tenant is typically derived from a governed issuer mapping, yet the API must still verify data access permissions for the specific tenant and resource.

**Never infer a tenant solely from an email domain, display name, or browser-supplied header.** Email addresses can change, domains can be shared or reassigned, and headers can be spoofed. The tenant context must come from trusted configuration, verified membership, or claims issued by a trusted issuer and validated by the API.

## Two Primary Models

### One Issuer Serving Multiple Tenants

In the shared issuer model, a single authorization server/OP manages users, sign-in, and tokens for multiple tenants. The client typically configures one issuer and one set of endpoints. After authentication, the user selects a tenant or the authorization server determines the tenant based on membership and policy.

Example:

~~~text
Issuer: https://login.example.com/

Tenant Acme  ─┐
Tenant Beta  ─┼──> Shared Authorization Server / OP
Tenant Gamma ─┘
                         |
                         v
              Access token with tenant context
                         |
             Orders API / Billing API / Files API
~~~

The access token may carry a custom tenant claim per the system's contract, such as `tenant_id`. This is not a mandatory standard tenant claim in OAuth 2.0 or OIDC; its name, semantics, data type, and issuance rules must be documented between the authorization server and the resource server.

Illustrative payload example:

~~~json
{
  "iss": "https://login.example.com/",
  "sub": "user-742",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read orders.create",
  "tenant_id": "tenant-acme",
  "exp": 1796385180
}
~~~

The API can trust `tenant_id` only after verifying the signature, issuer, audience, and required claims. Afterward, the API must verify that the resource being accessed belongs to `tenant-acme` and that the subject has the required membership/permissions. Never use the tenant claim alone to bypass object-level ownership or policy checks.

Common advantages:

- The client only needs to manage a single issuer trust configuration.
- Discovery, JWKS caching, endpoint monitoring, and key rotation are centralized.
- SSO experiences and account management can be unified.
- Fewer client configurations and callbacks are required.
- Security policies, logging, and operations are standardized.

On the other hand, a shared issuer creates a shared trust domain. An outage at the OP, a misconfigured claim, or a tenant authorization bug can impact multiple organizations. The system must strictly separate tenant policies, consent, data, audit logs, and administrative privileges.

### Multiple Issuers, Each Tenant or Group of Tenants Having Its Own OP

In the multi-issuer model, the application trusts and connects to multiple authorization servers. An individual tenant may own its own OP, or a group of tenants may share a provider managed by their organization.

Example:

~~~text
Tenant Acme --> Issuer A: https://login.acme.example/
Tenant Beta --> Issuer B: https://identity.beta.example/
Tenant Gamma -> Issuer C: https://sso.gamma.example/

                 Multi-issuer client
                         |
             Orders API / Billing API
~~~

Each issuer has its own metadata, authorization endpoint, token endpoint, JWKS, client registration, and policies. The client must determine which issuer is allowed for the tenant signing in, and then bind the entire authorization transaction to that issuer.

Advantages:

- Tenants can use their own identity provider and sign-in policies.
- Can satisfy governance, data residency, or independent control requirements.
- Key or configuration incidents at one issuer can be better isolated if components are properly separated.
- Tenants have control over user lifecycle, MFA, conditional access, or federation according to their own needs.

On the other hand:

- The client must manage an issuer allowlist, discovery, JWKS, and key rotation across multiple sources.
- Client registrations, redirect URIs, consent, and logout may differ per issuer.
- Protection against authorization server mix-up is required.
- Subject identifier collisions, account linking, and tenant membership must be handled.
- State tracking, token revocation, and incident response are more complex.

## Comparing Single Issuer and Multiple Issuers

| Criterion | Single Shared Issuer | Multiple Issuers |
| --- | --- | --- |
| Trust configuration | One primary issuer, one set of trusted metadata. | Multiple issuers requiring separate onboarding and management. |
| Tenant context | Usually carried in a claim/context issued by the shared issuer. | Can map issuer to tenant; still requires verifying membership and resources. |
| Client registration | Typically fewer registrations. | May require one registration per issuer/tenant or a few shared registrations depending on provider. |
| SSO | Easier to standardize if the shared OP manages sessions. | Sessions may be independent; federation/broker can create a unified experience. |
| JWKS/cache | Centralized, fewer key sources. | Cache and rotation must be isolated per issuer. |
| Tenant policies | Must separate policies within a single trust domain. | Policies can be separated at each OP, but the application must still enforce data isolation. |
| Incident isolation | A shared OP incident can affect multiple tenants. | Can be scoped by issuer if infrastructure is genuinely separated. |
| Operations | Fewer endpoints and configurations. | More health checks, metadata, key lifecycles, and onboarding workflows. |
| Account linking | Typically relies on subject/membership within a single issuer. | Must handle the same person appearing across multiple issuers. |
| Best suited when | One organization operates centralized identity for multiple tenants. | Tenants have independent identity providers, policies, or governance requirements. |

Neither model is inherently more secure by default. A shared issuer can still achieve strong isolation if authorization and data access are designed properly. Multiple issuers do not automatically guarantee isolation if the application improperly merges subjects, tokens, or tenant contexts.

## Intermediate Model: Identity Broker or Federation Hub

A system with multiple external identity providers that wants clients to trust only a single issuer can use an identity broker. The broker connects to upstream IdPs, authenticates users, maps identities, and issues tokens under the broker's own issuer.

~~~text
Acme IdP ─┐
Beta IdP ─┼──> Identity Broker / Federation Hub
Gamma IdP ┘                  |
                             v
                  Application's shared issuer
                             |
                             v
                     SaaS applications
~~~

In this model, the client trusts the broker's issuer. Upstream IdPs do not necessarily become the issuer of the final token. The broker must verify upstream responses, manage account linking, and retain sufficient authentication source information for auditing.

A broker reduces the number of issuers clients must integrate with, but it introduces a critical trust component. If the broker maps two identities to one subject without appropriate linking proof, account takeover or accidental account merging can occur. Upstream identity keys, tenant membership, linking, and unlinking workflows must be clearly defined.

## Selecting an Issuer Safely by Tenant

Multi-tenant applications often need to determine the tenant before initiating sign-in. They might use a tenant slug in the URL, an organization code, an on-screen selection, or administrator-provided configuration. These values are merely inputs for looking up tenant configuration; they do not by themselves prove that an issuer is trustworthy.

Reference flow:

1. The user selects an organization or accesses a provisioned tenant URL.
2. The client looks up the tenant in the system's trusted configuration.
3. The tenant configuration specifies the allowed issuer, client registration, and corresponding redirect URI.
4. The client fetches metadata over HTTPS if needed and verifies that the `issuer` field matches the configured issuer exactly.
5. The client creates a dedicated transaction containing the issuer, client ID, redirect URI, state, PKCE verifier, and nonce if using OIDC.
6. The client redirects the user to the authorization endpoint of the selected issuer.
7. When the callback returns, the client validates the state and response issuer or redirect route before sending the code to the token endpoint.
8. The client verifies the token against the issuer and client/resource stored in the transaction.

Never obtain the token endpoint from an arbitrary query parameter. Never let an email domain automatically establish trust with a new issuer. If a tenant has not been onboarded yet, require a verification and approval workflow before performing discovery or connecting to external endpoints.

### Home Realm Discovery

Home realm discovery is the process of selecting the appropriate identity provider for a user or organization. The application may ask the user to pick an organization, take a tenant slug from the URL, or use the login domain to suggest a provider.

This is a routing step, not an authentication step. If an email domain is used as a hint, you must still verify that the user belongs to the tenant and that the provider is governed. Never use an email domain as an issuer or as proof that the user has permissions within the tenant.

Avoid performing automatic discovery from a user-entered domain without SSRF controls. If domain discovery is supported, verify domain ownership, block loopback/private/link-local addresses, control redirects and DNS rebinding, limit responses, and require admin approval per policy.

## Issuer Binding and Mix-Up Prevention

For clients supporting multiple issuers, authorization server mix-up is a critical risk. A callback could arrive from a different issuer than the one that initiated the transaction. If the client sends the authorization code to the wrong token endpoint, the code, PKCE verifier, or client authentication material could be leaked.

Countermeasures:

- Bind each transaction to exactly one trusted issuer.
- Store the token endpoint from verified metadata or governed configuration; never read it from the callback.
- Use issuer-specific redirect URIs when appropriate.
- Verify the authorization response `iss` parameter per RFC 9207 when supported/required by the provider.
- Compare the response issuer against the stored issuer prior to token exchange.
- Use PKCE `S256` for the Authorization Code Flow.
- Validate `state` on both success responses and error responses.
- For OIDC, validate issuer, audience, signature, expiration, and `nonce` in the ID token.
- Never use the JWKS of issuer A to verify a token from issuer B.

Example of two issuers with separate callbacks:

| Tenant | Provisioned Issuer | Redirect URI |
| --- | --- | --- |
| Acme | https://login.acme.example/ | https://app.example.com/callback/acme |
| Beta | https://identity.beta.example/ | https://app.example.com/callback/beta |

If a shared callback is used, a reliable issuer identification mechanism such as RFC 9207 and strict transaction binding are required. Regardless of the approach, the client must never infer the issuer from an unverified ID token or resend the code to a different endpoint when the first request times out.

## Discovery Metadata and JWKS per Issuer

OIDC Discovery or OAuth Authorization Server Metadata provides the issuer and endpoints. The client must start from a configured or onboarded issuer. After downloading metadata over HTTPS, verify that the `issuer` field matches the expected value exactly before using the authorization endpoint, token endpoint, and `jwks_uri`.

In a multi-issuer setup:

- Each issuer has its own metadata and JWKS.
- Cache keys must include the issuer and `jwks_uri`; never key solely by `kid`.
- `kid` is not globally unique across issuers.
- Do not load `jku`/`x5u` or arbitrary key sources supplied in the JWT header.
- When encountering an unknown `kid`, refresh the JWKS of only that specific issuer and rate-limit refreshes.
- Key rotation at issuer A must not alter the trust cache of issuer B.
- When a tenant/issuer is disabled, clear or invalidate metadata/caches per operational procedures.

An illustrative cache key:

~~~text
(trusted_issuer, jwks_uri, kid, configuration_version)
~~~

Client IDs can also collide across issuers. Do not use a standalone client ID to identify an issuer or as a global cache key. In a multi-issuer system, the pair of issuer and client ID identifies the registration context.

## Token Tenant Context and Verification

OAuth 2.0 does not define a mandatory universal tenant claim for all access tokens. OIDC Core also does not make tenant ID a universal claim. Providers may issue custom claims such as `tenant_id`, `organization_id`, or `roles` per a specific contract; the resource server must clearly understand the origin and semantics of those claims.

An access token in a shared-issuer setup might contain:

~~~json
{
  "iss": "https://login.example.com/",
  "sub": "user-742",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "tenant_id": "tenant-acme",
  "exp": 1796385180
}
~~~

The API must perform at least the following steps:

1. Verify the signature or perform introspection according to the access token type and profile.
2. Verify that the issuer matches the trusted issuer exactly.
3. Verify that the audience is the current API.
4. Verify expiration and mandatory claims.
5. Read the tenant context from verified claims or from a trusted server-side mapping.
6. Verify that the subject has the required membership and permissions in that tenant.
7. Verify that the data object being accessed actually belongs to that tenant.
8. Enforce scopes/roles and business policies for the specific operation.

If the token is opaque, the API can use introspection to retrieve token status and attributes per the contract. Never decode a JWT while skipping signature verification, and never trust a tenant claim from a client-supplied header.

### A Tenant Claim Does Not Replace Data Checks

Suppose a token has `tenant_id=tenant-acme`, but the request accesses an order belonging to `tenant-beta`. The API must reject it, even if the `orders.read` scope is valid. Scopes only indicate the type of action; they do not prove the user owns every order.

Every data query must bind the tenant context. For example:

~~~sql
SELECT order_id, status, total
FROM orders
WHERE tenant_id = :validated_tenant_id
  AND order_id = :requested_order_id;
~~~

This is an illustrative example. The `validated_tenant_id` value must come from a verified token or trusted server-side context, never directly from client query/body/header parameters. The database can add row-level security or partitioning as an extra layer of defense.

## Subject and User Identity Across Multiple Issuers

The `sub` claim is only meaningful within the scope of its issuer. Two different issuers can both issue `sub=user-123` for two completely different individuals. Therefore, an external identity must be treated as an `(issuer, subject)` pair, not a standalone subject.

A reference federation identifier:

~~~text
(external_issuer, external_subject)
~~~

If a user belongs to multiple tenants or signs in via multiple IdPs, the system needs controlled account linking. Do not automatically merge two accounts simply because they share an email address. Emails may be unverified, may change, or may be reassigned to someone else.

The account linking workflow should require:

- Independent user authentication with both accounts or appropriate administrative proof.
- Verification of the issuer and subject of each identity.
- Recording the link with an audit event and the acting actor.
- An unlink/recovery procedure and handling when an IdP is revoked.
- Not altering tenant membership simply because two external identities are linked.
- Keeping the issuer-subject mapping stable across sign-ins.

With OIDC pairwise subject identifiers, the same person can receive different `sub` values across different clients/sectors. Do not assume `sub` is always identical across clients or issuers; use provider-supported account mapping mechanisms and explicit linking workflows.

## Users Belonging to Multiple Tenants

A person can be a member of both Acme and Beta, with different roles in each tenant. After sign-in, the application must determine the tenant context of the current operation. Do not permanently attach a default tenant to an account if the user can switch organizations.

The tenant can be selected in the following ways:

- The user selects a tenant in the UI after signing in.
- The application initiates the flow from a provisioned tenant-specific URL.
- The authorization server issues a token containing tenant context after membership and policies are checked.
- An intermediary backend determines the tenant context and requests an appropriate token via a supported mechanism.

When the tenant context changes, sessions and tokens must be updated consistently. Never reuse an access token for tenant A on a request for tenant B simply because the subject is the same. If a token represents multiple tenants, the API must have clear policies to restrict which tenant is allowed for each request; single-tenant token designs are usually easier to validate for sensitive data APIs.

## Client Registration, Redirect URIs, and Consent

A client may have a shared registration at a shared issuer, or separate registrations at each issuer. How this is organized depends on the provider, tenant ownership, and governance requirements.

| Topic | Shared Issuer | Multi-Issuer |
| --- | --- | --- |
| Client ID | One registration can serve multiple tenants per policy. | Client IDs may differ or collide across issuers; always bound to the issuer. |
| Redirect URI | One set of registered URIs for the application. | May require separate URIs per issuer or per tenant. |
| Consent | Can be recorded per client, subject, and tenant context. | Consent is managed at each issuer; the same client may have different states. |
| Client authentication | One configuration per registration. | Credentials/keys may be separate per issuer; never send credentials to another endpoint. |
| Logout | Can terminate the session at the shared OP. | Must know which OP holds the session and its corresponding logout endpoint. |

Consent must be bound to the exact client, subject, resource, scope, and tenant context per the provider's model. If a user revokes consent in tenant Acme, do not automatically assume consent in Beta is also revoked, unless an account-level policy explicitly dictates it.

With multiple issuers, the same client can have different consents. Never cache consent solely by client ID; bind it to the issuer and relevant context.

## SSO, Logout, and Revocation in a Multi-Tenant Model

A shared OP can provide SSO for multiple applications. However, signing out of one tenant or one application does not necessarily terminate every session or grant.

Distinguish between:

- Local logout at the application: clears the client's local session.
- OP session logout: terminates the sign-in session at a specific issuer/OP.
- Grant revocation: revokes permissions granted to the client within a tenant/context.
- Token revocation: invalidates tokens or refresh tokens according to provider capabilities.
- Account disable: blocks an identity or membership at the account/tenant scope.
- Tenant deprovisioning: terminates the integration relationship and tenant permissions.

In a multi-issuer setup, the client must send the logout request to the exact OP where the session was created. Never use issuer B's logout endpoint for a session established at issuer A. Back-Channel Logout or RP-Initiated Logout must validate the issuer, audience, session reference, and claims per the OIDC logout specification.

When a tenant is offboarded, revoke associated grants, token families, and sessions per policy; clear tenant-specific caches and prevent new token issuance. Self-contained JWT access tokens may remain valid until `exp` if the resource server does not check status. Therefore, appropriate TTLs, introspection, denylists, or revocation events are needed to meet the desired SLA.

## Tenant Onboarding and Offboarding

The tenant lifecycle is part of trust management. A new tenant should not automatically become a trusted issuer merely because it has a domain or submits metadata.

### Onboarding

1. Create a tenant record with a stable tenant ID.
2. Verify the organization and domain ownership per governance procedures.
3. Choose the shared issuer, dedicated issuer, or broker/federation model.
4. If using a dedicated issuer, verify the issuer identifier and metadata over HTTPS.
5. Verify that metadata `issuer` matches the approved configuration exactly.
6. Register the client, redirect URIs, logout URIs, and client authentication method.
7. Configure issuer/subject mapping to tenant membership.
8. Test login, token validation, tenant isolation, consent, logout, and revocation.
9. Enable the tenant to a provisioned state after checks pass.

### Offboarding

1. Authenticate the offboarding request and tenant scope.
2. Prevent new sign-ins or grant issuance per policy.
3. Revoke associated consents/grants, refresh token families, and sessions.
4. Emit revocation events so resource servers clear caches or update denylists.
5. Remove or disable the issuer trust configuration if the issuer serves only that tenant.
6. Clean up metadata/JWKS caches and client registrations per the retention policy.
7. Retain audit logs and necessary data per retention requirements.
8. Verify that unexpired tokens can no longer access the tenant after the SLA window.

Do not delete a shared issuer when only one tenant leaves the system. With a shared issuer, offboarding must revoke only the relevant tenant memberships/grants and data without disrupting other tenants.

## Threat Model for Multi-Tenant Systems

| Risk | Example | Primary Control |
| --- | --- | --- |
| Tenant confusion | User sends another organization's `tenant_id` in the request. | Derive tenant context from verified sources; check membership and resource ownership. |
| Issuer mix-up | Callback from issuer A is processed using token endpoint B. | Transaction issuer binding, RFC 9207 or separate redirect URIs, PKCE, and `state`. |
| Cross-tenant token replay | Tenant A token is sent to tenant B API. | Audience/resource validation and tenant authorization on every request. |
| Subject collision | Two issuers both have `sub=user-1`. | External identity keyed by `(issuer, subject)` pair. |
| Account linking takeover | Merging two accounts solely because emails match. | Authenticate both identities, audit, and follow an explicit linking workflow. |
| Discovery SSRF | User enters a metadata URL pointing to the internal network. | Issuer onboarding, domain verification, network egress policies, and redirect/DNS controls. |
| JWKS cache confusion | Same `kid` across two issuers causes the wrong key to be used. | Cache by issuer/JWKS URI/`kid` and verify `iss`. |
| Consent leakage | Acme consent is applied to Beta. | Key consent by issuer/client/subject/tenant/resource/scope. |
| Cross-tenant object access | Token has the right tenant, but the API reads an object belonging to another tenant. | Bind tenant in queries and verify ownership/policy. |
| Admin privilege bleed | Tenant A admin is treated as a system-wide admin. | Scope roles per tenant; never escalate to global privilege from a local role. |
| Stale membership | User was removed from the tenant, yet old tokens/caches remain valid. | Membership versioning, revocation, short TTLs, and state checks for sensitive resources. |

### Do Not Trust Self-Declared Client Tenant IDs

A request may contain a tenant in the URL or header to select a workspace. That value can assist routing, but the backend must compare it against the verified tenant context and the subject's membership. If the URL is `/tenants/acme/orders/123`, the API must check that the token permits accessing Acme and that order 123 genuinely belongs to Acme.

Do not merely hide the tenant selector in the UI. Attackers can call the API directly with a different tenant ID. Every resource server must enforce server-side authorization.

## Choosing an Architecture Based on Requirements

Use the following questions to guide the decision:

| Question | Architectural Suggestion |
| --- | --- |
| Do all tenants share the same identity administration team and login policy? | A shared issuer is typically simpler. |
| Does each tenant require its own IdP, domain, and MFA policy? | Multi-issuer or a broker with per-tenant federation. |
| Does the application need a unified SSO experience across multiple upstream IdPs? | An identity broker can standardize the issuer for clients. |
| Are key/issuer isolation and independent identity lifecycles required per organization? | A dedicated issuer may fit if operations are genuinely separated. |
| Does the operations team lack the capacity to manage multiple issuers, JWKS, and incident response? | Avoid expanding multi-issuer ad hoc; consider a shared issuer or broker. |
| Might tenants switch IdPs in the future? | Design external identity mapping and migration/linking workflows from the start. |
| Can one user belong to multiple tenants? | Separate subject, membership, and active tenant context; never treat one `sub`/email as global permission. |

You can start with a shared issuer and separate tenants via policies if identities are centrally managed. When dedicated IdP requirements emerge, you can add a federation broker or per-tenant multi-issuer support. However, migrations must preserve stable identity mappings, handle existing sessions/grants, and avoid automatic account merging.

## End-to-End Example: User Signing into Acme or Beta

Assume a SaaS supports two tenants. Acme uses issuer A; Beta uses issuer B. The user accesses a tenant-specific URL.

1. The client receives a request to open the Acme workspace.
2. The client looks up tenant Acme in the trusted registry and retrieves issuer A.
3. The client verifies issuer A and its provisioned metadata.
4. The client creates a dedicated transaction: issuer A, client ID, redirect URI A, `state`, and PKCE verifier.
5. The user authenticates at issuer A.
6. The callback returns; the client verifies `state`, the redirect route, and the response issuer.
7. The client exchanges the code at token endpoint A using the PKCE verifier.
8. The client verifies the ID token: signature, issuer A, audience, expiration, and `nonce`.
9. The application creates a session and selects tenant Acme based on verified membership.
10. When calling the Orders API, the access token must have the appropriate audience and tenant context/permissions per the contract.
11. The Orders API verifies the token and checks that the order belongs to Acme.
12. When the user switches to Beta, the application performs the tenant/issuer B selection workflow per policy; it never reuses Acme's token for Beta.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as SaaS client
    participant R as Tenant registry
    participant A as Issuer Acme
    participant B as Issuer Beta
    participant API as Orders API
    U->>C: Open Acme workspace
    C->>R: Look up Acme tenant config
    R-->>C: Issuer A + client/redirect config
    C->>A: Authorization request + state + PKCE
    A-->>C: Callback code + state + issuer
    C->>C: Verify transaction and issuer
    C->>A: Token request + code_verifier
    A-->>C: ID token / access token
    C->>C: Verify issuer, audience, nonce
    C->>API: Request with access token for Orders
    API->>API: Verify tenant Acme and ownership
    API-->>C: Result
    U->>C: Switch to Beta workspace
    C->>R: Look up Beta tenant config
    R-->>C: Issuer B + client/redirect config
~~~

In practice, the access token may be obtained in the same token response or in a subsequent step depending on the flow. The diagram focuses on keeping issuer/tenant context consistent; it does not imply every provider uses the same standard tenant claim.

## Implementation Checklist

| Area | Verification Question |
| --- | --- |
| Architecture | Does a shared issuer, multi-issuer, or broker fit the trust domain and tenant requirements? |
| Tenant identity | Is the tenant ID stable, provisioned, and not derived solely from email/domain? |
| Issuer trust | Are issuers onboarded/allowlisted and is metadata verified accurately? |
| Discovery | Are metadata/JWKS fetched over HTTPS from trusted issuers? |
| Mix-up | Do transactions have issuer binding, `state`, PKCE, and response issuer/redirect route validation? |
| Client registration | Are client ID, redirect URI, and authentication method managed per issuer? |
| Subject mapping | Are external identities keyed by `(issuer, subject)` with secure account linking? |
| Tenant membership | Does the subject hold current membership/permissions in the tenant? |
| Token | Are issuer, audience, expiry, scopes, and tenant context validated properly? |
| Data isolation | Do all queries/commands check tenant and ownership on the backend? |
| Consent | Is consent bound to the exact issuer, client, subject, tenant, resource, and scope? |
| Cache | Are token, metadata, JWKS, and consent caches partitioned by issuer/tenant/context? |
| Logout/revocation | Are the proper OP session, grants, families, and tenant memberships terminated? |
| Lifecycle | Do onboarding/offboarding have defined workflows, audits, and cleanup? |
| Incident response | Can one issuer/tenant be isolated without affecting other tenants? |
| Testing | Are forged tenant IDs, issuer mix-up, subject collisions, and cross-tenant object access tested? |

## Common Design Mistakes

- **Equating tenant with issuer.** One issuer can serve multiple tenants; a tenant is a separate organizational/data scope.
- **Assuming multiple issuers automatically create data isolation.** The resource server must still check tenant, ownership, and policy.
- **Trusting `tenant_id` in headers/queries.** Use only tenant context from verified tokens or trusted server-side mappings.
- **Using `sub` as a global identifier.** Combine issuer and subject; handle pairwise subjects and account linking.
- **Merging accounts solely because emails match.** Authenticate both identities and record an audit trail before linking.
- **Arbitrary issuer discovery from a user's domain.** Onboard, verify domains, and guard against SSRF/DNS rebinding.
- **Using a token endpoint from an unverified callback.** Bind the issuer and endpoint in the transaction; validate the response before token exchange.
- **Caching JWKS solely by `kid`.** Partition by issuer and JWKS URI.
- **Sharing consent across tenants.** Bind consent to issuer, client, subject, tenant, resource, and scope.
- **Using tenant A's token at tenant B.** Check audience and tenant context on every request.
- **Letting a tenant admin become a system-wide admin.** Separate tenant roles from global administration.
- **Offboarding a tenant while leaving tokens/caches active.** Revoke grants/families/sessions, clear caches, and verify access token SLAs.
- **Treating a broker as a neutral component.** A broker is a trust boundary; verify upstream identities and account mappings.

Choosing between one issuer or multiple issuers is a decision about trust boundaries and identity operations. A shared issuer works well when identities are centrally managed and tenant context can be governed by clear policies. Multiple issuers fit when tenants require independent identity providers, keys, and lifecycles; a broker is a middle-ground option when connecting many upstream IdPs while presenting one stable issuer to applications. Whichever model you choose, clients must bind transactions to trusted issuers, and resource servers must verify audience, tenant membership, and permissions on every data object.
