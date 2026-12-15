# Testing Tokens Before and After Revoke

**Revocation testing does not end with a successful call to `/revoke`.** The security objective to prove is: **a token validly issued and usable before revocation must be rejected once policy-defined revocation takes effect**, while the system **must not accidentally reject unrelated tokens**. Between the revocation action and actual API behavior lie multiple layers: token/grant state at the authorization server (AS), introspection, caches, synchronization lag, how resource servers (RSs) verify JWT or opaque tokens, and each endpoint's authorization rules.

For example, `orders-api` allows client `storefront-web` to read orders using opaque access token `A1` carrying scope `orders:read`. When the user disconnects the app:

```text
Before revoke
  AS token/grant status = ACTIVE
  Introspection(A1)     = {"active": true, ...}
  GET /orders with A1   = 200 (when resource permissions also allow)

Call revoke
  POST /revoke(A1)      = 200, request processed per RFC 7009
  AS status             = REVOKED (per defined revoke scope)

After revoke and published propagation bound
  Introspection(A1)     = {"active": false}
  GET /orders with A1   = 401 invalid_token (or contract denial)
  Other unrelated tokens continue working per their own permissions
```

**Distinction needed:** `POST /revoke` can return HTTP 200 even for a **non-existent** token; that response does not prove the token was active beforehand. And an **offline-verified** JWT access token can keep passing signature and `exp` checks post-revocation if the RS lacks fresh state checks. Therefore, test suites must evaluate **real observation points** rather than asserting a single HTTP status code.

This lesson belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. The module covers trust models and lifecycles of JWT/opaque tokens, access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issuance, claim/scope/audience validation, storage, revocation, and preventing token theft or replay. The direct focus here is **reproducibly testing tokens before and after revocation**, separating protocol errors, cache/consistency bugs, and authorization failures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Design tests covering **pre-revoke baseline**, **confirmed revocation**, **introspection status**, and **post-revoke API behavior**.
2. Build **test oracles** for HTTP `200`, `401`, `403`, introspection `active=true/false`, and AS errors.
3. Apply **RFC 7009** (revocation), **RFC 7662** (introspection), and **RFC 6750** (Bearer token usage) without treating `200` as final proof.
4. Classify **access/refresh/ID** tokens, **JWT/opaque** formats, **bearer/sender-constrained** bindings, and verify exact endpoints.
5. Specify **revocation scope**: single access token, refresh token, token family, authorization grant, user/session, client, or tenant.
6. Write **positive and negative** tests: revoked tokens fail while valid unrelated tokens keep working.
7. Verify **issuer, audience, scope, token type, lifetime, subject/tenant, and resource-level authorization**, never confusing `403` insufficient permissions with revocation.
8. Measure **revocation propagation delay**, simulating stale `active=true` caches, replica lag, outages, and revoke/refresh/API races.
9. Use **Java/JUnit/Spring Security** examples, HTTP fixtures, and test doubles for layered testing.
10. Run revocation tests in CI/operations with synthetic data, zero leaked tokens/secrets, and failure runbooks.

## 2. Four Observation Points of a Reliable Revocation Test

A solid integration test checks more than one point:

| Observation Point | Action | Question Answered |
| --- | --- | --- |
| **A. Pre-revoke** | Call RS with valid, authorized token; introspect if supported | Did the token actually work before testing? |
| **B. Revoke request** | Authorized client calls revocation endpoint or user/admin withdraws grant | Did AS process the request per policy? |
| **C. AS state** | Introspect post-revoke or read authorized test-only state | Does AS consider the token/grant active or inactive? |
| **D. RS enforcement** | Call API with the **same token bytes** post-revoke, waiting up to defined bound if needed | Does RS reject the old token? |

Add **E. Isolation check**: an unrelated token outside the revocation scope still accesses its rightful resources. If a test only proves an API returns 401 after revocation, the API might have gone down, suffered an outage, or changed policies rejecting **all tokens**. Isolation testing separates **targeted revocation** from **system-wide failure**.

### 2.1. Bad Test Example: Checking Only the Revocation Endpoint

```java
// WRONG: status 200 does not prove RS rejected the token.
assertEquals(200, revokeEndpoint.revoke(accessToken).status());
```

RFC 7009 intentionally limits token-existence disclosure and returns 200 even for invalid tokens. That test verifies only **HTTP transport/response**, not what AS/RS actually enforce.

### 2.2. Minimum Meaningful Test Structure

```text
issueTokenForTest()         -> access_token A
requestRs(A)               -> 200 (baseline)
introspect(A).active       -> true (if supported by profile)
revoke(A)                  -> success per RFC 7009
waitUntilIntrospect(A)     -> active=false by deadline
waitUntilRsRequest(A)      -> deny by deadline
requestRs(unrelatedToken)  -> 200 (isolation check)
```

`waitUntil...` **never means arbitrary `sleep` calls**. Use deadlines, timeouts, backoff, low polling rates, and timestamp collection to capture when the new state actually appears. Where systems do not promise near-instant revocation, test against the **security contract** rather than inventing an arbitrary SLA.

## 3. Preparing Test Oracles: What Counts as "Pass"?

Before testing can decide PASS/FAIL, establish:

- **Token type:** access token or refresh token? JWT or opaque? Bearer or sender-constrained?
- **Issuer:** which AS issued it? `test` or `production` environment?
- **Recipient:** which RS (`aud`) accepts the token? Single or multiple audiences?
- **Permissions:** exact scope and resource; which 200/403 baseline matches policy?
- **Revocation scope:** single token, whole refresh family, entire grant, consent, user session, or client registration?
- **Time boundary:** when is revocation considered committed? What is the max lag before RS must deny?
- **Cache/replication model:** per-request introspection, positive cache TTL, offline JWT denylist, event propagation?
- **Failure contract:** does AS timeout yield 503/401 or a security-approved fallback? **Never auto-allow** when evidence is missing.
- **Unrelated controls:** which tokens must retain their permissions when another token is revoked?

### 3.1. Illustrative Oracle Table

| Situation | Introspection | RS Read with Valid Audience/Scope | Meaning |
| --- | --- | --- | --- |
| Access token active | `active=true` | `200` if resource policy allows | Successful baseline |
| Access token revoked, state propagated | `active=false` | `401`/token denial per RS contract | Expected revocation |
| Access token expired | `active=false` or time-check denial | `401` | **Does not prove revocation** |
| Token valid yet missing scope | Possibly `active=true` | `403` | Authorization denial, not invalid token |
| Token valid yet wrong audience | Possibly `active=true` at AS | `401`/token denial | Does not prove token revoked |
| Token active yet wrong tenant/resource | `active=true` | `403` | Resource policy denial |
| Introspection endpoint returns 401 | No authenticated introspection result | **Deny**, possibly 503 per contract | RS credential/config bug |
| AS unresponsive | No trusted active data | **Deny/fail closed** or evaluated fallback | Outage, not revocation confirmation |
| Offline JWT unexpired yet grant revoked | AS may return inactive | RS **may still return 200** without revoke checks | Exposes architecture gap |

**Bottom line:** `401` post-revocation is necessary, yet **insufficient alone**. Always verify baseline and cause. Likewise, `active=false` does not prove user revocation: the token might be wrong, expired, non-existent, or hidden from the caller.

## 4. Test Path Across AS and RS

```mermaid
sequenceDiagram
    participant T as Test runner
    participant AS as Authorization Server
    participant S as Token / Grant Store
    participant RS as Resource Server
    T->>AS: Test-only grant/token issuance
    AS->>S: Persist ACTIVE token/grant
    AS-->>T: Opaque access token A (never log)
    T->>RS: GET /orders + Bearer A
    RS->>AS: POST /introspect(A) [when RS uses introspection]
    AS-->>RS: active=true, aud/scope/exp
    RS-->>T: 200 (baseline)
    T->>AS: POST /revoke(A) + authenticated client
    AS->>S: Mark REVOKED / grant invalidated
    S-->>AS: Commit
    AS-->>T: 200 (without disclosing token existence)
    T->>AS: POST /introspect(A)
    AS-->>T: active=false (per token state/permissions)
    T->>RS: GET /orders + same Bearer A
    RS->>AS: POST /introspect(A) or check cache/revocation state
    AS-->>RS: active=false
    RS-->>T: 401 / deny
```

In real tests, **the test runner is not always permitted to introspect**; many systems restrict introspection to RSs. Options:

1. Use an AS-authorized **test-only protected resource/introspection client** inside an isolated environment; or
2. Observe through the RS and a **test control plane** permitted to inspect grant/token state without retrieving raw secrets.

**Never open a public introspection endpoint just to make tests easier**, and never use production client credentials to inspect live metadata.

## 5. RFC 7009 Contract: Revoke Requests and Idempotency

An authorized client sends the revocation request over TLS:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.test
Authorization: Basic BASE64_CLIENT_AUTH_TEST_ONLY
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN_TEST_ONLY&token_type_hint=access_token
```

These strings are **placeholders**, not real credentials. The form body must use `application/x-www-form-urlencoded`; `token` is required and `token_type_hint` is an optional **hint**. Clients authenticate when required by profile, and the AS checks permissions/affiliation against the token.

### 5.1. Do Not Infer From HTTP 200 That Revocation Hit a Real Token

RFC 7009 allows returning **HTTP 200 for non-existent/invalid tokens** to prevent creating a token existence oracle. Tests must separate:

```text
POST /revoke(token_known_active)    -> 200
POST /revoke(token_already_revoked) -> 200
POST /revoke(token_unknown)         -> 200

