# Dedicated Audience per API and Preventing Cross-Service Token Abuse

## 1. Why does each API need its own audience?

In OAuth 2.0, an Access Token is issued for a client to access one or more resources under an authorization grant. When multiple APIs trust the same Authorization Server, a valid signature and a matching issuer are still not enough for an API to accept a token. The API must also verify whether the token was issued for that exact resource.

The **aud (audience)** claim of a JWT specifies the intended recipient to which the token is directed. An API should only accept tokens whose audience matches its own resource identifier. If an invoice API accepts every token signed by the same Identity Provider without checking the audience, a token intended for a profile API, a reporting API, or another client can be misused.

This is a form of **audience confusion** or **cross-service token use**: a credential valid in context A is used in context B. Consequences can include bypassing service boundaries, reading out-of-scope data, or calling an API with a token holding permissions granted for a different resource.

Design principles:

- Each Resource Server has one or more explicitly configured audience identifiers.
- The Authorization Server issues tokens with audiences restricted to the resources the client is permitted to access.
- The API checks the audience after verifying cryptographic evidence and the token profile.
- Never treat issuer, `client_id`, `scope`, or a valid signature as a substitute for audience.
- When one service needs to call another service, clearly determine which token is intended for the receiving service.

This content belongs to the Security - JSON Web Token (JWT) module, Service Boundaries chapter. Its scope is general OAuth/JWT Security, independent of Java, Spring Security, or any specific framework.

## 2. What is audience in JWT?

RFC 7519 defines the **aud** claim to identify the recipients that the JWT is intended for. Its value can be:

- A **StringOrURI**.
- An array of **StringOrURI** values.

If a JWT contains an audience, the recipient must identify itself in the `aud` value. If not, the token must be rejected for that recipient.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://api.example.org/invoices",
  "exp": 1893456900
}
~~~

The token above is intended for the invoice API identified by `https://api.example.org/invoices`. The profile API must not accept this token simply because it also trusts the issuer `https://identity.example.org/`.

### 2.1. Audience is a resource identifier, not necessarily a request URL

Audience is often represented as a URI, but it is an **identifier** agreed upon by contract between the Authorization Server and the Resource Server. It does not necessarily have to be the URL of a reachable HTTP endpoint.

Examples:

~~~text
https://api.example.org/invoices
urn:example:resource:invoice-api
api://invoice-service
~~~

The values above are illustrative only. An organization should choose a stable, unique convention configured consistently on both the issuer and the resource server.

Avoid using individual route URLs such as `/invoices/123`, because audience identifies the resource/API, whereas permissions for specific routes and objects are checked during authorization.

Do not fetch URLs or perform discovery just because `aud` contains a URI. Audience is identification data, not an instruction to fetch resources or retrieve keys.

### 2.2. Exact audience matching

`StringOrURI` values in JWT are compared case-sensitively without arbitrary URL canonicalization. If policy configures:

~~~text
https://api.example.org/invoices
~~~

do not automatically treat the following values as equivalent:

~~~text
https://api.example.org/invoices/
https://API.example.org/invoices
https://api.example.org:443/invoices
https://api.example.org
~~~

Do not use substring checks, prefix matching, or domain-only matching. The API needs to match against the exact registered identifier. If an organization wants to change an identifier, it must update configurations and issue tokens through a compatible migration process.

## 3. Distinguishing aud from iss, sub, client_id, and scope

These claims describe different roles:

| Claim/attribute | Meaning | Example |
| --- | --- | --- |
| **iss** | Token issuer | Authorization Server |
| **sub** | Subject the token refers to | User or workload |
| **aud** | Intended Resource Server/recipient | Invoice API |
| **client_id** | OAuth client that requested the token | `web-portal` |
| **scope** | Scope of permissions granted under the authorization grant | `invoice:read` |
| **azp** | Authorized party under OpenID Connect in applicable contexts | Authorized OIDC client |

Do not substitute other fields for audience:

- A valid issuer only proves the token came from a trusted issuer; an issuer can issue tokens for many APIs.
- Client ID identifies the application requesting the token, not the API permitted to receive the token.
- Scope describes permissions, not the resource receiving the token.
- Subject identifies the principal, not where the token is used.
- `azp` has its own rules in OpenID Connect; do not use it in place of `aud` for Access Tokens.

