# Provider Profiles and Compatibility Checkpoints

An OAuth 2.0 or OpenID Connect application may integrate with multiple authorization servers (AS) or OpenID Providers (OP). Even when providers claim to support OAuth 2.0 or OIDC, they do not necessarily support the same grant types, client authentication methods, signing algorithms, scopes, token formats, logout mechanisms, or extensions. Even when two providers implement the same RFC, default configurations, operational limits, and error handling can still differ.

Therefore, provider integration requires a **compatibility profile**: the set of verified capabilities, configuration parameters, and behaviors that the client relies on. A profile tells the application which endpoints to use, which flows are permitted, how tokens are validated, and which differences require dedicated handling.

The profile must reflect both protocol standards and verified runtime behavior. A published metadata field does not replace end-to-end testing; conversely, an incidental behavior observed in a sandbox is not a long-term compatibility guarantee unless the provider documents it.

## 1. Why Do Differences Exist Under the Same Standard?

OAuth 2.0 is an authorization framework. OIDC adds an authentication layer on top of OAuth 2.0. The RFCs define common messages and rules, yet many parts are optional or permit multiple methods.

For example, a provider might:

- Support Authorization Code but not the Device Authorization Grant.
- Support PKCE with `S256`, while an older provider only implements `plain`.
- Require `private_key_jwt` for confidential clients, whereas another provider allows `client_secret_basic`.
- Issue access tokens as JWTs, opaque tokens, or both depending on the resource.
- Support introspection and revocation endpoints without advertising them in metadata.
- Support RP-Initiated Logout but not Back-Channel Logout.
- Enforce custom scopes, claims, lifetime limits, and refresh token policies.
- Implement extensions such as PAR, JAR, JARM, DPoP, mTLS, or Token Exchange to varying degrees.

Differences are not necessarily standard violations. Clients must distinguish:

1. **Mandatory protocol requirements:** conditions any compliant implementation must follow.
2. **Optional capabilities or extensions:** use only when advertised and supported by the provider.
3. **Provider-specific conventions:** non-standard parameters, claims, limits, or behaviors that must be explicitly documented.
4. **Unverified behavior:** must not be treated as an available capability.

Never infer feature support solely from a product name, admin UI, or the fact that a provider supports a similar feature.

## 2. Building a Profile from Metadata and Provider Documentation

The first step is discovering the metadata of the authorization server or OpenID Provider. OAuth Authorization Server Metadata is defined in RFC 8414; OIDC Discovery defines the OpenID Provider configuration document. These documents publish the issuer, endpoints, and a subset of protocol capabilities.

Fields commonly checked include:

| Group | Typical metadata fields | Meaning |
|---|---|---|
| Identity | `issuer` | Issuer identifier that must match trusted configuration |
| Endpoints | `authorization_endpoint`, `token_endpoint`, `jwks_uri` | Endpoints for authorization requests, token exchange, and public keys |
| Grant/response | `grant_types_supported`, `response_types_supported`, `response_modes_supported` | Advertised flows and response types |
| Client authentication | `token_endpoint_auth_methods_supported` | Client authentication methods at the token endpoint |
| JWT signing | `id_token_signing_alg_values_supported`, `token_endpoint_auth_signing_alg_values_supported` | Supported signing algorithms for the corresponding purposes |
| OIDC | `subject_types_supported`, `userinfo_endpoint`, `claims_supported` | Subject identifier types, UserInfo retrieval, and claims |
| Revocation/status | `revocation_endpoint`, `introspection_endpoint` | Revocation or introspection endpoints if advertised |
| PKCE | `code_challenge_methods_supported` | Advertised PKCE methods |
| Issuer response | `authorization_response_iss_parameter_supported` | Support for the issuer parameter per RFC 9207 |
| DPoP | `dpop_signing_alg_values_supported` | Advertised DPoP proof signing algorithms |
| mTLS | `tls_client_certificate_bound_access_tokens` | Support for certificate-bound access tokens per mTLS profile |

Exact field names and presence depend on the metadata type. Not every field appears in every provider. A missing field means the client has no metadata evidence for that capability; consult official documentation or run provider-authorized tests rather than assuming support.

### 2.1. Verifying issuer and metadata source

Metadata is trustworthy only when bound to the expected issuer. Clients must:

- Fetch metadata over HTTPS and verify the server certificate.
- Verify that `issuer` in the metadata exactly matches the configured issuer.
- Accept only endpoints belonging to the trusted provider configuration.
- Never take an arbitrary issuer or JWKS URL from an authorization response or token to auto-discover a new provider.
- Record the source, retrieval timestamp, and metadata version used for the profile.

