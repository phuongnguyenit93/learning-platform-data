# Cross-JWT Confusion and Cross-Context Token Substitution

## 1. Two Related Problems That Are Not Identical

JWTs can serve many purposes: Access Token, ID Token, client assertion, JWT bearer assertion, DPoP proof, logout token, or internal credential. These tokens may share the JOSE format, header/payload structure, and even the same issuer or signing key. However, they are not interchangeable.

**Cross-JWT confusion** occurs when a system accepts a JWT belonging to a different type or profile than what the endpoint expects. For example, an API accepts an ID Token as an Access Token merely because the signature is valid and the payload contains a subject.

**Token substitution** occurs when a valid token or artifact from another context is substituted into the slot of the token/artifact required by the current transaction. That other context may be another user, client, audience, tenant, environment, login session, or OAuth/OIDC transaction.

Both issues can happen together. An overly broad validator may accept the wrong type of JWT, while a flow that fails to bind tokens to the current transaction may accept a token of the right type belonging to another session.

The core principle is **verifying the right token for the right purpose, the right recipient, and the right transaction**. A valid signature only proves the data is protected by the corresponding key; it does not prove the token is suitable for the endpoint processing it.

This content belongs to the Security - JSON Web Token (JWT) module, JWT Attacks chapter. It applies generally to OAuth, OpenID Connect, JOSE, and other token systems, independent of Java, Spring Security, or any specific framework.

## 2. A JWT Does Not Self-Declare Its Intended Purpose

JWT is a claim-carrying format. The JWT structure itself does not establish whether a token is an Access Token, ID Token, or assertion. That meaning comes from the token profile, issuer, audience, JOSE header, required claims, and the receiving endpoint's contract.

For example, all of the following can be valid JWS tokens:

| JWT type | Purpose | Intended recipient |
| --- | --- | --- |
| OAuth Access Token | Access authorized resources | Resource Server |
| OpenID Connect ID Token | Convey user authentication result to an OIDC client | OIDC Client |
| Client Assertion | Authenticate an OAuth client at the Authorization Server | Token Endpoint |
| JWT Bearer Assertion | Used in an assertion exchange grant | Authorization Server |
| DPoP Proof JWT | Prove client key possession for a request | Resource Server or Authorization Server per flow |
| Logout Token | Notify a logout event under OIDC Back-Channel Logout | Registered RP / Logout endpoint |
| Internal JWT | Pass context between components | Service designated in the internal contract |

A validator that checks only "does the JWT have a valid signature" cannot distinguish these purposes. When tokens share the same issuer and signing key, the risk of confusion increases further.

### 2.1. A Valid Token Does Not Mean an Appropriate Token

Suppose an Identity Provider signs both ID Tokens and Access Tokens with the same key. An API receives an ID Token:

- The signature may be valid.
- The issuer may match.
- A subject may be present.
- `exp` may still be active.

Yet an ID Token is issued to an OIDC Client to attest to a login event. It is not inherently issued to the API. If the audience is `client_id` rather than the API's resource identifier, the API must reject it.

Therefore, validation must enforce **token class/profile**, **audience**, and profile-specific claims, rather than stopping at signatures or a few generic claims.

## 3. How Does Cross-JWT Confusion Work?

A system typically exposes multiple endpoints accepting JWTs. If endpoints share one validator or apply nearly identical rules, an attacker can take a token issued for one purpose and submit it for another.

~~~mermaid
flowchart TD
    A["Issuer signs multiple JWT types"] --> B["Access Token"]
    A --> C["ID Token"]
    A --> D["Client Assertion"]
    A --> E["DPoP Proof"]
    B --> F["API receives token"]
    C --> F
    D --> F
    E --> F
    F --> G{"Does validator check signature only?"}
    G -- "Yes" --> H["Risk of accepting wrong JWT type"]
    G -- "No" --> I["Validate profile, typ, iss, aud, and specific claims"]
    I --> J["Only purpose-matched tokens are accepted"]
~~~

Cross-JWT confusion does not require breaking signatures. The attacker merely needs a valid JWT from another context and an under-validating endpoint.