Three HTTP responses may look identical.
Only separate state + RS enforcement tests prove the first case.
```

If the AS needs time to process or errors out (e.g., 503), tests must match the AS and RFC contract; **never treat server errors as success**.

### 5.2. Why Test Calling Revoke a Second Time?

**Idempotent behavior** is vital: repeating revocation on the same token must never revive the token, grant new permissions, or reveal existence differences.

```text
revoke(A) -> 200
revoke(A) -> 200
introspect(A) -> active=false
RS(A) -> deny
```

If an authorized client sends a token it doesn't own, the AS may mask existence or return a permission error per policy/profile. Tests must separate **authenticated callers** from **unauthenticated callers**; never expect an AS to return 200 for missing/wrong client authentication.

### 5.3. Know the Revocation Scope in Advance

Per RFC 7009 and provider policies:

- Revoking a **refresh token** may cascade to access tokens of the same authorization grant; RFC 7009 recommends an AS supporting access-token revocation handle same-grant access tokens accordingly.
- Revoking an **access token** may affect refresh tokens/grants depending on policy.
- Revoking a **grant/session/client/tenant** is broader than a single token.
- Expired or unknown tokens yield the same 200 response with zero new active-state transitions.

**Never hardcode an assertion that "revoking access A always kills refresh R" unless the AS explicitly commits to it.** Align expectations with documented provider scope.

## 6. RFC 7662 Contract: Before and After Revoke

Resource servers can use RFC 7662 introspection to ask the AS about token status:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Authorization: Basic BASE64_RS_INTROSPECTION_AUTH_TEST_ONLY
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=ACCESS_TOKEN_TEST_ONLY&token_type_hint=access_token
```

### 6.1. Before Revoke

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "test-user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iss": "https://id.example.test",
  "exp": 1800000600,
  "iat": 1800000000
}
```

This response is a **fixture**; timestamps are illustrative only and should not be treated as valid on arbitrary future dates. Under RFC 7662, fields besides `active` are **optional**; RS reliance on `aud`/`iss`/scope must be backed by a trusted AS–RS contract.

### 6.2. After Revoke

```json
{
  "active": false
}
```

The AS returns `active=false` when a token is inactive or cannot be disclosed to the caller. **Never return subject, scope, revocation reason, or existence metadata without supporting policy/standard**, as that leaks sensitive details.

### 6.3. Key Test Assertions

- `active` must be a **Boolean**; reject `"true"` (string) or checking only HTTP `200`.
- If `active` is missing or JSON is malformed, RS **fails closed**.
- If introspection returns HTTP `401/403` due to bad RS credentials, that is a **caller authentication error**, not standard inactive reporting.
- If AS returns `active=true` with wrong `aud`, missing scope, or unsupported token type, RS **still rejects**.
- For revoked tokens, tests **must not expect a `reason` field** (e.g., `revocation_reason`) in public responses; reasons belong in internal audits.

### 6.4. Oracles Must Not Confuse 401 with 403

RSs using Bearer authentication (RFC 6750) typically separate:

| RS Response | Example | Test Expectation |
| --- | --- | --- |
| **`401 Unauthorized` / `invalid_token`** | Missing, expired, revoked, invalid issuer/audience/type | Token invalid for API authentication |
| **`403 Forbidden` / `insufficient_scope`** | Token active yet lacks `orders:write` | Authorization denied; does not prove revocation |
| **`403` per resource policy** | Active token, tenant A user reads tenant B order | Resource denial, not revocation |
| **Protective `503`/5xx** | AS introspection outage; RS cannot verify active | **Never allow**; failure classification per contract |

Frameworks need not map network errors identically, yet **no error path may accidentally escalate to allow**.

## 7. Pre-Revoke: The Baseline Must Be Genuinely Valid

A test easily produces a **"false PASS"** if the token never worked to begin with—for instance, getting 401 post-revoke when the token was already expired beforehand.

### 7.1. Setting Up Valid Test Tokens

- Test AS configured with exact issuer and client registration.
- Client/subject issued an access token with `aud=orders-api` and `scope=orders:read`.
- `exp` set far enough out to cover both pre- and post-checks inside the test window; never use 1-second tokens on slow runners.
- RS `GET /v1/orders/fixture-42` points to a resource **owned by the test user/tenant** and allowed by policy.
- Tokens live solely in fixture memory, never printed to stdout, `curl -v`, or CI logs.
- Clocks and fixtures never use hardcoded expired timestamps.

### 7.2. Pre-Revoke Assertions

```text
Before:
  grant.status == ACTIVE
  token.exp > test_now + safety_margin
  introspection.active == true  (if supported by contract)
  introspection.aud includes orders-api
  introspection.scope includes orders:read
  GET fixture using token == 200
  response data belongs to intended test tenant
```

**If the baseline fails, stop with `SETUP_FAILED`** instead of continuing to revoke, seeing 401, and calling it a pass. Log the exact setup failure: missing scope, wrong `aud`, broken endpoint, or expired token.

### 7.3. Never Use a Public Endpoint 200 as a Baseline

If `GET /health` is public, requests with or without tokens return 200. Testing on it **proves nothing about token verification**. Pick an endpoint enforcing authentication and testable authorization, plus verify a **tokenless request** returns 401.

### 7.4. Never Use Expired Static Test Credentials

Static JWT/opaque strings printed in docs only illustrate syntax. Real test suites must **mint fresh tokens inside isolated test environments** using fixture-managed dummy identities/secrets.

## 8. Post-Revoke: Criteria for "Token No Longer Usable"

Verification steps:

1. **Revoke exact token/grant:** send the exact token used at baseline from an authorized authenticated caller.
2. **Record milestone:** capture when the AS committed revocation if the harness has trusted visibility—not just when the client got HTTP 200.
3. **Observe AS:** introspection flips to `active=false` per latency/security contract.
4. **Observe RS:** send the same token to the **same endpoint and resource** as baseline; RS rejects.
5. **Verify unrelated token:** token `B` outside revocation scope continues working within its own permissions.
6. **Verify issuance blocked:** when revoking a grant/refresh family, refresh tokens can no longer mint new access tokens under that grant.
7. **Verify audits:** revocation events and safe denial reasons exist with zero raw tokens printed.

### 8.1. Test the State Transition, Not Just the Final State

```text
Token A:
    known-active BEFORE
    revoke(A) accepted
    inactive AFTER

Token B:
    known-active BEFORE
    outside revocation scope
    active AFTER
```

A script that merely sends junk tokens to introspection and sees `false` **does not test revocation**; it tests unknown-token lookups.

### 8.2. Test That Revocation Cannot Revert

Call revoke twice, restart RSs, clear caches, even fail over AS regions, and verify token `A` **never turns active again**. For terminally revoked grants, an old replica must never resurrect it after sync/restart against policy.

### 8.3. "Immediate" Expectations Must Be Quantifiable

Example:

```text
Security objective:
  token A must stop authorizing new API requests
  within 10 seconds after authoritative revoke commit,
  across all production RS regions.
```

**10 seconds is purely illustrative**, not a mandatory RFC bound. Measure against your **chosen system SLA**, accounting for clock/network/load tolerances in test design.

## 9. Self-Verifying JWTs vs. Opaque Introspection: Different Test Expectations

| RS Model | Pre-Revoke | Post-Revoke | What Tests Must Prove |
| --- | --- | --- | --- |
| Opaque + per-request introspection | AS `active=true`, RS allow | AS `active=false`, RS deny | RS actually uses latest state |
| Opaque + positive cache | RS allows from response or cache | May allow until TTL/invalidation | Stale window stays within security objective |
| Offline-only JWT | Signature/`exp`/`aud`/scope valid | **May still allow** after AS revoke | Exposes gap between revoke and RS enforcement |
| JWT + AS introspection | Valid JWT, AS active | AS inactive, RS denies per cache/lag | Introspection honors JWT revocation state |
| JWT + local denylist/grant version | Valid JWT, grant active | `jti`/grant denied at RS | Distribution/versioning/staleness accurate |
| Sender-constrained token | Valid token + proof/cert allowed | Revoke must deny even with valid proof | Revocation is independent of proof-of-possession |

### 9.1. Revoking a JWT Does Not Break Its Signature

Suppose a JWT access token has 15 minutes until `exp`. AS receives revoke at 11:02. At 11:03, offline RS validation still sees a valid signature. Without a denylist, grant-status lookup, introspection, or tight expiry:

```text
JWT cryptographic checks: PASS
Authorization grant now REVOKED: UNKNOWN TO RS
RS result: may still allow
```

**Do not write tests demanding an offline RS reject immediately if the design never promised that.** Yet if business requires revocation within 10 seconds, an allow outcome must fail as a **design/implementation gap** rather than passing because "the JWT signature is valid."

### 9.2. When Do Short-Lived Tokens Substitute for State Checks?

Short TTLs shrink the replay window without guaranteeing instant revocation. A 5-minute JWT revoked at minute 1 can still work for nearly 4 minutes. **Revocation SLAs must align with TTLs and caches** or else add stateful enforcement.

### 9.3. Never Mistake Refresh Tokens for Access Tokens

Refresh tokens belong at the **token endpoint** to request new access tokens and must never be accepted at RSs as access tokens. Tests should deliberately present a refresh token to the API and expect denial, even if an internal introspection API considers the refresh token active.

### 9.4. OIDC ID Tokens and Logout

OIDC ID tokens verify authentication results at the RP and are never API bearer access tokens. RP/OP logout does not automatically revoke all issued access JWTs. When testing "logout removes access," **explicitly clarify** whether the system revokes grants/refreshes/access tokens or only clears session cookies.

## 10. Revocation Scope: One Token or the Whole Family/Grant?

One authorization grant can spawn multiple access/refresh tokens:

```text
Grant G (subject=user-42, client=storefront-web)
  |
  +-- Refresh R1 (rotated, no longer usable)
  +-- Refresh R2 (current)
  +-- Access  A1 (orders-api, orders:read)
  +-- Access  A2 (profile-api, profile:read)

