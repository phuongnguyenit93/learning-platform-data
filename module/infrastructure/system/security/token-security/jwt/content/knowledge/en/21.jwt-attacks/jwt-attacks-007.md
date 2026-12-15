# Confusing Issuer, Audience, or Token Type Across Flows

## 1. Why Is Confusing Issuer, Audience, and Token Type Dangerous?

A JSON Web Token (JWT) can carry a completely valid signature and still be unsuitable for the API or flow receiving it. A signature proves only that the token was created by the holder of the corresponding signing key and that its contents have not been altered. By itself, it does not prove:

- The token was issued by the exact issuer trusted by the API.
- The token is intended for the exact resource server receiving the request.
- The token belongs to the right type and intended purpose.
- The token was issued within the proper authorization flow.
- The claims in the token carry the right semantics for the decision the API is making.

A common flaw is using one generic JWT validator across multiple token types or multiple issuers, checking only the signature and expiration. An attacker can exploit differences across flows by taking a token valid in Context A and submitting it in Context B.

Example:

~~~text
OpenID Provider issues an ID Token to a Web Client.
OAuth Authorization Server issues an Access Token for a Billing API.
A service receives JWTs without distinguishing the two token types.

Attacker sends the ID Token to the Billing API.
Billing API checks only the signature and exp.
Billing API accepts the ID Token as an Access Token.
~~~

This is **cross-JWT confusion** or token-type confusion. Likewise, a token meant for API A can be sent to API B if B fails to validate audience; a token from an untrusted issuer can be accepted if the API uses the wrong key set or matches issuers loosely.

Core principle:

> **JWT verification must be bound to a specific issuer, audience, and token profile. A valid signature does not make a token valid across all flows.**

This lesson falls under general security for JSON Web Token (JWT), OAuth 2.0, and OpenID Connect (OIDC). The principles apply to clients, API Gateways, Authorization Servers, and resource servers, independent of programming language or framework.

## 2. Distinguishing Issuer, Audience, and Token Type

These three concepts answer three different questions.

| Component | Question | Example |
| --- | --- | --- |
| **Issuer (`iss`)** | Who issued the token and vouches for its claims? | `https://identity.example.test` |
| **Audience (`aud`)** | Which recipient/resource server is the token intended for? | `https://api.example.test/billing` |
| **Token type/profile** | What kind of token is this, and under which rules must it be verified? | JWT access token per RFC 9068, OIDC ID Token, DPoP proof. |

Other claims/headers also have distinct roles:

- **`sub`:** subject represented by the token; subjects are typically unique only within the issuer's namespace.
- **`client_id`:** OAuth client bound to the token per profile.
- **`azp`:** authorized party in an OIDC ID Token; does not replace audience.
- **`scope`:** granted permissions or action scopes per contract; does not replace audience.
- **`typ`:** JOSE header parameter indicating the JWT content type per profile.
- **`exp`, `nbf`, `iat`:** timestamps governing validity and issuance time.

Never substitute one field for another. For example, `scope` `invoice:read` does not prove a token is meant for the Billing API; the right issuer does not prove a token was issued for the right client or resource server.

## 3. Issuer Confusion: Accepting Tokens from the Wrong Issuer

Issuer confusion occurs when a resource server fails to bind tokens to the proper issuer or retrieves the wrong issuer's key.

### 3.1. Same Subject Does Not Mean Same Identity

Two Identity Providers may independently issue:

~~~json
{
  "iss": "https://idp-a.example.test",
  "sub": "user-100"
}
~~~

and:

~~~json
{
  "iss": "https://idp-b.example.test",
  "sub": "user-100"
}
~~~

These two tokens represent two subjects in two distinct identity namespaces. Never use `sub` alone to map internal accounts. The identity key typically must be the `(iss, sub)` pair, or an authoritatively managed mapping.

If an API ignores `iss`, a token from Issuer B can be mistaken for `user-100` belonging to Issuer A.

### 3.2. Accepting Any Issuer Simply Because the Signature Validates

A system may trust multiple issuers, yet it must maintain a registry/configuration explicitly defining those issuers. If a verifier accepts tokens from any issuer whose public key it can locate, an attacker can stand up their own issuer, sign tokens with arbitrary subjects or roles, and send them to the API.

Never treat a valid signature under an arbitrary public key in the system as sufficient. The key must be bound to the expected issuer per trust configuration.

### 3.3. Matching Issuer via Prefix or Domain Suffix