Conditions that increase risk:

- Multiple JWT types share the same issuer and signing key.
- Token types have overlapping claim sets such as `iss`, `sub`, `aud`, `exp`.
- Endpoints share a generic validator.
- `typ` or token profile is not checked.
- Audience is overly broad or ignored.
- Profile-exclusive claims are not checked.
- The validator picks the token type solely from unverified header data.
- One service trusts another service's verification result without protecting identity context.

## 4. Scenario 1: Using an ID Token in Place of an Access Token

This is the classic example of Cross-JWT confusion.

An OIDC ID Token typically contains:

- `iss`: OpenID Provider.
- `sub`: authenticated subject.
- `aud`: OIDC Client receiving the ID Token.
- `exp` and `iat`.
- `nonce` when required by the flow.

An OAuth Access Token is issued for a Resource Server and carries audience, scope, client, and token profile per OAuth policy. Both tokens may contain `iss`, `sub`, `exp` and be signed by the same issuer, yet their purposes differ.

Example ID Token:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "web-client-01",
  "exp": 1893456900,
  "iat": 1893456000,
  "nonce": "login-transaction-abc"
}
~~~

If an invoicing API checks only signature, `iss`, and `sub`, it may accept this ID Token even though the audience is `web-client-01`. That turns a client-bound authentication credential into an API access credential.

Defenses:

1. The API defines its own distinct audience.
2. The API enforces its supported Access Token profile.
3. If using RFC 9068, verify `typ` is `at+jwt` along with profile rules.
4. Validate issuer, audience, required claims, timestamps, and scope.
5. Use a dedicated OIDC validator for ID Tokens; never run an ID Token validator on a Resource Server.

Do not rely merely on claim names or whether an ID Token happens to carry a custom scope. Audience and token profile determine whether the token is meant for the API.

## 5. Scenario 2: Using an Access Token as an ID Token

The reverse direction is equally dangerous. An OIDC client could receive an Access Token and mistake it for an ID Token if it merely decodes the payload, reads `sub`, or trusts the signature.

An Access Token does not replace OIDC authentication proof. An OIDC Client must verify ID Tokens according to OpenID Connect Core, including issuer, audience matching `client_id`, signature, timestamps, `nonce`, and flow-specific conditions.

Example:

| Check | ID Token | Access Token |
| --- | --- | --- |
| Purpose | Authentication result for OIDC Client | Accessing a Resource Server |
| Audience | OIDC Client | Resource / API |
| Nonce | Checked against Authentication Request when applicable | Not a universal Access Token check |
| Scope | Not the primary criterion for login verification | Access permissions per OAuth profile |
| Validator | OIDC ID Token validation | Access Token validation |

If a client creates a login session from an Access Token without verifying an ID Token, it may accept a token issued for a different API or client.

## 6. Scenario 3: Confusing Client Assertions, JWT Bearer Assertions, and Access Tokens

OAuth can use JWTs as assertions at the Token Endpoint. These assertions may be signed by a client or a trusted issuer, yet they are issued for a specific protocol interaction.

For example, a client assertion authenticates an OAuth client. A JWT Bearer Assertion can act as an authorization grant assertion. These profiles carry specific rules for `iss`, `sub`, `aud`, `exp`, `jti`, client identity, and usage.

A Resource Server must never accept a client assertion merely because:

- Its signature is valid under a client's key.
- It contains `sub` or `client_id`.
- It has an unexpired `exp`.

Similarly, a Token Endpoint must not treat an Access Token as a client assertion simply because the same issuer signed it.

Defenses:

- The Token Endpoint accepts assertions strictly under the grant/client-authentication profile being processed.
- The assertion's audience must match the Token Endpoint per profile.
- Subject/issuer/client bindings must follow profile rules.
- `jti` and `exp` are verified when required by the profile; replay policy is enforced separately.
- Resource Servers use the Access Token validator and API audience.

Never use a single generic JWT verification function and assume any validly signed token works at any endpoint.

## 7. Scenario 4: Using a DPoP Proof as an Access Token