For example, the client `web-portal` might be granted `invoice:read` for the invoice API. The token needs the invoice API's audience. Another client might also have a scope of the same name but a different audience; scope does not make two resources identical.

## 4. Designing dedicated audiences per API

Suppose a system has three Resource Servers:

| API | Audience identifier |
| --- | --- |
| Invoice API | `https://api.example.org/invoices` |
| Profile API | `https://api.example.org/profiles` |
| Reporting API | `https://api.example.org/reports` |

The Authorization Server issues tokens according to the resources the client requests and is permitted to access. Each API accepts only the audience configured for it.

~~~mermaid
flowchart TD
    C["Client"] --> AS["Authorization Server"]
    AS -->|"Token aud=invoices"| TI["Client holds invoice token"]
    AS -->|"Token aud=profiles"| TP["Client holds profile token"]
    TI -->|"Sent to"| I["Invoice API"]
    TP -->|"Sent to"| P["Profile API"]
    TP -.->|"If profile token sent by mistake"| I
    I --> X["Reject: audience mismatch"]
    P --> Y["Proceed with validation if other checks pass"]
~~~

The diagram illustrates the separation principle. In practice, the client only receives tokens for resources permitted by the grant, client, and policy; the client cannot arbitrarily set audiences to expand permissions.

### 4.1. An API can have multiple endpoints

Audience typically represents an entire Resource Server or a jointly managed group of resources. Endpoints within the API can share the same audience while still checking scope, role, ownership, tenant, and business conditions.

Example:

- `GET /invoices/123` requires `invoice:read` and permission to read invoice 123.
- `POST /invoices` requires `invoice:create`.
- `DELETE /invoices/123` requires delete permission and corresponding business conditions.

A token with the Invoice API's `aud` only crosses the **correct Resource Server** boundary. It does not automatically grant permission for every endpoint within the API.

### 4.2. An API can have multiple audience identifiers

During renaming, version upgrades, or supporting multiple logical addresses, a Resource Server may have to accept multiple identifiers. When doing so:

- The list of identifiers is explicitly configured on the Resource Server.
- Each identifier must genuinely represent the same resource boundary per policy.
- The parallel support window must be bounded.
- Do not add broad domains or audiences just to keep old tokens working.
- Maintain a deprecation plan for old identifiers and monitor tokens still using them.

Having multiple audience identifiers on an API does not mean a single token should contain all of them. Token issuance policy should put only the necessary audience into a token.

## 5. Multi-audience tokens and scope-expansion risks

RFC 7519 allows `aud` to be an array. That is useful when a token is genuinely intended for multiple recipients. However, a token containing multiple audiences can be accepted by multiple Resource Servers if each server checks array membership.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "aud": [
    "https://api.example.org/invoices",
    "https://api.example.org/reports"
  ],
  "scope": "invoice:read report:read"
}
~~~

This token could be accepted by both APIs if their policies allow it. If the token is stolen, the attacker's usable scope is broader than with a token intended for a single API.

### 5.1. Do not mechanically ban aud arrays

An `aud` array is not automatically a bug. Some profiles or architectures have valid reasons for a token to target multiple recipients. However, evaluate:

- Does each recipient truly need to receive the same credential?
- Do the APIs share the same trust boundary and sensitivity level?
- Are scopes restricted separately for each resource?
- If one API is compromised, can the token be used at the other API?
- Can separate tokens be issued per resource to reduce blast radius?

If an API requires only a single audience, policy must verify a single element and reject tokens with extra out-of-contract recipients. If the profile permits multiple audiences, the Resource Server must verify its own audience and apply additional profile constraints.

### 5.2. Avoid overly broad audiences

Values such as `api`, `backend`, `all-services`, or a shared root domain can erase boundaries between multiple Resource Servers. Use a broad identifier only if it genuinely represents a single Resource Server and all components share the same security contract.

Do not use a generic gateway audience for all microservices and let individual services accept that token directly. The gateway and backend services may be distinct resource recipients.

## 6. How does the Authorization Server issue audiences?