Suppose an API expects:

~~~text
https://identity.example.test
~~~

The following values are not the same issuer:

~~~text
https://identity.example.test.attacker.example
https://identity.example.test/other-tenant
https://attacker.example/identity.example.test
~~~

Matching via contains, prefix, hostname suffix, or root domain can allow spoofed issuers to pass.

The verifier must match the issuer identifier strictly according to the contract and applicable specification. Never arbitrarily strip paths, swap hostname aliases, or drop slashes in ways that merge two distinct issuers into one.

### 3.4. Taking the Issuer from an Unverified Token

A JWT payload can be decoded before signature verification. Consequently, the `iss` claim at that stage is untrusted data.

If a server uses an unverified `iss` to automatically:

- Fetch Discovery metadata.
- Download JWKS from an attacker-controlled URL.
- Add a new issuer to the trust registry.
- Pick a tenant or account without checking mappings.

then an attacker can trigger SSRF or inject their own keys into the verification path.

If dynamic issuer selection is needed, use the unverified `iss` value strictly as an exact lookup key into a managed allowlist registry. Never turn it into an unrestricted outbound URL. Metadata and JWKS must be fetched via the trust bootstrap of a registered issuer.

### 3.5. Key Lookup Must Be Bound to Issuer

Two issuers may both use `kid = key-01`. Never look up `kid` in a global key set and use the first matching key.

Keys must be selected within context:

~~~text
trusted issuer
    + issuer-specific JWKS
    + kid
    + allowed algorithm and key type
    + token profile
~~~

Even if a signature validates with Issuer A's key, the `iss` claim must still match Issuer A exactly. Never let a valid signature bypass issuer validation.

## 4. Audience Confusion: Using a Token at the Wrong Resource Server

Audience confusion occurs when a token issued for one recipient is accepted at a different recipient.

Example access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "scope": "invoice:read",
  "exp": 1900003600
}
~~~

This token is intended for the Billing API. If a Documents API accepts the token while checking only signature, issuer, and `exp` and skipping `aud`, it may accept a token not meant for it.

### 4.1. Audience Is Recipient, Not Scope

~~~text
aud = which API is permitted to accept the token?
scope = which actions is the client/subject authorized to request?
~~~

A token carrying scope `document:read` whose audience is solely the Billing API cannot automatically be used at the Documents API. Conversely, the right audience does not grant `document:read` if the token lacks the corresponding scope or policy permission.

### 4.2. Never Match Audience by Prefix

If an API expects:

~~~text
https://api.example.test/billing
~~~

never accept audiences merely because they share a hostname or begin with that string:

~~~text
https://api.example.test/billing-admin
https://api.example.test
https://api.example.test/billing/other
~~~

The verifier must enforce exact audience matching per profile and configuration. Never use substring, prefix, or root-domain matching.

### 4.3. `aud` May Be a String or an Array

Per JWT, `aud` may be a `StringOrURI` or an array of such values. Therefore, verifiers must handle both formats properly per profile.

Example:

~~~json
{
  "aud": [
    "https://api.example.test/billing",
    "https://api.example.test/reports"
  ]
}
~~~

A resource server may accept a token only if its own identifier appears in `aud` according to profile rules. When a token carries multiple audiences, every recipient must be intentionally authorized; avoid issuing broad audiences merely to skip token exchange.

Some profiles or systems require a single audience. In that case, the verifier must enforce the stricter profile rule rather than assuming every audience array is permitted.

### 4.4. Tokens for a Gateway Are Not Automatically for Backends

Suppose a client receives a token whose audience is the API Gateway. The Gateway forwards the raw token to the Billing API. The Billing API should not accept the token if the audience is not intended for the Billing API. A Gateway is a distinct recipient from the backend.

Solutions:

- Mint tokens with the proper audience for the backend by design.
- Use OAuth Token Exchange to obtain a fresh token intended for downstream.
- Have the Gateway verify the token and pass an internal assertion under an explicit trust contract, with the backend accepting it only from the authenticated Gateway.

Never skip audience validation merely because a request traversed an internal proxy.

### 4.5. ID Tokens and Access Tokens Have Different Audiences

In OIDC:

- An ID Token's audience is the OIDC client, typically the `client_id` of the application performing login.
- An Access Token's audience is the resource server or target resource.

An ID Token carrying `aud` equal to `client_id` does not mean it is meant for a business API. APIs must never accept ID Tokens merely because the issuer and signature are valid.

