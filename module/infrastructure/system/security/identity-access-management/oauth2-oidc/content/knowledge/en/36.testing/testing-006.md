# Expired or Revoked Access Tokens and Refresh Tokens

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and understand authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson focuses on testing the lifecycle of access tokens and refresh tokens when tokens expire or are revoked. The goal is to verify the entire behavioral chain: the authorization server issues tokens, the client stores and uses tokens, the resource server validates tokens, the authorization server handles refresh/revocation, and caches plus distributed services update state in a timely manner.

An expired access token must be rejected by the resource server according to timing policy. An expired or revoked refresh token must be rejected by the token endpoint and must not yield new access tokens. However, revoking a refresh token does not automatically guarantee that all previously issued access tokens lose validity immediately. The outcome also depends on token format, revocation behavior, introspection, caching, and how the resource server verifies tokens.

After this lesson, learners will be able to:

- Distinguish expiry and revocation for access tokens and refresh tokens.
- Design tests for times before, at, and after token expiration.
- Test JWT access tokens verified offline and opaque tokens verified via introspection.
- Verify resource servers return appropriate errors when tokens are invalid or expired.
- Test refresh tokens that are expired, revoked, reused, or no longer bound to the client/grant.
- Test token revocation per RFC 7009 and introspection per RFC 7662.
- Verify rotation, concurrent refresh, stale caches, and logout races.
- Design deterministic tests using controllable clocks.
- Build test matrices, negative tests, security tests, and end-to-end tests.
- Prevent real tokens from appearing in logs, reports, fixtures, or pipeline outputs.

The scope covers general protocols and security architectures for web apps, SPAs, BFFs, native mobile apps, API gateways, and service-to-service communication. Instructions specific to Java, Spring, or Spring Security are not used.

## 2. Distinguishing Expiry and Revocation

Expiry is the state in which a token naturally loses validity upon reaching a defined end time. Revocation is the active action of rendering a token or grant no longer accepted prior to expiration, according to the authorization server's capabilities and policy.

| Aspect | Expiry | Revocation |
|---|---|---|
| Cause | Clock reaches token expiration time | User, client, administrator, or revocation policy |
| Timing | Determined at issuance or per policy | Can occur at any time prior to expiry |
| Offline JWT | Resource server can detect via time claims | Requires revocation state or additional mechanism to stop early |
| Opaque token | Authorization server/introspection reports inactive upon expiry | Authorization server updates token state |
| Refresh token | Cannot refresh after expiry | Cannot refresh once revocation takes effect |
| Testing | Control clock and verify boundaries | Trigger revocation then verify components observe the new state |

Both scenarios must be tested separately. Never use an expiry test to conclude revocation works; never use a revocation test to conclude clock and expiry validation are accurate.

### 2.1. Expired Access Tokens

Access tokens typically have short lifetimes. The resource server must reject tokens when they are no longer valid. In a JWT, the `exp` claim expresses expiration time as a NumericDate. The resource server should apply bounded clock skew if permitted by policy, but must never accept tokens indefinitely.

### 2.2. Revoked Access Tokens

A JWT access token may still have a valid signature and a future `exp` after the authorization server receives a revocation request. If the resource server checks only the signature and time claims, it may not know the token was revoked.

To support revocation prior to `exp`, the architecture can use introspection, a denylist, token/grant versioning, event propagation, or another online state mechanism.

### 2.3. Expired or Revoked Refresh Tokens

A refresh token is a credential sent to the token endpoint, not to the resource server. If a refresh token is expired or revoked, the token endpoint must reject the grant and not issue new access tokens from that credential.

With refresh-token rotation, the old token can be invalidated immediately after a successful exchange. Reusing the old token may be treated as reuse and trigger revocation of the entire token family per policy.

## 3. Token Lifecycle Diagram

    Authorization Server
        |
        | access token + refresh token
        v
    Client / BFF / Mobile
        |
        | access token
        v
    Resource Server
        |
        | validate signature / introspection / policy
        v
    Protected Resource

    Client / BFF / Mobile
        |
        | refresh token
        v
    Token Endpoint
        |
        | validate grant, expiry, revoke, rotation
        v
    New access token (+ rotated refresh token)

    Client / Administrator / User
        |
        | revoke request
        v
    Revocation Endpoint
        |
        | update token/grant state
        v
    Authorization Server / Resource Server state

