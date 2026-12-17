# Do Not Guess Access Token Formats Without a Client Contract

OAuth 2.0 defines how a client receives and uses access tokens, but does not mandate that all access tokens share a single internal format. An access token may be an opaque string, a JWT, or another format agreed upon between the authorization server and the resource server. Therefore, when a client does not have a technical contract specifying the format and how to interpret the token, the client must treat the access token as an uninterpretable credential.

This principle protects the boundary between the client and the authorization server. The client needs to know which resource server the token was issued for, what lifetime and scopes were granted according to the protocol response, and how the token must be sent. The client does not need to—and should not—decode the token to guess identity, permissions, expiration, or internal structure. Verifying the token and deciding whether to permit access belongs to the resource server under its trust contract with the authorization server.

## OAuth 2.0 Does Not Mandate That Access Tokens Be JWTs

In OAuth 2.0, an access token is described as a string representing access authorization. The protocol does not require the client to know what internal structure generated the token. Two common implementation forms are:

| Form | Characteristics | Component That Typically Interprets It |
|---|---|---|
| Opaque token | Unpredictable string without a public claim structure that the client needs to read | Authorization server and resource server via state lookup or introspection |
| JWT access token | Token with claim structure, typically signed and locally verifiable | Resource server that knows the issuer, profile, keys, and verification rules |

A token that looks like a JWT because it has three dot-separated segments is not enough to conclude it is a valid JWT access token. It could be forged data, a token for the wrong purpose, an encrypted token, a token from an untrusted issuer, or a custom string. Conversely, a token without dots can still be a valid access token if the authorization server issued it under an opaque configuration. String shape does not prove issuing source, audience, scope, or validity status.

OIDC typically uses ID tokens in JWT format, yet that does not mean the access token issued in the same response must also be a JWT. ID tokens and access tokens serve different purposes: ID tokens are for OIDC clients to verify authentication results; access tokens are for resource servers to control API access. Clients must not infer the format of an access token from the format of an ID token.

## What Is a Format Contract and Who Needs It?

A format contract is a trusted specification or configuration defining how a token type is issued and verified. The contract may specify the issuer, token type, audience, claims, signing algorithm, public keys, how to obtain JWKS, lifetime, scopes, and how to check status. A standard profile such as the JWT Profile for OAuth 2.0 Access Tokens (RFC 9068) can provide shared rules if the authorization server and resource server declare support for that profile.

This contract is primarily needed by the component verifying tokens, especially the resource server. Ordinary clients only need to handle the access token as a string, send it to the resource server via the specified method, and protect it as a secret. Clients should not invent a contract by inspecting a few sample tokens or relying on how a single provider currently implements them.

| Component | What It Needs to Know | What It Should Not Guess |
|---|---|---|
| Client | Token received from the token endpoint; token type; lifetime in the response; granted scope if returned; target resource and delivery method | JWT structure, custom claims, signing algorithm, issuer, or permissions solely from the token string |
| Resource server | Trusted issuer, audience, token profile/format, keys or introspection, claims, and permission policy | Accepting a token simply because the string looks like a JWT or contains desired claims |
| Authorization server | Issuance rules, scopes, audience, lifetime, client authentication method, and revocation mechanism | Assuming every resource server or client automatically understands internal formats |

If a client needs operational information, look for it first in the protocol response, verified metadata, or API contract. For example, access token lifetime is typically provided via `expires_in` in the token response. The client does not need to decode the token to read `exp`. Granted scopes may be returned in the `scope` field; the client can use that to adjust UI state, while the resource server remains the authority enforcing permissions. If the response or contract does not provide a piece of information, the client should not guess it from a payload.

## Common Incorrect Assumptions

**Seeing three segments and assuming it is a JWT.** A dot-delimited string may not be a valid JWT. Even if the header and payload parse, the client has still not verified the signature, issuer, audience, expiration, or token purpose.

**Decoding the payload and using claims for authorization decisions.** Base64url decoding is not signature verification. A client cannot decide whether a user is allowed to access data from an unverified claim outside any contract. Authorization decisions must be enforced by the resource server.

**Assuming `scope`, `sub`, or `exp` claims exist.** Opaque tokens do not expose these claims in a client-readable form. Even with JWTs, claim names and representations can vary by profile or contract. OAuth does not force every access token to contain the same claim set.

**Reading `exp` directly to trigger token refresh.** If a client lacks a JWT contract, looking for `exp` by parsing the token is unreliable. Use `expires_in` from the token response and documented refresh policies. If no lifetime appears in the response, follow rules provided by the authorization server; do not invent lifetimes from the token string.

**Treating access tokens like ID tokens.** ID tokens confirm authentication results for the client; access tokens carry API access rights. A token with a valid signature can still have the wrong audience or wrong purpose for an API.

**Treating access tokens as data to display or persist long-term.** A token is a credential that can grant access to its holder. Never put tokens into URLs, logs, analytics, UIs, or unprotected storage.

## How Should Clients Handle Access Tokens?

A secure client can follow this straightforward workflow:

1. Receive `access_token` from the token endpoint over TLS and process the response per the OAuth protocol.
2. Keep the token string intact as an opaque value; do not modify, truncate, concatenate, decode, or reformat the token.
3. Read `token_type`, `expires_in`, and `scope` from the token response if present; rely only on fields and semantics defined by the protocol or contract.
4. Send the token to the target resource server using the supported method. For Bearer tokens, the common method is the `Authorization: Bearer` header over TLS.
5. If the API returns an authentication error, handle it per the API contract; when appropriate, request a new token from the authorization server. Do not self-elevate permissions or try the token on APIs outside its audience.
6. Protect the token at rest and delete or replace it when expired, revoked, or no longer needed per application policy.

Minimal illustrative token response:

```json
{
  "access_token": "opaque-or-otherwise-uninterpreted-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "calendar.events.read"
}
```

The client does not need to know whether the `access_token` string inside is opaque or a JWT in order to send it under the Bearer scheme. `expires_in` states the lifetime published by the authorization server; `scope` describes granted permissions within the response scope. The API still checks the token and permissions server-side.

Illustrative API call:

```http
GET /v1/calendars/me/events HTTP/1.1
Host: api.example.com
Authorization: Bearer opaque-or-otherwise-uninterpreted-value
Accept: application/json
```

The client does not need to decode the token before calling. If the resource server requires another token type or delivery method, the client must follow the published API contract and trusted configuration.

## Resource Servers Verify Tokens According to Contract

Having the client treat the token as opaque does not mean the resource server must also treat it as an unverifiable string. The resource server must know which profile the token was issued under and verify it using the matching mechanism. Two common implementations:

**JWT access token:** a resource server configured with a trusted issuer and profile verifies the signature using public keys from JWKS, checks permitted algorithms, `iss`, `aud`, `exp`, `nbf` if present, token type, and permission claims per contract. If the RFC 9068 profile is used, the resource server must enforce all requirements of that profile. Never fetch `jwks_uri` from the token or from a caller-controlled URL.

**Opaque access token:** the resource server calls the authorization server's introspection endpoint over a protected server-to-server channel and authenticates itself as the resource server. The response can indicate whether the token is active and provide scopes, audience, expiration, or subject information per policy. The resource server checks this information before processing the request. Introspection caching durations must be weighed carefully because long caches can delay revocation effects.

After verifying the token, the resource server must still check permissions on each endpoint and object. A `calendar.events.read` scope may permit reading events functionally, but does not automatically permit reading calendars belonging to any user or workspace. The API must check the subject/client's relationship to the resource, tenant, account status, and business conditions to prevent BOLA/IDOR.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token (string kept intact)
    alt Resource server has JWT contract
        RS->>RS: Verify signature and claims per profile
    else Resource server uses opaque token
        RS->>AS: Authenticated introspection
        AS-->>RS: active and token info
    end
    RS->>RS: Check scope and resource permissions
    RS-->>C: Data or appropriate error
```

Not every client is permitted or needs to call introspection. Introspection is a server-side mechanism for resource servers to query the authorization server about token status; it should not be turned into a way for clients to inspect arbitrary token contents. Clients should use the token response fields and API contract provided to them.

## When Token Formats Need to Change or Upgrade

If a system needs to migrate from opaque tokens to JWTs or vice versa, that is a contract change between the authorization server and resource server. The parties must define the profile, issuer, audience, claims, algorithms, keys, lifetimes, key rotation, introspection, and revocation strategy. Resource servers must deploy support and verification before the authorization server begins issuing the new format.

Clients should not have to change merely because the internal token format changed, provided the client-facing contract stays the same: receive an access token string, use the right token type, honor lifetime and scope in the token response, and send the token to the API. This design reduces vendor coupling and allows the system to evolve token issuance without exposing internal details to applications.

If an API genuinely requires clients to understand a specific claim or token type, that requirement must be explicitly documented and versioned in the API specification. Without a contract, the safe approach is to leave the token intact and let the resource server handle interpretation.

## Protecting Tokens Throughout Their Lifecycle

- Transmit tokens only over TLS and only to designated resource servers.
- Do not write tokens into logs, URLs, analytics, crash reports, or error messages.
- Do not store access tokens where they can be read arbitrarily; choose storage mechanisms suited for web, SPA, mobile, or backend services.
- Limit scopes and lifetimes to actual needs; do not request broader permissions than necessary.
- Use refresh tokens only at the token endpoint and protect them separately; do not send refresh tokens to resource servers.
- When an access token expires, is revoked, or is no longer needed, handle it per published policy; do not extend lifetimes by parsing tokens.
- Do not use token contents to display personal information or make client-side authorization decisions.

These principles apply across web apps, SPAs, mobile apps, and services. Credential storage differs by platform, yet the client still keeps the access token as an uninterpreted value in the absence of a format contract; the resource server verifies the token and enforces permissions before granting data access.

## Self-Check

1. Why does OAuth 2.0 not allow clients to assume by default that access tokens are JWTs?
2. Does a string with three dot-separated parts prove it is a valid access token? Why or why not?
3. If a client needs to know an access token's lifetime, which field in the token response should it use instead of reading `exp`?
4. Who needs a JWT or opaque token format contract to verify tokens? Do clients need introspection in every case?
5. Why must a resource server still check object-level permissions after a token has been verified?

Learners master this lesson when they can explain why clients should treat access tokens as opaque strings without a contract, distinguish the resource server's token-interpretation responsibility, and show how token formats can change without coupling clients to internal details.
