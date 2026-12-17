# Differences between open standards and provider-specific behavior

OAuth 2.0 and OpenID Connect (OIDC) define protocols for clients to interact with authorization servers and OpenID Providers. Open standards describe the meaning of endpoints, parameters, tokens, metadata, and exchange rules. However, each provider may implement different feature subsets, host endpoints at custom paths, enforce distinct policies, or add extensions. Therefore, OAuth/OIDC integrations must clearly distinguish what constitutes the standardized contract, what is an advertised capability, and what is behavior specific to a given provider.

Paths such as `/authorize`, `/token`, or `/userinfo` are not mandatory fixed routes across all systems. Clients need to know the issuer and discover or receive trusted endpoint configuration. Likewise, a parameter supported by one provider is not necessarily a standard OAuth parameter; a metadata field with a similar name does not necessarily share identical semantics unless defined by a specification.

Within `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, making this distinction enables building secure integrations across multiple identity providers, independent of any particular product, programming language, or framework. OAuth 2.0 supplies the authorization framework; OIDC adds identity authentication rules. Open standards form the interoperability baseline, while provider documentation describes the configuration and policies of a concrete deployment.

## Open standards, deployment profiles, and extensions

**Open standards** are published specifications with clear identifiers and versions, such as RFCs or OpenID Connect Core/Discovery. Specifications define protocol components, parameter names, data types, verification rules, and requirement keywords such as MUST, SHOULD, and MAY. When two systems conform to the same specification and compatible profiles, they share a common contract for interoperability.

A **deployment profile** selects a subset or combines multiple standards to satisfy specific requirements. For example, an organization may mandate that all user sign-in applications use OIDC Authorization Code Flow with PKCE, accept only specific signing algorithms, and require access tokens to carry an explicit audience. These rules can be stricter than the protocol's baseline minimum. A profile may be published by an organization or agreed upon between parties in an integration contract.

**Extensions** add functionality that the base standard did not define or fully specify. An extension may have its own RFC, such as Pushed Authorization Requests (PAR), JWT-Secured Authorization Request (JAR), JWT-Secured Authorization Response Mode (JARM), Resource Indicators, DPoP, or OAuth mTLS. When an extension has a public specification, it remains an interoperable standard; the client must confirm both sides support it and agree on the profile in use.

**Provider-specific behavior** covers how a product implements standards, chooses defaults, enforces administrative policies, presents consent UI, exposes custom claims, or adds non-standardized extensions. Provider-specific behavior can be valid so long as it complies with the relevant standards. If behavior violates a MUST requirement of a standard the product claims to support, it may represent a conformance deviation requiring evaluation as an implementation issue.

| Layer | Question it answers | Examples |
| --- | --- | --- |
| Open standard | What are the mandatory/recommended protocol mechanics and semantics? | RFC 6749, RFC 8414, OIDC Core, OIDC Discovery |
| Profile | How does the organization choose to use the standards? | Allow only Authorization Code + PKCE, require specific audience |
| Extension | What standardized additional mechanisms are used? | RFC 9126 PAR, RFC 9449 DPoP, RFC 8705 mTLS |
| Provider behavior | How does a specific product configure, default, and extend behavior? | Tenant path structure, custom scopes, custom claims, default token lifetimes |

Not every difference between providers is a standards violation. One provider may support fewer grant types, require stronger client authentication, or enforce stricter consent policies. What must be verified is whether the difference is permitted by the standard, documented, and compatible with the profile the application relies on.

## Foundational standards to recognize

The following specifications appear frequently in OAuth/OIDC systems:

| Specification | Primary scope |
| --- | --- |
| OAuth 2.0 (RFC 6749) | Roles, authorization endpoint, token endpoint, grants, and authorization framework. |
| Bearer Token Usage (RFC 6750) | How to send bearer access tokens and related errors. |
| OpenID Connect Core 1.0 | Authentication built on OAuth 2.0, ID tokens, UserInfo, and client/provider rules. |
| OAuth Authorization Server Metadata (RFC 8414) | Metadata for discovering an authorization server's issuer, endpoints, and capabilities. |
| OpenID Connect Discovery 1.0 | How to discover OpenID Provider configuration and the UserInfo endpoint. |
| PKCE (RFC 7636) | Binding an authorization code to the client that initiated the request. |
| OAuth Token Revocation (RFC 7009) | Endpoint and rules for requesting token revocation. |
| OAuth Token Introspection (RFC 7662) | Endpoint for resource servers to query token status and attributes. |
| Dynamic Client Registration (RFC 7591) | Registering clients via a registration endpoint. |
| OAuth 2.0 Security Best Current Practice (RFC 9700) | Modern security recommendations for OAuth deployments. |

Extensions may be adopted when architecture demands them:

- **RFC 9126 – PAR:** sends authorization requests directly to the authorization server over a back-channel before redirecting the browser.
- **RFC 9101 – JAR:** signs or encrypts authorization requests inside a Request Object.
- **RFC 9207 – Authorization Server Issuer Identification:** helps clients identify the issuer that generated an authorization response, mitigating authorization server mix-up.
- **RFC 8707 – Resource Indicators:** specifies the target resource so the authorization server issues tokens scoped for that API.
- **RFC 8705 – OAuth mTLS:** uses mutual TLS for client authentication and/or sender-constrained tokens.
- **RFC 9449 – DPoP:** binds tokens to a client key using application-layer proofs.

A product advertising OAuth 2.0 or OIDC support does not automatically support all RFCs and extensions. Check capability metadata and documentation for the deployed version.

## Endpoints are discovered addresses, not fixed paths

An authorization server can host endpoints on different hosts or paths. For instance, one service might use `https://login.example.com/tenant-a/oauth2/authorize`, while another uses `https://identity.example.net/connect/authorize`. Path names reflect provider organization; endpoint semantics come from standards and published metadata.

