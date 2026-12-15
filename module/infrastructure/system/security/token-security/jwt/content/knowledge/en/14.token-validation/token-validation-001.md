# Verification Flow from Input Data to Trusted Result

## 1. Objective of the JWT Verification Flow

In JSON Web Token (JWT) security, **receiving a token string** is not synonymous with **receiving a trusted identity**. The header and payload of a token can be read before signature verification; at that point, every value such as the user, issuer, access permissions, or expiration time is merely data supplied by the sender.

The verification flow is the sequence of decisions that transforms an untrusted input into a result that can be used inside the system. To accept a JWT, the recipient needs to answer the following questions simultaneously:

1. **Is it the right kind of data?** Does the token have the format and token type supported by the receiving endpoint?
2. **Is there valid cryptographic proof?** Is the JWS signature verified with a trusted key and an allowed algorithm? If JWE is used, is the decryption valid and is there sufficient proof of the issuing source according to the contract?
3. **Are the claims appropriate?** Was the token issued by the right issuer, intended for the right audience, still valid, and compliant with the token contract?
4. **Is it appropriate for the current request?** Does the token match the intended purpose, caller context, and access policy or revocation status where required?

Three outcomes must be distinguished:

- **Invalid:** There is an error in format, signature, key, algorithm, claims, or verification contract; it must be rejected.
- **Validated (at the token level):** It has passed all mandatory JWT checks and can be used to construct a trusted identity/claims context within the selected policy scope.
- **Authorized (permitted to perform the action):** In addition to a valid token, the request also passes permission checks for the resource, action, and system state. **A valid token does not automatically imply access permission.**

This chapter focuses on the general JWT verification process, independent of any specific programming language, framework, or library.

## 2. Establish the Trust Contract Before Reading the Token

The right starting point is not asking the token what algorithm it declares or who issued it. **The recipient must already have a validation policy from trusted configuration.** This policy is typically selected based on the service, endpoint, request type, or integration contract.

| Policy component | What the recipient must decide in advance |
| --- | --- |
| Token type/serialization | Accept JWS Compact, JWE Compact, or a specific JOSE profile; whether distinguishing access tokens and ID tokens is required |
| Issuer | List of trusted issuers, exact matching rules for the **iss** claim |
| Audience | Resource/service identifier that must appear in the **aud** claim |
| Algorithm | List of allowed signature or encryption algorithms per token type, not chosen at the token's discretion |
| Key source | Trusted keys or JWKS bound to a specific issuer; rules for selecting keys by **kid**, key type, and key usage |
| Claims | Required claims, data type validation, and relationships between claims |
| Time | Reference clock, allowed clock skew, maximum lifetime, and token age limits if applicable |
| Context | Which API, tenant, or caller type the token is for; requirements for scope, permissions, revocation, and anti-replay |

Example of an **illustrative** policy for a signed JWT access token:

~~~yaml
representation: JWS Compact
tokenType: at+jwt
trustedIssuer: https://identity.example.org/
expectedAudience: https://api.example.org/invoices
allowedSignatureAlgorithms: [RS256]
trustedJwksSource: https://identity.example.org/keys
requiredClaims: [iss, sub, aud, exp, iat]
clockSkewSeconds: 60
maxTokenAgeSeconds: 900
~~~

This is a contract description, not a standard configuration syntax applicable to every system. Another system may choose different algorithms, claims, token types, or lifetimes according to its standards and threat model. For example, **typ: at+jwt** is the token type indicator used in the OAuth 2.0 JWT access token profile; not every JWT is required to have this value.

If multiple issuers are supported, the unverified **iss** claim can be used **only as a routing hint** to select among preconfigured policies, followed by mandatory signature verification and re-matching of the issuer. Do not use **iss**, **jku**, **x5u**, or URLs inside the token to automatically create new trust sources or fetch keys from arbitrary addresses.

## 3. Flow Map from Input to Decision

