# Issuer Identity and Stable Identifiers

## Learning Objectives

After this lesson, you will be able to:

- Explain who the **issuer** is, why `iss` is part of the trust boundary, and why a domain name or a valid signature alone is not enough to accept a token.
- Distinguish the issuer identifier from `sub` (subject), `aud` (recipient), `client_id` (client application), `kid` (signing key), and an organization's display name.
- Establish rules for stable issuer identifiers, exact-match validation, and safe handling of multi-issuer/multi-tenant systems.
- Recognize the impact of key rotation, domain changes, Authorization Server migration, and token revocation on trust relationships.
- Apply these rules to JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OpenID Connect (OIDC) flows.

## 1. An Issuer Is a Security Identity

An **Issuer** is the entity that issues tokens and is responsible for the assertions inside those tokens under a trust agreement. In OAuth 2.0, the issuer is typically the **Authorization Server** (AS); in OIDC, the OpenID Provider (OP) is the issuer of the ID Token. A Resource Server (API) needs to know which issuers it accepts tokens from before trusting any information inside a token.

For example, a retail system uses an issuer with the identifier:

```text
https://identity.example.com/realms/retail
```

This value is a **stable protocol identifier**, not the product name "Retail Login", a running server hostname, a Kubernetes node address, or the login page URL seen by users. A cluster of multiple servers can collectively represent one issuer; conversely, one identity platform can operate multiple isolated issuers per tenant or environment.

The issuer usually appears as the `iss` claim in a JWT:

```json
{
  "iss": "https://identity.example.com/realms/retail",
  "sub": "user-4821",
  "aud": "api://orders",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900
}
```

*The payload above only illustrates claims; a JSON payload by itself does not prove the token's origin or validity.*

According to JWT (RFC 7519), `iss` is the claim used to identify the issuer; using this claim in general JWTs depends on the application agreement. For an **OIDC ID Token**, `iss` is a required claim. For a **JWT access token following the RFC 9068 profile**, `iss` is also a required claim. A Resource Server should only accept tokens under a well-defined validation contract, rather than guessing from the presence of a claim.

## 2. Distinguishing Commonly Confused Identifiers

| Component | Question It Answers | Example | Verification Consequence |
| --- | --- | --- | --- |
| `iss` — issuer | **Who issued** the token? | `https://identity.example.com/realms/retail` | Must belong to the trusted issuer list and match the configured identifier. |
| `sub` — subject | **Which subject** is the token about? | `user-4821` | Usually unique only within an issuer; user identities should be keyed by the `(iss, sub)` pair. |
| `aud` — audience | **Who is** the token intended for? | `api://orders` | The Orders API rejects tokens issued for other APIs, even from the same issuer. |
| `client_id` | **Which client application** participated in token issuance? | `web-order-portal` | Does not replace issuer or audience checks. |
| `kid` — key ID | **Which key in the appropriate key set** was used for the signature? | `signing-key-2027-01` | Key-selection hint; does not prove who the issuer is and is not a global identifier. |
| `jti` — token ID | **Which specific token** is this? | `9a7f-...` | Useful for auditing, replay detection, or revocation when supported by the system. |
| Display name | What is the issuer/brand called? | "Retail Identity" | Can change without necessarily changing `iss`. |

Two completely different issuers can both issue tokens with `sub = "42"`. If an application stores accounts solely by `sub`, they can collide:

```text
(https://identity.example.com/realms/retail, 42)  -> User A
(https://identity.example.com/realms/partner, 42) -> User B
```

Especially in OIDC, `sub` is designed to be stable within an issuer's scope and may be a *pairwise* identifier that differs across client groups. Never use email, username, or display name as a substitute for `(iss, sub)` when a security identifier is required.

## 3. How Does the Issuer Become the Root of the Trust Model?

A secure system starts from a **trusted issuer configuration controlled by operations**. The issuer can publish OIDC or OAuth 2.0 Authorization Server metadata containing the `issuer` field and information to retrieve verification keys (such as `jwks_uri`). The Resource Server links **issuer identifier → matching metadata → allowed key set → token usage conditions**.

