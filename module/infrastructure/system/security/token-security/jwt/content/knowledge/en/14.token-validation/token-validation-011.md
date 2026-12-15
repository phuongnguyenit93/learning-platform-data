# Use Claims Only After Completing All Checks

## 1. Why Must There Be a Clear Boundary Before Using Claims?

A JWT carries claims such as issuer, subject, audience, timestamps, scope, role, or tenant. This data often directly drives identity and access permissions inside the application. However, being able to read the payload or parse the JSON does not mean the claims are trustworthy.

Before verification finishes, the token remains sender-supplied data. An attacker can forge a payload with someone else's subject, inject an admin role, swap the audience, alter expiration times, or claim another tenant. If a system component reads the payload and acts on it right away, subsequent security controls can become meaningless.

A JWT may produce a usable claims context only after all mandatory checks under policy succeed, including:

- Input and serialization match the expected format and stay within resource bounds.
- Validation policy is selected from trusted context.
- Algorithm and key source are permitted; key is compatible with algorithm and intended usage.
- JWS signature is verified or JWE authenticated decryption succeeds.
- Token profile and token type match the endpoint.
- Issuer, audience, subject, time bounds, and required claims are valid.
- Revocation, replay, or client/tenant/session bindings pass if enabled by policy.
- All nested JWT layers are fully verified in proper order.

Only then may the application construct a validated token context object and pass it to the authorization step. This establishes a clean boundary between raw external data and policy-verified data.

This content belongs to Security - JSON Web Token (JWT) and applies generally across all languages and platforms, independent of Java or Spring Security.

## 2. Being Parseable Does Not Equal Being Verified

A library can read the header and payload without checking the signature. Operations like decode, parse, deserialize, or extracting claims only indicate that the data can be interpreted according to a structure.

| State | What has completed | May claims be used for identity/permissions? |
| --- | --- | --- |
| Token just received | No checks yet | No |
| Base64URL decoded | Bytes read | No |
| Header/payload parsed | JSON and claims read | No |
| Key selected | Key candidate located | No |
| Signature valid or JWE authenticated decryption succeeded | Cryptographic proof passed | Not yet; profile and claims must still be checked |
| Claims and all mandatory checks passed | Token satisfies selected policy | Can construct validated token context |
| Authorization passed | Principal is permitted to perform the specific action | Can execute the operation per permissions |

Do not use an unverified payload to:

- Identify the logged-in user.
- Assign roles, scopes, or administrative privileges.
- Select a tenant or access tenant data.
- Select an issuer, JWKS source, or allowed algorithms.
- Decide whether the token is still valid or unrevoked.
- Create audit records claiming a specific principal performed an action.
- Forward identity or privileges to another service.

Certain fields may be preliminarily parsed to perform policy-permitted technical steps—for example, reading alg/kid to locate a key candidate within a trusted key set. Even so, those values are not yet treated as identity or permissions and must never alter trust policy.

## 3. Complete Validation Pipeline Before Creating Context

An end-to-end flow can be divided into stages. Exact ordering may vary somewhat depending on JWS/JWE and token profile, but mandatory steps must never be skipped.

~~~mermaid
flowchart TD
    A["Receive request and raw JWT"] --> B["Extract exactly one token, check limits"]
    B --> C["Select policy from trusted endpoint/resource context"]
    C --> D["Strictly parse JOSE header"]
    D --> E["Check alg, typ, crit, and select trusted key"]
    E --> F["Verify JWS or authenticated decrypt JWE"]
    F --> G{"Cryptographic proof valid?"}
    G -- "No" --> X["Reject"]
    G -- "Yes" --> H["Verify nested JWT if present"]
    H --> I["Check token profile and claims"]
    I --> J["Check time, issuer, audience, and subject"]
    J --> K["Check jti, revocation, and binding if required by policy"]
    K --> L{"All mandatory checks passed?"}
    L -- "No" --> X
    L -- "Yes" --> M["Create validated token context"]
    M --> N["Authorization by action and resource"]
    N --> O{"Permitted?"}
    O -- "No" --> Y["Deny operation"]
    O -- "Yes" --> P["Execute operation"]
