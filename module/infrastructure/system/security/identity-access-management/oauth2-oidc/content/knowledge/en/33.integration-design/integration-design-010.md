# Documenting Token Contracts and Party Responsibilities

An OAuth 2.0 and OpenID Connect (OIDC) system can span multiple teams and services: the authorization server issues tokens, clients initiate login or authorization flows, resource servers protect APIs, gateways forward requests, and operations teams manage keys and sessions. If each party interprets claims, scopes, lifetimes, or revocation semantics on its own, an integration may work under normal conditions yet fail during key rotation, version upgrades, or incident response.

A token contract specifies precisely which tokens are issued, where they are used, what information they carry, which parties are trusted, and which checks each component must perform. A responsibility contract defines who configures, deploys, monitors, and manages changes. Both parts must be documented together so all parties interpret tokens consistently across the entire lifecycle.

## 1. What problems does a token contract solve?

An access token is a credential for a client to access a resource server. An OIDC ID Token is an authentication assertion intended for the OIDC client. A refresh token is used at the authorization server to obtain a new access token. These tokens serve different purposes and consumers; they cannot be used interchangeably merely because they share the JWT format.

An integration contract must answer at a minimum:

- Who issues tokens, and which issuers must resource servers trust?
- Which APIs or clients are the tokens intended for, and how is that expressed via audience?
- Are tokens JWT or opaque; if JWT, which profile and algorithms are accepted?
- Which claims are required, which are optional, and what are the data types and semantics of each claim?
- Which scopes or permissions authorize which operations?
- How long do tokens live, and how are they refreshed and revoked?
- How are signing keys published, cached, and rotated?
- Which party is responsible for validating tokens, checking object-level permissions, protecting credentials, and responding to incidents?
- Which changes are backward-compatible, how are they coordinated, and until when are older versions supported?

The contract must be concrete enough for two teams to implement independently and test unambiguously. Statements like "allow if token is valid" or "use appropriate scopes" fail to specify verification and authorization conditions.

## 2. Distinguishing token types in the contract

| Token type | Purpose | Primary consumer | What to document in the contract |
|---|---|---|---|
| Access token | Access APIs or resource servers | Resource server | Audience, scopes, token profile, claims, lifetime, verification method, and sender constraints |
| ID Token | Convey authentication result to OIDC client | OIDC client | Issuer, audience matching client ID, signature, `nonce`, lifetime, and OIDC rules |
| Refresh token | Request new access tokens | Authorization server | Permitted clients, rotation, reuse detection, binding, revocation, and storage |
| Authorization code | Exchanged for tokens in Authorization Code Flow | Token endpoint | Client, redirect URI, short lifetime, single-use, and PKCE binding |
| Token Exchange output | New token for a target resource or downstream context | Target resource server | Subject, actor if present, requested/issued token type, audience, scopes, and delegation policy |

Never send an ID Token to an API in place of an access token. APIs must check tokens against the resource-server profile and their own audience. OIDC clients must verify ID Tokens per OIDC, including client audience and `nonce` when a nonce was sent in the transaction.

The contract must also specify token format. OAuth does not mandate JWT access tokens. With JWTs, resource servers can verify signatures and claims locally per the agreed profile. With opaque tokens, resource servers typically use introspection or a trusted status-lookup mechanism. Never assume every access token is decodable or every JWT is an access token.

## 3. Parties and responsibility boundaries

A typical integration involves the following parties:

| Party | Primary responsibilities | Must not assume |
|---|---|---|
| Authorization server / OpenID Provider | Authenticate users when needed, manage consent, authenticate clients, issue tokens, publish metadata/JWKS, refresh, and revoke | Cannot enforce every per-record business permission rule inside APIs |
| OAuth/OIDC client | Initiate the right flow, protect `state`/`nonce`/verifiers, store tokens safely, send the right token to the right API, and handle errors | Must not self-grant permissions from frontend claims or embed client secrets in public clients |
| Resource server / API | Verify token, issuer, audience, lifetime, scopes, sender binding, and per-resource permissions | Must not rely solely on a valid signature or `active=true` to allow all operations |
| API gateway / reverse proxy | Protect transport, route, rate-limit, and forward verified identity per contract | Must not strip or spoof certificate, issuer, tenant, or client context |
| Business / data owner | Define permissions, resource ownership rules, tenant boundaries, and audit requirements | Should not leave role/scope semantics to infrastructure teams to guess |
| Platform / operations team | Manage certificates, keys, secrets, endpoints, caches, monitoring, backups, and runbooks | Must not write tokens or private keys into routine logs and telemetry systems |
| Security / governance team | Approve profiles, algorithms, trust policies, risk changes, and incident processes | Must not alter an active contract without notifying dependent parties |

An organization may combine multiple roles within one team. Even so, the documentation should state explicitly which role is being performed and who holds final accountability when failures or changes occur.

## 4. Specifying issuers, clients, and resource servers

The issuer identifies the authorization server that issued the token. Resource servers must configure trusted issuers and match `iss` under the agreed exact rules. Never automatically trust a new issuer simply because a token contains that issuer's URL.

The Client ID identifies a registered application. The contract must record which client can use which grant types, redirect URIs, client authentication methods, and target resources/audiences. Public clients such as SPAs or native apps cannot hold shared client secrets; Authorization Code with PKCE is the standard choice. Confidential clients must authenticate at the token endpoint using their registered method.

Audience identifies the resource server or resource group a token is issued for. The contract should list exact `aud` values for each API. A token with Order API's audience is not automatically accepted by Shipping API. If tokens carry multiple audiences, define how they are checked and restrict acceptance scope.

Example integration config table:

| Component | Illustrative value | Rule |
|---|---|---|
| Issuer | `https://identity.example.com/` | Trust only registered issuers |
| Client ID | `orders-web` | Used by registered web client |
| Resource/Audience | `https://api.example.com/orders` | Only Order API accepts this access token |
| Token endpoint | `https://identity.example.com/oauth2/token` | Call over HTTPS only |
| JWKS URI | Sourced from trusted issuer metadata | Cache and refresh per key policy |
| Scopes | `orders:read`, `orders:create` | Each endpoint declares required scopes |

URLs and IDs above are examples only. Development, staging, and production require separate configurations; never mix issuers, client IDs, redirect URIs, or keys across environments.

## 5. Documenting token profiles and claims

For JWT access tokens, the contract must specify the profile. If using the JWT Profile for OAuth 2.0 Access Tokens per RFC 9068, follow the profile's requirements, including an appropriate `typ` such as `at+jwt` or `application/at+jwt`, required claims, and validation rules. If using a custom profile, document differences clearly and prevent resource servers from confusing tokens with ID Tokens or other JWT types.

A claim table can follow this structure:

| Claim | Required? | Data type | Semantics and validation |
|---|---|---|---|
| `iss` | Yes per chosen profile | String | Issuing authority; must match trusted configuration |
| `sub` | Per profile | String | Subject scoped to issuer; do not assume it is an email |
| `aud` | Yes per chosen profile | String or array of strings | Must include the current resource server |
| `exp` | Yes per chosen profile | NumericDate | Expiration timestamp, Unix seconds |
| `iat` | Yes per chosen profile | NumericDate | Issued-at timestamp, Unix seconds |
| `jti` | Per profile/policy | String | Token identifier, useful for audits or stateful denylists |
| `client_id` | Per profile | String | Client that requested the token |
| `scope` | Per profile and policy | String | Granted scopes, typically space-delimited |
| `nbf` | Optional | NumericDate | Token must not be used prior to this time |
| `tenant_id` | Extension claim if used | String | Tenant context; trust only after verifying token and membership |
| `act` | When delegating | Object | Actor acting on behalf of subject per policy |
| `cnf` | When sender-constrained | Object | Sender proof binding details, e.g., certificate or DPoP key |

Not every system uses every claim above. The contract must mark clearly which claims are required, optional, forbidden, and what happens when a claim is missing or mistyped. Never write merely "tenant claim"—specify exact name, namespace, type, authorized issuer, and how the API checks membership.