During testing, attach a clear correlation ID and timestamp to every request. Never place real token values in diagrams, logs, or test reports.

## 4. Required Test Environment Components

A test environment may include:

- Authorization server with test tenant/client and token endpoint.
- Revocation endpoint if supported.
- Introspection endpoint if the resource server uses opaque tokens or requires online state.
- Protected resource server/API.
- Test client simulating web, BFF, SPA, or mobile per use case.
- Observable and resettable token store/cache.
- Clock abstraction or test clock to control time.
- Event bus or propagation mechanism if the architecture has multiple instances.
- Redacted logs/traces.

Prefer dedicated test issuers, clients, keys, and synthetic data. Never use production accounts or live tokens in automated tests.

### 4.1. Fixture Data

A fixture can describe a token via metadata used by the test harness:

    token_fixture:
      issuer: https://as.test.example
      client_id: test-client
      subject: user-test-17
      audience: orders-api
      scopes:
        - orders.read
      issued_at: 2030-04-01T10:00:00Z
      expires_at: 2030-04-01T10:05:00Z
      token_status: active

This is descriptive test data, not a standard token format. If a test requires a real signed JWT, generate the token with a test key and allowed algorithm configuration. Never use dummy strings as proof of a valid signature.

## 5. Testing Timing and Expiry Boundaries

Timing bugs often appear at the `exp` boundary due to clock skew, seconds vs. milliseconds units, time rounding, or clock drift between instances.

### 5.1. Minimum Three Time Points

For a token with `exp = T`, test at least:

| Time Point | Purpose | Expected Result |
|---|---|---|
| T - epsilon | Before expiry | Token remains valid if other checks pass |
| T | Exact boundary | Apply `exp` semantics and clock skew per defined policy |
| T + epsilon | After expiry | Token is rejected |

Per JWT semantics, a token must not be accepted when the current time equals or exceeds `exp`, allowing a small clock skew margin if configured on the validator. Tests must document that allowance explicitly so expectations are unambiguous.

### 5.2. Checking Clock Skew

If the validator permits clock skew, test:

- Does a recently expired token within the allowance behave per policy?
- Is a token beyond the allowance rejected?
- Do all instances use the same skew configuration?
- Does changing one instance's clock cause its results to diverge from other instances?
- Do logs and metrics help detect clock drift?

Clock skew is a small tolerance for clock differences, not a way to extend token lifetimes arbitrarily.

### 5.3. Checking Time Units

NumericDate in JWTs is expressed in seconds since the Unix epoch. A common bug is comparing seconds against milliseconds or converting twice.

Tests should use fixed timestamps and verify:

- `exp` is interpreted in the right unit.
- `iat` and `nbf` are handled properly.
- Unusually large values or wrong data types are rejected.
- No minute-level rounding lets tokens remain accepted significantly longer.

### 5.4. Using a Mocked Clock

Do not wait 5 or 30 real minutes in unit/integration tests. Use a clock abstraction in the time-checking component or a test harness capable of controlling time.

A deterministic test:

    set_test_clock("2030-04-01T10:04:59Z")
    assert_resource_request(token) == ACCEPTED

    set_test_clock("2030-04-01T10:05:00Z")
    assert_resource_request(token) == REJECTED

Adjust examples to the system's actual clock skew. If the validator has an allowance, set test timestamps relative to the published boundary.

## 6. Testing JWT Access Tokens

JWT access tokens are commonly verified locally by the resource server. Expiry tests must not simply alter the `exp` claim in the payload while ignoring the signature. Changing the payload invalidates the old signature; tests must create validly signed tokens using a test key or simulate each failure mode separately.

### 6.1. Basic Valid Test

Create a test JWT with:

- Correct issuer.
- Audience matching the resource server.
- Valid signature using a trusted key.
- Allowed algorithm.
- `exp` in the future.
- Sufficient scopes for the operation.
- Mandatory claims per token profile.

The request must succeed if business authorization also passes.

### 6.2. Expired Token Test

Create a JWT with a valid signature whose `exp` has passed. Call the protected API and verify:

- The resource server rejects the request.
- No protected data is returned.
- The token is not accepted merely because the signature is valid.
- The response conforms to Bearer token error semantics.
- Logs record the reason safely without logging the token.

### 6.3. Testing Other Token Errors to Avoid Confusing with Expiry

