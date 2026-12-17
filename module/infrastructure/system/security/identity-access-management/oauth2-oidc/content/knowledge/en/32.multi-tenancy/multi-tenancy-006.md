# Client Registration and Credentials per Tenant

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and then explore authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation across web, mobile, and service applications. This lesson focuses on multi-tenant systems: how to register OAuth/OIDC clients, bind configurations and credentials to the exact tenant, and prevent one tenant from misusing or hijacking another tenant's integration.

These principles apply to every language, framework, and provider. Tenant name, client ID, issuer, and credential are distinct concepts; knowing a tenant ID or client ID does not prove the caller has the right to use that tenant's credentials.

## Why Must Client Registration Be Managed per Tenant?

In a multi-tenant SaaS model, a platform can serve many organizations. Each organization may connect its own identity provider, require its own redirect URIs, enforce different authentication policies, or integrate separate APIs. The platform may also register a client at an authorization server to obtain tokens on behalf of users or workloads.

If every tenant shares a single client configuration and one credential without clear boundaries, an incident or change at one tenant can affect other tenants. For example:

- Tenant A rotates a client secret, accidentally overwriting Tenant B's secret.
- Tenant A's callback receives an authorization response initiated for Tenant B.
- A valid token from Tenant A's issuer is accepted within Tenant B's context.
- Tenant A's administrator modifies a shared redirect URI or scope, altering permissions for other organizations.
- Exposure of a shared secret forces rotation across all tenants, causing service disruption.

Per-tenant management must ensure every client registration, credential, issuer, redirect URI, grant, and policy is bound to a verified tenant context. Shared configurations are appropriate only when the shared scope is intentionally designed and tenant-specific data remains isolated.

## Distinguishing Tenant, Issuer, Client, and Credential

| Component | Meaning | Example |
|---|---|---|
| Tenant | Organizational, data, administrative, and policy boundary in the SaaS. | `tenant-acme` |
| Issuer (`iss`) | Authorization server or realm issuing tokens. | `https://id.example.test/tenant-acme` |
| Client (`client_id`) | Application registered with the authorization server. | `saas-acme-oidc` |
| Client credential | Proof the client uses to authenticate at the token endpoint or management API. | Client secret, private key, or client certificate. |
| Redirect URI | Registered callback for the client. | `https://app.example.test/oidc/callback/acme` |
| Resource/Audience | API or resource for which the access token is issued. | `https://api.example.test/acme` |

`client_id` is typically a public identifier, not a password. Client secrets, private keys, and certificates may be secret credentials. A tenant ID is likewise not a credential. Never permit a request to access a tenant simply because the request carries the matching `tenant_id`.

In OIDC, linked account identifiers should rely on the issuer and subject pair `(iss, sub)` per the IdP's contract. Subjects may be unique only within an issuer or pairwise sector; never use a standalone `sub` to correlate users across tenants. Email addresses can also change or be reused, so they should not be the sole linking key.

## Choosing a Client Model: Shared or Per-Tenant?

There is no single registration model for every SaaS. The choice depends on who controls the authorization server, isolation requirements, client type, tenant count, and credential operations capability.

### One Shared Client for Multiple Tenants

A shared client registration can fit when the SaaS platform is a single application signing in via a single shared authorization server. The tenant is determined after sign-in via verified claims, user-confirmed organization selection, or internal membership mapping.

Advantages include fewer registrations, fewer credentials to rotate, and simpler operational configuration. However, all tenants share dependency on one client and redirect URI set. Avoid letting arbitrary tenant parameters alter the issuer, credential, redirect, or scopes. Tenant routing must be verified via server-side membership and policies.

### Dedicated Client Registration per Tenant

Dedicated registrations fit when each tenant connects its own IdP, has its own client ID/secret, dedicated redirect URIs, separate consent, or independent governance requirements. Each tenant's configuration is stored under an internal tenant identifier and bound to an administrator-verified issuer and metadata.

Advantages include isolated credentials, redirect URIs, grants, and lifecycles. You can revoke or rotate one tenant's credentials with minimal impact on other tenants. Conversely, the system must manage many registrations, validate configurations, and handle incidents per tenant.

### Hybrid Model

A platform may use a shared client for signing into the SaaS itself, while using per-tenant registrations when connecting to external systems or calling customer APIs. The two flows have different owners, issuers, resources, and credentials; never merge configurations simply because they serve the same tenant.

