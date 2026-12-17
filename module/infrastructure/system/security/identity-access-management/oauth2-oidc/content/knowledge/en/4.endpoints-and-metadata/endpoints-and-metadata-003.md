# Authorization server metadata and OIDC discovery

An application that wants to sign in with OpenID Connect (OIDC) or obtain an access token via OAuth 2.0 needs to know where to send requests, which response types to use, which keys verify tokens, and which client authentication methods the server supports. These addresses and capabilities can be configured manually, but maintaining them per provider easily drifts out of sync. OAuth 2.0 Authorization Server Metadata and OpenID Connect Discovery provide a structured way to publish configuration information so clients can discover provider endpoints and capabilities.

In identity and access management, metadata enables web, mobile, and service applications to integrate with identity providers under a clear contract. Metadata is not a token, does not itself authenticate users, and does not establish trust on its own. Applications must still start from a trusted issuer, validate metadata, verify tokens, and restrict which endpoints are allowed to be called.

## 1. What problem do endpoints and metadata solve?

An **endpoint** is a communication address for a server function—for example, where a browser starts sign-in, where a client exchanges an authorization code, where an API looks up token state, or where a client downloads public keys.

**Metadata** is a document describing the issuer, endpoints, and capabilities supported by a server. For example, metadata can indicate whether the server accepts the Authorization Code Flow, which scopes it supports, which algorithms sign ID tokens, and at which address it serves JWKS.

**Discovery** is the process by which a client locates the metadata document based on a known issuer. OIDC Discovery standardizes how to locate OIDC configuration documents; OAuth 2.0 Authorization Server Metadata is defined in RFC 8414. The two standards are related and share many similar fields, but their well-known paths and field sets are not identical.

A typical integration flow includes these steps:

1. The application is configured with the issuer of an identity/authorization provider trusted by the organization.
2. The client constructs the corresponding discovery URL and fetches metadata over HTTPS.
3. The client verifies that the `issuer` field in the document matches the configured issuer exactly.
4. The client reads the published endpoints and capabilities, then executes the appropriate OAuth/OIDC flow.
5. When token signature verification is needed, the client or API fetches public keys from the trusted `jwks_uri`.

Discovery reduces hard-coding of individual endpoints, but it does not mean an application can accept an arbitrary user-supplied issuer and automatically trust every address returned by that issuer.

## 2. Common endpoints

| Endpoint | Purpose | Typical caller |
|---|---|---|
| Authorization endpoint | Receives sign-in/authorization requests and interacts with the user agent for user authentication, account selection, or consent. | Browser or user agent redirected by the client. |
| Token endpoint | Exchanges an authorization code, uses a refresh token, or processes an appropriate grant to obtain tokens. | Client sending requests directly over a secure channel. |
| JWKS URI | Provides a JSON Web Key Set for verifying token/assertion signatures. | OIDC client or resource server needing to verify tokens. |
| UserInfo endpoint | Returns user claims when the client sends a valid access token per OIDC. | OIDC client / Relying Party. |
| Introspection endpoint | Allows authorized callers to query token state and attributes, typically used with opaque tokens. | Resource server or authorized component. |
| Revocation endpoint | Receives token revocation requests according to Authorization Server policy. | Client. |
| Registration endpoint | Supports dynamic client registration if permitted by the provider. | Client registration software or administrative workflows. |
| Pushed Authorization Request (PAR) endpoint | Receives authorization request parameters upfront over a direct channel and returns a request URI for the browser to reference. | Client. |
| Device Authorization endpoint | Initiates the Device Authorization Flow for devices with constrained input capabilities. | Device/client. |
| End-session endpoint | Initiates OP-supported logout per OIDC RP-Initiated Logout. | OIDC client directing the user agent to this endpoint. |

Not every server exposes every endpoint. A field may be optional or appear only when the provider supports the corresponding feature. Clients should read metadata and follow protocol rules rather than guessing URLs from a provider name or assuming an endpoint always exists.

### Authorization endpoint and token endpoint

The authorization endpoint is typically accessed via a browser. The client directs the user agent to this endpoint with parameters such as `client_id`, `redirect_uri`, `response_type`, `scope`, `state`, and PKCE parameters. When using OIDC, `scope` includes `openid` and the request usually includes `nonce`. The user authenticates at the provider; if the request is valid, the provider redirects the browser back to the redirect URI with an authorization code.

