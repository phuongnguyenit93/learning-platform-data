# Checking iss, aud, sub, and Required Claims

## 1. Claims Have Trusted Meaning Only After Cryptographic Verification

A JWT payload typically contains a set of **claims**: assertions about the issuer, subject, recipient, timestamps, permissions, or token context. Common names include **iss**, **sub**, **aud**, **exp**, **nbf**, **iat**, and **jti**.

Claims are JSON data. Before the JWS signature or JWE protection is successfully verified, a sender can craft or alter any of these values. Therefore, reading an iss claim does not prove the token came from that issuer; reading sub does not prove that user logged in; reading aud does not prove the token was issued for the receiving API.

The proper process has two layers:

- **Cryptographic verification:** verify the signature/MAC or authenticated decryption against trusted policy.
- **Claims validation:** verify issuer, audience, subject, time bounds, data types, presence of required claims, and token-profile-specific constraints.

Only when both layers pass does the system construct a verified identity/claims context for the authorization step to consume. A valid signature does not replace claims validation; plausible-looking claims do not replace a signature.

This content belongs to the Security - JSON Web Token (JWT) module and applies across all languages and platforms, independent of Java or Spring Security.

## 2. Registered Claims vs. Profile-Specific Claims

RFC 7519 defines registered claim names. Some key claims:

| Claim | Meaning | Data type per JWT |
| --- | --- | --- |
| **iss** | Issuer: the party that issued the token | StringOrURI |
| **sub** | Subject: the entity the token speaks about | StringOrURI |
| **aud** | Audience: intended recipient(s) of the token | A StringOrURI or array of StringOrURIs |
| **exp** | Expiration Time: when the token expires | NumericDate |
| **nbf** | Not Before: when the token begins to be valid | NumericDate |
| **iat** | Issued At: when the token was issued | NumericDate |
| **jti** | JWT ID: unique token identifier | String distinguishing the token |

A common misconception: RFC 7519 defines these claims but does not require all of them to appear in every JWT. Issuer, subject, audience, timestamps, or token ID may be optional at the general JWT level. **The token profile and application contract** specify which claims are mandatory, their data types, interpretation, and acceptance criteria.

For example:

- An access token per RFC 9068 has a dedicated set of required claims, including iss, exp, aud, sub, client_id, iat, and jti.
- An OpenID Connect ID token has dedicated rules for iss, sub, aud, exp, iat, and flow conditions such as nonce.
- An internal JWT may require tenant_id, service_id, or domain-specific business claims per inter-service contract.

Never take a single list of claims and apply it to all JWT types. Select the profile first, then check that exact profile's contract.

## 3. Verifying Issuer (iss)

The **iss** claim identifies the party that issued the token. It is one of the most important trust boundaries when a system involves multiple authorization servers or token issuers.

### 3.1. Exact Matching Against Trusted Issuers

The recipient needs a list of allowed issuers from trusted configuration. After signature or cryptographic protection verification, the iss claim must exactly match the issuer selected by policy.

Do not:

- Accept an issuer merely because its URL shares a domain or prefix.
- Speculatively strip trailing slashes, change case, drop ports, or normalize URLs.
- Use an unverified issuer to synthesize a JWKS URL or auto-register a new issuer.
- Merely check that iss exists without checking whether it belongs to the endpoint's trusted list.

Under the JWT model, StringOrURI comparisons are case-sensitive without arbitrary URL canonicalization. Therefore, if policy registers a specific issuer, the recipient must apply the profile's exact matching rules rather than collapsing similar-looking values together.

For example, if policy trusts issuer:

~~~text
https://identity.example.org/
~~~

The following values are not automatically equivalent:

~~~text
https://identity.example.org
https://IDENTITY.example.org/
https://identity.example.org:443/
https://identity.example.org/tenant-a
~~~

Accept only the exact value registered per contract. Never assume differences in trailing slashes, host casing, ports, or paths are insignificant.

### 3.2. Multi-Issuer Systems

If an endpoint accepts multiple issuers, map each permitted issuer to its own policy and key source. An unverified iss may be used as a **lookup hint** inside a fixed registry, provided:

1. Search only within the list of issuers already registered for the current endpoint/tenant/client context.
2. Never use that value to contact arbitrary URLs or auto-discover new issuers.
3. Select the exact JWKS/key store bound to the looked-up issuer.
4. Verify the signature using a key from that exact key store.
5. After verification, re-match the iss claim against the policy's issuer.

