# Compatibility Testing

> **Chapter:** Migration  
> **Lesson:** Compatibility Testing  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Context:** An OAuth 2.0 Resource Server currently accepting JWT access tokens is gradually migrating to opaque access tokens verified via Authorization Server introspection. During the transition, multiple versions of Clients, AS, RS, Gateways, and service dependencies may coexist.  
> **Goal:** Build a compatibility testing strategy that proves the system preserves API contracts, authentication/authorization semantics, issuer/audience/scope/lifetime, token lifecycles, error handling, and operations across all supported version combinations. Testing proves not only that each validator works, but also that old/new Clients, JWT/opaque paths, AS/JWKS, caches, deployment rollouts, rollbacks, and mixed-version fleets do not cause token confusion, privilege escalation, or downtime.

## 1. What Is Compatibility Testing in Migration?

Compatibility testing verifies that components on both sides of a migration can interact under a **published contract** across all supported versions and states.

In a JWT-to-opaque migration, a request may traverse:
- An older Client version still sending a JWT access token.
- A newer Client version receiving and sending an opaque access token.
- A Gateway running an old or new release.
- An old RS replica supporting only JWT or a new RS replica supporting dual validation.
- An AS issuing tokens under old or new policies.
- JWKS, introspection, token refresh, and revocation services rolling out independently.
- Caches and authorization policies carrying different versions during rolling deployments.

A compatibility test must prove **the right token takes the right validation path**, the principal is normalized accurately, and the shared policy produces the right decision.

In this lesson, the **JWT validation path** is the flow verifying JWTs via signature, trusted keys, and claims; the **opaque introspection path** is the flow verifying opaque tokens via a trusted AS per RFC 7662. Both paths have distinct trust roots, failure modes, and freshness guarantees.

### 1.1. Compatibility does not mean every version must accept every token

An older Client may not understand opaque tokens, and an older RS may verify only JWTs. The system can preserve compatibility by keeping legacy cohorts/endpoints during a drain window. An old binary does not have to accept the new token format if it was never designed for it.

### 1.2. Compatibility dimensions

| Dimension | Questions to answer |
|---|---|
| Protocol | Do AS/RS exchange tokens and introspection per RFC/profile? |
| Token format | Are JWT and opaque classified and verified separately? |
| Claims/metadata | Are issuer, audience, exp, scope, subject, and tenant interpreted consistently? |
| Client | Do old/new Clients fetch, store, refresh, and present tokens properly? |
| API | Are statuses, headers, bodies, and permission behavior compatible? |
| Framework | Do Spring Security/Boot versions preserve expected semantics? |
| Deployment | Are mixed replicas and rolling updates safe? |
| Cache | Do cache keys, TTLs, revoke lag, and policy versions avoid bleeding? |
| Operations | Do metrics, logs, alerts, rollbacks, and incident runbooks still work? |

### 1.3. Security compatibility is mandatory

An incompatible release might return 401 to a valid Client. However, a release that stays "compatible" by dropping audience checks, unioning scopes, or falling back between validators is a **security regression**, not a success.

### 1.4. Compatibility contracts must be versioned

Every migration policy needs a version, supported Client versions, token profiles, API behaviors, sunset dates, and an owner. When the contract changes, update contract tests and fixtures in the same release.

## 2. Compatibility Matrix: Defining Supported Combinations

You cannot test an infinite number of combinations. First list the dimensions and pick supported combinations based on the rollout plan.

### 2.1. Example version matrix

| Client | RS | AS | Token sent | Expected |
|---|---|---|---|---|
| Client v1 | Legacy RS | Legacy AS | JWT | Supported during legacy window |
| Client v1 | Dual RS | Dual AS | JWT | Supported during drain window |
| Client v2 | Dual RS | Dual AS | Opaque | Supported |
| Client v2 | Opaque-only RS | Opaque AS | Opaque | Supported |
| Client v1 | Opaque-only RS | Opaque AS | JWT | Rejected after sunset |
| Client v2 | Legacy RS | Opaque AS | Opaque | Unsupported; rollout order must prevent |
| Client v2 | Dual RS | Legacy-only AS | Opaque | Cannot work; do not enable issuance before AS |
| Client v1 | Dual RS | AS opaque issuance disabled for cohort | JWT | Supported while legacy remains in window |

### 2.1.1. Versioned config form of the support matrix

~~~yaml
compatibility:
  policy_version: migration-compat-v1
  supported_pairs:
    - client: v1
      rs: dual
      as: dual
      token_path: legacy_jwt
    - client: v2
      rs: dual
      as: dual
      token_path: opaque
    - client: v2
      rs: opaque_only
      as: opaque
      token_path: opaque
  reject_unknown_combinations: true
  fallback_between_validators: false
~~~

This YAML describes policy conceptually, not a built-in Spring Boot property schema. Production needs schema validation, allowlisted enum values, config reviews, and consistency checks across replicas.

~~~mermaid
flowchart TD
    A[Client and AS cohort selected] --> B[RS dual-capable deployed]
    B --> C[Contract and raw Bearer tests pass]
    C --> D[Enable opaque issuance for canary]
    D --> E{Compatibility gates pass?}
    E -->|No| F[Hold cohort and investigate]
    E -->|Yes| G[Expand cohort gradually]
    G --> H[Stop legacy JWT issuance]
    H --> I[Drain and revoke legacy tokens]
    I --> J[Opaque-only and retire JWT trust]
~~~

This matrix is an example. Supported/unsupported combinations must be confirmed against the deployment plan; never inadvertently treat unsupported combinations as "best effort."

### 2.2. Separate compatibility from rollout ordering

The compatibility matrix answers whether a combination is supported. The rollout plan determines the **deployment order** so unsupported combinations never arise. For instance, dual-capable RSs must be deployed before the AS starts issuing opaque tokens to a Client cohort.

### 2.3. The matrix covers more than version numbers

A single Client version may have feature flags, platform differences, or differing configs. Useful dimensions include:
- Client app/version/platform.
- AS issuance policy version.
- RS build/security policy version.
- Gateway route/config version.
- JWT issuer/key set version.
- Opaque introspection profile version.
- Authorization mapping version.
- Cache schema/policy version.

### 2.4. Bound combinations via support policy

You do not necessarily have to test the entire Cartesian product. Explicitly list supported, forbidden, and transition-only combinations. Any unlisted combination must have safe behavior: reject/maintenance/hold rollout, never guessing.

### 2.5. Test representative cases without missing risk boundaries

Prioritize:
- Oldest supported Client + newest RS.
- Newest Client + oldest supported RS if rollout can produce that pair.
- Old/new AS response profiles.
- Old/new Gateway header handling.
- Rolling deployments with replicas on two policy versions.
- Cold/warm caches and AS outages.
- Legacy drain and opaque-only sunset.

## 3. Contract-First Testing: Defining What the Contract Is

Before writing tests, document the contract between Client, AS, Gateway, and RS. A test asserting only implementation details can pass while inter-service behavior has drifted.

### 3.1. AS token issuance contract

- Client authentication method and grant type.
- Token response fields: access_token, token_type, expires_in, refresh_token if issued.
- Access token format/namespace by migration cohort.
- Actually granted scopes vs requested scopes.
- Audience/resource indicator semantics.
- Refresh rotation, reuse detection, and invalid_grant behavior.
- Revocation semantics.
- Supported Client versions and sunset.

### 3.2. AS introspection contract

- Exact introspection endpoint and caller authentication.
- HTTP method/content type/request parameters.
- active true/false semantics.
- Scope, aud, exp, sub, client_id, issuer/tenant metadata.
- Missing-field and wrong-type behavior.
- Error statuses for caller authentication, rate limits, and server failures.
- Response size/content-type and timeout budgets.
- Profile version and backward-compatible changes.

### 3.3. RS API contract

- Which token profiles are accepted at each route/host.
- Required scopes and audience.
- HTTP 401 vs 403 vs 404 vs dependency 5xx semantics.
- WWW-Authenticate challenge fields.
- CORS-visible headers if browser clients need them.
- Error body shape and safe details.
- Zero business side effects on rejected requests.
- Tenant/object access semantics.

### 3.4. Contract tests must involve both producer and consumer

The AS can publish stub/contract fixtures; the RS consumer verifies parsing and semantics. If only an RS mock generates its own JSON, AS-side contract drift goes undetected. Run tests with:
- Shared versioned fixtures.
- AS provider contract suite.
- RS consumer contract suite.
- Staging integration against actual AS builds.
- Compatibility suites whenever AS response profile versions change.

### 3.5. Do not pin implementations to optional fields

RFC 7662 does not require every AS to return aud/exp/iss. If the RS contract requires them, those are **profile-specific mandatory fields**. Contract tests must explicitly specify which fields are mandatory for this resource rather than assuming every introspection server returns the same payload.

## 4. Token Classification Compatibility

JWT and opaque tokens are both typically sent via Authorization: Bearer. Therefore the classifier must rely on an unambiguous server-side contract, never on arbitrary Client headers.

### 4.1. One credential, one validation path

- Legacy JWT namespace → JWT verifier.
- New opaque namespace → AS introspection.
- Unknown/ambiguous → reject.
- Invalid JWT signature → reject on the JWT path.
- Opaque AS timeout/inactive → reject/unavailable with exact semantics.
- No introspection fallback when the JWT path fails; no JWT fallback when the opaque path fails.
- Never try the other validator once the selected path errors.

### 4.2. Tests for the classifier

| Input class | Classifier result | Validator calls |
|---|---|---|
| Legacy JWT namespace | LEGACY_JWT | JWT only |
| Opaque namespace | OPAQUE | Introspection only |
| Unknown prefix | UNKNOWN | None |
| Ambiguous namespace | UNKNOWN/reject | None |
| JWT-shaped malformed | JWT only if contract classifies shape; then reject | JWT only |
| Invalid JWT signature | LEGACY_JWT | JWT only |
| Opaque prefix with AS inactive | OPAQUE | Introspection only |
| Oversized token | Reject before dispatch | None |

### 4.3. Prefix/shape only performs routing

An AS-guaranteed collision-free prefix can distinguish the opaque namespace. JWT compact serialization shape can serve as a hint under an explicit contract, yet successful parsing/decoding does not prove the signature. A token with dots is not automatically a valid JWT.

### 4.4. Do not use Client-controlled mode

Headers such as X-Token-Type, X-Auth-Mode, validator queries, or cookies must not select the validation path. If routes/hosts are separated, route mapping must be server-defined and protected.

### 4.5. Property-based tests for the classifier

Generate varied random strings, Unicode/control characters, separators, empty segments, oversized inputs, prefix collisions, and malformed encodings. Verify the classifier never crashes, never exceeds resource limits, never picks an unexpected path, and never logs raw credentials.

### 4.6. Fuzzing does not replace contract tests

Fuzzing uncovers parser crashes and ambiguous classifications; it does not prove AS/RS semantics are right. Keep deterministic test cases for all namespace boundaries.

## 5. JWT Compatibility: Signature, Claims, JWKS, and Legacy Behavior

