# Collecting Claims from Trusted Data Sources

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This lesson applies to JWT security systems in general, independent of programming language, library, or framework.

## 1. What Are Claims and Why Do Data Sources Matter?

A **claim** is a statement about a subject or related context, represented as a name–value pair in the JWT payload. For example:

- `sub`: the subject the token refers to;
- `iss`: the organization or service issuing the token;
- `aud`: the intended recipient of the token;
- `exp`: the timestamp when the token expires;
- `scope`, `roles`, `tenant_id`: claims that may carry permission or context information depending on system design.

When signing a JWT, **the issuer is responsible for the claims issued**. The signature only enables recipients to detect whether the payload was altered and verify the signing source. The signature **does not turn false, stale, or unauthorized input data into truth**. Therefore, payload preparation must establish where each claim comes from, who has authority to assert it, and whether it remains valid at the time of token issuance.

Distinguish two concepts:

- **Trusted data source:** a system or evidence verified for authenticity, integrity, scope of authority, and freshness for a specific claim type.
- **Accessible data source:** any system returning data, including internal databases, HTTP headers, request bodies, or an externally received JWT. Merely being able to access a source **does not mean** the data is eligible to be placed directly into a JWT.

**Core principle:** Every claim must have a clear **authoritative source** and **issuance rule**. A source may be trusted for a display name while having no authority to grant administrative privileges.

## 2. Identifying the Authoritative Source per Claim

No single source list fits every system. The following table illustrates how responsibilities are divided:

| Source | Data It Can Provide | Trust Conditions and Limitations |
| --- | --- | --- |
| Internal identity system | Stable identifier, account status, subject type | Authenticated or backed by valid evidence; mapped to the exact record and tenant |
| Federated identity provider (IdP/SSO) | External identifier, authentication time and method | Verify exact issuer, signature, audience, lifetime, and nonce/state if required by protocol; use only attributes the IdP has authority to assert |
| Client registry / authorization server | Client identity, allowed grants, permitted audience and scope | Determined from server configuration; never trust client self-asserted permissions |
| Authorization system (IAM/Policy Engine) | Effective permissions, granted scopes, resource/tenant roles | Check policy, request context, and grant status; do not blindly copy role lists |
| Directory, organization system, or tenant management | Membership, organizational unit, organization status | Verify record is active and accurately bound to the subject/tenant |
| Business service | Business attributes needed by the resource server | Use only if that service is the canonical source for the attribute and the recipient genuinely needs it |
| Token issuance service itself | `iss`, `iat`, `exp`, `nbf`, `jti`, token type, signing policy | Use the issuer's trusted configuration and clock |
| Requesting client | Desired scope/audience, tenant selection, flow parameters | **Strictly a request proposal/input**; always verify and constrain by policy |

A system may implement multiple roles within one service or distribute them across many systems. **Where data is stored does not determine its trustworthiness**; you must define who holds authority to state the truth for each claim.

### 2.1. Identifying the Verified Subject

Do not assign `sub` based solely on a caller-supplied `username`, email, or `user_id`. The standard flow is:

1. An appropriate authentication mechanism (verified login session, certificate, validated grant, valid assertion, etc.) establishes an **authenticated identity context**.
2. The system maps that identity to a stable identifier within the issuer's domain; for example, using the pair **(external issuer, external subject)** in federated identity scenarios.
3. Verify the subject's status, tenant binding, and permission to use the issuance flow.
4. Only then use the normalized identifier to construct `sub`.

Emails and display names can change over time or collide across organizations; they should not be assumed to be unique identity keys. For service-to-service tokens, the subject may be a **client or workload**, rather than a human user.

### 2.2. A Trusted Identity Does Not Imply Trusted Permissions

An IdP may be trusted to assert "subject A just logged in" without necessarily being authorized to decide "A is an administrator of tenant B." Similarly, an application might retrieve user groups from a directory but still require a policy engine to translate groups into actual access permissions.

For example, the system must only include `orders:refund` in `scope` when all relevant factors are simultaneously satisfied: the subject's effective permissions, client permissions, audience, grant, tenant, and business policy. A `role=admin` claim in a request or external token **does not automatically become an internal role**.

## 3. Designing a Data Contract for Claims

Before writing claim-collection code, establish a **claim mapping contract** describing at minimum:

- **Name and semantics:** what the claim represents; whether it is a standard JWT claim, a protocol-profile claim, or a custom claim?
- **Authoritative source:** which system determines the value; what evidence proves it came from the right source?
- **Binding identifier:** which subject, client, tenant, session, or resource the value belongs to?
- **Transformation:** type normalization rules, value encoding, attribute filtering, merging, and conflict resolution.
- **Freshness:** how stale a value may be at most; when to re-fetch or reject?
- **Issuance rules:** which token types and audiences may receive the claim; whether the claim is required or optional; size and sensitivity limits.
- **On failure:** fail token issuance, omit optional claims, or use a valid cached value under which policy.

Abbreviated contract example for an **access token for the Orders API**:

| Claim | Authoritative Source | Pre-Issuance Processing |
| --- | --- | --- |
| `iss` | Issuer configuration | Select configured constant; never accept from request |
| `sub` | Identity store + authenticated context | Map to stable internal identifier |
| `aud` | Client registry + audience policy | Select only APIs the client is permitted to call |
| `tenant_id` | Organization membership system | Verify the subject still belongs to the selected tenant |
| `scope` | Authorization server/Policy Engine | Compute effective permissions within grant, client, audience, and tenant |
| `iat`, `exp` | Issuer clock and policy | Use NumericDate timestamps (seconds since Unix epoch), enforce TTL limit |
| `jti` | Issuer identifier generator (if used) | Generate collision-resistant value; never take from client |
| `display_name` | Profile service (if needed) | Add only for recipients that need it; consider profile lookup instead |

**Not every claim needs to appear on every token.** For instance, `scope` is commonly useful for OAuth access tokens, whereas many other access tokens use different permission structures. ID tokens meant for client identity verification have different semantics and claim sets; do not copy the same payload across all token types.

### 3.1. Distinguishing Client-Requested Input from Authorized Facts

Suppose a request contains:

~~~json
{
  "requested_tenant": "tenant-b",
  "requested_scope": "orders:read orders:refund",
  "user_id": "usr-100",
  "role": "superadmin"
}
~~~

None of these fields automatically proves that the client is allowed to operate in `tenant-b` or that the user has refund permissions. The system may use `requested_tenant` and `requested_scope` as **input criteria for computing permissions**, while `user_id` and `role` must come from verified context/sources or be ignored.

## 4. Collection and Issuance Decision Pipeline

A typical pipeline:

~~~mermaid
flowchart TD
    A["JWT issuance request"] --> B["Verify evidence and client / grant"]
    B --> C{"Trust context valid?"}
    C -- "No" --> X["Reject issuance"]
    C -- "Yes" --> D["Map subject, client, tenant"]
    D --> E["Query authoritative sources"]
    E --> F["Check source, bindings, and freshness"]
    F --> G{"Required data valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Normalize and resolve conflicts"]
    H --> I["Apply audience, scope, privacy policies"]
    I --> J{"Claims sufficient and authorized?"}
    J -- "No" --> X
    J -- "Yes" --> K["Generate system claims: iss, iat, exp..."]
    K --> L["Final payload check; sign JWT; return securely"]
~~~

**Step A — Build the authenticated context.** The inputs to claim collection must include the verified subject, validated client/grant, token type, and intended usage. If evidence comes from a federated system, verify the incoming assertion or token according to the **exact protocol** before extracting values.

**Step B — Query by context-bound identifiers.** Look up records using canonical keys, binding both subject and tenant. Never use client-supplied parameters to select another user's record.

**Step C — Verify authority, integrity, and freshness.** Verify that the source is configured for that claim type, the result belongs to the right subject, is neither revoked nor expired, and meets the required trust level. For federated sources, check signature, issuer, audience, expiry, and related constraints; for internal services, protect the transport/service authentication and authorize data access.

**Step D — Normalize/merge per contract.** Convert to agreed data types and semantics, resolve conflicting sources, constrain permission lists, and drop any fields not on the allowlist.

**Step E — Apply pre-signing policies.** Select claims according to audience, token type, intended purpose, achieved assurance level, and personal data minimization requirements. Generate system claims and perform a final payload check before signing.

## 5. Verifying Data Sources Before Trusting Claims

### 5.1. Federated Sources: Verify Evidence, Do Not Merely Decode