~~~mermaid
flowchart TD
    A["Receive untrusted token string"] --> B["Select validation policy from trusted context"]
    B --> C{"Format, size, and token type appropriate?"}
    C -- "No" --> X["Reject: invalid token"]
    C -- "Yes" --> D["Parse JOSE structure in a controlled manner"]
    D --> E{"Algorithm, header, and key belong to trusted policy?"}
    E -- "No" --> X
    E -- "Yes" --> F["Verify cryptographically using a vetted library"]
    F --> G{"Signature or cryptographic protection valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Verify claims and time constraints"]
    H --> I{"Issuer, audience, token type, and validity all correct?"}
    I -- "No" --> X
    I -- "Yes" --> J["Check context, revocation, and replay if applicable"]
    J --> K{"Token satisfies acceptance policy?"}
    K -- "No" --> X
    K -- "Yes" --> L["Build verified identity/claims context"]
    L --> M["Evaluate permissions for action and resource"]
    M --> N{"Access permitted?"}
    N -- "No" --> Y["Deny access"]
    N -- "Yes" --> Z["Execute request"]
~~~

The diagram depicts the common branch of a **signed JWT in JWS form**. For **JWE** (encrypted JWT), an appropriate decryption and cryptographic-protection authentication flow must be used before reading the inner content; if the content is a nested JWS, continue verifying the signature of that JWS. The specific procedure and processing order must follow the JOSE contract—do not apply a three-part JWS checker directly to a five-part JWE.

## 4. Each Stage of the Verification Process

### 4.1. Input Ingestion and Trust Boundary Identification

A token may arrive via an **Authorization: Bearer** header, cookie, or pre-agreed transport mechanism. The recipient must inspect the transport mechanism before touching the JWT content:

- Accept tokens only from locations permitted by the contract; handle missing, duplicate, or combined multiple token sources according to explicit rules.
- Apply size and processing-time limits to prevent very large inputs from exhausting resources.
- Protect the transport channel, typically with TLS; avoid placing bearer tokens in URLs because they easily leak into browser history, logs, or analytics systems.
- Do not log raw tokens, signatures, keys, or sensitive claims. If tracing is needed, log safely handled reason codes, request IDs, or identifiers.

At this stage, the token is still completely **untrusted**, even if it can be Base64URL-decoded to display a readable payload.

### 4.2. Strict Format Inspection and JOSE Parsing

A typical **JWS Compact** has three parts separated by dots:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

A **JWE Compact** has five parts. Counting parts is only a preliminary structural check; it does not prove the token is valid. For a standard JWT Compact profile, the parser should:

- Check the part count, length limits, Base64URL characters, decodability, and JSON structure of the header/payload when reading is permitted.
- Reject ambiguous structures such as duplicate JSON member names, wrong data types, or unsupported JOSE extensions.
- Understand and enforce critical header parameters such as **alg**, **kid**, **typ**, and **crit** according to the chosen profile; reject any **crit** parameter the recipient does not understand.
- Do not assume every JWS variant has a Base64URL-encoded payload by default: extensions such as **b64=false** must be explicitly supported or rejected per contract.

The header may state **alg: RS256** or **kid: key-7**, but at this point that is still unverified data. Successful parsing is not signature verification.

### 4.3. Binding Algorithm to a Trusted Key Source

After reading the header to determine how to process the token, the recipient must compare it against the existing policy:

1. The algorithm in **alg** must be in the allowlist applicable to the endpoint and issuer. By default, do not accept **alg: none** for flows requiring a signed JWT.
2. The verification key must come from trusted configuration, a key store, or a **JWKS** pre-bound to the issuer. **kid** is only a lookup identifier *within that key set*, not a file path or a key download address.
3. The algorithm, key type, and key usage must be compatible: for instance, do not treat an RSA public key as an HMAC secret simply because the token requests **HS256**.
4. If no suitable key can be found, multiple ambiguous keys match, or the key is not permitted for signature verification, reject the token. JWKS may be refreshed during key rotation using a rate-limited mechanism and safe caching policy.

With asymmetric keys, the issuer signs with the private key and the recipient verifies with the trusted public key. With HMAC, the signer and verifier share the same secret; therefore, distributing and restricting who can access the secret is just as important as the algorithm itself.

