# Issuer Allowlisting and Trusted Tenant Selection

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Multi-Tenancy** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, explore authorization code, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defenses against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

A SaaS service may accept users from multiple organizations, multiple OpenID Providers (OPs), or multiple OAuth Authorization Servers. Each issuer can issue tokens, publish metadata, and manage its own signing keys. If an application trusts any issuer supplied by a request or token, an attacker can feed tokens from an unauthorized system into the application, abuse discovery to access internal addresses, or cause the application to bind an identity to the wrong tenant.

Two decisions must be clearly separated:

- **Issuer trust**: Which issuers are allowed to issue tokens for this application/API, and which metadata/JWKS belong to each issuer?
- **Tenant selection**: Which tenants is a verified identity allowed to operate in, and which tenant is the current request targeting?

An issuer allowlist is a pre-governed, pre-trusted list of issuers. Tenant selection is the step of determining the organizational context from verified memberships/relationships and a valid selection by the user or workload. A valid issuer does not automatically mean every tenant mentioned by that issuer is authorized for access.

After this lesson, learners will be able to:

- Design an issuer allowlist based on governed configuration instead of trusting caller-declared issuers.
- Bind discovery metadata and JWKS to the exact trusted issuer.
- Accurately validate `iss`, `aud`, signatures, and claims by token type.
- Prevent SSRF, issuer mix-up, JWKS substitution, and account/tenant confusion.
- Select tenants from verified memberships rather than solely from headers, emails, or request parameters.
- Bind tenant context to sessions, API requests, resources, and authorization policies.
- Handle issuer onboarding, key rotation, tenant membership changes, and logout safely.

## Why Does Multi-Tenancy Need an Issuer Allowlist?

In a single-issuer system, an application typically pre-configures one issuer URL and accepts only tokens issued by that issuer. In a multi-tenant system, an application may support many issuers, for example:

- A dedicated OP for each enterprise customer.
- Multiple identity providers in a B2B federation model.
- An identity platform that issues distinct issuers per organization.
- A SaaS system supporting both internal accounts and federated partner sign-ins.

If the application takes `iss` from an unverified JWT and uses that value to fetch a discovery document or JWKS, an attacker can control the data source used to verify their own token. As a result, the application risks trusting an unauthorized issuer, calling internal URLs, or picking the wrong key.

### Core Principles

1. Issuers must be registered/permitted by an administrator or a trusted onboarding workflow.
2. Discovery must only be performed against issuers on the allowlist or equivalent trusted configuration.
3. Metadata `issuer` in discovery must match the configured issuer exactly according to protocol rules.
4. The JWKS URI must be obtained from verified metadata of that issuer and accessed over HTTPS per policy.
5. Tokens must have an `iss` matching the selected issuer and an `aud` matching the client/resource server.
6. The tenant must be determined from verified identity/membership and server-side policies.

The allowlist is the application's trust anchor. Never dynamically build an allowlist simply by adding whatever `iss` appears in incoming tokens.

## The Issuer, Client, and Tenant Model

Issuer, OAuth client, and tenant are distinct concepts:

| Component | Role | What Not to Infer |
|---|---|---|
| Issuer (`iss`) | OP/Authorization Server issuing tokens | Do not assume the issuer itself is the user's tenant. |
| Client (`client_id`) | Application requesting tokens or executing the authorization flow | Do not assume the client ID is an End-User identity or a tenant. |
| Subject (`sub`) | Principal represented by the token within the issuer's scope | Do not treat `sub` alone as a global identifier across issuers. |
| Tenant | Organization/data space in which the principal is allowed to operate | Do not take the tenant solely from client-sent values without checking membership. |
| Resource server (`aud`) | Intended API receiving the access token | Do not accept a token intended for another API merely because the issuer is right. |

In OIDC, the `(iss, sub)` pair is the stable identifier key for a subject within an issuer's scope. Two different issuers can issue the exact same `sub` string for two different people. Do not merge accounts simply because emails or `sub` values match.