The legacy JWT validator must be tested as an independent security contract during dual mode.

### 5.1. Signature and algorithm matrix

- Algorithms allowlisted per issuer.
- Reject alg=none.
- Reject unsupported algorithms/key type mismatches.
- Invalid signatures never fall back to introspection.
- Unknown kid has refresh throttling.
- JWKS timeout is never treated as an invalid token.
- Malformed/oversized JWK set responses must reject.
- Key rotation overlap and retirement are tested.

### 5.2. Claims matrix

| Claim/profile | Positive | Negative |
|---|---|---|
| iss | Exact trusted issuer | Unknown/mismatched issuer |
| aud | Includes orders-api | Payments-only or missing |
| exp | Future within policy | Past/equal to now |
| nbf | Already valid | Future beyond allowed skew |
| iat | Within profile policy | Implausibly future/old if restricted |
| sub | Expected identity namespace | Missing/invalid type |
| scope/scp | Correctly parsed | Wrong type/unknown mapping |
| typ/token class | Access-token profile | ID/refresh/other class |
| tenant | Trusted expected membership | Missing/wrong/malformed if required |
| cnf/sender proof | Valid binding | Mismatch/replay |

### 5.3. JWKS compatibility

Test AS key rotation:
1. Publish K1.
2. Publish K1+K2 overlap.
3. Start signing with K2.
4. Wait/drain K1-signed tokens per lifetime/revocation.
5. Remove K1 only after all supported consumers are safe.

Unknown kid storms must not trigger unbounded JWKS fetches.

### 5.4. Legacy validation behavior must not silently change

A JWT validator upgrade during migration can alter clock skew, algorithm allowlists, claim coercion, or audience semantics. Test legacy golden fixtures against old and new RS builds and explicitly approve behavior changes.

### 5.5. Revocation compatibility

Local JWT signature validation may not observe token-level revocations immediately. Test the documented legacy revocation model: short lifetimes, denylists, event propagation, or introspection overlays. Never compare JWT and opaque revocation latency without defining each mechanism.

## 6. Opaque Introspection Compatibility: HTTP Contract and Metadata

### 6.1. Request contract

RS sends form-encoded POST to a trusted AS URI with RS caller authentication. Test method, content type, parameter encoding, token_type_hint if used, redirects, and response limits. Never record actual tokens or caller secrets in test logs.

### 6.2. Response contract

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Illustrative fixture. The AS contract must define required/optional fields, types, null/empty semantics, scope delimiters, audience representations, and custom tenant/issuer fields.

### 6.3. Active state cases

| AS response | Expected |
|---|---|
| HTTP 200, active=true, valid profile | Continue validation and authorization |
| HTTP 200, active=false | Invalid token, 401 |
| HTTP 200, active missing | Invalid response; no principal |
| HTTP 200, active string "true" | Reject wrong type unless contract explicitly permits |
| HTTP 200, malformed JSON | Protocol failure; no principal |
| HTTP 401/403 | RS caller authentication/authorization failure |
| HTTP 429 | Throttled/unavailable; bounded behavior |
| HTTP 5xx/timeout/TLS error | Validation unavailable; fail closed |

### 6.4. Scope parsing compatibility

If the AS returns scope per RFC 7662 as a space-delimited string, the adapter must split per contract, never by comma or substring match. Test duplicate, empty, unknown, case-sensitive, and unexpected whitespace cases.

### 6.5. Audience representation

Test aud as both string and array only if the AS contract allows both. If the profile permits only arrays, strings must reject. Missing aud when required by the resource profile must fail closed.

### 6.6. Exp type and boundary

Test epoch-seconds numbers, adapter conversion to Instant, wrong types, fractional/overflow values, missing exp, and now==exp. Never parse timestamps from raw opaque tokens.

### 6.7. Caller authentication compatibility

RS caller secret/cert/key rotation needs tests for old/new credential overlap, bad credentials, expired certificates, key ID/JWKS changes, and least-privilege AS authorization. AS caller 401/403 is not end-user insufficient_scope.

## 7. Metadata Normalization and Principal Compatibility

The two validators may return different data shapes; the normalized principal contract must eliminate ambiguity without losing trust context.

### 7.1. Common principal fields

| Field | Source | Compatibility rule |
|---|---|---|
| issuerId | Verified JWT iss / configured AS identity | Namespaced, exact |
| subject | Verified sub | Preserve case/semantics |
| clientId | Verified claim/introspection metadata | Never infer from request headers |
| resourceAudience | Verified aud/profile | Must match API |
| scopes | Verified claim/AS response | Immutable exact set |
| tenantId | Trusted claim/AS contract/domain lookup | Never from untrusted headers |
| expiresAt | Verified exp/profile | Server-side Clock |
| validationPath | Server classifier | Diagnostic only |
| policyVersion | Deployed config | Cache partition/migration telemetry |

### 7.2. Identity collision

sub=user-42 from issuer A and sub=user-42 from issuer B may be two distinct principals. User identity keys need an issuer/identity namespace. Never merge sessions/accounts solely by sub string.

### 7.3. Type conversion

A JWT exp may be returned by the decoder as Number/Instant depending on library; the introspection adapter may convert per JSON deserializer. Tests must verify the actual framework version rather than assuming every claim has the same Java type.

### 7.4. Missing vs. empty

Missing scope, empty strings, and explicit no-scope responses must be defined separately if the AS contract distinguishes them. Never turn missing scope into default read/write.

### 7.5. Unknown claims

Ignore unneeded custom claims if the profile allows; reject wrong types on security-critical fields. Bound claim count/size to prevent metadata amplification.

### 7.6. No cross-path metadata merge

The JWT path must never pull aud/tenant/scope from an old introspection response; the opaque path must never borrow JWT principals/caches. The normalizer receives a single verified result.

## 8. Scope Compatibility and Authorization Parity

The goal is consistent business permission semantics regardless of whether the credential verified via the JWT or opaque path.

### 8.1. Scope mapping matrix

| Business action | Legacy JWT scope | Opaque AS scope | Expected |
|---|---|---|---|
| Read order | orders:read | orders:read | Same permission |
| Create order | orders:write | orders:write | Same permission |
| Cancel order | orders:cancel | orders:cancel | Same permission |
| Export orders | orders:read AND orders:export | Same AND | Same permission |
| Delete order | orders:delete | orders:delete | Same permission |

If legacy JWT uses claim scp or authorities while AS opaque uses scope, each adapter must map exact semantics. Never prefix-match, wildcard, or auto-escalate permissions.

### 8.2. Exact scope matching

Wrong:

~~~java
authority.startsWith("SCOPE_orders:")
~~~

Correct:

~~~java
"SCOPE_orders:cancel".equals(authority)
~~~

Test case-sensitive behavior if the scope profile is case-sensitive. orders:cancel-preview must not match orders:cancel.

### 8.3. AND/OR parity

hasAnyAuthority usually expresses OR. If export requires both orders:read and orders:export, use a combined AuthorizationManager or explicit method-security expression. Test:
- read-only → deny.
- export-only → deny.
- read + export → pass.
- unrelated admin/role strings → grant no permissions unless mapping is approved.

### 8.4. Scope downgrade

A new opaque token with fewer scopes than an old JWT must lose those permissions. Never retain old authorities in sessions, server-side principal caches, browser state, or thread-local contexts after the Client switches tokens.

### 8.5. Scope upgrade

If a new opaque token carries a new scope, accept it only if AS grant/consent/Client registration issued it. The RS must never infer from a role or an old JWT that the Client deserves the new scope.

### 8.6. Domain authorization parity

Scopes describe only operation types. Both paths still need identical tenant membership, owner/delegation, object state, and business rules. A token with orders:read does not read every tenant/order.

### 8.7. Policy version tests

When mappings change, verify legacy and opaque principals under the same policy version yield expected decisions; cache entries bearing old mapping versions must be invalidated/revalidated.

## 9. API Compatibility: HTTP Statuses, Headers, and Response Bodies

Clients may not know token formats, yet depend on API semantics. Do not let migration alter behavior unpredictably.

### 9.1. Status semantics

| Condition | Typical response | Client interpretation |
|---|---|---|
| Missing Bearer | 401 challenge | Obtain/attach access token |
| Invalid/inactive/expired/wrong audience | 401 invalid_token | Refresh/re-auth per flow |
| Valid token, missing scope | 403 insufficient_scope | Permission/consent issue |
| Valid scope, wrong tenant/owner | 403 or 404 | Domain access denied |
| AS/JWKS unavailable | API-specific 5xx (often 503) | Retry with backoff; never assume token invalid |
| Rate limited | 429 where applicable | Respect Retry-After |

Status mapping must follow the API contract and RFC semantics; Spring exception translation needs dedicated testing.

### 9.2. WWW-Authenticate compatibility

Invalid token example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Insufficient scope example:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Never put raw tokens, full scope grants, internal AS errors, or Client secrets into challenges.

### 9.3. Dependency unavailable is not invalid_token

If AS introspection times out, the RS has no proof the token is inactive. An API can return 503 per contract, helping Clients distinguish transient server failures from 401s needing refresh. Never return 401 invalid_token solely because a remote call failed.

### 9.4. Error body compatibility

If APIs use Problem Details or custom JSON, keep schema fields steady. Never change message code/field names mid-migration if Clients depend on them; if changes are necessary, version the API or sunset the contract.

### 9.5. 404 concealment

Tenant/owner denials may return 404 to hide object existence. Test both response body/headers and timing/leakage; never switch to insufficient_scope when scopes were valid.

### 9.6. Header/caching behavior

- Cache-Control suitable for protected data.
- Vary/authorization-aware cache policies if proxies sit in front.
- CORS exposes WWW-Authenticate if browser clients need it.
- Never redirect POST Authorization to arbitrary hosts.
- Never accept tokens in URL queries if prohibited by profile.

### 9.7. Idempotency and retry compatibility

Clients may retry on 503/timeout. Protected write APIs need idempotency semantics; RS validation failures must occur before mutation, while lost responses after mutation are handled via idempotency keys. Never retry 403 insufficient_scope infinitely.

## 10. Client Compatibility: Issuance, Storage, Refresh, and Logout

### 10.1. Clients should not depend on JWT internals

Opaque tokens have no claims Clients are allowed to decode. If Clients currently read exp/sub/scope from JWTs:
- Switch to metadata from token responses per the OAuth contract.
- Use API capability/authorization responses if the UI needs them.
- Never parse opaque strings or guess user identity from prefixes.
- Protect access tokens as credential secrets.

### 10.2. Token response contract

Clients verify token_type, expires_in, refresh_token if issued, and scope per the token endpoint response contract. Never require JWT-specific claims inside the access token string. If the AS returns expires_in, Clients use it to schedule refreshes with a margin.

### 10.3. Refresh behavior

- Refresh tokens are sent only to the AS token endpoint.
- Never send refresh tokens to Resource APIs.
- Rotation/reuse detection behavior must be Client-compatible.
- Concurrent refreshes must be serialized/single-flight.
- invalid_grant requires re-auth per contract, never infinite retries.
- Token refreshes must not inadvertently drop granted scopes.