Commonly encountered endpoints:

| Endpoint | Purpose | Related specification |
| --- | --- | --- |
| Authorization endpoint | Receives authorization requests via browser or user agent. | OAuth 2.0, OIDC Core |
| Token endpoint | Exchanges authorization codes or other grants for tokens; processes refresh tokens. | OAuth 2.0 |
| JWKS URI | Provides the public key set for clients/resource servers to verify token signatures per profile. | JWK (RFC 7517), OIDC Discovery, RFC 8414 metadata |
| UserInfo endpoint | Returns user information for a valid access token in OIDC. | OIDC Core |
| Registration endpoint | Receives dynamic client registration requests. | RFC 7591 |
| Revocation endpoint | Receives token revocation requests. | RFC 7009 |
| Introspection endpoint | Allows resource servers to check token status and attributes. | RFC 7662 |
| PAR endpoint | Receives authorization requests over a back-channel. | RFC 9126 |
| End-session endpoint | Processes logout requests per the supported OIDC logout profile. | OIDC RP-Initiated Logout |

Not every server implements every endpoint. For example, an authorization server might omit introspection if resource servers rely solely on self-verifying JWT access tokens; a provider might disable dynamic registration. Endpoints may also require separate authentication or be exposed only on internal networks.

## Discovering OAuth and OIDC metadata

Instead of guessing endpoint paths, clients can use metadata discovery. Two related mechanisms exist with distinct document names and URL rules:

- **OAuth Authorization Server Metadata**, defined in RFC 8414, describes the issuer, endpoints, and capabilities of an authorization server.
- **OpenID Connect Discovery**, part of the OIDC suite, describes an OpenID Provider's configuration, including endpoints and authentication capabilities.

Common URLs typically take forms like `/.well-known/oauth-authorization-server` for OAuth metadata or `/.well-known/openid-configuration` for OIDC discovery. When an issuer includes a path, the well-known URL construction rules of the two specifications differ slightly; clients must follow the exact specification rather than guessing string concatenation. Some providers also use tenant structures or custom domains described in separate documentation.

Metadata is normally a JSON document. The condensed example below illustrates common fields, not a complete mandatory schema for every deployment:

```json
{
  "issuer": "https://id.example.com/tenant-a",
  "authorization_endpoint": "https://id.example.com/tenant-a/authorize",
  "token_endpoint": "https://id.example.com/tenant-a/token",
  "jwks_uri": "https://id.example.com/tenant-a/keys",
  "userinfo_endpoint": "https://id.example.com/tenant-a/userinfo",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token"],
  "code_challenge_methods_supported": ["S256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"]
}
```

Some fields describe capabilities available on the server without asserting every client may use them. For example, `grant_types_supported` does not prove a specific client has that grant enabled; `scopes_supported` does not mean users have consented; `token_endpoint_auth_methods_supported` does not mean every method suits your application's client type.

Important fields typically include:

| Metadata field | How to use |
| --- | --- |
| `issuer` | Issuer identifier. Clients must verify an exact match in metadata and compare against the configured issuer and ID token `iss` claim. |
| `authorization_endpoint` | Address to initiate authorization requests. |
| `token_endpoint` | Address to exchange codes, refresh tokens, or process other grants. |
| `jwks_uri` | Address to fetch public keys for signature verification. |
| `userinfo_endpoint` | OIDC endpoint for retrieving additional user claims. |
| `registration_endpoint` | Client registration endpoint if supported. |
| `revocation_endpoint` | Token revocation endpoint if supported. |
| `introspection_endpoint` | Introspection endpoint if supported. |
| `response_types_supported` | Response types supported by the server. |
| `grant_types_supported` | Grant types supported by the server. |
| `scopes_supported` | Scopes advertised by the server; this field may be omitted. |
| `token_endpoint_auth_methods_supported` | Client authentication methods at the token endpoint. |
| `id_token_signing_alg_values_supported` | ID token signing algorithms advertised by the provider in OIDC Discovery. |
| `code_challenge_methods_supported` | Advertised PKCE methods if metadata supports this field. |

Metadata may include extension fields with proprietary names or names registered under an extension. Clients should interpret fields only when backed by a specification or reliable documentation explaining their semantics. Unknown fields should generally be ignored per metadata rules rather than assumed to represent a standard feature.

## Verifying capabilities before integrating

Clients should identify the minimum required feature set and compare it against provider metadata and documentation. For example:

1. The application requires Authorization Code Flow; verify `response_types_supported` includes `code` and the corresponding grant is supported.
2. The application uses PKCE; verify `S256` is supported and check provider policy requirements.
3. The client is confidential; select a token endpoint authentication method advertised by the provider that the client can implement securely.
4. The client verifies ID tokens; check signing algorithms supported by the provider and intersect them with the application's secure allowlist.
5. The API requires resource-specific access tokens; check whether the provider supports audience/resource parameters or an equivalent issuance mechanism.
6. The system requires logout, revocation, introspection, or refresh token rotation; confirm the exact endpoints, behaviors, and conditions.

Never choose an algorithm by picking the first element in a metadata array. Clients must maintain an evaluated algorithm allowlist, choose a mutually supported secure algorithm, and verify actual signatures. If no safe intersection exists, the integration must fail explicitly rather than downgrading to an unwanted algorithm.

The diagram below illustrates the path from a trusted issuer to capability decisions:

```mermaid
flowchart TD
    A[Trusted configured issuer] --> B[Discover metadata over HTTPS]
    B --> C{Metadata issuer matches exactly?}
    C -- No --> X[Reject configuration]
    C -- Yes --> D[Validate endpoints and capabilities]
    D --> E[Cross-check against client profile and allowlist]
    E --> F{Safe shared feature set exists?}
    F -- No --> Y[Halt and require compatible configuration]
    F -- Yes --> G[Save configuration and execute OAuth/OIDC flow]
```

## Common provider differences

Providers can support the same standard while still differing in configuration and policy. Distinguish differences in addresses, capabilities, profiles, and operational behavior.

**Issuers and tenants.** A provider may assign separate issuers per tenant, realm, organization, or custom domain. One issuer may have a path; another tenant may use a different hostname. Never strip paths, change case, remove trailing `/`, or normalize URLs at will when matching issuers. Use the exact configured issuer and metadata-published value.

**Endpoints and discovery.** Some providers share one host for all endpoints, while others separate domains for authorization, token, keys, and UserInfo. Some deployments offer full discovery; others require tenant-specific discovery or manual configuration. Endpoints must come from verified metadata or trusted configuration, never guessed from familiar paths.

**Scopes and audiences.** Standard OIDC scopes such as `openid`, `profile`, and `email` have semantics defined in OIDC. API scopes such as `orders.read` or `api://orders/access` are normally named by the provider/resource server. Specifying audience may use the `resource` parameter per RFC 8707, a provider-specific parameter, or client portal configuration. Never assume `scope` and `audience` are interchangeable.

**Access tokens and claims.** OAuth does not require access tokens to be JWTs. Tokens can be opaque or follow a profile such as JWT Access Token Profile (RFC 9068). Some providers issue JWTs with custom claims; others issue only opaque strings. Resource servers must follow the issuer's token contract, validating audience and permissions rather than decoding every access token and relying on unguaranteed claims.

