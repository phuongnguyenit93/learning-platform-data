# Checking typ and Preventing Token Type Confusion

## 1. Why Must JWT Types Be Distinguished?

JWT only describes a representation of claims protected by JOSE mechanisms. Many systems use the same JWT format for very different purposes: access tokens to call APIs, ID tokens for clients receiving authentication results, JWT assertions for client authentication or token exchange, internal service-to-service tokens, and other specialized profiles.

These tokens may be issued by the same issuer, use the same algorithm, and even be signed by the same key. Therefore, **a valid signature is not sufficient to prove a token is suitable for where it is being received**. If an API accepts a valid JWT that was issued for another purpose, the system falls into **cross-JWT confusion**.

A classic example is a resource server receiving an ID token meant for a login client application and interpreting it as an access token. The ID token may be validly signed by the identity provider, but its audience and semantics are directed at the client; it does not automatically grant permission to call APIs.

The goal of this lesson is to help design classification and verification rules so that:

- Each endpoint accepts only the explicitly defined token type.
- The **typ** header is used properly in its role as a content-type indicator.
- Each token type has its own verification rule set and cannot substitute for another.
- Issuer, audience, claims, keys, and context jointly bind the token to its exact purpose.

This material belongs to Security - JSON Web Token (JWT) and applies generally across all languages and platforms, independent of Java or Spring Security.

## 2. What Is typ and What Are Its Limitations?

In the JOSE header, the **typ** (type) parameter indicates the type of content represented by the JWT/JWS/JWE. It helps the recipient identify which profile the token belongs to and can reject an unsuitable type early.

For example:

~~~json
{
  "alg": "RS256",
  "kid": "issuer-signing-key-2026",
  "typ": "at+jwt"
}
~~~

In **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**, JWT-formatted access tokens use typ **at+jwt** (the profile also specifies the corresponding media type format). This value helps resource servers identify access tokens following the chosen OAuth profile.

However, typ has important limitations:

1. Prior to cryptographic verification, typ is merely sender-declared data. An attacker can craft a token with any desired typ.
2. typ does not prove issuer, audience, time validity, or access rights.
3. A generic value like JWT or application/jwt does not distinguish between multiple token purposes if the system uses multiple profiles.
4. Not every JWT is required to carry a specific typ. The profile or application contract dictates which typ is mandatory, optional, or disallowed.
5. Matching must follow the profile's rules; do not arbitrarily strip prefixes, alter case, or treat similar-looking values as equivalent.

With JWS Compact, the protected header is part of the signing input, so typ is signature-protected after verify succeeds. With JWE Compact, the protected header is protected by authenticated encryption. Even so, before cryptographic verification succeeds, the application must treat typ as untrusted.

**typ is a classification layer, not independent authentication proof.**

## 3. Common Token Types and Their Purposes

| Token type | Primary consumer | Purpose | Typical verification point |
| --- | --- | --- | --- |
| OAuth access token | Resource server/API | Present authorization to access resources | Receiving API |
| OpenID Connect ID token | OpenID Connect client | Convey user authentication result to client | Client that initiated login flow |
| Client assertion | Authorization server | Authenticate client per assertion profile | Authorization server |
| JWT bearer assertion | Authorization server or token exchange service | Present an assertion per specific contract | Endpoint accepting assertions |
| Internal service-to-service JWT | Registered receiving service | Pass identity or data per internal profile | Specific receiving service |
| JWT-formatted refresh token (if chosen by system) | Authorization server/token endpoint | Request a new access token per session policy | Token endpoint, not resource API |
| DPoP proof JWT | Resource server or authorization server | Prove key possession for a request per DPoP | DPoP verification point |

Not all refresh tokens are JWTs; many systems use opaque strings to manage sessions and revocation. The table only describes cases where a system intentionally designs the corresponding token type. A token must only be used at the ingestion point and for the purpose defined by its profile.

## 4. Distinguishing Access Tokens and ID Tokens