### JWT access token example

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-17",
  "aud": ["https://api.example.com/orders"],
  "client_id": "orders-web",
  "iat": 1796383000,
  "exp": 1796386600,
  "jti": "token-7f31a2c9",
  "scope": "orders:read orders:create",
  "https://api.example.com/claims/tenant_id": "northwind"
}
```

This example illustrates fields that may appear in an access token. Real systems must use timestamps, issuers, audiences, claim names, and values defined in their own contracts. Avoid putting unnecessary personal data in payloads; JWT signatures do not encrypt contents.

## 6. Defining scopes and API permissions

Scopes should be described in business terms and mapped to concrete endpoints or operations. A scope list containing only names without semantics leads clients to over-request or resource servers to interpret scopes inconsistently.

Example scope table:

| Scope | Permits | Does not inherently permit |
|---|---|---|
| `orders:read` | Reading orders the principal is authorized to access | Reading all orders or another tenant's data |
| `orders:create` | Creating orders within a valid tenant context | Creating orders for arbitrary tenants |
| `orders:update` | Updating fields permitted by policy | Changing order ownership or tenant |
| `orders:cancel` | Requesting order cancellation per business rules | Bypassing order state or owner checks |

Scopes generally express API-level permissions granted to a client; membership, roles, and object-level permissions may require separate checks. If an API uses both scopes and roles, the documentation must state how they combine—for example, scopes as a necessary condition while tenant and object policies act as additional conditions.

Never automatically map a broad role like `admin` to every scope. Document who can grant scopes, whether consent is required, whether scopes are constrained by resource or tenant, and how the system behaves when clients request unauthorized scopes.

## 7. Documenting token issuance, usage, and refresh workflows

The contract should record permitted flows for each client type:

| Client type | Typical flow | Controls to document |
|---|---|---|
| SPA/public browser client | Authorization Code + PKCE | Redirect URI, `state`, PKCE `S256`, CORS if needed, token storage, and XSS controls |
| Native mobile app | Authorization Code + PKCE via external user-agent | Claimed HTTPS/custom redirect URI, `state`, `nonce`, verifier, and secure storage |
| Web app with backend | Authorization Code | Client authentication, redirect URI, session cookie, CSRF, and server-side token storage |
| Service-to-service | Client Credentials or Token Exchange | Workload identity, client authentication, audience, scopes, TTL, and sender constraints |

Never use Implicit Grant for new clients. Public clients must not rely on client secrets embedded in JavaScript or installation packages. The contract must state the token endpoint, client authentication method, and callback handling.

### Refresh tokens

When refresh tokens are issued, the document must specify:

- Which clients and grants may receive refresh tokens.
- Whether refresh tokens rotate; how old tokens are handled after exchange.
- How reuse detection works and how the system reacts when reuse is detected.
- Whether refresh tokens are sender-constrained via mTLS or DPoP.
- TTL, idle timeout, absolute lifetime, and revocation conditions.
- Handling when a user logs out, a client is disabled, or consent is withdrawn.

Clients must store refresh tokens as high-value credentials, exclude them from logs, and never share them across apps or devices outside policy. With rotation, clients must handle concurrent requests so two refreshes do not reuse the same old token.

### Revocation and introspection

The contract must define the revocation endpoint, which clients may call it, which token types can be revoked, and when changes take effect. With self-contained JWTs, resource servers verifying locally may keep accepting tokens until expiration unless an additional state mechanism exists. When fast revocation is required, introspection, denylists, session checks, or short TTLs may be needed.

For introspection, specify which resource servers may call it, how resource servers authenticate, `active` semantics, returned metadata, cache TTLs, and behavior when the endpoint fails. `active: true` does not replace API audience, scope, or authorization policies.

## 8. Signature verification and JWKS management contract

If access tokens are signed JWTs, documentation must specify:

- Permitted signing algorithms and denied algorithms.
- How issuer metadata and JWKS are retrieved from trusted sources.
- How keys are selected by `kid`, checking key type and intended usage.
- JWKS cache duration, refresh conditions on unknown `kid`, and retry limits.
- Procedures for publishing new keys, overlap windows with both old and new keys, and removing old keys.
- Response procedures when a private key is compromised or requires emergency revocation.
- Behavior when the JWKS endpoint is temporarily unreachable.

Never fetch keys from arbitrary URLs specified in JWT headers. `kid` is only a lookup hint inside the trusted issuer's JWKS; it does not validate a token. Resource servers must verify signatures before trusting claims.

Example rotation workflow:

1. Authorization server generates a new key pair and publishes the public key in JWKS.
2. Resource servers refresh JWKS per cache policy and recognize the new `kid`.
3. Authorization server begins signing tokens with the new private key.
4. Resource servers verify new tokens with the new public key while retaining the old public key during the transition window for unexpired old tokens.
5. Once old tokens expire plus a reasonable clock skew buffer, the authorization server removes the old public key.
6. If key compromise occurs, execute a dedicated emergency procedure rather than waiting for routine rotation.

Exact timelines, cache TTLs, and old-key retention windows must be recorded in operational agreements based on token TTLs and resource server refresh capabilities.

## 9. Sender constraints and special requirements

If the system uses sender-constrained tokens, the contract must specify the mechanism and verification responsibilities:

- **mTLS certificate-bound tokens:** the authorization server binds tokens to certificate thumbprints, typically via `cnf.x5t#S256`; resource servers must verify client certificates on the TLS connection or receive authenticated metadata from a trusted gateway and match the thumbprint.
- **DPoP-bound tokens:** clients send DPoP proofs signed with the corresponding private key; resource servers verify the proof, HTTP method, URI, timestamp, `jti`, nonce if used, and bound key thumbprint in `cnf.jkt`.

