# JWT Access Token Profile and Claim Contracts

An API needs to know who issued an access token, which API it was issued for, which subject it represents, and what actions it authorizes. When an access token uses the JSON Web Token (JWT) format, this information is represented by claims in the payload. A resource server can rely on them only when the token adheres to an explicit profile and is fully verified.

In OAuth 2.0, an access token is the credential a client sends to a resource server to access resources. OAuth does not mandate that access tokens be JWTs; an authorization server can also issue opaque tokens for the resource server to look up or introspect. This lesson focuses on JWT-based access tokens following the OAuth 2.0 profile, particularly RFC 9068, and how both sides agree on a claim contract.

## 1. What Is a JWT Access Token?

JWT is a format for representing claims as JSON. A JWT can be protected by a signature or MAC via JSON Web Signature (JWS), or encrypted via JSON Web Encryption (JWE). Access tokens following a JWT profile are typically signed so the resource server can verify integrity and issuing origin.

A compact JWS has three parts separated by dots:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

- **Protected header** describes how the token is protected, typically containing `alg`, `kid`, and `typ`.
- **Payload** contains claims such as issuer, subject, audience, expiration, and permissions.
- **Signature** enables the recipient to verify that the header and payload have not been modified since being signed with the corresponding key.

Signing does not encrypt the payload. Anyone holding the token can usually Base64URL-decode and read the claims without a key. Therefore, do not put passwords, secret keys, unnecessary personal data, or sensitive internal details into the payload simply because the token is signed.

Under the RFC 9068 JWT access token profile, the protected header must have `typ` set to either `at+jwt` or `application/at+jwt`. This value helps the resource server identify the token type. The resource server must still verify the signature and all claims per the contract; merely seeing `typ` does not prove the token is valid.

Illustrative header example:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "at+jwt"
}
```

`alg` must belong to the list of algorithms permitted by the system. Reject `alg: none`, do not let the token dictate trusted algorithms, and do not infer trust solely from the `kid` name. `kid` is a hint to locate the matching key in the JWKS of a configured trusted issuer.

## 2. Core Claims of an Access Token

RFC 9068 defines the core claims a JWT access token must carry. The system's contract needs to further specify data types, semantics, and how the API consumes each claim.

| Claim | Meaning in an Access Token | How the Resource Server Uses It |
|---|---|---|
| `iss` | Issuer, identifying the authorization server that issued the token | Exact match against the configured trusted issuer |
| `sub` | Subject, identifying the principal represented by the token | Identifies the principal to enforce permissions and check resource ownership |
| `aud` | Audience, one or more resource servers the token was issued for | Confirms the token was issued for the exact API processing the request |
| `exp` | Expiration timestamp of the token, in Unix seconds | Rejects expired tokens, accounting for small policy-defined clock skew |
| `iat` | Issuance timestamp of the token, in Unix seconds | Detects tokens with unreasonable or overly old issuance times per policy |
| `jti` | Unique identifier of the token | Supports tracing, reconciliation, or token blocking when stateful checks exist |
| `client_id` | Identifier of the OAuth client that requested the token | Distinguishes the calling application from the subject the token represents |

Several points must be agreed upon upfront in the contract:

- `iss` is the exact issuer identifier, usually an HTTPS URL. Do not normalize it differently during comparison if doing so alters the configured value.
- `sub` must have stable semantics within the issuer's scope. For user-involved flows, this is typically the user identifier; for machine-to-machine flows, the contract must clarify which workload or principal the subject represents. Never assume `sub` always equals `client_id`.
- `aud` must identify the exact target API. A token with a valid signature but an audience for a different API must still be rejected. JWT permits `aud` to be a string or an array of strings; both sides must agree on the issued format and validation logic.
- `exp`, `iat`, and `nbf` (if present) are Unix timestamps in seconds, not milliseconds. Lifetime policies should be short, commensurate with API sensitivity and client token refresh capability.
- `jti` uniquely identifies a token, though the claim itself does not invalidate a token. To enable immediate revocation or anti-replay using `jti`, the resource server needs a stateful mechanism such as a denylist or bounded lookup store.
- `client_id` does not replace `sub`: one identifies the OAuth application, while the other identifies the subject the token represents.

## 3. Scopes and Extension Claims

The `scope` claim may appear to represent granted OAuth permissions. Under the RFC 9068 profile, if this claim is present, its value must be a JSON string of space-separated scopes, for example:

```json
{
  "scope": "orders:read orders:cancel"
}
```

The resource server must check the required scope for each operation. Having a valid token does not mean having sufficient permissions: a token with only `orders:read` must not be allowed to cancel an order. If a token lacks a required scope or permission claim, the API should return 403 after successfully authenticating the token.

Systems can define extension claims for tenants, groups, roles, or authentication context. Example:

```json
{
  "https://api.example.com/claims/tenant_id": "tenant-42",
  "https://api.example.com/claims/roles": ["order-reader"]
}
```

Extension claims must have collision-resistant names, fixed data types, and semantics documented in the contract. If an API expects a single value, do not emit a string in some cases and an array in others. Also specify whether the claim is mandatory, how an absent value is interpreted, and which versions support that claim.

Scope and role are not directly interchangeable concepts. Scope typically describes actions a client is authorized to request on an API; role typically describes a business-domain role or permission group of the principal. If an API uses both, the rules for combining them must be explicitly defined. Do not automatically grant all permissions of a role merely because the token carries that role name.

Include only claims the resource server genuinely needs. Fields such as email, display name, phone number, or profile details increase personal data exposure if tokens are logged, copied, or misrouted. If an API only needs a stable subject ID, use the subject ID.

## 4. Payload Example and Claim Contract

The payload below is an illustrative example of an access token issued to call an orders API:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-8f31a2",
  "aud": ["https://api.example.com/orders"],
  "client_id": "web-storefront",
  "iat": 1796383000,
  "exp": 1796386600,
  "jti": "9b2b1f7d-2b8d-4a36-a0c7-5d37b49f19a2",
  "scope": "orders:read orders:cancel",
  "https://api.example.com/claims/tenant_id": "tenant-42"
}
```