This is the most common confusion in systems combining OAuth 2.0 and OpenID Connect.

| Criterion | Access token | ID token |
| --- | --- | --- |
| Purpose | Authorize client to call resource server within granted scope | Convey user authentication info to OpenID Connect client |
| Audience | Resource server or authorized resource | Client whose audience is client_id per OIDC |
| Consumer | API/resource server | OIDC client that performed authentication flow |
| Common claims | iss, sub, aud, exp, iat, scope, or permission claims per profile | iss, sub, aud, exp, iat, nonce when requested, and other OIDC claims |
| Verification rules | Per OAuth access-token profile and resource server policy | Per OpenID Connect Core, including client, nonce, and auth flow constraints |
| Interchangeable? | No | No |

A valid ID token does not mean a resource server may accept it. An ID token is issued for the client to verify that the user logged in; an access token is issued to call resources. Even if both have valid signatures and the same issuer, they have different audiences and usage rules.

### 4.1. Example of Audience Confusion

Suppose:

- An OIDC client has identifier: **web-portal-123**.
- The invoices API has audience: **https://api.example.org/invoices**.
- The identity provider issues an ID token for web-portal-123.
- The identity provider also issues an access token for the invoices API.

The ID token carries audience web-portal-123. If the invoices API accepts only access tokens having the API's audience, the ID token must be rejected despite its valid signature.

Never solve this by accepting any audience belonging to the same identity provider or same domain. Each resource server must verify its own exact audience.

### 4.2. Do Not Use ID Tokens to Derive API Permissions

Claims inside an ID token describe an authentication event under OIDC; they are not inherently scopes or resource access rights. An API should not interpret claims like email, name, or groups in an ID token as permission to call endpoints.

If an API needs user information, it can receive a verified access token and use profile-permitted claims, or retrieve data via a specifically designed protocol. Never use an ID token as a bearer credential merely because it contains sub and a signature.

## 5. Explicit Typing and typ Values

RFC 8725 recommends using explicit typing where appropriate to reduce cross-JWT confusion. The idea is to make the token's purpose explicit in the JOSE header and enforce it in the validator.

### 5.1. Using Profile-Specific typ Values

If a profile mandates a typ, the issuer must emit that exact value and the recipient must check it strictly. For example:

~~~text
OAuth 2.0 JWT Access Token profile (RFC 9068):
    typ = at+jwt
~~~

For custom profiles, an organization may define media types or custom typ values following governed naming conventions. Avoid using a single generic typ for tokens with different purposes.

Do not invent a custom typ value and assume it is an inter-protocol standard. If custom values are used, both the issuer and all recipients must share a clear contract regarding meaning, matching rules, and change procedures.

### 5.2. typ Must Be Checked Alongside Policy

An endpoint accepting only RFC 9068 access tokens can require typ to be at+jwt, yet must still verify:

- Issuer matches the trusted issuer.
- Audience contains the resource server identifier.
- Signature is valid using the issuer's key.
- Algorithm is in the allowlist.
- Required claims and time bounds are valid.
- OAuth access-token profile conditions are met.

If typ is right but signature is wrong, the token is rejected. If signature is right but typ or audience is wrong, the token is also rejected.

### 5.3. Do Not Rely on Generic typ to Distinguish All Tokens

A value like application/jwt describes JWT content generally, but does not necessarily distinguish access tokens, ID tokens, assertions, or internal tokens. When multiple token types coexist, add mutually exclusive constraints such as distinct audiences, distinct issuers/policies, distinct required claims, or distinct signing keys.

## 6. Mutually Exclusive Validation Rules

RFC 8725 recommends that distinct JWT types have mutually exclusive validation rules when they might be confused. This ensures a token valid under profile A cannot accidentally pass the validator for profile B.

One design pattern is defining dedicated validators per type:

| Validator | Mandatory distinguishing conditions |
| --- | --- |
| Access token validator | Resource server audience, access-token typ/profile, issuer, and authorization claims per contract |
| ID token validator | OIDC client audience, nonce/azp validation, and flow-specific OIDC rules |
| Client assertion validator | Authorization server/token endpoint audience, issuer/subject/client binding, and assertion lifetime |
| Internal service token validator | Issuer, audience, token type, and claims specific to receiving service |
| DPoP proof validator | DPoP typ dpop+jwt, HTTP method/URI binding, time, jti, and public key proof |

Validators may share cryptographic libraries or helper functions, but **token acceptance rules must remain separated**. Never build a generic function like "if JWT signature is valid, accept on every endpoint."

### 6.1. Boundaries That Can Be Combined

To make profiles mutually exclusive, combine:

1. **Distinct typ:** each token type has a clearly specified type value.
2. **Distinct audience:** access tokens target APIs; ID tokens target clients; assertions target authorization servers.
3. **Distinct issuer and policy:** which issuer or profile is accepted at which endpoint.
4. **Distinct required claims:** each profile defines its own structure and claim rules.
5. **Distinct algorithms/keys:** where appropriate, separate signing keys across token types to reduce the chance of misusing a token in another validator.
6. **Distinct endpoints:** avoid sharing an ingestion endpoint across credential types with differing semantics unless necessary.

Not every system needs to separate all factors. However, sufficient boundaries must exist so that a token cannot pass another type's validator simply by sharing an issuer and signature.

### 6.2. Why Checking Only the Signature Is Insufficient

Suppose the same issuer signs both ID tokens and access tokens with a single RSA key. An attacker obtains a valid ID token and sends it to an API. If the API checks only the signature and reads sub, the token will be accepted even though it was not issued for the API.

A proper validator checks both audience and token profile. For RFC 9068 access tokens, typ at+jwt and profile conditions help distinguish clearly. For ID tokens, clients must apply full OIDC rules rather than merely verifying the signature.

## 7. Other JWT Types Requiring Dedicated Validators

### 7.1. Client Assertion

In certain OAuth profiles, a client uses a JWT assertion to authenticate to the authorization server. The assertion may have iss and sub bound to the client, aud directed to the authorization server/token endpoint, and a short lifetime.

A resource server must not accept a client assertion as an access token. The two token types have different purposes and audiences. The assertion validator must enforce proper client binding, audience, and anti-replay rules per profile.

### 7.2. JWT Bearer Assertion

JWT bearer assertions are used in certain token exchange flows. They are sent to a token endpoint under a dedicated contract; they do not automatically become bearer tokens for calling APIs.

The validator must know who issued the assertion, which endpoint it targets, how long it is valid, and whether it is single-use. If the assertion includes jti and an anti-replay policy, the system must record usage state for an appropriate window.

### 7.3. Internal Service-to-Service Tokens

An organization may define internal JWTs for service-to-service communication. Never share the same typ/audience/claims with public access tokens if the two have different privileges or trust boundaries.

For example, a token intended for the reporting service should carry only the audience and scopes understood by the reporting service. Another service must not accept that token simply because it also trusts the internal issuer.

### 7.4. DPoP Proof JWT

DPoP uses a dedicated proof JWT with typ dpop+jwt per profile. The proof is bound to the HTTP method, target URI, time, jti, and the client's public key. It is not an access token and cannot substitute for an access token.

When an endpoint requires DPoP, use a dedicated validator for the proof and check the binding between proof and access token per RFC 9449. Never accept an arbitrary signed JWT as a DPoP proof.

## 8. cty and Nested JWTs: Distinguishing Outer and Inner Layers

The **cty** (content type) parameter in a JOSE header can indicate the inner content type—for instance, a JWT nested inside a JWE or JWS. It differs from typ:

| Field | Role |
| --- | --- |
| typ | Describes the token/content type represented by the current layer |
| cty | Describes the type of content inside the payload of the current layer |