Do not use substring matching to verify the issuer. For example, `https://login.example.attacker.invalid` is not the issuer `https://login.example`. Tenant or realm path segments may also form part of the issuer identifier.

### 2.2. Metadata is not the entire contract

Metadata may omit operational constraints such as:

- Which scopes are granted to a specific client.
- Which resources or audiences are permitted to be requested.
- Actual TTLs of access tokens and refresh tokens.
- Rules for rotation, reuse detection, and token family revocation.
- Request size limits, rate limits, and timeouts.
- How the provider handles custom claims, consent, or logout.
- Behavior during signing key rotation or endpoint outages.

These details must be captured from provider documentation and verified in a test environment. If metadata and documentation conflict, mark the profile as unclear and clarify with the vendor before moving to production.

## 3. Authorization Code and PKCE Profile

The Authorization Code Flow is the standard choice for web, mobile, and many other clients. However, clients must verify the following capabilities and rules:

- Provider supports `response_type=code`.
- Redirect URIs are registered and exact-matched.
- PKCE is supported with `S256`; the client generates a fresh verifier per transaction.
- Provider has clear rules for `state`, authorization errors, and callbacks.
- If multiple issuers are supported, the client verifies the issuer response per RFC 9207 or uses separate redirect URIs per issuer.
- Client uses the right token endpoint and registered client authentication method.

Public clients such as mobile apps cannot reliably hold a static client secret. PKCE protects the authorization code; it does not turn a public client into a confidential client.

A profile might record:

| Attribute | Verified value |
|---|---|
| Grant | Authorization Code |
| Response type | `code` |
| PKCE | Required, `S256` |
| Redirect URI | Exact URI per environment |
| Issuer identification | RFC 9207 or separate callback |
| Token endpoint authentication | Per client type and registration |
| State/nonce | Random, transaction-bound, and single-use |

Do not enable legacy flows solely for compatibility if doing so weakens protection. Implicit Flow and Resource Owner Password Credentials Grant should not be chosen for new designs; RFC 9700 recommends deprecating these models in modern deployments. If a legacy system still depends on them, isolate it, set a migration deadline, and control the risk.

## 4. Client Authentication Profile

Providers may support different client authentication methods. Common methods include:

- `client_secret_basic`: client ID and secret via HTTP Basic over TLS.
- `client_secret_post`: client ID and secret in the form body if allowed by the provider.
- `private_key_jwt`: client signs a JWT assertion using a registered private key.
- `tls_client_auth`: client authenticates with a registered TLS certificate.
- `self_signed_tls_client_auth`: client authenticates with a registered self-signed certificate under the corresponding mechanism.

The profile must specify the exact method used for each client and endpoint. Do not assume a method supported at the token endpoint is also supported at the revocation or introspection endpoint. Never downgrade automatically to a weaker method when the expected method fails.

For `private_key_jwt`, verify signing algorithms, assertion audience, expiration, `jti`, single-use rules, and public key registration. For mTLS, verify where the certificate is presented, whether a proxy terminates TLS, and which thumbprint is bound to tokens.

Client secrets should not be embedded in mobile apps, frontends, or public container images. If a provider only supports a method unsuitable for the client type, choose a different architecture or provider rather than assuming an embedded secret can be kept confidential.

## 5. Access Token and ID Token Profile

OAuth access tokens and OIDC ID tokens serve different purposes. A provider may use JWT or opaque formats for access tokens, whereas an ID token in OIDC is a JWT per the OIDC profile.

| Attribute | Access token | ID token |
|---|---|---|
| Purpose | Access resource servers | Deliver authentication result to OIDC client |
| Recipient | API/resource server | OIDC client |
| Format | JWT or opaque depending on provider | JWT per OIDC |
| Primary checks | Issuer, audience/resource, expiration, permissions, and access token profile | Signature, issuer, audience, expiration, `nonce`, and OIDC rules |
| Used to call APIs | Yes, if API accepts the token | Never use instead of access token |

The profile must establish:

- Whether access tokens are JWT or opaque for each resource.
- How audience or resource indicators are requested.
- Trusted signing algorithms and issuers.
- Whether permission claims reside in `scope`, `roles`, `groups`, or custom claims.
- Whether APIs validate locally via JWKS or call introspection.
- How unknown `kid` values, new keys, and JWKS caching are handled.
- Which algorithm the ID token uses, and whether `RS256`, `ES256`, or other approved algorithms are supported.
- Under which conditions OIDC claims such as `sub`, `auth_time`, `acr`, `amr`, and profile claims appear.