Do not automatically trust keys embedded in the header (for example **jwk**) or follow **jku/x5u** URLs specified by the token. If a protocol genuinely uses those fields, there must be dedicated binding and allowlist mechanisms to prevent key substitution or unintended network requests.

### 4.4. Verifying Cryptographic Proof

For standard JWS, the recipient verifies the signature over **the exact signed byte string** per the JWS specification, rather than reconstructing JSON and signing/comparing a reformatted version. This should be delegated to an audited and up-to-date JOSE/JWT library.

A valid signature only proves that the data has not been altered relative to what was signed with the corresponding verification key. It is **not sufficient** to conclude the JWT is permitted for use at the current service: a token signed with a valid key but with the wrong issuer, audience, time, or purpose must still be rejected.

For JWE, the recipient verifies the encryption protection and decrypts using an allowed key/algorithm. Successful decryption or a valid encryption authentication tag **does not automatically prove the identity of the issuer** in all models: the recipient must also consider who can produce a valid ciphertext and whether the contract requires an inner signature. If a nested JWT is used, verify the inner layer in the proper order according to the agreed structure.

### 4.5. Checking Protected Claims

Only after cryptographic protection verification succeeds may claims be used as a basis of trust. Typical rules:

| Claim/attribute | Verification question | Common mistake |
| --- | --- | --- |
| **iss** | Does it exactly match the trusted issuer? | Accepting a token merely because the issuer has a similar URL prefix |
| **aud** | Does it contain the exact identifier of the receiving service? | Accepting a token issued for another API; failing to handle string or array forms properly |
| **exp** | Is the token still within its validity period? | Checking only the signature while ignoring expiration |
| **nbf** | Has the time arrived when the token is permitted to be used? | Accepting a token that is not yet valid |
| **iat** | Is the issuance time reasonable and within the maximum token age limit? | Treating iat itself as proof that the token is still valid |
| **sub** | Does the subject have the right format and meaning per contract? | Assuming sub is always an end user in every token type |
| **typ**/token type | Is the token the right type for the endpoint? | Sending an ID token to an API that only accepts access tokens |
| **jti**, **nonce**, scope, tenant... | Do additional constraints match the profile and request? | Enforcing an optional claim as a global mandatory standard |

**exp**, **nbf**, and **iat** use **NumericDate** values (seconds since the Unix epoch as defined by RFC 7519), not milliseconds by default. Not every claim in the table is mandatory under the JWT specification itself: **the application/profile contract** determines which claims must be present. When specified as required, missing, mistyped, or invalid claims must cause the token to be rejected.

Suppose the current time is **now** and the system permits clock skew **leeway**:

- Without clock skew: reject when **now ≥ exp** or **now < nbf**.
- With leeway: relax time boundaries only within a configured finite range; do not turn a long-expired token into a valid one.
- If checking **iat**, reject issuance times too far in the future; if a maximum age policy exists, check **now − iat** against that limit, even if **exp** is still far off.
- Additional checks may include **exp > iat**, maximum lifetime, **nbf/exp** ordering, and token-type-specific constraints.

Leeway should be small, consistent, and monitored. System clocks must be synchronized; do not use large clock skew to mask severe clock drift.

### 4.6. Binding the Token to Purpose and Request Context

A token with a correct signature, right issuer, and unexpired lifetime may still be inappropriate for the current request.

For example, an issuer mints a JWT with **aud = https://api.example.org/profile**. That token must not be used to call **https://api.example.org/invoices**, even if both APIs trust the same issuer and use the same JWKS. Similarly, an ID token issued for a client to confirm login is not automatically an access token for an API.

To prevent **cross-JWT confusion**, multiple independent boundaries can be combined: distinct audiences, distinct token types/profiles, distinct claims or policies, and where appropriate, distinct signing keys. In a multi-tenant system, the trusted tenant must be bound to the resource being accessed; do not assume a tenant in the token grants read access to all resources of that tenant.

Requirements for token revocation, account lockouts, session invalidation, or anti-replay also belong in this stage if required by the security model. Signatures and **exp** do not by themselves provide immediate revocation. A unique **jti** is only useful for anti-replay if there is a mechanism to store/check usage state, expiration, and appropriate concurrency handling.