| Variant | Goal |
|---|---|
| Invalid signature | Verify signature validation |
| Wrong issuer | Verify issuer trust |
| Wrong audience | Prevent tokens for other APIs from being used |
| Future `nbf` | Verify not-yet-valid tokens |
| Wrong `exp` type or missing per profile | Verify parser/profile enforcement |
| Disallowed algorithm | Prevent algorithm confusion |
| Nonexistent Key ID | Verify JWKS refresh and failure behavior |
| Missing scope | Distinguish authentication failure from authorization failure |
| Revoked token with future `exp` | Verify revocation-state mechanism, not just expiry |

Do not lump all errors into a single "token invalid" test. Each test must specify its own cause and expected response.

## 7. Testing Resource Server Responses

For Bearer access tokens, expired or invalid tokens are typically represented as authentication failures. Per Bearer Token Usage, the resource server may return HTTP 401 and `WWW-Authenticate` with `error="invalid_token"`.

If the token is valid but lacks sufficient permissions, that is typically an authorization failure, which may return HTTP 403 with `error="insufficient_scope"` where appropriate.

| Case | Typical Expected Response |
|---|---|
| Missing credential | 401 or challenge per API contract |
| Expired access token | 401, invalid_token |
| Revoked and detected access token | 401, invalid_token |
| Wrong signature/issuer/audience | 401, invalid_token |
| Valid token with insufficient scope | 403, insufficient_scope where appropriate |
| Valid token where user does not own object | 403 or 404 per anti-enumeration policy |

Do not return 403 for all expired tokens if the API contract requires clients to distinguish authentication from authorization. Never expose internal details such as key names, token status databases, or sensitive policy reasons in public responses.

## 8. Testing Opaque Access Tokens and Introspection

Opaque access tokens do not contain offline-verifiable claims. Resource servers typically call an introspection endpoint or use an adapter/cache configured with the authorization server.

### 8.1. Active Token

For a valid token, the introspection response has `active=true` and matching metadata. The resource server must still check audience, scope, client, subject, expiry, and policy per profile.

### 8.2. Expired Token

When a token expires, introspection must reflect inactive status or the resource server must reject based on expiry metadata. Also test when a response was cached before expiry and used after expiry.

Caching must never keep an expired token active past policy limits.

### 8.3. Revoked Token

After revocation, introspection must reflect inactive status per the authorization server's semantics and propagation. If the resource server caches `active=true`, tests must measure the time until the cache is invalidated or its TTL expires.

### 8.4. Introspection Endpoint Failures

Test authorization server timeouts, 5xx responses, network partitions, and malformed responses. Fail-open/fail-closed policy must be determined by API sensitivity. For sensitive data, never treat a token as active simply because introspection could not be reached.

Never allow public clients to access the introspection endpoint using the resource server's credentials. Tokens inside introspection requests must be protected and absent from logs.

## 9. Testing Token Revocation per RFC 7009

RFC 7009 defines how clients send tokens to a revocation endpoint to request revocation by the authorization server. Clients must use the endpoint and client authentication from trusted metadata/registration.

Illustrative request:

    POST /oauth2/revoke HTTP/1.1
    Host: as.test.example
    Content-Type: application/x-www-form-urlencoded

    token=TEST_REFRESH_TOKEN
    &token_type_hint=refresh_token

Never include real tokens in documentation, test outputs, or command histories.

### 9.1. Revoking a Refresh Token

1. Obtain a valid test refresh token.
2. Confirm the token can refresh before revocation.
3. Send a revocation request with valid client authentication.
4. Check the response per RFC 7009.
5. Attempt to refresh with the old token.
6. Confirm the token endpoint rejects it and issues no new access token.
7. If rotation/families are used, check the state of related tokens per policy.

### 9.2. Revoking an Access Token

If the authorization server supports access token revocation:

1. Issue a test access token with substantial remaining lifetime.
2. Confirm the resource server accepts the token.
3. Send a revoke request for the access token.
4. Verify introspection or the revocation-state mechanism.
5. Call the resource API again with the old token.
6. Measure time from revocation until the API rejects the token.

If the API verifies JWTs completely offline without revocation state, tests must note that the token may remain accepted until `exp`. That is an architectural trade-off, not a JWT signature bug.

### 9.3. Nonexistent or Already Revoked Tokens

