# Decoupling Protocol Adapters from Accounts and Business Permissions

An application may sign users in through multiple OpenID Providers (OPs), Identity Providers (IdPs), or different OAuth systems. Each provider has its own endpoints, claims, group representations, error conventions, and extensions. If account and authorization logic depend directly on these details, the application becomes difficult to migrate between providers, hard to extend with new login methods, and prone to misassigning permissions when claims change.

A sustainable design places a protocol adapter at the outer boundary. The adapter handles OAuth 2.0/OIDC, verifies responses and tokens, and converts the result into a normalized internal identity representation for the application. The account domain uses that representation to locate or create an internal account; the authorization domain determines roles, permissions, tenants, and resource access; the session domain manages the application session. Each domain receives only the data it needs and remains independent of individual providers' token structures.

## 1. Why decouple the protocol adapter?

OAuth 2.0 and OIDC are protocols for exchanging authorization and identity. They are not the account model or business permission model for every application. Providers may issue group, role, tenant, or attribute claims with varying names and semantics. If business code reads these claims directly across every endpoint, the application becomes tightly coupled to a specific provider.

For example, provider A issues groups in the `groups` claim, provider B uses `roles`, while provider C returns organization attributes from UserInfo. If an order controller inspects those fields directly, business logic must understand every schema. Changing providers or adjusting mappings forces simultaneous changes across many parts of the application.

Decoupling the adapter helps:

- Isolate protocol details, endpoints, token formats, JWKS, introspection, and callbacks in the integration layer.
- Normalize identities from multiple providers into a stable internal contract.
- Keep account, role, permission, and tenant models under the application's control.
- Swap providers or add authentication methods without rewriting business logic.
- Test protocol verification and business policies independently.
- Reduce the risk of custom provider claims inadvertently turning into internal privileges.

Layer separation does not mean skipping token verification. The adapter is a security boundary: data enters internal domains only after the adapter verifies issuer, audience, signature or token status, expiration, nonce/state, and the conditions of the corresponding flow.

## 2. Responsibility domains to distinguish

| Domain | Responsibilities | Should not own |
|---|---|---|
| Protocol adapter | OIDC discovery, authorization redirect/callback, PKCE, state, nonce, token validation, UserInfo, provider-specific mapping. | Business rules such as who may approve an invoice or view specific orders. |
| Identity mapping | Normalize issuer, subject, authentication context, and allowed attributes. | Inferring roles/permissions solely from claim names. |
| Account domain | Local account, account status, external identity linking, onboarding, and account recovery. | Passwords or private credentials of the provider. |
| Authorization domain | Roles, permissions, tenants, ownership, policies, and access decisions. | Direct dependency on raw token JSON or per-provider claim names. |
| Session domain | Creating, rotating, timing out, terminating local sessions, and binding to accounts. | Assuming the OP session and RP session are a single session. |
| Resource/API layer | Verifying access tokens per contract and checking per-resource permissions. | Trusting principals or roles sent directly by the client in requests. |

A small system may implement multiple domains within the same service or module. What matters is maintaining clear logical boundaries and data contracts so protocol changes do not force changes to the business model.

## 3. High-level flow from provider to internal account

The workflow can be divided into steps:

1. The client initiates OIDC Authorization Code Flow and generates `state`, `nonce`, and a PKCE verifier/challenge.
2. The provider authenticates the user and returns an authorization code to the registered redirect URI.
3. The protocol adapter validates `state`, exchanges the code at the token endpoint with PKCE, and verifies the ID token.
4. The adapter extracts needed claims from the ID token or UserInfo after verifying source and access rights.
5. The adapter normalizes the data into an internal Authentication Result containing issuer, subject, authentication context, and permitted attributes.
6. Identity mapping looks up the external identity by the `(issuer, subject)` pair.
7. The account domain finds the linked local account, or executes onboarding/linking per policy.
8. The authorization domain loads internal roles, permissions, tenants, and policies.
9. The session domain creates a local session after account and policy checks pass.
10. Resource servers continue verifying access tokens and enforcing authorization on APIs.