One issuer can serve multiple tenants; one tenant can also allow multiple issuers for sign-in. Relationship models must be explicitly stored and governed, not inferred from email domain names or URL structures without verified rules.

## Managing the Issuer Allowlist

The allowlist should be configuration with an owner, change management workflow, and audit trail. An entry may store the following details:

| Configuration Attribute | Purpose |
|---|---|
| `issuer` | Canonical issuer identifier, matched exactly against metadata and tokens. |
| `discovery_uri` or discovery rule | Governance-approved discovery starting point. |
| `verified jwks_uri` | Trusted public key source for the issuer. |
| `allowed_clients` | Client IDs permitted to use the issuer in the application. |
| `allowed_audiences` | Audiences/resource servers permitted to be accepted. |
| `tenant_mapping` | Relationship between verified issuer/subject/claims and internal tenants. |
| `allowed_algorithms` | Signing algorithms accepted for the token profile. |
| `status` | Active, suspended, pending, or revoked per governance workflow. |
| `owner`/`reviewed_at` | Responsible owner and configuration review timestamp. |

Conceptual configuration example:

```yaml
trusted_issuers:
  - issuer: "https://login.partner-a.example"
    discovery_uri: "https://login.partner-a.example/.well-known/openid-configuration"
    allowed_clients:
      - "saas-web-client"
    allowed_audiences:
      - "https://api.saas.example"
    tenant_mapping: "partner-a-directory"
    status: active

  - issuer: "https://identity.partner-b.example/oidc"
    discovery_uri: "https://identity.partner-b.example/oidc/.well-known/openid-configuration"
    allowed_clients:
      - "saas-web-client"
    allowed_audiences:
      - "https://api.saas.example"
    tenant_mapping: "partner-b-directory"
    status: active
```

This is an illustrative example, not a standard schema. Actual configuration must have write access controls, review, versioning, and auditing. Never let end users add production issuers themselves simply by entering a URL on the sign-in page.

### Exact Issuer Comparison

An issuer identifier is a URL with exact semantics. Do not arbitrarily normalize it by stripping paths, changing schemes, removing trailing `/` characters, or altering path casing. For example, the following two values must not be treated as the same issuer unless metadata/tokens explicitly define them so:

```text
https://identity.example/tenant-a
https://identity.example/tenant-b
```

Do not compare hostnames alone. Two issuers can share a domain yet represent two distinct issuer spaces. Also avoid suffix matching like `endsWith("example")` to verify an issuer.

## Discovery and Binding JWKS to the Issuer

OpenID Connect Discovery and OAuth Authorization Server Metadata allow clients to locate an issuer's endpoints and public keys. Discovery is useful in multi-issuer environments, but the starting point must be an already trusted issuer.

Safe flow:

1. The application looks up the allowlist using the issuer selected from trusted configuration/tenant onboarding.
2. The application fetches the discovery document over HTTPS from the configured discovery URI or one constructed per standard issuer rules.
3. Verify that the `issuer` field in metadata matches the expected issuer exactly.
4. Validate endpoint URLs against policy: HTTPS, allowed host/port/path, and no unexpected redirects to internal networks or untrusted hosts.
5. Store `jwks_uri` bound to the issuer entry; never take a JWKS URL from an unverified token.
6. Fetch JWKS over HTTPS, inspect key metadata, and use only keys appropriate for the algorithm/token profile.
7. When verifying tokens, select the issuer from trusted configuration, then verify that `iss` in the token matches that issuer.

```mermaid
flowchart TD
    A[Issuer from tenant/provider configuration] --> B{Issuer in allowlist?}
    B -->|No| X[Reject issuer]
    B -->|Yes| C[Fetch discovery over HTTPS]
    C --> D{Metadata issuer matches exactly?}
    D -->|No| X
    D -->|Yes| E[Validate endpoints and JWKS URI]
    E --> F[Cache metadata/JWKS bound to issuer]
    F --> G[Receive token]
    G --> H[Select trusted issuer config]
    H --> I[Verify signature + iss + aud + time + profile]
    I --> J[Map identity to tenant membership]
    J --> K[Authorization policy on resource]
```