RFC 7009 is designed so responses do not reveal whether a token was valid or already revoked. Tests should not expect the endpoint to return detailed information enabling token probing. Verify spec-compliant status/response and that the final state prevents token use.

### 9.4. Client Authentication

Verify:

- Valid client with registered authentication method.
- Invalid client or wrong secret/key.
- Public clients do not send fake client secrets.
- Tokens belonging to another client/grant are handled per policy.
- The revocation endpoint cannot be abused as a credential-probing oracle.

## 10. Testing Expired Refresh Tokens

Expired refresh tokens must be rejected at the token endpoint. The response is typically the OAuth error `invalid_grant` for a grant that is no longer valid.

Test:

1. Issue a test refresh token with a short lifetime or test clock.
2. Confirm refresh succeeds before expiry.
3. Advance the test clock past expiry.
4. Send a refresh request with the old token.
5. Confirm the token endpoint returns `invalid_grant` per contract.
6. Confirm no new access token is issued.
7. Confirm the client stops retrying indefinitely.
8. Confirm the client transitions to re-authentication or a sign-in-required state.

Never infer refresh token lifetime from access token lifetime. The two token types can have distinct lifetimes and policies.

## 11. Testing Revoked Refresh Tokens

A refresh token can be revoked by the user, client, administrator, authorization server, or security policy.

Tests must verify:

- The token endpoint rejects the revoked refresh token.
- No new access token is issued.
- No replacement refresh token is issued.
- The client deletes or marks the old credential unusable.
- Token caches do not return new tokens from a prior refresh operation.
- Background jobs stop using revoked grants.
- Audit records the event without containing tokens.

If the refresh token is tied to a grant or token family, confirm the revocation scope matches policy: single token, entire family, or entire grant.

## 12. Refresh-Token Rotation and Reuse Detection

With rotation, the old refresh token is replaced by a new token after a successful refresh. The client must store the new token and stop using the old one.

### 12.1. Successful Rotation Test

1. Create a grant and obtain refresh token R1.
2. Send a refresh request using R1.
3. Confirm the response issues a new access token and refresh token R2 if rotation is enabled.
4. Confirm R1 is no longer accepted per policy.
5. Confirm the client stores R2 atomically.
6. Send another refresh using R2 and confirm success while valid.

### 12.2. Reusing an Old Token

After R1 has been rotated to R2, resend R1. If the authorization server supports reuse detection, verify the response and token family revocation behavior per policy.

Never assume every server shares identical family revocation behavior; tests must follow the system's committed configuration and specification.

### 12.3. Lost Response Test

A tricky case:

1. Client sends R1.
2. Server processes successfully and issues R2.
3. Network drops before the client receives the response.
4. Client does not know whether R1 was consumed.
5. Client retries R1.

The design must specify recovery: reuse detection may revoke the family, require re-login, or apply server-supported grace/retry semantics. Never retry indefinitely or synthesize replacement tokens.

### 12.4. Atomic Storage

If a client receives R2 and persists only the access token without the new refresh token, the token set state is inconsistent. Credential-set updates must be atomic or use versioning/transactions so the client never reverts to R1.

## 13. Concurrent Refresh and Race Conditions

Multiple tabs, threads, or service instances may refresh concurrently with the same refresh token. With rotation, this easily causes false reuse detections or lost new tokens.

Concurrency tests:

- Send two near-simultaneous refresh requests with the same token.
- Determine whether the server allows only one request to succeed or has a grace policy.
- Check the token family after the second request.
- Check that the client persists only the single latest token set.
- Check that errors do not cause infinite client retries.
- Check logout occurring while a refresh is in flight.

A client can use single-flight/locking per token family so only one refresh request is active at a time. Locks must span instances if credentials are shared; in-process locks are insufficient across multiple instances.

### 13.1. Refresh/Logout Race

Scenario:

1. Client starts refresh.
2. User logs out.
3. Server invalidates session and revokes the token family.
4. Refresh response arrives late.
5. Client risks storing the new token and continuing activity.

Mitigations:

- Bind token sets to a session generation/version.
- Mark the session terminal before handling late responses.
- Discard refresh responses if the session generation has changed.
- If a new token was issued, revoke it per policy.
- Never allow refresh to recreate an RP session.

## 14. Testing Client Behavior When Access Tokens Expire

Clients typically need to request a new access token with a refresh token or restart the authorization flow. Handling must avoid loops and avoid executing business requests twice.

