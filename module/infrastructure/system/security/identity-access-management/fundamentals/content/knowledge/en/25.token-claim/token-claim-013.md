# Claim Validation

Claim validation is the process of checking whether the statements in a token satisfy the contract accepted by the recipient. A token with a valid signature can still be intended for another API, come from an issuer not trusted in this context, be expired, or lack information required for the access decision.

In an IAM system, verification must answer three questions sufficiently: who protected the data, whether the token matches its intended purpose, and whether the claims fit the request being processed. This lesson uses signed JWT access tokens as its primary example, while distinguishing ID tokens and opaque tokens.

## 1. Reading Claims Does Not Mean Trusting Claims

An application can Base64url-decode a JWT payload and read:

```json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://api.training.example.org",
  "roles": ["training.tenant-admin"]
}
```

This is illustrative data, not a complete token or proof that the user holds administrative rights. Before using the role, the API must verify the token's protection mechanism and all conditions of the supported contract.

Distinguish the processing layers:

| Layer | Primary question |
|---|---|
| Parse | Does the token match the structure supported by the system? |
| Cryptographic verification | Is the signature valid under trusted algorithms and keys? |
| Claim validation | Are issuer, audience, time constraints, data types, and constraints valid? |
| Authorization | Is the subject allowed to perform this action on this resource? |

Success at one layer does not replace the remaining layers. In particular, a valid signature does not prove the caller may read all application data.

## 2. Identify the Profile Before Validating

Never have a single generic "accept any JWT" function shared across all purposes. First specify which token types the API accepts, from which issuers, and under which profile.