~~~

### 3.1. Input Validation

Before running cryptography, validate token origin, token count, Compact/JSON Serialization format supported by the endpoint, total size, and per-segment size. Reject duplicate headers or ambiguous token sources per policy.

Never truncate, auto-repair, concatenate, or normalize malformed tokens to try continuing. Preserve the exact original string needed for JWS verification.

### 3.2. Selecting Policy and Key Source

Policy must be selected from endpoint, resource, authenticated tenant/client context, or trusted registry. Unverified headers are used only to match allowlists and find keys in a store already bound to the issuer.

Never let unverified claims create new issuers, pick arbitrary audiences, fetch URLs in jku/x5u, or expand algorithms.

### 3.3. Cryptographic Verification

For JWS, the library must verify the signature/MAC over the exact original signing input. Do not parse JSON and re-serialize it to verify a modified string.

For JWE, use plaintext only after authenticated decryption completes and the authentication tag is valid. If the profile requires an issuer signature inside the JWE, proceed to verify the nested JWS.

### 3.4. Claims and State Checks

After cryptographic proof succeeds, validate iss, aud, sub, exp, nbf, iat, typ/profile, data types, required claims, and context bindings. If required by policy, check jti, session, denylist, introspection, DPoP, or mTLS bindings.

Only when all mandatory steps pass should the verified context be created. Never return a partial context while a critical check is still pending.

## 4. Defining Validated Token Context

A validated token context is an internal representation of verified identity and claims. It is not a new JWT, not a raw payload, and not an arbitrary copy of every field in the token.

The context should contain only the data subsequent steps actually need:

| Component | Possible contents | Source |
| --- | --- | --- |
| Validation policy | Applied policy ID and policy version | Trusted config registry |
| Issuer | Verified issuer matched to policy | Post-verification iss claim |
| Subject | Verified subject per issuer/profile | Post-verification sub claim |
| Audience | Audience verified for resource server | Post-verification aud claim |
| Token profile | Verified token type per profile | Post-verification header and claims |
| Time | Verified iat, exp, nbf if present | Post-verification claims |
| Client/tenant/session | Verified bindings | Claims combined with trusted context |
| Scope/permissions | Values permitted by profile | Post-verification claims |
| State | Revocation/replay/binding check results if applicable | State store and validator |
| Assurance | Verified ACR/AMR or authentication details if required by profile | OIDC/profile claims and policy |

Illustrative logical representation:

~~~json
{
  "validation": {
    "policyId": "invoices-api-access-token",
    "policyVersion": 7,
    "cryptographicVerification": "passed",
    "claimsValidation": "passed",
    "revocationCheck": "passed"
  },
  "identity": {
    "issuer": "https://identity.example.org/",
    "subject": "user-123"
  },
  "resource": {
    "audience": "https://api.example.org/invoices",
    "tenant": "tenant-blue"
  },
  "authorizationInput": {
    "scopes": ["invoice:read"]
  },
  "time": {
    "issuedAt": 1893456000,
    "expiresAt": 1893456900
  }
}
~~~

This is an illustrative example, not a standard schema. An actual context should be a clearly structured internal object, immutable once created, and free of the raw bearer token unless specifically required.

### 4.1. Context Must Be Bound to the Applied Policy

Storing only issuer and subject is sometimes insufficient to capture verification scope. Retain the policy ID/profile and verified audience/resource so downstream code cannot interpret the same claims for another purpose.

If policies change, knowing which policy version created the context matters. For long-lived requests or sensitive operations, re-checking current state or binding to policy version may be needed.

### 4.2. Disallow Arbitrary Context Construction

Only the component responsible for validation may construct a validated context. Do not expose public constructors or APIs letting business logic create a context by passing caller-supplied issuer, subject, roles, or claims.