A DPoP Proof is a JWT created by a client for a single request to prove possession of a private key. It is not an Access Token. A valid proof may include `htm`, `htu`, `iat`, `jti`, and a public JWK; for DPoP-bound access tokens, the Resource Server also validates `cnf.jkt` and `ath` under RFC 9449.

If an API accepts any validly signed JWT as an Access Token, an attacker could try sending a DPoP proof to the API endpoint. A proof with a valid signature still proves only a DPoP request proof; it never grants resource access on its own.

Validators must distinguish:

| Attribute | Access Token | DPoP Proof |
| --- | --- | --- |
| Role | Authorization-granting credential | Request-level proof of key possession |
| Issuer/creator | Authorization Server | Client creates proof; proof needs no `iss` claim |
| Header `typ` | Per Access Token profile, e.g., `at+jwt` in RFC 9068 | `dpop+jwt` per RFC 9449 |
| Audience/resource | Verified per Access Token profile | Bound via `htu`/method and DPoP context |
| Typical claims | `iss`, `aud`, `exp`, `sub`, `client_id`, `jti` per profile | `htm`, `htu`, `iat`, `jti`, `ath`/`nonce` when applicable |

Never accept a DPoP proof as a bearer token. Never accept an Access Token in place of a DPoP proof. Both JWTs may appear together in a single request, yet they must be verified by two distinct pipelines.

## 8. Scenario 5: Substituting Tokens Across Two Audiences or Resource Servers

An Access Token issued for API A may carry a valid signature and valid scopes, yet it must not work at API B if the audience does not include B.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://api.example.org/invoices",
  "scope": "invoice:read",
  "exp": 1893456900
}
~~~

An attacker substitutes this token intended for the invoices API into the reports API. If the reports API skips `aud`, it may accept a token meant for a different recipient.

Defenses:

- Each Resource Server has a clear audience identifier.
- Match `aud` strictly per profile.
- Never substitute `iss`, `client_id`, or `scope` for `aud`.
- Never reuse a gateway-targeted token across every downstream service.
- Use OAuth Token Exchange when a new credential is needed for a downstream audience.

An `aud` array is not automatically a bug. Each Resource Server must verify its own audience and apply its defined multi-audience policy. If an API requires a single audience, reject tokens listing unintended recipients.

## 9. Scenario 6: Substituting Tokens Across Tenants, Environments, or Sessions

Even when two tokens share the same type and audience, they may belong to different contexts.

### 9.1. Tenant Substitution

A token issued inside Tenant A is substituted into a request accessing Tenant B's data. If the system checks only signature and generic roles without enforcing tenant binding, the token can be used cross-tenant.

Compare the verified tenant against the tenant context established from a trusted source. Never take an unverified tenant from the payload to directly select a database or schema.

### 9.2. Environment Substitution

A token from development or staging is sent to production. If environments share issuers, keys, and overly broad audiences, test tokens may be accepted in production.

Defenses:

- Separate issuers or trust configurations by environment where appropriate.
- Use distinct audience identifiers for production, staging, and development.
- Isolate signing keys and JWKS access where architecture permits.
- Never let production trust test keys or test issuers.

### 9.3. Session Substitution

An old token or a token belonging to another session may be substituted into the current request. If the application requires binding to a session, client, or transaction, verify the session identifier, `nonce`, `jti`, or grant status per profile.

Never treat matching `sub` as proving the same session. One user can hold multiple sessions and multiple tokens with different permissions, lifetimes, or statuses.

## 10. Scenario 7: Substituting Tokens Across OIDC Transactions

OIDC defines mechanisms binding responses to an Authentication Request:

- **`state`** helps the client correlate the Authorization Response with the initiated request and prevent CSRF per flow design.
- **`nonce`** binds the ID Token to the Authentication Request.
- **`c_hash`** binds the Authorization Code to the ID Token in Hybrid Flow cases that require it.
- **`at_hash`** binds the Access Token to the ID Token in flow cases that require it.
- **PKCE** binds Authorization Code redemption to the client's `code_verifier`.