The token endpoint is called directly by the client to exchange the code together with `code_verifier` for tokens. Confidential clients authenticate using their registered method. Public clients cannot rely on a client secret embedded in the application and instead use PKCE and appropriate bindings. The token endpoint may also accept refresh tokens or other grants if supported by both client and server.

The authorization endpoint and token endpoint serve distinct roles. The authorization endpoint handles user interaction; the token endpoint handles issuing tokens to the client. Do not send client secrets or refresh tokens through the browser unnecessarily, and do not place tokens in URL query strings.

### JWKS URI and key lifecycle

A JWKS (JSON Web Key Set) is a JSON document containing public keys. When metadata advertises `jwks_uri`, a client or resource server can fetch keys from that address to verify ID token or JWT access token signatures according to the applicable profile.

Each key may carry a `kid` (key ID) so verifiers can select the right key in the JWKS. A token may include `kid` in its header. The verifier must locate the corresponding key in the key set loaded from the trusted `jwks_uri`, check the algorithm against policy, and verify the signature. Do not fetch keys arbitrarily from `jku`, `x5u`, or fields specified by an untrusted token.

Providers can rotate keys. During a transition period, the JWKS may contain both old and new keys so previously issued tokens remain verifiable. Clients should cache JWKS according to a reasonable policy, refresh when encountering an unknown `kid`, and rate-limit refreshes to avoid overload abuse. If the signature still fails verification after refreshing trusted keys, the token must be rejected.

## 3. OAuth 2.0 Authorization Server Metadata per RFC 8414

RFC 8414 defines the metadata document for an OAuth 2.0 Authorization Server. This document describes the issuer, endpoints, and capabilities of the AS so clients know how to interact without probing individual paths.

Commonly seen fields:

| Metadata field | Meaning |
|---|---|
| `issuer` | Issuer identifier of the Authorization Server. This field is required and used to verify an exact match with the configured issuer. |
| `authorization_endpoint` | URL of the authorization endpoint if the AS supports interactive flows requiring it. |
| `token_endpoint` | URL of the token endpoint. |
| `jwks_uri` | URL of the JWKS document for fetching public keys. |
| `registration_endpoint` | Dynamic client registration URL if supported. |
| `scopes_supported` | List of scopes the AS advertises as supported. |
| `response_types_supported` | Supported response types, such as `code`. |
| `grant_types_supported` | Supported grants, such as `authorization_code`, `refresh_token`, or `client_credentials`. |
| `token_endpoint_auth_methods_supported` | Client authentication methods supported at the token endpoint. |
| `token_endpoint_auth_signing_alg_values_supported` | Signing algorithms supported for signature-based client authentication methods. |
| `code_challenge_methods_supported` | Supported PKCE methods, such as `S256`. |
| `revocation_endpoint` | Token revocation URL if supported. |
| `introspection_endpoint` | Introspection URL if supported. |
| `service_documentation` | URL of service documentation. |

Condensed example of an OAuth Authorization Server Metadata document (illustrative values only):

```json
{
  "issuer": "https://as.example.net",
  "authorization_endpoint": "https://as.example.net/authorize",
  "token_endpoint": "https://as.example.net/token",
  "jwks_uri": "https://as.example.net/keys",
  "scopes_supported": ["openid", "profile", "tasks.read"],
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
  "code_challenge_methods_supported": ["S256"],
  "revocation_endpoint": "https://as.example.net/revoke",
  "introspection_endpoint": "https://as.example.net/introspect"
}
```

Values in a real document must be obtained from a trusted issuer. Do not infer that a scope can be granted to every client merely because it appears in `scopes_supported`; actual permissions also depend on client registration, consent, and AS policy. Similarly, advertising `client_credentials` does not mean every client is authorized to use that grant.

### Well-known URL for OAuth Authorization Server Metadata

Under RFC 8414, the discovery path is constructed from the issuer according to the specification's own rules. The segment `/.well-known/oauth-authorization-server` is inserted after the authority (host and port) and before the issuer's path if the issuer includes a path.

Examples:

| Configured issuer | Metadata URL per RFC 8414 |
|---|---|
| `https://as.example.net` | `https://as.example.net/.well-known/oauth-authorization-server` |
| `https://as.example.net/tenant-a` | `https://as.example.net/.well-known/oauth-authorization-server/tenant-a` |

