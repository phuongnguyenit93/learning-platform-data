# Issuer Validation

A Resource Server receives an access token with a valid signature, unexpired timestamp, and the **orders:read** scope. If that token was signed by an Authorization Server used for a staging/test environment, should the production API accept it? **No.** A valid signature only proves the token matches a verification key; it does not prove the issuing source is one the API chose to trust.

**Issuer** is the party that issues the token. In a JWT, the **iss** (*issuer*) claim identifies the issuing party. **Issuer validation** means comparing the issuing source identity declared by the token against **an issuer preconfigured as trusted by the Resource Server**, while verifying the token's signature or status against that very source. This step establishes the **root of trust** before evaluating audience, scope, and resource access permissions.

This lesson belongs to the **Token validation** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects JWTs, opaque tokens, OAuth 2.0/OIDC, validation of claims, scope, and audience, storage and revocation, as well as how to respond when an issuer or signing key is compromised.

After this lesson, you will be able to explain the issuer's role in the trust model, properly validate **iss**, bind issuers to JWKS/verification keys or introspection, distinguish issuer from audience and subject, and test wrong-issuer scenarios in multi-API or multi-tenant systems.

## 1. Issuer answers the question: Who issued the token?

In an OAuth 2.0 system:

- **Authorization Server (AS)** authenticates/approves token issuance conditions and issues access tokens.
- **Client** receives the token to call protected resources.
- **Resource Server (RS)** receives the token, checks validity, and evaluates authorization for specific APIs/resources.

For JWTs, the issuer is normally represented by the **iss** claim. Illustrative payload:

~~~json
{
  "iss": "https://auth.example.org/realms/shop",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800
}
~~~

This is merely illustrative JSON, **not a usable token**. The `iss` claim indicates the token *self-declares* it was issued by **https://auth.example.org/realms/shop**; to trust that claim, the verifier must verify the key source, signature, issuer policy, and relevant token conditions.

| Field | What does it answer? | Example |
|---|---|---|
| **iss – issuer** | Who issued the token? | https://auth.example.org/realms/shop |
| **sub – subject** | Which subject does the token describe? | user-42, or a service account depending on grant |
| **aud – audience** | Who is the token intended for? | orders-api |
| **client_id** | Which OAuth client was issued the token? | shop-web |
| **scope** | What permission scope was granted to the token? | orders:read |
| **exp** | When does the token expire? | Unix timestamp in seconds |

**Issuer differs from audience.** Orders API and Payments API may both trust the organization's issuer yet accept different audiences. A token with the right issuer but `aud` set to **payments-api** still cannot be used at the Orders API. Conversely, a token with audience **orders-api** from an untrusted issuer must also be rejected.

**Issuer differs from subject.** ID **user-42** issued by issuer A may be completely different from **user-42** issued by issuer B. In multi-issuer systems, never merge identities solely by `sub`; always use the **(issuer, subject) pair** or an internal identifier mapped through a trusted process.

## 2. The `iss` claim does not establish trust on its own

Because JWT has an open structure, anyone holding a token can Base64url-decode the payload to read **iss**. An attacker can also craft JSON setting `iss` to a legitimate issuer's URL. Therefore:

> **Reading `iss` only tells you what issuing source the token claims; verifying the token against trusted configuration tells you whether that source is accepted.**

Consider three scenarios:

1. Token has **iss=https://auth.example.org/realms/shop** but a forged signature → **reject**.
2. Token has a valid signature from another issuer such as **https://auth.attacker.example** and `aud=orders-api` → **reject** because the issuer is not configured as trusted.
3. Token has a valid signature from the right issuer and `aud=orders-api`, but is expired or lacks scope → still **reject** under the corresponding condition.

These checks complement one another. Never use *one* passing check to skip the remaining ones.

### The trust boundary lies in Resource Server configuration

The Resource Server must maintain an **allowed issuer list** from trusted configuration. For a single-issuer system, simple config might look like:

~~~yaml
security:
  trusted-issuer: https://auth.example.org/realms/shop
  expected-audience: orders-api
~~~

The YAML above is a **conceptual config sample**, not exact configuration for a specific framework. What matters is that **trusted-issuer** and **expected-audience** are set by operators, never taken from the client's request and passed straight into the verifier.

If the system supports multiple issuers, it must configure **each valid issuer together with its key source/verification method, algorithms, and corresponding policy**. Never let a token declare an arbitrary issuer and automatically add it to the trust list.

