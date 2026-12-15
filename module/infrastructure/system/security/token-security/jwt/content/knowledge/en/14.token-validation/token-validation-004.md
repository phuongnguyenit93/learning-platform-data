# Selecting Verification Configuration from Trusted Context

## 1. Why Must Policy Be Selected Before Verifying a JWT?

A system may receive JWTs from multiple issuers, multiple client applications, and multiple business flows. These tokens may share the JWS Compact format yet differ in algorithms, key sources, audiences, token types, required claims, lifetimes, and revocation requirements. Therefore, a verifier cannot apply an arbitrary configuration to every token.

Before reading the token, the recipient must determine **the context in which the current request is being processed**: which endpoint receives the token, which resource must be protected, which credential types are accepted, which tenant is being served, and which issuers are allowed to issue tokens for that context. From information established via configuration or independent authentication, the system selects a specific **validation policy**.

This is an essential security boundary:

- Trusted context determines the set of applicable policies.
- Unverified headers and claims are merely input data to validate or, in carefully designed cases, hints to select within the already permitted policy set.
- The token becomes trusted data only after passing cryptographic verification and every condition of the selected policy.

Allowing the token to choose its own issuer, key source, algorithm, or audience enables an attacker to steer the verifier toward a configuration they control. Consequences can include accepting tokens from unintended issuers, using the wrong key, confusing token types, or bypassing boundaries between services.

This content applies to JWT security in general, independent of specific programming languages, frameworks, or libraries.

## 2. Distinguishing Trusted Context from Unverified Data

Not all information in a request is trustworthy. Some data comes from server configuration or is authenticated through an independent channel; other data is controlled by the sender.

| Information | Trust level before JWT verification | Usage |
| --- | --- | --- |
| Endpoint/API identifier resolved by server router | Trustworthy if routing and proxy config are protected | Select the policy dedicated to the endpoint |
| Audience/resource server configured for the API | Trusted | Determine required audience |
| Issuer record registered and approved by administrators | Trusted within the scope of that record | Select allowed policy set and key source |
| Client identity independently authenticated, e.g., via mTLS or vetted client authentication | Trusted within the scope of the auth mechanism | Can restrict which issuer/profile the client may use |
| Tenant identified from an authenticated context or server-side mapping | Trusted per the tenant identification process | Select tenant policy or verify tenant binding |
| Client-sent HTTP headers such as Host or X-Tenant-ID when not controlled by proxy | Not implicitly trusted | Use only after validation/normalization rules and infrastructure enforcement |
| Unverified iss, aud, typ, kid, alg values inside JWT | Untrusted | Match against policy; never use to create new trust |
| Unverified sub, role, scope, tenant claims in payload | Untrusted | Never establish identity or permissions prior to verification |

A piece of information may be used for **routing** but must not be used to **grant privileges**. For example, Host can help a reverse proxy pick a virtual host if the proxy is properly configured; however, the application must not trust an arbitrary Host value to synthesize an issuer or JWKS URL.

Similarly, an unverified iss value may occasionally serve as a hint to locate an issuer record in a registered list. It does not prove that issuer is trusted. After signature verification, the iss claim must still match the issuer in the selected policy exactly.

## 3. Common Context Sources Used to Select Policy

A validation policy is typically selected based on a combination of the following factors:

| Context source | Question to answer | Example |
| --- | --- | --- |
| Endpoint or API | Which resource is the service protecting? | Invoices API, profile API, admin API |
| Credential type accepted by endpoint | Access token, ID token, or a specialized JWT profile? | API accepts only OAuth access tokens |
| Resource/audience | Which resource must the token be issued for? | https://api.example.org/invoices |
| Tenant or identity domain | Which customer space does the request belong to? | Tenant A uses only the issuer registered for tenant A |
| Registered issuer | Which authorization servers are allowed to issue tokens? | Enterprise issuer, partner issuer |
| Authenticated client | Which client application is calling the API? | Internal or partner app issued credentials |
| Additional auth channel | Is token binding to client, device, or channel required? | mTLS, proof-of-possession per profile |
| Operational policy | Are there special rules on keys, revocation, or time? | Emergency-disabled key |