If a client verifies only the ID Token signature without checking `nonce`, an ID Token from another login transaction can be injected into the current session. If a Code or Access Token is swapped across responses, hash claims or PKCE can detect the mismatch depending on the flow.

Not every flow mandates `at_hash` and `c_hash`. The client must check `response_type` and the endpoint issuing the ID Token before applying REQUIRED/OPTIONAL rules under OIDC Core.

## 11. Why Does Sharing Signing Keys Increase Risk?

If an issuer signs Access Tokens, ID Tokens, assertions, and internal JWTs with the same signing key, the signature cannot distinguish token purposes. A weak validator could successfully verify all of them.

Key separation reduces this risk:

- Use distinct keys per token class or trust domain where architecture permits.
- Bind each key to its issuer, purpose, and allowed algorithms.
- Never share a single global key resolver across all JWT types.
- Never select keys solely by token-supplied `kid`; `kid` is only a hint within a trusted key store.
- Never fetch keys via unverified token `jku`/`x5u` values.

However, key separation does not replace token-profile validation. An Access Token signed with a separate key can still be misused if another API accepts the wrong audience or skips profile checks.

## 12. Explicit Typing and Mutually Exclusive Validation Rules

RFC 8725 recommends clearly distinguishing JWT types and applying mutually exclusive validation rules to prevent Cross-JWT confusion.

### 12.1. Explicit Typing

The JOSE Header parameter **`typ`** can specify the media type or JWT content type. A profile may mandate a specific value, for example:

| Token profile | Illustrative/profile-defined `typ` value |
| --- | --- |
| JWT Access Token per RFC 9068 | `at+jwt` |
| DPoP Proof per RFC 9449 | `dpop+jwt` |
| Internal JWT profile | A dedicated media type agreed upon by participating parties |

Do not assume every ID Token must carry a universal custom `typ`. OIDC Core specifies its own ID Token validation rules; any additional `typ` usage must respect profile rules and interoperability.

`typ` is only one piece of validation. It never replaces signature, issuer, audience, or required claims. Likewise, a validator must never select its policy merely from whatever `typ` the token claims; the endpoint and trust configuration must determine the expected token type first, and the JOSE-protected `typ` must then match that policy.

### 12.2. Mutually Exclusive Validation Rules

Each JWT type needs rules sufficiently distinct so that a token from another profile cannot pass that validator.

Example:

| Rule | Access Token | ID Token | Client Assertion | DPoP Proof |
| --- | --- | --- | --- | --- |
| Endpoint | Resource Server | OIDC Client callback/token response | Token Endpoint | Resource Server or Authorization Server |
| Audience | Resource/API | OIDC Client | Token Endpoint per profile | Request URI/method binding per DPoP |
| Token type | `at+jwt` if RFC 9068 | Per OIDC validation | Per assertion profile | `dpop+jwt` |
| Typical claims | `scope`/`client_id`/`jti` per profile | `nonce`/`auth_time`/`azp` when applicable | `iss`/`sub`/`aud`/`exp`/`jti` per profile | `htm`/`htu`/`iat`/`jti`/`ath`/`nonce` when applicable |
| Goal | API access | Login attestation | Client auth or grant | Proof of key possession |

A validator must reject tokens missing profile-specific markers or carrying the wrong audience, even when the signature is valid.

### 12.3. `cty` Does Not Replace `typ`

The JOSE Header parameter **`cty`** describes the payload's content type, especially when the payload is a JWT nested inside another JOSE object. A `cty` value like `JWT` indicates the inner content is a nested JWT; it does not identify whether the inner token is an Access Token, ID Token, or assertion.

Never substitute `cty` for `typ` or token profile. For nested JWTs, verify every layer fully per contract.

## 13. Select the Validator from the Endpoint, Not from an Unverified Token

A secure design starts from the receiving context:

1. The endpoint or protocol determines the expected token class.
2. Trust configuration selects the issuer, audience, key set, algorithm allowlist, and profile.
3. The token is parsed within resource bounds.
4. The unverified header is used only for preliminary checks or locating candidate keys within fixed trust configuration.
5. Verify the signature/MAC or authenticated decryption.
6. Validate `typ` and token profile once the header is cryptographically protected.
7. Validate `iss`, `aud`, `sub`, timestamps, and required claims.
8. Validate `nonce`, `jti`, session, tenant, client, or profile bindings.
9. Construct a verified context only if all required validations succeed.

Never use an unverified `iss` claim to auto-discover new issuers. Never use an unverified `typ` to route a token to a broader validator. Never use `kid` to fetch keys from an arbitrary source.

## 14. Pseudocode Against Cross-JWT Confusion

~~~text
function validateTokenForEndpoint(rawToken, endpointContext):
    expectedProfile = trustedPolicyRegistry.profileFor(endpointContext)
    require expectedProfile exists

    parsed = strictParseJwtWithinLimits(rawToken)
    untrustedHeader = parsed.protectedHeader

    require untrustedHeader.alg in expectedProfile.allowedAlgorithms
    candidateKey = expectedProfile.trustedKeySet.find(untrustedHeader.kid)
    require candidateKey exists
    require candidateKey is compatible with untrustedHeader.alg

    cryptographicResult = verifyAccordingToProfile(
        rawToken,
        candidateKey,
        expectedProfile
    )
    require cryptographicResult is valid

    header = cryptographicResult.protectedHeader
    claims = cryptographicResult.verifiedClaims

    require header.typ matches expectedProfile.requiredTyp
    require claims.iss exactly equals expectedProfile.issuer
    require validateAudience(claims.aud, expectedProfile)
    require validateRequiredClaimsAndTypes(claims, expectedProfile)
    require validateTimeClaims(claims, expectedProfile)
    require validateProfileSpecificRules(claims, header, expectedProfile)

    if expectedProfile.requiresTransactionBinding:
        require validateNonceStateHashOrPkce(claims, endpointContext)

    if expectedProfile.requiresSenderConstraint:
        require validateProofOfPossession(endpointContext, claims)

    return createImmutableContext(
        profile = expectedProfile.id,
        issuer = claims.iss,
        audience = claims.aud,
        subject = claims.sub,
        permittedClaims = selectAllowedClaims(claims, expectedProfile)
    )
~~~

This is conceptual pseudocode. Not every profile mandates `typ` or shares the same claim set. `expectedProfile` must come from trusted endpoint/configuration; `requiredTyp` should be configured only when mandated by the profile. Nonce, hash, PKCE, and sender-constraint checks apply according to the respective protocol.

## 15. Common Implementation Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Verifying only the signature | Validly signed JWTs for the wrong purpose are accepted | Validate profile, issuer, audience, and claims |
| Using an ID Token as an Access Token | OIDC login credentials are used to call APIs | Dedicated validators and Resource Server audience |
| Using an Access Token as an ID Token | Bypasses OIDC login verification | Validate ID Tokens per OIDC Core |
| Using a Client Assertion as an Access Token | Token Endpoint assertions accepted at APIs | Endpoint-specific audiences and validators |
| Using a DPoP Proof as an Access Token | Proof-of-possession mistaken for authorization grant | Dedicated DPoP validator |
| Sharing one validator for all JWTs | Overlapping profile rules | Mutually exclusive validation rules |
| Skipping `aud` | Tokens for another resource are accepted | Dedicated audience per Resource Server |
| Skipping `nonce`/`state`/PKCE | Tokens or codes from another transaction can be spliced | Enforce OIDC/OAuth transaction binding |
| Picking validator by unverified `typ` | Token can steer the verification path | Choose profile from the trusted endpoint |
| Sharing keys across token classes without separating profiles | Signatures cannot distinguish purpose | Key separation combined with profile validation |
| Trusting arbitrary `kid`/`jku`/`x5u` | Selecting or fetching keys outside the trust boundary | Use configured trust stores only |
| Treating `cty` as token type | Confuses payload media format with token purpose | Distinguish `cty`, `typ`, and profile |
| Trusting a gateway token across all services | Cross-service token reuse | Distinct audiences or token exchange |
| Treating identical `sub` as proof of same session | Tokens from another session are accepted | Validate `nonce`/session/grant context |