Never accept an ID token at an API merely because it is a JWT with a valid signature. An ID token is meant for the client, and its audience is typically not the resource server. Conversely, a client must never use an access token as proof of login in place of an ID token.

### 5.1. Inconsistent claims and scopes across providers

One provider may place roles in `roles`, while another uses `groups` or a custom claim. Scope names can also vary. Clients should build a controlled layer mapping claims to an internal permission model while preserving the origin issuer.

Do not map claims arbitrarily based solely on claim names. Verify issuer, audience, client, token type, and profile before trusting claims. If two providers use the same name `admin` with different meanings or scopes, never automatically treat them as equivalent.

## 6. JWKS, Introspection, and Key Lifecycle

Providers issuing JWTs typically publish a `jwks_uri` so clients or resource servers can fetch public keys. However, key rotation and caching behavior can differ.

The profile must specify:

- Verified JWKS URI bound to the issuer.
- Permitted signing algorithms.
- Cache duration or HTTP cache directives.
- How JWKS is refreshed upon encountering an unknown `kid`.
- Behavior when the JWKS endpoint is temporarily unavailable.
- Overlap period between old and new keys.
- Emergency procedure if a private key is compromised.

Never fetch keys from an arbitrary URL inside a JWT header. If a `kid` is absent from cache, the client may refresh JWKS from the trusted URI per policy and retry verification once in a controlled manner. Prevent tokens with random `kid` values from triggering floods of JWKS requests.

If access tokens are opaque, resource servers typically require introspection or an equivalent lookup mechanism. Verify client authentication at the introspection endpoint, `active` response handling, cache TTL, and endpoint failure behavior. Caching `active` results introduces revocation lag, so TTL must align with security requirements.

## 7. Refresh, Revocation, and Logout

Providers differ in how they issue refresh tokens, rotate them, detect reuse, and scope revocation. The profile should specify:

- Which clients receive refresh tokens and issuance conditions.
- Whether refresh tokens rotate.
- Whether old tokens are invalidated immediately after refresh.
- How reuse is detected and the scope of token family revocation.
- Whether sender constraints via DPoP or mTLS are supported.
- Revocation endpoint and which token types may be revoked.
- Whether revoking a refresh token affects access tokens in the same grant.
- Whether OIDC logout endpoints and front-channel/back-channel mechanisms are supported.

Application logout, OIDC logout, token revocation, and consent revocation are distinct operations. The profile must describe how they coordinate so the client does not claim "global logout" when it only cleared a local cookie.

If the provider supports Back-Channel Logout, validate logout tokens per specification—checking issuer, audience, signature, `events`, `sid` or `sub`, and preventing duplicate event processing. If only browser-based logout is supported, document limitations when iframes or redirects are blocked.

## 8. Extensions and Advanced Capabilities

Some extensions enhance security or support specialized architectures. They are not automatically present in every provider.

| Extension/standard | Purpose | What to verify |
|---|---|---|
| PAR (RFC 9126) | Push authorization request over back channel before browser redirect | PAR endpoint, client authentication, request URI lifetime |
| JAR (RFC 9101) | Package authorization request inside a JWT | Algorithms, key registration, claims, and request object lifetime |
| JARM | Wrap authorization response in a signed or encrypted JWT per profile | Response mode, algorithms, and response validation |
| DPoP (RFC 9449) | Bind tokens to a public key and HTTP-layer proof | Algorithms, nonce, replay cache, token endpoint, and resource server |
| mTLS (RFC 8705) | Client certificate authentication and certificate-bound tokens | PKI, proxies, certificate thumbprints, and rotation |
| Token Exchange (RFC 8693) | Exchange subject/actor tokens for another token | Grant type, token types, audience/resource, scope, and policy |
| Rich Authorization Requests (RFC 9396) | Express fine-grained permissions via `authorization_details` | Data types, validation, and provider policies |
| RFC 9207 | Identify issuer in authorization response | Metadata capability and handling missing/wrong `iss` |

The profile must document which extensions are required, optional, or unsupported. Do not send extension parameters merely because a client library can emit them. A request containing an unsupported extension may be rejected or silently ignored in misleading ways.

## 9. Matrix-Based Compatibility Checking

A matrix helps integration teams compare providers and catch gaps prior to deployment.