Not every endpoint needs all of these factors. Choose the minimal set of information sufficient to uniquely identify a single policy. If multiple factors conflict or no unambiguous policy can be resolved, reject the request rather than falling back to a broader configuration.

## 4. Sequential Policy Resolution Model

A secure flow can be structured as follows:

~~~mermaid
flowchart TD
    A["Receive request and untrusted token"] --> B["Resolve endpoint/resource from controlled routing"]
    B --> C["Obtain authenticated tenant/client context if needed"]
    C --> D["Look up policy from trusted config registry"]
    D --> E{"Unique matching policy found?"}
    E -- "No" --> X["Reject: policy cannot be resolved"]
    E -- "Yes" --> F["Parse header within bounds"]
    F --> G{"Header matches policy?"}
    G -- "No" --> X
    G -- "Yes" --> H["Select key from issuer-bound source"]
    H --> I["Verify signature or cryptographic protection"]
    I --> J{"Cryptographic proof valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Check iss, aud, time, typ, and claims"]
    K --> L{"Claims match policy and context?"}
    L -- "No" --> X
    L -- "Yes" --> M["Build verified token context"]
    M --> N["Evaluate permissions on action and resource"]
~~~

The exact order may vary by JOSE profile, but the policy selection principle stays intact:

1. Determine the endpoint and resource from server routing configuration.
2. Determine the tenant or client if independent authentication provides trustworthy context.
3. Look up the policy in a managed registry—do not construct policies from the token.
4. If multiple issuers are allowed, narrow the selection to issuers bound to the endpoint/tenant/client.
5. Parse the header to match algorithms, token type, and select key candidates in the issuer-bound key store.
6. Verify the signature or cryptographic protection mechanism.
7. Re-verify issuer, audience, time, token type, tenant, and required claims.
8. Construct the verified identity context before evaluating access permissions.

## 5. Designing a Validation Policy Registry

A registry is a managed set of configurations defining which endpoint accepts which token types and trusts which issuers/key sources. The registry may reside in deployment configuration, an administrative database, or a central configuration system, provided change control and integrity are enforced.

Illustrative example:

~~~yaml
validationPolicies:
  invoices-api:
    endpointId: invoices-read
    acceptedTokenProfile: oauth-access-token
    expectedAudience: https://api.example.org/invoices
    issuers:
      - issuerId: corporate-identity
        issuer: https://identity.example.org/
        jwksSource: corporate-identity-jwks
        allowedAlgorithms: [RS256]
        requiredType: at+jwt
        requiredClaims: [iss, sub, aud, exp, iat]
    clockSkewSeconds: 60
    maxTokenAgeSeconds: 900

  partner-callback-api:
    endpointId: partner-callback
    acceptedTokenProfile: partner-signed-jwt
    expectedAudience: https://api.example.org/partner-callback
    issuers:
      - issuerId: partner-alpha
        issuer: https://auth.partner-alpha.example/
        jwksSource: partner-alpha-jwks
        allowedAlgorithms: [ES256]
        requiredClaims: [iss, sub, aud, exp]
    clockSkewSeconds: 30
~~~

Names and values in this example only illustrate logical structure, not standard syntax. A complete policy may also include:

- Permitted serialization types and JWT/JOSE profiles.
- Exact issuer and list of issuers permitted for the endpoint.
- Audience/resource identifier to match.
- Algorithm allowlist and key metadata requirements.
- Registered JWKS URI or key store, along with cache and rotation policies.
- Required claims, data types, and time rules.
- Tenant/client, scope, or token binding requirements.
- Revocation, anti-replay, and maximum lifetime rules.
- Policy ID, config version, and active status.

Policies should have stable identifiers for logging, auditing, and testing. Each request should resolve to one clear policy; do not silently merge parts of multiple policies unless a tested merging rule has been explicitly designed.

## 6. Selecting Policy in Multi-Issuer Systems

