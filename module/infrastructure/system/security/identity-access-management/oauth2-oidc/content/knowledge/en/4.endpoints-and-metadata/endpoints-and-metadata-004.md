# Issuer and binding configuration to a trusted provider

## Lesson objectives

After this lesson, learners can explain that `issuer` is the identifier of an authentication provider or authorization server; locate and read provider metadata; bind endpoints and verification keys to the exact trusted issuer; validate the `iss` claim in tokens and authorization responses; and recognize risks when an application automatically trusts an uncontrolled issuer or metadata.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module focuses on identity security and access management: distinguishing OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, exploring authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, as well as defenses for web, mobile, and service applications. The material applies at the protocol and general security architecture level, independent of programming language or framework.

## What is an issuer?

An **issuer** is the identifier of the entity issuing tokens or providing authentication/authorization services. In OIDC, the issuer is typically the OpenID Provider (OP). In OAuth 2.0, the issuer identifies the authorization server. An issuer is commonly represented as a URL, for example:

```text
https://identity.example.com/tenant-a
```

The issuer helps the client answer the question: "Which provider issued this token or response?" It also serves as the anchor for locating metadata, endpoints, and public keys that the client will trust.

An issuer is not the provider's display name, not `client_id`, and not necessarily the same as the client application's domain. An organization may operate multiple issuers for different tenants, environments, or identity domains. Two issuers may belong to the same provider yet represent two separate trust spaces.

In OIDC, the ID token contains an `iss` claim indicating the issuer that issued the token. The client must compare this value against the issuer it has configured and trusts. If a token declares a different issuer, the client must reject the token, even if its signature appears valid.

## Why is the issuer a trust boundary?

When an application trusts an issuer, it typically trusts a related set of information by extension:

- Authorization endpoint to redirect users for sign-in and consent.
- Token endpoint to exchange authorization codes or refresh tokens for tokens.
- JWKS URI to fetch public keys for verifying token signatures.
- UserInfo endpoint to retrieve user claims in OIDC.
- Endpoints such as introspection and revocation if advertised by the provider and used by the system.
- Policies, algorithms, and protocol capabilities described in metadata.

If an application picks the wrong issuer or loads metadata from an untrusted source, all derived endpoints and keys may be controlled by an attacker. In that case, the application could send users to a fake login page, transmit authorization codes to the wrong server, or accept tokens signed by an unauthorized party's key.

Therefore, checking the issuer is not just comparing a string inside a token. It is how the provider's identity is bound to the protocol configuration used by the application.

## How does provider metadata help?

Providers typically publish a metadata document so clients know which endpoints and capabilities the server supports. With OIDC Discovery, the document is commonly called the OpenID Provider Configuration. With OAuth 2.0, Authorization Server Metadata is specified in RFC 8414. Document names and discovery paths may vary by protocol, but the common idea is that the provider publishes machine-readable configuration.

Condensed OIDC metadata example:

```json
{
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "userinfo_endpoint": "https://identity.example.com/tenant-a/userinfo",
  "jwks_uri": "https://identity.example.com/tenant-a/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

This is illustrative data, not a real provider configuration. Full metadata may include many more fields, such as supported grant types, token endpoint authentication methods, scopes, claims, signing algorithms, revocation endpoints, or introspection endpoints.

Key fields:

| Field | Meaning | How clients use it |
|---|---|---|
| `issuer` | Official identifier of the provider. | Match exactly against the configured issuer and the `iss` claim in ID tokens. |
| `authorization_endpoint` | Receives authorization requests. | Redirect the user agent to the correct provider for sign-in and consent. |
| `token_endpoint` | Exchanges codes or refreshes tokens. | Send token requests over the appropriate channel, typically back-channel for backend web apps. |
| `jwks_uri` | Publishes the JSON Web Key Set (JWKS). | Fetch matching keys to verify signatures on tokens issued by the issuer. |
| `userinfo_endpoint` | Returns user claims in OIDC. | Call with an access token having appropriate permissions and validate the response per OIDC rules. |
| `token_endpoint_auth_methods_supported` | Client authentication methods supported by the token endpoint. | Select a method compatible with the client type and registration configuration. |
| `id_token_signing_alg_values_supported` | ID token signing algorithms supported by the provider. | Cross-check against the algorithm policy allowed by the client. |

Metadata reduces manual endpoint configuration and provides consistent information. However, metadata does not prove on its own that a provider is trustworthy. Clients should fetch metadata only from an issuer selected through a trusted mechanism, typically governed configuration or an allowlist of approved providers.

## Process for binding configuration to a trusted provider

A secure process typically follows these steps:

1. **Select the issuer from a trusted source.** The issuer may be pre-configured by the organization, retrieved from an approved provider list, or set by an administrator. Never trust an issuer URL merely because a user entered it.
2. **Validate issuer format and policy.** Enforce permitted schemes, hosts, and paths. Production systems typically require HTTPS and restrict hosts/domains by policy. If multiple tenants are supported, each tenant must map to a valid issuer.
3. **Fetch metadata from the standards-compliant discovery endpoint.** Build the discovery URL per protocol rules or use a discovery URL supplied by the trusted provider. Send the request over HTTPS and verify TLS certificates.
4. **Match the issuer in metadata.** The `issuer` value in the document must match the original issuer the client intends to trust exactly. If it differs, halt configuration and reject the metadata.
5. **Validate advertised endpoints and capabilities.** Confirm required endpoints exist and have policy-compliant schemes and hosts. Check supported client authentication methods, response types, grant types, and algorithms before use.
6. **Persist verified configuration.** Associate metadata, endpoints, and the JWKS URI with that exact issuer. Do not let data from untrusted requests or tokens overwrite provider configuration.
7. **Verify every token against that issuer.** When receiving an ID token, verify the signature using keys from the bound JWKS URI, then match `iss` against the configured issuer. Also validate audience, expiration, nonce, and required OIDC claims.

```mermaid
flowchart TD
    A[Issuer from trusted configuration] --> B[Check URL and HTTPS policy]
    B --> C[Fetch metadata from discovery endpoint]
    C --> D{Metadata issuer matches exactly?}
    D -- No --> X[Reject provider]
    D -- Yes --> E[Validate endpoints and capabilities]
    E --> F[Bind metadata and JWKS to issuer]
    F --> G[Receive token]
    G --> H[Verify signature using trusted key]
    H --> I{Claim iss matches issuer?}
    I -- No --> X
    I -- Yes --> J[Verify aud, exp, nonce, and other claims]
    J --> K[Accept token if all checks pass]