This rule is critical for multi-tenant providers or issuers hosted under a path. Do not apply OIDC Discovery's suffix-appending rule to RFC 8414, because the two specifications construct well-known URLs differently.

## 4. OpenID Connect Discovery

OIDC Discovery defines how a Relying Party locates an OpenID Provider's configuration. The discovery document is typically named `openid-configuration` and contains the information needed to initiate login flows, verify ID tokens, and call the UserInfo endpoint.

Important commonly used fields:

| Field | Meaning |
|---|---|
| `issuer` | OP issuer; must match both the issuer trusted by the RP and the `iss` claim in ID tokens exactly. |
| `authorization_endpoint` | Where login/authorization flows begin. |
| `token_endpoint` | Where authorization codes or refresh tokens are exchanged. |
| `userinfo_endpoint` | Where additional user claims are retrieved using an access token. |
| `jwks_uri` | Where public keys are fetched to verify ID tokens. |
| `registration_endpoint` | Where dynamic client registration occurs if supported. |
| `scopes_supported` | Scopes advertised by the OP, including `openid` and possibly `profile`, `email`, or custom scopes. |
| `response_types_supported` | Supported response types, typically including `code`. |
| `response_modes_supported` | Supported response delivery modes, such as `query`, `fragment`, or `form_post`. |
| `subject_types_supported` | Supported subject identifier types, such as `public` or `pairwise`. |
| `id_token_signing_alg_values_supported` | ID token signing algorithms supported by the OP. |
| `token_endpoint_auth_methods_supported` | Client authentication methods at the token endpoint. |
| `claims_supported` | Claims the OP may provide. |
| `end_session_endpoint` | Logout endpoint if the OP supports RP-Initiated Logout. |
| `code_challenge_methods_supported` | Advertised PKCE methods if included in metadata. |

Condensed example of OIDC Discovery (illustrative values only):

```json
{
  "issuer": "https://login.example.net",
  "authorization_endpoint": "https://login.example.net/authorize",
  "token_endpoint": "https://login.example.net/token",
  "userinfo_endpoint": "https://login.example.net/userinfo",
  "jwks_uri": "https://login.example.net/.well-known/jwks.json",
  "scopes_supported": ["openid", "profile", "email"],
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
  "code_challenge_methods_supported": ["S256"],
  "end_session_endpoint": "https://login.example.net/logout"
}
```

This document describes OP capabilities. For example, `id_token_signing_alg_values_supported` states which algorithms the OP may use to sign ID tokens; the client must still enforce its own algorithm allowlist and verify signatures using trusted keys. Metadata does not permit a token to arbitrarily pick any algorithm.

### Well-known URL for OIDC Discovery

With OIDC Discovery, the client appends `/.well-known/openid-configuration` to the issuer URL. If the issuer contains a path, the well-known suffix is appended after that path.

| Configured issuer | OIDC Discovery URL |
|---|---|
| `https://login.example.net` | `https://login.example.net/.well-known/openid-configuration` |
| `https://login.example.net/tenant-a` | `https://login.example.net/tenant-a/.well-known/openid-configuration` |

The path-based issuer example shows how OIDC URL construction differs from RFC 8414. Clients need to know whether they are looking up OAuth AS Metadata or OIDC Provider Configuration and apply the rules of the matching specification. The `issuer` published in the document must still match the original issuer exactly, including scheme, host, path, and trailing-slash conventions of the configured identifier.

## 5. Distinguishing OAuth AS Metadata from OIDC Discovery

Both documents share many fields because OIDC is built on top of OAuth 2.0, yet their goals and field sets differ:

| Criterion | OAuth 2.0 AS Metadata (RFC 8414) | OIDC Discovery |
|---|---|---|
| Described entity | Authorization Server. | OpenID Provider. |
| Purpose | Publishes OAuth endpoints and capabilities. | Publishes OIDC authentication configuration along with related OAuth endpoints. |
| Well-known URL | `/.well-known/oauth-authorization-server` inserted before the issuer's path. | `/.well-known/openid-configuration` appended after the issuer URL. |
| Characteristic fields | Grants, response types, token endpoint authentication methods, introspection, and revocation. | Subject types, ID token signing algorithms, UserInfo, claims, and OIDC logout. |
| Common fields | `issuer`, authorization/token endpoints, JWKS URI, scopes, and certain client capabilities. | Shares many corresponding fields plus OIDC-specific information. |