### Do Not Use an Unverified Token to Trigger Discovery

Do not execute the following flow:

```text
unverified_token = decode(jwt)
discovery_url = unverified_token.iss + "/.well-known/openid-configuration"
fetch(discovery_url)
trust_returned_jwks()
```

An attacker can craft a JWT with `iss` pointing to a server they control or an internal address. The application becomes a controlled HTTP client, risking SSRF and using attacker-supplied keys to validate forged tokens.

Instead, the issuer must be looked up in the allowlist before discovery. If the system requires dynamic tenant onboarding, the issuer registration workflow must verify domain/tenant ownership and approve metadata before adding it to the allowlist.

### SSRF and Metadata Endpoint Controls

Even configured issuers require endpoint URL controls:

- Allow only the HTTPS scheme in production unless explicitly approved exceptions exist.
- Block loopback, link-local, private network, and metadata service IPs unless there is an approved internal need.
- Control DNS resolution and redirects; prevent DNS rebinding/redirects from leading to addresses outside the allowlist.
- Limit timeouts, response sizes, and fetch counts.
- Do not let a discovery document change an endpoint host to an arbitrary target without passing policy checks.
- Do not send application credentials to unverified metadata/JWKS URLs.
- Use caching and circuit breakers so every user request does not trigger a discovery fetch.

Discovery/JWKS is a trust control plane; never let an arbitrary login request trigger arbitrary outbound network access from the backend.

## Token Verification When Supporting Multiple Issuers

Every token must be verified according to its specific issuer and token type. General procedure:

1. Determine the token type and receiving endpoint: ID Token at the OIDC RP or access token at the resource server.
2. Select the issuer config from the transaction/client context or trusted configuration; do not take the issuer from arbitrary headers/requests.
3. Verify the issuer is active in the allowlist.
4. Retrieve the key from the JWKS bound to that issuer config; `kid` only selects a key within that trusted key set.
5. Verify the signature using an allowlisted algorithm, binding the algorithm to the key type.
6. Verify that `iss` matches the selected issuer exactly.
7. Verify that `aud` contains the client ID for ID Tokens or the resource server for access tokens; check `azp` when required by the profile.
8. Verify `exp`, `nbf`, `iat`, and clock skew per policy.
9. For OIDC, verify `nonce`, `auth_time`, and `acr`/`amr` if required by the request/policy.
10. Map `(iss, sub)` and verified tenant claims to internal identity/membership.
11. Enforce authorization policies for the specific tenant, action, and resource.

Do not accept a token merely because its signature is valid. A token issued by a valid issuer but intended for a different client/API must still be rejected.

### JWKS and `kid`

`kid` in the JOSE header is a key selection hint, not proof of the issuer. The RS/RP must look up `kid` within the JWKS bound to the issuer config. Do not fetch `jku`/`x5u` from an unverified header to pick an arbitrary key source.

When a `kid` is not found, the application may perform a rate-limited refresh of the JWKS from the trusted `jwks_uri` and retry. Do not trigger unbounded fetches per token; enforce rate limiting, caching, and protection against attackers sending many fake `kid` values to induce load.

## Trusted Tenant Selection

After verifying the token, the application needs to determine the tenant in which the principal is permitted to operate. The tenant may come from internal membership, relationships, claims asserted by the issuer, or the user's choice from the list of tenants they are allowed to access.

Safe tenant selection workflow:

1. Verify the token and construct the identity key `(iss, sub)`.
2. Look up the identity's membership/relationships in a trusted tenant directory.
3. If the user belongs to one tenant, select that tenant per policy.
4. If the user belongs to multiple tenants, display the server-determined tenant list; the user selects one tenant from that list.
5. The server verifies that the selected tenant is still within current membership and that the client/app is allowed access.
6. Bind the active tenant to the server-established session or request context.
7. On every API request, check tenant context, resource ownership, and policy; never rely solely on tenant IDs in URLs/headers.