Do not simply enable mTLS at the token endpoint and assume all access tokens are certificate-bound. The contract must distinguish client authentication from certificate-bound access tokens. Likewise, resource servers must never accept a DPoP-bound token as a plain bearer token when the proof is missing.

## 10. Error and API response contract

Parties must agree on errors at the token endpoint and resource servers so clients handle failures consistently without leaking internal details.

| Scenario | Typical response | Handling responsibility |
|---|---|---|
| Missing, invalid, or expired access token | HTTP 401; optionally `invalid_token` per Bearer challenge | Client acquires new credential or prompts re-login per flow |
| Valid token lacking required scope | HTTP 403; optionally `insufficient_scope` | Client does not retry endlessly; requests right permissions if business flow allows |
| Audience not intended for the API | Reject as invalid token | Client requests token for right resource/audience; API never accepts tokens meant for other APIs |
| Introspection endpoint timeout | Temporary error per API policy | Resource server enforces agreed fail-closed/fallback behavior |
| Used authorization code or invalid PKCE | Token endpoint returns matching OAuth error, typically `invalid_grant` | Client starts a new transaction; never retries old code endlessly |
| Client authentication failed | Client authentication error at token endpoint | Client owner inspects credentials/certificates and configuration |
| Scope or grant not allowed | Appropriate OAuth error such as `invalid_scope` or `unauthorized_client` | Client adjusts request per contract; never self-escalates permissions |

Never leak sensitive details in error descriptions such as whether a token exists, signature internals, internal keys, or account data. Correlation IDs may be returned so operations teams can safely look up logs.

## 11. Sample contract document structure

An integration document can follow the structure below. Values are illustrative examples showing what needs to be filled in.