OAuth 2.0 Resource Indicators (RFC 8707) allow a client to indicate the resources it wishes to access via the `resource` parameter in authorization requests or token requests under the applicable profile.

Example:

~~~http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=...&
redirect_uri=...&
resource=https%3A%2F%2Fapi.example.org%2Finvoices
~~~

`resource` is a hint sent by the client to the Authorization Server. It is not proof that the client is allowed to access that resource. The Authorization Server must verify the client, grant, consent, policy, and token issuance rights before issuing.

### 6.1. Resource indicator and aud are not the same step

| Value | Consumer | Role |
| --- | --- | --- |
| OAuth `resource` request parameter | Authorization Server | Client requests a token intended for which resource |
| JWT `aud` claim | Resource Server | Token was issued for which recipient |

The Authorization Server can use the resource indicator to decide the audience and scope of the issued token. The Resource Server must still verify `aud` in the token; never trust a `resource` parameter the client previously sent as proof for the current request.

### 6.2. Clients must not self-expand audience

A client can request a resource identifier, but the Authorization Server must check:

- Is the resource in the supported list?
- Does the client/grant have permission to request that resource?
- Does user consent or policy permit it?
- Are the scopes valid for that resource?
- Should separate tokens be issued per resource?

If a client requests a resource beyond granted permissions, the Authorization Server must reject or handle per protocol rules; never issue a token simply because the `resource` parameter is syntactically valid.

## 7. Resource Servers must verify the audience

Each API needs its own validation policy, containing trusted issuers, audience identifiers, algorithm allowlist, token profile, and required claims.

When receiving a JWT Access Token, the Resource Server must:

1. Determine the endpoint/resource context from trusted configuration.
2. Select the policy for that API.
3. Parse the token within limits and treat headers/claims as untrusted.
4. Verify the signature or authenticated decryption using keys belonging to an allowed issuer.
5. Check the token profile and token type.
6. Verify `iss` matches a trusted issuer.
7. Verify `aud` contains the exact audience identifier of the API per policy.
8. Check timestamps, required claims, and other constraints.
9. Check scope/permissions and permissions on the specific resource.

Never look up keys from an arbitrary issuer just because the token declares `iss`. Key sources must be tied to configured issuers. An audience mismatch must result in rejection, even when the signature is valid.

### 7.1. aud validation rules

Pseudocode:

~~~text
function validateAudience(claims, resourceServerPolicy):
    require claims.aud exists
    require claims.aud is StringOrURI or array of StringOrURI

    expected = resourceServerPolicy.audienceIdentifier

    if resourceServerPolicy.requireSingleAudience:
        require claims.aud is a single StringOrURI
        require claims.aud == expected
    else:
        audiences = normalizeToArrayWithoutChangingValues(claims.aud)
        require expected is an exact member of audiences

    return VALID
~~~

This is illustrative pseudocode. Do not "normalize" by lowercasing, stripping slashes, matching domains, or canonicalizing URIs. The function name only converts a single string into an array for processing; matching values remain unchanged.

`requireSingleAudience` is an application/profile policy choice, not a universal requirement for all JWTs. If a profile permits multiple recipients, use exact membership and corresponding constraints.

### 7.2. Do not use aud in place of authorization

Audience only identifies which Resource Server is allowed to receive the token. After the audience is valid, the API must still check:

- Scopes or permissions needed for the endpoint.
- Whether the subject/client has permissions on the specific resource.
- Whether the tenant in the token matches the trusted tenant context.
- Whether account, session, and resource states still allow the operation.
- Other business conditions.

A token with the right `aud` but missing scope must still be rejected for operations requiring that scope. A token with the right scope but wrong `aud` must also be rejected right at the Resource Server boundary.

## 8. Preventing confusion among Access Tokens, ID Tokens, and other JWTs

Audience is an important boundary, though not the only boundary. An OpenID Connect ID Token typically has the OIDC client (`client_id`) as its audience, because the ID Token is issued for the client to verify login results.

A Resource Server must not accept an ID Token as an Access Token simply because:

- The ID Token has a valid signature.
- The issuer is the same as the Access Token's issuer.
- Subject and audience look plausible.
- The payload contains scopes or roles added by a custom implementation.