Only after completing token acceptance does the system evaluate **authorization** based on the resource, action, scope/role, and current business data. This clearly distinguishes an invalid token from a valid token lacking permission.

### 4.7. Producing a Trusted Result or Failing Closed Safely

On success, the verification layer should return a structure with explicit meaning, such as:

~~~text
ValidatedTokenContext {
  issuer:          issuer matched against policy
  subject:         subject verified per contract
  audience:        resources for which the token was issued
  tokenType:       verified token type
  issuedAt:        verified issuance time
  expiresAt:       verified expiration time
  claims:          claims that passed cryptographic verification
  policyId:        applied validation policy
}
~~~

Other parts of the application should receive the **verified result**, avoiding arbitrary use of a raw payload object parsed before signature verification. If any mandatory check fails, the flow must **fail closed**: do not synthesize a default identity, do not ignore JWKS errors, and do not proceed with unverified claims.

For APIs using bearer tokens, practical responses typically distinguish **401 Unauthorized** when credentials are missing or invalid, and **403 Forbidden** when the identity/token was accepted but lacks sufficient permissions. Error code details must fit the API protocol; public responses should not disclose keys, token contents, or internal cryptographic check details. Internal logs may record safe error codes for investigation.

## 5. Pseudocode for the Signed JWT Branch

The following pseudocode illustrates the decision order. JWS parsing and verification operations must be implemented using a standard library, never custom cryptographic algorithms.

~~~text
function validateSignedAccessToken(rawToken, requestContext, now):
    policy = trustedPolicyFor(requestContext.endpoint)
    require policy expects signed JWT access tokens

    require rawToken comes from an allowed transport location
    require length(rawToken) <= policy.maxTokenLength
    jws = strictParseJwsCompact(rawToken)

    require jws.protectedHeader.alg in policy.allowedAlgorithms
    require jws.protectedHeader.typ matches policy.requiredTokenType
    require all critical JOSE headers are understood and allowed

    key = policy.trustedKeys.lookup(
        kid = jws.protectedHeader.kid,
        algorithm = jws.protectedHeader.alg
    )
    require key exists and is allowed for signature verification
    require verifyJwsSignature(jws, key) == true

    claims = parseVerifiedClaims(jws.payload)
    require all policy.requiredClaims are present and well-typed
    require claims.iss exactly equals policy.trustedIssuer
    require claims.aud contains policy.expectedAudience
    require tokenTimeChecksPass(claims, now, policy.clockSkew)
    require tokenAgeAndLifetimeChecksPass(claims, now, policy)
    require tokenPurposeAndContextChecksPass(claims, requestContext, policy)
    require revocationAndReplayChecksPassIfRequired(claims, policy)

    return ValidatedTokenContext(claims, policy.id)

function handleRequest(request):
    tokenContext = validateSignedAccessToken(
        extractToken(request), request.context, trustedClock.now()
    )
    require authorizationPolicy.allows(tokenContext, request.action, request.resource)
    return processRequest(request, tokenContext)
~~~

The **parseVerifiedClaims** function represents reading the payload **after** signature verification. If a library returns claims immediately upon parsing, the caller must still treat them as untrusted until all verification steps succeed. The **tokenTimeChecksPass** function must accurately check the time conditions, not merely check whether the claim exists.

## 6. Example: Where Is a JWT Accepted?

Suppose the invoices service only accepts JWT access tokens issued by **https://identity.example.org/**, with audience **https://api.example.org/invoices**, algorithm **RS256**, maximum lifetime 15 minutes, and scope **invoice:read** for reading invoices.