An API may accept tokens from multiple issuers, such as an internal issuer and a partner issuer. This case requires special care because the same kid may appear in multiple JWKS, the same algorithm may be used by multiple issuers, and issuers may mint tokens for different audiences.

### 6.1. Endpoint Accepts Only One Issuer

This is the simplest case. The endpoint's policy already specifies the corresponding issuer and JWKS. The verifier uses that exact key source, and after the signature validates, compares the iss claim to the configured issuer.

The iss value in the token must not change the endpoint's key source. If iss differs from the policy, the token is rejected.

### 6.2. Endpoint Accepts a Fixed Set of Issuers

If an endpoint genuinely needs to support multiple issuers, configure a mapping table:

| Endpoint | Allowed issuer | Key source | Audience |
| --- | --- | --- | --- |
| Partner API | https://auth.partner-a.example/ | Registered JWKS of partner A | https://api.example.org/partner |
| Partner API | https://auth.partner-b.example/ | Registered JWKS of partner B | https://api.example.org/partner |

There are two primary strategies:

- **Try each policy in a very small set:** only when the issuer count, key set, and cost are bounded, and error/timing differences do not leak information. Once a policy verifies successfully, the iss claim must match that policy exactly.
- **Use iss as a lookup hint in an allowlist:** parse unverified iss, match exactly against registry keys, and select the registered policy. If not found, reject; if found, still verify the signature and re-check iss post-verification.

Never use iss to fetch metadata or JWKS of an arbitrary new issuer. Never speculatively normalize issuer URLs—such as stripping trailing slashes, changing case, or removing ports; matching must follow the registered issuer identifier and profile rules.

### 6.3. Isolating Key Spaces Between Issuers

Never look up kid in a global key store not scoped to an issuer. Two issuers could both set kid to signing-key-1 while using different key pairs. Key pairs must be looked up within the exact key set of the policy-selected issuer.

Caches must also be keyed by issuer and JWKS source, not solely by kid. Otherwise, a key from issuer A could mistakenly be used to verify a token claiming issuer B.

## 7. Tenant and Client: Selecting Policy Without Trusting Self-Asserted Request Data

### 7.1. Tenant

In multi-tenant systems, the tenant may affect issuer, audience, keys, time policies, or access rights. However, not every tenant value in a request is trustworthy.

For instance, a caller sends header X-Tenant-ID: tenant-blue. If the application immediately uses that value to select an issuer and JWKS, the caller could attempt switching to another tenant or trick the system into trusting an unrelated key source.

A safe workflow requires:

1. Determine the tenant from the access domain, authenticated client, verified session, or controlled server-side mapping.
2. Verify whether the caller is authorized to operate within that tenant via an independent mechanism.
3. Look up the list of issuers and policies registered for the tenant.
4. Verify the JWT using the corresponding issuer's key source.
5. After verification, verify the tenant claim in the token matches the tenant context if required by the profile.
6. When accessing resources, re-check permissions and tenant data boundaries.

If the tenant is only identified from a client-supplied path or header, that value may help locate the requested resource but is insufficient to expand the trust boundary. An authentication/authorization step is needed to bind it to an identity or client.

### 7.2. Client

A client may be authenticated using mTLS, private_key_jwt, or another mechanism. Once client identity is independently verified, policy can restrict which issuers, token profiles, or audiences the client is allowed to use.

Never take client_id from an unverified payload to conclude which client is calling the API. The client_id claim can only be used after the token is verified and still must be cross-checked against independent client context if the contract requires two-way binding.

### 7.3. Do Not Mix Up Tenant, Issuer, and Subject

These three concepts have distinct meanings:

- **Issuer:** the party that mints the token and takes responsibility for the signature/claims per contract.
- **Subject:** the entity the token speaks about within the issuer's scope.
- **Tenant:** the customer space or application data boundary.

A subject string can collide across two issuers without representing the same identity. Internal identity keys must typically combine issuer with subject, or use a verified identity mapping. Never use sub alone as a global identifier when multiple issuers exist.

## 8. HTTP Context and Reverse Proxies

Many deployments rely on hostname, path, or proxy-added headers to identify endpoints. These values are trustworthy only when the entire infrastructure chain guarantees:

- Edge proxies strip or overwrite client-sent routing headers instead of appending to them ambiguously.
- Only authorized proxies can connect directly to backend services, or proxy authentication is enforced.
- Applications trust forwarded headers only from identified proxies; never trust X-Forwarded-Host, X-Forwarded-Proto, or X-Forwarded-For from arbitrary sources.
- Host/authority is checked against served hosts; never construct a JWKS URI from an arbitrary Host.
- Endpoints map to a configured internal endpoint ID or resource ID.

If an application serves multiple hostnames, maintain an approved mapping table from hostname to tenant/resource/policy. Unknown hostnames, conflicting headers, or missing mandatory context must be rejected.

Do not take the current request URL and append /.well-known/openid-configuration or /jwks to auto-discover an issuer. Discovery must start from a registered issuer and undergo a separate vetting process.

## 9. Controlled Discovery and Issuer Registration

In an OAuth/OIDC ecosystem, an issuer may publish metadata containing a JWKS endpoint. Discovery is helpful when onboarding new issuers or managing key endpoints, but it should be separated from the normal token verification flow.

A secure onboarding workflow may include:

1. An administrator or provisioning workflow identifies the expected issuer and the rationale for trusting it.
2. The system retrieves metadata from the registered issuer address over HTTPS with controlled egress policies.
3. Verify that the issuer field in metadata exactly matches the expected issuer.
4. Verify that jwks_uri belongs to an allowed source and does not redirect outside the trust boundary.
5. Fetch the JWKS and validate its structure, key types, metadata, and key size/count limits.
6. Record the issuer entry, key source, cache lifetime, and approver/workflow.
7. Only after registration completes may the runtime policy use that issuer.

Do not let every new token with an unknown iss trigger an automatic onboarding flow. If dynamic issuer registration is needed, it must be an administrative workflow with authentication, approval, network checks, and an audit trail—not a side effect of a JWT verification request.

## 10. Re-Checking Claims Against the Selected Policy

Selecting the right policy only determines the rule set to apply. After signature or cryptographic protection verification succeeds, the recipient must validate the token's claims against that policy.

| Claim/attribute | Policy check condition |
| --- | --- |
| iss | Exactly matches the issuer bound to the selected policy |
| aud | Contains the endpoint's audience/resource server; properly handle string or array form |
| exp | Token has not expired per time rules and leeway |
| nbf | Token has reached its allowed start time |
| iat | Reasonable per clock, max age, and profile if required |
| sub | Present, properly typed, and meaningful per token type/profile |
| typ | Matches the token type accepted by the endpoint; typ header and profile handled per contract |
| tenant | Matches independently identified tenant context if policy requires |
| client_id/azp | Matches permitted client or application per profile |
| scope/roles | Interpreted per policy and still subject to authorization for resource/action |

Not every claim is mandatory for every JWT. The policy/profile dictates which claims must appear and how they are validated. For instance, ID tokens, access tokens, and JWTs used in an internal protocol can have different claim requirements. Never apply a single set of required claims to all JWT types.

### 10.1. Audience Is the Boundary Between Resource Servers

An issuer may issue tokens for multiple APIs. That API A and API B both trust the same issuer does not mean a token intended for API A can be used at API B.

For example:

- A token with aud https://api.example.org/profile is meant only for the profile API.
- The invoices endpoint requires https://api.example.org/invoices.
- Even with a valid signature and valid issuer, a mismatched audience must be rejected.

Policy must specify the exact audience for each resource server. Do not accept any audience merely because it shares a domain or prefix.

### 10.2. Token Profiles Prevent Token Type Confusion

A system may use multiple JWTs for distinct purposes:

- Access tokens to call resource servers.
- ID tokens for clients to receive user authentication results in OpenID Connect.
- JWT assertions for client authentication or token exchange.
- Internal tokens for specialized business flows.

Never substitute one token type for another simply because they share a three-part structure and valid signature. Policy must distinguish serialization, typ/profile, audience, issuer, and required claims. An endpoint accepting only access tokens must not accept an ID token meant for a login client.