Unrelated Grant H (same user, different client)
  |
  +-- Access  B1 (orders-api, orders:read)
```

### 10.1. Testing Each Scope Explicitly

| Revoke Action | What to Verify | What Must Not Be Guessed |
| --- | --- | --- |
| Revoke `A1` alone | `A1` denied; R2/A2 per policy | Never assume whole grant revoked |
| Revoke `R2` | Refreshing R2 issues nothing; access tokens per cascade policy | Never assume A1/A2 behave identically across all ASs |
| Revoke **grant G** | All G-based issuance blocked; G tokens denied per contract | Never affect out-of-scope grant H |
| Revoke **refresh family** on reuse | Family members and related access tokens per policy | Never assume all user families revoked |
| Disable client | New token requests blocked; existing tokens per policy | Disabling never erases signatures of already-issued JWTs |
| User "logout" | RP/OP sessions and token/grant actions per design | Never equate automatically with all-device revocation |
| Password reset/account lock | Affected tokens/sessions per security policy | Never assume all token types die instantly |

### 10.2. Isolation Protects More Than Availability

If revoking `G` accidentally revokes `H`, other legitimate users/apps lose service. An overly broad token family triggers mass logouts. **Testing unaffected grants** verifies correctness, least privilege, and containment—not merely UX.

### 10.3. Never "Resurrect" Old Refresh Tokens

Once a refresh token rotates or revokes, it must never turn active again even if the grant is reauthorized. Fresh authorizations should start fresh token families. Test:

```text
R1 rotated -> R2
R1 reused  -> detected according to AS policy
R1 remains unusable
R2/family status follows documented reuse response
```

Under network retries/races, the AS needs clear rules avoiding both false positives and replays rather than trusting a client-side boolean.

## 11. Negative Baseline Tests to Run Before Measuring Revocation

To distinguish revocation from format/policy failures, include control cases:

| Case | Token State | Expected Outcome |
| --- | --- | --- |
| No Bearer sent | Missing token | 401 |
| Forged token string | Never issued by AS | 401 |
| Expired token | `exp` in past | 401 |
| Valid signature, wrong issuer | Not from trusted AS | 401 |
| Right issuer, wrong audience | Meant for another RS | 401 or token denial |
| Active token, missing scope | Insufficient endpoint rights | 403 |
| Active token, wrong tenant/ownership | Resource policy denial | 403 |
| ID token sent to API | Wrong token purpose | 401/deny |
| Refresh token sent to API | Wrong token type | 401/deny |
| Malformed signature/JWT | Cannot verify | 401 |
| DPoP/mTLS-bound token missing sender proof | Bad/missing proof | 401/deny per profile |

If these negative tests fail pre-revocation, the RS already suffers **validation/authorization bugs** independent of revocation that must be fixed before trusting revocation results.

## 12. Designing the Test Environment and Fixtures

Never run destructive revocation tests against production tokens/users. Build an **isolated environment with dedicated issuers/keys/test clients** permitting controlled issuance and revocation of test tokens.

### 12.1. Minimum Components

```text
Test runner (JUnit/CI)
  |
  +-- AS test issuer: https://id.test.example
  |     /oauth2/token
  |     /oauth2/revoke
  |     /oauth2/introspect
  |     test-only provisioning / grant fixture
  |
  +-- RS test audience: orders-api
  |     GET /v1/orders/fixture-42   (requires orders:read)
  |     POST /v1/orders/fixture-42  (requires orders:write)
  |
  +-- Test database/clock/secret manager
  +-- Controlled cache, replica/region simulator when needed
```

`/oauth2/token`, `/oauth2/revoke`, and `/oauth2/introspect` paths vary by AS. `test-only provisioning` is a test-environment abstraction, **not a standard OAuth endpoint**, and **must never be exposed publicly in production**.

### 12.2. Recommended Fixture Set

| Fixture | Characteristics | Purpose |
| --- | --- | --- |
| `A1` | Active opaque access token, `aud=orders-api`, `orders:read` | Direct pre/post revocation test |
| `A2` | Active access token, same or different grant per testcase | Cascade revocation check |
| `B1` | Active token from **unrelated grant/client** | Ensures no over-revocation |
| `R1` | Active refresh token | Refresh token revocation test |
| `R2` | Refresh token rotated from R1 | Family/reuse policy test |
| `J1` | JWT access token with `jti`, future expiry | Offline vs. revocation-aware RS test |
| `E1` | Already-`exp` token | Ensures expiry isn't confused with revocation |
| `W1` | Valid issuer, wrong audience | Token validation check |
| `S1` | Sender-constrained token | Tests proof and revocation independence |

**Each fixture must be freshly/randomly issued by the test AS**, never using literal `A1` as a bearer credential. Internal reference labels are fine as long as CI reports never print raw tokens.

### 12.3. Separating Test Metadata from Token Material

```java
// Test data modeling records, not OAuth library APIs.
record TestToken(
    String privateTokenValue,
    String safeFixtureLabel,
    String expectedAudience,
    String expectedScope,
    String grantReference
) {}

record TestCaseContext(
    String issuer,
    String resourceServer,
    String scope,
    String revocationScope,
    java.time.Duration maxPropagation
) {}
```

`privateTokenValue` would get printed by Java record's auto-generated `toString()` if the object is ever logged! **This snippet highlights that risk**, as Java records include all fields in `toString()`. In real tests, wrap secrets in a redacted wrapper, keep token-bearing objects out of logs, or completely separate token bytes from reporting metadata.

### 12.4. Clocks and Lifetimes

To keep expiry and revocation tests separate:

- Tokens for revocation baselines need lifetimes long enough not to expire mid-test.
- Expiry tests use a proper **fake clock/test issuer**, never tampering with `exp` inside a signed JWT.
- Measure elapsed time with a **monotonic clock** such as `System.nanoTime()`, never wall clocks vulnerable to NTP jumps.
- Multi-machine audit correlation uses synced server timestamps with documented skew tolerances and trace/request IDs, rather than subtracting uncalibrated host timestamps.

## 13. Standard E2E Test Scenario: Issue → Use → Revoke → Reuse

Preferred flow for opaque access tokens or access tokens backed by revocation-aware introspection:

### 13.1. Arrange: Issue and Confirm Baseline

1. Create test user/client registration per policy.
2. Issue `A1` with `aud=orders-api`, scope `orders:read`, distant expiry.
3. Call `GET /v1/orders/fixture-42` **with no token** → 401.
4. Call the same endpoint with `A1` → 200; verify data belongs to the right test tenant.
5. Introspect `A1` via an authorized test RS/introspector → `active=true`.
6. If testing `A2`/`B1`, verify both are active and authorized pre-revocation.

### 13.2. Act: Revoke Accurately

7. Call `POST /revoke` from an authorized client using the **exact raw bytes of `A1`** from baseline.
8. Check status code per RFC 7009; if 200, do not conclude RSs already reject.
9. If the test harness observes AS commit time, record `revokeCommittedAt` **using safe metadata**.

### 13.3. Assert: Both AS and RS Transition

10. Poll introspection for `A1` with bounded wait until `active=false`.
11. Poll `GET /v1/orders/fixture-42` with `A1` until rejected as invalid token.
12. Verify `A1` cannot access other resources; **never treat 403 insufficient scope as revocation proof** when 401 is expected.
13. Re-call API with `B1` (unrelated grant) → still 200.
14. Revoke `A1` a second time → idempotent; introspection stays false and RS denies.
15. Verify logs/audits contain zero raw `A1`, refresh tokens, or client secrets.

### 13.4. Test Statuses Beyond Binary PASS/FAIL

```text
SETUP_FAILED:
  Baseline token was never valid, or test endpoint public.

REVOKE_CALL_FAILED:
  Revocation request was not accepted under expected contract.

AS_STATE_FAILED:
  Token remains introspectable as active past AS deadline.

RS_ENFORCEMENT_FAILED:
  AS inactive, but RS still accepts token beyond propagation SLA.

ISOLATION_FAILED:
  Unrelated grant/token unexpectedly lost authorization.

PASS:
  Before valid; revoke accepted; AS inactive;
  RS denied within SLA; unrelated controls unaffected.
```

These labels are **suggested test reporting statuses**, not OAuth error codes. They pinpoint exactly which layer broke instead of a bare "expected 401, got 200."

## 14. Sample HTTP Calls: Testing the Same Token Before and After Revoke

These samples illustrate calls inside an **isolated test environment**. Never copy production credentials into terminals/CI. Avoid `curl -v`, shell history secret leaks, process lists, and APM HTTP dumps; keep tokens in test-framework process memory rather than command-line arguments.

### 14.1. API Pre-Revoke

```http
GET /v1/orders/fixture-42 HTTP/1.1
Host: orders.test.example
Authorization: Bearer ACCESS_TOKEN_A1_TEST_ONLY
Accept: application/json
```

Expected RS fixture response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"fixture-42","owner":"test-user-42"}
```

### 14.2. Revoke A1