**Client authentication.** One provider may support `client_secret_basic`, `client_secret_post`, `private_key_jwt`, or mTLS, while another enables only a subset. Clients should prefer methods matching their key-protection posture and organizational policy, avoid putting secrets in request bodies unnecessarily, and never use methods unconfirmed by metadata/documentation.

**Refresh tokens.** Policies vary regarding whether refresh tokens are issued, lifetimes, rotation, reuse detection, session caps, and re-issuance conditions. Receiving a refresh token on one sign-in does not guarantee receiving one next time if consent, scopes, client settings, or policies change. Clients must handle refresh failures and prompt the user to re-authenticate.

**Consent and strong authentication.** Consent screens, administrator consent, MFA, step-up authentication, session duration, and `acr`/`amr` claims depend on the provider and organizational policy. OIDC provides ways to pass hints like `prompt`, `max_age`, and `acr_values`, yet providers support varying values and assurance levels. Clients must never assume that sending `acr_values` guarantees that level was achieved; verify the result per contract.

**Logout and revocation.** OIDC RP-Initiated Logout defines how clients initiate logout, yet providers may add or restrict parameters. Logging out of the provider, clearing the application session, revoking refresh tokens, and invalidating access tokens are distinct actions. Confirm the exact behavior of each endpoint.

**Errors and operational limits.** Standard error codes such as `invalid_request`, `invalid_client`, `invalid_grant`, or `unauthorized_client` carry defined semantics. Providers may add custom error codes, correlation IDs, rate limits, CAPTCHA triggers, or account lockout flows. Clients should handle standard error codes first, rely on extensions only when clearly documented by the provider, and never expose sensitive details to end users.

## What metadata does not guarantee

Metadata is very useful, yet it is not a promise that every feature is enabled for every client. Key limitations:

- Metadata advertises server-level capabilities; client registration and tenant policy can restrict individual applications.
- `scopes_supported` is not a list of permissions every user has consented to.
- `response_types_supported` and `grant_types_supported` do not replace checking which flows a specific client is permitted to use.
- `jwks_uri` tells where to fetch public keys; it does not prove the issuer is trustworthy. Trust must begin from an issuer configured via a trusted channel.
- `token_endpoint_auth_methods_supported` describes methods the server supports; the client still needs the right method registered and the ability to protect credentials.
- Having `revocation_endpoint` in metadata does not guarantee every resource server immediately rejects revoked access tokens. Effectiveness depends on how tokens are validated.
- Having a logout endpoint in metadata does not guarantee application sessions are cleared or sessions across other applications are terminated.

Accordingly, metadata must be read alongside provider documentation, client configuration, and the organization's security profile.

## Safety when fetching and using metadata

Discovery is one step in the trust chain. If an attacker controls the issuer or metadata URL, the client could be sent to a fake authorization endpoint, submit codes to the wrong token endpoint, or download attacker-controlled public keys.

Principles to apply:

1. **Start from a trusted issuer.** The issuer should come from administrative configuration, verified onboarding, or an approved provider list. Never take an arbitrary issuer from user parameters and fetch metadata automatically.
2. **Use HTTPS and verify certificates.** Never disable TLS checks to work around environment issues. If using custom domains, verify domains and certificate configuration during onboarding.
3. **Match issuer exactly.** The `issuer` value in metadata must match the configured issuer. The `iss` claim in ID tokens must match the trusted issuer per OIDC rules.
4. **Control fetched URLs.** Metadata can point to `jwks_uri` or other endpoints. Apply network policies to prevent SSRF, block unauthorized internal addresses, restrict redirects, and validate target hosts.
5. **Verify tokens independently of discovery.** Even with valid metadata, clients must still verify signature, issuer, audience, lifetime, nonce, and mandatory claims of ID tokens. Resource servers must verify access tokens per the API profile.
6. **Cache with controls.** Cache metadata and JWKS to avoid repeated fetches, while honoring cache headers and refreshing when encountering a new `kid` or rotation-related verification failures. Never cache indefinitely.
7. **Handle key rotation safely.** Providers may publish multiple keys in JWKS during transitions. Clients should select keys by `kid` and permitted algorithms, refresh JWKS safely, and never fetch keys from untrusted URLs inside token headers.
8. **Scope configurations by issuer.** Never cross-use tokens, keys, or endpoints from one tenant for another tenant. Each issuer requires isolated configuration and caches.

If discovery fails, never silently fall back to default endpoints or similar-looking issuers. Report a configuration error, fail closed, and require an administrator to re-verify the issuer/metadata. For providers lacking discovery support, approved manual configuration with versioning and clear update procedures may be used.