Users can choose a tenant to switch contexts, but they cannot create membership for themselves by sending an arbitrary tenant ID.

### How Can Tenant Claims Help?

An issuer may emit claims such as `tenant_id`, `org_id`, or custom claims to indicate tenant context. A claim is trustworthy only after the token is verified and the claim semantics are defined in the issuer-client contract.

Even when a token contains `tenant_id`, the application must determine:

- Does the claim represent the issuing tenant, the tenant being signed into, or the resource tenant?
- Is the value an internal tenant ID or an ID in the issuer's system?
- Can one token contain multiple tenants or only one tenant?
- Is the claim updated when membership is revoked?
- Which APIs are allowed to use that claim, and is an additional membership check needed?

Do not infer meaning solely from the claim name. Map external tenant identifiers to internal tenant IDs using a server-governed mapping table.

### Do Not Select a Tenant Solely from Email

Email domains can serve as hint signals, but they are insufficient as proof of membership:

- Users may use personal emails or domains may change.
- A domain may be shared across multiple organizations.
- Emails may be unverified or reassigned.
- A person may be a guest/member in multiple tenants.
- Email aliases do not necessarily represent the same organizational permissions.

If domain-based discovery is needed, use it only to suggest an issuer or tenant onboarding flow, and still require issuer verification and verified membership from trusted sources.

## Binding Tenant to Sessions and API Requests

Once the user selects a tenant, the RP can store the active tenant in a server-side session. The session must be bound to the verified identity and membership.

Conceptual session context example:

```json
{
  "identity": {
    "issuer": "https://login.partner-a.example",
    "subject": "user-1842"
  },
  "active_tenant": "tenant-730",
  "membership_version": 18,
  "authenticated_at": 1893452700
}
```

Do not send this session context from the browser and trust it verbatim. The backend stores or signs/protects it according to the architecture; the browser carries only a secure session identifier. `membership_version` is an example of an internal attribute that helps detect membership changes.

Every API request should verify:

- The session/principal is still valid and not logged out/revoked.
- The active tenant belongs to the principal's current membership.
- The access token has an audience targeting the API and appropriate scopes.
- The tenant context in the request does not conflict with the resource's tenant.
- The subject has permissions on the specific object within that tenant.

Do not treat `X-Tenant-ID` or `/tenants/{tenantId}` as proof that the caller belongs to that tenant. These values only identify the resource/context to check; the server must verify membership and authorization.

## Preventing Tenant Confusion and Issuer Mix-Up

### Issuer Mix-Up

If a client supports multiple Authorization Servers, an attacker may try to trick the client into sending a code or token to the wrong issuer/Token Endpoint. Risk increases when the client picks an issuer based on untrusted data or fails to store the authorization transaction's issuer.

Countermeasures:

- Select the issuer from the allowlist before initiating the authorization request.
- Store the issuer/authorization server ID in server-side transaction state.
- Use redirect URIs and callback bindings tied to the issuer/transaction.
- Validate the authorization response issuer (`iss`) via profile-supported mechanisms when applicable.
- Send the authorization code to the exact Token Endpoint of the issuer that initiated the flow.
- Verify the ID Token/access token against the exact issuer and audience.

### Tenant ID Spoofing

Attackers alter the tenant ID in the path, query, body, or header to access another organization's data. Countermeasures:

- Identify the principal from a verified token/session.
- Look up membership server-side.
- Constrain data queries to the permitted tenant.
- Check ownership/relationships per object.
- Never cache authorization decisions keyed solely by user ID without tenant/resource.
- Test for IDOR/BOLA on every endpoint accepting object IDs or tenant IDs.

### Cross-Issuer Account Linking

Never automatically link two accounts merely because they have the same email. Two issuers may authenticate two different principals, or an email may be reused. Account linking requires a workflow proving control over both accounts, user confirmation, auditing, and the ability to unlink.