An OP typically provides OIDC Discovery because clients need to know how to authenticate users. An OAuth-only AS may provide RFC 8414 metadata without being an OP and without issuing ID tokens. Do not infer that having OAuth metadata implies OIDC support, or that all OIDC fields are present in OAuth AS Metadata.

## 6. Reading and using metadata safely

A practical workflow should start from an issuer configured or verified through an administrative process. The client then fetches metadata and validates fields before using any endpoint.

1. **Establish a trusted issuer.** The issuer is typically configured by the organization, an administrator, a tenant registration process, or a verified identity federation source. Do not take an issuer from an arbitrary URL parameter without validation.
2. **Construct the standards-compliant discovery URL.** Choose OIDC Discovery or RFC 8414 according to the protocol and apply the correct rule for path-based issuers.
3. **Fetch metadata over HTTPS.** Verify TLS certificates, handle HTTP errors and content types, enforce response size limits, and avoid redirects to untrusted domains.
4. **Match the issuer.** The `issuer` value in metadata must match the configured issuer exactly. Do not strip paths, alter hosts, normalize trailing slashes, or accept near-matching issuers.
5. **Validate endpoints and capabilities.** Use only endpoints appropriate for the registered protocol, client, and flow. Verify schemes, hosts, network policies, response types, grants, scopes, algorithms, and client authentication methods.
6. **Fetch keys from the trusted JWKS URI.** Verify ID tokens/access tokens according to the profile; validate issuer, audience, expiration, signature, and required claims.
7. **Cache and update in a controlled manner.** Respect cache headers or sensible TTL policies, refresh when metadata/keys change, and monitor unexpected endpoint changes.

Metadata is normally served over HTTPS, but the document itself is not inherently signed with an independent signature. TLS authenticates the connection to the issuer's domain under trusted certificate authorities. In high-assurance identity federations, organizations may additionally require signed metadata, trust frameworks, issuer allowlists, or out-of-band verification per policy.

### The issuer must match the token

Suppose an application has configured the issuer `https://login.example.net/tenant-a`. Metadata fetched from the corresponding discovery URL must advertise that exact issuer. When an ID token is received, its `iss` claim must also match exactly. If metadata returns `https://login.example.net/tenant-b` or a token carries a different issuer, the client must reject the response.

Checking the issuer prevents confusion between providers or tenants, including issuer mix-up attacks. Never rely solely on a provider's display name, user email, or similar-looking hostname to decide which issuer a token belongs to.

### Endpoint validation and SSRF prevention

If an application allows users to input an issuer or lets administrators add a tenant from a URL, the discovery feature can be abused to make the server send requests to internal addresses or unauthorized services. This is an SSRF (Server-Side Request Forgery) risk.

Mitigation controls include:

- Allow issuers only from a registered list or verified administrative onboarding flow; if supporting new tenants, verify authorization to add the tenant before fetching.
- Require HTTPS and verify certificates; apply network policies blocking loopback, link-local, private, or sensitive IP ranges unless explicitly permitted by trust policy.
- Validate DNS and resolved IP addresses; handle DNS changes and DNS rebinding carefully.
- Restrict or disable redirects when fetching metadata/JWKS; if permitted, re-verify scheme, host, and destination address at every hop.
- Enforce connection timeouts, response size limits, retry counts, and fetch frequency caps.
- Do not forward cookies, internal authorization headers, or application secrets to discovery endpoints.

Clients should not pull JWKS URLs from untrusted JWT headers. `jwks_uri` must come from verified metadata of the issuer. If metadata endpoints unexpectedly switch to another host, enforce verification policies and change alerts rather than trusting the change automatically.

## 7. JWKS caching and key rotation

Fetching JWKS on every API request introduces latency and adds load on the OP. Consequently, clients or resource servers usually cache the public key set for a period of time. Caching must balance performance with timely key updates when the provider rotates keys.

A common operational strategy:

1. Fetch JWKS from the `jwks_uri` obtained from trusted metadata and cache according to HTTP cache headers or a governed TTL.
2. When verifying a token, select a key matching `kid`, key type, key usage, and permitted algorithms.
3. When a `kid` is missing from the cache, perform a bounded refresh and retry verification once.
4. Support an overlap period with both old and new keys so still-valid tokens do not fail during rotation.
5. When a key is compromised or revoked, update the cache under emergency procedures, invalidate affected keys, and monitor tokens that can no longer be verified.