## 11. Fallbacks and Handling Unresolvable Policies

Some errors cannot be resolved by trying another configuration:

| Scenario | Safe behavior |
| --- | --- |
| Endpoint/resource cannot be determined | Reject due to missing context |
| Tenant context conflicts with route or authenticated client | Reject and log appropriate error code |
| Issuer is not in the permitted policy list | Reject |
| Multiple matching policies without a unique selection rule | Reject due to ambiguity |
| Policy points to an unavailable JWKS | Handle per defined operational policy; never skip verification |
| No matching key found | Bounded refresh if permitted, then reject |
| Header requests an algorithm outside allowlist | Reject; do not try other algorithms |
| Valid signature, but wrong iss/aud/tenant/profile | Reject token |
| Valid token, but insufficient resource permissions | Deny at authorization step |

Never implement fallbacks such as "if policy A fails, try every issuer," "if audience is missing, skip it," or "if JWKS fails, trust the payload." Such fallbacks turn configuration or infrastructure errors into trust-boundary bypasses.

When a policy configuration error occurs, handle it as an operational error and trigger internal alerts; do not switch to a broader policy just to keep requests flowing.

## 12. Pseudocode for Policy Resolution and Token Verification

The following pseudocode illustrates an API with a preconfigured list of issuers:

~~~text
function validateRequestToken(request):
    endpoint = resolveConfiguredEndpoint(request.routingContext)
    require endpoint exists

    tenantContext = resolveAuthenticatedTenantContext(request)
    clientContext = resolveAuthenticatedClientContext(request)

    policySet = trustedPolicyRegistry.find(
        endpointId = endpoint.id,
        tenantId = tenantContext.id if required,
        clientId = clientContext.id if required
    )
    require policySet is not empty

    rawToken = extractExactlyOneAllowedToken(request)
    require rawToken satisfies input limits

    untrustedHeader = strictParseProtectedHeader(rawToken)
    untrustedIssuer = strictReadIssuerHintIfNeeded(rawToken)

    policy = selectOnePolicyFromConfiguredSet(
        policySet,
        issuerHint = untrustedIssuer,
        tokenHeader = untrustedHeader
    )
    require policy exists and selection is unambiguous

    require untrustedHeader.alg in policy.allowedAlgorithms
    keySet = trustedKeySetFor(policy.issuer, policy.jwksSource)
    key = selectCompatibleKey(keySet, untrustedHeader.kid, untrustedHeader.alg, policy)
    require key exists
    require verifyTokenCryptographically(rawToken, key, policy)

    claims = parseVerifiedClaims(rawToken, policy)
    require claims.iss exactly equals policy.issuer
    require claims.aud contains policy.expectedAudience
    require validateTimeClaims(claims, policy.clockPolicy)
    require validateTokenProfile(claims, untrustedHeader, policy)
    require validateTenantAndClientBinding(claims, tenantContext, clientContext, policy)

    return ValidatedTokenContext(
        policyId = policy.id,
        issuer = claims.iss,
        subject = claims.sub,
        audience = claims.aud,
        claims = claims
    )

function handleProtectedOperation(request):
    tokenContext = validateRequestToken(request)
    require authorizationPolicy.allows(
        tokenContext,
        request.action,
        request.resource
    )
    return executeOperation(request)
~~~

The resolveConfiguredEndpoint function must rely on protected routing. resolveAuthenticatedTenantContext and resolveAuthenticatedClientContext must return only independently verified context; if tenant/client has not been authenticated, do not assume they are trusted.

strictReadIssuerHintIfNeeded may read iss before verification solely to look up within the restricted policySet. It must not create new policies, synthesize URLs, or fetch keys. After cryptographic verification, the iss claim must be re-matched against the policy.

## 13. Testing Policy Selection

Tests must confirm not only whether a token is valid or invalid, but also **which policy was selected and why**.