The identity key should be based on `(iss, sub)` per trusted issuer. If the system uses an internal user ID, the mapping must be created through a secure linking workflow.

## Tenant Onboarding and Issuer Configuration Changes

Adding a new issuer changes the trust boundary. An onboarding workflow should include:

1. Verify that the requesting organization has administrative authority over the domain/issuer.
2. Verify the issuer identifier and discovery metadata through a trusted channel.
3. Inspect metadata `issuer`, authorization endpoint, token endpoint, JWKS URI, and supported signing algorithms.
4. Register the client/redirect URIs and define the client authentication method.
5. Define audience/resources, scopes, claim mappings, and tenant mappings.
6. Check required MFA/assurance/consent/logout behaviors.
7. Test valid tokens, wrong issuer, wrong audience, key rotation, and tenant isolation.
8. Approve, add the issuer to the allowlist, and audit the change.

When an issuer is suspended or removed:

- Stop initiating new authorization transactions with that issuer.
- Reject new tokens from the suspended issuer.
- Handle existing sessions, refresh tokens, and grants per revocation policy.
- Clear or invalidate metadata/JWKS caches according to issuer status.
- Do not automatically migrate users to another issuer based on email.
- Record audit events and notify owners/tenants per procedure.

### Key Rotation

Issuers can rotate signing keys. RPs/RSs need to refresh JWKS per caching policy and accept new keys when metadata/JWKS belong to a trusted issuer. When a `kid` is missing, perform a bounded JWKS refresh and retry; if the key is still missing, reject the token.

Do not retain old keys indefinitely, and do not delete old keys the instant an issuer publishes a new key if valid tokens signed by the old key remain in flight. The overlap period depends on issuer policy, token lifetime, and key compromise detection capability.

If a private signing key is compromised, treat it as an incident: suspend the issuer/key, update trust, revoke tokens/grants where possible, and investigate tokens accepted during the exposure window.

## Comprehensive Example

A SaaS platform serves two organizations, Partner A and Partner B. Each organization uses its own OP. An employee of Partner A is also a guest in Partner B.

1. The user opens the SaaS and chooses to sign in via Partner A.
2. The application looks up Partner A's issuer in the allowlist; it does not accept an arbitrary issuer URL from a query string.
3. The application fetches discovery metadata from the configured endpoint, verifies `issuer` matches exactly, and binds the JWKS URI to issuer A.
4. The user completes the OIDC Authorization Code Flow. The RP verifies the ID Token: signature from JWKS A, `iss` is issuer A, `aud` is the client ID, and expiration and `nonce` are valid.
5. The RP builds the identity key `(issuer-A, sub-1842)` and queries the membership directory. Results show the user belongs to tenant A and is a guest in tenant B.
6. The application displays both tenants in the allowed list. The user selects Partner B; the server verifies the guest membership is still active and binds `tenant-B` to the session context.
7. When calling the API, the backend verifies the access token has the API's audience, checks active tenant B, membership, and permissions on resource B.
8. If the user alters the `X-Tenant-ID` header to tenant C, the API rejects the request because the principal holds no membership in C.
9. If the user signs in via issuer B on another occasion, `(issuer-B, sub-1842)` is treated as a distinct identity key until a verified account linking workflow occurs.