Test:

- API returns `401 invalid_token` because the access token expired.
- Client performs only one refresh operation for the token set.
- If refresh succeeds, client safely retries the request once.
- If refresh fails with `invalid_grant`, client clears the token set and prompts for re-login.
- If the API returns `403 insufficient_scope`, client does not refresh endlessly since refreshing does not grant additional permissions.
- If the API times out or returns 5xx, client does not misinterpret that as an expired token.
- If the request is non-idempotent, retries must use an idempotency key or appropriate protection.

Never refresh on arbitrary HTTP errors. Distinguish authentication failures, authorization failures, network failures, and server failures.

## 15. Testing 401 vs. 403

A solid test suite must confirm clients distinguish:

| Response | Meaning | Client Behavior |
|---|---|---|
| 401 invalid_token | Missing, expired, revoked, or invalid token | May refresh if grant remains valid |
| 403 insufficient_scope | Valid token but insufficient permissions | Display missing permissions or start incremental authorization per UX |
| 403 policy denial | User lacks business permission | Do not auto-refresh |
| 429 | Rate limit | Back off per `Retry-After` |
| 5xx | Server error | Bounded retry per policy; do not immediately wipe tokens |
| Network timeout | Unknown whether server processed request | Safe retry per idempotency semantics |

Response bodies may vary by API, yet clients must classify errors consistently without exposing security details.

## 16. Testing Caches and Distributed State

Token expiry/revocation can be checked across multiple layers:

- Token cache in client/BFF.
- Application session cache.
- Introspection cache at resource server.
- JWKS/public-key cache.
- API gateway authorization cache.
- Entitlement or policy cache.
- Event consumers and distributed state stores.

### 16.1. Introspection Cache

If `active=true` is cached for 60 seconds, a token revoked right after introspection may remain accepted until cache expiration if no invalidation event arrives.

Tests must measure:

1. Time introspection returns `active=true`.
2. Time authorization server revokes the token.
3. Time resource server receives invalidation event or cache TTL expires.
4. First rejected request.

Actual revocation latency must fall within defined SLO/security requirements.

### 16.2. Multi-Instance

Call the API across multiple instances after revocation. Confirm all instances reflect consistent results within committed propagation bounds.

Check:

- Does any instance serve stale cache beyond TTL?
- Are events lost or routed to a dead-letter queue?
- Do newly started instances load revocation state accurately?
- Does clock drift between instances cause divergent expiry outcomes?
- Does the load balancer route requests to un-updated instances?

### 16.3. JWKS Rotation Is Not Token Revocation

Rotating a signing key and revoking a single access token are distinct operations. Removing a key affects all tokens signed with it; it is not a precise per-token revocation method when token/grant revocation is available.

Keep JWKS tests separate from token revocation tests so rejections from untrusted keys are not misattributed to revocation.

## 17. Testing Revocation Propagation

When the authorization server emits a revocation event, gateways and resource servers may consume it via a message bus or internal mechanism.

Propagation test:

1. Issue a test token and confirm acceptance.
2. Revoke the token or grant.
3. Verify an event is created with issuer, protected token/grant reference, and event ID.
4. Verify the event contains no raw token.
5. Verify consumers receive and process the event.
6. Verify caches/denylists/session states are updated.
7. Call APIs across each instance and verify rejection.
8. Measure propagation latency.

Event consumers must be idempotent. Duplicate or out-of-order events must never flip a revoked token back to active.

If using a transactional outbox, test the case where database commit succeeds while the publisher temporarily fails, then retry and confirm eventual delivery.

## 18. Testing RFC 7662 Introspection

For resource servers using introspection, test these responses:

- `active=true` for valid tokens.
- `active=false` for expired tokens.
- `active=false` for revoked tokens.
- `active=false` for nonexistent tokens.
- Responses missing required claims or with mismatched audience.
- Introspection endpoint timeouts or errors.
- Stale cached results after revocation.

Resource servers must validate required metadata and policies rather than checking `active=true` and skipping audience or scope.

Never assume all introspection responses share the exact same claim set. Structure depends on the token and authorization server; tests should focus on claims required by the profile and contract.

## 19. Testing Token-Related Logout Behavior

Logout may span multiple actions:

- Ending the RP session.
- Clearing client-side tokens.
- Revoking refresh tokens/token families.
- Revoking access tokens if supported.
- Requesting OP logout if SSO must end.
- Notifying APIs/gateways to update state.