Do not look up kid in a global key store merely because issuers reuse kid names. Key caches must be keyed by issuer and JWKS source.

### 3.3. Who Is the Issuer in a Trust System?

The issuer is the entity responsible for minting tokens under the contract. In OAuth/OIDC, the issuer is typically the authorization server or OpenID Provider. In internal systems, the issuer may be a registered token-issuing service.

Do not confuse issuer with:

- **Client:** the application requesting or receiving the token.
- **Subject:** the principal the token speaks about.
- **Audience:** the resource server or token recipient.
- **Tenant:** the data/customer partition the token may be bound to.

These roles can be related but are not interchangeable.

## 4. Verifying Audience (aud)

The **aud** claim indicates the recipients for whom the token was issued. For access tokens, the audience typically represents the resource server or resource permitted to consume the token.

### 4.1. Checking the Exact Audience of the Receiving Service

Each API must know the audience identifier representing itself. After cryptographic verification, the token must carry an audience matching the resource server receiving the request.

The aud claim may be:

- A single StringOrURI string.
- An array of StringOrURI strings.

If policy requires audience https://api.example.org/invoices, the recipient accepts only when that value exactly matches aud or is an exact element of the aud array. Never use substring, prefix, suffix, or broad domain matching.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "aud": [
    "https://api.example.org/invoices",
    "https://api.example.org/reports"
  ]
}
~~~

The token above may be used at the invoices API or the reports API if their respective policies allow it and all other checks pass. It is not automatically valid at the profile API.

### 4.2. Never Skip Audience Even When the Signature Is Valid

An issuer can mint tokens for many resource servers. If API A verifies only the signature and issuer while ignoring aud, a token intended for API B could be accepted at API A.

This is **audience confusion**. To prevent it:

- Each resource server defines its own audience.
- Policy explicitly specifies the required audience.
- Tokens with missing, mistyped, or non-matching aud must be rejected.
- Do not accept all audiences from an issuer simply because they share an issuing source.
- Do not use an OIDC client audience in place of an API audience.

### 4.3. Multiple Audiences and Authorized Party

A JWT may carry multiple audiences if issued for multiple recipients per profile. However, multiple audiences heighten the need to verify who is authorized to use the token in the current context.

In OpenID Connect, the **azp** (authorized party) claim has dedicated rules identifying the authorized client when applicable, especially when an ID token has multiple audiences. Do not apply azp as a universal mandatory claim for every JWT; check it only per the OIDC profile.

For OAuth-profile access tokens, follow RFC 9068 and the resource server contract strictly. Do not arbitrarily treat azp, client_id, and aud as interchangeable.

## 5. Verifying Subject (sub)

The **sub** claim identifies the principal the token speaks about within the issuer's scope. The subject may be an end user, client, service account, or another entity depending on token type and profile.

### 5.1. Do Not Assume sub Is Always a User

In user login flows, sub typically identifies a user. In client credentials flows or service-to-service communication, sub may identify a client or workload. Applications must interpret sub according to the issuer and token profile.

Do not:

- Assume every sub is a username or email.
- Use email as a stable identifier if the issuer does not guarantee stability.
- Perform case conversion or normalization on sub.
- Assume two tokens with the same sub from two different issuers refer to the same principal.

### 5.2. Subject Identifiers Should Be Scoped by Issuer

In multi-issuer systems, identical sub strings can be issued by different issuers. Therefore, internal identity keys usually need to combine **iss + sub** or use a verified identity mapping.

Example:

| iss | sub | Meaning |
| --- | --- | --- |
| https://identity-a.example/ | user-123 | Principal user-123 in issuer A's domain |
| https://identity-b.example/ | user-123 | Principal user-123 in issuer B's domain |

Do not treat both rows as the same person merely because sub matches. A dedicated identity-linking workflow is required if business logic needs to merge two identities.

### 5.3. Checking sub

If the profile requires sub:

- The claim must be present.
- The value must have StringOrURI type per JWT and meet specific profile/length constraints.
- Reject null, object, array, or empty string if disallowed by contract.
- If the application uses sub to look up a record, verify the principal exists and has an active/appropriate status within the corresponding issuer domain.

Do not turn syntactically valid sub into an access permission decision. Subject identifies who/what the token refers to; authorization decides what that principal may do.

## 6. Verifying Time Claims

Time claims directly govern token acceptability:

| Claim | Typical condition applied | Notes |
| --- | --- | --- |
| **exp** | Token must be used before expiration | At now >= exp, token is invalid under zero-leeway rules |
| **nbf** | Token may only be used from nbf onward | At now < nbf, token is not yet valid |
| **iat** | Issuance time must be reasonable; may enforce max token age | iat alone does not expire a token |

These values use **NumericDate**: seconds since the Unix epoch per RFC 7519, optionally with fractional parts. Do not interpret them as milliseconds or coerce strings to numbers.

For example, policy may require:

~~~yaml
timeValidation:
  requireExp: true
  requireIat: true
  maxTokenAgeSeconds: 900
  clockSkewSeconds: 60
~~~

This is an illustrative policy. RFC 7519 does not require every JWT to include exp, nbf, or iat; the profile/application decides which claims are mandatory.

### 6.1. Checking exp and nbf

Without clock skew:

- Reject if **now >= exp**.
- Reject if **now < nbf**.

If policy permits clock skew, relax boundaries only within a small, uniform, explicitly configured window. Never use large leeway to turn long-expired tokens into valid ones or accept tokens far ahead of their start time.

### 6.2. Checking iat and Maximum Age

iat is when the token was minted. Checks may include:

- iat is not too far in the future relative to the trusted clock.
- now - iat does not exceed max token age if configured by policy.
- exp is not earlier than iat if the profile requires sensible temporal ordering.
- Duration exp - iat does not exceed maximum lifetime if defined by the system.

Do not treat iat as proof that a token is still valid. A token with an old iat and a far-future exp must still be rejected if it exceeds maxTokenAgeSeconds.

## 7. Verifying Profile-Required Claims

### 7.1. Distinguishing Standard Claims from Required Claims

A claim can be defined in an RFC yet remain optional at the general JWT level. For instance, RFC 7519 defines iss, sub, aud, exp, nbf, iat, and jti without requiring all of them in every token.

Policy should specify clearly:

| Policy attribute | Question |
| --- | --- |
| Required | Which claims must be present? |
| Type | Must the value be string, number, array, or object? |
| Format | Are there length, format, or value-range constraints? |
| Semantics | What does the claim mean in this profile? |
| Relationship | Are there inter-claim constraints, e.g., exp > iat? |
| Context binding | Which endpoint, tenant, client, or resource must the claim match? |
| Unknown claims | Should unrecognized extension claims be ignored or rejected per profile? |

Do not merely check whether a claim exists. A present claim with the wrong type, out-of-range value, or mismatched context must still be rejected.

### 7.2. Example: RFC 9068 Access Token

RFC 9068 defines the JWT Profile for OAuth 2.0 Access Tokens. This profile requires claims such as:

- **iss:** authorization server issuer.
- **exp:** expiration time.
- **aud:** receiving resource server or resource.
- **sub:** token subject.
- **client_id:** client that requested the token.
- **iat:** issuance time.
- **jti:** token identifier.

The profile also specifies typ as at+jwt in the JOSE header and other access token validation conditions. Resource servers must enforce this profile strictly—do not infer that any JWT possessing these claims is an access token.

### 7.3. Example: OpenID Connect ID Token

OpenID Connect Core requires core claims in ID tokens such as iss, sub, aud, exp, and iat, plus additional conditions depending on the authentication flow. For example, if a request included a nonce, the client must verify nonce in the ID token; when multiple audiences appear, OIDC azp rules apply.

This is a dedicated ID token profile. Resource servers must not take the OIDC claims list and apply it in place of access-token validation.

### 7.4. Application-Specific Claims

Applications may define extension claims such as tenant_id, roles, permissions, department, or service_id. Document:

- Who is authorized to issue the claim.
- Data type and schema.
- Scope of applicability.
- How to handle missing or unexpected values.
- Whether the claim may drive authorization or is strictly informational/reference.

Never trust an arbitrary permission claim simply because it is named admin, role, or permissions. Use it only when the issuer, token profile, and authorization policy explicitly define its meaning, scope, and lifecycle.

## 8. Checking Data Types and Claim Structure

The Claims Set is a JSON object. Even after cryptographic verification, the parser must enforce schema rules:

| Claim | Typically required type | Errors to reject |
| --- | --- | --- |
| iss | StringOrURI | null, number, object, or array |
| sub | StringOrURI | null, object, array, or out-of-contract type |
| aud | StringOrURI or array of StringOrURI | object, number, or array containing non-string elements |
| exp, nbf, iat | NumericDate/JSON number | numeric strings, booleans, objects, overflowing or invalid values |
| jti | String | object/array or string exceeding profile limits |
| scope per OAuth profile | String per profile rules | array/object if profile requires a string |
| custom roles/permissions | Per defined schema | Wrong type, out-of-list values, or oversized structure |