## Example multi-provider integration

Suppose a platform needs sign-in from two OpenID Providers. Provider A publishes full OIDC Discovery, supporting Authorization Code, PKCE `S256`, JWKS, and UserInfo. Provider B uses per-tenant issuers, enables only select endpoints, and requires `private_key_jwt` for confidential clients.

A robust integration approach:

1. An administrator registers each provider's exact issuer and verifies issuer ownership/trust.
2. The client fetches discovery metadata over HTTPS, confirms exact issuer matches, and stores endpoints and capabilities per issuer.
3. For Provider A, the client selects Authorization Code + PKCE and a token endpoint auth method matching its registered client type.
4. For Provider B, the client consults documentation and metadata to handle tenant structure, configures `private_key_jwt`, protects the private key, and registers the corresponding public key.
5. For both providers, the client allows only allowlisted algorithms, verifies ID tokens against issuer and audience, validates nonce, and links accounts using the `(issuer, subject)` pair.
6. When calling APIs, the client uses access tokens with the right audience/resource. APIs validate tokens per the format and profile published by the issuer, never assuming both providers emit the same token format.
7. Differences in refresh, logout, consent, and claim mapping live in documented per-provider adapters/configurations while core protocol handling adheres to open standards.

Multi-provider integration does not mean writing an ad-hoc flow for every product. Core logic can follow shared standards while verified differences sit cleanly at the provider boundary. This reduces reliance on implicit behavior and makes provider changes easier to evaluate.

## Checklist when reviewing provider documentation

Before taking a provider into production, record at minimum:

| Area | What to verify |
| --- | --- |
| Issuer and discovery | Exact issuer; discovery URL; tenant/custom domain rules; issuer value in metadata. |
| Endpoints | Authorization, token, JWKS, UserInfo, and optional endpoints such as revocation, introspection, registration, PAR, logout. |
| Flows and PKCE | Response types, grant types, `S256`, PKCE requirements, and client restrictions. |
| Client authentication | Public/confidential type; token endpoint auth method; how secrets/certificates/keys are provisioned and rotated. |
| Tokens | Access token format; audience/resource; ID token algorithms and claims; lifetimes and clock skew. |
| Scopes and consent | Standard and custom scopes; admin consent; incremental permission requests; tenant limits. |
| Sessions and revocation | Refresh tokens, rotation/reuse detection, logout, revocation, introspection, and invalidation latency. |
| Errors and operations | Error codes, rate limits, retry/backoff, correlation IDs, metadata/JWKS caching, key rotation, and change schedules. |
| Extensions | Specific RFCs/extensions, versions, capability metadata, and activation conditions. |

For each difference, document the source reference, verification date, applicable tenant/environment, and tests proving the behavior. If documentation is unclear, treat that behavior as unconfirmed and verify with the provider or test in a staging environment before relying on it.

## Common integration mistakes

- **Hard-coding endpoints by familiar names.** Paths can vary by issuer, tenant, or version. Use discovery or approved manual configuration.
- **Using OAuth metadata instead of OIDC Discovery without checking the profile.** The two mechanisms are related but not identical. Clients need metadata appropriate for OIDC authentication.
- **Over-normalizing issuers.** Never strip paths, swap host aliases, or add/remove `/` before matching. Use the exact issuer value.
- **Assuming every metadata field is required or always present.** Check REQUIRED/RECOMMENDED/OPTIONAL rules in the exact specification and handle absent optional fields.
- **Treating metadata as granted permissions.** Server capabilities, client permissions, user consent, and API authorization are separate layers.
- **Relying on provider-specific claims without a contract.** Rely only on standardized or clearly documented, tested, and version-managed claims.
- **Decoding access tokens to infer format.** OAuth does not require access tokens to be JWTs. Resource servers must follow the agreed token profile.
- **Failing to monitor metadata/JWKS changes.** Endpoints or keys can change. Caching and refreshes must follow policy, and unexpected issuer or endpoint changes must trigger alerts.
- **Relying on undocumented observed behavior.** Defaults can change across tenants or versions. Document, test, and obtain explicit commitments.

When reading provider documentation, separate three questions: which standard defines the behavior, which extension/profile is in use, and which provider-specific policy is configured for the tenant/client. If a difference affecting issuer, endpoints, tokens, permissions, or session lifecycle is undocumented, do not guess. Verify it via metadata, specifications, and controlled testing before going live.