| Input/scenario | Expected outcome | Reason |
| --- | --- | --- |
| Valid JWS, right issuer, audience, time, token type, and scope | Accept token, then check permission on the specific invoice | Acceptance boundaries are satisfied |
| Valid signature, but **aud** is the profile API | Reject token | Token was issued for another recipient |
| **alg: none** or **HS256** while policy only allows **RS256** | Reject token | Algorithm downgrade or arbitrary switching is disallowed |
| **kid** references a key outside the trusted store | Reject token | No trusted verification key available |
| Payload **scope** modified after issuance | Reject token | Signature no longer matches |
| Valid signature, but **exp** expired beyond leeway | Reject token | No longer temporally valid |
| ID token sent to an endpoint accepting only access tokens | Reject token | Wrong token purpose/type |
| Valid token with read scope, but calling delete invoice action | Deny action | Does not satisfy action authorization policy |
| Valid token, but **jti** already used in a single-use flow | Reject per anti-replay policy | Cryptographic validity does not prevent replay |

The last case also illustrates that **conclusion scope** is critical: the system may verify a token successfully at the cryptographic layer yet still block the request at the context or authorization layer.

## 7. Common Design Mistakes to Avoid

**Decoding and trusting immediately.** Many tools can read a JWT payload without a key. Using the decoded result to create a session, select permissions, or determine the tenant before verification opens the door to claims forgery.

**Letting the token decide the algorithm or key source.** Blindly trusting **alg**, **kid**, **jku**, or embedded keys in the token can lead to algorithm confusion, key substitution, and unintended network requests. Every choice must remain within a predefined allowed policy.

**Checking the signature but ignoring audience.** The issuer's signature is a necessary condition, but an issuer can mint tokens for multiple clients and APIs. Ignoring **aud** or token type makes a service vulnerable to accepting tokens meant for other parties.

**Ignoring profile and claim data types.** Do not compare an audience array as an arbitrary string, interpret NumericDate as milliseconds, or rely on loose type coercion logic. Parser discrepancies can produce inconsistent verification results across services.

**Confusing a valid token with access permission.** Scopes, roles, or groups recorded in a token may be insufficient to access a specific business object; ownership, tenant, account status, and current authorization decisions may have to be checked separately.

**Ignoring key and token lifecycles.** When rotating signing keys, the JWKS cache needs a safe update mechanism; when tokens must be blocked before expiration, a revocation/session strategy is required. Checking only signature and **exp** does not solve these two problems.

## 8. Minimum Test Checklist for a Verifier

| Test group | Cases worth testing |
| --- | --- |
| Input | Missing token, duplicate token sources, oversized token, wrong part count, invalid Base64URL/JSON, duplicate JSON members |
| JOSE and keys | **alg: none**, disallowed algorithm, nonexistent **kid**, wrong key type/issuer, unsupported **crit**, key rotation |
| Cryptography | Invalid signature, tampered payload/header, signature signed by untrusted key, modified JWE data |
| Claims and time | Missing/mistyped required claim, wrong **iss**, wrong **aud**, **exp** at boundary, **nbf** in future, abnormal **iat**, exceeded max age |
| Context | Misused ID token/access token, wrong tenant, wrong scope, unauthorized resource, revoked token, replayed **jti** if applicable |
| Operations | JWKS unavailable, expired cache, refresh throttling on unknown **kid**, clock skew, error responses and logs without token exposure |

Boundary cases for **exp** and **nbf** must be tested with a fixed clock and multiple leeway levels to avoid off-by-one/comparison-operator errors (`>` vs `>=`). For multi-service systems, verify consistency of the validation contract across components, especially regarding issuer, audience, algorithms, token type, and time synchronization.

## 9. Core Principle and Standards References

A JWT should only become trusted data after **the validation policy has been selected from a trusted source**, **cryptographic proof has been checked**, **claims match the recipient and time of use**, and **all necessary context constraints pass**. Token verification provides a well-founded context for evaluating permissions; the authorization policy must still make the final decision for the specific action.

Relevant standard documents for deeper reference:

- **RFC 7519 — JSON Web Token (JWT):** defines JWT and registered claim names such as iss, sub, aud, exp, nbf, iat, and jti.
- **RFC 7515 — JSON Web Signature (JWS)** and **RFC 7517 — JSON Web Key (JWK):** signature representation, headers, and key representation.
- **RFC 7516 — JSON Web Encryption (JWE):** encrypted token representation and handling of protected content.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm selection, key source protection, audience/issuer validation, and preventing cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** specific contract when JWT is used as an OAuth 2.0 access token.