For JWT Access Tokens per RFC 9068, the Resource Server needs to apply the right profile, including `typ` as `at+jwt` and the profile's claims/validation rules. `typ` helps distinguish token types, though signature, issuer, audience, and claims must still be checked.

RFC 8725 recommends that different JWT types have mutually exclusive validation rules when confusion is possible. One can combine:

- Dedicated resource audiences.
- Dedicated token types/profiles.
- Dedicated required claims.
- Dedicated issuer or key policies when appropriate.
- Dedicated endpoints/validators.

Do not use a single "accept if signature is valid" function for every JWT in the system.

## 9. Audience boundaries in gateway and microservices architectures

A gateway typically receives requests from clients and forwards them to internal services. This is where audience mistakes commonly occur:

1. The client receives a token with the API Gateway's audience.
2. The gateway verifies the token successfully.
3. The gateway forwards the raw bearer token to the Invoice Service.
4. The Invoice Service accepts the token simply because the signature is valid or the issuer matches.

The Invoice Service has accepted a token not issued for it. A gateway verifying successfully does not automatically turn a token into a credential intended for all downstream services.

### 9.1. Each service verifies tokens intended for itself

If clients call each service directly, each service needs its own audience identifier and validator. The client obtains the corresponding token for each API.

~~~text
Client
  |-- token aud=invoice-api --> Invoice API
  |-- token aud=profile-api --> Profile API
  |-- token aud=report-api  --> Reporting API
~~~

This is a simple and clean separation when clients are allowed to call each Resource Server directly.

### 9.2. Gateway verifies and forwards an identity context

If internal services only receive requests from the gateway, the gateway can be designed as the external verification point. However, the gateway must forward an internal context with integrity protection that is trusted by the receiving service:

- The service accepts connections only from authenticated gateway/service identities.
- The gateway strips client-supplied identity headers before adding the verified context.
- The context is protected by an appropriate channel and service-to-service authentication mechanism.
- The context contains only necessary claims, with a clear audience/service recipient.
- The service still checks permissions on its actions and resources.

A header such as `X-User-Id` or `X-Roles` is not trustworthy merely because the gateway usually adds it. If a client can send the same header and the gateway fails to strip it, an attacker can spoof the identity context.

### 9.3. Token exchange for downstream APIs

If the Gateway or a service needs to call another Resource Server using a verified identity/delegation, OAuth Token Exchange (RFC 8693) can be used to request a new token intended for the target audience/resource.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant I as Invoice API
    C->>G: Token for Gateway
    G->>G: Verify token and downstream call permission
    G->>AS: Token Exchange, request audience Invoice API
    AS->>AS: Check subject token, actor, policy, and resource
    AS-->>G: New token aud=Invoice API
    G->>I: Request with token for Invoice API
    I->>I: Verify issuer, signature, audience, and scope
    I-->>G: Response
    G-->>C: Response
~~~

Token Exchange does not automatically grant permissions. The Authorization Server must verify the source token, client/actor, target resource, and policy before issuing the new token. The new token must have an audience and permissions suited to the receiving service.

## 10. Audience across environments, versions, and tenants

Audience identifiers need consistent governance:

### 10.1. Separating environments

If development, staging, and production environments have different data boundaries or keys, do not use a broad audience that lets tokens from one environment be accepted in another.

Examples:

~~~text
urn:example:prod:invoice-api
urn:example:staging:invoice-api
~~~

These identifiers are illustrative only. What matters is that the production validator does not accept tokens intended only for staging and vice versa.

### 10.2. API versions

Not every API version needs a separate audience. If versions belong to the same Resource Server and share the same security boundary, they can share an audience and check scopes/routes per policy. If a new version has a different data boundary, permissions, or trust level, a separate identifier may be warranted.

Do not create audiences per URL route if that merely duplicates authorization logic. Choose boundaries by resource and trust domain, not mechanically by URL structure.

### 10.3. Tenants

It is not necessarily required to create a new audience per tenant. Normally, audience identifies the API; tenant is checked via a dedicated claim/context and must be compared against the tenant determined from the trusted request or session.

Put the tenant into the audience only if the security model genuinely treats each tenant as a distinct Resource Server/recipient. Never use `aud` in place of tenant authorization.

