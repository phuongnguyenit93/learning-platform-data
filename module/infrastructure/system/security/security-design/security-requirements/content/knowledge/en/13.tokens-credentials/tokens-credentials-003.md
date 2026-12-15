# Token audience

## 1. What question does audience answer?

**Token audience** identifies the intended recipients for which a token is issued to be used. In JWTs, this information is typically represented by the `aud` claim.

A token with a valid signature only proves integrity and origin according to the verified mechanism. It does not prove the token is permitted to be used at the API currently receiving the request.

For example, the same authorization server issues tokens for:

- A billing API.
- A user administration API.
- A web application using OpenID Connect login.

If the administration API checks only signatures and expiration, it might accept a token intended for the billing API or a web application's login token. Audience is part of the boundary that helps prevent tokens from being used in the wrong place.

In security requirements specification, the question to answer is:

> Which resource identifiers does this recipient accept tokens for, from which issuers, under which profile, and how does it reject requests when the proper destination cannot be proven?

Audience does not replace business authorization, tenant checks, or protecting bearer tokens from theft. It constrains **where a token is accepted**, within a contract enforced jointly by the issuer and the recipient.

## 2. Distinguishing audience from related information

| Information | Core question | Example |
|---|---|---|
| Issuer — iss | Who issued the token? | System authorization server |
| Audience — aud | Which recipient is the token intended for? | Production billing API |
| Subject — sub | Which principal is the token about? | A user or an application per grant/profile |
| Client ID | Which client application participated in the token issuance flow? | Portal or integration application |
| Scope | Which access scopes are granted under the model? | invoices:read |
| Tenant / organization | Which organizational context is bound per the contract? | tenant-a |
| Token type / profile | Which purpose and validation rule set does this credential serve? | JWT access token, ID token |

Two APIs may both recognize a scope named `read`. Having that scope does not prove the token is intended for both APIs.

Similarly, a valid user may hold a token intended for API A without holding one intended for API B. A valid subject does not substitute for a valid audience.

Client ID and audience also have no default equality relationship. For an OIDC ID token, audience binds to the client receiving the login result. For an access token intended for an API, audience typically binds to the resource per profile. Token type must be considered, not just claim names.

## 3. Audience in JWT: data types and contracts

### 3.1. String or array of strings

JWT allows audience to be represented as a single string when there is one recipient, or as an array of strings:

```json
{
  "aud": "urn:example:api:billing:prod"
}
```

```json
{
  "aud": [
    "urn:example:api:billing:prod",
    "urn:example:api:reporting:prod"
  ]
}
```

Audience values are compared case-sensitively according to the claim semantics. Do not replace the check with substring searches, wildcards, or arbitrary URL normalization. See [RFC 7519, Section 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3).

A validator must verify the data type before use. For the system's profile, handling of empty strings, empty arrays, non-string elements, and duplicate entries must be specified.

For instance, do not coerce an object or number into a string and compare it against the audience configuration just for "easy compatibility."

### 3.2. Optional in the generic format does not mean skippable in an API

The generic JWT format does not mandate that all applications use the exact same claim set. A specific profile may require audience.