Never accept a token solely because `kid` exists. The verifier must still validate the signature, algorithm, issuer, audience, expiration, and token type. `kid` is merely a hint for selecting a key from the trusted key set, not proof that a token is valid.

## 8. How does metadata support Authorization Code, PKCE, and client authentication?

Metadata tells the client which parameters and methods a provider supports. For example:

- `response_types_supported` indicates whether `code` is supported.
- `grant_types_supported` describes grants advertised by the AS.
- `code_challenge_methods_supported` may advertise `S256`, helping the client choose a supported PKCE method.
- `token_endpoint_auth_methods_supported` advertises client authentication methods such as `client_secret_basic` or `private_key_jwt`.
- `id_token_signing_alg_values_supported` describes ID token signing algorithms the OP may use.

Clients must cross-check metadata against their own registration. For instance, metadata advertising `private_key_jwt` does not mean a client can use it arbitrarily if that client was not registered with the corresponding public key. Metadata states general server capabilities; client registration and policy determine the specific permissions of each application.

If metadata advertises `S256`, the application should use that method for PKCE. If the field is absent, the client must follow specification rules and deployment policies; never assume a weaker method is safe or supported. For new applications, Authorization Code with PKCE is the right choice for web, mobile, and public clients.

## 9. Example OIDC application integration

Suppose an organization configures the issuer `https://login.example.net/tenant-a` for a task management application. The application is a confidential client because it has a controlled backend. The backend obtains the issuer from verified administrative configuration and constructs the OIDC Discovery URL:

```text
https://login.example.net/tenant-a/.well-known/openid-configuration
```

The application fetches the document over HTTPS, verifies that `issuer` equals `https://login.example.net/tenant-a`, and reads `authorization_endpoint`, `token_endpoint`, and `jwks_uri`. It checks that metadata supports response type `code`, the client authentication method registered for the backend, and PKCE `S256`.

When an employee signs in, the backend initiates the Authorization Code Flow, generating state, nonce, and a PKCE challenge, then redirects the browser to the authorization endpoint. The OP authenticates the employee and returns an authorization code to the callback. The backend verifies state, sends the code and verifier to the token endpoint, and authenticates the client using its registered method. After receiving tokens, the backend verifies the ID token using keys from JWKS, validates issuer, audience, expiration, and nonce, and creates the application session.

When the backend needs to call the task API, it sends the access token to the API. The API validates the access token against the issuer and audience intended for the API, using keys from JWKS if the token is a JWT or introspection if the token is opaque. If the provider rotates keys, the backend/API updates JWKS according to its cache strategy. If the issuer or endpoints change unexpectedly, the system halts using the new configuration until the change is verified.

This example demonstrates how discovery helps applications locate the right endpoints and keys, while issuer and token verification maintain trust boundaries throughout sign-in and API calls.

## 10. Principles to remember

1. An endpoint is an address for a function; metadata describes the server's issuer, endpoints, and capabilities; discovery is how metadata is located.
2. OAuth 2.0 Authorization Server Metadata per RFC 8414 and OIDC Discovery have different well-known paths, especially when the issuer includes a path.
3. Start from a verified issuer; perform exact matching against `issuer` in metadata and the `iss` claim in tokens.
4. Use `authorization_endpoint` for sign-in/authorization interactions, `token_endpoint` to exchange codes/refresh tokens, and `jwks_uri` to fetch public keys for token verification.
5. Metadata advertises general server capabilities, does not grant permissions to individual clients, and does not replace client registration.
6. Cache metadata/JWKS with controls, support key rotation, and reject tokens that cannot be verified.
7. Protect discovery against arbitrary issuers, malicious redirects, SSRF, and endpoints outside trusted domains.
8. Discovery is not a trust-establishment mechanism: TLS, trust policies, issuer matching, and token verification remain mandatory.

When integrating an OAuth/OIDC provider, clearly verify which issuer is trusted, which metadata document is used, which endpoint serves each step, where keys are retrieved from, and what conditions cause the application to reject a configuration or token. These checks help web, mobile, and service applications use the same provider consistently and securely.