## 11. Caching and operating audience policies

Resource Servers can cache issuer metadata, JWKS, or validation results to reduce latency. Caching must be tied to the right policy:

- Issuer and key source.
- Audience identifier.
- Token profile and algorithm allowlist.
- Policy version.
- Expiration time or age limit of the cached result.

Never cache a "valid JWT" result and reuse it at another API. Signature verification results might be shared at a technical level in some architectures, but the conclusion of **which audience a token is permitted for** must be checked against each Resource Server's policy.

When changing an audience identifier or splitting an API into multiple services:

1. Update Authorization Server and Resource Server configurations according to plan.
2. Provide a transition window if old tokens must be supported.
3. Strictly bound where and until when the old audience is accepted.
4. Monitor tokens rejected due to audience mismatch.
5. Remove the old identifier once the transition window ends.

Never add wildcards or generic audiences merely as a quick fix for compatibility issues.

## 12. Per-API validation pseudocode

~~~text
function validateApiAccessToken(rawToken, apiPolicy):
    require apiPolicy is selected from trusted endpoint configuration
    parsed = strictParseJwtWithinLimits(rawToken)

    header = parsed.protectedHeader
    require header.alg in apiPolicy.allowedAlgorithms
    require header.typ matches apiPolicy.requiredAccessTokenType

    key = trustedIssuerKeyResolver.resolve(
        issuer = apiPolicy.trustedIssuer,
        kid = header.kid
    )
    require key is compatible with header.alg
    require verifyJws(rawToken, key, apiPolicy.allowedAlgorithms)

    claims = verifiedClaims(rawToken)
    require claims.iss exactly equals apiPolicy.trustedIssuer
    require validateAudience(claims.aud, apiPolicy)
    require validateTimeClaims(claims, apiPolicy)
    require validateAccessTokenProfile(claims, apiPolicy)

    require requiredScopesArePresent(claims, apiPolicy.requiredScopes)
    require tenantBindingMatchesTrustedContext(claims, apiPolicy)

    return ValidatedTokenContext(
        issuer = claims.iss,
        subject = claims.sub,
        audience = claims.aud,
        resourceServer = apiPolicy.resourceServerId,
        policyId = apiPolicy.id
    )
~~~

Each API invokes the validator with its own policy. Never pass an `apiPolicy` selected by the client and never infer the expected audience from an unverified `aud` claim.

## 13. Cross-API verification example across three APIs

Suppose the Authorization Server issues:

| Token | aud | Scope |
| --- | --- | --- |
| T1 | `https://api.example.org/invoices` | `invoice:read` |
| T2 | `https://api.example.org/profiles` | `profile:read` |
| T3 | `https://api.example.org/reports` | `report:read` |

Expected results:

| Receiving API | T1 | T2 | T3 |
| --- | --- | --- | --- |
| Invoice API | Accept if all validations and authorization pass | Reject audience | Reject audience |
| Profile API | Reject audience | Accept if all validations and authorization pass | Reject audience |
| Reporting API | Reject audience | Reject audience | Accept if all validations and authorization pass |

The table assumes each token has a single corresponding audience. If a token has multiple audiences, the outcome must follow the defined recipient policy; neither automatically treat every `aud` array as invalid nor accept out-of-scope elements.

## 14. Common design mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Not checking `aud` | Tokens intended for other APIs can be accepted | Each Resource Server checks its own audience |
| Using one shared `aud` for the entire backend | Erases boundaries between services | Dedicated identifiers per resource/security boundary |
| Treating a valid `iss` as sufficient | The same issuer can issue tokens for many APIs | Check both `iss` and `aud` |
| Using `client_id` instead of `aud` | A token issued to a client can be used at the wrong Resource Server | Distinguish client from resource recipient |
| Using `scope` instead of `aud` | Matching permission name, but intended for another API | Check audience first, then scope |
| Matching `aud` via substring/domain | Accepts similar-looking identifiers or wrong resources | Exact `StringOrURI` matching |
| Treating URIs in `aud` as URLs to fetch | Can cause unintended fetch/discovery behavior | Use `aud` as a static identifier |
| Accepting unbounded `aud` arrays | Stolen tokens can be used across multiple APIs | Issue minimal audiences; policy controls recipients |
| Gateway verifies, then every service trusts raw token | Downstream accepts wrong-audience tokens | Services validate themselves or use protected internal contexts/tokens |
| Caching "token valid" across all APIs | Validation result reused in the wrong resource context | Cache by issuer, audience, profile, and policy |
| Treating ID Token as Access Token | Confuses client audience with API audience | Separate validators and explicit typing |
| Treating valid audience as full authorization | Token accesses all resources within the API | Check scope, tenant, and object permissions |
| Using wildcards to support migration | Old/new audiences can be misused across services | Time-bounded transition and clear policy |

