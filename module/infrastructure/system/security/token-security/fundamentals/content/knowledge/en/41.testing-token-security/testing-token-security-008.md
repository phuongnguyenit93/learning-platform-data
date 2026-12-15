# Testing Revoked Refresh Tokens

## 1. Context and Objectives

In OAuth 2.0, a **refresh token** allows a client to obtain a new access token when the current access token expires or needs renewal. Refresh tokens typically have a longer lifetime than access tokens and can sustain access across multiple token issuances. When a user logs out, revokes an application's consent, an administrator locks a session, or the system detects token theft, the authorization server must be able to **revoke the refresh token** and reject all subsequent uses according to policy.

Revoked refresh token testing verifies that:

- The client sends the revocation request to the right endpoint and authenticates appropriately.
- The authorization server marks the refresh token as revoked and stops minting access tokens from it.
- Token rotation, reuse detection, and token family revocation behave according to configuration.
- Previously issued access tokens are handled according to actual revocation policy.
- Revocation takes effect consistently across multiple nodes, caches, and resource servers.
- Tokens are never exposed in logs, traces, error responses, test reports, or test fixtures.

This lesson belongs to the **Testing token security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects trust models and token lifecycles, distinguishing JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuers, claims, scopes, audiences, storage, revocation, and defenses against token theft or replay.

After this lesson, learners will be able to:

1. Describe the refresh token lifecycle and where revocation sits.
2. Distinguish a successful revocation endpoint response from proof that the token can genuinely no longer be reused.
3. Write integration tests confirming a revoked refresh token cannot mint new access tokens.
4. Test token rotation, reuse detection, client binding, token families, and race conditions.
5. Evaluate how revocation affects already-issued access tokens, introspection caches, and multiple resource servers.
6. Design safe test data, cleanup, logging, and test reporting.

## 2. Distinguishing Refresh Tokens and Access Tokens

Refresh tokens and access tokens serve different purposes:

| Attribute | Access Token | Refresh Token |
| --- | --- | --- |
| Purpose | Access resource servers/APIs | Obtain new access tokens at the authorization server |
| Destination | Resource server with matching audience | Authorization server's token endpoint |
| Permissions | Scopes/audience for specific APIs | Authority to continue session/authorization grant per policy |
| Lifetime | Usually shorter | Usually longer, possibly with idle/absolute lifetimes |
| Format | JWT or opaque | Typically opaque; may use another format per issuer |
| Authorized holder | Issued client and hops permitted by policy | Issued OAuth client permitted to store/refresh tokens |
| Exposure risk | Attacker can call APIs until token expires/is revoked | Attacker can continuously mint new access tokens within the grant |

A refresh token is **not** a credential for calling business APIs. Never send a refresh token to the Orders API, Inventory API, or downstream services simply because it is also a token string. Resource servers generally accept only access tokens intended for themselves.

### 2.1. Basic Lifecycle

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server

    C->>AS: Authorization grant / token request
    AS-->>C: access_token + refresh_token
    C->>RS: API request + access_token
    RS-->>C: Resource response
    Note over C: access token expires
    C->>AS: grant_type=refresh_token + refresh_token
    AS->>AS: Validate token, client, grant, expiry, and state
    AS-->>C: New access_token (and new refresh_token if rotation)
    C->>RS: API request + new access_token
~~~

When a user logs out or the client must terminate access, the client can call the **revocation endpoint** per RFC 7009. Once a refresh token is revoked, subsequent refresh attempts must be rejected. If the system uses refresh token rotation, old tokens already exchanged for new ones must also stop being accepted.

## 3. Revocation Endpoint Under RFC 7009

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the authorization server to revoke a token. The client sends an HTTP POST with `application/x-www-form-urlencoded`; the primary parameter is `token`, and `token_type_hint` may indicate the token type.

Illustrative request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<refresh-token>&token_type_hint=refresh_token
~~~

This is an example; endpoint paths, client authentication methods, and supported policies depend on the authorization server. In real systems, the endpoint must be discovered/configured from a trusted issuer, using HTTPS and proper client authentication. Never pass tokens in URL query strings.

### 3.1. Meaning of the HTTP 200 Response