```mermaid
flowchart TD
    A["Configured trusted issuer<br/>and expected audience"] --> B["Metadata / JWKS bound to issuer"]
    C["Receive access token"] --> D["Read header, claims for routing<br/>(do not trust data yet)"]
    D --> E{"iss matches allowed<br/>issuer exactly?"}
    E -- No --> X["Reject"]
    E -- Yes --> F["Verify signature using key<br/>of corresponding issuer"]
    B --> F
    F --> G{"Signature and algorithm<br/>valid?"}
    G -- No --> X
    G -- Yes --> H["Verify iss, aud, exp, nbf,<br/>token type, permissions/scope"]
    H --> I{"All conditions<br/>satisfied?"}
    I -- No --> X
    I -- Yes --> J["Allow request processing<br/>per specific permissions"]
```

Note the trust order: the system may **tentatively read** `iss` from an unverified JWT to select a configuration from an allowed-issuer list; that value **is not considered valid** until the signature and all verification conditions have been proven. If there is only one issuer, select the pinned configuration directly without letting the token decide where to fetch keys.

**Checks that must go together:**

1. **Issuer:** `iss` must match the trusted value exactly; a JWT with a valid signature from a different issuer must still be rejected.
2. **Signature and algorithm:** allow only algorithms matching configuration; retrieve keys from the trusted key set bound to that issuer. `kid` is a key-lookup index and must never be used to arbitrarily switch to an unknown key source.
3. **Audience:** the API compares `aud` against its own resource identifier. Do not accept access tokens intended for another API.
4. **Lifetime:** check `exp`, `nbf`, and policies on `iat`/clock skew as needed.
5. **Token type and permissions:** access tokens are for API access; ID Tokens are for OIDC clients; refresh tokens are for token renewal endpoints. Also check `scope`, roles, or permissions appropriate for the operation.
6. **Required status:** if policy demands immediate revocation or replay detection, combine introspection, revocation lists, short-lived tokens, or session controls.

A **valid signature** only proves that the token was signed by a corresponding key. Until you verify that the key is authorized for the **expected issuer**, the signature does not prove the token came from a trusted source. Similarly, an `iss` string written in a payload is not proof of authenticity: anyone can craft a payload claiming to be a well-known issuer.

## 4. What Does "Stable Identifier" Mean?

A stable identifier is an issuer value treated by all parties as a **long-lived reference key in the security contract**. Services, client applications, logs, and authentication configurations use this value consistently across infrastructure scaling, TLS certificate replacements, or token signing key rotations.

Example:

```text
Trusted issuer: https://identity.example.com/realms/retail

Month 1: sign with key-A  -> iss is still the same URL
Month 2: add key-B        -> iss is still the same URL
Month 3: retire key-A     -> iss is still the same URL
```

**Key rotation does not mean changing the issuer.** Multiple keys can coexist in a JWKS during a transition period; verifiers need to refresh the key set safely and accept only tokens still valid per policy. Conversely, if `iss` changes, clients and APIs using exact matching may immediately reject new tokens—even when the company, users, or servers have not changed.

Design decisions to apply:

- **Scope identifiers by security boundary:** use separate issuers for production and staging; when tenants are independent trust domains, consider separate issuers per tenant.
- **Keep URLs under clear ownership:** use HTTPS and domains/namespaces controlled by the organization; protect DNS, TLS, domain administration rights, and metadata publishing configurations.
- **Avoid tying to volatile deployment locations:** do not use pod hostnames, nodes, ephemeral IP addresses, or build versions as `iss`.
- **Standardize the exact format:** enforce consistent scheme, host, path, and trailing-slash rules; test that all components use the exact same value.
- **Manage changes like contract changes:** changing an issuer requires inventorying all clients, Resource Servers, metadata, audiences, key caches, and account mappings before rollout.

### Exact Matching Is a Security Requirement

Under JWT string comparison rules and OIDC validation rules, issuer values are compared using **case-sensitive** string matching; never arbitrarily strip trailing `/`, alter hosts, change paths, decode/normalize URLs, and conclude that two issuers are "equivalent."