This example illustrates that issuer, subject, and tenant are three distinct layers of information. The issuer allowlist defines trusted token sources; membership and policy determine which tenants can be selected and which resources can be accessed.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Trusting `iss` in an unverified JWT to fetch discovery | SSRF or attacker injects their own JWKS into the trust path | Look up issuer in allowlist first; bind discovery/JWKS to approved configuration. |
| Comparing issuers by hostname only | Mistakenly accepts another issuer path/tenant on the same domain | Compare issuer identifiers exactly per protocol rules. |
| Using `kid` or `jku` from the header as a key source | Key substitution or SSRF | Look up `kid` only in the verified JWKS URI; never fetch arbitrary URLs from tokens. |
| Accepting tokens with valid issuer but wrong audience | Tokens meant for other clients/APIs are misused | Validate `aud`, `azp`, and token profile for the exact recipient. |
| Using `sub` alone as a global user key | Two issuers can share the same `sub`, causing wrongful account merges | Use the `(iss, sub)` pair and verified account linking. |
| Selecting tenant solely from header/query/body | Tenant spoofing and cross-tenant data access | Check membership server-side and bind active tenant to trusted session/context. |
| Treating a `tenant_id` claim as access permission | The claim may only describe context, not current membership/permission | Define claim semantics, map external IDs, and check current policies. |
| Using email domain to auto-provision tenants | Guests, aliases, transferred domains, or unverified emails cause wrong permissions | Use domains only as hints; require verified issuer trust and membership. |
| Sharing one JWKS cache across all issuers | Keys from one issuer could verify tokens from another | Cache keys must include the issuer and corresponding JWKS configuration. |
| Dynamic discovery without URL/redirect limits | SSRF to internal networks or metadata services | Require HTTPS, allowlist hosts, block sensitive IPs, control redirects/DNS, and bound fetches. |
| Caching membership/tenant authorization too long | Removed tenant users retain access | Set risk-based TTL/invalidation; recheck permissions before sensitive operations. |
| Auto-falling back to another issuer on login error | Issuer mix-up or signing into the wrong organization | Preserve issuer binding in transactions; require explicit user/policy re-selection. |

## Testing Issuer Allowlisting and Tenant Selection

The test plan should cover:

- Token from an allowlisted issuer, valid audience, and valid signature: processed per policy.
- Token from an unregistered issuer: rejected before fetching discovery/JWKS.
- Token with `iss` differing from the selected issuer despite sharing a hostname: rejected.
- Discovery metadata with `issuer` mismatching configuration: metadata/JWKS not stored and issuer not accepted.
- Discovery/JWKS URI redirecting to loopback, private IP, or non-allowlisted host: blocked.
- Token with unknown `kid`: bounded JWKS refresh from trusted issuer; never fetches arbitrary `jku`.
- Token with right issuer but wrong `aud` or `azp`: rejected.
- Two issuers issuing the same `sub`: creates two distinct identity keys.
- User belonging to multiple tenants: can only select tenants within current membership.
- User whose membership is removed after login: session/API restricted per revocation SLA.
- Caller modifies `X-Tenant-ID`, path, or body to another tenant: API rejects.
- Resource ID belonging to another tenant while endpoint scope is valid: object-level policy still rejects.
- Suspended issuer: tokens/sessions/grants handled per policy; no automatic fallback to another issuer.
- Key rotation: token signed with new key verified after JWKS refresh; token signed with untrusted key rejected.

Record audit logs for internal issuer ID, client, identity reference, selected tenant, and decision. Do not log raw ID Tokens, access tokens, refresh tokens, or secrets.

## Key Takeaways

- Issuer allowlists must be pre-governed; never trust issuers provided by requests or unverified JWTs.
- Discovery metadata must have an `issuer` matching the configured issuer exactly; JWKS URIs must be bound to that issuer.
- Never fetch arbitrary `jku`/`x5u` from JOSE headers; `kid` only selects keys from trusted JWKS.
- Validate `iss`, `aud`, lifetimes, signatures, and token profiles; the right issuer does not imply the right audience.
- OIDC identities should be identified by `(iss, sub)`; email and standalone `sub` are insufficient to merge accounts across issuers.
- Issuer, client, subject, and tenant are distinct concepts; one issuer can serve multiple tenants.
- Tenant selection must be based on verified membership/relationships and selections within a server-approved list.
- Never trust `X-Tenant-ID`, URL paths, bodies, email domains, or undefined tenant claims as proof of authorization.
- Every API request must check tenant context, audience/scopes, and permissions on the specific resource.
- Dynamic onboarding, discovery, JWKS refresh, key rotation, and issuer suspension are all trust-boundary changes requiring auditing and testing.

## References

- [OpenID Connect Core 1.0 — Issuer Identifier and ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