A crucial detail when writing tests: under RFC 7009, the authorization server returns **HTTP 200** even when the token was already revoked or is invalid/unrecognized. This design prevents the endpoint from becoming an oracle disclosing which tokens exist.

Consequently:

- HTTP 200 indicates the revocation request was processed per protocol.
- HTTP 200 **does not by itself prove** the submitted token was previously valid.
- The essential proof is that a subsequent attempt to use the refresh token fails to mint a new access token.
- When the authorization server cannot process the request due to a service error, it may return an infrastructure error such as 503; the client should handle retries per policy.

A test asserting only `status == 200` is incomplete. Tests must verify **post-revocation behavior** at the token endpoint.

### 3.2. Client Authentication and Token Type Hints

The revocation endpoint usually requires the client to authenticate per the OAuth server's mechanism. Tests should verify:

- A valid client can revoke tokens issued to that client per policy.
- A different client cannot revoke the current client's token when the server enforces client binding.
- Missing/invalid client authentication is handled properly.
- `token_type_hint=refresh_token` is sent accurately; if the hint is inaccurate, the server may still attempt to identify the token per its supported rules.
- Invalid/nonexistent tokens do not leak sensitive details in the response.

Do not assume every authorization server returns identical response bodies, error codes, or enforces identical authentication requirements. Tests must follow the contract and configuration of the issuer in use.

## 4. What to Verify After Revocation

A core test scenario consists of these steps:

1. Use a valid test client to obtain an access token and refresh token.
2. Call the resource server with the access token to confirm the initial token works.
3. Send the refresh token to the revocation endpoint with valid client authentication.
4. Check the revocation response per contract, typically HTTP 200.
5. Send the revoked refresh token to the token endpoint with `grant_type=refresh_token`.
6. Verify the authorization server rejects it, typically with OAuth error `invalid_grant`, and **issues no new access token**.
7. If rotation or token families are enabled, verify old tokens, new tokens, and reuse policies.

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant AS as Authorization Server
    participant RS as Resource Server

    T->>AS: Request tokens with test client
    AS-->>T: access_token A + refresh_token R1
    T->>RS: Call API with access_token A
    RS-->>T: 200 OK
    T->>AS: POST revoke token=R1
    AS-->>T: 200 OK
    T->>AS: POST token grant_type=refresh_token, token=R1
    AS->>AS: Detect R1 is revoked
    AS-->>T: invalid_grant
    Note over T,AS: No new access token is issued
~~~

The expected result of the refresh step is failure per the token endpoint's contract. Under OAuth 2.0, `invalid_grant` is commonly returned when a refresh token is invalid, expired, revoked, or unusable in the current grant. Do not check only HTTP 400; verify the error code and confirm no tokens appear in the response.

## 5. Distinguishing Refresh Token Revocation from Existing Access Tokens

Revoking a refresh token stops the client from using that token to mint new access tokens. This **does not automatically guarantee that every previously issued access token is immediately rejected** across all resource servers.

| How the Resource Server Verifies Access Tokens | Observable Impact After Refresh Token Revocation |
| --- | --- |
| Offline JWT verified solely via signature and `exp` | Issued JWTs may remain valid until `exp`, unless a denylist, grant/session version, or extra revocation check exists. |
| Opaque token via introspection | Authorization server may return `active=false` if related access tokens are also invalidated; introspection caches may introduce delay. |
| JWT with centralized session/grant status lookup | May reject early when the session/grant is revoked, depending on architecture and state-store availability. |
| Resource server with its own cache | May keep accepting stale results until cache entries expire or are invalidated. |

RFC 7009 describes revocation relationships between refresh tokens and access tokens tied to the same authorization grant; implementations must follow the RFC's requirements and the authorization server's contract. However, a resource server performing purely offline JWT verification does not automatically learn about revocation without a state distribution mechanism. Tests must therefore separate two assertions:

- **Assertion A:** the revoked refresh token cannot be used to obtain a new access token.
- **Assertion B:** old access tokens are no longer accepted by the resource server.