```yaml
contract:
  name: orders-api-oauth-contract
  version: 1
  environment: production

issuer:
  identifier: https://identity.example.com/
  metadata_source: trusted-issuer-configuration
  jwks_source: issuer-metadata

client:
  client_id: orders-web
  client_type: confidential-web
  grant_types:
    - authorization_code
  pkce: S256
  redirect_uris:
    - https://orders.example.com/oidc/callback

resource:
  audience: https://api.example.com/orders
  token_format: jwt
  token_profile: rfc9068
  accepted_algorithms:
    - RS256

claims:
  required:
    iss: string
    sub: string
    aud: string_or_array
    exp: numeric_date_seconds
    iat: numeric_date_seconds
    client_id: string
    scope: space_delimited_string
  custom:
    tenant_id:
      type: string
      required: true
      meaning: tenant_context_for_this_token

scopes:
  orders:read:
    operations:
      - GET /orders
  orders:create:
    operations:
      - POST /orders

lifecycle:
  access_token_ttl_seconds: 600
  refresh_token_policy: rotation_with_reuse_detection
  revocation_endpoint: configured_by_issuer
  introspection: disabled_for_this_resource

operations:
  jwks_cache_policy: documented_separately
  incident_contact: owning_security_team
  compatibility_window: documented_release_policy
```

This is an illustrative structural template, not a ready-to-use OAuth standard schema. Teams must replace placeholder values with approved configurations, define terminology clearly, and link to authoritative operational docs. Never record client secrets, private keys, or live tokens in contracts.

## 12. Versioning and managing contract changes

A token contract is an interface between systems. Changing a claim or scope can break resource servers even when endpoints and JWT formatting remain unchanged. Classify changes prior to release:

| Change type | Example | Coordination approach |
|---|---|---|
| Adding optional claim | Adding optional `department` | Older resource servers must ignore unknown claims; communicate purpose and timing |
| Adding required claim | API begins requiring `tenant_id` | Phased upgrade of issuer and resource servers; do not release before recipients are ready |
| Changing claim type | `roles` from string to array | Breaking change; requires versioning or time-bounded dual-read/dual-write transition |
| Changing scope semantics | `orders:read` alters data boundaries | Must assess existing permissions, consent, APIs, and audits; do not merely edit descriptions |
| Changing issuer/audience | Migrating authorization server or API | Requires trust migration, fresh tokens, transition period, and retiring old config |
| Changing algorithms/keys | Rotation or retiring legacy algorithms | Follow key rotation procedure; test clients and resource servers before cutover |
| Reducing TTL or changing refresh policy | Shorter access tokens, mandatory refresh rotation | Assess impact on clients, retries, concurrency, and resilience |

Compatibility rules should be documented explicitly: resource servers ignore unknown extension claims unless required; never alter the type or semantics of existing claims within the same version; new scopes are not automatically granted to older clients; new required claims need version bumps and migration windows.

Every change needs an owner, rationale, risk assessment, consumer list, announcement date, effective date, dual-support window, deprecation date, and rollback plan. Emergency changes due to key or credential compromise may follow an expedited workflow, yet decisions and impact scope must still be documented.

## 13. Cross-party contract testing

Documentation is only valuable when backed by tests. Authorization servers and resource servers should share test vectors or contract tests covering:

- Valid tokens with matching issuer, audience, lifetime, and scopes.
- Tokens with invalid signatures, disallowed algorithms, wrong `iss`, or `aud` not targeting the API.
- Expired tokens, pre-`nbf` tokens, mistyped claims, or missing required claims.
- ID Tokens sent to APIs instead of access tokens.
- Missing scopes, ungranted scopes, or new scopes not yet supported by consumers.
- Tenant claims mismatched against requested tenants and revoked memberships.
- JWTs with new `kid` during rotation, unknown `kid`, and temporary JWKS endpoint failures.
- Opaque tokens with active/inactive introspection, timeouts, and metadata-deficient responses.
- Sender-constrained tokens sent with valid and invalid proofs.
- Refresh rotation, refresh token reuse, revocation, and logout.
- Error responses free of credentials or internal details.

Each test vector should record sanitized inputs, expected outcomes, responsible parties, and contract version. Never place real production tokens inside tests, tickets, or shared documentation.

## 14. Runbooks and shared operations

The contract must link to runbooks for scenarios affecting multiple parties simultaneously:

- **JWKS unreachable:** within what bounds cached keys remain usable, how unknown `kid` is handled, and when to fail closed.
- **Signing key compromise:** who has authority to halt signing, publish new keys, invalidate tokens, refresh caches, and notify resource servers.
- **Client secret or private key compromise:** who rotates credentials, updates workloads, revokes related tokens, and confirms old clients stopped working.
- **Refresh token reuse:** how token families are locked, sessions ended, audits recorded, and users prompted to re-authenticate.
- **Wrong scope/audience:** which teams update authorization policies, client registrations, and resource server contracts.
- **Issuer migration:** dual-trust duration, issuing new tokens, handling old tokens, and retiring legacy trust.
- **Token leakage:** how logs/traces are contained, credentials revoked, copies scrubbed, and impacted personal data assessed.

Define measurable operational targets: maximum JWKS update time, revocation reflection time, key incident response time, contract change notice period, and audit retention. Never commit to SLAs that parties lack the observability or capability to meet.

## 15. Common documentation mistakes

- **Showing only a JWT example without verification rules:** consumers may assume claims are optional or trust tokens from other issuers. Document the exact profile and validation steps.
- **Omitting explicit audience:** tokens may be accepted at unintended APIs. Every resource server must have a defined audience.
- **Conflating ID Tokens and access tokens:** leads APIs to misuse authentication assertions as access credentials. Specify consumers and purposes for each token.
- **Scopes untethered from actions:** clients over-request permissions or APIs interpret them inconsistently. Maintain a scope-to-operation table and object policies.
- **No owner for custom claims:** issuers and consumers change types or meanings without coordination. Each claim needs an owner and versioning rules.
- **Omitting refresh/revocation:** clients do not know how to log out, rotate, or handle reuse. Document the complete lifecycle.
- **Omitting JWKS rotation details:** resource servers reject new tokens or retain old keys indefinitely. Document caching, overlap, and emergency procedures.
- **Failing to assign tenant/object authorization:** valid tokens get treated as full data access. Separate issuer vs. API authorization responsibilities.
- **Skipping compatibility testing:** claim changes break running consumers. Use contract tests and migration windows.
- **Putting secrets in docs:** shared contracts become credential leaks. Record only secret manager reference names, never secret values.

## 16. Integration contract completion checklist

Before connecting clients, authorization servers, and resource servers in production, verify:

- [ ] Issuers, client IDs, resource servers, and per-API audiences are clearly defined.
- [ ] Access tokens, ID Tokens, refresh tokens, and authorization codes are distinguished by purpose and consumer.
- [ ] Token format/profile and permitted algorithms are selected; verification rules are specified concretely.
- [ ] Required/optional claims list data types, semantics, owners, and missing/invalid handling.
- [ ] Custom claims such as tenant, actor, or sender constraints define namespaces and validation rules.
- [ ] Scopes map to API operations, resources, and object policies.
- [ ] Permitted flows per client type cover PKCE, redirect URIs, client authentication, `state`, and `nonce`.
- [ ] TTL, refresh rotation, reuse detection, revocation, introspection, and logout are documented.
- [ ] JWKS source, caching, key rotation, unknown `kid`, and emergency key compromise have runbooks.
- [ ] mTLS/DPoP sender constraints are verified at the proper layer without being stripped by proxies.
- [ ] APIs enforce tenant membership and object-level authorization beyond token verification.
- [ ] Error models, HTTP statuses, retry policies, and correlation IDs are agreed upon.
- [ ] Versioning, backward compatibility, transition windows, rollbacks, and legacy contract sunset dates are documented.
- [ ] Responsibility matrix and operational contacts for each party are confirmed.
- [ ] Contract tests cover valid tokens, invalid tokens, rotation, revocation, scopes, and sender constraints.
- [ ] Zero tokens, client secrets, private keys, or unnecessary personal data appear in documentation, logs, or test fixtures.

A strong token contract turns implicit assumptions between teams into readable, testable, and operable rules. When issuers, clients, and resource servers align on token types, claims, audiences, scopes, lifecycles, keys, and responsibilities, OAuth/OIDC integrations become easier to evolve while preserving security boundaries and traceability.