| Trusted Issuer | `iss` in Token | Result |
| --- | --- | --- |
| `https://id.example.com/tenant/a` | `https://id.example.com/tenant/a` | Issuer matches; remaining checks still required. |
| `https://id.example.com/tenant/a` | `https://id.example.com/tenant/a/` | Mismatch. |
| `https://id.example.com/tenant/a` | `https://id.example.com/tenant/b` | Mismatch, even on the same domain. |
| `https://id.example.com/tenant/a` | `http://id.example.com/tenant/a` | Mismatch. |
| `https://id.example.com/tenant/a` | `https://ID.example.com/tenant/a` | Mismatch under string-matching rules; do not auto-normalize host. |

An OIDC issuer is an HTTPS URL containing no query or fragment; metadata discovery must use the standard mechanism supported by the provider. Never invent a URL concatenation rule from untrusted data. One issuer can represent an AS cluster, but every component authorized to issue tokens must emit the **exact same published issuer string**.

## 5. Binding Issuer to JWTs, Opaque Tokens, and OAuth/OIDC Token Types

| Token Type | How Is Issuer Represented / Checked? | Responsible Party |
| --- | --- | --- |
| **JWT access token** | Read `iss` in claims, verify signature using keys bound to issuer, validate `aud`, lifetime, token type, and permissions. Under the RFC 9068 profile, header `typ` identifies a JWT access token (e.g., `at+jwt`). | Resource Server |
| **Opaque access token** | Token string is not assumed to contain readable claims. Resource Server queries a **trusted introspection endpoint**; `active` response and claims/metadata are returned by the AS per contract. `iss` in an introspection response is optional per RFC 7662. | Resource Server and AS introspection |
| **OIDC ID Token** | Client verifies `iss` from the expected OP, signature, `aud` matching the client, lifetime, and conditions like `nonce`/`azp` when applicable. ID Token confirms login info to the client, not as a substitute for an API access token. | OIDC Relying Party / Client |
| **Refresh token** | Usually opaque; the client holds it in a relationship with the **issuing AS and authorized client**. The AS checks bindings and may rotate or revoke the refresh token. | Authorization Server |

A common point of confusion: an opaque token has no payload for the Resource Server to "read `iss`". The AS's identity is anchored to the **introspection endpoint configured by the API**, the authentication mechanism to that endpoint, and the response contract. The API must never take an arbitrary opaque token and probe every AS until one accepts it.

For JWT access tokens, never treat the presence of `sub`/`email` as a sign allowing login or access. An ID Token may also be signed by the same issuer and contain a valid `sub`, yet **its audience and intended purpose differ**. This causes a *token confusion* bug if the API does not distinguish token types.

## 6. Example: Designing a Resource Server to Accept the Right Issuer

Suppose the Orders API accepts only JWT access tokens issued by the `retail` issuer for audience `api://orders`. The configuration declared by operations is:

```yaml
trustedIssuer: "https://identity.example.com/realms/retail"
expectedAudience: "api://orders"
allowedAlgorithms: ["RS256"]
acceptedTokenKind: "access_token"
```

An illustrative validation flow (library-agnostic pseudocode):

```java
// All fields read from rawToken are untrusted until verification succeeds.
TokenHeader header = parseHeaderWithoutTrust(rawToken);
TokenClaims hints = parseClaimsWithoutTrust(rawToken);

IssuerConfig issuer = configuredTrustedIssuer; // server-side configuration
if (!constantStringEquals(hints.iss(), issuer.issuerId())) {
    throw new UnauthorizedException("Unexpected issuer");
}

// Verifier uses only allowed algorithms and keys of the configured issuer.
VerifiedToken token = verifier.verifySignature(
    rawToken,
    issuer.allowedAlgorithms(),
    issuer.trustedJwks(),
    header.kid()
);

requireEqual(token.issuer(), issuer.issuerId());
requireAudience(token.audience(), "api://orders");
requireValidTimes(token.issuedAt(), token.notBefore(), token.expiresAt());
requireAccessTokenType(token);  // per the token profile in use
requireScope(token.scopes(), "orders:read");
```