## 5. Token-Type Confusion and Cross-JWT Confusion

Token-type confusion occurs when a JWT issued for one purpose is used as another token type. RFC 8725 identifies this as a cross-JWT confusion risk and recommends explicit typing alongside mutually exclusive validation rules.

### 5.1. ID Token Used as an Access Token

An ID Token is issued by an OpenID Provider to a client to convey user authentication results. It is not an access token for a resource server.

Example:

~~~text
ID Token:
    iss = OpenID Provider
    aud = web-client-123
    sub = user-514

API:
    expected audience = billing-api
~~~

If the Billing API checks only signature and `exp`, it could accept the ID Token and treat `user-514` as authorized to call the API. This is a critical bug because the API mistakes login proof meant for a client for a resource access credential.

Mitigations:

- The API accepts only access tokens matching its configured profile.
- Validate audience matches the current resource server.
- Maintain separate validation rules for ID Tokens and access tokens.
- If using RFC 9068 JWT access tokens, enforce the appropriate `typ`, such as `at+jwt`.
- Never send ID Tokens as Bearer credentials to APIs.

### 5.2. Access Token Used as an ID Token

The reverse is also dangerous. An OIDC client must never treat any validly signed JWT from the same issuer as an ID Token.

ID Tokens carry specific requirements such as client-targeted audience, authentication time, and `nonce` if sent in the authentication request. An access token may share the same subject and issuer without carrying OIDC login attestation semantics.

Clients must verify ID Tokens per OIDC Core, including issuer, audience, signature, timestamps, and `nonce` where applicable. Never reuse a generic access-token validator to verify ID Tokens.

### 5.3. Refresh Token Used as an Access Token

Refresh tokens may be sent only to the Authorization Server / token endpoint to obtain fresh tokens. They are not credentials for calling resource APIs.

If a refresh token is a JWT and a resource server checks only signature, issuer, and `exp`, it could inadvertently accept a refresh token. Even with opaque tokens, APIs can fall into this bug if they treat any credential string as an access token without checking profile.

Mitigations:

- Resource servers accept only access tokens matching the proper profile.
- The token endpoint accepts refresh tokens strictly within refresh grants under client/grant binding.
- Enforce distinct audiences and token types.
- Never share a generic validator across all token kinds.

### 5.4. Client Assertion Used as an Access Token

An OAuth client assertion is a JWT sent by a client to the Authorization Server to authenticate the client or satisfy a specific protocol flow. It is not an access token for resource servers.

A client assertion may carry `client_id` as issuer/subject and the token endpoint as audience. If an API accepts it as an access token because its signature validates, the API confuses client authentication credentials with resource access rights.

Client assertion validators must check token-endpoint audience, issuer/subject/client bindings, short lifetime, and replay requirements per profile. Resource servers must reject this token type.

### 5.5. DPoP Proof Used as an Access Token

A DPoP proof is a short-lived JWT proving possession of a private key for a request. It carries `typ` `dpop+jwt` and claims such as `htm`, `htu`, `iat`, `jti`, plus `ath` when paired with an access token.

A proof grants neither authorization nor API scopes. Resource servers must never accept a DPoP proof as an access token. When using DPoP-bound access tokens, the server must verify both the access token and the proof, plus match key bindings.

### 5.6. Logout Tokens or Business JWTs Misused

An OIDC Back-Channel Logout Token has its own profile and claims, such as `events`, `sid` or `sub`, alongside issuer, audience, timestamp, and `jti` requirements. It is sent to the logout endpoint to signal logout, not to invoke business APIs.

Similarly, JWTs for password resets, email verification, invitations, request objects, or client authentication do not become access tokens. Each purpose requires a dedicated validator and endpoint.

## 6. Explicit Typing: Using `typ` to Distinguish JWTs

RFC 8725 recommends explicit typing to reduce the risk of mistaking one JWT for another. The JOSE header parameter `typ` can indicate the media type or JWT kind.

Example:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "access-signing-key-01"
}
~~~

For JWT access tokens under RFC 9068, `typ` is set to `at+jwt`. DPoP proofs under RFC 9449 use `typ` `dpop+jwt`.

### 6.1. How Does `typ` Help?

Verifiers can immediately reject JWTs lacking the content type expected by the endpoint. This clarifies the contract between issuer and recipient.

Example:

~~~text
Billing API:
    expected token profile = OAuth JWT Access Token
    expected typ = at+jwt

DPoP verifier:
    expected proof typ = dpop+jwt
~~~

### 6.2. `typ` Does Not Replace Validation Rules

The JOSE header is unverified before the signature validates. Hence `typ` is initially untrusted data. After verifying the signature against a trusted issuer/key, the verifier must still confirm `typ` matches the profile.

Never accept a token simply because its header self-declares `typ = at+jwt`. An attacker can write that header themselves.

### 6.3. Not All JWT Profiles Share the Same `typ`

OIDC ID Tokens must not be assumed to share the same `typ` as JWT access tokens. Some profiles have distinct `typ` rules; legacy or custom JWTs may omit `typ`. Follow each profile's specification and design mutually exclusive validation rules.

Never invent a blanket rule like "every JWT must have `typ = JWT`" and treat it as sufficient to separate access tokens, ID Tokens, and business tokens.

### 6.4. Distinguishing `typ` and `cty`

- `typ` describes the JWT content type in the JOSE header.
- `cty` describes the content type of the protected inner payload, typically relevant to nested JWT/JWEs.

Never substitute `cty` for `typ` to separate access tokens from ID Tokens.

## 7. Mutually Exclusive Validation Rules

RFC 8725 recommends giving each JWT kind its own validation rule set so that a token valid in one profile cannot pass another profile's validator.

This is the principle of **mutually exclusive validation rules**.

Example validators:

| Token type | Issuer | Audience | Header/type | Specific claims or checks |
| --- | --- | --- | --- | --- |
| OIDC ID Token | OpenID Provider | OIDC `client_id` | Per OIDC/JWT profile; never treated as `at+jwt` | `nonce` when applicable, `auth_time` if required, `azp` when needed. |
| JWT Access Token | Authorization Server | Resource server | `at+jwt` per RFC 9068 | `sub`, `client_id`, `iat`, `jti`, `exp`, and `scope`/claims per profile. |
| DPoP Proof | Client creates proof | Does not use access-token `aud` as ID | `dpop+jwt` | `htm`, `htu`, `iat`, `jti`, `jwk`, `ath`/`nonce` by context. |
| Client Assertion | Client or client issuer | Token endpoint/AS per profile | Matching assertion profile | Client binding, short lifetime, `jti`/replay policy. |
| Logout Token | OpenID Provider | Relying Party/client | Logout Token profile | `events`, `sid` or `sub`, `jti`, `nonce` rule differing from ID Token. |

These columns are high-level summaries. Every profile defines detailed requirements; implement against the exact specifications rather than treating this table as a substitute for the standards.

### 7.1. Dedicated Purpose-Specific Validators

API design should make purpose explicit:

~~~text
validateOidcIdToken(...)
validateJwtAccessTokenForBilling(...)
validateDpopProof(...)
validateOAuthClientAssertion(...)
validateOidcLogoutToken(...)
~~~

These are conceptual names, not a specific library's API. The objective is having no `validateAnyJwt()` helper returning a principal for every endpoint.

### 7.2. Rules Must Differ Enough to Be Mutually Exclusive

Depending on the profile, differences may include:

- Distinct issuers or trust domains.
- Distinct audiences.
- Distinct `typ` values.
- Distinct required claims.
- Distinct token lifetimes.
- Distinct `nonce` or `jti` verification rules.
- Dedicated key sets or signing profiles.
- Distinct subject/client binding rules.

Merely naming functions differently while reusing the same loose checks does not produce mutually exclusive validation.

### 7.3. Dedicated Signing Keys as Defense-in-Depth

Issuers can use separate key pairs for ID Tokens, access tokens, and business tokens. This lowers the chance that a token signed with one key gets confused across profiles.

Still, separate keys do not replace validating issuer, audience, `typ`, and claims. If a verifier accepts the wrong profile, the logic flaw remains.

## 8. OIDC ID Token vs. OAuth JWT Access Token: How Do They Differ?

Both tokens can be JWTs, signed by the same system, and both contain `iss`/`sub`/`exp`. Yet they serve different purposes.

### 8.1. ID Token

An ID Token conveys user authentication information to an OIDC client. Example payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "web-client-123",
  "exp": 1900003600,
  "iat": 1900000000,
  "nonce": "client-request-nonce"
}
~~~