Include Assertion B only if the system has designed and configured a corresponding access-token revocation mechanism. If JWT access tokens are intentionally designed to live until expiration, the expected result may be that old access tokens remain accepted during their remaining lifetime while the refresh token is blocked.

## 6. Refresh Token Rotation and Reuse Detection

With **refresh token rotation**, every successful refresh issues a new refresh token and invalidates the old refresh token:

~~~mermaid
flowchart TD
    R1[Refresh token R1] -->|Successful refresh| A1[Access token A1]
    R1 -->|Rotation| R2[Refresh token R2]
    R2 -->|Successful refresh| A2[Access token A2]
    R2 -->|Rotation| R3[Refresh token R3]
    R1 -->|Reuse old R1| D[Reuse detection]
    D --> F[Revoke token family per policy]
~~~

Rotation limits the value of a stolen token: after R1 is successfully used, only R2 should remain with the client. If an attacker or an outdated client copy continues using R1, the authorization server can detect reuse and revoke the token family/grant per policy.

Not every system enables rotation or reuse detection. Tests must read the chosen configuration/contract; never assume reusing an old token automatically revokes the entire session on every provider.

### 6.1. Scenarios to Test

| Scenario | Expected Result When Rotation Is Enabled |
| --- | --- |
| First use of R1 | Refresh succeeds; receive new access token and R2. |
| Reusing R1 after rotation | Rejected; triggers reuse detection if supported by server. |
| Using R2 after R1 was replaced | Succeeds if R2 is still valid and unrevoked. |
| Revoking R2 | Refreshing with R2 is rejected. |
| Using R3 after token family was revoked due to reuse | Rejected if policy revokes the entire family. |
| Refresh token belonging to another client | Rejected per client binding. |

### 6.2. Testing Concurrency (Race Conditions)

Two concurrent requests using the same R1 can happen when two tabs, two threads, or two replicas refresh simultaneously. The system needs clear semantics:

- Under strict rotation, only one request may succeed; the other may be treated as reuse.
- Some systems support a brief grace period to handle network retries; in that case, test the exact grace window and rules for returning the new token.
- Clients should serialize refresh operations or coordinate so they do not accidentally send the same refresh token concurrently.

Never write race tests that rely solely on fixed sleeps hoping two requests collide. Use barriers/latches or test synchronization primitives to create reproducible contention; inspect both outcomes and the token family state afterward.

## 7. Designing Safe Test Fixtures and Data

A good integration test creates isolated tokens per test or test class, using a dedicated OAuth client and test resource server. Never use real user tokens, production accounts, or real client secrets.

Fixtures should manage:

| Data | How to Create and Use |
| --- | --- |
| OAuth client | Dedicated test client with minimal privileges; secret/keys injected from test environment. |
| User/test subject | Synthetic account or dedicated subject; grant only necessary scopes. |
| Refresh token | Obtained from authorization server during the test; kept in test runner memory when possible. |
| Access token | Obtained in the same grant; used to check API before/after revocation when scenario requires. |
| Revocation endpoint | Loaded from trusted issuer config/metadata; never guessed by arbitrary URL concatenation. |
| Token family/session reference | Store only non-sensitive reference IDs if provided by the server; never store raw tokens in reports. |
| Cleanup | Revoke fixture tokens/grants or delete fixture data after tests; cleanup must run even when assertions fail. |

If the authorization server cannot directly delete fixtures, use isolated test tenants/clients and short TTLs. Never include refresh tokens in exception messages or assertion failures; print only a non-secret test reference ID.

### 7.1. Isolation Between Tests

- Each test gets its own tokens so revocation in one test does not affect others.
- Do not run two tests in parallel operating on the same refresh token, except intentional race tests.
- Reset mock/stub state, clocks, and caches between tests.
- If sharing a test authorization server, namespace subjects/clients by run ID.
- Ensure cleanup is idempotent; revoking an already-revoked token must not break teardown.

## 8. Revoked Refresh Token Test Matrix