```

The decisive point is that the issuer's provenance is established before metadata is used. If an application lets an untrusted token or user-supplied URL decide where to load verification keys, an attacker can stand up a fake system and trick the application into trusting its tokens.

## `issuer` matching must be exact

In OIDC, the `iss` value in an ID token must match the trusted provider's issuer exactly. Do not normalize URLs in ways that alter the identifier—for example, stripping paths, adding or removing a trailing `/`, changing case in the path, or substituting one hostname for another assumed to be equivalent.

For example, if the client is configured with:

```text
https://identity.example.com/tenant-a
```

then a token with `iss`:

```text
https://identity.example.com/tenant-b
```

must be rejected, even if both tenants are operated by the same provider. Similarly, do not treat an HTTP issuer and an HTTPS issuer as equivalent. Use comparison rules defined by the specification rather than writing custom "similar URL" logic that overlooks differences.

With OAuth Authorization Server Metadata per RFC 8414, the `issuer` field in metadata must also match the issuer identifier used to retrieve the metadata. This rule prevents clients from accidentally attaching another authorization server's metadata to the current configuration.

## Verifying tokens bound to an issuer

For an OIDC ID token, signature verification is only part of the process. Clients must verify the token in the context of the transaction and trusted provider:

- **Signature:** verify using a public key fetched from the JWKS URI published in trusted metadata. Allow only signing algorithms within configured policy; do not trust an algorithm merely because the token declares it in its header.
- **Issuer (`iss`):** match exactly against the configured issuer. This is a mandatory check to confirm the token belongs to the right provider.
- **Audience (`aud`):** must include the Client ID of the application receiving the ID token. Tokens issued for other clients must not be accepted.
- **Lifetime (`exp`, `iat`, and required time claims):** reject expired tokens or tokens with invalid timestamps per policy and allowed clock skew.
- **Nonce:** if the client sent a nonce in the OIDC request, verify the nonce in the ID token matches the pending transaction.
- **Other claims and context:** validate `azp` when applicable, authentication state or `auth_time` if the request included `max_age`, and additional application rules.

Access tokens must also be verified in the proper context by the resource server. If an access token is a JWT, the resource server must check issuer, audience, signature, and permissions per API policy. If the access token is opaque, the resource server can use introspection or a provider-supported verification mechanism. Never assume all access tokens are JWTs or use an ID token in place of an access token.

## Binding JWKS and managing key rotation

JWKS is the set of public keys published by the provider at `jwks_uri`. When verifying a JWT signature, a client or resource server selects an appropriate key, typically based on `kid` in the JWT header. `kid` is only a hint to pick a key from the already-trusted key set; it is not proof that the key is trustworthy.

Key principles:

- Fetch JWKS only from the URI bound to an issuer verified through trusted metadata.
- Do not extract a key URL from the JWT header or parameters controlled by the token sender to fetch keys arbitrarily.
- Check that the key matches the intended algorithm and usage; do not accept any arbitrary key in JWKS for every algorithm.
- Cache JWKS according to a reasonable policy to reduce load, while supporting updates when the provider rotates keys.
- If a JWT carries an unknown `kid`, refresh JWKS in a controlled manner and retry verification. If no matching key is found or the signature is invalid, reject the token.
- When the provider removes an old key, honor transition periods and token lifetimes per policy; do not retain revoked keys indefinitely.

Key rotation may cause a provider to sign tokens with a new key while a client still caches the old JWKS. Cache refresh logic must balance availability with responsiveness when a key is revoked. Never skip signature verification merely because the JWKS endpoint is temporarily unreachable.

## Risks of trusting issuers or metadata improperly

### Accepting arbitrary user-entered issuers

An application that lets users enter an issuer URL and automatically fetches discovery metadata can become a gateway to untrusted servers. On the server side, user-controlled URLs can also introduce SSRF risks if the application reaches internal addresses, localhost, or administrative endpoints.

Mitigations include maintaining an allowlist of permitted issuers, using a controlled provider onboarding workflow, validating hosts and destination addresses against network policies, restricting redirects during metadata fetches, and blocking access to unnecessary internal network ranges. If a product genuinely needs tenant self-configuration, design a dedicated verification and approval workflow.

### Replaced metadata or fetching from the wrong source

If TLS connections are not verified, DNS or proxies are compromised, or the application fetches metadata from the wrong URL, an attacker can substitute endpoints and the JWKS URI. The client could be redirected to a fake authorization server or accept the attacker's keys.

Use only metadata fetched over HTTPS from a trusted issuer, verify server certificates, confirm an exact `issuer` field match, and bind the result to the selected provider configuration.

### Confusion between multiple authorization servers

An application may connect to multiple providers, such as enterprise and personal accounts. If the client does not know which server an authorization response came from, an attacker can exploit a mix-up flaw (authorization server mix-up). This is especially dangerous when callbacks or token endpoints are shared while the client fails to bind responses to the initial issuer.

When supporting multiple issuers, store the issuer and provider configuration in the login transaction state. Use distinct redirect URIs or callbacks if the architecture calls for them; verify the `iss` parameter in the authorization response when the provider supports issuer identification per RFC 9207; and always verify the ID token's issuer before creating a session. Never send a response from provider A to provider B's token endpoint.

### Mistakenly trusting `jwks_uri` or keys from tokens

If a client fetches keys from a URL supplied by a token, an attacker can publish their own key and sign forged tokens. Clients must take `jwks_uri` from metadata bound to a trusted issuer and verify tokens exclusively with keys from that source.

## Managing multi-provider configurations

An application may support multiple issuers. In that case, each provider needs its own configuration record containing at least:

| Configuration attribute | Purpose |
|---|---|
| Issuer identifier | Exact identifier of the trusted provider. |
| Discovery/metadata URI | Source for retrieving metadata, established per provider policy. |
| Authorization endpoint | Where to send the user agent for sign-in and consent. |
| Token endpoint | Where to exchange codes or refresh tokens. |
| JWKS URI | Source of public keys for signature verification. |
| Client ID and authentication method | Identifies the application at the provider and how the client proves control if required. |
| Redirect URI and allowed scopes | Restricts where responses are delivered and which permissions the application may request. |
| Algorithm and lifetime policies | Restricts accepted token/signature types and governs lifecycle handling. |

Do not rely solely on a display name such as "Corporate Login" as a configuration key. Display names can collide or change; the issuer is the protocol identifier to use for binding. For each login transaction, the client must store the selected provider together with `state`, `nonce`, the PKCE verifier, and the corresponding redirect URI. When the callback returns, the client checks the entire transaction context before exchanging the code or creating a session.

## Example: connecting two different providers

Suppose a work portal supports sign-in through an enterprise provider and a partner provider:

```text
Enterprise provider:
  issuer = https://login.corp.example/tenant-main
  client_id = work-portal
  jwks_uri = https://login.corp.example/tenant-main/keys