### 10.4. Browser/mobile/backend storage

| Client type | Storage guidance | Compatibility checks |
|---|---|---|
| Browser SPA | Prefer BFF/secure session pattern where suitable; avoid long-lived JS storage | Cookies/CSRF/CORS/refresh behavior |
| Mobile | OS secure storage/Keychain/Keystore | Upgrade/offline/backup/session migration |
| Backend confidential | Protected server-side token cache/secret store | Client auth and refresh rotation |
| CLI/desktop | OS credential store | Logout and credential revocation |
| Service-to-service | Workload identity/client credentials | Token cache per audience/client |

Never copy production tokens into support tickets, crash logs, analytics, or test fixtures.

### 10.5. Logout and revoke

Client local session logout does not necessarily revoke AS refresh/access tokens. Contracts must specify:
- Local logout behavior.
- Refresh token revocation/rotation.
- Access token revocation semantics.
- Positive cache maximum revoke lag.
- Other devices/session invalidation.

### 10.6. Backward-compatible Client versions

If Client v1 assumes JWT claims, keep JWT issuance for cohort v1 during the drain window; never send opaque tokens to unready Clients. If Client v1 can upgrade without decoding access tokens, test first and then open the cohort.

### 10.7. Live refresh sessions do not mean old access tokens remain valid

Distinguish access token drain, refresh token rotation, and long-lived login sessions. Sessions can stay alive while the AS issues new opaque access tokens upon refresh; there is no need to keep legacy JWT acceptance forever.

## 11. Spring Security/Boot Compatibility Matrix

Framework upgrades can alter default bean wiring, exception mapping, claim conversion, request matchers, or reactive context handling. Migrations must test against the actual BOM.

### 11.1. Stack dimensions

| Dimension | Servlet | Reactive |
|---|---|---|
| Main chain | SecurityFilterChain | SecurityWebFilterChain |
| Configuration API | HttpSecurity | ServerHttpSecurity |
| JWT validation | JwtDecoder / JWT resource server | ReactiveJwtDecoder |
| Opaque validation | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Request tests | MockMvc / HTTP integration | WebTestClient |
| Error boundary | AuthenticationEntryPoint / handlers | ServerAuthenticationEntryPoint / handlers |
| Context | SecurityContextHolder | Reactor Context / reactive security context |

### 11.2. Do not mix APIs

A Servlet sample will not run automatically on WebFlux. Never invoke synchronous introspection on the event loop. Reactive wrappers must return Mono and preserve context propagation/cancellation.

### 11.3. Version matrix

Test supported combinations of:
- Spring Boot version.
- Spring Security version/BOM.
- Java runtime.
- Servlet container or Reactor Netty.
- Micrometer/OTel tracing bridges.
- HTTP client implementations.
- AS protocol/profile versions.

Do not list unsupported organizational versions. Pin dependencies and scan for deprecations/behavior changes.

### 11.4. Framework default behaviors to check

- Opaque principal attribute types.
- Scope-to-authority conversion.
- JWT decoder algorithms/issuer/audience validators.
- Matcher ordering and chain selection.
- Default CSRF behavior.
- Authentication exception mapping.
- HTTP client timeout/redirect/SSL settings.
- Reactive context/cancellation behavior.
- Observation/tracing instrumentation duplication.

### 11.5. Test actual bean selection

With custom introspectors/decoders, @Primary, @Qualifier, or multiple SecurityFilterChains, integration tests must prove the real chain uses the right bean. An isolated unit test of a custom validator does not prove Spring wiring.

### 11.6. Method security

If using @PreAuthorize, enable the right stack-appropriate method-security feature and invoke through Spring proxies. Test both real proxy invocations and self-invocation/internal calls bypassing proxies.

### 11.7. Actuator/health compatibility

Framework upgrades can alter endpoint exposure/security matchers. Test that readiness/liveness, metrics, and admin endpoints are neither exposed unintentionally nor blocked by bearer policies causing orchestration failures.

## 12. Gateway, Reverse Proxy, and Network Compatibility

### 12.1. Authorization header forwarding

Check Gateways/proxies:
- Forward exactly one Authorization header.
- Reject or handle duplicate headers per policy.
- Never wrongly lowercase/strip headers.
- Never log values.
- Never move Bearer tokens into URLs/queries.
- Never cache protected responses by URL while ignoring identity.

### 12.2. Forwarded headers

If an RS relies on trusted proxy headers, configure trusted proxies and strip incoming spoofed values. X-User/X-Scope/X-Tenant sent by Internet Clients are not authenticated metadata.

### 12.3. Direct backend access

Test calling the RS directly via internal service/load balancer; if bypassing the Gateway is possible, the RS must still authenticate and authorize. If the architecture trusts the proxy, prove mTLS/workload identity and header replacement end-to-end.

### 12.4. CORS/preflight

Browser Clients may send OPTIONS preflights without Bearer tokens. Check CORS policies for allowed origins/methods/headers and exposing WWW-Authenticate if needed; preflight success must grant zero permissions to protected business operations.

### 12.5. TLS termination and mTLS

Check the exact hop terminating TLS/certificates; a forwarded certificate header is trustworthy only when overwritten and protected by a trusted proxy. Test certificate rotation and mismatched certificate rejection.

### 12.6. DNS/egress

Introspection endpoints never come from requests; egress goes only to approved ASs. Test DNS failover, TLS hostname verification, redirects, and network policies in staging.

### 12.7. Header sizes and proxy limits

JWT and opaque tokens can have different lengths. Check max header sizes across Gateway, ingress, service mesh, and application servers; reject oversized credentials safely rather than truncating or partially parsing.

## 13. Mixed-Version Deployments and Rolling Updates

### 13.1. Replica skew

During rolling deployments, the fleet may simultaneously run:
- Old RS: JWT-only.
- New RS: dual.
- Newest RS: opaque-only.

If the AS issues opaque tokens to all Clients while JWT-only RS replicas remain, request routing can randomly 401 by Pod. The compatibility matrix must forbid that combination.

### 13.2. Safe rollout ordering

1. Deploy dual-capable RSs first, initially legacy-only acceptance if needed.
2. Verify all replicas/regions run the dual-capable policy version.
3. Configure AS registration/opaque issuance for the canary cohort.
4. Canary Clients receive opaque tokens.
5. Expand cohorts as gates pass.
6. Stop JWT issuance, drain old tokens.
7. Deploy opaque-only RSs.
8. Remove JWT trust after exit criteria.

### 13.3. Readiness version gates

New pods become ready only after loading config/profile versions and confirming required secrets/trust material exist. Yet readiness should not continuously ping the AS or mark the entire fleet unready during an outage. Separate local config prerequisites from dependency health.

### 13.4. Feature flag atomicity

Flags selecting acceptance paths must be versioned, audited, and consistent. A subset of Pods must never land in OPAQUE_ONLY while the AS is unready or Clients are unmigrated.

### 13.5. Rolling rollback

Rolling back to dual-capable RSs is safe only while JWT trust remains valid and uncompromised. Never roll back to an old JWT-only RS once Clients hold opaque tokens unless AS issuance and Client routing transition under control.

### 13.6. Cache schema compatibility

If cache entry schemas change, old/new replicas may misread or reuse metadata missing fields. Version cache keys/schemas; incompatible entries miss and revalidate rather than being reused permissively.

### 13.7. Distributed config consistency

Verify policy versions and expected states across the entire fleet/regions. Never rely solely on deployment controller completion; verify runtime version metrics.

## 14. Test Pyramid and Test Ownership

A compatibility test suite spans multiple tiers; no tier replaces another completely.

### 14.1. Test tiers

| Tier | Primary check | Typical owner |
|---|---|---|
| Unit | Classifier, claim parser, scope mapping, policy | RS team |
| Contract | AS issuance/introspection, API response schemas | AS + RS teams |
| Component | Spring filter chain, introspector, JWT decoder | RS team |
| Integration | RS ↔ AS/JWKS, Gateway ↔ RS | Platform/security |
| End-to-end | Client → Gateway → RS → AS → domain | Product/API teams |
| Compatibility | Supported version combinations | Release owner |
| Resilience/chaos | Timeouts, TLS, outages, caches, mixed versions | SRE/platform |
| Security regression | No fallback, no privilege bleed, no secret leaks | Security + engineering |
| Load/performance | QPS, p95/p99, cache hits, pool saturation | Performance/SRE |

### 14.2. Unit tests must be isolated and deterministic

Inject Clock, fake AS/JWKS adapters, deterministic keys, and fixtures. Never depend on Internet access, production secrets, or shared mutable test accounts.

### 14.3. Contract tests must verify wire formats

Mocking Java interfaces at the RS does not prove form encoding, HTTP headers, JSON response parsing, or AS authentication. Keep at least one test at the HTTP boundary.

### 14.4. End-to-end tests need synthetic users/clients

Use test tenants, dedicated Client registrations, restricted scopes, and fake records. Never copy production tokens/users to reproduce scenarios.

### 14.5. Release gates must aggregate evidence

A green unit suite is insufficient unless integration tests prove:
- Token classifier picks the right path.
- AS caller authentication and TLS work.
- Audience/exp/scope mappings are accurate.
- Mixed-version deployments are safe.
- Zero fallback/zero side effects.
- Telemetry leaks zero credentials.

## 15. Shared Fixtures and Versioned Compatibility Corpus

### 15.1. Why shared fixtures?

AS and RS teams might invent different test JSONs; when contracts change, one side updates while the other stays blind. A shared fixture corpus lets both sides verify identical data and expected outcomes.

### 15.2. Fixture groups

~~~text
compatibility-fixtures/
  jwt/
    valid-read.json
    valid-cancel.json
    wrong-issuer.json
    wrong-audience.json
    expired.json
    future-nbf.json
    invalid-signature.json
    unsupported-algorithm.json
    wrong-token-class.json
  opaque/
    active-read.json
    active-cancel.json
    inactive.json
    wrong-audience.json
    expired.json
    missing-required-exp.json
    malformed-active.json
    wrong-scope-type.json
    wrong-audience-type.json
  client/
    token-response-v1.json
    token-response-v2.json
    refresh-rotated.json
    invalid-grant.json
  api/
    unauthorized-401.json
    insufficient-scope-403.json
    unavailable-503.json
~~~

File names are an illustrative structure only. Fixtures hold synthetic data; never store live tokens, real secrets, PII, or real signing private keys.

### 15.3. Fixture metadata

Each fixture should carry:
- Stable fixture_id.
- contract_version.
- Expected token_path/classifier outcome.
- Expected validator outcome.
- Expected normalized principal fields (redacted/synthetic).
- Expected authorization decision.
- Expected HTTP response.
- No-side-effect expectation.

### 15.4. Fixture compatibility when contracts change

Never silently edit old fixtures just to make tests pass. Add a new version or migration note, run old/new RS builds against supported profiles, and require AS/RS owner review.

### 15.5. Golden fixtures are not real tokens