For example, a signed-then-encrypted JWT can have an outer JWE and an inner JWS. The recipient must decrypt the outer layer per JWE policy, then verify the inner JWS per the corresponding issuer policy. Never let cty trigger an arbitrary parser or validator.

Each layer requires predefined serialization type, algorithms, key sources, token profile, and depth limits. If the inner layer is an access token, its audience/resource server must still be checked; successful decryption of the outer layer does not automatically make the inner layer trustworthy.

## 9. Token Classification and Verification Workflow

The following flow illustrates selecting a validator from the endpoint, then verifying the exact profile:

~~~mermaid
flowchart TD
    A["Receive request and untrusted token"] --> B["Identify endpoint/resource from trusted config"]
    B --> C["Select token profile accepted by endpoint"]
    C --> D["Parse header within limits"]
    D --> E{"typ matches profile?"}
    E -- "No" --> X["Reject"]
    E -- "Yes" --> F["Select issuer policy, algorithms, and key source"]
    F --> G["Verify JWS or authenticated decrypt JWE"]
    G --> H{"Cryptographic proof valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Run profile-specific validator"]
    I --> J{"iss, aud, time, claims, and binding valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Build verified token context"]
    K --> L["Check permissions on action/resource"]
~~~

The order can vary slightly by JOSE profile, but policy must be selected from endpoint/trusted context. typ can be preliminarily checked for early rejection; only after cryptographic verification may it be regarded as a protected header value.

## 10. Pseudocode for Access Token and ID Token Validators

The pseudocode below shows two separate validators. Cryptographic functions must use appropriate JOSE/OIDC libraries:

~~~text
function validateAccessToken(rawToken, resourceServerPolicy):
    parsed = strictParseJwtWithinLimits(rawToken)
    header = parsed.protectedHeader

    require header.typ == resourceServerPolicy.requiredAccessTokenType
    require header.alg in resourceServerPolicy.allowedAlgorithms
    key = resolveTrustedIssuerKey(resourceServerPolicy.issuer, header.kid)
    require verifyJws(rawToken, key, resourceServerPolicy.allowedAlgorithms)

    claims = verifiedClaims(rawToken)
    require claims.iss exactly equals resourceServerPolicy.issuer
    require claims.aud contains resourceServerPolicy.resourceAudience
    require validateAccessTokenProfileClaims(claims, resourceServerPolicy)
    return ValidatedAccessToken(claims)

function validateIdToken(rawToken, oidcClientContext):
    parsed = strictParseJwtWithinLimits(rawToken)
    header = parsed.protectedHeader

    require header.alg in oidcClientContext.allowedIdTokenAlgorithms
    key = resolveTrustedProviderKey(oidcClientContext.issuer, header.kid)
    require verifyJws(rawToken, key, oidcClientContext.allowedIdTokenAlgorithms)

    claims = verifiedClaims(rawToken)
    require claims.iss exactly equals oidcClientContext.issuer
    require claims.aud contains oidcClientContext.clientId
    require validateOidcNonceAndAzpRules(claims, oidcClientContext)
    require validateIdTokenTimeAndFlowRules(claims, oidcClientContext)
    return ValidatedIdToken(claims)
~~~

The pseudocode only illustrates boundaries. An ID token validator must implement all OpenID Connect Core rules suited to the flow, including nonce, azp where applicable, time, and other constraints. Do not treat this simplified snippet as a complete OIDC implementation.

## 11. Common Design Mistakes

| Mistake | Why it is dangerous | Mitigation |
| --- | --- | --- |
| Accepting any JWT with a valid signature | Tokens from another profile can be misused | Dedicated validator per token profile |
| Checking only typ | An attacker can declare any desired typ | Verify signature, issuer, audience, and claims |
| Accepting a generic typ for multiple token types | Fails to distinguish access tokens, ID tokens, and assertions | Explicit typing or other validation boundaries |
| Resource server accepting ID tokens | Token is meant for the client, not the API | Check audience and access-token profile |
| Using one validator for access tokens and client assertions | Confuses purpose and audience | Separate validators and endpoints |
| Checking only issuer, ignoring audience | Tokens meant for another API can be accepted | Dedicated audience per resource server |
| Sharing keys without separating rules | Valid signature can mask wrong token purpose | Mutually exclusive validation rules |
| Trusting cty to process arbitrary content | Can trigger unintended parsers/validators | Configured nested profiles and layer limits |
| Relying on non-standard token_use as universal rule | Different issuers may interpret it differently | Use custom claims only when clearly defined by profile |