Upon receiving this token, the orders API must verify at minimum that the issuer is `https://identity.example.com/`, the audience contains the orders API identifier, the token is unexpired, issuance time is reasonable, and the signature is valid under the issuer's key. Only then does the API use the verified `sub`, `scope`, and `tenant_id` to decide whether the request is permitted.

A useful claim contract should specify the following:

1. **Issuer and audience:** which issuers are trusted, each API's audience identifier, and rules when a token has multiple audiences.
2. **Subject and client:** what user, workload, or principal `sub` represents; which application `client_id` identifies; how the two values behave across grant types.
3. **Mandatory and optional claims:** claim names, JSON types, formats, value domains, mandatory status, and behavior when absent.
4. **Permissions:** naming conventions for scopes, roles, or permissions; which API operations require which permissions; how multiple permissions combine.
5. **Lifetimes:** time units, maximum TTL, clock skew, and handling of overly old tokens.
6. **Token protection:** permitted algorithms, key selection rules, expected `typ`, trusted JWKS source, and key rotation process.
7. **Compatibility:** how to add new claims, deprecate old claims, and coordinate versions between the authorization server and resource servers.

The example above is not a token usable in practice. In a real environment, values for `iss`, `aud`, custom claim names, algorithms, lifetimes, and scopes must follow the contract agreed upon across systems.

## 5. Distinguishing Access Tokens from ID Tokens

Both access tokens and ID tokens can be represented as JWTs, yet they serve two distinct purposes:

| Criterion | JWT Access Token | OpenID Connect ID Token |
|---|---|---|
| Purpose | Authorizes access to resource servers | Provides user authentication information to the OIDC client |
| Audience | API or resource server | OIDC client with matching `client_id` |
| Primary consumer | Resource server | OIDC client |
| API access decisions | Based on audience, scope, and API policy | Never use an ID token instead of an access token to call an API |

Do not infer that any JWT carrying `sub`, `iss`, and `exp` can be used anywhere. A resource server must validate tokens strictly per its access token profile and its own audience. Likewise, an OIDC client must validate ID tokens per OIDC rules, including the client-targeted audience and related checks like `nonce` when required by the flow.

## 6. Resource Server Verification of JWTs and JWKS

JWKS (JSON Web Key Set) is the collection of public JWKs provided by an issuer for recipients to verify signatures or perform published cryptographic operations. With asymmetric signing, the authorization server keeps the private key to sign; the resource server retrieves public keys from JWKS. Never expose private signing keys in a public JWKS.

A typical verification workflow comprises these steps:

1. **Receive the token over an appropriate channel.** For bearer tokens, clients typically send `Authorization: Bearer <token>` over HTTPS. Never log raw tokens or put them in URLs.
2. **Parse with bounds.** Validate format, size, and JWT structure before deep processing. Do not treat a newly decoded payload as trustworthy data.
3. **Check token type and algorithm.** Require `typ` matching the access token profile; accept only algorithms in a preconfigured allowlist. Reject `none` and incompatible key/algorithm combinations.
4. **Select key from trusted issuer.** Use `kid` to locate the matching JWK in the JWKS configured for `iss`. Check key type, intended use, and algorithm compatibility before verifying the signature.
5. **Verify the signature.** Only after the signature is valid may claims in the payload be trusted. Never fetch keys from arbitrary token-supplied URLs like `jku`; doing so can open SSRF vulnerabilities or cause the API to trust wrong keys.
6. **Check standard claims.** Match `iss`, confirm `aud` includes the current API, check `exp`, `iat`, and `nbf` if present. Apply only small, bounded clock skew consistent across services.
7. **Enforce the permission contract.** Check scope, tenant, subject, and extension claims required for the operation. Check resource ownership at the business layer; broad scopes do not themselves prove the caller owns a specific record.
8. **Check sender constraints if present.** If the token uses a sender-constrained mechanism such as mTLS or DPoP, verify the corresponding proof and `cnf` claim per the deployed profile. Never skip this step and treat the token as a plain bearer token.

Token authentication errors typically result in 401. Authenticated tokens lacking scopes or failing access policies typically result in 403. Responses returned to clients should be helpful enough for handling without revealing key details, signature specifics, or internal configuration.

## 7. Key Rotation and JWKS Caching

Issuers may rotate signing keys periodically or during incident response. Resource servers need explicit JWKS caching and key update policies:

- Cache JWKS for a reasonable duration to avoid fetching keys on every request; fetch JWKS only from the HTTPS endpoint configured for the issuer.
- Upon encountering an unknown `kid`, refresh JWKS once using a rate-limited mechanism and retry verification. Never let every token with an unknown `kid` trigger an unbounded network fetch.
- During scheduled key rotation, the issuer publishes the new public key before signing with the corresponding private key. During transition, JWKS may hold both old and new keys.
- Retain the old key long enough to verify unexpired tokens signed with it. Only after tokens expire plus reasonable clock skew should the issuer remove the old key as planned.
- When a key is compromised, coordinate key revocation, invalidation of related tokens, and emergency cache updates. Cache lifetimes and token TTLs directly affect how long an old key remains accepted.

Self-contained JWTs allow resource servers to verify without calling the issuer on every request, but immediate revocation is harder than with opaque tokens. `jti` is only useful for revocation if the system checks it against external state. Options include short TTLs, `jti` denylists, introspection, or session/subject revocation mechanisms depending on requirements. Balance latency, availability, and revocation immediacy.

## 8. Common Design Mistakes

- **Sharing one audience across all APIs:** tokens are over-scoped and one API can accept tokens meant for another. Define audiences per resource server and verify strictly.
- **Trusting claims before signature verification:** attackers can craft payloads with arbitrary `role: admin` or `tenant_id`. Only use claims after all verification steps pass.
- **Confusing `sub` with `client_id`:** the system loses the ability to distinguish the user/workload from the OAuth application requesting the token. Define distinct semantics for each claim.
- **Treating roles as API permissions:** business roles may be overly broad or fail to reflect permissions consented/granted to the client. Define explicit mapping policies across roles, scopes, and resource permissions.
- **Putting sensitive data in the payload:** signing does not hide content. Minimize claims to what is strictly necessary.
- **Checking only the signature:** a token can still have the wrong issuer, wrong audience, be expired, or lack permissions. A valid signature is only one part of verification.
- **Fetching keys from token-specified URLs:** opens paths to SSRF and untrusted key sources. Obtain JWKS from trusted issuer configuration.
- **Assuming `jti` self-revokes tokens:** a unique identifier does not create revocation state. A state-checking mechanism is needed if immediate revocation is required.
- **Using ID tokens to call APIs:** ID tokens are for OIDC clients. APIs require access tokens with audience and permissions meant for that exact API.

## 9. Design and Integration Checklist

Before putting a JWT access token profile into production, the development team should confirm:

- [ ] Issuer, audience, and subject `sub` are clearly defined for each client and grant type.
- [ ] Tokens conform to the chosen profile, including access token `typ` and mandatory claims.
- [ ] Data types, formats, and semantics of scopes and extension claims are documented in a contract.
- [ ] Resource servers use algorithm allowlists, trusted JWKS, and verify signatures before trusting claims.
- [ ] APIs verify issuer, audience, expiration, and permissions for every operation.
- [ ] TTLs, clock skew, JWKS caching, and key rotation procedures are agreed upon.
- [ ] Logging policies avoid exposing bearer tokens or unnecessary personal data.
- [ ] Revocation requirements, sender constraints, and behavior when issuer/JWKS are temporarily unreachable are defined.

A solid claim contract ensures the authorization server and resource servers interpret tokens the same way. As a result, APIs can verify the right issuer, right recipient, right subject, and right permission scope before processing requests.