Tests must distinguish:

| Scenario | Expectation |
|---|---|
| Local logout only | Old RP session rejected; OP session may remain |
| Logout + refresh revoke | New access tokens cannot be obtained using old refresh token |
| Logout + supported access revoke | Resource server rejects token within propagation window |
| Logout with offline JWT without revoke check | Old token may remain valid until `exp`; behavior must be documented |
| OP logout | OP SSO session ends per policy; API tokens still need separate handling |
| Single-device logout | That device's tokens/sessions are revoked; other devices depend on policy |
| All-device logout | All sessions/token families in scope must be handled |

Never use "redirected to the login page" as the sole criterion for logout.

## 20. Negative Tests and Security Tests

Negative tests must cover:

- Expired access token with valid signature.
- Revoked access token with future `exp`.
- Expired refresh token.
- Revoked refresh token.
- Old refresh token reused after rotation.
- Token belonging to another client.
- Token from another issuer.
- Audience mismatch.
- Insufficient scope.
- Tampered payload or signature.
- Token with future `nbf`.
- Token endpoint receiving invalid grant.
- Wrong client authentication at token/revocation endpoint.
- Revocation request sent to wrong issuer.
- Stale or unverified introspection response.
- Forged or wrong-issuer revocation event.
- Refresh request arriving after session logout.

Tests must prove tokens are rejected without exposing tokens or credentials in responses or logs.

## 21. Fail-Safe Testing During Infrastructure Failures

Token validation and revocation span multiple dependencies. Test behavior when a dependency fails:

| Failure | Testing Question |
|---|---|
| Authorization server unavailable | Do APIs using offline JWTs keep working until `exp` or fail per policy? |
| Introspection timeout | Does the resource server fail closed or use a bounded cache fallback? |
| Event bus outage | Do outbox/retries guarantee propagation after recovery? |
| Session store failure | Does the application accidentally accept unverified sessions? |
| Clock drift | Are expired tokens accepted too long on any instance? |
| JWKS endpoint error | Are cached keys used only within safe bounds? |
| Credential store error | Does the client use stale tokens or unknown-state tokens? |
| Network timeout during refresh | Does the client avoid infinite retries of old refresh tokens? |

Fail-open vs. fail-closed depends on resource sensitivity and the threat model. No single choice fits every API.

## 22. Deterministic Tests and Avoiding Flakiness

Token tests easily turn flaky if they rely on wall-clock time or distributed event timing.

Practices:

- Use a controllable test clock.
- Use fixed test keys and issuers in fixtures.
- Separate expiry tests from signature, issuer, and audience tests.
- Configure explicit clock skew.
- Avoid long sleeps waiting for token expiration.
- Use barriers/latches in concurrency tests instead of timing guesses.
- Apply bounded timeouts for event propagation.
- Clean up token families and caches after each test.
- Isolate namespaces so parallel tests do not share grants.
- Record correlation IDs and event IDs for tracing.

A deterministic test should yield the same outcome locally and in CI given identical clock, issuer, key, and policy configurations.

## 23. Comprehensive Test Matrix

| ID | Token | State | Checkpoint | Expected Result |
|---|---|---|---|---|
| AT-01 | Access JWT | Active | API request | Accept if claims and policy are valid |
| AT-02 | Access JWT | Expired | API request | 401 invalid_token |
| AT-03 | Access JWT | Revoked, future `exp` | API request | Reject per revoke mechanism; measure propagation |
| AT-04 | Access JWT | Wrong audience | API request | Reject |
| AT-05 | Access JWT | Insufficient scope | API request | 403 insufficient_scope where appropriate |
| AT-06 | Opaque access | Expired | Introspection/API | Inactive or reject |
| AT-07 | Opaque access | Revoked | Introspection/API | Inactive per propagation/cache policy |
| RT-01 | Refresh token | Active | Token endpoint | Issue new tokens if grant remains valid |
| RT-02 | Refresh token | Expired | Token endpoint | invalid_grant; issue no tokens |
| RT-03 | Refresh token | Revoked | Token endpoint | invalid_grant; issue no tokens |
| RT-04 | Refresh token | Reused after rotation | Token endpoint | Reject; family handling per policy |
| RT-05 | Refresh token | Wrong client | Token endpoint | Reject |
| RT-06 | Refresh token | Concurrent use | Token endpoint/client | Neither loses token set nor loops retries |
| RV-01 | Refresh token | Revoke request | Revocation endpoint | Handle per RFC 7009; subsequent refresh rejected |
| RV-02 | Access token | Revoke request | Revocation/introspection/API | Result per support and policy |
| RV-03 | Any | Duplicate revoke | Revocation endpoint | Idempotent/spec-compliant response |
| IN-01 | Opaque token | Introspection timeout | Resource server | Failure behavior matches policy |
| CA-01 | Access token | Stale cache | Gateway/API | Revocation effective within SLO |
| EV-01 | Any | Duplicate revoke event | Consumer | Idempotent |
| EV-02 | Any | Delayed event | Multi-instance | Propagation measurable and bounded |
| RC-01 | Token set | Refresh/logout race | Client/BFF | Late response does not restore session |
| CL-01 | Token set | Logout | Client storage | Tokens deleted/marked unusable |