Example of a mistyped payload:

~~~json
{
  "iss": 123,
  "sub": {"user": "u-1"},
  "aud": ["https://api.example.org/invoices", 42],
  "exp": "1893456000"
}
~~~

This JSON may parse syntactically yet violate claim data types. The verifier must reject it rather than coercing types to proceed.

Avoid loose type coercion—for instance, converting `"true"` to a boolean, numeric strings to NumericDate, or objects to a subject name. Type coercion can cause different components to interpret the same token differently.

## 9. Claim Name Collisions and Extension Claims

JWT defines registered claims, public claim names, and private claim names. When defining custom claims:

- Avoid reusing registered claim names with different meanings.
- Use controlled URIs/namespaces when public claim names require collision avoidance.
- Define clear schemas and semantics between the issuer and recipients.
- Do not let two services interpret the same claim name with two different types or meanings.
- Reject duplicate JSON member names so different parsers do not pick first vs. last values.

A system may ignore unrecognized extension claims if the profile allows, but must always verify required claims and security-relevant claims. If the profile mandates a claim-name allowlist, reject out-of-list claims per contract.

## 10. Relationship Between Claims and Authorization Decisions

Claims validation produces a grounded context of issuer, subject, audience, time, and token attributes. It is input to authorization, not the complete authorization decision.

For example:

- A token with scope invoice:read does not necessarily grant read access to every invoice.
- A subject with tenant_id = tenant-blue does not prove the request is accessing a resource belonging to that tenant.
- A role = admin claim is meaningful only if the issuer and profile define that role and the application policy allows using it.
- A valid token for a locked account or transferred resource may still be denied based on current state.

Keep the flow separated:

1. Verify signature/authenticated decryption.
2. Verify claims and token profile.
3. Build ValidatedTokenContext from verified values.
4. Check permissions on action, resource, tenant, and current business state.
5. Allow or deny the operation.

Never allow business code to re-parse the raw payload and consume a claim bypassing what the validator checked.

## 11. Example Policy and Verification Results

Suppose the invoices API accepts only RFC 9068 access tokens:

~~~yaml
accessTokenValidation:
  issuer: https://identity.example.org/
  audience: https://api.example.org/invoices
  typ: at+jwt
  requiredClaims:
    - iss
    - exp
    - aud
    - sub
    - client_id
    - iat
    - jti
  maxTokenAgeSeconds: 900
  clockSkewSeconds: 60
~~~

Values are illustrative. Real policies must also define algorithm allowlists, trusted JWKS, data types, scopes, and other RFC 9068 conditions.

| Scenario | Outcome | Reason |
| --- | --- | --- |
| Valid signature, right iss, aud contains invoices API, valid required claims | Proceed to permission check | Token passed validation policy |
| Right iss, but aud is profile API | Reject | Token intended for another resource server |
| Right aud, but untrusted iss | Reject | Wrong issuer |
| Right iss/aud, but sub missing | Reject per RFC 9068 policy | Missing required claim |
| sub is an object instead of string | Reject | Wrong data type |
| exp is a numeric string | Reject | NumericDate must be a JSON number |
| exp passed beyond leeway | Reject | Token expired |
| iat far in the future | Reject | Unreasonable issuance time |
| Duplicate jti in anti-replay flow | Reject per anti-replay policy | Token/assertion already consumed |
| Valid claims, but scope lacks invoice:read | Deny operation | Valid token, insufficient permissions |

## 12. Pseudocode for Claims Validation

The pseudocode illustrates checks performed after the library succeeds in cryptographic verification:

~~~text
function validateVerifiedClaims(claims, header, policy, now):
    require claims is a JSON object
    require requiredClaimsArePresent(claims, policy.requiredClaims)
    require claims.iss is a valid StringOrURI
    require claims.iss exactly equals policy.trustedIssuer

    require claims.aud is a StringOrURI or array of StringOrURI
    require policy.expectedAudience is present in claims.aud

    require claims.sub is a valid StringOrURI when required by policy
    require claims.exp is a valid NumericDate when required by policy
    require claims.iat is a valid NumericDate when required by policy
    require claims.nbf is a valid NumericDate when present or required

    if claims.exp exists:
        require now < claims.exp + policy.clockSkew
    if claims.nbf exists:
        require now + policy.clockSkew >= claims.nbf
    if claims.iat exists:
        require claims.iat <= now + policy.clockSkew
        require now - claims.iat <= policy.maxTokenAge when configured

    require claimTypesMatchProfile(claims, policy)
    require profileSpecificRulesPass(claims, header, policy)
    require tenantAndClientBindingsPass(claims, policy)

    return ValidatedTokenContext(
        issuer = claims.iss,
        subject = claims.sub,
        audience = claims.aud,
        claims = claims,
        policyId = policy.id
    )