Fields like cryptographicVerification = passed must only be set after the library returns success. Never use a boolean defaulting to true or a mutable object populated incrementally from raw payloads.

## 5. Admit Only Verified Claims into Identity

Once validation succeeds, the system may create a principal/identity context. Interpret claims according to the exact issuer and profile.

### 5.1. Subject Identification

Never assume sub is always a username, email, or end user. It may represent a user, client, workload, or another entity.

In multi-issuer systems, internal identity should combine issuer with subject or use a verified mapping:

~~~text
identity_key = trusted_issuer + verified_subject
~~~

Do not merge two identical sub strings from two issuers into one identity without a trustworthy account-linking workflow.

### 5.2. Interpreting Scopes and Roles

Scope, role, permission, or group claims do not share identical semantics across issuers. An admin value minted by issuer A does not necessarily equal admin from issuer B. Likewise, scope invoice:read does not automatically grant read access to every invoice across every tenant.

Map permission claims only when:

- The issuer is authorized to issue that claim.
- The token profile clearly defines semantics.
- The audience matches the resource server.
- Values and data types have been verified.
- Application policy defines how to translate the claim into permissions.

Never read roles from an unverified JWT, nor automatically turn any claim named role/permissions into executable privileges.

### 5.3. Custom Claims

For tenant_id, department, account_status, or other custom claims, verify schema, namespace, issuer authority, and alignment with request context.

For instance, tenant in the token must match the independently identified tenant context if required by policy. Never let an unverified tenant claim choose the tenant database or data partition to query.

## 6. Separating Claims Validation from Authorization

A validated context answers only what the token says and whether it satisfies the validation policy. It does not by itself answer every access request.

| Stage | Question | Example |
| --- | --- | --- |
| Authentication/token validation | Was the token issued by a trusted issuer, meant for this API, and still valid? | iss/aud/exp/signature passed |
| Identity resolution | Which principal does the token represent within the issuer's domain? | identity key = iss + sub |
| Authorization | Is the principal permitted to perform this action on this resource? | Has invoice:read and access to the specific invoice |
| Business validation | Is the operation valid under current business state? | Locked or paid invoice cannot be modified |

For example: a token with scope invoice:read may still be barred from reading an invoice belonging to another tenant or an invoice the subject lacks access to. Authorization must combine the validated context with policy and current resource state.

Never use a role=admin claim to bypass permission checks on specific resources, tenants, or actions.

## 7. Do Not Re-Parse JWTs Downstream

A common architectural flaw occurs when a gateway verifies a token and then forwards the raw JWT to multiple backend services, each decoding the payload on its own and trusting claims without performing full validation.

This creates multiple interpretations and multiple trust boundaries:

- The gateway may validate issuer/audience, while a downstream service ignores audience.
- A service might read roles from the payload prior to verification.
- Parsers might handle duplicate JSON members differently.
- A service might rely on stale JWKS caches or outdated policies.
- Client-sent headers might be confused with internal metadata generated by the gateway.

Two common patterns address this:

### 7.1. Each Service Verifies the Token Independently

The gateway forwards the bearer token; each resource server verifies signature, issuer, audience, profile, and claims under its own policy.

This suits architectures where each service is an independent resource server. The token must carry an audience matching the receiving service; never assume an access token intended for the gateway also covers all backend services.

### 7.2. Gateway Forwards an Internal Identity Context

The gateway verifies the token and then produces a protected internal context or internal assertion. Downstream services trust that context only when:

- The gateway-to-service channel is authenticated and sender-restricted.
- The context carries integrity protection or travels over a designed trusted mechanism.
- Client-sent headers with identical names were stripped/overwritten at the gateway.
- The context specifies issuer, subject, audience/resource, policy, and needed claims.
- Downstream services verify the context suits their endpoint and permissions.