Adjust the test matrix to match actual token types, authorization servers, and API contracts. Not every server supports access token revocation, introspection, or refresh rotation identically.

## 24. Checking Logs, Metrics, and Audits

Logs and metrics must clarify whether rejections stemmed from expiry, revocation, issuer/audience, scope, or infrastructure failure without exposing credentials.

Record:

- Correlation ID and trace ID.
- Issuer/client ID/resource server.
- Token type and token status category.
- `exp` timestamp or time-to-expiry if helpful.
- Introspection outcome as boolean/status.
- Protected revoke event ID and grant/token family reference.
- Cache age and propagation latency.
- Error categories such as `invalid_token`, `invalid_grant`, `insufficient_scope`.

Never record:

- Raw access tokens or refresh tokens.
- Authorization codes or PKCE verifiers.
- Client secrets, private keys, or session cookies.
- Full introspection requests containing tokens.
- Sensitive payloads unnecessary for diagnostics.

Useful metrics:

- Access token rejections by reason.
- Refresh request successes/failures.
- `invalid_grant` counts by client.
- Refresh-token reuse detections.
- Time from revocation to resource server rejection.
- Cache invalidation lag.
- Refresh responses discarded because session generation ended.

Never use token values as metric labels or high-cardinality dimensions.

## 25. Common Testing Mistakes

| Mistake | Why Wrong | Improvement |
|---|---|---|
| Checking only that a token has a past `exp` | Does not test whether the resource server actually rejects it | Call the API with a signed test token |
| Editing `exp` in a JWT while keeping the old signature | Actually tests invalid signature | Re-sign with test key or separate tests |
| Waiting in real time for tokens to expire | Slow and flaky tests | Use a controllable clock |
| Revoking a refresh token and concluding access tokens immediately invalidate | The two token types have different semantics | Test access tokens separately |
| Checking only that the revocation endpoint returns 200 | Does not prove the token is unusable | Try refresh/introspect/API calls post-revoke |
| Testing only one instance | Misses cache and propagation bugs | Test across all instances/gateways |
| Skipping refresh concurrency tests | Misses false reuse and token loss | Test parallel requests and atomic updates |
| Client retrying all 401/403/5xx errors | Can cause loops or unexpected privilege assumptions | Classify errors and bound retries |
| Logging tokens to debug | Causes credential leaks | Use references/correlation IDs |
| Sharing one token across test cases | Execution order skews results | Create separate tokens/grants per test |
| Ignoring late-arriving responses | Logout may be overwritten by refresh | Use session generation/versioning |
| Assuming all OPs share identical revocation behavior | Implementation/policy differences | Verify actual contract and metadata |

## 26. End-to-End Test Execution Workflow

1. Create dedicated test subject, client, resource, and grant.
2. Issue access token and refresh token with known lifetimes/policies.
3. Confirm tokens are active before starting tests.
4. Run expiry tests using a controllable clock.
5. Create a fresh grant for independent revocation tests.
6. Revoke refresh or access tokens per test case.
7. Verify token endpoint, introspection, and resource APIs.
8. Run rotation/reuse/concurrency tests.
9. Run multi-instance/cache propagation tests.
10. Run logout/refresh race tests.
11. Verify redacted logs/metrics.
12. Revoke and clean up fixtures/test credentials upon completion.

Each test must state setup, action, assertions, and cleanup. Never reuse a revoked token for a test expecting active state.