~~~

In the pseudocode, time rules with leeway are illustrative; implementations must enforce one consistent definition for exp/nbf/iat and test boundary cases. Never use claims before the library succeeds in cryptographic verification.

## 13. Common Mistakes

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Checking only signature | Tokens with valid signature but wrong issuer/audience are accepted | Verify claims per policy |
| Matching iss by prefix or domain | Accepting forged or unintended issuers | Exact matching per contract |
| Ignoring aud | Token intended for another API accepted at current API | Dedicated audience per resource server |
| Using sub alone as global ID | Subject collision across issuers | Combine issuer + subject or verified mapping |
| Assuming sub is always a user | Wrong when token represents client/workload | Interpret per profile |
| Checking only claim presence | Wrong type or nonsensical values slip through | Verify schema and semantics |
| Coercing strings to numbers/booleans | Parsers interpret differently | Reject mistyped claims |
| Treating all standard claims as mandatory | Falsely rejecting valid tokens outside that profile | Pick required claims per profile |
| Treating iat as expiration time | Stale or future tokens mishandled | Check exp and max age separately |
| Using role/scope claim directly to grant access | Bypassing authorization boundaries | Verify permissions per resource and policy |

## 14. Testing Claims and Profile Boundaries

| Group | Test cases |
| --- | --- |
| Issuer | Right, wrong, lookalike, differing slash/port/case, unregistered issuer |
| Audience | Valid string, array containing right audience, other API's audience, missing aud, wrong type, non-string element |
| Subject | Valid sub, missing, empty, wrong type, same sub across two issuers |
| Required claims | Missing each required claim, null claim, wrong type, out-of-profile claim |
| Time | exp at boundary, expired, future nbf, future iat, max age exceeded |
| Profile | Access token with right typ/aud, ID token sent to API, assertion sent to wrong endpoint |
| Extension claims | Tenant mismatch, mistyped scope, unknown role, claim name collision |
| Cryptography | Valid claims with invalid signature; valid signature with invalid claims |
| Authorization | Valid token lacking permission for specific action/resource |

Use a fixed clock in tests to verify exp, nbf, iat, and clock skew precisely. With multi-issuer setups, verify that identical sub values across two issuers do not accidentally merge identities.

## 15. Deployment Checklist

1. [ ] Claims are verified only after JWS/JWE cryptographic verification succeeds.
2. [ ] Policy defines permitted issuers and iss must match exactly.
3. [ ] Audience is configured specifically per resource server; both string and array forms are handled properly.
4. [ ] No substring or domain-prefix matching is used for iss or aud.
5. [ ] Subject is interpreted per profile; internal identity keys are scoped to issuer where needed.
6. [ ] Required claims are chosen per token profile rather than one global list.
7. [ ] Every claim is validated for data type, value range, and relationships with other claims.
8. [ ] exp, nbf, and iat use NumericDate in seconds; small clock skew and max token age are checked if configured.
9. [ ] OIDC ID tokens, OAuth access tokens, and assertions have separate validators.
10. [ ] Extension claims have documented schemas, namespaces, and semantics.
11. [ ] Verified claims only establish context; authorization still checks action and resource.
12. [ ] Negative tests cover issuer/audience mismatch, missing claims, wrong types, and time boundaries.
13. [ ] Tokens and sensitive claims are never logged.

## 16. Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** registered claims, StringOrURI, NumericDate, and JWT Claims Set.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/audience verification and preventing cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** required claims, typ, and validation rules for JWT access tokens.
- **OpenID Connect Core 1.0:** ID token, iss, sub, aud, exp, iat, nonce, and azp.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** claims and rules for JWT assertions.

**Core principle:** iss answers who issued it, aud answers whom it is intended for, and sub answers which principal it refers to. Time claims and required claims must be checked strictly per profile. Only after cryptographic proof and all claims validation succeed may the system construct a trusted context for the authorization step.