| Criterion | Shared Client | Dedicated Client per Tenant |
|---|---|---|
| Registration count | Low | High |
| Secret isolation | Usually uses a shared credential, or no secret for public clients | Separate credentials per tenant/client |
| Redirect configuration | Shared callback set; requires strict tenant routing controls | Can be configured separately while still requiring exact match |
| Revoking one tenant | May affect multiple tenants if credentials/grants are shared | Can be revoked independently |
| Operations | Simpler initially | Requires solid lifecycle management and automation |
| Suitable when | Single app/issuer with uniform policies | Distinct IdPs, credentials, consent, or isolation requirements |

Do not create dedicated clients merely to embed the tenant ID into `client_id`; likewise, do not use a shared client purely to reduce record counts if doing so sacrifices policy and credential isolation.

## Public Clients and Confidential Clients in Multi-Tenant Environments

Client classification relies on the ability to keep credentials confidential:

- **Public client:** an application running in a browser or on a user's device, where code and configuration can be extracted. Never embed a client secret in a SPA or native app. Use Authorization Code with PKCE `S256` and appropriate redirect URIs.
- **Confidential client:** a backend or workload with a controlled environment to protect credentials. It can authenticate with a client secret, private key, or certificate depending on authorization server capabilities. Credentials must reside in a secret manager/KMS/HSM or equivalent mechanism.

A SPA does not become a confidential client merely because each tenant has its own client secret bundled in JavaScript. Users can download the bundle and extract the secret. If OAuth tokens must be kept server-side, consider Backend for Frontend: the backend acts as the OAuth client and the browser uses a protected session cookie.

For per-tenant confidential clients, credentials must be bound to the exact registration and tenant record. Never use a global secret as a fallback when a tenant's secret is missing; a fallback can turn a tenant mapping error into cross-tenant access.

## Per-Tenant Registration Data Model

An internal configuration record may manage the following information:

| Field | Purpose | Protection Rule |
|---|---|---|
| Internal `tenant_id` | Links the registration to the organization. | Generated and managed server-side; never use request values as proof of permission. |
| `issuer` | Identifies the authorization server/realm. | Updated only after verification and approval; exact match during token validation. |
| `client_id` | Identifies the registration at the issuer. | Can be stored as metadata; do not treat as a secret. |
| `credential_ref` | Reference to the secret/key in the secure vault. | Never store raw secrets in configuration tables or logs. |
| `redirect_uris` | List of permitted callbacks. | Managed per registration, exact matching, changes require approval. |
| `allowed_scopes` | Scopes the platform allows the client to request. | Scoped by tenant, resource, and enabled features. |
| `resource/audience` | Target APIs permitted to receive tokens. | Allowlisted per trusted config; never take arbitrary URLs from requests. |
| `status` | Registration status: pending, active, suspended, disabled. | State transitions occur only through audited governance workflows. |
| `credential_version` | Version or rotation identifier for the credential. | Used to control rollouts and revoke older versions. |
| `created_by`, `updated_by` | Administrative actor modifying the record. | Store admin identifier and audit event, never credentials. |

Conceptual structure example:

```json
{
  "tenant_id": "tenant-acme",
  "issuer": "https://id.example.test/tenant-acme",
  "client_id": "saas-acme-oidc",
  "credential_ref": "secret://oauth/tenant-acme/client-v3",
  "redirect_uris": [
    "https://app.example.test/oidc/callback/acme"
  ],
  "allowed_scopes": ["openid", "profile", "orders.read"],
  "resources": ["https://api.example.test/orders"],
  "status": "active",
  "credential_version": 3
}
```

This is an illustrative model, not a mandatory OAuth/OIDC schema. Registration, credential references, and policies can be separated into distinct tables or services. What matters is that tenant relationships are determined server-side and all read/write operations verify permissions on that tenant.

## Onboarding a Tenant and Registering a Client

The onboarding process must verify that the tenant has authority to configure the requested IdP and callbacks. A controlled workflow typically includes:

1. Create the internal tenant after completing organization registration and administrator verification.
2. Collect issuer/metadata from the administrator or an approved configuration source; never automatically trust an issuer URL submitted by an end user in a login request.
3. Verify the issuer, metadata endpoint, TLS, authorization endpoint, token endpoint, JWKS URI, and supported features.
4. Register the client at the authorization server via a manual process or a protected management API. Record the client ID and authentication method.
5. Register exact redirect URIs for the client. Never use broad wildcards or open redirects to serve multiple tenants.
6. For confidential clients, generate a new credential and store it in a secret manager; store only `credential_ref` in application configuration.
7. Configure least-privilege scopes, resources/audiences, and grants for the tenant's enabled features.
8. Perform a test login flow, verify issuer/subject, and check token audience/scopes before activation.
9. Record audit logs capturing approver, timestamp, issuer, client ID, and policy changes. Never log secrets or tokens.
10. Transition the registration to `active` after checks pass.