When reading claims from an ID token, assertion, or external JWT:

1. Accept only issuers and protocols with an established trust relationship.
2. Verify the signature using keys bound to the issuer and an **allowed algorithm**, preventing algorithm/key confusion.
3. Validate audience (`aud`), expiration (`exp`), validity start time (`nbf` if applicable), and protocol bindings such as `nonce` when required.
4. Verify the token or assertion has the right **type and purpose** to serve as input evidence; an ID token is not automatically an access token for another API.
5. Extract only claims the external issuer has **authority to provide**; apply internal mapping and policy before issuing a new JWT.

**Note:** A token being valid in signature and timestamps does not guarantee that roles or organization statuses within it can be used for internal authorization.

### 5.2. Internal Sources: Correctness Still Must Be Verified

A response from an internal service can still be wrong, stale, or fetched for the wrong record:

- Authenticate both the calling service and the data-returning service; protect transport channels and access credentials.
- Authorize the issuance service itself to read the required attributes.
- Use canonical identifiers combined with tenant; never look up permissions in tenant A and attach them to a token for tenant B.
- Validate schema, data types, record status, and version/last-updated timestamp when needed.
- Respect authority boundaries: a profile service may return `display_name` but must never "override" the `scope` result from the policy engine.
- Limit claim count, string lengths, and list sizes; never trust uncontrolled JSON or dynamic data.

## 6. Normalization, Merging, and Conflict Resolution

### 6.1. Define Clear Types and Value Domains

- **`sub`:** use a stable identifier within the issuer's exact namespace. Do not automatically lower-case or truncate characters if doing so could alter identity.
- **`aud`:** string or array of recipient identifiers per JWT structure; include only authorized audiences.
- **`iat`, `nbf`, `exp`:** NumericDate (seconds since Unix epoch); do not confuse milliseconds with seconds.
- **`scope`:** depending on the applied profile, may be a space-delimited string; do not arbitrarily change the format to one the recipient does not understand.
- **`roles`, `permissions`:** if using custom claims, clearly specify namespace, data type, tenant scope, and semantics; do not assume directory group lists equal granted roles.
- **Custom claims:** choose names that avoid colliding with registered/public claims, and design clear namespaces for claims shared across multiple systems.

For invalid fields, **do not force type coercion to produce permissions**. For example, `"admin"` must not automatically convert to `true` when policy requires a verified boolean.

### 6.2. Precedence and Conflict Rules

If two sources report differing information, do not use a "last-writer-wins" rule. Prioritize according to **claim type and agreed policy**:

| Situation | Appropriate Handling |
| --- | --- |
| Profile service reports `role=admin`, policy engine reports read-only | Use the policy engine's authorization decision; do not escalate privileges from profile |
| IdP returns old email, internal profile has updated email | Choose the canonical source for email per contract; do not default to email as identity key |
| Directory lists user in tenant X, canonical membership source shows user left X | Do not issue tenant X permission claims; verify status at canonical source |
| Permission cache is within TTL but a revocation signal exists | Prioritize the revocation signal; do not issue a token carrying revoked permissions |
| A required claim is missing/unverifiable | Halt issuance for the token type requiring that claim |
| Optional claim is missing/no longer sufficiently trusted | Omit the claim if the contract allows; do not guess values |

When multiple sources share authority, a **deterministic and testable** merge rule is required; for sensitive privilege-granting data, conflicts typically must be resolved before issuing a token.

## 7. Freshness, Caching, and Permission Changes

JWTs typically allow recipients to verify signatures independently without calling the issuer every time. This benefits performance but introduces a challenge: **permissions or account status can change right after a JWT is issued**.

When collecting claims, define:

- **Maximum freshness per claim:** account lock status and sensitive permissions typically require fresher data than display names or UI language.
- **Cache TTL:** caches must be keyed accurately by subject–tenant–client/resource; TTL must match risk level and policy; when possible, use change/revocation events to invalidate cache.
- **Handling slow/failing sources:** required claims used for authorization decisions must have a safe strategy such as denying issuance or using only policy-permitted, still-valid cached data. Never elevate permissions based on default values.
- **JWT lifetime:** the longer a token's expiration, the more easily permissions stored in the token become stale. Short-lived access tokens combined with lookup/introspection, revocation, or other controls can be chosen when rapid response is needed.
- **Checks at time of use:** the resource server must still validate the token and authorize against the specific resource; valid claims at issuance time do not replace all checks at access time.