## 3. Issuer validation is tied to signatures and keys

For asymmetrically signed JWT access tokens, the Authorization Server holds the **private signing key**, while the Resource Server uses the corresponding **public key** to verify. Public keys are typically published via **JWKS (JSON Web Key Set)**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Resource Server
    participant CONF as Trust Configuration
    participant AS as Issuer / JWKS
    C->>RS: Bearer JWT access token
    RS->>CONF: Allowed issuers, audience, algorithms?
    CONF-->>RS: List of trusted issuers and key sources
    RS->>AS: Fetch JWKS from authenticated source when needed
    AS-->>RS: Public keys
    RS->>RS: Verify signature, iss, aud, expiration, token type
    RS->>RS: Evaluate scope and resource permissions
    RS-->>C: Permit or reject
~~~

A secure implementation must distinguish:

- **Selecting an allowed issuer:** identify the expected issuer from application, route, or authenticated tenant configuration.
- **Fetching trusted keys:** only obtain keys from JWKS/metadata bound to the configured issuer and verified over a secure connection.
- **Verifying the signature:** use a JOSE/JWT library, allowed algorithms, and an appropriate key.
- **Comparing `iss`:** after verification, the `iss` claim must match the selected issuer per the profile's matching rules.
- **Continuing token checks:** verify `aud`, timestamps, token type, revocation status, and authorization policy.

**`kid`** in the JWT header is only a *key identifier* that selects a key within a trusted issuer's key set. Two different issuers can use the same `kid` value; a verifier must never take issuer B's public key to verify a token processed in issuer A's context merely because `kid` collides.

Headers such as **alg**, **jku**, or **x5u** also do not empower a token to choose arbitrary algorithms or key-download locations. Support only configured algorithms, restrict JWKS sources, and prevent key/algorithm confusion.

### Avoiding the "self-proving token" loop

A dangerous anti-pattern:

~~~text
payload = base64urlDecode(token.payload)
jwks = download(payload.iss + "/keys")
key = jwks.find(token.header.kid)
if verifySignature(token, key):
    allow()
~~~

Because an unverified payload can be arbitrarily forged by an attacker, this flow lets **the token-supplied `iss` control the trusted key source**. An attacker can point the verifier to their own JWKS, self-sign a token, and be accepted if there is no independent issuer restriction.

In multi-issuer systems, `iss` may be *pre-read* as a **routing hint** to select an issuer already on the allowlist, but that hint **must not be treated as trusted** until signature and `iss` are re-verified against that issuer's exact configuration. Any issuer not in the allowlist must be rejected before making external key lookups.

## 4. Metadata and issuer discovery in OAuth 2.0/OIDC

An issuer is not just a string in a token; many systems publish metadata so Resource Servers or clients can discover **issuer endpoints, keys, and capabilities**. With OAuth 2.0 Authorization Server Metadata (RFC 8414) or OIDC Discovery, consumers can locate **issuer** and **jwks_uri** fields through the profile's discovery mechanism.

A hypothetical metadata document:

~~~json
{
  "issuer": "https://auth.example.org/realms/shop",
  "jwks_uri": "https://auth.example.org/realms/shop/protocol/openid-connect/certs"
}
~~~

This is purely illustrative, not a claim that all providers share the same endpoints. In profiles supporting discovery:

1. The consumer starts from a **preconfigured trusted issuer**.
2. Fetches metadata from the discovery location per profile rules, over a secure channel with protections against redirects to untrusted sources.
3. Verifies that **the `issuer` in metadata matches the expected issuer exactly**.
4. Only then uses endpoints/keys published in the metadata per policy.
5. Binds that key set to the corresponding issuer; never share freely across issuers.

An application may configure a **static JWKS URI** without automatic discovery, while still binding the URI/keys to a specific issuer and enforcing connection security and update/revocation rules.

**Never take a discovery URL from a user request or an unverified JWT and trust it immediately.** Fetching arbitrary URLs also creates unintended network access risks and blurs trust boundaries.

### Matching issuer: exact character-by-character

In JWT, the **iss** claim has type **StringOrURI**, and values are matched case-sensitively. In OIDC, issuer identifiers carry profile-specific URI constraints. Do not automatically:

- Strip trailing slashes from the path.
- Change uppercase/lowercase in any part of the identifier.
- Drop path segments such as **/realms/shop**.
- Swap **http** to **https** or vice versa.
- Substitute hostnames via DNS aliases or derive the issuer from the request hostname.