## 12. Test Matrix Against Token Type Confusion

Suppose a system has an invoices API, an OIDC client, and a token endpoint. The following matrix confirms a token of one profile is not accepted by another:

| Input token | Invoices API | OIDC client callback | Token endpoint assertion |
| --- | --- | --- | --- |
| Access token with right API audience and typ/profile | May accept after all checks | Reject as ID token | Reject as assertion |
| ID token with right client audience and valid nonce | Reject | May accept after full OIDC validation | Reject |
| Client assertion with right token endpoint audience | Reject | Reject | May accept after assertion validation |
| Access token with valid signature but wrong audience | Reject | Reject | Reject |
| Token with right typ but invalid signature | Reject | Reject | Reject |
| Generic JWT with typ application/jwt lacking distinguishing profile | Reject if endpoint requires explicit profile | Reject if missing OIDC conditions | Reject if non-compliant with assertion profile |
| Token signed by an issuer disallowed by policy | Reject | Reject | Reject |

Also test cases where an issuer shares one key across multiple token types. This proves validators truly enforce audience/profile/claims rather than relying solely on the signature.

## 13. Operational Observability

Useful metrics:

- Tokens rejected due to incompatible typ.
- Audience mismatches per endpoint.
- Tokens with valid signature but wrong profile.
- Cases where ID tokens are sent to resource servers.
- Assertions or DPoP proofs sent to the wrong endpoint.
- Issuer, nonce, azp, time, or missing required claim errors.

Logs should record error codes and policy IDs, never full JWTs or sensitive claims. For investigations, log expected profile type and standardized error category, while avoiding trusting unverified typ/iss values as fact.

## 14. Deployment Checklist

1. [ ] Clearly define each JWT type and which endpoints may accept it.
2. [ ] Use profile-specific typ when specified by the profile; never treat typ as independent proof.
3. [ ] Maintain separate validators for access tokens, ID tokens, assertions, internal tokens, and DPoP proofs if supported.
4. [ ] Validators enforce mutually exclusive rules, especially on audience, issuer, claims, and token type.
5. [ ] Resource servers verify the exact audience of that specific resource.
6. [ ] ID tokens are verified against OIDC client context, including nonce/azp where applicable.
7. [ ] Client assertions and JWT bearer assertions are accepted only at their designated endpoints/profiles.
8. [ ] typ/cty are handled by policy; nested JWTs have limits and dedicated per-layer validators.
9. [ ] Custom claims like token_use are not used as global standards unless defined by profile.
10. [ ] Negative tests prove a token of profile A cannot pass the validator of profile B.
11. [ ] Claims are used only after cryptographic proof and all validation rules succeed.
12. [ ] Authorization is still enforced separately per resource and action.

## 15. Reference Standards

- **RFC 8725 — JSON Web Token Best Current Practices:** explicit typing, mutually exclusive validation rules, and preventing cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile, including typ at+jwt and resource server verification conditions.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and related JOSE headers/claims.
- **RFC 7515 — JSON Web Signature (JWS):** protected header and signatures.
- **OpenID Connect Core 1.0:** ID token, audience, nonce, azp, and authentication-flow validation rules.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT bearer assertions and client authentication.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof JWT and request binding.

**Core principle:** A JWT can be cryptographically valid yet wrong in purpose. Select the validator from trusted context, and use typ/profile, issuer, audience, and claims to enforce mutually exclusive rules. Accept a token only after it passes the exact validator designed for its token type.