## 27. Testing Checklist

- [ ] Separate tests exist for expiry and revocation.
- [ ] Tests cover before, at, and after `exp`.
- [ ] Clock skew is explicitly configured and verified.
- [ ] NumericDate is processed in seconds.
- [ ] Test JWTs are validly signed; payloads are not simply edited.
- [ ] Resource server rejects expired access tokens.
- [ ] Resource server distinguishes `invalid_token` and `insufficient_scope`.
- [ ] JWT revocation prior to `exp` is tested against the actual revocation mechanism.
- [ ] Opaque tokens are tested via introspection.
- [ ] Introspection caches are tested for staleness and invalidation.
- [ ] Expired refresh tokens are rejected with `invalid_grant`.
- [ ] Revoked refresh tokens do not yield new access tokens.
- [ ] Revocation endpoint is tested per RFC 7009.
- [ ] Client authentication at token/revocation endpoints is tested.
- [ ] Rotation issues new tokens and clients persist atomically.
- [ ] Reuse detection is tested per policy.
- [ ] Concurrent refreshes and lost responses are tested.
- [ ] Logout/refresh races do not restore sessions.
- [ ] Multi-instance propagation has bounded, measurable latency.
- [ ] APIs reject wrong-issuer/wrong-audience tokens.
- [ ] Client retries are bounded and restricted to eligible errors.
- [ ] Logs/reports contain no tokens or secrets.
- [ ] Fixtures are isolated and cleaned up afterward.
- [ ] Tests run deterministically without depending on wall-clock time.

## 28. Hands-On Exercises

1. Create an access JWT with `exp` in 60 seconds. Design a test verifying the API accepts before expiry and rejects after expiry without long sleeps.
2. A JWT access token is revoked with 4 minutes remaining before `exp`. The resource server checks signatures offline only. Explain the outcome and propose an architecture supporting early revocation.
3. A refresh token expires yet the client keeps retrying. Design assertions proving the client stops retrying and prompts for re-login.
4. A refresh token is revoked via RFC 7009. Build a verification sequence proving the token endpoint issues no new access tokens.
5. A server uses refresh-token rotation. Describe tests for R1 to R2, then reusing R1 and verifying family policy.
6. Two instances simultaneously refresh one token. Design a concurrency test and determine the final token state.
7. The resource server caches introspection `active=true` for 90 seconds. Propose a test measuring the revocation window and SLO criteria.
8. Logout occurs while a refresh response is in flight. Design session generations so the stale response does not overwrite logout state.
9. An API returns `403 insufficient_scope` yet the client refreshes infinitely. Analyze the bug and fix response classification logic.
10. Write a test matrix covering JWTs, opaque tokens, refresh rotation, revocation, caching, and multiple instances.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Expiry | Token becomes invalid upon reaching its expiration time |
| Revocation | Revoking a token/grant prior to or independently of expiry |
| Access token | Credential for calling a resource server |
| Refresh token | Credential for requesting new access tokens at the token endpoint |
| NumericDate | JWT time representation, typically in Unix seconds |
| Clock skew | Tolerance for clock differences across components |
| `invalid_token` | Bearer token is invalid or no longer accepted |
| `invalid_grant` | Grant/refresh token is invalid, expired, or revoked |
| `insufficient_scope` | Valid token lacking sufficient permissions |
| Token Revocation | Revocation endpoint per RFC 7009 |
| Token Introspection | Token state query endpoint per RFC 7662 |
| Refresh rotation | Replacing an old refresh token with a new one |
| Reuse detection | Detecting reuse of an already rotated refresh token |
| Token family | Group of tokens linked across rotation/grant |
| Cache invalidation | Clearing stale cached state |
| Propagation latency | Delay in propagating revocation state across components |
| Session generation | State version preventing stale responses from restoring sessions |
| Deterministic test | Test yielding repeatable outcomes given identical inputs and clock |

Access token and refresh token testing must verify behavior at the right endpoints and components. The resource server decides whether to accept an access token; the token endpoint decides whether a refresh token retains permission to obtain new tokens; revocation and introspection synchronize state according to system capabilities. Test expiry separately from revocation, control time via a test clock, cover rotation/concurrency/caching, and verify via real requests. Only when old tokens are no longer accepted per published policy and clients cannot continue unauthorized refreshes is the token lifecycle thoroughly verified.