For example, **https://auth.example.org/realms/shop** and **https://auth.example.org/realms/shop/** are not equal strings. If an issuer identity changes, coordinate configuration across issuers and consumers instead of "normalizing to make it pass."

**An issuer is a contractual identity**, not automatically the hostname of the token endpoint, JWKS endpoint, or Resource Server. One Authorization Server can serve multiple realms/tenants on the same host, each with a distinct issuer.

## 5. Issuer across token types and verification mechanisms

| Case | Issuer source to trust | Where to check? | What to avoid |
|---|---|---|---|
| **JWT access token** | Configured issuer for Resource Server | Verify signature/key and **iss** claim, audience, time, token type | Accepting JWT signed by another issuer due to shared key/kid or scope |
| **RFC 9068 JWT access token** | Issuer per Authorization Server metadata and profile contract | **iss** is mandatory claim; apply full profile | Checking `iss` alone while skipping **aud**, **exp**, token type |
| **OIDC ID token** | OpenID Provider configured by Relying Party | Client checks **iss**, signature, **aud** containing client ID, and OIDC conditions | Sending ID token to Resource Server as access token |
| **Opaque access token** | Configured trusted Authorization Server/introspection endpoint | Resource Server checks status and metadata from authenticated source | Reading opaque string to guess issuer, or treating HTTP 200 as active |
| **Refresh token** | Authorization Server that issued and manages the token | Token endpoint checks credential, client binding, expiry, revocation | Sending refresh token to business APIs or mechanically applying JWT claim rules |

### 5.1. JWT access token

In foundational JWT (RFC 7519), **iss** is a registered claim but not automatically mandatory for *every* JWT based solely on that RFC. However, a Resource Server can and generally should **require an explicit issuer** under its security contract. Under the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, **iss is a mandatory claim**.

Verifying a valid signature while **failing to check `iss`** can lead to accepting tokens from another environment or an unapproved issuer in a multi-issuer setup.

### 5.2. OIDC ID token

Under OIDC, **iss** is a mandatory claim in ID tokens. The Client/Relying Party must verify that the issuer corresponds to the selected, trusted OpenID Provider. However, **an ID token's `aud` targets the client**, whereas an OAuth access token's audience targets the Resource Server. Thus, never use an ID token as an access token, even when **iss** and **sub** match.

OIDC also enforces specific conditions such as `nonce`, `auth_time`, and `azp` depending on flow and context. Checking issuer is part of the **ID token verification chain**, not a substitute for other conditions.

### 5.3. Opaque token and introspection

For opaque tokens, the Resource Server typically sends the token to the **introspection endpoint** of a preconfigured trusted Authorization Server, for example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <encoded-resource-server-credentials>

token=<opaque-access-token>&token_type_hint=access_token
~~~

Hypothetical response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.org/realms/shop",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

In **RFC 7662**, **active** is the core field, while **iss** and **aud** are optional metadata provided per contract. Not every issuer returns the exact fields shown. The Resource Server must:

1. Authenticate and secure the connection to the **trusted issuer's** introspection endpoint.
2. Check **active=true**, token type, expiry, and required conditions per profile.
3. If the contract requires **iss** in the response, match it against the trusted issuer; if omitted, bind the introspection/token source via a designed mechanism.
4. Check audience and scope per policy; do not assume a token is valid for all APIs just because introspection is active.
5. Reject when the source cannot be verified, the response is invalid, or required security conditions are missing.

**Introspection does not eliminate the issuer concept**: you are trusting a specific Authority to confirm token status. An **HTTP 200** response with **active=false** still means the token is inactive. Introspection caches must bound TTL and support revocation per risk level.

## 6. Issuer validation in multi-tenant or multi-issuer systems

Consider a SaaS platform using two issuers:

| Tenant/trust domain | Allowed issuer | Target resource |
|---|---|---|
| Tenant A | https://auth.example.org/realms/tenant-a | orders-api |
| Tenant B | https://auth.example.org/realms/tenant-b | orders-api |

Sharing a domain and Resource Server **does not make two issuers equivalent**. The system must explicitly determine which issuer is allowed to issue tokens for a request entering tenant A.

A safe multi-issuer workflow can be:

1. Determine **tenant context** from route, host, or other protected/verified data, never trusting a self-asserted tenant ID from the client alone.
2. From that context, obtain the **allowed issuer set** from server configuration.
3. If an **unverified `iss`** must be read to pick from that set, use it strictly as a routing hint; never treat it as a source for adding new issuers.
4. Verify the signature using **keys of the selected issuer** and match the **iss** claim exactly.
5. Check audience, scope, and permissions on resources belonging to the right tenant after the token is verified.