Never pass a header like X-User-Role or X-Authenticated-User across the network and trust it simply by header name. Prove who created it, protect integrity, and prevent client spoofing.

## 8. Forwarding Claims and the Principle of Least Privilege

Do not forward all claims in a JWT to every component. Claims may contain personal info, sensitive data, or permissions irrelevant to the receiving service.

When creating an internal context or token:

- Retain only claims needed for the specific purpose.
- Preserve issuer/subject and policy provenance needed for interpretation.
- Scope permissions/scopes to the receiving audience and service.
- Do not forward refresh tokens, raw bearer tokens, or private data unnecessarily.
- Never escalate privileges during token translation or claims mapping.
- Bound the lifetime of internal assertions/contexts.
- Protect the transport channel and authenticate sending/receiving services.

If downstream needs its own token, use token exchange or issue a credential dedicated to that audience rather than reusing a broad-scoped access token.

## 9. Avoid Using Unverified Claims in Logs, Caches, and Error Handling

Unverified claims remain attacker-controlled data. Writing them into logs, caches, or metrics prior to verify can cause:

- Log injection via strings containing control characters.
- Misattributing events to forged subjects or tenants.
- Cache poisoning if cache keys derive from unverified sub/tenant.
- Creating forged revocation/replay entries.
- Skewing security analytics or audit trails.

Prior to verification, logs should use request ID, endpoint ID, token size, and generic error codes. Never log raw tokens, Authorization headers, or payloads.

Even after verification, minimize logged data under least privilege. Claims like email, groups, tenant, scope, or personal data should not be logged in full unless required for auditing.

Caches must also be scoped by policy and issuer. Never use sub alone as a global key. Never cache a successful verification result indefinitely; time status, revocation, key rotation, and policies can change.

## 10. Error Handling and Partial State

The validation pipeline must yield an unambiguous outcome: complete success or rejection. Never return a context with a verified subject while the revocation check failed, or valid claims while audience went unchecked.

| Scenario | Outcome |
| --- | --- |
| Only payload parsed | No identity context |
| Invalid signature or JWE tag | Reject |
| Valid signature, wrong issuer/audience | Reject |
| Valid claims, expired token | Reject |
| Valid profile, revoked token | Reject |
| Policy requires revocation, store unavailable | Handle per failure policy; reject for mandatory/sensitive requests |
| Valid token, authorization fails | Deny operation |
| All validation passes, business rule fails | Reject per business rule |

Never use fail-open logic to turn a check error into success. If a check is optional, policy must say so upfront; never skip it dynamically based on a runtime error.

## 11. Pseudocode Constructing Context Only After Validation Completes

The pseudocode illustrates a JWS access-token flow. Cryptographic functions must use an appropriate JOSE library:

~~~text
function authenticateRequest(request):
    endpoint = resolveTrustedEndpoint(request)
    policy = trustedPolicyRegistry.select(endpoint)
    require policy exists

    rawToken = extractExactlyOneAllowedToken(request)
    require rawToken satisfies size and syntax limits

    parsed = strictParseJws(rawToken)
    header = parsed.protectedHeader
    require header.alg in policy.allowedAlgorithms
    require header.typ matches policy.requiredTokenType

    key = trustedKeyResolver.resolve(
        issuer = policy.issuer,
        kid = header.kid,
        algorithm = header.alg
    )
    require key is compatible with policy
    require joseLibrary.verifyJws(rawToken, key, policy.allowedAlgorithms)

    claims = parseVerifiedClaims(rawToken)
    require validateIssuer(claims.iss, policy)
    require validateAudience(claims.aud, policy)
    require validateSubjectAndRequiredClaims(claims, policy)
    require validateTimeClaims(claims, policy, trustedServerClock)
    require validateTokenProfile(claims, header, policy)

    if policy.checkRevocation:
        require revocationStore.isAvailable
        require not revocationStore.isRevoked(claims.iss, policy.profile, claims.jti)

    if policy.requireClientOrTenantBinding:
        require validateBindings(claims, request.trustedContext, policy)

    context = createImmutableValidatedTokenContext(
        policyId = policy.id,
        policyVersion = policy.version,
        issuer = claims.iss,
        subject = claims.sub,
        audience = claims.aud,
        profile = policy.profile,
        permittedClaims = selectClaimsAllowedByPolicy(claims, policy)
    )

    return context