If Dynamic Client Registration is supported, the registration endpoint must be protected per the authorization server's policy, such as a registration access token or software statement where appropriate. Never expose an open registration endpoint where any user can create arbitrary clients and redirect URIs inside a tenant.

### Discovery and SSRF

OIDC Discovery helps clients obtain issuer metadata, yet discovery URLs must be trusted and controlled. If users can enter an arbitrary issuer and the server fetches metadata/JWKS automatically, attackers can coerce the backend into reaching internal addresses or unintended endpoints.

- Allow only issuers belonging to organization-approved domains/providers or require manual verification.
- Validate HTTPS scheme, hostname, DNS/IP, and redirects when fetching metadata per anti-SSRF policies.
- Block loopback, link-local, private network, and unauthorized metadata service addresses.
- Do not follow `jwks_uri`, `token_endpoint`, or URLs from unverified metadata if they violate host/issuer policies.
- Bind metadata and JWKS caches to the exact issuer; never share key caches across issuers solely by `kid`.

An issuer is a security identifier, not merely a URL to fetch. During token verification, `iss` must match the issuer bound to the transaction's tenant context.

## Managing Credentials per Tenant

### Generating and Storing Credentials

For confidential clients, prefer the strongest authentication method supported by the authorization server. Client secrets need sufficient entropy, generated via a cryptographically secure random generator, and displayed/delivered only once through a secure workflow. Where supported, consider `private_key_jwt` or mutual TLS to avoid long-lived shared secrets.

Secrets or private keys must be stored in a secret manager, KMS, or HSM with least-privilege access. Applications retrieve only the exact tenant's and registration's credential at the moment needed. Restrict secret read access by workload identity; tenant administrators should not be able to view raw secrets after configuration.

Never store secrets in:

- Source code, frontend bundles, mobile packages, or configuration files distributed to users.
- Plaintext tenant database tables.
- Logs, traces, crash reports, support tickets, or chat messages.
- URLs, query strings, or redirect parameters.

### Credential Rotation

Credentials require rotation and revocation procedures. A rotation can follow these steps:

1. Create a new credential for the exact client/tenant and store it in the secret manager under a new version.
2. Configure the authorization server to accept the new credential; if an overlap window is supported, bound the duration during which both credentials are valid.
3. Update workloads to use the new `credential_ref` version and verify token requests succeed.
4. Monitor client authentication errors and confirm no workload is using the old credential.
5. Revoke the old credential, remove the old secret from active use, and retain necessary audit metadata.

Never leave two credentials valid indefinitely. If a secret is exposed, perform emergency revocation and audit tokens/grants issued during the exposure window. Rotating a secret does not automatically revoke previously issued access tokens; tokens and sessions must be handled by separate policies.

### Secret Access Authorization

Secret access must be authorized by both workload identity and tenant registration. A service handling tenant A should not be able to read tenant B's secret simply because it holds broad read permission on a shared path. Use separated names/namespaces, scoped IAM policies, access auditing, and anti-confusion controls.

When a single process handles multiple tenants, retrieve the specific credential for each operation and avoid holding credentials in shared variables that concurrent requests could overwrite. Never key caches solely by `client_id` if client IDs can collide across issuers; bind caches to tenant and issuer/registration identity.

## Binding Tenant in the Authorization Code Flow

The tenant context must be established before initiating the login transaction and preserved through the callback. Never infer the tenant from callback parameters after receiving the code.

A secure transaction may include:

1. The user selects an organization or is routed to a tenant based on verified domain/email and internal membership.
2. The backend looks up the tenant's active registration, obtaining the issuer, client ID, redirect URI, and credential policy from trusted configuration.
3. The client generates fresh `state`, `code_verifier`, `code_challenge`, and OIDC `nonce`; stores the transaction bound to the tenant, issuer, client ID, and redirect URI.
4. The authorization request uses the registered redirect URI, `state`, PKCE `S256`, and policy-approved scopes and resources.
5. The callback looks up the transaction by `state`, confirms tenant/issuer/client match, and only then exchanges the code using the corresponding verifier.
6. Verify the ID token against issuer, audience, expiration, signature, and `nonce`; verify subject and tenant membership before creating an application session.
7. Delete the ephemeral transaction upon completion or failure; prevent callback replay.

Illustrative internal transaction record:

```json
{
  "transaction_id": "tx-opaque-random",
  "tenant_id": "tenant-acme",
  "issuer": "https://id.example.test/tenant-acme",
  "client_id": "saas-acme-oidc",
  "redirect_uri": "https://app.example.test/oidc/callback/acme",
  "state_hash": "server-side-state-reference",
  "pkce_verifier_ref": "ephemeral-secret-reference",
  "nonce_hash": "server-side-nonce-reference",
  "expires_at": "short-lived-deadline"
}
```

These values are illustrative only. `state` and verifier must be randomly generated, protected from exposure, and bound to the exact browser session. For SPA public clients, the verifier lives client-side per PKCE design; a backend-for-frontend can keep transactions server-side. Never store raw codes/tokens in logs.

## Verifying Tokens in the Correct Tenant Context

An access token or ID token with a valid signature can still belong to another tenant. The verifying component needs the trusted tenant context before selecting the issuer, keys, and policy.

For OIDC ID tokens, verify at minimum:

- `iss` matches the exact issuer bound to the registration/transaction.
- Valid signature using a key from the exact issuer's JWKS; algorithm is on the allowlist.
- `aud` contains the expected client ID; apply `azp` rules when multiple audiences exist.
- `exp`, `iat`, and reasonable time checks.
- `nonce` matches the initiated transaction if the request sent a `nonce`.
- `sub` links to the right tenant and account per verified issuer/subject mapping.

For access tokens at the resource server, check issuer, signature or introspection state, audience/resource, expiration, scopes, and tenant claims if the system uses them. Tenant claims must be issued by a trusted issuer and checked against the tenant context; never trust `X-Tenant-ID` or route parameters independently.

Example: a token from Tenant A's issuer has `aud=orders-api` and `tenant_id=A`. If the request routes to Tenant B's data, the API must reject it or re-evaluate the tenant from the verified token. Never check only the `orders.read` scope and query data using a client-supplied tenant ID.

Some systems use dedicated issuers per tenant; others use a shared issuer with tenant claims. With a shared issuer, validate the tenant claim and membership per policy. With dedicated issuers, map the issuer to the registered tenant. Never pick a JWKS URL from the token header or from an untrusted tenant ID.

## Per-Tenant Consent, Scopes, and Resources

Granted permissions may vary per tenant. Tenant A may allow only `orders.read`, whereas Tenant B also enables `orders.update`. Store allowed scope/resource policies per registration or tenant policy and enforce them before sending authorization requests.

User consent at the authorization server must bind to the exact client, resource, and scopes. Never use Tenant A's consent to assume the user consented for another client or resource in Tenant B. When a tenant changes its IdP or registration, re-evaluate legacy grants and consents.

Access tokens should be issued for specific audiences/resources. If an application needs to call APIs for multiple tenants, request tokens matching each tenant's configured issuer and resource. Never reuse one tenant's token to call another tenant's API merely because the APIs share a hostname.

## Configuration Changes and Tenant Administration

Sensitive changes require administrative access controls:

- Changing the issuer, metadata URL, or JWKS URI.
- Adding/editing redirect URIs.
- Creating, viewing once, rotating, or revoking client credentials.
- Changing allowed scopes, resources/audiences, or grant types.
- Enabling/disabling registrations and changing tenant status.
- Adding or removing administrators, owners, or integration operators.

Enforce role-based and tenant-scoped authorization. A tenant administrator may only modify configurations for the tenant they manage. Changes to issuers, redirect URIs, or credentials may require step-up verification, two-person approval, or notifications to other owners. Audit who made the change, timestamp, safe before/after metadata values, and validation outcomes; never log secrets.

Never allow a tenant administrator to change the issuer to an arbitrary endpoint and have the backend automatically trust the new metadata. Issuer changes require domain/IdP verification, ownership checks, and controlled account-link updates to prevent account takeover.

## Offboarding: When a Tenant Leaves the System

When a tenant closes its account or terminates an integration, disable usage of the registration and handle associated credentials/tokens:

1. Authenticate the offboarding request from an authorized owner.
2. Move the tenant and registration to `suspended`/`disabled` state to block new transactions.
3. Stop workloads and jobs using that tenant's credentials.
4. Revoke client secrets, private keys, certificates, or registrations at the authorization server as supported.
5. Revoke associated refresh tokens, grants, and consents; handle still-valid access tokens at resource servers.
6. Clear per-tenant issuer/JWKS/credential caches and invalidate associated sessions.
7. Handle tenant data, logs, backups, and retention obligations per data governance policies.
8. Confirm dependent services are no longer calling with old credentials; record audit outcomes.

With self-contained JWTs, revoking a client secret does not invalidate signatures of previously issued access tokens. Resource servers require status checks, denylists, grant versioning, revocation events, or short token lifetimes aligned with the risk model. Offboarding must account for tokens issued prior to registration disablement.