| ID | Scenario | Main Steps | Expected Result |
| --- | --- | --- | --- |
| RT-001 | Basic revocation | Obtain R1, revoke R1, refresh with R1 | Revocation endpoint processes request; refresh is rejected, no new token issued. |
| RT-002 | Re-submitting revoked token to endpoint | Revoke R1 a second time | Response does not disclose token status; per RFC typically still 200. |
| RT-003 | Nonexistent token | Send dummy token string to revoke | Does not reveal whether token exists; no tokens issued. |
| RT-004 | Expired token | Obtain short-lived token, wait/advance clock past expiry | Refresh is rejected; response contains no new credentials. |
| RT-005 | Wrong client | Use client B to refresh token issued to client A | Rejected per client binding. |
| RT-006 | Bad client auth at revoke | Send revoke with missing/invalid credentials | No unauthorized revocation; return auth error per contract. |
| RT-007 | Wrong token type hint | Hint mismatches token type | Server follows token identification rules; does not leak sensitive state. |
| RT-008 | Refresh token rotation | R1 refreshes successfully, yielding R2; retry R1 | R1 rejected/reuse detected per config. |
| RT-009 | Revoke latest token | Revoke R2, attempt refresh with R2 | Rejected, no follow-up token issued. |
| RT-010 | Reuse detection | Submit old R1 after rotation | Reuse detected; family revoked if policy specifies. |
| RT-011 | Two concurrent refreshes | Send two requests with the same R1 | Matches rotation/grace semantics; no uncontrolled split token families. |
| RT-012 | Old access token | Revoke refresh R1 then call API with access token A1 | Matches designed access-token revocation policy; do not infer from refresh failure. |
| RT-013 | Introspection after revoke | Revoke grant then introspect related access token | `active` reflects policy state; measure and record cache delay. |
| RT-014 | Multi-node | Revoke via node A, refresh via node B | Node B also rejects within committed sync latency. |
| RT-015 | Logout | Client logs out/revokes token | Refresh token cannot be reused; client cookies/sessions handled per application. |
| RT-016 | User disabled | Lock subject or revoke consent/grant | Refresh rejected per policy; audit records proper reason code. |
| RT-017 | Scope/resource changed | Grant permissions narrowed prior to refresh | New token does not retain revoked scopes/resources. |
| RT-018 | Log hygiene | Inspect logs, traces, APM, test output | No raw refresh tokens, access tokens, client secrets, or Authorization headers. |
| RT-019 | STS unavailable | Revocation endpoint times out/returns 5xx | Client does not falsely report confirmed logout/revocation; retries/displays status per policy. |
| RT-020 | Cleanup after failed test | Intentionally fail an assertion | Fixtures are still cleaned up or handled by safe cleanup routine. |

## 9. Manual HTTP Test Examples

The examples below use placeholders. Never copy real tokens into terminal history or shared documents.

### 9.1. Obtain Tokens in the Test Environment

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.test.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <test-client-auth>

grant_type=authorization_code&code=<one-time-test-code>&redirect_uri=https%3A%2F%2Fclient.test%2Fcallback
~~~

Suppose the response returns `refresh_token=R1` and `access_token=A1`. In automated tests, keep these values in memory and avoid printing them to console.

### 9.2. Revoke the Refresh Token

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.test.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <test-client-auth>

token=<R1>&token_type_hint=refresh_token
~~~

Under RFC 7009, an HTTP 200 response does not confirm whether R1 was previously valid. The next step proves active status.

### 9.3. Attempt to Refresh Using the Revoked Token

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.test.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <test-client-auth>

grant_type=refresh_token&refresh_token=<R1>
~~~

Expected result: the token endpoint returns the appropriate OAuth error, usually `invalid_grant`; the response contains no new `access_token`. Never accept a server returning HTTP 200 with new tokens from a revoked R1.

## 10. Java/JUnit Integration Test Examples

The snippet below is JUnit 5-style pseudocode. Helpers `testIssuer`, `tokenClient`, and `tokenResponse` represent the test suite's HTTP adapters; they are not standard Spring or OAuth APIs.

~~~java
class RefreshTokenRevocationIT {