JWT fixtures can be signed with a test-only keypair; opaque fixture token strings are fake identifiers recognized by an AS stub. Never use real issuer private keys or production active tokens.

### 15.6. Negative fixtures must reflect production edge cases

Test malformed JSON, wrong numeric types, missing aud/exp, duplicated scope separators, huge responses, unknown kid, wrong issuers, and token namespace collisions. Such fixtures catch compatibility drift missed by happy paths.

## 16. Contract Testing AS Token Endpoint and Introspection

### 16.1. Token endpoint provider contract

Test Client v1/v2:
- Supported grant types.
- Client authentication.
- Requested/granted scopes.
- Audience/resource indicators.
- token_type semantics.
- expires_in and refresh behavior.
- Rotation/reuse detection.
- Error bodies/schemas for invalid_client/invalid_grant/invalid_scope.

### 16.2. Introspection consumer contract

RS sends POST application/x-www-form-urlencoded. Test:
- Exact token parameter encoding, including reserved characters in synthetic tokens.
- token_type_hint if used.
- Valid RS caller auth.
- HTTP status/content type.
- Response body size and JSON parsing.
- Strict boolean active field.
- scope/aud/exp types.
- AS caller 401/403 and rate limiting.

### 16.3. Contract tests must not dump real tokens to console

HTTP test servers/stubs must redact request bodies/headers when verbose logging is enabled. Assertion failures display only field names/statuses, never token markers.

### 16.4. Provider verification

The AS team runs the same contract corpus against the actual provider implementation. If the provider alters a response field/type, the provider contract suite fails before deploy.

### 16.5. Consumer verification

The RS team runs the same corpus through the actual decoder/introspector/normalizer. Assert expected authorities and principal attributes after conversion, not JSON parsing alone.

### 16.6. Backward-compatible response additions

An AS may add optional fields. The RS must ignore unknown non-critical fields per contract while rejecting malformed security-critical fields. If a new field changes semantics, bump the profile version.

### 16.7. Contract version negotiation

If multiple RS versions support different introspection profiles, the AS can provide versioned endpoints or a stable superset response. Never rely on undocumented implicit content negotiation.

## 17. Component Testing: Proving Each Token Takes Exactly One Path

### 17.1. Dispatcher pseudocode

~~~java
enum TokenKind {
    LEGACY_JWT, OPAQUE, UNKNOWN
}

interface TokenClassifier {
    TokenKind classify(String rawToken);
}

interface LegacyJwtValidator {
    VerifiedAccessPrincipal validate(String rawToken);
}

interface OpaqueValidator {
    VerifiedAccessPrincipal validate(String rawToken);
}

final class DualTokenAuthenticator {

    private final TokenClassifier classifier;
    private final LegacyJwtValidator jwt;
    private final OpaqueValidator opaque;

    DualTokenAuthenticator(
            TokenClassifier classifier,
            LegacyJwtValidator jwt,
            OpaqueValidator opaque) {
        this.classifier = classifier;
        this.jwt = jwt;
        this.opaque = opaque;
    }

    VerifiedAccessPrincipal authenticate(String rawToken) {
        return switch (classifier.classify(rawToken)) {
            case LEGACY_JWT -> jwt.validate(rawToken);
            case OPAQUE -> opaque.validate(rawToken);
            case UNKNOWN -> throw new InvalidCredentialException();
        };
    }
}
~~~

This is component-level pseudocode, not a built-in Spring Security API. Production must check typed errors, raw token memory lifetime, logging, and framework integration.

### 17.2. Essential interaction assertions

- LEGACY_JWT: JWT validator invoked once, opaque validator never invoked.
- OPAQUE: opaque validator invoked once, JWT validator never invoked.
- UNKNOWN: neither invoked.
- JWT signature error: propagate invalid JWT, zero opaque fallback.
- Opaque timeout: propagate validation unavailable, zero JWT fallback.
- JWKS unavailable: propagate validation unavailable, zero opaque fallback.

### 17.3. Example test outline

~~~java
@Test
void invalidJwtMustNotFallBackToOpaqueIntrospection() {
    when(classifier.classify("legacy-fixture"))
        .thenReturn(TokenKind.LEGACY_JWT);

    when(jwt.validate("legacy-fixture"))
        .thenThrow(new InvalidCredentialException());

    assertThrows(
        InvalidCredentialException.class,
        () -> authenticator.authenticate("legacy-fixture"));

    verify(jwt, times(1)).validate("legacy-fixture");
    verifyNoInteractions(opaque);
}
~~~

Exception/class names here are application-defined. Test fixtures are not real access tokens.

### 17.4. Testing opaque unavailable

OpaqueValidator throws typed ValidationUnavailableException; verify JWT validator is never invoked. Do not assert generic RuntimeException if the application needs to map 503 differently from invalid_token.

### 17.5. Testing concurrency/context isolation

Run JWT user A and opaque user B concurrently; verify zero cross-contamination across SecurityContext, ThreadLocal, Reactor Context, authorities, or normalized principals. Use barriers/concurrency tests to expose mutable singleton state.

### 17.6. Testing classifier call counts alone is not enough

Full SecurityFilterChain tests with raw Authorization headers are still required, because unit tests of a custom dispatcher do not prove the framework selects the right AuthenticationProvider.

## 18. Servlet/WebFlux Integration Testing with Raw Bearer Headers

### 18.1. Objective

A request must travel from the HTTP boundary through SecurityFilterChain/SecurityWebFilterChain and the exact token validation path. Mock principal helpers are useful for authorization tests yet bypass classifier/JWT/JWKS/introspection.

### 18.2. Servlet test

Use MockMvc or an HTTP test server with:
- Real SecurityFilterChain.
- Synthetic Bearer headers.
- Test JWT key/JWKS stub.
- AS introspection HTTP stub.
- Test domain repository/event publisher.

Assert status, WWW-Authenticate, path call counts, normalized principal, authorization decision, and zero side effects.

### 18.3. WebFlux test

Use WebTestClient with the real SecurityWebFilterChain and ReactiveOpaqueTokenIntrospector/ReactiveJwtDecoder. Verify Mono success/error/cancel, Reactor Context, zero blocking, and identical path selection.

### 18.4. Example HTTP assertions

~~~java
mockMvc.perform(get("/api/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-opaque-fixture"))
    .andExpect(status().isOk());

verify(opaqueValidator, times(1))
    .validate("synthetic-opaque-fixture");
verifyNoInteractions(jwtValidator);
~~~

This is an outline; imports, endpoint fixtures, and test dependencies depend on your project. In real test output, never dump the raw Authorization header when an assertion fails.

### 18.5. Testing authentication before controller

For invalid tokens, verify controller/service/repository are never invoked. For valid tokens lacking scope, verify authentication passes while authorization denies before mutation.

### 18.6. Testing error handlers

Raw Bearer + AS timeout must trigger the right application error mapping. @RestControllerAdvice may not catch every authentication exception thrown before the controller; test the real entry point/filter chain handlers.

### 18.7. Testing route matching

Test HTTP methods, exact routes, nested routes, trailing slashes, encoded paths, unknown paths, actuator/admin routes, and direct backend access. Never test only one happy route.

## 19. Client Compatibility Testing

### 19.1. Contract across Client versions

| Test | Client v1 | Client v2 |
|---|---|---|
| Parse token response | Legacy expectations | New contract |
| Decode JWT access token | May exist historically | Must not require |
| Store access token | Existing secure store | Secure opaque storage |
| Read expiration | JWT claim or response metadata | Token response expires_in |
| Refresh token | Legacy flow | Rotated flow per contract |
| Attach Authorization | Bearer | Bearer |
| Handle 401 invalid_token | Refresh/re-auth policy | Same contract |
| Handle 403 insufficient_scope | Show permission denial | Same contract |
| Handle 503 unavailable | Bounded retry | Bounded retry |
| Logout/revoke | Legacy behavior | New token/session policy |

### 19.2. Test matrix across Client releases

Test oldest supported Client, current stable, next release, mobile platforms, confidential backend clients, and offline/long-suspended devices. Never test only the latest browser build.

### 19.3. Token storage migration

Verify Clients do not log tokens into analytics/crash logs, do not decode opaque strings, do not store tokens insecurely, and do not back up credentials to untrusted locations. Test that logout and account switching clear cached tokens/sessions cleanly.

### 19.4. Refresh races and rotation

Fire multiple concurrent requests as the access token approaches expiry. Prove the Client performs the proper single-flight refresh flow, handles rotation/reuse detection, never sends refresh tokens to Resource APIs, and never loops infinitely on invalid_grant.

### 19.5. Client/API backward compatibility

If 401/403 bodies/headers change, Client parsers must still handle them. Check that WWW-Authenticate is exposed via CORS if missing Access-Control-Expose-Headers.

### 19.6. Old Client sunset

If Client v1 only understands JWTs, keep issuing JWTs to it during the window or require an upgrade/re-auth per policy. Never send opaque tokens and hope the Client adapts on its own.

## 20. Cache, Revocation, and Lifecycle Compatibility Tests

### 20.1. Two caches with different purposes

- JWT JWKS cache: public signing key freshness/rotation.
- Opaque introspection cache: active metadata freshness/revoke lag.

Never share keyspaces, TTLs, or invalidation assumptions.

### 20.2. Positive cache tests

- Cache miss → remote introspection.
- Verified active=true → cache entry with exact trust context.
- Cache hit → zero AS calls within hard TTL.
- Cache expiration → fresh introspection.
- Token exp → cache never outlives exp.
- Policy version/audience/AS caller change → old entry never reused.
- Cache backend outage → bounded AS call or fail closed.

### 20.3. Revocation test timeline

~~~text
t0: AS returns active=true, orders:cancel.
t1: RS caches positive state with hard TTL.
t2: AS revokes token.
t3: RS may use cached state only inside approved lag budget.
t4: hard TTL expires.
t5: RS re-introspects; active=false; request denied.
~~~

Use fake Clock/Ticker to test deterministically; never rely on long Thread.sleep or CI wall clocks.

### 20.4. No sliding TTL

Cache hits must never reset the security freshness deadline. Verify repeated hits before expiry do not prolong acceptance after revocation.

### 20.5. Cache key isolation

Two tokens with the same subject but different scopes must never share authorities. Two issuers with the same sub must never share principals. Opaque entries must never be read by the JWT validator.

### 20.6. Revocation propagation

Measure AS revoke to RS deny across all replicas/regions; check invalidation events, TTLs, negative caches, and stale replicas. Never promise immediate revocation if the contract guarantees only bounded TTL.

### 20.7. Sender binding on cache hits

DPoP proof/jti replay and mTLS certificate binding still must be verified on every request; cached active metadata never replaces proof-of-possession.

## 21. Error Semantics Compatibility

### 21.1. Failure taxonomy