```http
POST /oauth2/revoke HTTP/1.1
Host: id.test.example
Authorization: Basic CLIENT_AUTH_TEST_ONLY
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN_A1_TEST_ONLY&token_type_hint=access_token
```

Typical response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
```

### 14.3. Introspection Post-Revoke

```http
POST /oauth2/introspect HTTP/1.1
Host: id.test.example
Authorization: Basic RS_INTROSPECTION_AUTH_TEST_ONLY
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=ACCESS_TOKEN_A1_TEST_ONLY&token_type_hint=access_token
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

### 14.4. API Post-Revoke

```http
GET /v1/orders/fixture-42 HTTP/1.1
Host: orders.test.example
Authorization: Bearer ACCESS_TOKEN_A1_TEST_ONLY
Accept: application/json
```

RFC 6750 RS response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Do not assume a specific JSON error body or exact `WWW-Authenticate` wording is universal across all APIs/frameworks; **pin test contracts to your RS**.

### 14.5. Keep Raw Tokens Out of Test Output

Emit only sanitized reports:

```json
{
  "test_name": "revoke_opaque_access_token",
  "fixture": "A1",
  "baseline_rs_status": 200,
  "revocation_http_status": 200,
  "after_introspection_active": false,
  "after_rs_status": 401,
  "propagation_within_bound": true,
  "unrelated_token_status": 200
}
```

**Never include `access_token`, `refresh_token`, `Authorization` headers, or raw revocation form bodies inside JSON test reports.**

## 15. Java / JUnit: Test Oracle for the Revocation Flow

Abstract the test harness into domain methods to avoid coupling to one AS. Below is **JUnit 5 test pseudocode**; `OAuthTestHarness` and response records are project/fixture abstractions, **not built-in Spring classes**.

### 15.1. Before-and-After Behavior Test

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class AccessTokenRevocationIT {
    private final OAuthTestHarness harness = OAuthTestHarness.forSandbox();

    @Test
    void revokedAccessTokenBecomesUnusableAtResourceServer() {
        var a1 = harness.issueAccessToken(
            "storefront-web", "test-user-42",
            "orders-api", "orders:read");
        var b1 = harness.issueUnrelatedAccessToken(
            "other-web-client", "test-user-42",
            "orders-api", "orders:read");

        // Pre-revoke baseline must be genuinely valid.
        assertEquals(401, harness.getOrdersWithoutToken().status());
        assertTrue(harness.introspect(a1).active());
        assertEquals(200, harness.getOrders(a1).status());
        assertEquals(200, harness.getOrders(b1).status());

        // Revoke only token A1 per test environment policy.
        assertEquals(200, harness.revokeAccessToken(a1).status());

        harness.awaitIntrospectionInactive(
            a1, java.time.Duration.ofSeconds(10));
        harness.awaitResourceServerDenies(
            a1, java.time.Duration.ofSeconds(10));

        assertFalse(harness.introspect(a1).active());
        assertEquals(401, harness.getOrders(a1).status());

        // Must not break tokens belonging to other grants.
        assertEquals(200, harness.getOrders(b1).status());

        // Re-revoking must not resurrect the token.
        assertEquals(200, harness.revokeAccessToken(a1).status());
        assertEquals(401, harness.getOrders(a1).status());
    }
}
```

Here `Duration.ofSeconds(10)` is an **illustrative test-policy deadline**, not a standard OAuth SLA. If AS revocation of A1 cascades to the whole grant per contract, ensure fixture `b1` genuinely sits outside that scope. `await...` must enforce bounded polling/timeouts and error classification without flooding the AS.

### 15.2. Asserting Only 401 Is Insufficient

The test below is **not** a valid revocation test:

```java
@Test
void falsePositiveTest() {
    var token = "UNKNOWN_TOKEN_STRING";
    harness.revokeAccessToken(token);
    assertEquals(401, harness.getOrders(token).status());
}
```

It passes even though the token was never valid. Therefore **a 200 baseline or pre-revoke validity proof is mandatory**, testing the exact same token/endpoint afterward.

### 15.3. Separating Revocation from Authorization

```java
@Test
void activeButInsufficientScopeIsNotRevocation() {
    var readOnly = harness.issueAccessToken(
        "storefront-web", "test-user-42",
        "orders-api", "orders:read");

    assertTrue(harness.introspect(readOnly).active());
    assertEquals(200, harness.getOrders(readOnly).status());
    assertEquals(403, harness.deleteOrder(readOnly).status());

    // This 403 stems from missing write/delete scope,
    // not proof the token was revoked.
}
```

### 15.4. Testing Unknown Tokens and Idempotency

```java
@Test
void revokingUnknownOrAlreadyRevokedTokenDoesNotLeakExistence() {
    var valid = harness.issueAccessToken(
        "storefront-web", "test-user-42",
        "orders-api", "orders:read");

    assertEquals(200, harness.revokeAccessToken(valid).status());
    assertEquals(200, harness.revokeAccessToken(valid).status());

    var unknown = harness.randomUnknownToken();
    assertEquals(200, harness.revokeUnknownTokenAsAuthorizedClient(
        unknown).status());
    assertFalse(harness.introspect(valid).active());
}
```

This reflects **RFC 7009 expectations for a validly authenticated request**. Never apply this expectation to clients lacking valid authentication/authority to call the endpoint.

### 15.5. Never Reuse Fixed Tokens Across Runs

Parallel or repeated JUnit runs can collide on tokens/subjects/clients causing **shared-state flakes**. Give every test its own grants/fixtures, isolated teardown, unique test accounts/contexts, and never leak yesterday's `A1` across runs.

## 16. Java: Bounded Polling and Measuring Latency

To check revocation propagation, tests must **wait with an explicit bound**. Never call `Thread.sleep(30000)` assuming "30 seconds is plenty," because AS/RS speeds vary and tests learn nothing about when denial actually started.

### 16.1. Generic Polling Helper Using a Monotonic Clock

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

public final class TestPolling {
    private TestPolling() {}

    public static Duration awaitUntil(
        BooleanSupplier condition,
        Duration maxWait,
        Duration interval
    ) throws InterruptedException {
        if (maxWait.isNegative() || maxWait.isZero()
            || interval.isNegative() || interval.isZero()) {
            throw new IllegalArgumentException("Durations must be positive");
        }

        long started = System.nanoTime();
        long deadline = started + maxWait.toNanos();

        while (true) {
            if (condition.getAsBoolean()) {
                return Duration.ofNanos(System.nanoTime() - started);
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new AssertionError("Revocation propagation deadline exceeded");
            }
            long nap = Math.min(remaining, interval.toNanos());
            TimeUnit.NANOSECONDS.sleep(nap);
        }
    }
}
```

This is a simple test helper; larger suites can use **Awaitility** or test schedulers/fake clocks. Handle network-probe exceptions, jitter/backoff against thundering herds, and request caps. Never use this polling helper in production business paths.

### 16.2. Measure Two Distinct Phases

```text
revokeCommit -> AS introspection active=false
revokeCommit -> RS stops accepting token
```

AS state may turn inactive well before RS positive caches expire. Record both intervals instead of reporting just "revoke took 8 seconds."

Illustrative dummy measurements:

| Timestamp | Event |
| --- | --- |
| T0 | AS revoke committed |
| T0 + 0.2 s | AS introspection returns inactive |
| T0 + 6 s | RS X first denies |
| T0 + 9 s | RS Y first denies |

**These are illustrative numbers only, not real measurements.** If the SLA is 5 seconds across **all RSs**, this test FAILS on both X and Y, or at any region accepting past the limit. Never subtract timestamps across unsynchronized hosts to claim precise latency.

### 16.3. Avoid Mis-Measuring via Expired Revoked Tokens

If `exp` passes mid-wait, the API denies due to **expiration**, not revocation. Tests must ensure expiry lies well outside the measurement window or explicitly track token expiration—otherwise mark the result **INCONCLUSIVE**.

## 17. Testing Spring Security Resource Server

A Resource Server using **opaque introspection** maps `active=false` to an invalid token. Controller/Spring layer tests can use `MockMvc` with a mock introspector to verify enforcement, paired with separate real-AS tests for protocol correctness.

### 17.1. Illustrative Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.test.example/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: PLACEHOLDER_FROM_TEST_SECRET_MANAGER
```

URI/secret are **fixtures**. Never hardcode production secrets. Real RS deployments also enforce trusted issuer/audience/profile validation, scopes, tenants, and resource-level policies. **`active=true` alone is insufficient.**

### 17.2. Filter Chain Scope Enforcement

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.opaqueToken(
                Customizer.withDefaults()
            ));

        return http.build();
    }
}
```

This illustrates a **scope filter** only, not full security configuration; stateless REST APIs still need explicit CSRF/session models and audience/token-type checks. Never disable CSRF on a cookie-session system just for token tests.

### 17.3. Mock Introspector Returning Active Then Inactive

**Illustrative test code** for Spring Boot/Spring Framework versions supporting `@MockitoBean`. Older versions register mock beans differently. Endpoint `/v1/orders/fixture-42` must exist in the test fixture and return 200 when permitted by policy.

```java
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ResourceServerRevocationWebTest {
    @Autowired MockMvc mvc;
    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void sameTokenAllowedThenDeniedWhenIntrospectionBecomesInactive()
        throws Exception {
        String testToken = "FAKE_OPAQUE_A1_FOR_MOCK_ONLY";
        var attrs = Map.<String, Object>of(
            "sub", "test-user-42",
            "iss", "https://id.test.example",
            "aud", List.of("orders-api"),
            "scope", "orders:read"
        );
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "test-user-42",
            attrs,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

        when(introspector.introspect(testToken))
            .thenReturn(principal)
            .thenThrow(new BadOpaqueTokenException("inactive token"));

        mvc.perform(get("/v1/orders/fixture-42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + testToken))
            .andExpect(status().isOk());

        mvc.perform(get("/v1/orders/fixture-42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + testToken))
            .andExpect(status().isUnauthorized());
    }
}
```