## Example: SaaS Connecting Two Customer IdPs

An order management platform serves two organizations, Acme and Northwind. Each organization has its own IdP:

| Attribute | Acme | Northwind |
|---|---|---|
| Internal Tenant ID | `tenant-acme` | `tenant-northwind` |
| Issuer | `https://login.acme.example/` | `https://identity.northwind.example/` |
| Client ID | `orders-acme` | `orders-northwind` |
| Credential | Secret version 4 in secret manager | Private key reference version 2 |
| Redirect URI | `https://saas.example.test/callback/acme` | `https://saas.example.test/callback/northwind` |
| Allowed Scopes | `openid profile orders.read` | `openid profile orders.read orders.update` |

When a user selects Acme, the backend looks up `tenant-acme`'s registration, creates a transaction bound to Acme's issuer and client, and redirects the browser to Acme's IdP. The callback is accepted only if `state` resolves to that exact transaction. The ID token must have Acme's issuer and Acme's client as audience. Then the application verifies the user belongs to tenant Acme before creating a session and accessing data.

If the user tries changing the tenant parameter to Northwind after sign-in, the application must not switch tenant context based solely on that parameter. To switch to Northwind, the user must go through the proper tenant selection and authentication/membership flow. Acme's token cannot be used to access Northwind's data.

## Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Using one global secret for all tenants | A single secret leak impacts every customer. | Per-registration credentials when isolation is needed; if shared, justify and enforce strict controls. |
| Embedding tenant secrets in SPAs/mobile apps | Credentials can be extracted from bundles/packages. | Public clients use PKCE; keep credentials on a backend if a confidential client is required. |
| Selecting tenant solely from a request parameter | Attackers can switch tenant contexts and access data cross-tenant. | Verify membership and bind tenant to server-side transaction/session. |
| Checking only client ID | Client IDs are not secrets and may not be unique across issuers. | Combine tenant, issuer, registration, and client authentication method. |
| Sharing JWKS cache keyed solely by `kid` | Keys from another issuer could be mistakenly used. | Namespace caches by issuer and tenant registration; verify `iss`. |
| Allowing arbitrary issuer URLs | Can lead to SSRF or trusting forged IdPs. | Allowlist/approve issuers and protect discovery/metadata fetches. |
| Broad wildcard redirect URIs | Tenant callbacks may be intercepted by untrusted hosts/subdomains. | Exact matching and dedicated registrations per policy. |
| Unrotated secrets | Leaked credentials remain usable indefinitely. | Versioning, short overlap, rollout verification, and revoking old versions. |
| Deleting registration while forgetting issued tokens | APIs may continue accepting old JWTs. | Revoke grants/refresh tokens and manage unexpired access tokens. |
| Tenant admin editing another tenant's config | Loss of administrative boundaries. | Tenant-scoped authorization on all admin operations plus auditing. |

## Design and Operations Checklist

- [ ] Choose the shared, per-tenant, or hybrid client model and document the rationale.
- [ ] Bind every registration to explicit tenant, issuer, client ID, redirect URIs, resources, and policies.
- [ ] Classify public/confidential clients based on actual ability to keep secrets confidential.
- [ ] Never embed client secrets in frontend or native packages.
- [ ] Store secrets/private keys in secret manager/KMS/HSM; store only references in configuration.
- [ ] Restrict which workloads may read credentials for each exact tenant and registration.
- [ ] Enforce versioning, rotation, bounded overlap, revocation, and auditing for credentials.
- [ ] Verify issuer/metadata before activating a tenant; guard against SSRF during discovery/JWKS fetches.
- [ ] Register exact redirect URIs; bind callback transactions to tenant and issuer.
- [ ] Use Authorization Code with PKCE `S256` for public clients; validate `state` and OIDC `nonce`.
- [ ] Verify token issuer, audience, expiration, signature/status, scopes, and tenant context.
- [ ] Never trust tenant IDs from headers/queries without checking membership and policy.
- [ ] Namespace caches by tenant/issuer/registration; never key solely by `kid`.
- [ ] Scope allowed scopes, resources, and consent per tenant.
- [ ] Maintain procedures for onboarding, configuration changes, suspension, and offboarding.
- [ ] Test that tenant A cannot read secrets, tokens, sessions, JWKS caches, or data of tenant B.

Per-tenant client registration and credentials are part of the isolation boundary in a multi-organization SaaS. When tenant context, issuer, client, redirect URIs, and credentials are explicitly linked, the system can grant access to the right organization, rotate or revoke integrations independently, and prevent one tenant's configuration from impacting another.