In a Spring Security application, configuring `spring.security.oauth2.resourceserver.jwt.issuer-uri` helps the Resource Server discover metadata/keys for the configured issuer and validate the issuer. You still need to configure or add validators for **audience**, token type, and business conditions per the API's contract. Never assume that adding `issuer-uri` alone handles all authorization checks.

If a service accepts tokens from **multiple issuers** (e.g., retail and partner), use an explicitly declared allowlist mapping table:

```text
https://identity.example.com/realms/retail
  -> retail JWKS set, retail audience policy

https://partner-id.example.net/oidc
  -> partner JWKS set, partner audience policy
```

The unverified `iss` value may only be used as a **lookup key in a fixed list**. Never do the following:

```java
// WRONG: token directly controls target URL and where trust material is fetched from.
String issuer = parseClaimsWithoutTrust(token).iss();
Jwks keys = httpGet(issuer + "/keys");
acceptIfSignatureVerifies(token, keys);
```

This anti-pattern opens the door to self-issued attacker tokens, unauthorized internal network access (SSRF), and trusting keys from an unauthorized party. Likewise, `jku`, `x5u`, or `kid` headers must never be allowed to specify a URL or key set outside the trusted list.

## 7. Issuer Lifecycle: Key Rotation, Migration, and Trust Revocation

**Case A — signing key rotation:** keep `iss` unchanged, add the new key to the authoritative key set, begin signing with the new key, retain the old key long enough for unexpired JWTs per policy, and retire the old key after an appropriate window. The Resource Server refreshes JWKS from the pinned source, manages caching, and rate-limits refreshes upon encountering an unknown `kid`. Key rotation can happen independently of changing the issuer.

**Case B — changing provider or issuer domain:** this is a **protocol-level identity change** if the `iss` string changes. A controlled migration plan can include:

1. Identify the old and new issuers, the clients and APIs trusting each issuer, tenant scopes, audiences, and `(iss, sub)` mappings.
2. Configure **both exact issuers** only during the migration window if policy allows; each issuer keeps its own metadata/keys, audiences, and rules.
3. Migrate clients to the new endpoints, issue new tokens under the new issuer, and update account links through a verified process.
4. Monitor traffic and token lifetimes; stop accepting the old issuer after the announced cutoff date, and handle legacy sessions/refresh tokens per policy.
5. Remove metadata, keys, exceptions, and trust configurations of the old issuer once migration completes.

Never accept every issuer sharing a domain suffix, never automatically "rewrite" `iss` in a token, and never treat a shared signing key as a substitute for issuer identity. Changing issuers sometimes requires users to re-authenticate or re-consent; refresh tokens from the old AS are not implicitly valid at the new AS.

**Case C — issuer compromised or domain control lost:** you must have a way to stop trusting affected issuers/keys, assess unexpired tokens, and trigger revocation/lifetime reduction procedures based on token type. A stable `iss` string does not mean an issuer stays trustworthy forever. DNS ownership, issuer configuration, metadata/JWKS endpoints, and signing keys are all security assets that must be governed.

## 8. Issuer Confusion and Common Mistakes

| Mistake | Scenario | Control to Apply |
| --- | --- | --- |
| **Trusting only the `iss` string** | Attacker crafts a self-signed JWT and sets `iss` to a real issuer. | Verify signature with keys authorized for the configured issuer. |
| **Checking only the signature** | JWT is validly signed, but belongs to another tenant or AS. | Check exact `iss`, `aud`, token type, and tenant policy. |
| **Fetching JWKS from a self-declared issuer** | API accepts an arbitrary issuer and downloads keys from the address supplied in the token. | Allowlist issuers, pin metadata/JWKS, block arbitrary URLs, and restrict network access. |
| **Using `kid` as an identity** | Two issuers share the same `kid` such as `key-1`. | Select keys within the trusted issuer's namespace; never treat `kid` as global. |
| **Merging users by `sub`** | Tenant A and Tenant B both have `sub = 42`. | Use the `(iss, sub)` pair and validate tenant context. |
| **Confusing ID Token with access token** | API accepts an ID Token signed by the right issuer, even though `aud` is the client. | Enforce proper token purpose/profile and API audience. |
| **Silently changing the issuer** | A new AS issues tokens with a new `iss`, causing APIs to reject them. | Manage migration and explicit trust configuration with a firm cutoff date. |
| **Mix-up across multiple Authorization Servers** | An OAuth client using multiple ASes mixes a response from one AS into another AS's session (*mix-up*). | Bind the authorize session to the intended AS, proper redirect URI/`state`, and validate the AS identifier in the authorization response when using RFC 9207. |