## 16. Cross-JWT Confusion and Substitution Test Matrix

| Category | Test case | Expected outcome |
| --- | --- | --- |
| Token class | ID Token sent to API | Reject |
| Token class | Access Token sent to OIDC callback as ID Token | Reject |
| Token class | Client Assertion sent to Resource Server | Reject |
| Token class | DPoP Proof sent as bearer Access Token | Reject |
| Audience | Token for API A sent to API B | Reject |
| Issuer | Token from another issuer using similar key/format | Reject |
| Tenant | Tenant A token used in Tenant B context | Reject |
| Environment | Staging token sent to production | Reject |
| Transaction | ID Token from another login transaction | `nonce`/state binding mismatch; reject |
| Artifact | Access Token/Code swapped in OIDC response | `at_hash`/`c_hash` mismatch if required by flow; reject |
| PKCE | Code from another transaction or wrong verifier | Token Endpoint rejects |
| Explicit typing | Wrong or missing `typ` when required by profile | Reject |
| Required claims | Token from another profile missing characteristic claims | Reject |
| Key separation | Token signed with a key from another profile | Reject per key/profile policy |
| Nested JWT | Valid outer layer yet invalid inner JWT | Reject entirely |
| Header trust | Unverified `kid`/`jku`/`iss` pointing to external source | No access to arbitrary sources |
| Replay | Already-used `jti` or proof in a one-time profile | Reject per replay policy |

Tests should include tokens that are validly signed yet of the wrong type. That proves the validator actually enforces profile separation rather than checking cryptography alone.

## 17. Defense Checklist

1. [ ] Each endpoint predefines the exact token class/profile it accepts.
2. [ ] Never use a single generic signature-only validator for all JWTs.
3. [ ] Use explicit typing where supported by the profile and enforce specific `typ` values.
4. [ ] Validation rules for Access Tokens, ID Tokens, assertions, DPoP proofs, and internal JWTs are mutually exclusive.
5. [ ] Issuer is matched exactly against trust configuration.
6. [ ] Audience is validated for the exact receiving Resource Server or client.
7. [ ] Algorithm allowlists, key types, and key usages are bound to the profile.
8. [ ] `kid` searches only within configured trust stores; arbitrary `jku`/`x5u` are never fetched.
9. [ ] Required claims, data types, timestamps, and profile-specific semantics are checked.
10. [ ] OIDC transactions validate `state`, `nonce`, `at_hash`/`c_hash` when required by the flow.
11. [ ] Authorization Codes are bound via PKCE when applicable.
12. [ ] Tenant, client, session, environment, and resource context are validated independently.
13. [ ] Nested JWTs are fully verified at every layer; `typ` is never confused with `cty`.
14. [ ] Tokens are accepted only at their designated endpoints; Refresh Tokens, Access Tokens, ID Tokens, and assertions are never interchangeable.
15. [ ] A verified context is constructed only after all required validations pass.
16. [ ] Negative tests cover validly signed tokens with the wrong profile, audience, or transaction.

## 18. Related Standards

- **RFC 8725 — JSON Web Token Best Current Practices:** Cross-JWT confusion, explicit typing, and mutually exclusive validation rules.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure, claims, and recipients.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** Access Token profile, `at+jwt` `typ`, and Resource Server rules.
- **OpenID Connect Core 1.0:** ID Token validation, `nonce`, audience, and flow-based artifact binding.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertions at the Token Endpoint.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof JWTs and request binding.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens for target resources/actors under policy.

**Principle to remember:** A JWT can have a completely valid signature and still belong to the wrong purpose or wrong transaction. Cross-JWT confusion is prevented via explicit profiles and mutually exclusive validation rules; token substitution is prevented via issuer, audience, tenant/session bindings, and transaction mechanisms such as `nonce`, `state`, PKCE, `at_hash`, or `c_hash` when applicable. Let the endpoint dictate which token is accepted, then fully verify the token against that exact contract.