**Limitation:** this test only verifies **Spring RS rejects when the introspector flips from a valid principal to a token exception**. It **does not test RFC 7009, AS persistence, introspection HTTP calls, or caching/propagation** because the introspector is mocked. Pair it with E2E tests from section 13 to prove real revocation.

### 17.4. Why Test Audience Separately?

In Spring Security, setting `issuer-uri` (JWT) or introspection URI (opaque) **does not guarantee** API audience validation across all versions/profiles. Add validators/resource policies enforcing `aud=orders-api`:

```text
Introspection: active=true, aud=["payments-api"]
RS: orders-api

Expected:
  401/invalid_token or equivalent denial, never 200
```

Never drop audience checks just so mocked principals pass filters easily; production tests require full policy coverage.

### 17.5. Fail-Closed Negative Tests

Test Spring RS when:

- Introspection returns inactive → no authenticated principal created.
- JSON `active` has wrong type/is missing → deny.
- AS returns HTTP 401 due to bad RS introspection secret → **never allow**.
- AS times out/5xx → **never allow**, returning HTTP 503 per service contract if applicable.
- Token active yet lacks scope → 403.
- Wrong sender-constrained proof → deny even if AS says active.

Depending on framework handlers, network errors may yield 5xx rather than 401; what matters most is **zero unauthorized business side effects**.

## 18. Testing Stale `active=true` Caches

Introspection may be cached to cut latency to the AS. Yet an `active=true` cache opens a window where revoked tokens still work.

### 18.1. Testable Timeline

```text
T=00:00  AS issues A1; RS introspects -> active=true
T=00:01  RS caches result for 30 seconds
T=00:05  AS revokes A1; introspection server now active=false
T=00:06  RS cache hit -> may still accept A1
T=00:31  RS cache expires; queries AS -> active=false; deny
```

**Illustrative timeline.** Actual cache TTLs depend on insertion/expiration rules, and propagation depends on policy. Never assume every AS/RS caches for 30 seconds.

### 18.2. Contract-Dependent PASS/FAIL Criteria

- If the system **permits up to 30 seconds of stale allow**, tests must verify that bound is never exceeded, with proper audits/monitoring.
- If the goal is **revocation within 2 seconds**, a 30-second positive cache fails without **event-driven invalidation** or tighter checks.
- If a token expires in 5 seconds, a 30-second cache TTL **must not exceed `exp`**; RS must keep checking expiry despite cached active state.
- Once an RS knows a token is revoked, stale replicas/caches must never **restore active** against design.

### 18.3. Negative Caches Must Not Turn Outages into Grants

Caching `active=false` briefly curbs token scanning yet needs tight TTL bounds. Network failures or AS authentication failures **must never be cached as `active=true`**; if using negative fallbacks, distinguish **"revoked/unknown"** from **"introspection unavailable"** in telemetry.

### 18.4. Shared Caches Across Multiple RSs

A cache shared between `orders-api` and `payments-api` must isolate **issuer, resource audience, and token type/policy context**; never let an active introspection cached for orders authorize payments. Keep raw tokens out of debug keys/metrics; keyed digests/HMACs need threat modeling and secret management.

### 18.5. Event Invalidation Does Not Exempt TTL Testing

An AS may emit revoke events to evict caches. Tests should simulate:

1. Event arrives cleanly, cache clears, next request denies.
2. Event is lost, TTL still forces eventual re-check.
3. Event arrives late or duplicated, token never revives.
4. Grant H's event does not wipe unrelated tokens.
5. Unauthorized invalidators cannot trigger RS allows.

## 19. Testing Multi-Region and Eventual Consistency

AS, token stores, and RSs can span regions. A post-revocation request hitting region A might see inactive, while region B reading a lagging replica sees active.

### 19.1. Region Matrix

| AS Intro Region | RS Region | Pre-Revoke | Post-Revoke Pre-Bound | Post-Security-Bound |
| --- | --- | --- | --- | --- |
| A | A | Active / API allow | Transitions per architecture | Inactive / API deny |
| A | B | Active / API allow | Cache B may lag | Inactive / API deny |
| B | A | Active / API allow | Replica B may lag | Inactive / API deny |
| B | B | Active / API allow | Replica + cache may lag | Inactive / API deny |

Run tests **across every supported routing path**, not solely the runner closest to the primary AS. Under failover, verify revoked markers/versions survive.

### 19.2. Monotonicity Tests

```text
Observed:
  A1 inactive in region-A at T1
  A1 active in region-B at T2 > T1

Question:
  Does security contract allow this temporary inconsistency?
  If not, monotonicity/replica gating has failed.
```

Never flag brief `active=true` windows as bugs if the contract explicitly defines a bounded eventual-consistency SLA. **Past the bound**, however, every RS path must deny. Where strict monotonic denial is required, state/version designs must stop re-activation even inside sync windows.

### 19.3. Failover/Restart Tests

1. Revoke `A1`, confirm inactive on primary.
2. Fail over reads to standby/replica per tested policy.
3. Restart AS/RS/cache nodes in the test environment.
4. Re-introspect `A1` and call RS; must deny per policy.
5. Verify grant versions/denylists are persisted and survive restarts.

**Never run disruptive failover tests in production without change control and isolation.**

## 20. Concurrency: Races Between Revoke, Refresh, and API Requests

Events can overlap. Never assume requests execute strictly in terminal order.

### 20.1. Concurrent Revoke and API Authorization

```text
T1: RS authenticates A1, introspection active=true
T2: AS commits revoke A1
T3: Previously authorized business operation completes
```

You cannot expect revocation at T2 to automatically **roll back** operations authorized earlier. If sensitive business actions must stop right up to commit, design **authorization re-checks at business commit**/transaction locks, separate from entry-time introspection.

### 20.2. Concurrent Revoke and Refresh

```text
Client refresh R1  --------\
                           > AS transaction ordering / lock / CAS
Admin revokes grant G -----/
```

Define explicit **linearization/commit semantics**:

- If grant G revocation commits before refresh evaluates finally, refresh must not issue tokens under the revoked grant.
- If refresh commits first, newly issued access tokens must still fall under **cascade/expiry/deny** rules of the newly revoked grant.
- Never spawn "orphan" tokens post-revocation via non-atomic store updates.

Run repeated tests using controlled barriers/latches asserting over **all tokens issued from the grant**, not just the final request.

### 20.3. Refresh-Token Rotation and Reuse Detection

Suppose:

```text
R1 --refresh--> R2 + A2
Attacker/client retries R1
AS detects reuse according to policy
AS revokes family F
```

Test:

1. R1 is marked rotated and cannot refresh per rotation policy.
2. R2 becomes current on success.
3. Reusing R1 triggers `invalid_grant`/reuse handling without issuing unlawful new tokens.
4. Under family-revoke policies, R2 also stops refreshing.
5. Related family access tokens are rejected by RSs per **published** introspection/local denylist/expiry design.
6. Tokens outside family F remain untouched.

**Note on legitimate retries:** networks can drop refresh responses after AS rotation. ASs may implement retry/idempotency or narrow grace extensions; test both blocking attacker reuse and avoiding excessive false-positive family revocations.

### 20.4. Concurrent Revoke and Code Exchange

An authorization code under grant G is unexchanged when a user/admin pulls consent, and then the client calls `POST /token`. Tests must confirm the AS **does not mint access tokens from the invalidated grant** if required by security contract. The code may look syntactically valid, yet underlying authorization state changed.

### 20.5. Never Trigger Races via Test Teardown

If test grant cleanup executes before assertions finish, RSs return 401 from teardown rather than revocation. Keep fixture lifecycles independent and **clean up only after full assertions**; in parallel runs, give every testcase its own grant ID.

## 21. Diagnosing Test Failures by Layer

| Observed Result | Likely Cause | Next Check |
| --- | --- | --- |
| Baseline already 401 | Invalid token, wrong issuer/`aud`, expired, RS config | Check issuance, policies, fixture clocks |
| Baseline 403 | Missing scope, tenant/resource policy | Pick authorized baseline endpoint/rights |
| `/revoke` HTTP 401 | Wrong client authentication | Check registration, secret/key, TLS |
| `/revoke` HTTP 200 yet introspection active | Revoke unpersisted, wrong token, replica lag, wrong scope | Check token reference, grant status, AS consistency |
| Introspection inactive yet RS 200 | Stale positive cache, offline JWT, policy bypass, public route | Check RS enforcement path/cache/token type |
| RS 401 yet introspection active | Wrong token audience/type/`exp` or RS misconfig | Never equate 401 blindly with revoked |
| AS timeout, RS 200 | **Fail-open security bug** or flawed explicit fallback | Check exception handlers/circuit breakers |
| Revoking A turns token B 401 | Overbroad cascade scope or shared grant across test tokens | Compare grants/families/registrations |
| Token revives after restart | Unpersisted revocation state or stale replica | Check DB/denylist versions, cache hydration |
| CI green yet production slow | Mocked AS, missing multi-region/caches | Run E2E latency tests matching prod topology |
| Test token expires mid-test | Too-short fixture lifetime, clock skew | Issue fresh token, add margin, use fake clock |
| Report logs only "200 revoke" | Test oracle lacks RS negative checks | Add introspection + RS + isolation assertions |