In an OAuth client integrating multiple ASes, the `iss` parameter in the **authorization response** (RFC 9207) identifies which AS generated the response to prevent *mix-up* attacks. It differs from checking the `iss` claim inside a JWT: both must be handled at the appropriate step of the flow, without replacing `state`, redirect URI checks, and other protections.

## 9. Practice Scenarios

The Orders API is configured with:

```text
Trusted issuer = https://id.example.com/realm/store
Expected aud   = api://orders
Required scope = orders:read
```

Evaluate the following requests, assuming tokens are unexpired and unrevoked:

| Received Token | Decision | Reason |
| --- | --- | --- |
| JWT signed by `store`'s trusted key; `iss` matches; `aud = api://orders`; sufficient scope; right token type | **Accept** | All stated conditions are met; specific resource permissions must still be authorized if needed. |
| JWT from `https://id.example.com/realm/partner`; same `sub` and `aud` | **Reject** | Issuer crosses the wrong trust boundary. |
| JWT has `store`'s `iss` but signed by an attacker-generated key | **Reject** | Signature fails verification against the trusted issuer's keys. |
| JWT from `store` but `aud = api://billing` | **Reject** | Token is not intended for the Orders API. |
| ID Token from `store`, `aud` is `web-store-client` | **Reject at Orders API** | Purpose and audience of an ID Token are wrong for the API. |
| JWT from `store` with `iss` having an extra trailing `/` | **Reject** | Exact issuer matching fails. |
| Opaque token confirmed `active = true` by `store` AS via trusted introspection, with matching audience and scope | **May accept** | Based on authoritative introspection result and remaining policies; no need to decode the token locally. |

**Self-check questions**

1. Why does changing `kid` during key rotation not require changing `iss`?
2. Why should `sub` alone not be used to link users across two issuers?
3. If an API downloads JWKS based on whatever `iss` value it receives, what part of the trust model has been broken?
4. When a company rebrands, when should `iss` remain unchanged, and when is an issuer migration plan mandatory?

**Answer hints:** (1) `kid` identifies a signing key within a key set, whereas `iss` identifies the issuing entity; (2) `sub` is scoped to an issuer; (3) the token sender has been allowed to choose the key source the API trusts; (4) keep it unchanged when security boundaries and protocol identifiers do not change, whereas if the actual issuer string changes, all trusting parties must migrate in a controlled manner.

## 10. Implementation Checklist

- [ ] Define and document allowed issuers per environment and tenant as appropriate; use exact, unique strings per contract.
- [ ] Load metadata/JWKS only from trusted configurations; never let tokens arbitrarily specify key sources.
- [ ] Verify signature, algorithm, `iss`, `aud`, lifetime, token type, and scope/permissions for each API.
- [ ] Key subject identifiers on the `(iss, sub)` pair where appropriate; record the issuer in audit logs while avoiding logging sensitive token values.
- [ ] Establish procedures for key rotation, JWKS cache refresh, token revocation, and retiring trust in legacy issuers.
- [ ] Test tokens from other issuers, wrong audiences, wrong token types, forged signatures, retired keys, and issuer trailing-slash variants.

**Remember:** The issuer is the identifier of the **authority that issues tokens**, but trust is only established when the system binds the right issuer to **trusted verification keys/endpoints** and validates **what the token may be used for, for whom, and for how long**. Keeping the issuer stable keeps these trust relationships clear and manageable across the entire token lifecycle.