| Group | Test cases |
| --- | --- |
| Endpoint | Invoices API selects exact invoices policy; unknown route does not fall back to a broad default policy |
| Host/proxy | Unknown host, client-forged forwarded headers, untrusted proxy, conflicting host values |
| Issuer | Registered issuer, unknown issuer, wrong casing, differing trailing slash, issuer hint pointing to another endpoint's policy |
| Multi-issuer | Two issuers with identical kid and alg but different keys; cache not shared across issuers |
| Tenant | Forged tenant header, tenant disallowed for client, tenant claim differing from authenticated tenant context |
| Client | Token client_id mismatching authenticated client; client disallowed from using that issuer/profile |
| Audience | Valid signature/issuer but aud meant for another API; string and array aud forms |
| Token profile | ID token sent to access-token endpoint; valid typ with invalid signature; missing profile claims |
| Fallback | No policy, multiple matching policies, JWKS error, kid missing—must not switch to a broader policy |
| Discovery | Unregistered issuer, metadata issuer mismatch, jwks_uri redirecting or pointing to internal address |
| Authorization | Valid token, but insufficient scope/role or resource permissions |

Configuration changes should also be tested: disabled issuer, changed endpoint audience, tenant migrated to a new issuer, and policy rollback. Changes must take effect consistently across verification instances while avoiding overly long stale policy caches.

## 14. Operations, Auditing, and Policy Changes

The validation policy is part of the security configuration and must be managed as a critical asset:

- Each policy must have a clear ID, version, owner, and endpoint/tenant/client scope.
- Changes to issuer, audience, algorithms, or JWKS source must be reviewed and tested as security changes.
- Record who or which workflow registered an issuer, modified a key source, or disabled a policy.
- When revoking an issuer or key, have a workflow to refresh caches and propagate changes to all verification points.
- Do not log tokens or sensitive claims; log only policy ID, error codes, endpoint ID, and necessary operational metadata.
- Monitor counts of requests lacking a policy, disallowed issuers, tenant mismatches, audience mismatches, and rejected fallback attempts.

If caching policies or the issuer registry, cache keys must include the exact scope such as endpoint, tenant, and policy version. Never share one policy between two tenants merely because the issuer name or kid is identical.

## 15. Deployment Checklist

Before enabling JWT verification on an endpoint, verify:

1. [ ] Endpoint/resource is resolved from protected routing and mapped to an explicit internal identifier.
2. [ ] Tenant and client contexts are used only when authenticated or mapped server-side under control.
3. [ ] Policy is loaded from a trusted registry; never constructed from unverified headers or claims.
4. [ ] Permitted issuers and key sources are bound to the right endpoint/tenant/client.
5. [ ] If iss is used as a hint, it only searches a configured allowlist and is re-checked after verification.
6. [ ] Audience is specified for the concrete resource server; tokens meant for other APIs are rejected.
7. [ ] Token profiles distinguish access tokens, ID tokens, and specialized JWTs.
8. [ ] Algorithm allowlists, key metadata, JWKS URIs, and cache policies are established beforehand.
9. [ ] No broad fallback exists for missing policy, unknown issuer, unfound key, or JWKS failure.
10. [ ] After cryptographic verification, iss, aud, time, tenant/client binding, and required claims are checked.
11. [ ] Authorization is performed separately by action and resource.
12. [ ] Policies have versioning, audit trails, rotation/disable procedures, and change tests.

## 16. Relevant Standards

- **RFC 7519 — JSON Web Token (JWT):** issuer, audience, and registered JWT claims.
- **RFC 7515 — JSON Web Signature (JWS):** protected header and signature verification.
- **RFC 7517 — JSON Web Key (JWK):** key structure and JWK Set.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/audience validation, algorithm selection, and preventing cross-JWT confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile dedicated to JWT-formatted OAuth access tokens.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** metadata discovery and authorization server endpoints.
- **OpenID Connect Discovery 1.0:** OpenID Provider metadata discovery mechanism; must be used alongside a trusted issuer registration process.

**Core principle:** Select policy from server context and a managed trust list. Unverified headers/claims may only be used narrowly to match or narrow down already permitted options. Then verify cryptography, issuer, audience, time, and token profile before constructing an identity; finally, evaluate permissions on the resource.