Partner provider:
  issuer = https://id.partner.example
  client_id = partner-portal
  jwks_uri = https://id.partner.example/keys
```

When a user selects enterprise login, the application creates a transaction bound to issuer `https://login.corp.example/tenant-main`, redirects the browser to the authorization endpoint retrieved from that issuer's metadata, and receives the callback. After exchanging the code, the application verifies the ID token exclusively using the enterprise provider's JWKS and requires `iss` to match the enterprise issuer exactly.

If the callback contains a token with `iss=https://id.partner.example`, the application must reject the token within the enterprise transaction, even if the token is validly signed with a legitimate key from the partner provider. A cryptographically valid token belonging to the wrong issuer is still invalid for the current transaction.

## Provider integration checklist

- Does the issuer come from a trusted configuration source or approval workflow?
- Does the discovery connection use HTTPS with certificate verification?
- Does `issuer` in metadata match the selected issuer exactly?
- Are endpoints taken from verified metadata and checked against policy?
- Is JWKS bound to a specific issuer and cached/refreshed safely?
- Is the ID token verified for signature, `iss`, `aud`, lifetime, nonce, and required claims?
- If multiple providers exist, is the login transaction bound to the exact issuer from initiation through callback?
- Are allowed issuers restricted, redirects controlled, and SSRF mitigated when supporting dynamic provider configuration?
- When metadata or keys change, does the system have clear update, monitoring, and error-handling procedures?

## Self-check

1. How does an Issuer differ from a Client ID? Why might one provider have multiple issuers?
2. Why must a client perform exact matching on `issuer` in metadata and the `iss` claim in an ID token?
3. How does metadata help a client locate the authorization endpoint, token endpoint, and JWKS URI? Why must metadata still be fetched from a trusted source?
4. Why must verification keys not be fetched from an arbitrary URL supplied by a JWT header?
5. When an application supports multiple providers, how can it avoid sending an authorization code or token to the wrong issuer?
6. Why is a valid ID token signature insufficient on its own to accept the token?

When integrating OAuth/OIDC, establish a trusted issuer first, fetch metadata from the proper source, bind endpoints and JWKS to that issuer, and then verify the issuer alongside all remaining claims on every token. If any link in this chain fails to match, halt the flow and reject the response rather than guessing which provider the token belongs to.
