# Designing Token Validation

## 1. Capstone Problem

An access token with a valid signature can still be misused: a token intended for another API, a token of another tenant, an expired token, or a token intended only for a login application. Therefore, token validation design must simultaneously answer three questions: who issued the information, is the information permitted to be used here at this moment, and is the specific request permitted to execute?

The practice lab uses a hypothetical system called **Harbor**, a multi-tenant order management platform. The system consists of an authorization server, web application, data sync workload, and Orders API. Learners design the token validation layer at Orders API, along with configuration contracts, error handling, and an acceptance test suite.

In this lesson, `.example` domains, durations, endpoints, and extension claims are illustrative choices. They help turn IAM requirements into a verifiable design, not default configurations applicable to every product.

Deliverables must explain why valid tokens are accepted, where invalid tokens are blocked, and how the system behaves when required verification data cannot be obtained.

## 2. Selecting the Right Token Type and Trust Scope

### 2.1. Harbor's Contract

Orders API selects asymmetrically signed JWT access tokens following the RFC 9068 profile. OIDC login tokens, refresh tokens, and client-authentication JWTs must not be used in place of API access tokens.

This profile specifies `typ` as `at+jwt` or `application/at+jwt`; required claims include `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`. The resource server verifies signature, exact issuer, matching audience, and expiration. This is a profile specifically for access tokens, not a universal requirement set for all JWTs. [RFC 9068, Sections 2 and 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Harbor adds `tenant_id` and `actor_kind` to its internal contract. The second claim distinguishes human users from workloads; never guess principal kind solely from the format of `sub`.

| Received Artifact | Orders API Handling |
|---|---|
| Orders API JWT access token | Validate per configured contract |
| Billing API JWT access token | Reject because not intended for Orders API |
| Web application ID token | Reject; valid signature alone is insufficient |
| Refresh token | Reject at resource endpoint |
| Token from unregistered issuer | Reject; do not automatically establish trust |
| Opaque token | Support only if endpoint is explicitly configured for introspection |

Do not fall back to introspection to "try again" on a failed JWT check. If supporting multiple token types, selecting a profile must depend on endpoint configuration or an approved registry, not on the previous mechanism having just rejected the token.

### 2.2. Decoding Does Not Establish Identity

Base64url decoding and reading JSON only yields sender-supplied data. Before validation completes, `sub`, `tenant_id`, `scope`, and `roles` must never be used to query business data or construct a principal.

For example, reading `tenant_id=tenant-b` from the payload and selecting tenant B's database prior to verification carries untrusted data across a security boundary. In Harbor, the router determines the target tenant from known route configuration; the token must prove it matches that target tenant after verification.

## 3. Invariants to Uphold

Learners must reflect the following conditions in their design:

1. Only issuers in the trusted registry can produce a principal.
2. Each endpoint has an explicit audience and token profile.
3. Algorithms and key sources are controlled by server configuration.
4. Unverified data must never turn into roles, tenants, or permissions.
5. A valid token does not automatically grant permissions on all orders within the same tenant.
6. Caches are valid only within declared bounds; network errors do not extend those bounds.
7. When mandatory evidence cannot be obtained, requests do not enter business logic.
8. All nodes apply the same policy version and the same time calculation.
9. Tokens, Authorization headers, and client secrets never appear in logs or error messages.

These invariants are criteria of the capstone. A diagram containing a "validate JWT" step without specifying key source, audience, and failure conditions does not meet requirements.

## 4. Threat Model

Assume attackers can craft arbitrary token strings, alter headers and payloads, send requests directly to the service, replay stolen tokens, and trigger many cache misses. Do not assume all requests pass through the official UI.

| Scenario | What Could Go Wrong | Control in Harbor Design |
|---|---|---|
| Modify payload while keeping old signature | Roles or tenant altered | Signature must be verified before creating principal |
| Use token signed by attacker's server | Signature valid under untrusted key | Keys come only from registered issuers |
| Switch algorithm in header | Verifier picks an out-of-contract mechanism | Per-issuer algorithm allowlist |
| Use ID token at Orders API | Token purpose confusion | Separate profile, type, and audience |
| Send tenant A token to tenant B | Cross-tenant access | Match target tenant after verification |
| Send many random `kid` values | Every request triggers a JWKS fetch | Coalesce refreshes and rate-limit per issuer |
| Keep using token after account lock | Old permissions remain usable | Revocation contract with explicit latency bound |
| Bypass gateway and call service directly | Bypass centralized validator | Service protected by explicit trust boundary |

A stolen bearer token can be replayed within its validity window. Checking signatures and `jti` does not prove the current sender is the party originally issued the token. If the capstone requires replay protection via sender-constrained mechanisms, extend the design with an appropriate profile and verify corresponding proof.

## 5. Trust Registry and Endpoint Policy

### 5.1. Operator-Owned Configuration

The example below is a configuration model, not a library schema:

```yaml
policyVersion: orders-validation-v1
resource:
  audience: "https://orders.harbor.example"
  tokenProfile: "jwt-access-token-rfc9068"
  maxTokenBytes: 8192
  clockSkewSeconds: 60
  maxLifetimeSeconds: 600
trustedIssuers:
  - issuer: "https://identity.harbor.example"
    jwksUri: "https://identity.harbor.example/keys"
    allowedAlgorithms: ["RS256"]
    allowedTypes: ["at+jwt", "application/at+jwt"]
    requireKid: true
    permittedTenants: ["tenant-a", "tenant-b"]
```

In Harbor, `kid` is mandatory so key rotation is unambiguous. This is a practice lab choice. Limits of 8 KiB, 60 seconds, and 600 seconds are also Harbor policies; learners must explain the impact of changing them.

The registry needs restricted update permissions, pre-publish config validation, and a version for traceability. Letting tenants register new issuers is a trust-relationship change, not merely adding an arbitrary URL into a form.

### 5.2. Discovery Does Not Replace Identifying Trusted Issuers

Metadata can provide `jwks_uri`. When using OAuth authorization server metadata, the returned issuer value must match the issuer used for retrieval; mismatched metadata must not be used. [RFC 8414, Section 3.3](https://www.rfc-editor.org/rfc/rfc8414.html#section-3.3).

Harbor fetches metadata from registered issuers during configuration loading. Request validators only use accepted registry snapshots. They never construct discovery URLs from an arbitrary `iss` sent by a caller.

If an endpoint permits multiple issuers, an unverified `iss` may be read to pick an entry **already present in the local allowlist**. This value is only a hint to select configuration. After verification, the issuer must still exactly match the chosen entry.

Fetching JWKS has timeouts, size limits, and network destination controls. Redirects must not silently route requests outside approved destinations. This is also why you must not use an HTTP client carrying business credentials to fetch keys.

## 6. Validation Pipeline

```mermaid
flowchart TD
    A[Request to Orders API] --> B[Validate token transport and input limits]
    B --> C[Select endpoint policy and issuer from registry]
    C --> D[Parse JWS per supported profile]
    D --> E[Select trusted key and verify signature]
    E --> F[Validate claims and timestamps]
    F --> G[Check authoritative state if endpoint requires]
    G --> H[Construct immutable principal]
    H --> I[Check scope, tenant, and resource]
    I --> J[Execute business logic]
    B --> X[Deny or dependency failure]
    C --> X
    D --> X
    E --> X
    F --> X
    G --> X
    I --> X
```

The diagram illustrates trust boundaries, without requiring every library to execute internally in one exact order. For example, a validator can reject malformed headers early to shed load, yet must never treat remaining data as verified.

### 6.1. Extracting the Token from the Request

Harbor's contract uses a single bearer credential in the Authorization header over HTTPS. Servers and proxies must agree on handling duplicate headers, folded headers, and maximum sizes.

Do not accept tokens from query strings in this design because URLs readily appear in many request logs. Do not fall back to an arbitrary cookie to make up for a missing header. A request supplying credentials in multiple ways must not be handled by picking one value arbitrarily.

The authentication filter runs before business handlers and before side-effecting operations. If a reverse proxy terminates TLS, the link from proxy to service must be protected per chosen infrastructure.

### 6.2. Parsing Supported Structure

Harbor supports only three-part compact JWS. JWE, nested JWTs, and extensions outside the profile are rejected. This is a sample system limitation, not an assertion that all JWTs have three parts.

Parsers must limit length and JSON nesting depth, handle UTF-8 properly, and reject duplicate header or claim names in Harbor's contract. Never write a custom JWT parser by splitting strings and calling a generic decode function.

A `crit` header containing unsupported extensions must lead to rejection. Never ignore a critical processing requirement merely because the payload can still be read.

### 6.3. Key Selection and Signature Verification

In Harbor, `alg` must be `RS256`, while `kid` is only used to look up keys in the snapshot of the **exact issuer**. The selected key must match the algorithm, key type, and verification purpose. Never attempt to treat a public key as an HMAC secret if the header switches to a different algorithm.

Key caches are keyed at least by issuer and key ID pair. Two issuers both using `kid=key-1` do not mean they share one key.

Never use `kid` as a file path or directly concatenated query string. Harbor does not fetch keys from `jku`, `x5u`, or public keys embedded inside tokens.

Risks of algorithm selection, trusting key addresses in headers, and JWT type confusion are analyzed in JWT Best Current Practices. Verification uses a maintained and explicitly configured JOSE library. [RFC 8725, Section 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

Verification results must cover the exact transmitted JWS data. Never parse the payload, canonicalize JSON, and re-serialize a different string to compare.

### 6.4. Validating Claims per Contract

After cryptographic verification, Harbor applies the business conditions of the chosen profile:

| Data | Condition at Orders API |
|---|---|
| `iss` | Matches chosen configuration's issuer; never use prefix matching |
| `aud` | Contains Orders API audience; match full elements |
| `sub` | Non-empty string; identifier understood within issuer namespace |
| `client_id` | Client authorized to use the profile and corresponding route |
| `jti` | Non-empty string; usable in defined state mechanisms |
| `tenant_id` | Within issuer scope and matches request's target tenant |
| `actor_kind` | Agreed value, e.g., `user` or `workload` |
| `scope` | Valid type and parsed as a set of values, not substring matching |

If audience is an array, check each element; never search for `orders` inside a string like `https://not-orders.attacker.example`. If Harbor allows multiple audiences, clearly explain scope meaning per resource; the sample lesson prefers issuing tokens dedicated to Orders API.

Subject identity in internal data is the issuer and subject pair. Do not merge two people from two issuers merely because they share the same `sub` or email.

For workloads, a valid `sub` does not turn a workload into a human user. Interactive-user-only routes must check principal kind per separate contract and policy.

### 6.5. Validating Time with Controllable Clocks

JWT NumericDate represents time in seconds since the Unix epoch. `exp` is expiration, `nbf` is earliest accepted time, and `iat` is issuance time; they have distinct meanings. [RFC 7519, Sections 2 and 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Harbor accepts time values as integer seconds within the range handled by the library. Do not coerce string `"2000000000"` into a number or guess millisecond timestamps. This is a stricter constraint of the sample system.

Let validation time be `now` and allowed skew be `S=60` seconds. Harbor's contract specifies:

```text
required: exp, iat
optional: nbf

now < exp + S
nbf absent OR nbf <= now + S
iat <= now + S
exp > iat
exp - iat <= 600 seconds
nbf absent OR nbf <= exp
```

Operations must use safe time types with range checking to avoid integer overflow. Never arbitrarily add an integer received from the token to the current time.

Under the formula above, a token is rejected at exactly `now = exp + 60`. If a library implementation applies leeway differently at boundaries, configure and test it to match the published contract.

The `exp-iat` limit is an additional token-lifetime policy imposed by Harbor. It does not replace expiration checks and should not be mechanically applied to every other issuer.

## 7. Example of an Accept Decision

Using a fixed test clock `now=2000000000`. This is test data, not a token used in real environments.

The following header has been verified by the library using a trusted public key:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "orders-key-2026-11"
}
```

Illustrative payload:

```json
{
  "iss": "https://identity.harbor.example",
  "aud": "https://orders.harbor.example",
  "sub": "user-482",
  "client_id": "harbor-web",
  "iat": 1999999880,
  "nbf": 1999999880,
  "exp": 2000000480,
  "jti": "access-74c2",
  "tenant_id": "tenant-a",
  "actor_kind": "user",
  "scope": "orders:read"
}
```

The two JSON blocks above describe content only; they have no signature and are not a credential sendable to the API.

Request `GET /tenants/tenant-a/orders/order-19` passes token validation when all remaining checks succeed. Afterward, authorization must still check `orders:read`, the order's tenant, and the principal's relationship to the resource.

If the request changes to tenant B, the token grants no permissions in tenant B. If keeping tenant A but using `POST` to edit the order, read scope does not satisfy write scope. If the order belongs to a unit the user lacks permission for, an unexpired token is still insufficient.

Never use checks like `scope.contains("orders:read")` on the raw string. The string `orders:read-all` does not satisfy `orders:read`. Parse scopes into a set and check exact elements.

## 8. Keys, Caching, and Rotation

### 8.1. Explicitly Bounded Caching

Harbor chooses this illustrative design:

| Component | Rule |
|---|---|
| Proactive JWKS refresh | Every 60 seconds, with jitter |
| Key snapshot validity | At most 5 minutes from last successful fetch |
| Refresh on unknown `kid` | Coalesced per issuer; rate-limited |
| Negative cache | Bounded entry count and short duration |
| JWKS fetch failure | Keep original expiration timestamp, never auto-extend |
| New snapshot | Replace old snapshot only after successful validation |

A request using a key present in a still-valid snapshot can continue being verified while the JWKS endpoint is down. This is using still-valid evidence per contract; it is not skipping signature verification.

For an unknown `kid`, the server may only attempt refreshes within bounds. If after a successful update no matching key exists, reject the token. If evidence cannot be obtained because a dependency fails, the request remains blocked and is classified as a dependency error.

Negative caches must not grow unboundedly with attacker-generated `kid` values. Coalesce ongoing refresh requests into one call per issuer to avoid thousands of concurrent connections.

### 8.2. Routine Rotation

Rotation can follow this sequence:

1. Publish the new public key before starting to sign with the new private key.
2. Allow resource servers time to update and verify ability to fetch the key.
3. Begin issuing tokens with the new key ID.
4. Retain the old public key for the duration needed to verify valid old tokens.
5. Stop publishing the old key after the final acceptance timestamp and calculated buffers.

Under current policy, the final acceptance timestamp for tokens signed by the old key depends on last issuance, 600-second max lifetime, and 60-second leeway. If the issuer has exceptions minting longer tokens, this calculation is no longer sufficient.

Algorithm changes also require updating approved policies before issuing tokens under the new algorithm. Never solve it by opening the allowlist to every algorithm the library supports.

### 8.3. Key Compromise Is a Different Process

When a private key is compromised, do not wait for old tokens to expire like in a routine rotation. Harbor needs a mechanism to invalidate the affected key ID or issuer, push emergency configuration, and invalidate relevant snapshots.

Removing a key from JWKS does not guarantee all nodes immediately stop trusting it: already fetched snapshots may remain valid. The design doc must state emergency invalidation latency and how to verify every node applied it.

If token validation results are cached, that cache must also be invalidated by event or policy version; never only clear the JWKS cache while keeping principals authenticated by the compromised key.

## 9. Revocation and Account Status

### 9.1. Contract for Locally Verified JWTs

A signature does not carry the latest account state. In a flow performing only local JWT checks, an unexpired token can continue to be accepted after an account lock unless extra status checks exist.

Harbor publishes two tiers:

- Normal read routes: accept token claims up to policy time limits; do not promise immediate revocation.
- Privileged routes: after JWT verification, require checking authoritative account and token state before every request; never use cached allow results.

In the normal tier, revocation latency relying only on expiration approximates remaining lifetime plus leeway. In the privileged tier, status-service errors block requests. These tiers must be actively chosen and documented in the operational contract.

If using a `jti`-based revocation list, state keys must include issuer. Having a `jti` claim in a token does not automatically create a revocation list nor make a bearer token single-use.

Account lock, password change, MFA removal, and refresh token revocation are distinct events. The design must specify which events render current access tokens unacceptable and which component enforces that.

### 9.2. Opaque Token Variant

With introspection, the resource server asks the authorization server about token state. The `active` response field is a boolean; `active=false` must never produce a principal. The resource server must be authenticated and authorized to call this endpoint. [RFC 7662, Section 2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2).

If learners choose the opaque token variant, they must additionally define audience, tenant, subject, and permissions from introspection data per the issuer contract. `active=true` does not by itself prove the token fits every route and every resource.

Harbor does not treat HTTP 200 as sufficient if the body is invalid. The string `"true"`, missing required fields, or timeouts differ from a valid response with `active=true`.

Caching allow responses increases how long stale decisions remain usable. With a 30-second cache variant, instant revocation must not be promised. Cache duration must also never exceed known token expiration; if responses lack expiration, an explicit local policy is required.

Never write raw tokens into metric names or publicly readable cache keys. Harbor can use keyed digests for internal identifiers while namespacing by issuer, endpoint, and policy version.

## 10. Principal Construction and Authorization Checking

The following pseudocode describes responsibility separation; it does not replace a JOSE library API:

```text
handle(request):
    endpointPolicy = serverPolicyFor(request.route)
    credential = readSingleBearerCredential(request)
    enforceInputLimits(credential, endpointPolicy)

    issuerPolicy = selectPreRegisteredIssuer(credential, endpointPolicy)
    verifiedClaims = joseVerifier.verifyAndValidate(
        credential,
        issuerPolicy,
        endpointPolicy,
        clock
    )

    enforceHarborClaimContract(verifiedClaims, request, endpointPolicy)

    if endpointPolicy.requiresOnlineState:
        requireAuthoritativeStateAllows(verifiedClaims)

    principal = immutablePrincipalFromVerifiedClaims(verifiedClaims)
    authorizeExactAction(principal, request.target, request.operation)
    return executeBusinessOperation(principal, request)
```

`verifyAndValidate` in the model must execute all described checks, not merely return payload from a decode call. During implementation, learners must specify which checks the library handles and which checks the application adapter owns.

The principal retains only needed data: issuer, subject, client, principal kind, tenant, scope, and necessary timing metadata. Never pass raw tokens through every layer or store them on objects frequently serialized to logs.

In environments with a gateway, the backend does not trust headers like `X-User-Id` sent from the Internet. If choosing gateway validation over backend validation, there must be an authenticated internal channel, stripping of forged headers, blocking of bypass paths, and a contract for forwarded identity. In the sample lesson, Orders API executes the pipeline directly.

## 11. Error Responses and Observability

Bearer token errors need to distinguish malformed requests, invalid credentials, and missing scopes. RFC 6750 defines `invalid_request`, `invalid_token`, `insufficient_scope`, and the `WWW-Authenticate` header. [RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1).

| Scenario | Behavior in Harbor Contract |
|---|---|
| Missing credential | 401 with bearer challenge; do not add unnecessary error codes |
| Credential supplied multiple ways or malformed request | 400, handle as request error |
| Expired token, bad signature, wrong issuer or audience | 401 with `invalid_token` |
| Valid principal but missing scope | 403 with `insufficient_scope` |
| Unauthorized to access target object | 403 or 404 per anti-resource-disclosure policy |
| Cannot verify because mandatory dependency failed | 503 per operational contract; do not execute business logic |

Example response when a token is invalid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Public responses need not reveal whether a key ID exists, internal tenant names, or stack trace details. Detailed causes can stay in filtered internal logs.

Harbor logs request ID, route, policy version, reason category, validation duration, and dependency status. Only log identity after appropriate verification results and when an investigation need is established.

Metrics have a finite label cardinality, such as `signature_invalid`, `issuer_unknown`, `audience_mismatch`, `expired`, `key_unavailable`. Never use raw `sub`, `jti`, caller-supplied `kid`, or tokens as labels, as that both leaks data and creates unbounded cardinality.

## 12. Capstone Acceptance Suite

### 12.1. Preparing Fixtures

Create test-only issuers and key pairs. Prepare at least one valid Orders API token as a control. Claim test cases must be validly signed by a trusted test key; otherwise they only prove signature verification blocked the request.

For example, to test wrong audience, mint a validly signed token with Billing API's audience. Merely editing the payload of an old token could fail entirely due to an invalid signature.

### 12.2. Test Matrix

| ID | Data or Scenario | What Must Be Proven |
|---|---|---|
| V01 | Valid token with sufficient permissions for order | Request reaches business logic exactly once |
| V02 | Modify payload without re-signing | Principal is not created |
| V03 | Token signed with attacker key whose claims look valid | Keys outside registry are not trusted |
| V04 | Header picks out-of-allowlist algorithm or unsigned | Rejected |
| V05 | ID token signed by trusted issuer | Cannot be used as an access token |
| V06 | Valid token of Billing API | Fails audience check |
| V07 | Audience is an array containing Orders API | Handled per array contract and resource policy |
| V08 | Audience contains only a string sharing prefix with Orders API | Does not pass exact matching |
| V09 | Issuer differs in case, path, or trailing slash from config | Never auto-normalized to establish trust |
| V10 | Missing mandatory claim or wrong type | Blocked before business logic |
| V11 | `exp` is a string or timestamp outside supported range | No type coercion or integer overflow |
| V12 | `now=exp+59` then `now=exp+60` | First passes expiration condition; second is blocked |
| V13 | `nbf=now+61` | Blocked per chosen leeway |
| V14 | `iat` in future beyond leeway or lifetime over 600 seconds | Blocked per Harbor policy |
| V15 | Tenant A token calls tenant B route | Neither reads nor writes tenant B data |
| V16 | Workload calls user-only route | Denied by principal kind |
| V17 | `orders:read-all` instead of `orders:read` | Does not satisfy exact scope condition |
| V18 | Sufficient scope but no permission on order | Authorization blocks object access |
| V19 | Two issuers share the same `kid` | Never cross-select keys |
| V20 | New key published and token uses new `kid` | Controlled refresh then successful verification |
| V21 | Many requests with random `kid` values | JWKS calls and cache size are bounded |
| V22 | JWKS fails while snapshot remains valid with matching key | Signature verified via snapshot per policy |
| V23 | Snapshot expired and JWKS keeps failing | Does not enter business logic |
| V24 | Key emergency-invalidated | All nodes block within published propagation bound |
| V25 | Account locked while JWT remains unexpired | Behavior matches each route's revocation tier |
| V26 | Privileged route cannot reach status service | Does not use stale allow result to execute |
| V27 | Introspection returns `active=false` or wrong type | No principal created in opaque variant |
| V28 | Call backend directly with forged identity headers | Does not cross trust boundary |
| V29 | Oversized token, duplicate JSON field, or unsupported extension | Blocked with bounded processing resources |
| V30 | Failed request logged | No raw token, Authorization, or secret present |

V12 speaks only to the timing condition; for the whole request to be accepted, all other conditions must still pass. Cache and rotation cases must be run across multiple instances or an equivalent model, not merely testing an in-memory variable in a single process.

For the `kid` load test, record incoming request count, JWKS call count, concurrent refresh tasks, and cache entry count. Observing HTTP 401 alone does not prove the server resists resource exhaustion.

For revocation events, record when state changed and when each node first denied. If the system allows a latency bound, measure that latency rather than checking only after waiting a long time.

## 13. Deliverables

Learners need to hand over:

1. Token contracts per endpoint: token type, issuer, audience, claims, and timing policy.
2. Trust registry and processes for adding or disabling issuers.
3. Pipeline specifying boundaries between unverified data, principal, and authorization.
4. Key, cache, routine rotation, and key-compromise handling design.
5. Revocation contract, dependency-failure behavior, and latency bounds.
6. Acceptance matrix with valid fixtures, negative data, and multi-node evidence.
7. Response, log, and metric rules sufficient for investigation without exposing credentials.

A passing design must justify an accept decision using concrete policies. "JWT has a valid signature" is only one piece of evidence; the final decision still depends on token purpose, timing, state, tenant, and permissions on the requested resource.