### Avoiding subject collision across issuers

Suppose:

~~~text
Issuer tenant-a + sub "user-42" -> Alice
Issuer tenant-b + sub "user-42" -> Bob
~~~

If the database stores only **user-42**, two people can be merged into one identity. Use an internal identifier mapped from **(issuer, subject)** and protect the account-linking flow. Never use **sub**, email, or username alone to decide identity in a multi-issuer system.

### Renaming or migrating an issuer

Switching from issuer **.../tenant-a** to **.../tenant-a-v2** is a change in trusted identity, not just changing a JWKS download URL. Resource Servers must be configured to accept the new issuer according to a migration plan; the old issuer is retired when migration completes, per policy. **Do not accept both indefinitely** without an approved, monitored need.

## 7. JWT verification pipeline: from issuer to authorization

~~~mermaid
flowchart TD
    A["Receive Bearer access token"] --> B{"Token belongs to accepted profile?"}
    B -->|No| X["Reject token"]
    B -->|Yes| C["Select configured issuer, trusted keys, and algorithms"]
    C --> D{"Signature valid for right issuer?"}
    D -->|No| X
    D -->|Yes| E{"iss matches expected issuer?"}
    E -->|No| X
    E -->|Yes| F{"aud, exp, nbf, and token type valid?"}
    F -->|No| X
    F -->|Yes| G{"Scope and resource permissions sufficient?"}
    G -->|No| Y["Deny authorization"]
    G -->|Yes| H["Execute permitted action"]
~~~

Conceptual safe pseudocode:

~~~text
validateAndAuthorize(request):
    token = requireBearerToken(request)
    if token missing:
        return 401

    # Issuer/audience context originates from trusted config
    policy = trustedRoutePolicy(request.route, validatedTenantContext)
    expectedIssuer = policy.issuer
    expectedAudience = policy.audience

    result = trustedJwtVerifier.verify(
        token,
        issuer = expectedIssuer,
        trustedKeys = keysBoundTo(expectedIssuer),
        allowedAlgorithms = policy.allowedAlgorithms,
        expectedTokenProfile = policy.accessTokenProfile
    )
    if result invalid:
        return 401

    claims = result.verifiedClaims
    if claims.iss != expectedIssuer:
        return 401
    if not audienceIncludesExactly(claims.aud, expectedAudience):
        return 401
    if not requiredTimeAndTypeChecksPass(claims, result.header):
        return 401
    if not scopeAllows(claims.scope, request.action):
        return 403

    resource = loadResourceInValidatedTenant(request)
    if not currentPolicyAllows(claims.iss, claims.sub, resource):
        return 403

    return executeAuthorizedOperation()
~~~

The code above is **pseudocode**. In Java or other languages, use a maintained JWT/OAuth validator to enforce full signature, issuer, audience, algorithm, claims, expiry, and token type checks; never build a JWT validator out of Base64url decoding alone. The purpose of the code is to highlight that **issuer must be paired with the right key source and verification policy**, not merely compared as a string.

### Reference Java/Spring Security configuration example

In a Spring Boot application using OAuth2 Resource Server JWT, configuration typically looks like:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.org/realms/shop
~~~

This is an example of **a single fixed issuer**; metadata discovery, supported algorithms, and default validators depend on the Spring Security version and configuration. **Do not assume `issuer-uri` automatically solves audience validation, resource authorization, revocation, or multi-issuer support.** You must configure and test expected audience and API permission policies separately, while handling keys/metadata according to operational requirements.

## 8. Why can an invalid issuer create severe vulnerabilities?

### 8.1. Staging tokens accepted in production

Staging issuer is **https://auth-staging.example.org**; production issuer is **https://auth.example.org**. If the production Orders API accepts any JWT signed by a shared key store without checking **iss**, tokens issued by staging can be mistakenly accepted. Separate issuers and keys per environment; write negative tests for staging tokens.

### 8.2. Mixing keys across multiple issuers

Two issuers share the same key ID **K1**. A verifier looking up keys globally by `kid` without binding to the issuer can pick the wrong key to verify a token. **Key lookup must belong to the selected issuer**; never treat `kid` as a system-wide key identifier.

### 8.3. Letting the token point to the JWKS address