| Item | Verification question | Evidence to record |
|---|---|---|
| Discovery | Do issuer and metadata match? | Verified metadata, retrieval timestamp |
| Endpoints | Are authorization, token, JWKS, and UserInfo available? | URLs and TLS verification |
| Grants | Are Authorization Code, refresh, and client credentials supported? | Metadata and test cases |
| PKCE | Is `S256` supported? | Metadata and positive/negative tests |
| Client auth | Which methods are registered? | Client configuration and tests |
| Redirect URI | Is exact match enforced and are multiple callbacks handled properly? | URI list and callback tests |
| Issuer response | Is RFC 9207 or separate callbacks used? | Metadata and mix-up tests |
| Tokens | JWT or opaque, and how are audience and scopes structured? | Redacted token samples, claim profile |
| JWKS | How do rotation and caching behave? | New/old key verification tests |
| Introspection | Endpoint, auth, and cache TTL behavior? | Redacted sample responses |
| Refresh | Rotation, reuse detection, and sender constraints? | Refresh and replay tests |
| Revocation | Which token types and what revocation scope? | Token/grant tests |
| Logout | RP-initiated, front-channel, back-channel? | Metadata and logout tests |
| Extensions | PAR, JAR, JARM, DPoP, mTLS, exchange? | Capabilities and dedicated tests |
| Operations | Rate limits, timeouts, SLAs, sandbox/prod parity? | Operations docs and telemetry |

Each cell should have a clear status: **passed**, **unsupported**, **unverified**, or **conditional**. "Unverified" must never be treated as "passed." If a capability is unnecessary for the application, record "not applicable" with rationale.

## 10. Workflow for Integrating a New Provider

A structured workflow can proceed as follows:

1. **Define application requirements:** client types, grants, scopes, APIs, token types, logout, and required protections.
2. **Register trusted issuer:** record the exact issuer and metadata source.
3. **Collect metadata:** store the verified metadata snapshot with timestamp and version.
4. **Read provider documentation:** clarify capabilities omitted from metadata, limits, and provider-specific rules.
5. **Create the profile:** map endpoints, client authentication, grants, PKCE, claims, tokens, refresh, revocation, and logout.
6. **Test in sandbox:** test happy paths, error responses, invalid tokens, wrong audiences, replay, timeouts, and rotation.
7. **Compare against security baseline:** confirm no legacy flows or algorithm downgrades are needed to integrate.
8. **Deploy to staging:** test redirect URIs, TLS, clock skew, proxies, caching, rate limits, and operational behavior.
9. **Approve for production:** document gaps, compensating controls, owners, and remediation deadlines.
10. **Monitor changes:** detect modifications to provider metadata, keys, endpoints, certificates, or behavior.

Overall workflow:

```mermaid
flowchart TD
    A[Define client/API requirements] --> B[Select trusted issuer]
    B --> C[Discover metadata and documentation]
    C --> D[Create provider profile]
    D --> E[Run protocol and security tests]
    E --> F{Meets baseline?}
    F -- No --> G[Document gaps and compensating controls]
    G --> H{Acceptable?}
    H -- No --> X[Block production deployment]
    H -- Yes --> I[Staging and approval]
    F -- Yes --> I
    I --> J[Production and monitoring]
```

## 11. Compatibility with Legacy Systems

Some legacy systems only support protocols or configurations unsuitable for new applications. Examples include:

- Implicit Flow, returning access tokens directly through the browser.
- Resource Owner Password Credentials Grant, requiring clients to collect user passwords.
- Wildcard redirect URIs or open redirects.
- PKCE lacking `S256` support or disabled for public clients.
- Weak signing algorithms or configs accepting insecure algorithms.
- Long-lived tokens lacking rotation or revocation mechanisms.
- Missing proper checks for issuer, audience, or `nonce`.
- APIs accepting ID tokens as access tokens.
- Relying on a single client secret embedded in a publicly distributed application.

Do not copy legacy configurations verbatim into new systems merely to reduce integration effort. First identify which clients or business functions still depend on them. Then isolate legacy flows, restrict scopes and lifetimes, increase monitoring, set migration milestones, and provide modern equivalents.

If a legacy system uses SAML or another identity mechanism, federation or an identity broker can translate at a trust boundary. When using token exchange, explicitly define the subject, actor, audience, and mapped permissions. Never blindly convert every assertion or claim into a broad-privilege access token.

### 11.1. Adapters and brokers

An adapter can normalize provider differences behind a common internal interface. For example, an adapter translates `groups` or `roles` claims into an internal permission model, normalizes errors, and exposes a unified logout interface.

Adapters must not hide critical security differences. The profile must still record issuer, audience, client authentication, token validation, refresh, and logout. If a provider lacks a mandatory mechanism, an adapter cannot fabricate cryptographic proof or guarantees that the provider does not supply.