    @Test
    void revokedRefreshTokenCannotMintAnotherAccessToken() {
        // Create a new grant in the test issuer without using production credentials.
        TokenResponse issued = testIssuer.issueTokensForTestClient();
        String refreshToken = issued.refreshToken();

        // Confirm the initial refresh token works.
        TokenResponse firstRefresh =
            tokenClient.refresh(issued.client(), refreshToken);
        assertThat(firstRefresh.accessToken()).isNotBlank();

        // If the issuer enables rotation, that refresh may issue a new refresh token.
        // The revoke scenario must revoke the test's current token.
        String currentRefresh = firstRefresh.refreshToken() != null
            ? firstRefresh.refreshToken()
            : refreshToken;

        RevocationResponse revoked =
            tokenClient.revoke(issued.client(), currentRefresh, "refresh_token");
        assertThat(revoked.httpStatus()).isEqualTo(200);

        // HTTP 200 at revoke endpoint is not enough; test subsequent usage.
        OAuthError error = tokenClient.refreshExpectingError(
            issued.client(), currentRefresh);
        assertThat(error.error()).isEqualTo("invalid_grant");
        assertThat(error.accessToken()).isNull();
    }
}
~~~

If you want to test immediate revocation of the initial refresh token, skip refreshing it first; simply issue → revoke → refresh. The example above performs an initial refresh to illustrate rotation and revoking the current token returned from that refresh. Adapt tests to the issuer's exact semantics.

### 10.1. Testing the Old Access Token Separately

~~~java
@Test
void refreshRevocationAndExistingAccessTokenHaveSeparateExpectations() {
    TokenResponse tokens = testIssuer.issueTokensForTestClient();

    tokenClient.revoke(tokens.client(), tokens.refreshToken(), "refresh_token");

    OAuthError refreshError =
        tokenClient.refreshExpectingError(tokens.client(), tokens.refreshToken());
    assertThat(refreshError.error()).isEqualTo("invalid_grant");

    // Expectation depends on how the resource server checks access token state.
    // Offline JWTs may remain valid until exp; opaque/introspection or denylist
    // may reject early per the system's revocation policy.
    ResourceResult oldAccessResult =
        resourceClient.callWithBearer(tokens.accessToken());
    assertThat(oldAccessResult.status())
        .isIn(testPolicy.expectedStatusesForPreviouslyIssuedAccessToken());
}
~~~

Do not leave a broad `isIn(...)` assertion in production test suites. Replace it with the exact expected status from your design: e.g., 200 if offline JWTs remain unexpired and accepted until `exp`, or 401 if access-token revocation is implemented. The purpose here is emphasizing that two separate contracts must be tested independently.

## 11. Distributed Testing, Caching, and State Consistency

Authorization servers often run multiple instances. Refresh tokens may reside in a database, cache, or token store; revocation may emit events so nodes update state. Tests must verify:

1. Revoking via node A then refreshing via node B: token must be rejected within the committed synchronization bound.
2. Token lookup caches or session states are properly invalidated; no node keeps accepting revoked tokens indefinitely.
3. When database replication or the event bus lags, the system acts fail-safely per policy; never assume a token is valid simply because a node has not yet seen an event.
4. Restarting a node does not resurrect revoked tokens because state only lived in memory.
5. Clock skew does not cause token expiration or revocation timestamps to be misinterpreted.

If the system allows a revocation propagation window, document the **SLO/maximum propagation delay** and test against that exact bound. Do not write tests expecting instantaneous synchronization if the architecture does not guarantee it; neither accept unbounded delays.

### 11.1. Introspection Cache at the Resource Server

For opaque access tokens, the resource server may cache introspection results. When a grant is revoked, stale `active=true` entries may keep allowing the access token until TTL expires. Tests should:

- Measure the time from revocation until introspection returns `active=false`.
- Measure the time from revocation until the resource server rejects requests.
- Test active invalidation mechanisms if present.
- Ensure TTL and latency align with risk requirements.

Never use cached introspection results as proof that a refresh token may still refresh. The two endpoints and credential types have distinct semantics.

## 12. Common Testing Mistakes