Example: permission `orders:refund` is revoked at 10:05, while a JWT issued at 10:00 has `exp` at 11:00. If the resource server only looks at `scope` in the JWT and lacks revocation/dynamic permission evaluation, that permission may still be accepted until the token expires. Issuance design must account for this limitation.

## 8. Example: Collecting Claims for a Multi-Tenant Orders API

**Context:** A user accesses the dashboard, has authenticated via a federated IdP, and requests an access token to read orders in `tenant-a`.

Configured sources:

| Step | Source and Facts | Condition / Decision |
| --- | --- | --- |
| 1 | IdP returns external identifier `ext-73` | Accept only after verifying assertion issuer, audience, signature, timestamps, and protocol bindings |
| 2 | Identity mapping maps `(idp-1, ext-73) → usr-84` | Determine internal issuer's `sub=usr-84` |
| 3 | Tenant membership shows `usr-84` active in `tenant-a` | Permit retaining `tenant_id=tenant-a` context |
| 4 | Client registry allows `dashboard` to request `orders-api` | Select audience matching the API and current client |
| 5 | Policy engine allows `orders:read`, denies `orders:refund` | Issue only read permission, even though the request asked for both |
| 6 | Issuer creates metadata and signs | Generate `iss`, `iat`, `exp`, `jti` per config; do not place secret data in payload |

**Illustrative** pre-signing payload (timestamps are examples, not a real token):

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "usr-84",
  "aud": "https://api.example.net/orders",
  "iat": 1900000000,
  "exp": 1900000900,
  "jti": "tok-random-id-01",
  "client_id": "dashboard",
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

These claims are meaningful only if the receiving service knows how to validate them under a shared contract. Here `tenant_id` and `client_id` are **custom claims per design profile**, not mandatory claims for every JWT; the example `jti` merely illustrates an identifier, and actual implementations must generate values per policy.

**If input facts change:**

- Request sends `tenant-b` while the user does not belong to that tenant → deny issuing a token for `tenant-b`.
- A user profile returns `role=owner` but the policy engine does not grant refund permission → do not issue `orders:refund`.
- Policy engine fails to respond and the system has no valid usable permission data → deny issuing the token requiring that permission; do not add scopes automatically.
- Email changed while internal identifier `usr-84` stays unchanged → continue using the stable `sub`; do not create two identities based on email.

## 9. Technology-Agnostic Implementation Pseudocode

~~~text
function collectClaimsForAccessToken(request, verifiedContext):
    require verifiedContext.authenticated
    require verifiedContext.clientAllowedForGrant

    subject = identityStore.resolveSubject(
        verifiedContext.issuer,
        verifiedContext.authenticatedSubject
    )
    require subject.exists and subject.active

    tenant = tenantRegistry.resolveRequestedTenant(request.tenant, subject)
    require tenant.active and tenant.hasActiveMember(subject.id)

    audience = clientRegistry.authorizeAudience(
        verifiedContext.clientId,
        request.requestedAudience
    )
    require audience.allowed

    requestedScopes = parseAllowedScopeSyntax(request.requestedScope)
    grantedScopes = policyEngine.authorizeScopes(
        subject.id,
        verifiedContext.clientId,
        tenant.id,
        audience.value,
        verifiedContext.grant,
        requestedScopes
    )
    require grantedScopes.valid and grantedScopes.freshEnough

    issuedAt = trustedClock.epochSeconds()
    claims = {
        "iss": issuerConfig.issuer,
        "sub": subject.stableId,
        "aud": audience.value,
        "iat": issuedAt,
        "exp": issuedAt + issuerPolicy.accessTokenTtlSeconds,
        "jti": secureIdGenerator.next(),
        "tenant_id": tenant.id,
        "scope": formatScopes(grantedScopes.allowedSubset)
    }

    claims = claimPolicy.validateAndMinimize(claims, audience.value)
    require claims.meetRequiredSchema and claims.withinSizeLimits
    return claims

function issueToken(request, verifiedContext):
    claims = collectClaimsForAccessToken(request, verifiedContext)
    token = jwtSigner.signUsingConfiguredKeyAndAlgorithm(claims)
    auditWithoutRawTokensOrSecrets(verifiedContext, claims)
    return deliverSecurely(token)