An identity broker can sit between applications and multiple providers, handling federation, mapping, and issuing internal tokens. A broker introduces an additional trust boundary to protect: external issuers must be verified, mappings must be governed, and internal tokens must carry appropriate audiences and scopes.

## 12. Managing Profile Changes

Providers can change endpoints, signing keys, algorithms, claims, scopes, or behavior over time. Profiles should be managed as versioned configuration:

- Bind the profile to issuer, client ID, environment, and application type.
- Store verified metadata and the date last checked.
- Explicitly note required, optional, unsupported, and unverified capabilities.
- Assign a configuration owner and review schedule.
- Re-test whenever the provider changes endpoints, keys, algorithms, or policies.
- Never auto-apply security-impacting changes just because updated metadata appears.
- Maintain a rollback plan and overlap windows during key/certificate rotation.
- Separate sandbox, staging, and production configurations.

Changing an issuer is a trust-boundary change, not a routine URL update. It requires approval, metadata verification, and full re-testing of the flow. Likewise, changing audience, client authentication, or claim mapping can alter access rights and must be reviewed as a security change.

## 13. Example Provider Profile

A web application requires OIDC login and calls to the Orders API. A staging profile might be recorded as:

```yaml
provider_profile:
  issuer: "https://identity.example"
  client_type: "confidential_web"
  flows:
    authorization_code:
      enabled: true
      response_type: "code"
      pkce: "S256"
      state: "required"
      nonce: "required_for_oidc"
    refresh_token:
      enabled: true
      rotation: "verified"
      reuse_detection: "verified"
  client_authentication:
    token_endpoint: "private_key_jwt"
  tokens:
    access_token_format: "jwt"
    access_token_audience: "orders-api"
    id_token_validation: "oidc"
  endpoints:
    discovery: "verified"
    jwks: "verified"
    userinfo: "verified"
    revocation: "not_verified"
    logout: "rp_initiated_verified"
  extensions:
    authorization_response_iss: "verified"
    dpop: "not_supported"
    mtls: "not_verified"
  environment: "staging"
```

This is an illustrative template, not a configuration for a real provider. A `verified` status should only be recorded after consulting reliable metadata or documentation and running corresponding tests. A production profile must also store check dates, documentation versions, token limits, scopes, claim mappings, redirect URIs, timeouts, caching, and ownership.

## 14. Compatibility and Operational Testing

Testing goes beyond verifying a successful login. Verify edge cases and behavior when providers change:

- Issuer in metadata does not match configured issuer; client must reject.
- Endpoints or JWKS URI change unexpectedly; do not automatically trust new sources.
- Wrong or missing PKCE verifier; token exchange must fail.
- Authorization response has wrong issuer, `state`, or redirect URI; client must abort the transaction.
- ID token has invalid signature, issuer, audience, `nonce`, or is expired; client must reject.
- Access token has wrong audience or scope; API must reject.
- JWKS adds a new key, removes an old key, or presents an unknown `kid`; verifier must refresh in a controlled manner.
- Introspection or revocation endpoint times out; client/API must enforce defined failure policies.
- Refresh token is reused, sender proof is invalid, or certificate is revoked; server must reject.
- Duplicate logout notification or notification arriving after session destruction; RP must handle idempotently.
- Provider returns custom claims or omits claims; mapping must follow the profile with no default privilege grants.
- Sandbox and production differ; differences must be documented and tested before rollout.

Monitor authorization/token exchange failure rates, issuer/audience validation errors, PKCE failures, JWKS refresh latency, introspection latency, refresh token reuse, revocation, and logout delivery. Logs should store only correlation IDs, configured issuers, clients, error categories, and summary outcomes; never store authorization codes, access tokens, refresh tokens, ID tokens, or client secrets.

## 15. Key Principles to Remember

- Claiming OAuth 2.0 or OIDC support does not mean providers share the same profile and behavior.
- Start from a trusted issuer, verified metadata, and provider documentation.
- Metadata advertises capabilities; testing confirms actual behavior and limits.
- Separately document grants, PKCE, client authentication, token formats, audiences, scopes, claims, JWKS, introspection, refresh, revocation, and logout.
- Distinguish mandatory requirements, optional extensions, provider conventions, and unverified capabilities.
- Never downgrade security just to make legacy systems compatible; isolate and set a migration roadmap.
- Use adapters or brokers to normalize integrations while preserving trust boundaries and verification evidence.
- Version profiles, test changes, and monitor provider behavior in production.

A trustworthy integration clearly states what the provider supports, what evidence the application used to verify it, and what limitations still need to be addressed before granting access.