function handleRequest(request):
    tokenContext = authenticateRequest(request)
    require authorizationPolicy.allows(
        tokenContext,
        action = request.action,
        resource = request.resource
    )
    return executeBusinessOperation(request)
~~~

For JWE, replace JWS verification with authenticated decryption per the alg/enc allowlist; parse plaintext only after the tag verifies. If nested, verify each layer per policy. If policy does not require revocation or binding, those steps are omitted; once marked mandatory, however, they must never be bypassed on error.

## 12. Testing the Verified Claims Boundary

| Group | Test case | Expected outcome |
| --- | --- | --- |
| Decode/parse | Payload has sub=admin, invalid signature | No identity context created |
| Signature | Valid signature, wrong iss | Reject |
| Audience | Valid signature, aud for another API | Reject |
| Profile | Right typ, wrong token profile/claims | Reject |
| Time | Expired exp or unreasonable iat | Reject |
| Revocation | Revoked token | Reject |
| Store failure | Mandatory revocation store unreachable | Apply failure policy, do not assume active |
| Binding | cnf/client/tenant mismatch | Reject |
| Nested | Valid outer JWE, invalid inner JWS | Reject completely |
| Context | One validation step incomplete | No usable context |
| Authorization | Valid context lacking resource permissions | Deny operation |
| Downstream | Client sends forged identity headers | Gateway strips/overwrites; service trusts only protected internal context |
| Logging | Forged token with control characters or sensitive claims | No log injection, no raw token logged |

Include architectural tests proving that only the validation component can construct a validated context. Business components should have no alternative path via decoding raw JWTs.

## 13. Deployment Checklist

1. [ ] Parse/decode is cleanly separated from verify/decrypt; raw payloads never construct identities.
2. [ ] Policy is selected from endpoint/resource and trusted context.
3. [ ] Algorithms, key source, and key type are checked prior to cryptography.
4. [ ] JWS is verified on original signing input; JWE exposes plaintext only after authenticated decryption succeeds.
5. [ ] Nested JWTs are fully verified layer by layer if used by profile.
6. [ ] Token type/profile, issuer, audience, subject, time bounds, and required claims all pass.
7. [ ] jti, revocation, session, replay, and bindings are checked when required by policy.
8. [ ] No partial context is created while mandatory checks remain incomplete.
9. [ ] Validated token context records policy ID/version, issuer, subject, audience, and profile.
10. [ ] Context is produced by the validation component, strongly structured, and immutable against arbitrary edits.
11. [ ] Claims map per issuer/profile semantics; roles/scopes are not assumed equivalent across issuers.
12. [ ] Authorization is enforced separately per action and resource.
13. [ ] Downstream services do not decode raw tokens and blindly trust claims; internal identity contexts are protected.
14. [ ] Logs/caches do not use unverified claims and store no raw tokens/secrets.
15. [ ] Every error in a mandatory step rejects; no silent fail-open behavior.
16. [ ] Negative tests exist for each step and verify no context emerges when validation is incomplete.

## 14. Reference Standards

- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set and registered claims.
- **RFC 7515 — JSON Web Signature (JWS):** signing input and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** authenticated encryption and decryption.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification, issuer/audience, explicit typing, and preventing token confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token validation rules and profile claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** token state checking.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to proof-of-possession.

**Core principle:** Claims become trusted input only after the entire validation policy passes. Construct an explicit validated token context at the verification boundary, pass only required claims to authorization and business logic, and prevent any component from reverting to trusting raw payloads.