| Mistake | Why It Is Insufficient | Fix |
| --- | --- | --- |
| Asserting only that the revoke endpoint returns 200 | 200 can be returned even for invalid/nonexistent tokens | Attempt another refresh and confirm it is rejected. |
| Testing only expired tokens | Expiration differs from revocation | Use an unexpired token, explicitly revoke it, then attempt refresh. |
| Revoking an access token and assuming the refresh token is revoked | Confuses token types and grant relationships | Test each token separately against linkage policy. |
| Assuming old access tokens immediately become invalid | Offline JWTs may remain valid until `exp` | Verify actual revocation architecture and assert separately. |
| Reusing the same refresh token across tests | Tests interfere with each other, yielding flaky results | Mint fresh tokens for each test. |
| Ignoring token rotation | Tests old token without testing new token/family | Test R1 → R2, R1 reuse, R2 revocation, and family state. |
| Uncontrolled parallel execution | Random races cause flaky tests | Use barriers/latches and define concurrency semantics. |
| Printing tokens to console on failure | Credentials end up in CI logs | Redact tokens and log only test references. |
| Testing only a single node | Other nodes may keep accepting the token | Test multi-node, caching, restarts, and propagation. |
| Mocking the entire authorization server | Does not verify real revocation semantics | Include integration tests against a test/staging issuer alongside unit tests. |
| Cleanup skipped on assertion failure | Test data and tokens linger | Use `try/finally`, teardown hooks, or disposable tenants. |

## 13. Test Data Security and Operations

Refresh tokens are high-value credentials. Test suites must protect them like secrets:

- Use test/staging authorization servers, dedicated OAuth clients, and dedicated subjects.
- Never use production tokens or client secrets.
- Never place tokens in source code, version-controlled fixtures, command-line arguments prone to shell history logging, or test snapshots.
- Do not log HTTP bodies of token/revocation endpoints; configure proxies/APMs to scrub `Authorization`, `refresh_token`, `access_token`, and `token`.
- Never put tokens in assertion messages; use non-sensitive fixture IDs for correlation.
- Restrict CI artifact access and report retention periods.
- Revoke fixture tokens after tests; cleanup must be idempotent and warn if incomplete.
- When tests fail, avoid capturing requests/responses containing tokens in screenshots or bug reports.

If inspecting JWT contents, do so only in isolated tests with synthetic tokens and never persist raw token strings. For opaque refresh tokens, never try parsing tokens to infer state; test via endpoints and token-endpoint behavior.

## 14. Test Completion Checklist

- [ ] Tests generate an active refresh token from a dedicated test OAuth client.
- [ ] Tests confirm the token can initially refresh prior to revocation.
- [ ] Tests call the revocation endpoint over HTTPS with appropriate client authentication.
- [ ] Tests properly interpret RFC 7009 HTTP 200 without treating that status alone as sufficient proof.
- [ ] Tests attempt to refresh with the revoked token and verify no new access token is issued.
- [ ] Tests cover expired, wrong-client, nonexistent, and revoked refresh tokens.
- [ ] Tests cover rotation, reuse detection, token families, and concurrent refreshes if enabled.
- [ ] Tests verify previously issued access tokens per their own policy without conflating them with refresh tokens.
- [ ] Tests cover introspection caching, multi-node consistency, restarts, and revocation propagation delay.
- [ ] Tests confirm altered scopes/resources/consent are not re-issued against policy.
- [ ] Tests confirm no token leakage in logs, traces, APM, exceptions, reports, or CI artifacts.
- [ ] Tests clean up and isolate data across runs.

## 15. Conclusion and References

A **revoked refresh token** test is only complete when it proves a revoked token can no longer mint new access tokens. HTTP 200 from the revocation endpoint is a protocol acknowledgment, insufficient to conclude the token existed and was revoked. Verify refresh behavior post-revocation, verify rotation/reuse if enabled, and evaluate old access tokens against the resource server's real revocation mechanism.

It is critical to separate three states: **revoked refresh token**, **already-issued access token**, and **session/authorization grant**. They are related, yet you cannot assume every system updates them simultaneously or identically. Tests must match the issuer's contract, application policy, and committed consistency latency.

Relevant standards:

- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint, client authentication, and responses.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** refresh token grant and `invalid_grant` error handling.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using access tokens at resource servers.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking active state of opaque access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for refresh token protection, rotation, and reuse detection.
- **OpenID Connect Core:** login session and token context in OIDC systems.