[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1) defines registered claims without requiring every JWT to contain all of them. Application profiles can impose stricter requirements. For example, [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html#section-2) requires JWT access tokens under that profile to have `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`, to be signed, and to be typed appropriately via `typ`; the `none` algorithm must not be used.

Development teams should publish a contract such as:

```text
Accepted type: JWT access token per agreed profile
Issuer: exact value in trusted connection configuration
Audience: identifier of the training API
Algorithms/keys: set configured for this issuer
Required claims: per profile and application requirements
Custom claims: tenant_id with defined type and semantics
Permission policy: scope, role, and relationship to resource
```

The example above is a checklist of configuration decisions, not a complete runtime config. If an issuer uses a profile other than RFC 9068, validate per the explicitly supported contract; never switch profiles after a token fails in order to force acceptance.

## 3. Bind Claims to a Trusted Source

Before consuming claims to grant access, the verification layer must bind algorithm, key, and issuer. Never trust a key merely because the token carries it or provides a key-fetch URL. Headers `alg` and `kid` are untrusted inputs, not authority to alter security configuration.

[RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html#section-3) guides validating algorithms, key sources, issuer/audience, and using explicit rules to avoid confusion across JWT types. URLs such as `jku` or `x5u` must not automatically become trusted sources just by appearing in a token.

In multi-issuer systems, an application may read an unverified value to route to an allowed configuration set. However, that is only candidate selection: before granting access, signature and issuer must still be verified against the chosen configuration.

Design bug example: the training API accepts any JWT with a valid signature against any public key found on the Internet. A sender can fabricate their own issuer and tokens. A configured trust relationship is required, not just a mathematically valid signature check.

## 4. Validating Claim Schemas and Values

Common claims serve different roles:

| Claim | Meaning | What to check against |
|---|---|---|
| `iss` | Issuer | Configured issuer |
| `sub` | Subject | Subject namespace and type |
| `aud` | Intended recipient | Corresponding API or client identifier |
| `exp` | Expiration | Current time |
| `nbf` | Not valid before this timestamp | Current time |
| `iat` | Issued-at timestamp | Token age policy if any |
| `jti` | Token identifier | Tracking or anti-replay policy if any |

Per RFC 7519, `aud` can be a string or an array of strings; the timestamps above use NumericDate, meaning seconds under Unix convention. Do not interpret milliseconds as seconds. See [RFC 7519, Sections 2 and 4.1](https://www.rfc-editor.org/rfc/rfc7519.html).

For specific contracts, verify both data types and presence. For example, the illustrative app specifies `roles` as an array of strings, `scope` as a space-delimited scope string, and `tenant_id` as a non-empty string. Do not convert an object to a string to match roles, or treat `null` as a privileged default value.

A strict parser policy can reject JSON containing duplicate claim names so components do not interpret them differently. This choice must be consistent across implementations; do not let a gateway read one `aud` value while the API reads another from the same message.

Unrecognized claims do not grant new permissions. Conversely, missing required claims must cause validation to fail; never backfill `exp` with a new timestamp so an expired or undated token becomes valid.

## 5. Issuer, Subject, and Audience Must Fit the Context

### Issuer

Match issuer per profile rules and trusted configuration. Do not use substring checks, domain suffix checks, or tweak trailing `/` characters to accept an issuer differing from the agreed value.

For example, `iss.contains("identity.example.org")` is not a valid issuer check. The application must verify the exact expected identifier and bind verification keys to that issuer.

### Subject

`sub: "user-42"` from issuer A is not automatically the same person as `sub: "user-42"` from issuer B. Systems should map subjects within the connection/issuer namespace per contract, never using a bare `sub` string to merge identities.

Furthermore, a subject can represent a workload in some grants. Never infer that every token with `sub` represents an interactively logged-in human.

### Audience

If the training API requires audience `https://api.training.example.org`, a token intended solely for the reporting API does not satisfy requirements even if from the same issuer and unexpired.

Illustrative logical matching example for the contract:

```text
audiences = readAudienceAsStringOrStringArray(claims)
require audiences.containsExact(TRAINING_API_AUDIENCE)
```

Do not match by URL prefix or use role `admin` as a reason to skip audience. If the profile also constrains additional audiences or other requirements, enforce all of them.

## 6. Expiration, Clock Skew, and Token Age

Example abbreviated payload with hypothetical timestamps:

```json
{
  "iat": 1799999940,
  "nbf": 1799999970,
  "exp": 1800000300
}
```

Suppose the verification clock reads `1800000000`. The token has passed `nbf` and has not reached `exp`. These numbers illustrate arithmetic, not an actual session time.

With zero leeway, basic time rules are:

```text
If nbf present: now >= nbf
If exp present: now < exp
```

Applications may use small clock leeway per profile and policy. Leeway must be explicitly bounded, time synchronized, and operationally monitored. Never raise leeway to hours merely to hide clock errors or extend access.

`iat` indicates issuance time; it does not replace `nbf` or `exp`. If the application requires tokens not to exceed a maximum age or not to be issued too far in the future, that must be an explicitly defined and enforced rule.

Likewise, a new token's issuance time does not prove the user recently re-authenticated. In flows with refresh tokens, requiring recent authentication needs appropriate signals and rules rather than inspecting `iat` alone.

## 7. ID Token Claims Are Verified Against the Login Transaction

An ID token enables the client to verify authentication results, so its audience must bind to that client. It does not become an API access token merely by sharing the JWT format.

In OpenID Connect, if the request sent a `nonce`, the ID token must carry the matching nonce and the client must verify it against the initiated transaction. Other requirements around audience, authorized party, authentication level, or authentication time depend on the applicable case. See [OpenID Connect Core, Section 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

Thus, clients must not merely check "nonce exists"; they must verify the exact value and transaction state per supported flow. Also never take a valid ID token of client A to establish a session for client B.

If an administrative task requires recent authentication or a specific assurance level, check `auth_time`, `acr`, and `amr` per policies agreed with the identity provider. Having an admin role does not by itself prove MFA or step-up authentication requirements were met.

## 8. Scope, Role, and Tenant Must Be Interpreted per Contract

After verifying the token, authorization claims still need checking at the specific operation. Consider the training app example:

```text
require tokenIsValidForTrainingApi
require scopes.containsExact("courses:write")
require recognizedRoles.contains("training.instructor")
require subjectIsAssignedTo(course)
require principalTenant == course.tenantId
```

This is an illustrative policy. There is no universal rule that every application must check this exact set of conditions.

Interpretation mistakes to avoid:

- Using substring search for `read` instead of exact scope element matching.
- Treating `admin` from any issuer as internal administrative privilege.
- Treating a verified email as proof of administrative permission.
- Comparing only tenant in the request without checking the resource's tenant.
- Treating a role in a token as permission to read or edit every object in the app.

If a policy-required claim is missing, never infer a broader-privilege value. Reject the operation or fall back to a pre-designed lookup mechanism; never trust supplemental client-sent data to substitute for missing claims.

## 9. Opaque Tokens Also Require Metadata Checks

Opaque tokens do not provide a payload for the API to read directly. The API can use introspection against a trusted endpoint, with appropriate authentication and transport protection. [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) defines `active` and optional response metadata.

`active: true` does not replace policies on scope, target resource, and business conditions. The contract with the AS must define which data is returned and how resource binding is ensured. Never assume missing `aud` means the token works at every API.

Metadata caching can expose stale state to the API after a token is revoked. When responses include `exp`, do not cache past that deadline; cache duration must also align with the system's revocation target. Never treat introspection timeouts as active results, and never extend caches indefinitely to keep granting access.

For both JWTs and opaque tokens, point-in-time verification does not guarantee the account or permissions will not change afterward. Privileged tasks may need additional state checks by design.

## 10. Implementation in Java Applications

Spring Security Resource Server supports JWT validation via `JwtDecoder` and validators. Documentation covers issuer/time checks, audience configuration, and adding `OAuth2TokenValidator`. See [Spring Security: JWT validation](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).

When configuring, verify the behavior of the version in use against the API contract. Do not assume merely enabling Resource Server automatically enforces every custom claim, token type, audience, or tenant condition of the application.

A layered architecture may consist of:

```text
HTTP Request
  -> Token extraction filter
  -> Token and profile claim validation
  -> Principal normalization per contract
  -> Recognized authority mapping
  -> Operation and resource policy
  -> Business logic
```

Validators must be composed properly. When adding tenant or audience checks, avoid accidentally replacing and losing required issuer/expiration validators. Avoid having multiple components independently decode tokens under conflicting rules and pass unverified results into principals.

## 11. Scenarios to Design for Rejection

The following table lists illustrative cases when building API checks, not test results from a specific app:

| Scenario | Expected result under illustrative contract |
|---|---|
| Invalid signature or disallowed algorithm | Reject token |
| Issuer not among trusted connections | Reject token |
| Valid token but audience is another API | Reject at training API |
| Past `exp`, outside allowed leeway | Reject token |
| Before `nbf` outside allowed skew | Do not accept token yet |
| Required claim missing or wrong type | Reject per profile |
| ID token presented instead of access token | Reject per token-type rule |
| Valid token lacking permission on the course | Deny operation |
| Resource tenant outside permission scope | Deny cross-tenant access |

Logs should distinguish cryptographic, issuer, audience, timing, schema, and policy failures. Caller responses must fit the protocol and avoid disclosing sensitive details; never write full tokens to logs for diagnostics.

## 12. Self-Check

**A token has a valid signature and admin role, but its audience is another service. Should it be accepted?**

No. Permissions inside a token do not change which recipient the token was issued for.

**Is a token missing `exp` always invalid under every JWT standard?**

There is no universal requirement like that across all JWTs in RFC 7519. However, if the API's profile requires `exp`—such as RFC 9068—a token missing that claim must be rejected.

**Does having `jti` automatically prevent reusing a bearer access token?**

No. A token identifier is only data. Using it to detect or prevent replay requires state storage and an appropriate policy; ordinary bearer access tokens can be used across multiple valid requests.

**After claim validation succeeds, can resource ownership checks be skipped?**

No. Claim validation establishes a trusted input context per contract; resource policy decides whether the current operation is allowed.

Claim validation is effective when tied to an explicit profile and a concrete trust relationship. Verify data before consuming it, enforce the token's intended purpose, and keep permission decisions bound to the actual resource.