### 21.1. Three Quick Questions to Isolate Bugs

1. **Before revocation, did the token truly work for that endpoint?** If not, the test proves nothing about revocation.
2. **Did the AS transition the token/grant to inactive?** If not, check revocation persistence and policy.
3. **Did the RS read and enforce the latest inactive state?** If not, check caches/offline JWTs/replication/authorization filters.

### 21.2. Never "Fix Tests" by Weakening Security

Never disable audience checks, skip signature/JWKS validation, turn exceptions into allows, set infinite cache TTLs, or drop in `sleep(60000)` to make tests pass. Fix the **root cause**: token fixtures, grant scopes, AS state transitions, RS revocation paths, and propagation bounds.

## 22. Comprehensive Revocation Test Matrix

This matrix separates **pre-revoke**, **action**, **expected state**, and **RS enforcement path**. "AS inactive" applies only when the token/grant lies within revocation scope and the AS provides matching introspection.

| # | Test Case | Action | Core Expectation |
| --- | --- | --- | --- |
| 1 | Valid opaque access token | Baseline `GET` and introspect | `active=true`, RS 200 per scope |
| 2 | Revoke opaque access A1 | `POST /revoke(A1)` | AS inactive, RS denies within bound |
| 3 | Revoke unknown token | Authenticated client sends random unknown token | HTTP 200 per RFC 7009, existence undisclosed |
| 4 | Revoke A1 a second time | Re-revoke after inactive | Idempotent, token never revives |
| 5 | Revoke expired A1 | Revoke past-`exp` token | Never confuse expiry with successful revocation |
| 6 | Revoke missing `token` param | Form POST without `token` | AS returns request error, grants nothing |
| 7 | Revoke with wrong hint | `token_type_hint=refresh_token` for access A1 | AS handles hint per contract, never swaps token type |
| 8 | Revoke without client auth | Unauthenticated caller | Cannot revoke without authority |
| 9 | Revoke with wrong client creds | Invalid Basic/keys | Appropriate error, no out-of-policy effect |
| 10 | Another client revokes token | Unauthorized caller | AS protects token ownership/existence |
| 11 | Unrelated grant's access token | Revoke A1; retain B1 | B1 stays active/200 |
| 12 | Revoke one AT in a grant | Revoke A1, inspect A2/R1 | Cascades strictly per documented provider policy |
| 13 | Revoke refresh token R1 | Attempt refreshing R1 post-revoke | R1 cannot mint new tokens |
| 14 | Revoke R1 sharing grant with A1 | Check AT cascade | Matches documented AS scope, never guessed |
| 15 | Revoke entire grant G | Revoke grant via UI/admin | No tokens minted from G; RS denies within bound |
| 16 | User revokes consent | Disconnect client app | New issuance cannot exceed revoked consent |
| 17 | User logs out RP | Clear local session | Never mistaken for grant revocation unless policy includes it |
| 18 | OP logout | End SSO | Token behavior matches OIDC/logout policy |
| 19 | Disable client registration | Admin disables client | Cannot request new tokens; old ATs follow policy |
| 20 | Account lock / password reset | Security event | Token/grant/session scope matches policy |
| 21 | Revoke refresh family on reuse | Replay rotated R1 | Reuse detection, family state per policy |
| 22 | Refresh retry after lost response | Client resends valid request | Retry policy avoids infinite re-issuance |
| 23 | Offline JWT revoked at AS | RS checks signature/`exp` only | Exposes stale-allow gap as designed |
| 24 | Revocation-aware JWT | Introspection/denylist post-revoke | RS denies before `exp` within bound |
| 25 | Bad-signature JWT from start | No revocation | RS denies; not counted as revocation proof |
| 26 | Wrong-issuer token | Token from another AS | RS denies regardless of revocation |
| 27 | Wrong-audience token | Active token sent to another RS | RS denies; not treated as revoked |
| 28 | Missing-scope token | Active token calls write API | 403, never confused with revocation |
| 29 | Wrong-tenant token | Active token accesses other tenant | 403/policy denial |
| 30 | Refresh token sent to RS | Present R1 as API bearer | RS rejects |
| 31 | ID token sent to RS | OIDC ID token as access token | RS rejects |
| 32 | DPoP-bound token missing proof | Omitted/badly signed proof | RS denies even when introspection active |
| 33 | mTLS-bound token wrong cert | Cert mismatches `cnf` | RS denies |
| 34 | Revoked DPoP/mTLS token with valid proof | Valid proof + revoked token | RS still denies |
| 35 | AS introspection returns `active=false` | HTTP 200 + JSON false | RS denies, not trusting HTTP 200 alone |
| 36 | AS introspection returns `"false"` string | Type-invalid JSON | Parser fails closed |
| 37 | JSON missing `active` | Malformed contract response | RS denies, never defaults true |
| 38 | Malformed JSON | Syntax error/HTML error page | RS denies, alerts |
| 39 | AS introspection 401 | Wrong RS Basic/cert | RS never allows; alerts integration error |
| 40 | AS introspection 5xx | Backend outage | RS fails closed or bounded policy fallback |
| 41 | AS timeout | No response | Never bypasses authentication |
| 42 | Public introspection endpoint | No client auth | AS leaks zero token metadata |
| 43 | Introspection token scanning | Random tokens/rate bursts | Rate limits engage, zero raw tokens logged |
| 44 | Introspecting another RS's token | Unauthorized RS caller | Leaks no protected metadata |
| 45 | RS positive cache 30s | Revoke while cache active | Time-to-deny never exceeds SLA |
| 46 | RS negative cache | Flood of unknown tokens | No cache DoS/false allows |
| 47 | Cached active outlives `exp` | Token expires while cached | RS denies via expiry |
| 48 | Shared cache across APIs | Orders cache reused at Payments | Zero cross-audience allows |
| 49 | Normal revoke event | AS publishes invalidate | Cache evicted, RS denies |
| 50 | Lost revoke event | Invalidate missed | TTL/reconcile bounds stale-allow |
| 51 | Duplicate/out-of-order revoke events | Stale event lands after new state | Never revives token |
| 52 | AS region A/B lag | Revoke in A, introspect in B | All deny by/within bound |
| 53 | RS region X/Y lag | X stale cache, Y fresh | Measure max propagation across all RSs |
| 54 | AS failover post-revoke | Leader/replica switch | Token never reactivates |
| 55 | RS restart post-revoke | Rehydrate caches | Never loads stale active against policy |
| 56 | Concurrent revoke and refresh | Barrier across both transactions | Token output obeys linearization/policy |
| 57 | Concurrent revoke and GET | Auth decision before/after commit | Separates in-flight from new requests |
| 58 | Revoke and code exchange | Pending code while grant revoked | No minting against grant-liveness policy |
| 59 | Concurrent double revoke | Two calls for same token | Idempotent, zero grant resurrection |
| 60 | Grant revocation vs. cleanup | Test teardown | Causes no false-positive denials |
| 61 | Token leakage in logs | App/proxy/APM at DEBUG | Sentinel test fails if raw credentials appear |
| 62 | B1 rejected after revoking A1 | B1 belongs to another grant | FAIL: overbroad revocation scope |
| 63 | AS inactive yet RS 200 past SLA | Post-revoke request | FAIL: enforcement/cache/propagation |
| 64 | Revoke API 200 yet AS active past SLA | Query authoritative state | FAIL: persistence/lookup/policy |

### 22.1. Where Should Each Test Tier Run?

- **Unit:** token/grant state machines, scope math, response parsing, error mapping, authorization rules, cache-key isolation.
- **Component:** Spring `OpaqueTokenIntrospector`, controller guards, JWKS/denylist adapters, HTTP/TLS client integration with stub AS.
- **Integration:** real AS + test database/store, revocation endpoint, introspection endpoint, refresh/token family semantics.
- **End-to-end:** AS + RS + gateway + caches + network path; exact same token pre and post.
- **Resilience/chaos in isolated sandbox:** AS/Redis outages, replica lag, failover, concurrent revoke/refresh, event loss.
- **Security:** unauthenticated revoke/introspection, token leakage, issuer/audience substitution, replays, and sender-proof mismatches.

Never treat a green `MockMvc` test as a replacement for E2E revocation: mocks can return inactive while the real AS never persisted revocation.

## 23. Designing Property/Invariant Tests

Beyond individual test cases, define **invariants** for property-based or state-machine testing generating diverse event sequences.

### 23.1. Invariant 1 — Revoked Tokens Never Authorize Out of Policy

```text
For any token T and protected endpoint E:
  if T is revoked in the authoritative grant model
  and the configured propagation bound has elapsed
  and E is required to enforce this revoke state,
  then E must not authorize a new request using T.
```

Never write **"revoked means any in-flight transaction must roll back"** unless business enforces commit-time checks. Separate **new request authorization** from **business transactions already approved pre-revoke**.

### 23.2. Invariant 2 — Revocation Grants No New Rights

```text
revoke(T) does not:
  create new access/refresh token,
  widen scope/audience,
  restore another revoked token,
  or grant access to a different subject/tenant.
```

Test repeated revocation sequences, cache invalidation, restoring client registrations, and reauthorization.

### 23.3. Invariant 3 — Revocation Never Exceeds Scope

```text
Given token A in grant G and token B outside affected scope:
  revoke(A or G) must not invalidate B
  unless an explicit higher-level policy requires it.
```