~~~

The function assumes the authentication layer produced a trustworthy `verifiedContext`. In practice, dependency failures, timeouts, resource limits, and state consistency must be handled; fail-safe policy is part of `require`/`claimPolicy`. The example above illustrates **claim collection and source control**, not the specification of a particular authorization protocol.

## 10. Security and Privacy When Putting Data into JWTs

1. **Minimization:** include only claims the intended recipient needs for processing decisions; prefer stable IDs or references over entire profiles. Avoid placing passwords, OTPs, secret keys, ID document numbers, or unnecessary sensitive data in JWTs.
2. **Do not confuse signing with encryption:** standard signed JWSs do not keep payload contents confidential; anyone holding the token can decode the Base64URL segments. Use sensitive claims only when genuinely necessary and protected appropriately (e.g., encryption, reference tokens, or backend lookups).
3. **Limit sharing:** scopes, roles, and tenants can reveal internal structure; each audience should receive a tailored claim set on a need-to-know basis.
4. **Prevent claim injection:** use allowlists, declared schemas, and controlled payload-building APIs. Never automatically merge entire profile JSONs, headers, or request bodies into payloads; never allow external data to overwrite `iss`, `sub`, `aud`, or `exp`.
5. **Provenance tracking:** internally record policy version, data source ID, verification timestamp, and correlation ID for investigation. It is not necessary to embed internal provenance inside the JWT; avoid logging full tokens or secrets.
6. **Tenant binding:** clearly separate subject and organization. Permissions and membership must belong to the same tenant as the issued claims; never mix caches or roles across tenants.
7. **Size control:** tokens sent in HTTP headers/cookies or other channels face size limits. Excessive claims also increase leakage risk; consider storing complex permissions server-side instead of packing everything in.

## 11. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Copying `role` directly from the request | Unauthorized privilege escalation | Rely on policy engine; client only states requests |
| Using all claims from an external ID token as internal permissions | Mistakenly trusting the IdP's scope of authority | Validate input tokens, define claim mapping and internal subjects |
| Using email as `sub` without an identity contract | Broken linkage when email changes, subject confusion | Use stable IDs bound to the issuer |
| Fetching claims from cache without tenant binding | Cross-organization data leakage or misassigned permissions | Full cache keys and membership verification |
| Merging data via "last source wins" | Permissions depend on service call order | Define authoritative sources and conflict rules |
| Retaining high default privileges when permission source fails | Fail-open, excessive privileges | Fail-safe, manage freshness and TTL |
| Putting the entire profile into the JWT | Data exposure, bloated tokens, stale data | Minimize by audience, issue only necessary claims |
| Assuming permissions in a token are always fresh | Revoked permissions may still be usable | Appropriate TTL, revocation/introspection/access-time checks as needed |

## 12. Testing Checklist for Claim Collection

- **Source:** right source returning wrong subject; non-authoritative source returning role; external assertion with wrong audience/signature → no invalid claims issued.
- **Identity:** users in two tenants sharing the same email; email change; external subject collision between two IdPs → still map to the right subject and tenant.
- **Permissions:** request asks for elevated scope; client disallowed for audience; policy engine grants partial permissions → payload does not exceed privileges.
- **Time and status:** revoked membership; stale record; expired cache TTL; permission source timeout → safe policy decision.
- **Data:** source returns null, wrong type, abnormally long permission list, duplicate claims, or unknown fields → normalize, drop, or reject per contract.
- **Privacy:** unnecessary claims absent; payload contains no passwords/OTPs; logs do not store raw tokens or credentials.
- **Correctness:** every issued claim has a source and mapping rule; `iss`, `aud`, `iat`, `exp` come from trusted data; access token matches the format expected by the recipient.

## 13. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claim model, registered claim names, and NumericDate.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer/audience validation, algorithm verification, and separating token purposes.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims and profile for OAuth 2.0 JWT access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current security considerations for authorization and token flows.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): federated authentication and ID token verification rules.

**Remember:** Collecting claims is a process of **verifying sources, mapping identities, computing permissions, handling freshness, and limiting data** before the issuer signs the JWT. Every claim must have someone accountable for its accuracy, right target, and right timing; a validly signed token cannot fix the mistake of trusting the wrong data source.