Crucially, the adapter does not return a generic conclusion like "the user is an admin". It returns a verified authentication result. Internal accounts and permissions are resolved in their respective domains.

## 4. Normalized data contract from the adapter

The adapter should produce a stable internal structure rather than letting domains depend on raw JWT payloads. Example fields:

| Internal field | Meaning | Source and usage |
|---|---|---|
| `issuer` | OP/IdP that issued the result. | Taken from verified issuer, never from arbitrary request inputs. |
| `subject` | Subject identifier scoped to the issuer. | Verified `sub` claim. |
| `client_id` | Client receiving the authentication result. | Verified client registration and token/profile. |
| `authenticated_at` | Time of authentication if present. | `auth_time` claim per OIDC and provider policy. |
| `authentication_context` | Authentication assurance level or methods. | Normalized `acr`/`amr` per agreed mapping. |
| `email` | Email if needed by the application. | Verified claim per policy; not used as the sole identity key. |
| `email_verified` | Email verification status from the provider. | Reflects provider policy result only. |
| `display_name` | Optional display name. | Profile claim, not used as an identifier. |
| `provider_session_id` | Session identifier if supported by flow/provider. | Used for logout/session correlation; does not replace local session ID. |
| `received_at` | Timestamp when adapter received the result. | Internal timestamp for auditing and freshness checks. |

Not every application needs every field. The contract should be minimal, versioned, and explicitly document required/optional fields, sources, data types, semantics, trustworthiness, and retention policies. Do not include access tokens, refresh tokens, or full ID tokens inside the Authentication Result if domains do not need them.

### Authentication Result example

    AuthenticationResult
      issuer: https://id.example.com
      subject: user-2481
      client_id: orders-web
      authenticated_at: 2026-12-04T10:00:00Z
      authentication_context:
        assurance: mfa
        methods: [password, otp]
      email: user@example.com
      email_verified: true

This is an illustrative internal representation produced after the adapter has verified tokens and claims. Domains must never construct an Authentication Result from JSON submitted by the browser.

## 5. External identity and local account are distinct entities

An external identity is an identity managed by a provider. A local account is an account within the product tied to business data and permissions. One local account may link one or more external identities if the product allows; one external identity should not be linked simultaneously to multiple local accounts unless explicitly permitted by policy.

The identifying key for an external identity should be the `(issuer, subject)` pair, because `sub` is only unique within an issuer's scope. Email, username, and display name can change, be recycled, or carry varying verification assurances.

Reference data model:

    local_account
      account_id
      status
      created_at
      updated_at

    external_identity
      identity_id
      account_id
      issuer
      subject
      provider_key
      linked_at
      last_authenticated_at

    UNIQUE(issuer, subject)

    account_profile
      account_id
      display_name
      contact_email
      locale

The local account retains a stable internal ID. The external identity retains the link to the provider. The internal profile may be updated from the provider under explicit synchronization rules, but should not blindly overwrite every field on every login.

### Do not auto-link by email

Two providers may issue the same email address for two different identities; emails can be unverified, changed, or recycled. Do not automatically merge accounts simply because emails match—even if both providers emit `email_verified=true`—unless an explicit policy and linking evidence have been thoroughly evaluated.

A safe linking flow typically requires the user to be currently authenticated to their existing local account, authenticate separately with the new identity, display the accounts about to be linked, require confirmation, and verify the external identity does not already belong to another account. Audit both linking and unlinking events.

## 6. Claim mapping is not permission mapping

The adapter can normalize identity attributes and authentication context. Role/permission mapping must be managed by the authorization domain or a dedicated approved policy mapping.

For instance, provider A sends `groups=[finance]` and provider B sends `roles=[finance_approver]`. Two claims may look similar yet carry different semantics, scopes, or administrative governance. Before using them, the organization needs to determine:

- Who manages the claim and who has authority to grant/revoke it?
- Does the claim apply globally, per tenant, or per resource?
- Does the claim expire or change rapidly?
- Does the provider guarantee the claim is verified, or is it merely profile data?
- Does the application accept this claim as policy input or only for display?

A controlled mapping can use a table:

| Provider | External claim | Condition | Local role/attribute |
|---|---|---|---|
| Provider A | `groups=finance` | Issuer A, valid tenant mapping, claim on allowlist | `finance_viewer` |
| Provider B | `roles=finance_approver` | Issuer B, right client, claim has agreed governance source | `finance_approver_candidate` |
| Provider C | `organization_id` | Organization already linked to internal tenant | `tenant_reference` |

The `candidate` role name emphasizes that the claim is only an input. The authorization domain still decides whether to grant the actual role, potentially requiring approval or additional checks. Never translate every provider group directly into internal administrative privileges.

## 7. The authorization domain decides business permissions

The authorization domain should rely on the resolved internal principal rather than directly on provider claim names. A principal may include:

- Local account ID.
- External identity reference for auditing.
- Tenant context determined from internal membership.
- Roles and permissions managed by the application.
- Authentication context needed for step-up policies.

For example, a user has a valid external identity and an active local account. That only lets the application determine who is logged in. To read an order, the API must still verify the local account holds membership in the order's tenant, has the `orders.read` permission, and has the appropriate relationship to the resource.

Do not use OAuth scopes as business roles. The `orders.read` scope indicates the client is allowed to call the order-reading API group per contract; it does not mean the user is authorized to read every order. Resource servers need to combine token scopes with internal authorization policies.

### Separating authentication decisions from access decisions

    Protocol adapter:
      Is the provider response valid?
      Which external subject authenticated?

    Account domain:
      Which local account is linked?
      Is this account active?

    Authorization domain:
      Which tenant and permissions apply?
      May this principal perform this action on this resource?

    Session domain:
      Should a local application session be created or continued?

Each question has its own inputs and owner. Never use a single `authenticated` boolean to represent every decision.

## 8. The session domain is independent of the OP session

After verifying the OIDC result and mapping the account, the application can create a local session. The session domain manages session IDs, cookies, idle timeouts, absolute timeouts, session rotation, logout, and device state.

The OP session and RP local session have separate lifecycles. An OP SSO session may remain active when the local session expires; a local session may also persist after the OP session terminates if the RP has not received a logout event. Applications need explicit policies for:

- Creating a session after successful authentication and when account policy permits.
- Rotating session IDs after login or privilege changes.
- Cookie `Secure`, `HttpOnly`, `SameSite`, and host/path scoping.
- Local logout, RP-Initiated Logout, and Front/Back-Channel Logout if supported by the provider.
- Revoking refresh grants and handling still-valid access tokens.
- Requiring re-authentication when operations require higher assurance or freshness.

Do not use a refresh token grant or Token Exchange to reset idle timeouts as though the user just interacted. A new token does not prove the user just re-authenticated.

## 9. Adapter interfaces and switching providers

An adapter can expose application-level operations:

    begin_login(request_context) -> AuthorizationRedirect
    complete_login(callback_parameters) -> AuthenticationResult
    begin_logout(local_session) -> Optional<ProviderLogoutRedirect>
    normalize_provider_error(error) -> IntegrationError

These interfaces are conceptual contracts. They should not leak specific OAuth libraries or provider JSON responses into domains. The adapter is responsible for:

- Selecting the issuer/provider from server-side configuration.
- Generating and storing `state`, `nonce`, and PKCE verifier.
- Validating callbacks and exchanging authorization codes.
- Verifying ID tokens and UserInfo against issuer/audience.
- Normalizing provider errors into internal error codes free of secrets.
- Performing provider logout according to confirmed capabilities.
- Writing technical audit logs without storing tokens or credentials.

When adding a new provider, implement a dedicated adapter or configure a generic adapter with an explicit profile. Do not scatter `if provider A` conditions across business services. Provider-specific differences belong in the adapter and versioned mapping configuration.

## 10. Error handling and cross-domain consistency

Protocol errors and business errors must be distinguished:

| Error category | Examples | Handling |
|---|---|---|
| Protocol validation | Wrong state, issuer/audience mismatch, invalid signature, wrong nonce. | Reject result; do not create a local session. |
| Provider availability | Discovery/token/UserInfo endpoint timeout. | Return temporary login error; never bypass verification. |
| Identity mapping | External identity unlinked or linked to another account. | Route to onboarding/linking or deny per policy; never auto-merge by email. |
| Account state | Local account locked or deleted. | Do not create session; audit and display appropriate message. |
| Authorization | Account active but lacks permission/tenant membership. | Deny resource access; return appropriate error such as 403. |
| Session issuance | Unable to persist session or rotate session ID. | Do not report login success if a session cannot be created securely. |

Creating accounts, linking identities, and issuing sessions can span multiple steps. Design transactions or compensating workflows to avoid half-completed states. For example, if the identity link was persisted but session creation fails, the user should be able to retry without creating duplicate accounts. Linking/unlinking operations need idempotency and database unique constraints.

Do not roll back an existing account merely because a provider temporarily timed out. Do not delete an external identity on a normal local logout. Do not delete business data just because a user unlinks a provider.

## 11. Security and privacy at the adapter boundary

Because the adapter handles sensitive tokens and claims, it needs the following controls:

- Fetch Discovery and JWKS only from configured issuers over HTTPS; check issuer strictly.
- Verify signature, audience, expiration, token type, nonce, and required claims per flow/profile.
- Use Authorization Code + PKCE S256; keep `state` random and bound to the browser/session.
- Never log authorization codes, access tokens, refresh tokens, ID tokens, client secrets, or private keys.
- Limit claims fetched from UserInfo and claims passed into Authentication Result.
- Never put raw tokens into domain events, message queues, or audit records.
- Store secrets/private keys in a secret manager/KMS/HSM where possible; public clients embed no shared secrets.
- Protect callbacks from third-party scripts, open redirects, and CSRF.
- Control claim and mapping caching so stale roles do not persist indefinitely.
- Maintain procedures for credential revocation, logout, mapping removal, and incident response.

### Privacy

Applications should request only the scopes and claims required for features. Provider consent does not replace application-level privacy notices or data-processing choices. Document explicitly which claims are stored, for what purpose, retention periods, who has access, and how they are updated/deleted. Do not store an entire UserInfo payload as a profile copy if the application only needs the subject and a contact email.

## 12. Architecture diagram and checklist

The architectural boundaries can be visualized as follows:

    External Provider (OP/AS)
             |
             | OIDC/OAuth protocol, tokens, claims
             v
       Protocol Adapter
             |
             | Verified Authentication Result
             v
       Identity Mapping
             |
             v
        Account Domain
             |
             +--------------------+
             |                    |
             v                    v
      Session Domain       Authorization Domain
             |                    |
             v                    v
       Application UI       Resource/API Policy
                                  |
                                  v
                           Protected Resources

Before taking an integration into production, verify:

1. The adapter is the sole component handling OIDC/OAuth provider details; domains do not parse JWTs or read provider claims directly.
2. Authentication Result has a stable, minimal contract and is created only after full verification.
3. External identities are keyed by the `(issuer, subject)` pair; no automatic linking by email.
4. Local accounts and external identities are separate entities with unique constraints and audit trails.
5. Roles, permissions, tenants, and ownership are managed by the authorization domain; external claims are only inputs via approved mappings.
6. OAuth scopes are checked separately from per-resource business permissions.
7. Local sessions have an independent lifecycle from OP sessions and token lifetimes.
8. Protocol, provider, account, authorization, and session errors are distinguished.
9. Switching providers does not require modifying domain models or business services.
10. Claims are minimized, governed by retention/deletion policies, and raw tokens never enter logs/events.
11. Account linking, unlinking, provisioning, and deprovisioning enforce verification, idempotency, and auditing.
12. Tests cover wrong issuer/audience, pairwise subjects, changed emails, unexpected claims, provider timeouts, locked accounts, and wrong tenant permissions.

A protocol adapter isolates differences across providers and turns verified OAuth/OIDC results into an internal identity contract. The account domain owns accounts and identity links; the authorization domain owns roles, permissions, and policies; the session domain owns application sessions. Keeping these responsibilities separate enables an organization to swap providers or add login methods without altering business rules or inadvertently granting internal privileges simply because a claim appeared in a token.