If an admin runs **"revoke all sessions of this user,"** scope is broader; tests must reflect that action without mistaking B for unrelated.

### 23.4. Invariant 4 — Errors Never Become Authenticated Principals

```text
introspection_error
OR malformed_response
OR missing_required_metadata
OR revoked_state
=> No authorization based on this token alone.
```

Controlled fallback exceptions must be **modeled explicitly** with bounded staleness and endpoint limits; never write catch-all `allow()`.

### 23.5. Invariant 5 — Refresh Never Escalates Scope

```text
scopes(access_token_from_refresh) subset_of approved_grant_scopes
resource/audience subset_of authorized_client_grant_policy
```

Revocation/grant edits concurrent with refreshes must never mint tokens carrying stale permissions beyond security policy.

### 23.6. State-Machine Fuzzing

A test generator can sample sequences like:

```text
ISSUE -> INTROSPECT -> RS_GET -> REVOKE -> RS_GET
ISSUE -> REFRESH -> REVOKE_GRANT -> REFRESH_AGAIN
ISSUE -> REVOKE -> REVOKE -> RESTART_AS -> INTROSPECT
ISSUE -> CACHE_POSITIVE -> REVOKE -> LOSE_EVENT -> WAIT_TTL -> RS_GET
ISSUE -> ROTATE_R1_TO_R2 -> REUSE_R1 -> RS_GET
```

Never fuzz with production tokens/credentials. Generate sandbox fixtures, throttle request rates, and guarantee cleanup.

## 24. CI Pipelines and Test Reliability

### 24.1. Recommended Execution Order

```text
1. Static/config checks
   -> issuer, audience, scopes, token TTL, endpoints from trusted config

2. Unit tests
   -> state transitions, revocation scope, parsers, failure behavior

3. Component tests
   -> Spring RS auth filters, token type, audience/scope

4. AS integration tests
   -> RFC 7009 revoke, RFC 7662 introspection, refresh/family

5. E2E pre/revoke/post
   -> AS + RS + cache/gateway, negative and isolation

6. Topology/resilience tests (scheduled or pre-release)
   -> cache lag, multi-region, failover, concurrent refresh/revoke

7. Security checks
   -> credential redaction, logs, SSRF, token scanning, rate limits
```

You don't need multi-region chaos on every commit if too expensive or destabilizing; release gates, however, need evidence matching the **revocation security objective**.

### 24.2. Separate Environment Failures from Security Failures

Distinguish outcomes in CI reports:

| Status | Meaning |
| --- | --- |
| **PASS** | Valid baseline and revoke/AS/RS/isolation all satisfy contract |
| **SETUP_FAILED** | Unable to issue tokens; test fixture/AS unready |
| **SECURITY_FAILED** | RS still allows past bound or fails open; overbroad revocation |
| **INTEGRATION_FAILED** | RS/AS schemas, credentials, or protocol contracts broken |
| **TIMING_INCONCLUSIVE** | Natural token expiry or clock skew prevents isolating revocation |
| **ENVIRONMENT_UNAVAILABLE** | Sandbox AS/network/store outage; revocation objective unmeasurable |

Never treat `ENVIRONMENT_UNAVAILABLE` as PASS. A **security gate** can block releases lacking proof, yet infrastructure faults need clear classification for proper triage.

### 24.3. Eliminating Test Flakiness

- Issue dedicated tokens/refresh families per test case.
- Never revoke shared client sessions/tenant state belonging to other tests.
- Avoid hardcoded wall-clock `exp` timestamps that go stale.
- Use bounded polling with deadlines rather than a single `sleep`.
- Never assert near-zero sync lag on eventually consistent architectures.
- Never call public test API endpoints or trigger real business writes.
- In parallel runs, isolate with unique grant/fixture IDs, scoped teardown, and test-only data.
- Never retry until green if retries merely mask stale-allow SLA violations.

### 24.4. Readable Engineering Reports

```json
{
  "case_id": "REV-E2E-OPAQUE-01",
  "issuer_ref": "test-issuer-A",
  "resource_ref": "orders-api",
  "token_fixture": "A1",
  "revocation_scope": "ACCESS_TOKEN_ONLY",
  "baseline_api_status": 200,
  "revoke_endpoint_status": 200,
  "introspection_after": "INACTIVE",
  "api_after_status": 401,
  "unrelated_fixture_status": 200,
  "propagation_target_ms": 10000,
  "propagation_observed_ms": 1400,
  "result": "PASS"
}
```

Numbers are **hypothetical** illustrations. `token_fixture` is a safe label, **containing zero raw tokens**. Omit `sub`/tenant PII unless needed; enforce report read controls and retention.

## 25. Security Traps When Writing Revocation Tests

### 25.1. Test Code Accidentally Prints Tokens to Stdout

HTTP client frameworks frequently log request/response bodies at DEBUG level. If tests print:

```text
POST /revoke token=eyJhbGciOi...
Authorization: Bearer eyJhbGciOi...
Authorization: Basic ...
```

the **pipeline itself created a token leakage incident**. Audit redaction across apps, proxies, APM, test runners, and issue trackers. Print only safe fixture labels—never token prefixes/suffixes for "visual matching."

### 25.2. Can the Test Harness Revoke Any User?

A test-only admin utility with grant-revocation power is dangerous if shipped to production. Enforce:

- Bind strictly in sandbox/CI with network/identity authorization.
- Policy and auditing on test controls.
- Zero real user/tenant data in test issuance/revocation.
- Strip/disable test-only endpoints from production artifacts wherever possible.

### 25.3. Introspection Endpoints as Oracles

If anyone holding a token string can query `/introspect` and read `sub`, `scope`, `aud`, the endpoint leaks existence/metadata. Test unauthorized introspection and minimal `active=false` responses; enforce caller auth, rate limits, and scope limits.

### 25.4. AS Issuer URLs Taken from Untrusted Input

An RS extracting untrusted `iss` or `jku` from a JWT and posting raw tokens to that URL introduces **SSRF and token exfiltration**. Test that issuers/endpoints come strictly from **trusted config**, never letting tokens pick introspection destinations.

### 25.5. Revocation Does Not Replace Audience/Scope Validation

Even pre-revocation, an active token **intended for another API** must fail at this RS. If a test uses 401 alone as a "post-revoke PASS," it may fail to notice the API skipped audience checks because the test token already had the wrong audience.

### 25.6. Sender-Constrained Tokens Must Also Be Revocable

mTLS/DPoP-bound access tokens block replay when attackers steal only token copies, yet **do not make tokens irrevocable**. Test the same token with **valid proofs/certs** before and after revocation; if still allowed post-revoke, sender constraints were mistakenly replacing authorization state.

### 25.7. Never Brute-Force Live Tokens to "Test Existence"

Security tests for rate limiting/introspection privacy must use **rate-capped sandbox-generated dummy strings**, never probing real tokens or guessing others' credentials, avoiding DoS and privacy breaches.

## 26. Practice Exercises

### Exercise A — Spotting a False Positive

This test reported "PASS":

```text
token = "NOT_A_REAL_TOKEN"
POST /revoke(token) -> 200
GET /orders with token -> 401
```

Why does this **fail to prove revocation**? Redesign it with token issuance, a 200 baseline, pre/post introspection, and an isolation token B.

### Exercise B — Explaining HTTP 200 at Two Endpoints

```text
POST /revoke(A1)       -> 200
POST /introspect(A1)   -> 200 {"active":false}
```

How do these two `200`s differ in meaning? If `/introspect` returns `200 {"active":true}` post-revoke, which layers must you inspect before declaring a bug?

### Exercise C — Testing Offline JWTs

AS issues JWT `J1` with 20 minutes left on `exp`. An admin revokes the grant at minute 1. The RS checks only signature, issuer, audience, and expiry. Predict RS behavior for `J1` over the next 19 minutes. Propose three strategies to shrink the window: introspection/denylist, grant-version events, or short TTL. State availability/latency trade-offs.

### Exercise D — Revoking a Refresh Family

```text
R1 -> rotate -> R2 + A2
Replay R1 detected -> AS revokes family F
```

Write pre/post tests for R1/R2/A2 plus an out-of-family token B1, stating clear assumptions about the AS's **family revoke cascade**. Why can't you assume every AS behaves identically?

### Exercise E — Multi-Region

Primary AS in region A commits revocation at T0. Region B replica lags up to 4 seconds; region X RS caches active up to 20 seconds. SLA mandates time-to-deny under 5 seconds.

Propose fixes and measurement methods. Why can a 20-second cache breach the SLA even if primary immediately returns `active=false`? How do you test all RS/AS paths?

### Exercise F — Scope and Tenant

Introspection returns `active=true`, `aud=orders-api`, `scope=orders:read` for user A. User calls:

```text
POST /v1/orders/42/delete
resource.tenant = tenant-B
user.tenant = tenant-A
```

What must the API return, and why **can't this result serve as post-revoke evidence**? Replace it with a baseline-authorized `GET`/resource.

### Exercise G — AS Outage

A developer writes:

```java
// Anti-pattern: fail open.
try {
    return introspector.isActive(token);
} catch (Exception ex) {
    return true;
}
```

Fix it with fail-closed behavior, bounded retries, alerts, optional 503, and a security-approved bounded fallback. Define tests for AS 401/5xx/timeout/malformed JSON.

### Exercise H — Race Between Revoke and API

A `DELETE /orders/42` request passes authorization pre-revoke, yet its DB transaction commits post-revoke. Can it always roll back? If business requires blocking commits post-revoke, design a **commit-time re-check** and test ordering with a barrier.