An unverified JWT puts a URL in **jku** pointing to an attacker-controlled server. If the verifier fetches keys from that URL and trusts them, the attacker can sign tokens and pass verification. Fetch JWKS only from sources in the **configured issuer allowlist**, treating headers as untrusted data.

### 8.4. Failing to distinguish ID tokens and access tokens

An OIDC ID token has a valid `iss` and signature, but its `aud` targets the client. A Resource Server must not accept it as an access token. Check **the right token profile/type and audience**, not just `iss`.

### 8.5. Using `sub` without a namespace

An API or database maps **sub=user-42** directly to an account, ignoring issuer. When another tenant has the same `sub`, identities collide. Issuer source and identity mapping must be part of the policy.

### 8.6. "Fixing" issuer mismatches via string normalization

A verifier strips trailing slashes, changes hostnames, or drops paths to force an unmatched `iss` to match. This blurs boundaries when migrating realms/tenants. Use profile-compliant exact matching and clean issuer configuration.

### 8.7. Treating a validly signed token as sufficient

A token can be unexpired and properly signed by a trusted issuer, yet have another API's `aud`, insufficient scope, or belong to a user who lost tenant access. **Issuer validation is a necessary condition, not the entire Permit decision**.

## 9. Revoking trust when an issuer or signing key is compromised

To validate issuers properly, the Resource Server must be able to **stop trusting** an issuer when it is no longer safe.

- **A single bearer access token leaks:** an attacker can replay that token while it remains valid; revoking the token per system capability, short lifetimes, and storage protection are complementary measures.
- **Private signing key is compromised:** an attacker can mint new tokens with the legitimate issuer's `iss`. **Standard `iss` and signature checks are no longer enough**, because the signing trust root itself is compromised. The compromised key must be blocked across all verifiers, including those with cached JWKS.
- **Issuer or introspection endpoint is taken over:** even new keys or `active=true` responses cannot be trusted. The Resource Server may need to temporarily **disable the entire issuer** until infrastructure is restored and independently verified.

**Removing a public key from the Authorization Server's JWKS does not guarantee all APIs stop accepting that key**: many Resource Servers cache JWKS or use static key configuration. You need a trust-policy distribution mechanism where key/issuer revocation overrides caches, tested across every instance, gateway, and region.

**Revoking a refresh token does not automatically invalidate all existing JWT access tokens** when Resource Servers only verify signatures and expiration. Incident response must separately address revoking tokens, keys, and issuers. If the system must halt acceptance immediately, policy needs a status-check path or key/issuer blocklist.

During ordinary network disruptions, some systems may use cached public keys per a predefined availability policy. However, when a **key/issuer is confirmed compromised**, unexpired cache entries cannot justify continuing to trust a revoked source.

## 10. Errors and responses for invalid issuers

An API using Bearer tokens should distinguish **invalid tokens** from **insufficient permissions**:

| Situation | Common error | Meaning |
|---|---|---|
| Missing token, bad signature, wrong issuer, wrong audience, expired | **401 Unauthorized** | No access token accepted by the API |
| Valid token but missing required scope | **403 Forbidden** | Lacks granted permission for the action |
| Sufficient scope but subject lacks permission on resource | **403 Forbidden**, sometimes **404** per policy | Object-level authorization denied |
| Metadata/JWKS/introspection cannot be verified due to system error | **Deny/fail closed**, optionally temporary 5xx/503 | Must not skip issuer/signature validation to preserve access |

Invalid token error example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

HTTP/challenge policies must comply with Bearer token rules (RFC 6750) and the API contract. Do not expose internal configured public keys, raw JWTs, user data, or overly detailed reasons that help attackers probe issuer configurations. In server logs, record **safe reason codes** such as `INVALID_ISSUER`, the affected request, expected issuer, and policy version, **without logging raw tokens, authorization codes, or refresh tokens**.

## 11. Issuer validation test matrix