| Failure | Meaning | Expected handling |
|---|---|---|
| Missing Bearer | No credential | 401 challenge |
| JWT invalid signature | Credential invalid | 401 invalid_token |
| JWT wrong issuer/aud/exp | Profile invalid | 401 invalid_token |
| Opaque active=false | AS says inactive | 401 invalid_token |
| Opaque wrong audience/expired | RS profile invalid | 401 invalid_token |
| Valid token, missing scope | Authorization denied | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain denial | 403/404 |
| AS HTTP 401/403 | RS caller integration issue | Fail closed, ops alert |
| AS timeout/TLS/429/5xx | Validation unavailable | Fail closed, application-specific 5xx |
| JWKS unavailable | JWT validation unavailable | Fail closed, application-specific 5xx |
| Unknown classifier | No trusted path | Reject |
| Policy/config unavailable | Deployment fault | Not ready/fail startup |

### 21.2. HTTP status is part of compatibility

Clients may refresh on 401, stop refreshing on 403, and back off/retry on 503. If an RS changes AS timeouts from 503 to 401, Clients can trigger login/refresh storms.

### 21.3. WWW-Authenticate

Test realm, error, and safe challenge attributes per RFC 6750. Never include full scope lists, subjects, or raw tokens in the header.

### 21.4. Error body schema

Keep error code/message structures stable or version the API on changes. Internal AS errors must not leak to Clients.

### 21.5. Retry-After

If AS overload causes the RS to return 503/429 per API contract, consider Retry-After so Clients apply bounded retries. Never leak AS topology/secret details.

### 21.6. Source of 403

Distinguish insufficient_scope from CSRF, WAF, IP ACL, and domain denials. A test asserting only 403 does not prove the OAuth scope handler ran.

## 22. Observability Compatibility and Migration Metrics

While both validation paths coexist, telemetry must show which path verified a token, which outcome occurred, and which cohort used it—without capturing credentials.

### 22.1. Required metrics

| Metric (suggested) | Dimensions | Meaning |
|---|---|---|
| token_validation_total | path, outcome, service | JWT vs opaque successes/failures |
| jwt_validation_failure_total | issuer ID allowlist, reason enum | JWT signature/claim failures |
| opaque_introspection_total | AS ID, outcome | AS call volume |
| opaque_introspection_duration | AS ID, bounded outcome | Remote latency |
| opaque_cache_hit_ratio | resource/profile class | Cache efficiency |
| legacy_jwt_requests_total | route template, service | Legacy drain progress |
| opaque_requests_total | route template, service | Opaque adoption |
| unknown_classifier_total | service, cohort | Unknown namespace trends |
| authorization_denials_total | reason, policy version | Scope/tenant/object denials |
| validation_unavailable_total | path, dependency error class | Infrastructure failures |

These are suggested metric names, not framework defaults. Never label by raw token, token fingerprint, subject, email, order ID, or arbitrary tenant ID.

### 22.2. Adoption ratio

~~~text
opaque_share =
  authenticated_opaque_requests
  /
  (authenticated_opaque_requests + authenticated_legacy_jwt_requests)
~~~

Define routes/cohorts/time windows clearly and exclude synthetic probes if out of scope. Use counters/histograms independent of trace sampling.

### 22.3. Error breakdown

Separate:
- JWT signature/issuer/audience/expiration invalid.
- Opaque active=false.
- Opaque AS caller unauthorized.
- Opaque AS unavailable.
- Unknown/ambiguous classifier.
- Common scope/tenant/owner denial.

Never collapse all into invalid_token or 401.

### 22.4. Safe trace attributes

~~~text
token.validation.path = legacy_jwt | opaque
token.validation.outcome = valid | invalid | unavailable
migration.mode = DUAL_VALIDATION | OPAQUE_ONLY
migration.policy.version = opaque-migration-v2
authorization.reason = missing_scope | tenant_denied | owner_denied
~~~

These attributes are custom enums/static IDs. Never record raw claims, access tokens, compact JWT strings, subjects, or full AS responses.

### 22.5. W3C trace context

traceparent/tracestate/baggage are correlation context, not authentication. Client-sent incoming baggage is untrusted; scrub tokens/emails/tenant grants before propagating to AS or third-party vendors.

### 22.6. Sampling does not measure migration

If only 1% of traces are retained, trace counts cannot serve as opaque adoption rates. Metrics must maintain aggregate coverage independent of head/tail sampling. Security auditing uses a separate pipeline.

### 22.7. Alert conditions

- Unknown classifier rises after a release.
- Opaque AS caller 401/403 rises.
- active=false rises while AS latency is normal.
- JWT invalid signature/unknown kid rises after key rotation.
- Legacy JWT traffic does not drop before sunset.
- Opaque share fails to rise per cohort.
- 403 missing_scope rises after a policy change.
- AS/JWKS unavailable rises.
- No-token canary appears in telemetry (security incident).

## 23. Performance Compatibility: Comparing Paths Fairly

### 23.1. Latency model

Local JWT verification spends mostly CPU/key cache lookup; opaque misses add remote AS network latency. Opaque positive cache hits can approach the local path yet still need cache lookups and freshness checks.

~~~text
JWT request:
  parse + signature verify + claims + authorization

Opaque cache hit:
  token fingerprint/cache lookup + freshness + profile + authorization

Opaque cache miss:
  token fingerprint/cache lookup + AS HTTP introspection
  + response/profile validation + authorization
~~~

### 23.2. Measure per path, not API aggregates alone

Compare:
- JWT p50/p95/p99.
- Opaque cache-hit p50/p95/p99.
- Opaque cache-miss p50/p95/p99.
- AS introspection latency and error rates.
- CPU/JWKS refreshes vs AS QPS.
- Connection pool queues/concurrency.
- Heap/GC and cache churn.

### 23.3. Capacity approximation

~~~text
AS QPS ≈ API authenticated request rate × opaque cache miss ratio
~~~

With retries, concurrent misses, multiple RS replicas, or uncached high-risk routes, actual AS QPS can be higher. Load tests must simulate unique-token bursts and cold caches.

### 23.4. Warm cache and cold cache

A warm-cache-only benchmark hides latency/outage risks on the opaque path. Test:
- Cold starts after rolling deployments.
- Cache flushes/evictions.
- Unique-token sprays.
- AS slow yet available.
- AS unavailable.
- Shared cache outages.
- Burst refreshes from Clients.

### 23.5. Never trade security for latency

Never extend TTL beyond the revocation budget, drop audience/exp/sender proof checks, or cache authorization decisions by subject to cut AS calls. Optimize connection pools, AS capacity, token lifetimes, and bounded caching per risk.

### 23.6. Performance regression thresholds

Set thresholds from real SLOs/traffic and confidence windows. Separate expected cache-miss dependency latency from local JWT verifier regressions. If p99 rises while success rates hold, inspect AS/network/cache; if 401 rises, inspect contracts/classification before optimizing.

## 24. Resilience and Chaos Compatibility Tests

### 24.1. Failure injection matrix

| Injected failure | Expected behavior |
|---|---|
| AS timeout | Opaque path unavailable, no JWT fallback |
| AS HTTP 429 | Bounded retry/backoff, no retry storm |
| AS HTTP 5xx | Circuit/bulkhead; fail closed |
| AS TLS certificate mismatch | Reject connection |
| Invalid RS caller secret | Caller unauthorized, no user-scope mapping |
| JWKS timeout | JWT path unavailable, no opaque fallback |
| Unknown JWKS kid flood | Bounded refresh |
| Cache unavailable | Fresh AS call if budget permits, else fail closed |
| Missing policy config | Safe startup/readiness failure |
| Secret manager unavailable | No permissive default credential |
| Gateway strips Authorization | Protected endpoint denies |
| One replica old, one new | Follows supported matrix, no random path |
| Telemetry exporter down | Auth decision unaffected |
| Clock drift | Exp/nbf tests and alerts; no unlimited leeway |
| AS regional failover | Trusted endpoint/cert/caller context valid |

### 24.2. Token spray

Generate floods of random JWT-shaped and opaque-prefixed strings. Measure CPU, JWKS refreshes, AS QPS, memory, classifier outcomes, rate limits, and queue depth. Unknown/inactive credentials remain rejected; instrumentation must not exhaust service resources.

### 24.3. Concurrent same-token requests

Test multiple concurrent requests with the same opaque token on cache miss. If single-flight is enabled, verify one bounded logical introspection per instance, proper cancellation, and responses shared only across matching cache/trust keys.

### 24.4. Concurrent different-token requests

Test distinct tokens sharing the same sub/client_id with different grants; principals/scopes must never bleed across. Bulkheads bound total remote calls.

### 24.5. Clock and TTL tests

Use fake Clock/Ticker to test exp, cache hard TTLs, revocation timelines, nbf, and leeway. Never rely on long sleeps in CI or mutable system clocks.

### 24.6. Chaos tests never run on production credentials

Use synthetic Clients/tokens/keys and isolated tenants. Never disrupt production AS/JWKS or revoke real customer tokens to test.

### 24.7. Recovery assertions

After AS/JWKS recovers, verify fresh validation, revocation status, cache freshness, retry draining, zero stale authorities, zero fallback, and error metrics returning to baseline.

## 25. Security Compatibility and Regression Testing

### 25.1. Token confusion

- Malformed/invalid-signature JWTs must never try introspection.
- Inactive/timed-out opaque tokens must never try JWT.
- Unknown namespaces reject.
- Client headers do not select validators.
- Token namespace collisions fail config checks.

### 25.2. Privilege escalation

- Never union scopes across JWT and opaque tokens.
- Never reuse principal caches by subject/client ID.
- Never prefix-match scopes.
- Exact audience/resource validation.
- Tenant/object checks never dropped.
- Old sessions/principals do not survive token switches if policy requires clearing.

### 25.3. Replay/sender constraints

If DPoP/mTLS is used:
- Invalid proofs/certs reject.
- Wrong ath/htm/htu/jkt/certificates reject.
- Reused jti rejects per replay policy.
- Cache hits never skip proof verification.
- Legacy and opaque paths have documented sender-binding semantics.

### 25.4. Secrets and telemetry

Synthetic canaries check that logs/traces/CI/APMs contain zero:
- Authorization Bearer headers.
- Compact JWT tokens.
- Opaque tokens.
- Refresh tokens/authorization codes.
- RS introspection Basic/private-key credentials.
- DPoP proofs/private keys.
- Full introspection responses/claims.

Inspect app logs, auto-instrumentation, collectors, vendor raw exports, CI artifacts, and exception messages.

### 25.5. BOLA and API abuse

Test cross-tenant/order IDs, mass assignment, alternate routes/methods, pagination/export, bulk endpoints, and object-level authorization. JWT vs opaque paths must never cause domain-layer divergence.

### 25.6. Fuzz inputs

Fuzz Authorization header parsing, token lengths, compact JWT segments, Unicode, control chars, duplicate headers, malformed JSON, oversized AS responses, and custom claim types. Assert bounded CPU/memory, zero crashes/leaks, and safe rejection.

### 25.7. Mutation tests

Deliberately:
- Remove the aud validator.
- Remove the exp validator.
- Replace AND with OR.
- Remove tenant filters.
- Let invalid JWTs fall back to introspection.
- Let AS timeouts fall back to JWT.
- Cache by subject.
- Make sliding TTL infinite.
- Enable HTTP body capture.
The test suite must fail correspondingly.