The client must verify the token per OIDC Core. Audience must include the client's own `client_id`. If `nonce` was sent in the authentication request, the client must verify the matching `nonce`. Additional rules like `azp` and `auth_time` apply per OIDC flow.

### 8.2. JWT Access Token

A JWT access token under RFC 9068 targets a resource server:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "client_id": "web-client-123",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "access-token-id-901",
  "scope": "invoice:read"
}
~~~

Under RFC 9068, the token header carries `typ` `at+jwt`. The resource server validates issuer, audience, signature, expiration, token profile, and authorization.

### 8.3. Never Use `nonce` as `scope`

OIDC `nonce` binds an authentication request to an ID Token and detects certain replay/substitution patterns in OIDC flows. It is not a permission and does not replace access token `scope`.

### 8.4. `azp` Does Not Replace `aud`

`azp` identifies the authorized party in an OIDC ID Token. When multiple audiences exist, clients apply `azp` rules per OIDC Core. Never use `azp` as a substitute for audience verification, and never assume every access token carries `azp`.

## 9. OAuth Authorization Server Mix-Up

In some clients, users can log in through multiple Authorization Servers. If the client fails to bind an authorization response to the issuer that initiated the request, an attacker can exploit the confusion to make the client send an authorization code to the wrong token endpoint.

This is the **authorization server mix-up attack** family. It concerns how the client distinguishes issuers during an authorization flow, not merely how an API checks `iss` inside an access token.

### 9.1. High-Level Scenario

~~~text
Client supports Authorization Servers A and B.
Client starts a flow with A.
Attacker creates conditions causing a response from B to arrive in the transaction the client thinks is A.
Client sends the code to the mismatched token endpoint.
Codes or tokens may leak or switch contexts depending on architecture.
~~~

### 9.2. Bind Responses to the Right Issuer

RFC 9207 defines Authorization Server Issuer Identification in Authorization Responses, using the `iss` parameter so the client can identify which Authorization Server generated the response.

Clients must:

- Store the chosen issuer when initiating the transaction.
- Verify the `iss` parameter in the response when supported by the Authorization Server.
- Reject responses whose issuer mismatches the transaction.
- Send the authorization code solely to the token endpoint of that exact issuer.
- Protect the transaction with `state` and PKCE per flow.

Some architectures also assign dedicated redirect URIs per issuer to strengthen separation. Apply current OAuth Security BCP guidance and the active profile.

### 9.3. `state` and PKCE Do Not Remove the Need to Identify the Issuer

`state` binds the response to a client transaction and protects against CSRF per flow design. PKCE binds authorization code redemption to the `code_verifier`. Both are essential, yet neither removes the need for issuer identification in multi-issuer flows.

The client must establish unambiguously which Authorization Server produced the response before exchanging the code.

## 10. Token Substitution Across Environments and Tenants

Issuer/audience confusion does not occur only across products. It also happens across development, staging, production, or tenants.

Example:

~~~text
Development issuer:
https://id.dev.example.test

Production issuer:
https://id.example.test

Production API:
https://api.example.test/payments
~~~

Never let a production API trust a development issuer merely because they belong to the same organization or share a signing key. Test tokens may be minted with weaker attributes and privileges, or test keys may be widely known.

Likewise, a token from Tenant A cannot automatically be used in Tenant B. Tenant claims must be reconciled against actual membership and resources. Never trust only a tenant ID sent by the client in the URL.

## 11. Design Causes of Token Confusion

### 11.1. One Validator Shared Across All JWTs

A generic helper checking only:

~~~text
signature valid
AND exp not passed
~~~

cannot tell what type of token it is, who issued it, or whom it is for.

### 11.2. Shared Signing Keys Across Token Types Without Profile Validation

An issuer may sign ID Tokens, access tokens, and business tokens using the same key set. This is not automatically wrong, yet it increases the necessity of strictly checking audience, `typ`, and separate claims.

### 11.3. Overly Broad Audiences

If a token is issued for many APIs without clear justification, a token leaked in one place can be abused in another. Using narrow audiences or downstream token exchange limits blast radius.

### 11.4. Skipping Claims Because the Signature Seems Enough

Signatures do not enforce semantics. A validly signed ID Token is still not an access token. A validly signed Billing API access token is still not a Documents API token.

### 11.5. Failing to Bind Transactions to Issuers

Multi-issuer clients that fail to record the chosen issuer or fail to verify response issuers risk sending codes/tokens to the wrong endpoint.