| Case | Expected outcome |
|---|---|
| JWT with right issuer, right signature/key, right audience, unexpired, sufficient scope and permissions | Permit |
| JWT with `iss` not in allowlist | Reject token |
| JWT claiming valid `iss` but signed by another issuer's key | Reject token |
| JWT with valid signature from staging calling production | Reject token |
| JWT with `iss` missing realm path segment or extra trailing slash | Reject token if not matching config |
| JWT with right `iss` but `aud` of another API | Reject token |
| JWT with right `iss` but expired `exp` | Reject token |
| JWT with right `iss` but missing scope | Deny authorization |
| JWT with right `iss`, sufficient scope, but user not in tenant | Deny authorization |
| Token with `kid` colliding with another issuer's key | Do not use wrong issuer's key; reject if correct source cannot be verified |
| Token containing `jku`/`x5u` outside permitted sources | Do not fetch/trust arbitrary URLs; reject without trusted key |
| Valid OIDC ID token sent as access token to API | Reject token |
| Opaque token introspection from trusted issuer returns `active=false` | Reject token |
| Opaque token `active=true` but issuer/audience binding unproven | Reject or require equivalent configured verification |
| JWKS unreachable, no trusted key available | Fail closed; do not skip signature check |
| Issuer blocked due to incident while token still signed by cached key | Reject token across all instances |
| Two issuers sharing `sub=user-42` | Identities distinguished by issuer and subject |

Evaluate **actual API behavior**, ensuring no sensitive data is returned and no side effects occur when issuer validation fails. Negative cases should be run using test tokens/keys in a controlled environment, without using production tokens or sharing real credentials.

## 12. Issuer validation implementation checklist

1. **Trust anchor:** which issuers are configured as trusted? Does config come from a controlled source, not an unverified token/request?
2. **Metadata:** if using discovery, does the `issuer` field in metadata match the expected issuer and is it fetched over a secure channel?
3. **Key binding:** are JWKS and keys bound to the right issuer? Is `kid` ever selected from a global issuer-agnostic key store?
4. **Algorithms:** does the verifier restrict algorithms and enforce the right profile, avoiding uncontrolled trust of `alg`/`jku`/`x5u` headers?
5. **Exact match:** is `iss` matched against configured values without normalizing hosts/paths/slashes?
6. **Token type:** does the API accept only access tokens meant for it, rejecting ID/refresh tokens and tokens from other environments?
7. **Audience and scope:** are `aud`, expiration, `nbf`, and business permissions checked after verifying issuer?
8. **Multi-issuer:** is there an explicit issuer allowlist, tenant isolation, and `(issuer, subject)` pair for identity?
9. **Opaque tokens:** is introspection authenticated, bound to a trusted issuer, and returning sufficient evidence for audience/token type?
10. **Revocation:** when an issuer/key is compromised, can distrust commands be pushed to all Resource Servers, including JWKS caches?
11. **Logging:** are issuer failures logged safely without exposing bearer tokens, refresh tokens, or secrets?
12. **Testing:** are there negative tests for wrong issuer, wrong key, wrong audience, wrong token type, and staging/production separation?

## 13. Self-check questions

**1. Is a JWT containing `iss=https://auth.example.org` already trustworthy?** Not yet. The issuer is self-declared by the token; the Resource Server must compare against trusted issuers, verify the signature with the right key source, and validate other conditions.

**2. Why must the Payments API reject an Orders API access token even if they share the same issuer?** Because audiences differ. Issuer verifies the issuing source; audience restricts where the token may be used.

**3. If two issuers share the same `kid` value, can either issuer's key be used?** No. `kid` is a lookup hint within a **trusted issuer's key set**, not a globally valid key identifier.

**4. Can the Resource Server read the issuer from a JWT and download JWKS from that URL?** Never establish trust dynamically from an unverified JWT. Only permit issuers from an allowlist and use the JWKS source bound to that issuer.

**5. Why combine `iss` with `sub` in multi-issuer systems?** Because the same `sub` can represent different subjects issued by different issuers; omitting `iss` can merge identities wrongly.

**6. Since opaque tokens have no readable `iss` claim, can issuing-source verification be skipped?** No. The introspection source and token binding to the Authorization Server must be configured and authentically verified.

**7. When a private signing key is compromised, is a token with a valid signature and matching `iss` still safe?** That cannot be assumed. An attacker can mint forged tokens; the system must revoke trust in the key/issuer and update all verifiers.

**8. Does passing issuer validation allow viewing all orders?** No. The API still must check audience, scope, expiry, token status, and permissions on the specific order or tenant.

**Remember:** **Issuer validation is verifying the token's root of trust, not merely reading a claim.** The Resource Server needs preconfigured issuers, keys or introspection sources bound to the right issuer, signature/status verification, and exact profile-compliant **iss** matching. Afterward, it must still check audience, expiration, token type, scope, and resource permissions. If an issuer or key is no longer trusted, every verifier must stop accepting tokens from the affected source, even if old signatures still verify.