## 26. Mixed-Version Deployment Compatibility Tests

### 26.1. Supported rolling combinations

~~~text
Release sequence:
  RS-v1 JWT-only
  RS-v2 dual-capable (initially legacy acceptance)
  AS-v2 canary opaque issuance
  Client-v2 opaque cohort
  RS-v3 opaque-only
~~~

### 26.2. Testing old/new replicas concurrently

During rolling updates:
- Legacy JWT requests reach old and new RSs per supported policy.
- Opaque tokens route only to dual-capable or opaque-only RSs.
- Load balancers must never send opaque tokens to JWT-only RSs.
- Opaque-only policies must never roll out before all Clients/AS meet readiness criteria.
- Config/policy versions are observed per replica.

### 26.3. Old AS/new RS

A new dual RS may need compatibility with older response profiles. If the AS does not yet return required aud/exp, strict profiles must reject or migration must upgrade the AS first; never silently drop requirements.

### 26.4. New AS/old RS

The AS must never issue opaque tokens to cohorts routing to JWT-only RSs. Feature flags/Client registries must keep legacy issuance for those cohorts until RSs are ready.

### 26.5. Rolling cache schemas

Old RSs must not parse new cache entries and treat missing new fields as optional if security-critical. Version cache namespaces/schemas; incompatible entries miss and revalidate rather than being reused permissively.

### 26.6. Multi-region tests

Each region needs exact AS endpoints, TLS trust, caller credentials, issuer/resource configs, policy versions, and revocation consistency. Test cross-region failover, stale DNS, and replica skew.

### 26.7. Config rollback

Rolling back the RS binary while keeping new AS issuance can send opaque tokens to a JWT-only validator. Rollback plans must coordinate AS issuance, Client cohort routing, and RS policy—never rolling back container images alone.

## 27. Test Data, Environments, and Secret Hygiene

### 27.1. Environment matrix

| Environment | AS/JWKS | Credentials | Data |
|---|---|---|---|
| Unit | In-memory fake | None/test-only | Synthetic |
| Component | Stub server | Ephemeral test secrets/keys | Synthetic |
| Integration | AS sandbox + JWKS stub | Test Client credentials | Isolated test tenant |
| Staging | Staging AS/JWKS | Staging secrets | Non-production |
| Production smoke | Approved production AS | Dedicated least-privilege test Client | Isolated probe resources |

### 27.2. Never use production tokens as fixtures

Live tokens can be revoked, expire, or leak. Test corpora must reproduce behaviors with synthetic tokens and test signing keys.

### 27.3. Signing key separation

Never copy production JWT signing private keys into tests. Public JWKS may be used if valid and permitted by policy; private test keypairs must remain completely separate.

### 27.4. Synthetic opaque tokens

Opaque token strings in tests are fake identifiers; AS stubs map them to active/inactive fixtures. They do not need production token entropy to test parsers, unless separately testing entropy/length with synthetic values.

### 27.5. Secret injection

Integration tests pull ephemeral secrets from CI secret managers or generate test keys. Never pass secrets via command-line/process arguments where they show up in process listings; never echo env variables.

### 27.6. Cleanup

After tests, revoke test grants/tokens if the AS sandbox retains state, delete ephemeral keys/credentials, and retain only redacted artifacts. Never dump raw Authorization headers on test failures.

### 27.7. Test isolation

Each suite uses unique test client/tenant namespaces so parallel tests cannot interfere. Never share refresh tokens or mutable authorization state across parallel tests.

## 28. Compatibility Release Gates and Go/No-Go Criteria

### 28.1. Gate before starting canary

- AS–RS contract approved.
- Token classifier unambiguous.
- Both validators strict with zero fallback.
- Client cohort identified.
- AS capacity/credentials/TLS ready.
- Common authorization parity suite green.
- Cache/revocation budget approved.
- Telemetry redaction tests green.
- Rollback owner and sunset date recorded.

### 28.2. Gate to expand cohorts

- Opaque token success rate in supported cohorts meets target.
- 401/403 reasons explained, zero unexpected profile mismatches.
- AS p95/p99/QPS and cache misses within budget.
- Revocation probes within lag budget.
- Zero token/secret canary leaks.
- Zero cross-tenant/privilege regressions.
- Old Client versions still follow the supported contract.
- All RS replicas report expected policy versions.

### 28.3. Opaque-only gate

- Legacy JWT issuance stopped.
- Legacy requests drained/expired/revoked.
- Oldest supported Client migrated or retired.
- JWT namespace rejected.
- Zero JWT JWKS fetch/validator fallback.
- AS opaque path capacity/reliability meets SLO.
- Rollback does not require re-enabling compromised trust.
- Security/operations owners sign off.

### 28.4. No-go triggers

Halt rollout immediately when:
- Invalid JWTs can fall back to opaque.
- Opaque unavailable can fall back to JWT.
- Audience/expiry/scope/tenant checks are skipped.
- Cross-path principal/cache bleeding occurs.
- Unauthorized business side effects occur.
- Secrets/tokens appear in telemetry.
- Unknown token namespaces are permitted.
- AS/JWKS error mapping triggers Client retry storms.
- Mixed-version fleets route to unsupported validators.

### 28.5. Compatibility debt

If keeping legacy support longer, record owner, reason, sunset date, and usage metrics. Never let temporary dual mode become permanent undocumented architecture.

## 29. Case Study 1 — Old Client Still Decodes JWT After AS Switches to Opaque

### 29.1. Context

AS starts issuing opaque tokens for mobile Client v2. Client v1 still reads JWT claims for exp and scope, so it cannot understand the new tokens. Some requests still reach the API, yet the UI thinks the user lacks permissions or refreshes repeatedly.

### 29.2. Symptoms

~~~text
AS issuance for cohort: opaque
Resource API: opaque introspection active=true
Client v1: token parsing/claim extraction failure
Client v2: normal
401 rate: normal or low
Client-side authorization/refresh errors: increased
~~~

### 29.3. Root cause

The Client depended on an implementation detail of the access token format instead of the token response contract. Opaque tokens must not be decoded to read claims.

### 29.4. Tests to add

- Client v1/v2 contract tests with token response fixtures.
- Client does not parse opaque strings.
- expires_in/refresh scheduling from token response metadata.
- Scope/capability UI does not rely on raw access-token claims.
- invalid_grant/refresh rotation behavior.
- Offline upgrade/resume paths.

### 29.5. Remediation

Keep JWT issuance for Client v1 during a bounded cohort/drain window or require Client upgrade/re-auth per policy. Never push opaque tokens to incompatible Clients. Open the cohort only after Client v2 passes.

**Lesson:** API RSs can be compatible while Clients remain incompatible with the token response/format.

## 30. Case Study 2 — Dual-Capable RS While One Replica Remains JWT-Only

### 30.1. Context

A rolling update deploys 70% RS replicas supporting dual validation; the AS turns on opaque issuance for a cohort. The load balancer still routes requests to the 30% legacy RS replicas.

### 30.2. Symptoms

~~~text
Opaque token requests:
  RS-v2 replicas: pass
  RS-v1 replicas: 401

Same Client, same token, outcome varies by Pod.
Policy version metrics show mixed fleet.
~~~

### 30.3. Root cause

Wrong rollout ordering: AS issued opaque tokens before all RS instances were ready. Readiness checked only process health, not config/policy versions.

### 30.4. Tests to add

- Mixed replica integration tests.
- Deployment rollout simulation.
- Policy version metrics/readiness gates.
- AS issuance feature flag gated until all RSs are ready.
- Direct service/load balancer route coverage.
- Synchronized rollback tests across RS/AS/Client cohorts.

### 30.5. Remediation

Hold opaque issuance, finish RS rollout, verify all regions/pods report the expected policy version, and then re-enable canary. Never flip the classifier unknown→JWT or disable auth to cut errors.

**Lesson:** Compatibility must account for the entire fleet state, not just one binary on a laptop.

## 31. Case Study 3 — Scope Mapping Differs Between JWT and Introspection

### 31.1. Context

Legacy JWTs store scopes in claim scp as an array. AS introspection returns scope as a space-delimited string. The new adapter splits by comma, dropping or merging authorities improperly.

### 31.2. Symptoms

~~~text
JWT principal:
  SCOPE_orders:read
  SCOPE_orders:cancel

Opaque principal:
  SCOPE_orders:read orders:cancel

Expected common scopes:
  {orders:read, orders:cancel}
~~~

### 31.3. Root cause

The adapters did not follow the same scope-parsing contract. The authorization layer received an unequal authority string.

### 31.4. Tests to add

- Provider fixture array/scp parsing per legacy profile.
- Introspection fixture space-delimited scope parsing.
- Exact normalized scope sets.
- Empty/duplicate/unknown/whitespace/wrong-type negative cases.
- AND/OR route authorization parity.
- Zero prefix matching.

### 31.5. Remediation

Fix the parser in the right adapter while keeping source claim names/formats versioned. Never fix with wildcards or default scopes. Test identical fixtures across JWT and opaque normalizers.

**Lesson:** Compatibility requires comparing semantics after normalization, not merely field names.

## 32. Case Study 4 — AS Timeout Mapped to invalid_token Causes Client Refresh Storm

### 32.1. Context

An AS network issue causes introspection timeouts. The RS catches a generic exception and returns 401 invalid_token. Clients treat 401 as expired access tokens and refresh continuously.

### 32.2. Symptoms

~~~text
AS timeout rises
RS 401 invalid_token rises
Client refresh/token endpoint QPS rises
AS load increases further
JWT path remains healthy
~~~

### 32.3. Root cause

Validation unavailable was confused with authoritative active=false. The HTTP contract prevented Clients from distinguishing invalid credentials from server dependency failures.

### 32.4. Tests to add

- AS timeout → typed ValidationUnavailable.
- Zero JWT fallback.
- Zero principals/business side effects.
- API maps to documented 5xx or safe transient errors.
- Client 5xx bounded retries with jitter; zero refresh.
- AS recovery does not replay unbounded queued requests.

### 32.5. Remediation

Separate typed exceptions and HTTP mappings. Circuit breakers/Bulkheads/budgets protect the AS. Clients refresh only on 401/token-expiry contracts, never on 503.

**Lesson:** Status codes are part of compatibility; wrong mappings can turn an outage into a retry storm.

## 33. Case Study 5 — Same Subject Causes Cache Authority Bleed

### 33.1. Context

An old JWT and a new opaque token share the same sub. The principal cache is keyed by subject, so an opaque token with only orders:read inherits orders:cancel authorities from the old JWT.

### 33.2. Symptoms

~~~text
JWT T1:
  sub=user-42
  scope=orders:read orders:cancel

Opaque T2:
  sub=user-42
  scope=orders:read

Expected T2:
  read only

Observed T2:
  read + cancel
~~~

### 33.3. Root cause

Cache keys were not bound to tokens/trust contexts; the migration adapter conflated identity and grant state.

### 33.4. Tests to add