## 12. JWT Verification Pipeline Against Issuer/Audience/Type Confusion

A clean pipeline establishes the expected profile before accepting any token.

~~~mermaid
flowchart TD
    A["Request arrives at endpoint"] --> B["Endpoint determines expected token profile"]
    B --> C["Select issuer from trust registry/config"]
    C --> D["Retrieve key set bound to issuer"]
    D --> E["Parse JOSE header as untrusted data"]
    E --> F["Check alg/kid/type against allowlist"]
    F --> G["Verify signature"]
    G --> H["Match iss exactly"]
    H --> I["Match aud against recipient"]
    I --> J["Verify typ and profile-specific claims"]
    J --> K["Verify timestamps and required state"]
    K --> L["Authorize: scope, tenant, resource, action"]
    L --> M["Allow or reject"]
~~~

### 12.1. Determine Token Type by Endpoint

Endpoints must know what token type they expect. For example:

- Resource APIs accept OAuth access tokens.
- OIDC callbacks process ID Tokens.
- Token endpoints process refresh tokens or client assertions per grant.
- DPoP verifiers process proof JWTs alongside access tokens.
- Logout endpoints process logout tokens.

Never let the request choose its validator via an unverified claim and apply that validator without endpoint binding.

### 12.2. Select Issuer and Key Set

The issuer must reside in the trust registry. The key set must be bound to that issuer. Never fetch keys from token-supplied `jku`/`x5u` or arbitrary URLs without an approved trust profile.

### 12.3. Verify Signature and Algorithm

Accept only algorithms in the issuer/profile allowlist. Never let the `alg` header dictate policy. Key type, `use`, `key_ops`, and key size must be compatible.

### 12.4. Check `iss` and `aud`

Match issuer against the expected identifier. Match audience against the current recipient per profile. Never skip these two steps simply because the signature validated.

### 12.5. Check `typ` and Profile-Specific Claims

For RFC 9068 access tokens, check `typ` `at+jwt` and required claims. For DPoP proofs, check `typ` `dpop+jwt` and proof claims. For ID Tokens, enforce OIDC Core. For other JWTs, apply their matching profile.

### 12.6. Authorization After Authentication

A valid token still needs scope, tenant, ownership, relationship, action, and resource-state checks. Issuer/audience/type validation establishes only whether the token may be used in the current flow; it does not replace object-level authorization.

## 13. Pseudocode: Dedicated Access Token Validator

~~~text
function validateBillingAccessToken(compactJwt):
    expectedIssuer = trustedIssuerRegistry.exactLookupFor("billing-api")
    if expectedIssuer is null:
        return REJECT

    header = parseUntrustedJoseHeader(compactJwt)
    if header.alg not in billingAccessTokenAlgorithms:
        return REJECT
    if header.typ != "at+jwt":
        return REJECT

    key = findKey(
        issuer = expectedIssuer,
        kid = header.kid,
        purpose = "signature-verification"
    )
    if key is null:
        return REJECT

    if not verifyJwtSignature(compactJwt, key, header.alg):
        return REJECT

    claims = parseVerifiedClaims(compactJwt)
    if claims.iss != expectedIssuer:
        return REJECT
    if not exactAudienceMatch(
        claims.aud,
        "https://api.example.test/billing"
    ):
        return REJECT
    if claims.exp <= now:
        return REJECT
    if claims.nbf exists and claims.nbf > now + allowedClockSkew:
        return REJECT
    if not hasRequiredAccessTokenClaims(claims):
        return REJECT

    return VERIFIED_ACCESS_TOKEN(claims)
~~~

This is illustrative pseudocode. In practice, the unverified JOSE header may be used only to pick candidates within a fixed policy; signatures must be verified before trusting any claim. The RFC 9068 profile also specifies detailed issuer, audience, claim, and algorithm requirements that must be fully implemented.

## 14. Pseudocode: OIDC ID Token Verification

~~~text
function validateOidcIdToken(compactJwt, authTransaction):
    expectedIssuer = authTransaction.expectedIssuer
    expectedClientId = authTransaction.clientId

    key = findTrustedOidcSigningKey(
        issuer = expectedIssuer,
        untrustedHeader = parseUntrustedJoseHeader(compactJwt)
    )
    if key is null:
        return REJECT

    if not verifyOidcIdTokenSignature(compactJwt, key):
        return REJECT

    claims = parseVerifiedClaims(compactJwt)
    if claims.iss != expectedIssuer:
        return REJECT
    if expectedClientId not in normalizeAudience(claims.aud):
        return REJECT
    if claims.exp <= now or claims.iat > now + allowedClockSkew:
        return REJECT
    if authTransaction.sentNonce and claims.nonce != authTransaction.nonce:
        return REJECT
    if claims.azp exists and claims.azp != expectedClientId:
        return REJECT

    return VERIFIED_ID_TOKEN(claims)