JWT access tokens per RFC 9068 require `aud` and require the resource server to validate that the token contains an audience matching the identifier it expects for itself. See [RFC 9068, Sections 2.2 and 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Therefore, for an API that adopts a profile requiring audience:

> A missing `aud` must result in rejection, never be interpreted as a token usable everywhere.

Do not extrapolate from the optionality of generic JWTs to skip checks required by the deployed profile.

### 3.3. Audience is an identifier, not implicitly a network address

Audience can be a logical identifier defined by contract. Even a URI in `aud` does not mean the server must make network calls to that URI or that tokens are automatically sent to that address.

For example, `urn:example:api:billing:prod` is a resource identifier, not a URL for downloading keys.

If using OAuth resource indicators, identifiers must satisfy that mechanism's rules. Do not assume every syntactically valid JWT audience value can be used verbatim as every other protocol parameter.

## 4. Threat model: valid signature in the wrong place

Suppose a system has two APIs that both trust authorization server AS:

```mermaid
flowchart LR
    AS[Authorization server]
    C[Client]
    A[Billing API]
    B[Admin API]
    AS -->|Token with aud for Billing API| C
    C -->|Present token| A
    C -. Present same token to wrong target .-> B
    A --> V[Verify matching audience and permissions]
    B --> D[Reject mismatched audience]
```

### 4.1. Cross-resource token reuse risk

If API B verifies the shared signing key but skips audience checking, a token for API A can be accepted at API B. Impact increases if both APIs share overlapping scope or role names with different meanings.

A less sensitive API could also be a place where tokens are exposed. Narrow audiences help restrict using that token at other resources, provided all recipients validate properly.

### 4.2. Confused deputy risk

A service that receives a client request and uses its own privileges to call another service can become an abused deputy.

Validating audience at ingress is necessary but insufficient. The service must also determine whether it is authorized to perform that downstream action on behalf of this principal.

For example, receiving a valid token for a reporting service does not implicitly allow the service to use administrative credentials to export all customer data.

### 4.3. Audience does not prevent all replay

A stolen bearer token with the correct audience can still be replayed against the very API it was issued for if other conditions remain valid.

Separate controls are required for token confidentiality, lifetime, revocation, and sender binding when the profile requires it. Do not describe audience as proof that the party presenting the token is the original client.

## 5. Resource identifiers and server-side configuration

### 5.1. Choose audiences along security boundaries

An illustrative catalog:

| Resource | Audience | Trusted issuer |
|---|---|---|
| Production billing API | urn:example:api:billing:prod | Production authorization server |
| Production reporting API | urn:example:api:reporting:prod | Production authorization server |
| Production admin API | urn:example:api:administration:prod | Authorization server approved for administration |
| Test billing API | urn:example:api:billing:test | Test authorization server |

Do not use a shared `all-services` audience across all APIs if the goal is to prevent tokens from crossing those boundaries.

Audiences do not necessarily map one-to-one with every endpoint or every instance. Multiple instances of the same logical resource may share an audience if they fall within the same defined trust boundary.

Conversely, assigning the same audience to two systems at different trust levels weakens isolation. Treat this as an impactful design decision, not merely naming.

### 5.2. Expected values must be determined by the recipient

The API must obtain its expected audience from managed configuration tied to the resource or route defined by the architecture.

Never take expected audience from:

- The `aud` declared by the token itself.
- Query parameters such as `expectedAudience`.
- Arbitrary client-sent headers.
- Uncontrolled `Host` or forwarded headers.
- A URL that the token asks the server to access.

Circular flaw:

```text
expectedAudience = decodedToken.aud
validateAudience(token, expectedAudience)
```

This only compares the token against itself and does not prove the token is meant for the API.

### 5.3. Sample configuration

```yaml
resourcePolicy:
  resourceId: billing-production
  trustedIssuer: https://authorization.example/production
  tokenProfile: RFC9068
  acceptedHeaderTypes:
    - at+jwt
    - application/at+jwt
  expectedAudience: urn:example:api:billing:prod
  audienceRequired: true
  audienceMatching: EXACT
  audienceCardinalityPolicy: SINGLE_RESOURCE
```

This is an illustrative policy description, not a framework schema.

`SINGLE_RESOURCE` in the example accepts one audience matching this resource, represented as a string or single-element array, and rejects multi-resource tokens. That is a restrictive policy of the hypothetical system, not a claim that all JWT profiles forbid multiple audiences.

Missing mandatory configuration must prevent the protected access path from operating in an audience-skipping mode. Startup may be blocked or routes disabled per architecture, rather than silently switching to a wildcard.

## 6. Audience validation inside a complete verifier

### 6.1. Do not merely decode claims

An illustrative payload:

```json
{
  "iss": "https://authorization.example/production",
  "sub": "person-17",
  "aud": "urn:example:api:billing:prod",
  "client_id": "finance-portal",
  "scope": "invoices:read",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "example-token-731"
}
```

This is illustrative data only, not a signed token and not a real credential. Timestamps serve to explain structure; test cases require a controlled clock.

Being able to read `aud` in JSON does not make it trustworthy. The verifier must validate the issuer, key, algorithm, token type, time bounds, and profile conditions before using claims as an authorization basis.

Unverified information may be used as a bounded hint to select a configuration from an allowlist, but must never create trust relationships, download arbitrary keys, or construct an authenticated principal.

### 6.2. Illustrative decision flow

```text
authorizeRequest(request, protectedResourcePolicy):
    require protectedResourcePolicy is configured

    token = extractTokenUsingApprovedMechanism(request)

    verifiedClaims = trustedTokenValidator.validate(
        token,
        issuer = protectedResourcePolicy.trustedIssuer,
        profile = protectedResourcePolicy.tokenProfile,
        allowedAlgorithms = approvedAlgorithmPolicy,
        requiredAudience = protectedResourcePolicy.expectedAudience,
        audiencePolicy = protectedResourcePolicy.audienceCardinalityPolicy,
        timePolicy = approvedTimePolicy
    )

    principal = resolvePrincipal(verifiedClaims)
    require principal is allowed in requested tenant
    require granted scope permits requested operation
    require object-level policy permits target resource

    execute authorized operation
```

This is pseudocode describing responsibilities, not a library API. Use libraries that support the proper profile; do not stitch together decoding and string comparisons into a homegrown cryptographic verifier.

Internal steps of the verifier may differ in ordering, but no authorization decision or business side effect may occur before all mandatory conditions pass.

### 6.3. Matching must be exact

Given expected audience:

```text
urn:example:api:billing:prod
```

Do not arbitrarily accept:

```text
urn:example:api:billing:prod:extra
urn:example:api:billing
URN:EXAMPLE:API:BILLING:PROD
```

Similarly, if the contract uses an HTTPS-style URI, do not arbitrarily strip trailing slashes, alter casing, or URL-decode and compare in a way inconsistent with the finalized profile and configuration.

If aliases must be supported, each exact value must be explicitly registered with a bounded lifetime. Prefix matching and wildcards are not safe substitutes for an audience migration plan.

## 7. Multiple audiences: define policy clearly

The JWT format permits an array of audiences, but does not decide every acceptance condition for the application.

A policy might allow multi-resource tokens when:

- The current API's identifier is in the array.
- The issuer is authorized to issue tokens under that profile.
- The remaining resources belong to an approved set.
- Permissions and scopes are not ambiguously interpreted across resources.
- The risk model accepts that the token can be used across multiple destinations.

Example:

```json
{
  "aud": [
    "urn:example:api:billing:prod",
    "urn:example:api:reporting:prod"
  ],
  "scope": "read"
}
```

It must be clear what `read` means for each resource. If the applicable permissions cannot be determined unambiguously, do not default to the broadest interpretation.

Some systems require only that the current audience be present in the set per profile; others enforce a stricter policy such as the example's `SINGLE_RESOURCE`. Specifications must distinguish protocol requirements from additional policies to avoid testing against two conflicting interpretations.

Multi-audience tokens also widen the number of recipients receiving the same credential. Do not assume this is the optimal choice merely to reduce token-request round trips.

## 8. Access tokens, ID tokens, and opaque tokens

### 8.1. OIDC ID tokens

In OIDC, an ID token delivers authentication results to the relying party. The client must verify the audience includes the appropriate client ID per OIDC rules; multi-audience cases also carry rules regarding authorized parties.

Do not apply API access token rules to conclude every ID token must carry the API URL as its audience. See [OpenID Connect Core, ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

An API must also never accept an ID token in place of an access token merely because of:

- Same issuer.
- Same JWT format.
- Presence of `sub` and `exp`.
- Valid signature.

A rule set distinguishing token purpose is required, not audience alone. Under the RFC 9068 profile, checking the JWT `typ` header per profile is part of making that distinction.

### 8.2. Opaque access tokens

An opaque token does not necessarily contain an `aud` value that an API can read locally. Intended recipients can be determined via introspection or authoritative metadata.

An illustrative response:

```json
{
  "active": true,
  "aud": "urn:example:api:billing:prod",
  "scope": "invoices:read",
  "client_id": "finance-portal"
}
```

RFC 7662 defines introspection metadata, in which `aud` is an optional field in the generic protocol. See [RFC 7662, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2).

Therefore, if an internal profile requires `aud` in the response, its absence must result in rejection. If an alternative model relies on introspection decisions scoped per resource server, the contract must explicitly document the proof that the token is usable for the exact querying resource.

Never assume `active=true` from a shared verification service suffices for every API.

Introspection endpoints, caller authentication mechanisms, and cache staleness limits must be configured from trusted sources. Never select endpoints from URLs supplied by an unverified token or request.

## 9. Issuing tokens for the right resources

Validation at the resource server is only half the contract. The authorization server also needs an issuance policy.

### 9.1. Client requesting a resource does not mean it is granted

A client may request a token for a specific resource, but the authorization server must verify the client, grant, consented permissions, and target resource.

A sample requirement:

> The authorization server must only issue tokens whose audience belongs to the set of resources permitted for the current client and grant. Requests for unsupported or unauthorized audiences must be rejected.

Do not let clients specify arbitrary audiences and sign any value without policy evaluation.

### 9.2. Resource indicators and proprietary parameters

RFC 8707 defines the `resource` parameter for clients to indicate target resources they wish to access. Vendor-specific audience parameters do not automatically become standard parameters for all OAuth servers.

When using resource indicators, requests must satisfy the RFC's syntax and rules, and the resulting token's actual values must be validated against the profile. See [RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html).

Scopes and resources must be evaluated together. Do not permit requesting a token with a valid audience while carrying an administrative scope outside the client's or user's permissions.

Clients should use tokens per the issuance contract rather than relying on decoding access tokens to drive the entire flow; switching to opaque tokens should not break server-side security boundaries.

## 10. Gateways and inter-service calls

### 10.1. Gateways do not automatically make tokens valid for every downstream

Suppose a token is intended for an API gateway and the gateway calls the billing service. Different designs exist:

- The gateway and service belong to the same defined logical resource, sharing an audience and using a protected identity-propagation path.
- The gateway accepts tokens for its ingress and obtains a separate downstream token specifically for the billing service.
- The gateway enforces centralized controls; downstream accepts requests only over an authenticated channel with an explicit internal identity contract.

Never mix these three models by arbitrarily forwarding tokens while disabling audience validation downstream.

If trusting gateway-added identity headers, direct paths bypassing the gateway must be blocked and clients must be prevented from spoofing authoritative headers. That is another authentication boundary that must be specified.

### 10.2. Downstream tokens need least privilege

A design using token exchange must specify:

- Which services are authorized to request token exchanges.
- How user identity, actor, or delegation is represented.
- Which downstream audiences are permitted.
- Which scopes and lifetimes are preserved or narrowed by policy.
- Revocation and audit conditions.

The token exchange protocol is described in [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html). Supporting the protocol does not automatically settle all delegation policies.

Do not use a broadly privileged service-to-service token to execute all user requests while skipping that user's permission checks. A valid audience still does not solve confused deputy issues if delegation logic is flawed.

## 11. Audience is not automatically a tenant or environment boundary

An API may share one audience across multiple tenants. In that case, a token with the right audience still requires checking membership and permissions on the target tenant.

For example:

> Tokens intended for the production billing API may only be used to access invoices within tenants the principal is authorized to access. A valid audience does not permit arbitrarily swapping tenant IDs to read other data.

For test and production environments, issuers, keys, and audiences must be defined along desired boundaries. If the same issuer and same audience are accepted in both environments, you must not claim audience is providing environment isolation.

A new region may share an audience with an existing region if they represent the same logical resource and trust policy. Otherwise, separate identifiers and contracts must be chosen. Do not infer isolation merely from a region name in a URL.

## 12. Verifiable requirement set

| ID | Requirement | Observable condition |
|---|---|---|
| AUD-01 | Every resource server must have a server-configured issuer, profile, and expected audience | Missing configuration never leads to skipping validation |
| AUD-02 | Audience must be checked strictly per the chosen data type and policy | Wrong target, missing value, or wrong type are all handled per spec |
| AUD-03 | Claims may only be used for authorization after the token passes all mandatory validation | No business side effects from unverified tokens |
| AUD-04 | Scope, tenant, and object permissions must be checked independently of audience | Right-target tokens lacking permissions cannot access resources |
| AUD-05 | APIs must distinguish access tokens from credentials meant for other purposes | ID tokens cannot be used in place of access tokens |
| AUD-06 | All protected access paths must enforce the same or an approved equivalent contract | No endpoints or internal paths bypass validation |
| AUD-07 | Token issuance and exchange must constrain target resources per policy | Clients cannot arbitrarily select unauthorized audiences |
| AUD-08 | Audience changes or aliases must have deadlines, versioning, and retirement plans | Legacy aliases are removed on schedule |
| AUD-09 | Validation errors must deny access and emit evidence without leaking tokens | Reason codes emitted; raw credentials not logged |

AUD-08 is particularly critical during migrations. If temporarily accepting both old and new audiences, you must specify which set, for how long, and which callers still use the old audience. Never allow compatibility lists to expand indefinitely.

## 13. Testing audience at the proper layer

### 13.1. Wrong-audience tokens must still satisfy all other conditions

A meaningful test case requires a token validly signed by a trusted test issuer, unexpired, matching the profile, yet intended for a different resource.

If you merely edit `aud` in the payload without re-signing, the system may reject it for an invalid signature. That result does not prove audience validation is working.

Similarly, an expired token is poor evidence for a case specifically testing audience mismatch.

Use authorized test-environment issuers and keys; never extract or forge production credentials.

### 13.2. Acceptance matrix

| Scenario | Expected outcome |
|---|---|
| Valid issuer, signature, profile, lifetime, and audience; sufficient permissions | Allow action within business constraints |
| Same conditions except audience belongs to another API | Reject for wrong target |
| Missing `aud` in a profile requiring `aud` | Reject |
| `aud` is a number, object, or array with invalid element types | Reject per policy |
| Audience contains expected audience only as a substring | Reject |
| Different casing or trailing slash outside registered aliases | Reject |
| Multi-audience token under `SINGLE_RESOURCE` policy | Reject per additional policy |
| Multi-audience token under a profile permitting multiple audiences | Accept only if all conditions of that policy pass |
| Right `aud` but untrusted issuer | Reject |
| Right `aud` but invalid signature or disallowed algorithm | Reject |
| Validly signed ID token sent to an access token API | Reject per profile |
| Right `aud` but missing scope | Disallow action requiring that scope |
| Right `aud` and scope but wrong tenant | Do not access target tenant data |
| Client modifies headers or query params to select a different expected audience | Does not alter trust configuration |
| Introspection `active=true` but missing mandatory recipient proof | Reject per contract |
| Direct downstream call using a gateway-only token | Does not bypass designed boundaries |
| Audience alias past transition period | No longer accepted |
| Validator or configuration fails | Does not silently fall back to skipping audience validation |

These cases serve as criteria for implementation and acceptance; authoring documentation does not prove a concrete system satisfies them.

### 13.3. Evidence and error responses

Audit logs may record:

```yaml
eventType: TOKEN_VALIDATION_DENIED
resourceId: billing-production
reasonCode: AUDIENCE_MISMATCH
validationProfile: RFC9068
policyVersion: 4
correlationId: request-915
```

Never log raw tokens or full `Authorization` headers. Received audience values are also untrusted data when a token fails verification; if logged for investigation, they must be size-bounded, safely handled, and avoid unnecessary metadata leakage.

External responses use the chosen protocol's error mechanism; there is no need to expose full internal audience lists or key details. Internal evidence should suffice to distinguish audience mismatch from signature, expiration, or scope errors so incidents are not misdiagnosed by disabling the validator.

## 14. Design conclusion

Audience adds a critical condition to the token contract: which recipient this credential is intended for. That condition only holds value when the issuer grants within proper scope, the API knows its own identifier, and every ingress point enforces the check.

An accepted token must simultaneously have the right origin, right type, right target, active validity, and sufficient permissions for the specific operation. A valid signature or matching scope cannot substitute for any of those conditions.