- Same sub/different tokens/different scopes.
- Same sub/different issuers.
- Concurrent JWT/opaque requests.
- Cache partitioned by validation path/issuer/audience/policy/token identity.
- Zero SecurityContext sharing.

### 33.5. Remediation

Remove shared subject principal caches or build per-token/trust-context cache keys using protected HMAC fingerprints; never log fingerprints. Cache hard TTLs follow exp/revoke budgets.

**Lesson:** Identity equality does not mean credential/grant equality.

## 34. Anti-Patterns in Compatibility Testing

| Anti-pattern | Risk | Correct practice |
|---|---|---|
| Test only latest Client + latest RS | Misses supported legacy combinations | Explicit compatibility matrix |
| Run unit validator tests and mark migration passed | Misses HTTP/framework/AS contracts | Raw Bearer integration |
| Mock principals for all tests | Bypasses classifier/JWKS/introspection | Layered test pyramid |
| Assert HTTP status only | Hides wrong path/side effects | Assert call counts, principal, policy, effects |
| Invalid-signature JWT falls back to introspection | Downgrade/token confusion | One classifier, one path |
| Opaque timeout falls back to JWT | Cross-trust fallback | Typed unavailable, fail closed |
| Client header chooses validator | Untrusted policy control | Server-side namespace/route |
| Parse opaque token as JWT | Client coupling/data leaks | Treat as opaque |
| Decode JWT without signature verification | Fake principal | Full signature and claim validation |
| Union scopes across JWT/opaque | Privilege escalation | Per-request verified grants |
| Cache principals by sub | Authority bleed | Token-specific trust-context cache |
| Merge subs from multiple issuers | Identity collision | Issuer + subject namespace |
| Scope prefix matching | Scope confusion | Exact scope sets |
| Missing scope becomes default read | Privilege expansion | Zero default grants |
| Treat AS HTTP 200 active=false as outage | Wrong alerting | Separate dependency and token outcomes |
| Map AS timeout to 401 invalid_token | Client refresh storm | Dependency-unavailable semantics |
| Map AS caller 401 to insufficient_scope | Wrong trust boundary | RS–AS integration failure |
| JWT JWKS timeout falls back to introspection | Path confusion | JWT path unavailable |
| Opaque AS timeout falls back to JWT | Path confusion | Opaque path unavailable |
| Use production tokens as fixtures | Credential leakage | Synthetic fixtures |
| Copy production signing private key into CI | Key compromise | Test-only keypairs |
| Capture HTTP bodies/headers in tests | Secrets in artifacts | Redacted test transport |
| Warm-cache benchmarks only | Hides cold-miss latency | Cold/warm/unique-token load tests |
| Test single replica only | Misses mixed-version bugs | Fleet/rolling integration |
| Skip config version skew tests | Random acceptance | Runtime policy version gates |
| Skip old Client refreshes | Mobile/session breakage | Oldest-supported Client suite |
| Happy-path introspection tests only | Misses type/error regressions | Negative AS contract corpus |
| Assume aud/exp always present in RFC response | Wrong assumptions | Explicit AS-RS profiles |
| Use trace counts for adoption | Sampling bias | Aggregate metrics |
| Skip revocation lag tests | Stale grants accepted | Fake clock + revoke probes |
| Cache hits skip DPoP proof | Replays accepted | Verify sender proof per request |
| Disable CSRF to make tests pass | Browser/session risks | Proper CSRF test profiles |
| 403 tests without positive control | False positives from CSRF/WAF | Valid token + valid CSRF fixture |
| Roll back binary only, not config/issuance | Incompatible fleet | Coordinated rollback plan |
| Never sunset legacy path | Permanent attack surface | Exit criteria + removal owner |
| Canary tests only one Client | Unrepresentative of cohort | Cohort/platform matrix |
| No no-side-effect assertions | Unauthorized mutations | DB/event/downstream assertions |
| Telemetry logs token prefixes | Credential correlation | Safe enums only |

### 34.1. Review questions

- Is there a test proving invalid JWTs never call the introspector?
- Is there a test proving opaque timeouts never call the JWT validator?
- Is there a test sending raw Authorization headers through the actual SecurityFilterChain?
- Is there a test proving old Clients never receive opaque tokens outside supported windows?
- Is there a test proving two replicas on different policy versions never misroute credentials?
- Is there a test proving tokens sharing a sub with different scopes never share caches?
- Is there a test proving AS outages do not trigger Client refresh storms?
- Is there a test proving zero secret/token markers appear in telemetry/CI artifacts?

## 35. Comprehensive Compatibility Test Matrix

| Group | Test case | Expected |
|---|---|---|
| Matrix | Old Client + legacy RS + legacy AS | Supported in window |
| Matrix | Old Client + dual RS + legacy issuance | JWT passes |
| Matrix | New Client + dual RS + opaque AS | Opaque passes |
| Matrix | New Client + opaque-only RS + opaque AS | Opaque passes |
| Matrix | Old Client JWT + opaque-only RS | Rejected after sunset |
| Matrix | Opaque Client → JWT-only replica | Prevented by deployment gate |
| Classifier | Valid legacy JWT namespace | JWT path only |
| Classifier | Opaque namespace | Introspection only |
| Classifier | Unknown/ambiguous | Reject, zero validator calls |
| Classifier | Malformed/invalid-signature JWT | JWT rejects, zero opaque fallback |
| Classifier | Opaque inactive/timeout | Opaque outcome, zero JWT fallback |
| JWT | Valid signature/issuer/aud/exp | Verified principal |
| JWT | alg none/unsupported | Reject |
| JWT | Wrong issuer/aud/exp/nbf/type | Reject |
| JWT | Unknown kid | Bounded JWKS refresh |
| JWT | JWKS timeout | Validation unavailable |
| JWT | K1/K2 rotation overlap | Only approved keys accepted |
| Opaque | HTTP 200 active=true | Continue profile checks |
| Opaque | HTTP 200 active=false | 401 invalid_token |
| Opaque | Missing/wrong-type active | Protocol/profile failure |
| Opaque | Missing aud/exp when required | Reject |
| Opaque | Wrong audience/expired | Reject |
| Opaque | Malformed JSON/oversized response | Reject, no principal |
| Opaque | AS caller HTTP 401/403 | Integration failure |
| Opaque | AS 429/5xx/timeout/TLS | Unavailable, fail closed |
| Scope | Same grants across paths | Identical decisions |
| Scope | Read-only calls cancel | 403 |
| Scope | Export read-only | Deny if AND |
| Scope | Export export-only | Deny if AND |
| Scope | Read + export | Passes scope check |
| Scope | Prefix/wildcard/case mismatch | Zero accidental matches |
| Identity | Same sub, different issuers | Separate identities |
| Identity | Same sub, different scopes | Zero unioning |
| Tenant | Wrong tenant path/header | Deny |
| Tenant | DB row belongs to another tenant | Deny/no data |
| Owner | Wrong object owner | Deny |
| Client | v1 decodes JWT claims | Only legacy cohort supported |
| Client | v2 treats token as opaque | Zero decode requirements |
| Client | expires_in refresh schedule | Accurate |
| Client | Refresh rotation/reuse | Contract behavior |
| Client | Concurrent refreshes | Zero storms/reuse bugs |
| Client | invalid_grant | Re-auth; bounded attempts |
| API | Missing Bearer | 401 challenge |
| API | Invalid token | 401 invalid_token |
| API | Insufficient scope | 403 insufficient_scope |
| API | AS unavailable | Documented 5xx; no refresh loop |
| API | Error body schema | Backward-compatible |
| API | CORS challenge exposure | Accurate browser behavior |
| Framework | Servlet chain | Exact validator bean |
| Framework | WebFlux chain | Reactive non-blocking path |
| Framework | Method security | Actual proxy enforcement |
| Framework | Unknown route | Default deny |
| Gateway | Authorization header forwarding | Exact, zero logging |
| Gateway | Direct backend access | Still protected |
| Gateway | CORS preflight | Zero business authorization |
| Deploy | Dual RS before AS opaque issuance | Safe ordering |
| Deploy | Mixed replicas | Zero unsupported routing |
| Deploy | Config version skew | Detected/held |
| Deploy | Rollback binary + AS config | Supported combination |
| Cache | JWT JWKS cache | Separate namespace |
| Cache | Opaque positive hit | Valid within hard TTL |
| Cache | Expiry/revoke | Fresh revalidation |
| Cache | Same sub/different tokens | Isolated grants |
| Cache | AS outage after hard TTL | Fail closed |
| Cache | Policy version change | Invalidate/revalidate |
| Sender | DPoP/mTLS-bound token | Proof on every request |
| Resilience | Unique-token flood | Bounded CPU/QPS |
| Resilience | Same-token concurrent misses | Single-flight if configured |
| Resilience | Cache outage | Bounded AS call or reject |
| Resilience | Telemetry outage | Auth decisions unaffected |
| Security | Token/secret canary in logs | Test fails |
| Security | Token/secret canary in traces | Test fails |
| Security | CI artifacts | Zero raw credentials |
| Migration | Opaque adoption ratio | Accurate denominator |
| Migration | Legacy traffic drain | Sunset evidence |
| Migration | Opaque-only state | JWT rejected/no fallback |
| Rollback | Compromised legacy key | Never re-enabled |
| Side effects | Invalid/missing scope/wrong tenant | Zero writes/events |
| Audit | Security decisions | Separate protected audit trail |

### 35.1. Exit evidence

Release owners must hold evidence of:
- AS and RS contract test reports.
- Executed supported compatibility matrix.
- Raw Bearer integration test reports.
- Path call-count/no-fallback assertions.
- Authorization parity and no-side-effect results.
- Client compatibility and refresh tests.
- Mixed-version deployment/rollback evidence.
- Cache/revocation/chaos/load reports.
- Telemetry canary zero-leak results.
- Signed go/no-go decision and sunset owner.

## 36. Checklist Before Expanding Migration Cohorts

### 36.1. Contracts and supported versions

- [ ] Versioned AS–RS contract exists with owner and profile fields.
- [ ] Matrix of supported Client/AS/RS/Gateway versions exists.
- [ ] Explicit unsupported combinations and safe behaviors are defined.
- [ ] Token namespaces are unambiguous/collision-free per AS contract.
- [ ] Classifier is server-side; Clients do not choose validators.
- [ ] Each token takes exactly one validation path.
- [ ] Invalid JWTs do not fall back to introspection.
- [ ] Opaque unavailable does not fall back to JWT.
- [ ] Unknown tokens reject; zero permissive defaults.

### 36.2. Validators and principals

- [ ] JWT signature/algorithm/issuer/audience/exp/nbf/kid are strict.
- [ ] JWKS refresh/rotation/unknown-kid are bounded.
- [ ] Opaque AS caller auth/TLS/active/profile are strict.
- [ ] Required aud/exp/token class are formalized in contract.
- [ ] Wrong-type/malformed/missing security-critical fields reject.
- [ ] Common principals are constructed only after verification.
- [ ] Issuer namespace accompanies subject.
- [ ] Zero unioning of scopes/authorities across credentials.
- [ ] Principal caches never key by subject/client ID.