## 15. Audience isolation testing matrix

| Category | Test case | Expected result |
| --- | --- | --- |
| Correct audience | Token has exact `aud` of the API | Passes audience step if other validations pass |
| Wrong audience | Token has `aud` of another API | Reject |
| Missing `aud` | Token lacks `aud` under a profile requiring it | Reject |
| Wrong type | `aud` is an object/number or array containing wrong types | Reject |
| Exact match | `aud` differs in slash, case, port, or path | Reject if it does not match the configured identifier |
| `aud` array | Current API is an allowed element | Handle per multi-audience policy |
| Expanded array | Token contains extra APIs outside recipient policy | Reject if policy requires single/closed audience |
| Issuer | Valid `aud` but wrong `iss` | Reject |
| Signature | Valid `aud` but invalid signature | Reject |
| Token type | Properly signed ID Token sent to API | Reject |
| Scope | Valid `aud` but missing scope | Reject operation |
| Tenant | Valid `aud` but tenant mismatch | Reject per tenant policy |
| Gateway | Token intended for gateway sent verbatim to another service | Service rejects audience mismatch |
| Token exchange | New token intended for downstream API | Accept if all validations and authorization pass |
| Cache | Validation result at API A reused at API B | Audience conclusion must not be reused |
| Migration | Token uses old audience after transition deadline | Reject |

Integration tests should demonstrate that a token issued for API A cannot access API B, even when both APIs share the same issuer, JWKS, and signing key.

## 16. Implementation checklist

1. [ ] Each Resource Server has a stable and reliably configured audience identifier.
2. [ ] Authorization Server only issues audiences for resources the client/grant is allowed to access.
3. [ ] Clearly distinguish the OAuth `resource` request parameter from the JWT `aud` claim.
4. [ ] Resource Server checks `aud` after verifying signature/decryption and token profile.
5. [ ] Exact audience matching per `StringOrURI`; no substring, prefix, or arbitrary URL normalization.
6. [ ] Never use `iss`, `sub`, `client_id`, `azp`, or `scope` in place of `aud`.
7. [ ] Broad audiences/multi-recipient arrays are used only when necessary and backed by clear policy.
8. [ ] APIs still check scope, tenant, subject, and resource permissions after `aud` passes.
9. [ ] Access Tokens, ID Tokens, and assertions have separate validators/profiles.
10. [ ] Gateway/downstream has a clear model: each service verifies audience itself, or receives a protected internal identity context/token.
11. [ ] Use token exchange when a new credential is needed for a downstream audience.
12. [ ] Validation caching is bound to issuer, audience, profile, and policy version.
13. [ ] Maintain an old/new audience migration plan with a specific deadline.
14. [ ] Include negative tests for cross-API token use, ID Token substitution, audience arrays, and gateway forwarding.

## 17. Related standards

- **RFC 7519 — JSON Web Token (JWT):** `aud` claim, `StringOrURI` type, and recipient validation rules.
- **RFC 8725 — JSON Web Token Best Current Practices:** audience validation, token substitution, and mutually exclusive validation rules.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT Access Token profile, `typ` `at+jwt`, and Resource Server claims.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter for clients to indicate target resources and support audience restriction.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens for target subject/actor/resource per policy.
- **OpenID Connect Core 1.0:** ID Token audience and validation rules for OIDC clients.

**Key principle:** `iss` tells who issued, `client_id` tells which client requested, `scope` describes permissions, and `aud` identifies the Resource Server receiving the token. Every API must verify its own audience after validating the token. When another service must be called, issue or exchange a credential for the target audience instead of reusing the current service's token.