### Exercise I — Spring Security MockMvc

Starting from `ResourceServerRevocationWebTest` in section 17:

1. Mock `OpaqueTokenIntrospector` returning a principal with `SCOPE_orders:read`; GET returns 200.
2. Swap mock to throw `BadOpaqueTokenException`; GET with the same token must return 401.
3. Mock an active principal with wrong audience; add an audience validator to block it.
4. Mock a valid principal lacking scope for POST; receive 403.
5. Explain why an E2E test with a real AS and real `/revoke` is still required.

### Exercise J — Isolation and Grant Scope

Two tokens A1 and B1 belong to different grants for the same subject and scope. Revoke only A1. Outcome:

```text
A1 => 401
B1 => 401
```

When is this an over-revocation bug? When is it expected behavior because the actual operation was **"revoke all user sessions/grants"**? Write test expectations tied to predefined scope.

### Exercise K — Token Expiring Mid-Test

Baseline `A1` has 3 seconds until `exp`, AS revokes at second 2, RS denies at second 4. Why can't you conclude revocation propagation succeeded? How do you design fixtures/clocks so measurements stay meaningful?

### Exercise L — Test Result Table

Build a CI report schema containing:

```text
case_id
expected_revocation_scope
token_fixture_label
baseline_status
revoke_http_status
as_introspection_before/after
rs_status_before/after
propagation_bound
observed_delay
unrelated_token_status
classification
```

Include zero raw tokens/headers/secrets. For FAIL cases, require suspected root causes and safe reason codes.

## 27. Pre-Release Testing Checklist

- [ ] Tests run in an **isolated environment**, never using production tokens, clients, or users.
- [ ] Every test issues fresh tokens/grants and cleans up post-assertions, preventing shared-state flakiness.
- [ ] Explicitly define whether actions revoke **access tokens, refreshes, families, grants, clients, sessions, or users**.
- [ ] Baselines hit auth-enforcing endpoints with matching issuer/audience/scope/tenant; **200 pre-revoke** or equivalent authorization proof.
- [ ] Never run baselines with already-expired/unknown tokens and pass on post-revoke 401s.
- [ ] Revoke requests follow RFC 7009: HTTPS form-urlencoded POST, `token`, optional hint, client authentication/authority.
- [ ] Idempotency tested: repeated revocations never revive tokens and never leak token existence.
- [ ] Revoke 200 response **is not the final assertion**; check AS token/grant state separately.
- [ ] For introspection, `active` is **Boolean**, true before and false after per RFC 7662/AS contract.
- [ ] Test AS introspection 401/403/5xx/timeouts/malformed responses **never grant allow**.
- [ ] Test RS using **exact same token bytes and endpoint/resource** pre and post revocation.
- [ ] RS rejects post-revoke within designed propagation bound; never use public-endpoint 200s as proof.
- [ ] Out-of-scope tokens retain their permissions; no unintended broad revocation.
- [ ] Revoked refresh tokens cannot issue new access tokens; family/reuse/rotation tested per policy.
- [ ] Wrong-audience/issuer/type/scope/tenant tokens fail at RS **independently** of revocation.
- [ ] Offline JWTs honor security objectives/TTLs or revocation-aware mechanisms; tests never assume signatures break.
- [ ] Opaque introspection cache TTL/invalidation stays within `exp` and propagation SLAs.
- [ ] Multi-region/replicas/failovers/restarts never revive terminally revoked tokens.
- [ ] Revoke–refresh, revoke–API, and revoke–code-exchange races have defined ordering/linearization.
- [ ] Sender-constrained tokens are still rejected post-revoke **even with valid proofs**.
- [ ] RS never pulls introspection URLs from untrusted token metadata; enforces TLS, caller auth, and rate limits.
- [ ] Test logs, metrics, APM, and CI artifacts contain zero raw access/refresh/ID tokens, codes, secrets, or HTTP auth headers.
- [ ] Bounded polling, controlled clocks, time-to-deny measurements, and reason codes configured.
- [ ] Failures classified into SETUP/AS_STATE/RS_ENFORCEMENT/ISOLATION/TIMING rather than quietly retried into PASS.
- [ ] Incident drills exist for revocations failing to propagate within SLA.

## 28. Self-Check Questions

**1. Why isn't `POST /revoke` returning 200 enough to prove revocation?** RFC 7009 returns 200 even for invalid/unknown tokens, and that response does not measure RS rejection.

**2. What is the minimum set of observations needed?** Token working pre-revoke, revoke request, AS/introspection state post-revoke, RS denial post-revoke, and ideally unrelated token isolation.

**3. If an unvalid token produces 401 after revocation, is that a PASS?** No. It lacks a valid baseline and state transition.

**4. Does introspection `active=false` prove the user just clicked revoke?** No. The token could be expired, unknown, or withheld from metadata disclosure.

**5. Should an API allow access on introspection HTTP 200 + `active=false`?** No. The RS must reject.

**6. Is introspection HTTP 401 "token inactive" under RFC 7662?** No. It usually indicates caller/RS authentication or authorization error; the RS still fails closed.

**7. Is a 403 insufficient-scope response post-revoke sufficient proof of revocation?** No. The token could remain active while simply lacking permissions from the start.

**8. Why must tests use the exact same endpoint and resource pre and post revoke?** To prevent policy or resource changes from masking the real cause of denial.

**9. Why include an out-of-scope token B1?** To verify AS/RS did not accidentally revoke permissions for unrelated grants.

**10. Is it unusual for a JWT to keep a valid signature post-revoke?** No. Signatures sign token bytes; revocation is separate authorization state.

**11. Does offline JWT validation know when a grant is revoked?** Not without a denylist, introspection, grant check, or other revocation-aware mechanism.

**12. Do opaque tokens guarantee instant revocation?** No. Positive caches and replica lag can delay RS rejection.

**13. From where to where is time-to-deny measured?** From authoritative revocation commit until RSs stop accepting the token per security objective, measured via reliable clocks/telemetry.

**14. Must all AS/RS regions be tested?** Whenever multiple routing paths/regions exist, verify propagation bounds across all critical paths.

**15. Why is hardcoded `Thread.sleep(30000)` poor verification?** It hides exact transition timing and creates flaky/slow tests; use bounded polling and deadlines.

**16. Can an active access token with `aud=profile-api` call Orders API?** No. Wrong audience must fail even while unrevoked.

**17. Does revoking a refresh token always revoke every access token of that user?** No. Cascade scope depends on RFC/provider policy and authorization grants.

**18. What does replaying an old refresh token post-rotation test?** Reuse detection, family policy, halting new mints, and effects on related tokens.

**19. During an AS outage, should RSs allow tokens because they're on an internal network?** No. Fail closed or use a security-reviewed bounded fallback; never catch-all allow.

**20. If an RS authorized before revoke, must business transactions auto-roll back?** Not by default. Add dedicated commit-time re-checks/controls when required.

**21. Does a MockMvc unit test with mocked introspection prove the real `/revoke` endpoint works?** No. It tests only how the RS reacts to mocked states.

**22. What evidence is lost if a token expires naturally mid-test?** You can no longer separate `exp`-based denial from revocation-based denial.

**23. Why test malformed `active` values and HTTP errors?** To prevent parsers/exception handlers from turning untrusted responses into authenticated principals.

**24. Which data belongs in reports?** Safe fixture labels, request IDs, HTTP statuses, active flags, bound/observed latencies, results/reason codes—never raw credentials.

**25. What must a full PASS prove?** Valid baseline, accepted revocation per scope, AS inactive, RS denial within bound, unrelated tokens intact, and zero token leakage.

## 29. Standards and References

- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, response idempotency, access/refresh token revocation, token type hints, and caller authentication.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` semantics, POST, protected metadata, and introspection client authentication.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization grants, client authentication, token endpoint, refresh tokens, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer access tokens, `invalid_token`, `insufficient_scope`, 401/403, and credential protection.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access tokens, issuer/audience/expiry/client claims, and resource-server validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay, refresh token rotation, sender-constraining, and security guidance.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** testing code exchange independently of revocation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource-targeted access tokens and token separation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and sender constraints via mTLS.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession, sender-bound access tokens, and replay protection.
- **OpenID Connect Core 1.0:** ID tokens, OP/RP logins, and separating OIDC sessions from OAuth access/refresh tokens.
- **OpenID Connect RP-Initiated Logout / Back-Channel Logout:** logout models when integrated with AS grant/token revocation.
- **Spring Security OAuth2 Resource Server documentation:** opaque token introspection, Bearer authentication, JWT validation, authority mapping, and testing.
- **Spring Authorization Server documentation:** revocation/introspection endpoints, token state, grants, and persistence adapters.
- **JUnit 5 User Guide:** integration test lifecycles, assertions, test isolation, and execution.

**Conclusion:** **A trustworthy revocation test must prove the transition from "token works before revocation" to "that exact token no longer grants access after revocation," within explicit time bounds and scope.** RFC 7009 answers how to request revocation, RFC 7662 lets you observe `active`, and RSs decide whether APIs actually reject tokens. **Offline JWTs, opaque introspection caches, replication, refresh families, and concurrent requests** cause these moments to diverge. Always verify **baseline → revoke → introspection → RS denial → unaffected token**, measure revocation propagation, test fail-closed behavior, and keep all tokens/secrets out of logs/CI artifacts. Neither HTTP 200 at `/revoke` nor a baseline-less HTTP 401 substitutes for end-to-end proof that a token was cleanly revoked and cannot be replayed for out-of-policy access.