~~~

This is an abridged example, not full OIDC Core validation. Depending on the flow, the client must also check `auth_time`, `max_age`, `at_hash`, `c_hash`, algorithms, multi-valued audiences, and other profile requirements.

## 15. Attack and Defense Scenarios Table

| Scenario | Verification flaw | Primary defense |
| --- | --- | --- |
| Token from an attacker issuer | Skipping `iss` or trusting any issuer. | Trust registry and exact issuer match. |
| Identical `sub` from two issuers | Using `sub` as a global ID. | Principal keyed by `(iss, sub)` or authoritative mapping. |
| Token for API A sent to API B | Skipping `aud`. | Per-resource-server audience check. |
| ID Token sent to resource API | Using a generic JWT validator. | Dedicated access-token profile and audience. |
| Access Token sent to OIDC callback | Skipping ID Token validation. | Dedicated OIDC Core validation. |
| Refresh Token sent to resource API | Failing to separate grant/token purpose. | Accept only access tokens at resource servers. |
| Client Assertion sent to API | Treating JWT client credentials as access tokens. | Dedicated token-endpoint audience and assertion profile. |
| DPoP proof sent to API as access token | Verifying only proof signature. | Verify access token and DPoP proof separately. |
| Gateway token forwarded to backend | Backend skips `aud`. | Backend-targeted audience or token exchange. |
| Dev token sent to production | Sharing trust/keys without environment isolation. | Separate issuer, audience, and key configurations. |
| OAuth AS mix-up | Failing to bind response to chosen issuer. | RFC 9207 issuer identification, `state`, PKCE, and transaction binding. |
| Token carrying unexpected multiple `aud` values | Accepting any audience array. | Profile-specific audience policy and narrow token audiences. |

## 16. Testing Against Issuer, Audience, and Token-Type Confusion

Tests should use tokens validly signed for another context, because invalid-signature tokens test only signature checks rather than whether the API separates profiles properly.

### 16.1. Issuer Tests

- Token with valid `iss` and signature from a trusted issuer key.
- Token with a different `iss` sharing the same `sub`.
- Token whose `iss` is a near-identical prefix of the valid issuer.
- Token whose `iss` differs in path.
- Token signed with Issuer B's key sent to an endpoint trusting only Issuer A.
- Token with unverified `iss` pointing to localhost/private URL; verify the server never fetches it.
- Issuer disabled or removed from the registry.

### 16.2. Audience Tests

- `aud` is a string matching the exact recipient.
- `aud` is an array containing the exact recipient per profile.
- `aud` contains only another API.
- `aud` shares the same hostname yet has a different path.
- `aud` is a prefix or lookalike domain.
- Token targeted at Gateway forwarded verbatim to a backend with a different audience.
- Token carrying multiple audiences exceeding configured policy.

### 16.3. Token-Type Tests

- Valid ID Token sent to a resource API.
- Valid Access Token sent to an OIDC ID Token validator.
- Refresh Token sent to a resource API.
- Client Assertion sent to a resource API.
- DPoP proof sent in place of an access token.
- Logout Token sent to a business API.
- Token with wrong or missing `typ` in a mandatory profile.
- Token with right `typ` yet wrong audience or issuer.
- Token with valid signature yet missing profile-specific claims.

### 16.4. OAuth Mix-Up Tests

- Authorization response issuer matches transaction.
- Response `iss` differs from selected issuer.
- Response missing `iss` when profile requires issuer identification.
- Code from Issuer B sent to Issuer A's token endpoint.
- Wrong `state` or non-existent transaction.
- Mismatched PKCE verifier.
- Per-issuer redirect URI mapped incorrectly.

### 16.5. Negative Authorization Tests

Even a token with the right issuer, audience, and type must be rejected if:

- Required scope is missing.
- Tenant mismatches.
- Subject lacks membership.
- Resource belongs to another owner.
- Action exceeds privileges.
- Token is expired or not yet valid.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only signature and `exp` | Tokens valid in other flows are accepted. | Validate issuer, audience, and token profile. |
| Using `sub` as a global identifier | Collides users across issuers. | Use `(iss, sub)` or managed mapping. |
| Matching `iss`/`aud` by prefix | Accepts lookalike identifiers. | Match exactly per profile. |
| One JWT validator for all tokens | Cross-JWT confusion. | Mutually exclusive validation rules. |
| Not checking `typ` | ID Tokens or business JWTs mistaken for access tokens. | Explicit typing per profile, checked after signature verification. |
| Checking only `typ` | Attackers can self-declare the right `typ` in forged tokens. | Still verify issuer, signature, audience, and required claims. |
| Treating `scope` as a substitute for audience | Tokens meant for another API are accepted. | Check both recipient and permissions. |
| Treating ID Tokens as access tokens | Misuses login proof to call APIs. | ID Tokens are for OIDC clients; APIs take access tokens. |
| Accepting any audience in an array | Token used at unintended recipients. | Accept only audiences matching defined policy. |
| Selecting keys solely by `kid` | Risks picking another issuer's key. | Look up keys scoped by issuer/JWKS/profile. |
| Fetching from unverified `iss` | SSRF or attacker-controlled trust. | Issuer allowlist and trusted bootstrap. |
| Using mTLS/client auth to skip `aud` | Authenticating the client does not target the token at the current API. | Still validate audience. |
| Failing to bind OAuth responses to issuer | Authorization server mix-up. | RFC 9207, `state`, PKCE, and transaction binding. |
| Failing to isolate environments | Dev/staging tokens accepted in production. | Separate issuers, keys, and audiences. |

## 18. JWT Validator Design Checklist

Before an API accepts a JWT, answer:

1. **Purpose:** What exact JWT kind does this endpoint accept?
2. **Issuer:** Which issuers are trusted, and where are they configured?
3. **Subject:** Are principals identified by issuer together with subject?
4. **Audience:** Is the token meant for the current recipient; how are strings/arrays handled per profile?
5. **Type:** Which `typ` or profile identifier is required?
6. **Mutual exclusivity:** Does this validator reject tokens from other profiles?
7. **Keys:** Are key sets bound to the right issuer and token profile?
8. **Algorithms:** Is the algorithm allowlist independent of the token header?
9. **Claims:** Are required claims, timestamps, and client/subject bindings verified?
10. **OIDC:** Are ID Tokens verified per OIDC Core, including `nonce` and audience?
11. **OAuth client:** Are client assertions and authorization responses bound to the right issuer/transaction?
12. **Downstream:** Are tokens minted for backend audiences or exchanged properly?
13. **Environments:** Are dev/staging/prod issuers, keys, and audiences isolated?
14. **Authorization:** After token verification, does the API enforce scope, tenant, and object-level permissions?
15. **Testing:** Are there tests for validly signed tokens with the wrong issuer, wrong audience, or wrong type?

## 19. Key Takeaways

- Issuer answers who issued the token; audience answers who the token is for; token type answers which profile and purpose the token serves.
- A valid signature does not suffice to accept a token. Verify `iss`, `aud`, timestamps, algorithms, and profile requirements.
- Use the `(iss, sub)` pair to avoid subject collisions across issuers.
- Never turn an unverified issuer into a free-form URL to fetch metadata/JWKS.
- Never match issuer or audience by prefix, substring, or domain suffix.
- ID Tokens belong to OIDC clients; Access Tokens belong to resource servers. They have different audiences and validation rules.
- Refresh tokens, client assertions, DPoP proofs, logout tokens, and business JWTs must never replace access tokens.
- RFC 8725 recommends explicit typing and mutually exclusive validation rules to prevent cross-JWT confusion.
- `typ` helps distinguish token types yet never replaces signature, issuer, audience, and required claims.
- Multi-issuer OAuth clients must bind authorization responses to the right issuer, such as via RFC 9207 issuer identification.
- Even after a token passes issuer, audience, and type checks, the resource server must still enforce authorization on specific actions and resources.

**Technical references:** RFC 7519 (JSON Web Token); RFC 8725 (JSON Web Token Best Current Practices, explicit typing and mutually exclusive validation rules); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); OpenID Connect Core 1.0; RFC 9207 (OAuth 2.0 Authorization Server Issuer Identification); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession). These standards define claims, token profiles, and issuer-identification mechanisms; validators must combine the right profile with the application's trust configuration.