### 36.3. Authorization and API

- [ ] JWT/opaque scope mappings have parity fixtures.
- [ ] Exact scope matching, explicit AND/OR.
- [ ] Exact resource audiences per API.
- [ ] Tenant/owner/domain checks stay intact.
- [ ] Default deny on unknown routes/methods.
- [ ] CSRF/CORS policies match browser/session threat models.
- [ ] 401/403/404/5xx semantics stay steady.
- [ ] WWW-Authenticate/error bodies stay backward compatible.
- [ ] Zero business side effects on rejected requests.
- [ ] Idempotency/retry behavior tested for write APIs.

### 36.4. Clients and deployments

- [ ] Oldest supported Client tested.
- [ ] New Clients do not decode opaque tokens.
- [ ] Token response/refresh/rotation/logout contract tested.
- [ ] Dual-capable RS rolled out before opaque issuance.
- [ ] All replicas/regions report expected policy versions.
- [ ] Mixed-version routing sends zero opaque tokens to JWT-only RSs.
- [ ] Rollback coordinates RS/AS/Client cohorts.
- [ ] Legacy drain/sunset date and owner are clear.
- [ ] Opaque-only retirement tests pass.

### 36.5. Caching, resilience, and telemetry

- [ ] JWKS and opaque caches are separated.
- [ ] Positive TTLs are hard-bounded by exp/revoke budgets.
- [ ] Revocation lag probes pass.
- [ ] AS/JWKS timeout/retry/bulkhead/circuit tests pass.
- [ ] Unique-token spray/cold-cache load tests pass.
- [ ] DPoP/mTLS proofs run on every request if applicable.
- [ ] Zero token/secret canaries in logs/traces/CI/APMs.
- [ ] Metrics are sampling-independent and low-cardinality.
- [ ] Audit pipeline is separate from traces.
- [ ] Runbooks for 401/403/outages/key compromise are reviewed.

## 37. Compatibility Runbook When a Release Fails

### 37.1. Step 1 — identify scope

Gather release version, migration mode, policy version, cohort, region, route template, and time window. Never ask for raw tokens or paste Authorization headers into incident tickets.

### 37.2. Step 2 — identify path

Check safe metrics:
- Classifier outcomes legacy_jwt/opaque/unknown.
- JWT validator outcomes signature/issuer/audience/exp/JWKS.
- Opaque AS HTTP statuses and active outcomes.
- Common authorization decisions.
- Cache hits/misses/expiries.
- RS/AS config versions.

### 37.3. Step 3 — classify failure

~~~text
Unknown classifier rises:
  Namespace or Client migration mismatch.

JWT invalid signature rises:
  Signing key/algorithm/issuer change or attack.

Opaque AS caller 401/403:
  RS machine credentials/AS permission.

Opaque HTTP 200 active=false rises:
  Grant/revocation/token-class change.

AS/JWKS timeout:
  Dependency unavailable, not invalid token.

403 missing_scope rises:
  Scope grant/mapping or route policy.

403 tenant/owner rises:
  Domain policy/data/ownership.
~~~

### 37.4. Step 4 — never change multiple controls at once

Do not simultaneously tweak the classifier, relax audience, lengthen cache TTL, and roll back the Client. Pick the root cause, build a synthetic reproduction, and make small, tested changes.

### 37.5. Step 5 — rollback decision

- Legacy trust remains safe, pre-sunset: controlled rollback to dual/legacy cohort may proceed.
- Legacy signing keys compromised: never re-enable legacy.
- Opaque AS outage: fail closed for opaque requests lacking verified state.
- Unknown classifier: hold cohort, zero fallback.
- Common authorization regression: fix/roll back policy while preserving audience/tenant protections.

### 37.6. Step 6 — verify recovery

Run valid/invalid token tests for both paths, zero fallback, scope parity, mixed replicas, cache expiry, revocation, Client refresh, zero side effects, and zero-leak telemetry. Only then reopen cohorts.

### 37.7. Incident report

Record impacted versions/cohorts/routes, root cause, error taxonomy, data/credential exposure, rollback decision, revocation lag, remediation, regression test IDs, and sunset impact. Put zero secrets into the report.

## 38. Self-Check Questions

1. How does compatibility testing differ from unit testing each validator?
2. Why do you need a Client/AS/RS/Gateway version matrix?
3. How should an unsupported combination be handled?
4. Why must contracts be versioned?
5. Does RFC 7662 require every AS to return aud and exp?
6. When do aud/exp fields become required under a resource profile?
7. Why is token format only a routing hint?
8. Why must invalid-signature JWTs never fall back to introspection?
9. Why must opaque AS timeouts never fall back to JWT?
10. Can a Client select the validator via X-Token-Type?
11. How do prefix collisions affect the classifier?
12. What parser risks can fuzz tests uncover?
13. Does JWT signature validation detect token revocation immediately?
14. How does JWKS rotation differ from token revocation?
15. How should scopes in a JWT array and an introspection string be normalized?
16. Why must scopes never be unioned across old and new tokens?
17. Can the same sub from two issuers represent two identities?
18. Why must common principals keep the issuer namespace?
19. Should missing scope and empty scope be distinguished?
20. How does HTTP 401 differ from 403 insufficient_scope?
21. Should an AS timeout map to 401 or a dependency error?
22. Why does error mapping affect Client refresh storms?
23. Which migration strategy do old Clients decoding JWT claims require?
24. Where should Clients obtain expires_in for opaque tokens?
25. Should refresh tokens ever be sent to Resource APIs?
26. Why does refresh rotation need concurrent refresh tests?
27. How does Servlet SecurityFilterChain differ from WebFlux SecurityWebFilterChain?
28. What do mock principal tests bypass?
29. Why are raw Bearer integration tests needed?
30. How do you prove each token calls only one validator?
31. Why must JWKS and opaque introspection caches be separated?
32. How does hard TTL differ from sliding TTL?
33. What do revocation probes measure?
34. Can cache hits skip DPoP proofs?
35. Why can rolling deployments cause random 401s?
36. Should RSs or AS opaque issuance deploy first?
37. How do you test cache schema compatibility?
38. Which metrics measure opaque adoption accurately?
39. Why does trace sampling fail to measure migration share?
40. What evidence does a release need before opaque-only cutover?

## 39. Hands-On Exercises

### 39.1. Exercise 1 — building a compatibility matrix

An organization has Client v1 (JWT-only), Client v2 (opaque-capable), RS v1 (JWT-only), RS v2 (dual), RS v3 (opaque-only), AS v1 (JWT issuance), and AS v2 (JWT + opaque issuance). List supported/unsupported combinations, rollout ordering, and safe behavior for each combination.

### 39.2. Exercise 2 — contract fixtures

Create synthetic fixtures for:
- JWT valid, wrong issuer, wrong audience, expired, invalid signature, unknown kid.
- Opaque active true/false, missing active, wrong audience type, missing exp, expired, malformed JSON.
- Token response v1/v2, refresh rotation, invalid_grant.
- API 401/403/503 responses.

Give each fixture expected classifier path, validator outcome, normalized principal, authorization decision, and HTTP response. Never use production tokens/secrets.

### 39.3. Exercise 3 — prove zero fallback

Write tests with mocks/call counters proving:
- Invalid JWT calls only the JWT validator.
- Opaque timeout calls only the introspector.
- Unknown token calls neither validator.
- JWKS unavailable calls zero introspector.
- Opaque active=false calls zero JWT validator.

Then pass raw Bearer headers through the real Spring Security filter chain to prove framework wiring.

### 39.4. Exercise 4 — scope parity

Legacy JWT has an scp array and opaque response has a scope string. Write normalizers and tests proving identical grants produce identical decisions. Add negative tests for read-only/export-only/cancel-only, prefix collisions, wrong types, and tenant mismatches.

### 39.5. Exercise 5 — Client compatibility

Client v1 decodes JWT exp/scope; Client v2 uses expires_in and never decodes opaque tokens. Design staged cohort migration, refresh/rotation/logout, offline old mobile apps, and forced-upgrade policies.

### 39.6. Exercise 6 — mixed-version deployment

Simulate rolling RS v1→v2, AS enabling opaque issuance, Client v2 cohort. Test a v1 replica still taking traffic. Design readiness/version gates and prove zero opaque requests reach JWT-only RSs.

### 39.7. Exercise 7 — caching and revocation

Using fake Clock/Ticker, AS active=true at t0, revoke at t2, hard TTL 5 seconds. Test hit at t3, expired at t5, and AS unavailable after t5. Prove zero sliding TTL, zero JWT fallback, and zero side effects.

### 39.8. Exercise 8 — performance and chaos

Load test JWT, opaque hit/miss, cold starts, unique-token sprays, AS latency, 429/503, JWKS timeouts, cache outages, and Client refresh storms. Measure p95/p99, AS QPS, pool concurrency, heap, error taxonomy, and recovery.

### 39.9. Exercise 9 — migration go/no-go

Propose dashboards and release gates for canary 1% → 5% → 25% → 50% → 100%. Thresholds must come from real baselines/SLOs; stop when zero-fallback, audience/scope/tenant regressions, revocation lag, or secret canaries fail.

## 40. Conclusion and References

**Compatibility testing** during JWT-to-opaque access token migration must prove the system works across multiple versions of Clients, AS, RS, Gateways, and deployment states. The focus is not only which tokens verify successfully, but also **which tokens are rejected, on which path they are rejected, and whether permissions hold accurately after normalization**.

A safe migration has versioned contracts, a compatibility matrix, a server-defined classifier selecting exactly one validator, independent JWT/JWKS and opaque introspection tests, common authorization parity, raw Bearer integration tests, cache/revocation/chaos coverage, mixed-version rollout gates, Client refresh compatibility, rollback, and sunset evidence. **Zero fallback between trust paths, zero unioning of scopes, zero permissive unknown tokens, and zero compromising security invariants to turn tests green.**

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, grants, refresh, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header, invalid_token, and insufficient_scope.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and time semantics.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JWS signing and compact serialization.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key rotation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller and sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
- [Spring Security — Servlet Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoders and validators.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection.
- [Spring Security — Reactive Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): reactive JWT validation.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers and authorization rules.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Servlet integration testing.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): reactive and HTTP integration testing.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and reactive test patterns.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, events, and trace context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): trace propagation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization and object-level risks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential handling and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging and sensitive data minimization.

**Version and scope note:** The classifier, fixtures, normalized principal, and test skeletons are educational models; API composition, claim conversion, exception mapping, and SecurityFilterChain wiring depend on your Spring Boot/Spring Security BOM and Servlet/WebFlux stack. Token prefixes should only be used when the AS contract guarantees a collision-free namespace. TTLs, timeouts, rollout percentages, and thresholds must derive from real token lifetimes, revocation guarantees, traffic, and SLOs; they are not production defaults. This content was written in **STEP 4**; specialist Content QA/refactoring belongs to STEP 6 and has not yet been performed.
