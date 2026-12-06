# Testing Token Login, Renewal, Expiration, and Revocation

## 1. Why Test the Full Vault Token Lifecycle?

A Spring Boot application integrated with **HashiCorp Vault** may authenticate via Kubernetes ServiceAccount, AppRole, or JWT, receive a **Vault authentication token**, and then invoke `VaultTemplate`/`VaultOperations` to read KV secrets, encrypt via Transit, fetch dynamic database credentials, or interact with PKI. At startup everything may work fine; yet hours or minutes later, tokens expire, renewals fail, or tokens are revoked. If we only test "reading a secret succeeds", we do not know how the application reacts when access changes.

This lesson belongs to the **Testing** chapter of the **SPRING_VAULT** module and focuses on **testing token login, renewal, expiration, and revocation** in an isolated test environment. The goal is not merely checking an HTTP status code, but proving the application:

- Logs in with the **exact workload identity**, receiving a token with the expected policies and TTL.
- Renews the token when **permitted**, reads back the actual TTL, and does not assume tokens are always renewable.
- Detects **expired** tokens and avoids continuing to use stale tokens.
- Verifies **revoked** tokens can no longer be used; does not mistake Spring Vault's automatic re-login for the old token still being valid.
- Handles `403` errors from invalid tokens **distinctly** from missing-policy errors.
- Keeps all tests isolated with cleanup, never leaking Vault tokens, SecretIDs, or private keys into logs.

**Note:** this tests **Vault auth tokens**. TTLs of **Database dynamic secret leases**, **PKI certificates**, **response wrapping tokens**, and **KV versions** are separate concepts; you cannot use token test results to conclude that leases/secrets have expired or been revoked.

## 2. Concepts to Grasp Before Testing

### 2.1. Distinguishing auth methods, Vault tokens, and access permissions

A workload authenticates to Vault through an **auth method**. For example, AppRole uses `role_id` and `secret_id`; Kubernetes auth uses a ServiceAccount JWT. On successful login, Vault typically returns `auth.client_token` along with `auth.lease_duration`, `auth.renewable`, policies, and metadata.

~~~json
{
  "auth": {
    "client_token": "<VAULT_AUTH_TOKEN>",
    "accessor": "<TOKEN_ACCESSOR>",
    "policies": ["default", "orders-read"],
    "lease_duration": 60,
    "renewable": true
  }
}
~~~

This is an abbreviated example, **not a real token**. `lease_duration` inside `auth` of a login response pertains to the issued token's lifecycle. In contrast, a dynamic database credential's `lease_id` tracks the lease of **a dynamic secret**, which can have a different duration.

A token is a bearer credential: anyone holding a valid token value can exercise the permissions attached to it. Therefore, tests must keep tokens confidential—never log `client_token`, `secret_id`, or the `X-Vault-Token` header in logs, assertion messages, reports, or traces.

### 2.2. Token states and observable transitions

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Active: Workload login succeeds
    Unauthenticated --> Rejected: Invalid identity or auth role
    Active --> Renewed: Renewal accepted
    Renewed --> Active: Continue calling Vault
    Active --> Expired: TTL elapses
    Renewed --> Expired: Expires when unrenewable
    Active --> Revoked: Token revoked
    Renewed --> Revoked: Token revoked
    Expired --> Unauthenticated: Re-authenticate if permitted
    Revoked --> Unauthenticated: Re-authenticate if permitted
    Rejected --> Unauthenticated: Fix identity/configuration
~~~

`Active`, `Expired`, and `Revoked` are **explanatory labels in this lesson**, not required status enums in the Vault API. Once a token expires or is revoked, API calls made with **that exact token** are no longer permitted; the application may **log in again to obtain a new token** if workload credentials remain valid.

### 2.3. Service tokens, batch tokens, and renewability

To test renewal, choose a **service token** with `renewable=true` and an explicit TTL configuration. **Batch tokens** have different lifecycle properties—for example, they are not renewed like service tokens; do not use a batch token and conclude renewal code is broken. A token may be non-renewable or bounded by max TTL, explicit max TTL, policies, auth method, or parent state.

**Never assume a token can be renewed indefinitely:** a renew call can succeed and return a TTL shorter than the requested `increment`. Certain periodic/renewable tokens follow distinct rules and duration caps; tests must inspect actual metadata returned by Vault and use the exact token type under evaluation.

## 3. A Safe, Reproducible Test Environment

### 3.1. Fixture architecture

To avoid corrupting real tokens, use a **dedicated test Vault** (such as a test-harness-managed Vault container) with KV v2, a test-only AppRole, and least-privilege policies. Vault can run in dev mode **strictly in an isolated environment** on a test-only address; dev root tokens are never used outside tests.

~~~text
JUnit 5 / Spring Boot Test
          |
          | HTTPS when supported and appropriate in the environment
          v
    Vault test instance
      |-- auth/approle: orders-test
      |-- KV v2: secret/orders/config
      |-- policy: orders-test-read
      |-- disposable service tokens
          |
          v
Test verify: login -> lookup -> read -> renew -> expire/revoke
~~~

Separate test roles:

- **Fixture administrator:** used only during setup/teardown to create mounts, policies, AppRoles, test tokens, and clean up what tests created.
- **Workload under test:** logs in via AppRole/Kubernetes/JWT like a real service, authorized only to read one exact secret.
- **HTTP probe:** calls Vault using a **specific token** to check whether that token is still valid; never logs in automatically on the token's behalf.
- **Spring Vault client:** tests the application's session manager behavior, which may auto-renew or re-authenticate depending on configuration.

Never use the root token for the entire test and conclude a workload has proper permissions. Root tokens have permissions and TTL properties that do not represent application tokens.

### 3.2. Provisioning example in test Vault

Assume the test Vault is running and the fixture runner holds administrative permissions:

~~~bash
# In an isolated test environment. Enable only if mount does not yet exist.
vault secrets enable -path=secret -version=2 kv

# Harmless secret dedicated to this test.
vault kv put -mount=secret orders/config \
  testFlag=enabled

# Create HCL policy allowing the workload to read one exact path.
vault policy write orders-test-read - <<'HCL'
path "secret/data/orders/config" {
  capabilities = ["read"]
}
HCL

# AppRole auth method for fixtures.
vault auth enable approle

# AppRole tokens issued with short TTLs for testing.
vault write auth/approle/role/orders-test \
  token_policies=orders-test-read \
  token_type=service \
  token_ttl=30s \
  token_max_ttl=2m

# Read role_id and generate secret_id for the test;
# never push this output to public CI logs.
vault read auth/approle/role/orders-test/role-id
vault write -f auth/approle/role/orders-test/secret-id
~~~

Commands assume mounts/auth paths are unused; real fixtures need idempotency or a per-run namespace/mount. When Vault's `default` policy is attached, service tokens usually get appropriate self-lookup/renew/revoke permissions; if disabling the default policy, **explicitly grant permissions** for the self endpoints under test. AppRole SecretIDs must also respect `secret_id_ttl` and `secret_id_num_uses` if usage limits are configured.

To test token **expiration**, fixtures can issue a dedicated **short-lived, non-renewable service token** with a short TTL/explicit max TTL accepted by Vault. Do not rely on a non-expiring root token or a service token that Spring Vault auto-renews when testing expiry.

### 3.3. Isolation and cleanup principles

Each test needs a distinct run ID, and test tokens should be revoked upon completion even if assertions fail. With child tokens created under a parent, revoking the parent can affect child tokens; therefore **never share a revocable parent token across parallel tests**. If testing parent-child revocation cascades, build an isolated token tree dedicated to that test.

Fixtures should perform cleanup in `finally`, JUnit `@AfterEach`, or container shutdown; ensure cleanup errors do not mask the primary test failure. Never leave tokens alive longer than needed and do not orphan issued AppRole SecretIDs.

## 4. Scenario A: Login and Verifying Permissions of a New Token

### 4.1. Logging in with AppRole

HTTP example:

~~~http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "<ORDERS_TEST_ROLE_ID>",
  "secret_id": "<ORDERS_TEST_SECRET_ID>"
}
~~~

On success, verify the response **not only returns HTTP 200**, but also contains a non-empty `auth.client_token`, positive TTL, and policies matching the role. Never mistake a client token read from an old environment variable or stale cache for the result of this test login.

### 4.2. Looking up your own token

~~~http
GET /v1/auth/token/lookup-self
X-Vault-Token: <NEW_WORKLOAD_TOKEN>
~~~

Abbreviated data may look like:

~~~json
{
  "data": {
    "id": "<NEW_WORKLOAD_TOKEN>",
    "policies": ["default", "orders-test-read"],
    "ttl": 27,
    "renewable": true,
    "type": "service"
  }
}
~~~

**Never log the raw lookup-self response**, as `id` can contain the token value. For checks, extract only safe required fields such as `ttl` and policy set, and write assertions that do not print the entire object.

Then use the newly issued token to read `secret/data/orders/config`. Verify **allowed paths can be read** and **other paths are denied** (if present) to prove the policy applies accurately. A token can still be unexpired yet lack permission to read a path; that is an **authorization failure**, not an expired token.

### 4.3. Negative login cases

Additional tests:

| Input | Expectation |
| --- | --- |
| Wrong `role_id` | No valid client token issued |
| Wrong/expired/exhausted `secret_id` | Login fails |
| Valid credentials against wrong auth mount | Cannot log in through that mount |
| Token issued but policy lacks `read` on KV path | Login succeeds; KV read is denied |
| Vault unavailable | Infrastructure error; do not conflate with bad credentials |

Exact HTTP status codes can vary by auth method, Vault version, proxies, and input errors; tests should assert the **contract**: no token received on login failure, and no resource access when lacking permissions.

## 5. Scenario B: Renewing a Token Before Expiration

### 5.1. What is renewal?

**Renewal** prompts Vault to evaluate renewal eligibility and potentially extend the TTL of **the same token**. It is not a fresh login and usually does not alter the token's policies. Renewability depends on the token, auth method, max TTL, and policies.

Calling self-renew:

~~~http
POST /v1/auth/token/renew-self
X-Vault-Token: <RENEWABLE_WORKLOAD_TOKEN>
Content-Type: application/json

{
  "increment": "60s"
}
~~~

Abbreviated example response:

~~~json
{
  "auth": {
    "client_token": "<SAME_WORKLOAD_TOKEN>",
    "lease_duration": 60,
    "renewable": true
  }
}
~~~

These are illustrative values. Vault may return an actual TTL **shorter than 60 seconds**, or reject renewal. For a renewable service token, `auth.client_token` normally stays the same token, not a brand-new one.

### 5.2. Reliable assertions

A renewal test should:

1. Issue a `renewable=true` service token with a short TTL yet enough headroom to send requests.
2. Call `lookup-self` right before renewing to record `ttl`, `renewable`, and token identity.
3. Call `renew-self` with a valid increment.
4. Check the response is valid, token identity remains unchanged, and actual TTL is positive within configured bounds.
5. Call `lookup-self` and read KV using **that exact token** to confirm permissions remain intact post-renewal.
6. When proving renewal extended lifetime, check at a time **after the original token would have expired**, yet before the new actual TTL; read TTL from the response rather than assuming `increment` is guaranteed.

**Do not assert `ttlAfter > ttlBefore` unconditionally in every test:** network latency, TTL granularity, max TTL, and periodic token mechanics can keep the number from increasing as expected even when the API honors its contract. Prefer verifying that renewal was accepted, the TTL is valid, and the token remains usable across an intentional time window.

### 5.3. Failed renewal is mandatory to test

Include tests for tokens that are:

- `renewable=false`.
- Already expired or revoked.
- At max TTL limit and unable to extend as requested.
- Lacking `renew-self` endpoint permission (e.g., test token omitted default policy without an explicit replacement grant).
- Experiencing network failures or temporary Vault unavailability.

For these failures, **never** conclude "renewal succeeded" just because the request was sent; new state must rely on Vault's response and a lookup of the specific token.

## 6. Scenario C: Natural Token Expiration

### 6.1. Designing stable expiry tests

If using an auth client that automatically renews tokens, the token might **never expire during the test**. Dedicated expiry scenarios must therefore use a **non-renewable** test token or disable renewal so the exact token can be observed.

Administrative fixture example creating a test token:

~~~bash
# Only for use in an isolated test Vault.
# Token is printed to stdout: handle via secure channel, never push to CI logs.
vault token create \
  -policy=orders-test-read \
  -ttl=10s \
  -explicit-max-ttl=10s \
  -renewable=false
~~~

The resulting TTL also depends on Vault configuration. Tests must read the TTL returned by Vault to know the real validity window; if the environment disallows a short TTL as requested, adjust fixtures or skip with a clear reason instead of assuming lifetime is guaranteed to be 10 seconds.

### 6.2. Observing expiry on the exact same token

~~~mermaid
sequenceDiagram
    autonumber
    participant Test as JUnit test
    participant Vault as Vault
    Test->>Vault: Create non-renewable token, short TTL
    Vault-->>Test: T + actual TTL
    Test->>Vault: GET lookup-self with T
    Vault-->>Test: Currently valid
    Test->>Vault: GET KV with T
    Vault-->>Test: Test secret
    Note over Test,Vault: Bounded wait; Vault enforces expiry
    Test->>Vault: GET lookup-self with T
    Vault-->>Test: Token no longer valid
    Test->>Vault: GET KV with T
    Vault-->>Test: Access denied
~~~

Do not use a single `Thread.sleep(10000)` and assert expiration: token acquisition delay, clock skew, and scheduling make such tests flaky. Use **polling with a finite timeout** (e.g., Awaitility) and check state against a real Vault. Before polling, confirm the token is initially valid and `renewable=false` to avoid false positives.

Sketch example:

~~~java
// Fixture creates a non-renewable token and ensures a short actual TTL.
String token = testFixture.createShortNonRenewableServiceToken();

assertThat(tokenProbe.canReadKv(token)).isTrue();

await()
        .atMost(Duration.ofSeconds(30))
        .pollInterval(Duration.ofMillis(250))
        .until(() -> !tokenProbe.canLookupSelf(token));

assertThat(tokenProbe.canReadKv(token)).isFalse();
~~~

`testFixture` and `tokenProbe` are project-defined test helpers; `await()` comes from Awaitility, not Spring Vault. Implement `canReadKv()` to distinguish HTTP failures caused by invalid tokens from transport/proxy failures; **a dropped connection does not prove a token expired**.

### 6.3. Expiration does not automatically mint a new token

Token expiration causes requests using the old token to be rejected. If Spring Vault is configured with `LifecycleAwareSessionManager` and a still-valid `ClientAuthentication`, the application can **re-authenticate**. The new token is a distinct credential and must be verified separately.

If an AppRole SecretID has expired or exhausted its use count, **re-authentication can fail** even while Vault is healthy. Session recovery tests must therefore consider the lifecycle of the authentication source as well, not just the token's TTL.

## 7. Scenario D: On-Demand Token Revocation

### 7.1. Revoke-self

An appropriately authorized workload can proactively revoke **the exact token it is using**:

~~~http
POST /v1/auth/token/revoke-self
X-Vault-Token: <DISPOSABLE_WORKLOAD_TOKEN>
Content-Type: application/json

{}
~~~

Vault may return a success response **with no JSON body**; do not require a `revoked=true` field not promised by the API.

After successful revocation:

1. Calling `lookup-self` with **the exact revoked token** must no longer report a valid token.
2. Calling KV with **the same token** must be rejected.
3. Verify other tokens remain valid if they are not the revoked token or its descendants.
4. Record business state `REVOKED` only upon verified evidence, not merely because the revoke call was initiated.

### 7.2. Administrative revocation

During incidents or cleanup, an authorized admin can call `auth/token/revoke` with a token ID. Illustrative CLI command:

~~~bash
# Never pass real tokens on the command line in sensitive environments:
# shell history and process inspection can expose bearer credentials.
vault token revoke "<DISPOSABLE_TOKEN_ID>"
~~~

Use fixture/helper wrappers that protect tokens and grant minimal permissions in tests. Never accidentally revoke a root/admin token shared by other tests.

### 7.3. Parent-child relationships and blast radius

Vault maintains a **token tree** model for certain service tokens. Revoking a parent can affect child tokens and associated leases. When testing this behavior, use an **isolated** token tree and inspect each affected token; never revoke a parent shared across multiple tests or workloads.

**Do not equate revoking a Vault auth token with revoking every independent secret type:** leased dynamic secrets, child tokens, and Vault-managed objects follow their own lifecycle rules. An already-issued X.509 certificate is not automatically revoked in PKI merely because the token that called the issue API was revoked; certificate revocation requires its own process.

## 8. Common Trap: SessionManager Can Mask an Invalidated Token

This is the single most important nuance in Spring Vault token lifecycle tests.

### 8.1. Two distinct questions

**Question A:** "Is token T that I just revoked/expired still accepted?" You must call Vault with **exact token T**, without swapping tokens between requests.

**Question B:** "Can the Spring Vault application continue accessing Vault after its current token expires/is revoked?" Possibly **yes**, if the client/session manager performs re-authentication successfully.

A test that merely calls `vaultOperations.read("secret/data/orders/config")` after revoking a token and sees success **does not prove that old token is still valid**. Spring Vault may be using a brand-new token obtained via re-login, or a cached token from another session manager.

### 8.2. Separating a "raw token probe" from the "application client"

| Test Component | How is the token chosen? | Used to prove |
| --- | --- | --- |
| **Fixed-header HTTP probe** | Every request passes exact token T | Lookup, renew, expiry, and revocation of **token T** |
| **Spring Vault client with SessionManager** | Client obtains tokens via session lifecycle | Application recovery, auto login/renewal, and config effects |
| **Fixture admin** | Dedicated test admin token | Setup/teardown, creating roles/tokens, and cleanup |

You can use `RestClient` (Spring Framework 6.1+) as an HTTP probe passing explicit tokens without auto-login configured. On other Spring Framework versions, use `RestTemplate` or an equivalent HTTP client.

## 9. Java Example: Inspecting a Specific Token over HTTP

The Java 17+ sample below uses `RestClient` to call token endpoints directly. It **complements Spring Vault**, rather than replacing `VaultOperations` in applications. Its purpose is keeping the token under test fixed, preventing a session manager from silently replacing the token during failure verification.

~~~java
package com.example.vault.testing;

import java.util.Map;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class VaultTokenProbe {

    private final RestClient rest;

    public VaultTokenProbe(String vaultBaseUrl) {
        this.rest = RestClient.builder()
                .baseUrl(vaultBaseUrl)
                .build();
    }

    public JsonNode loginAppRole(String roleId, String secretId) {
        return Objects.requireNonNull(
                rest.post()
                        .uri("/v1/auth/approle/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .body(Map.of(
                                "role_id", roleId,
                                "secret_id", secretId))
                        .retrieve()
                        .body(JsonNode.class));
    }

    public JsonNode lookupSelf(String token) {
        return Objects.requireNonNull(
                rest.get()
                        .uri("/v1/auth/token/lookup-self")
                        .header("X-Vault-Token", token)
                        .retrieve()
                        .body(JsonNode.class));
    }

    public JsonNode renewSelf(String token, String increment) {
        return Objects.requireNonNull(
                rest.post()
                        .uri("/v1/auth/token/renew-self")
                        .header("X-Vault-Token", token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body(Map.of("increment", increment))
                        .retrieve()
                        .body(JsonNode.class));
    }

    public void revokeSelf(String token) {
        rest.post()
                .uri("/v1/auth/token/revoke-self")
                .header("X-Vault-Token", token)
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of())
                .retrieve()
                .toBodilessEntity();
    }

    public JsonNode readTestKv(String token) {
        return Objects.requireNonNull(
                rest.get()
                        .uri("/v1/secret/data/orders/config")
                        .header("X-Vault-Token", token)
                        .retrieve()
                        .body(JsonNode.class));
    }
}
~~~

This sample requires Jackson and a Spring Framework version with `RestClient`. In real TLS environments, configure the probe's HTTP client with the right truststore and hostname verification; never disable TLS verification "just to make tests pass". If using Vault Enterprise namespaces, send the environment's configured namespace header on requests. Protect `roleId`, `secretId`, and tokens inside the test process.

**Probe contract:**

- Extract the token in `loginAppRole()` from `response.path("auth").path("client_token").asText()` and assert it is non-blank.
- `lookupSelf()` returns metadata inside `response.path("data")`.
- `renewSelf()` returns `auth` data when renewal succeeds.
- `revokeSelf()` can succeed with no response body.
- For invalid tokens or missing policy permissions, `RestClient` normally throws `RestClientResponseException` on 4xx/5xx responses.
- An HTTP timeout/network error **is not proof of expiry or revocation**. Test helpers must separate I/O errors from HTTP responses returned by Vault.

### 9.1. Sample test: login → renew → revoke

~~~java
@Test
void appRoleTokenCanRenewThenCannotBeUsedAfterRevoke() {
    JsonNode login = probe.loginAppRole(
            fixture.roleId(), fixture.secretId());

    JsonNode auth = login.path("auth");
    String token = auth.path("client_token").asText();

    assertThat(token).isNotBlank();
    assertThat(auth.path("lease_duration").asInt()).isPositive();
    assertThat(auth.path("renewable").asBoolean()).isTrue();

    JsonNode before = probe.lookupSelf(token).path("data");
    assertThat(before.path("ttl").asInt()).isPositive();

    JsonNode renewed = probe.renewSelf(token, "30s").path("auth");
    assertThat(renewed.path("client_token").asText())
            .isEqualTo(token);
    assertThat(renewed.path("lease_duration").asInt())
            .isPositive();

    assertThat(probe.readTestKv(token)
            .path("data").path("data").path("testFlag").asText())
            .isEqualTo("enabled");

    probe.revokeSelf(token);

    assertThatThrownBy(() -> probe.lookupSelf(token))
            .isInstanceOf(
                    org.springframework.web.client.RestClientResponseException.class);
    assertThatThrownBy(() -> probe.readTestKv(token))
            .isInstanceOf(
                    org.springframework.web.client.RestClientResponseException.class);
}
~~~

This is a **test skeleton**, relying on `probe` and `fixture` providing the AppRole, policy, and test secret. `assertThat` and `assertThatThrownBy` come from AssertJ; `@Test` comes from JUnit 5. If the test role or token is non-renewable, use a renewal-dedicated fixture before running. For cleanup, revoke surviving tokens in `finally`/fixture teardown; note the example intentionally avoids printing the token in assertions.

To tighten "rejected after revoke", helpers can classify 403/permission denied from Vault vs. network errors and confirm the endpoint actually received the request rather than catching any arbitrary exception.

## 10. Testing Spring Vault SessionManager in an Application

### 10.1. Configuring workload authentication properly

An application can use a `ClientAuthentication` matching its auth method and a `SessionManager` to acquire/supply tokens. With lifecycle-aware configurations, `LifecycleAwareSessionManager` can handle renewal or re-authentication according to policy. Exact behavior depends on the Spring Vault/Spring Cloud Vault version, token type, and auth method.

In application tests, include distinct scenarios:

1. **Startup login:** no token yet; the first Vault call causes the client to log in with the right workload identity and read KV successfully.
2. **Token renewal:** renewable token; client maintains its session long enough for renewal to trigger—inspect real metrics/events rather than inferring from a successful read.
3. **Expiry without renewal:** client disables renewal or token is non-renewable; when the old token expires, verify re-login succeeds if the auth source remains valid.
4. **External token revocation:** fixture admin revokes the active token; verify the client reacts as configured (reauth, error, circuit breaker) without hiding failures if re-login fails.
5. **Invalidated auth source:** AppRole SecretID expired/exhausted, invalid Kubernetes JWT, or misbound auth role; reauth must fail and the application must never fall back to a root token.

When checking the old token, use the fixed probe. When checking application behavior, observe **when the client obtains a new token**, token renewal/reauth metrics, and subsequent API calls. Never claim a single passing `VaultOperations.read()` proves a specific session mechanism occurred.

### 10.2. Watch out for Spring Cloud Vault bootstrap

Spring Cloud Vault may read secrets **during bootstrap/config import** before business beans are instantiated. If a token is expired or Vault is unavailable, failures can occur during application context initialization rather than at runtime. Test both bootstrap and runtime according to your version and configuration style.

Do not set test token TTLs so short that slow context startup breaks tests; for expiry checks, issue a dedicated token for the probe. For session recovery checks, use an adequately long TTL, define an observation time window, and assert verified events.

## 11. Error Testing Matrix and Expected Outcomes

| Case | What to Observe | Common Misinterpretation |
| --- | --- | --- |
| Valid login | Token received, matching TTL/policies, KV read succeeds | Root token can also read so workload must have permissions |
| Wrong SecretID on login | No new token issued | Every network error means wrong SecretID |
| Valid token lacking policy | Lookup-self still succeeds; KV path denied | Token expired |
| Renewable token | Renewal accepted, TTL per response, token stays usable | Requested increment equals guaranteed actual TTL |
| Non-renewable token | Renewal yields no new lifetime | Vault always fails with the exact same HTTP code |
| Token past TTL | Probe with old token denied past Vault-recorded lifetime | SessionManager cannot re-authenticate |
| Revoked token | Probe with exact old token no longer permitted | Open TLS connection proves token is still valid |
| Parent token revoked | Related child tokens/leases affected per Vault semantics | Every independent token is revoked |
| Timeout during renew | Unclear whether Vault processed renewal | Renewal definitely failed or succeeded |
| Vault 5xx on login | Infrastructure error, bounded retry/backoff | Fixing policy will cure server errors |
| Successful session reauth | App client holds a valid new token | Old expired/revoked token still works |
| Vault disrupted at startup | Bootstrap handles failure per policy | All startup errors mean missing KV config |

Do not assert exact error message strings unless they are a guaranteed stable contract. You can check HTTP status codes or status classes, accounting for proxies and Vault versions.

## 12. Keeping Timing and Network Fault Tests Non-Flaky

### 12.1. Avoid relying on the test runner's wall clock

TTLs are managed by Vault. `lookup-self.data.ttl` returns seconds remaining at lookup time, not an immutable timestamp. Tests should:

- Poll token status **from Vault** with a finite timeout.
- Measure elapsed wait using a monotonic clock (`System.nanoTime()` or test utilities), rather than comparing test machine wall-clock time against `creation_time` to millisecond precision.
- Never rely on a single `Thread.sleep()` as proof of expiration.
- Avoid running renewal tests and expiry tests against **the same token** in two threads; one test can renew the token while the other waits for expiry.
- Keep test TTLs bounded, clean up tokens at test end, and prevent suite runtimes from ballooning.

### 12.2. Fault injection

In isolated integration tests, you can simulate:

- **DNS/network failure** during login, lookup, renew, or revoke.
- **HTTP 503/429** at a test proxy to verify bounded retries with backoff.
- **Timeout after Vault accepts renewal**; do not conclude renewal failed solely because Java lost the response.
- **Connection drop after sending revoke-self**; the token may already be revoked—use probe/admin to reconcile.
- **Vault restart**: distinguish dev environments (which may lose state due to non-persistent storage) from test environments with durable storage. Never use token loss on a dev restart to assume production Vault behaves identically.
- **Disconnecting active sessions**: verify requests *after* revocation/expiry, without claiming every request Vault already accepted earlier gets aborted mid-flight.

### 12.3. Tailored retry rules per operation

Never design a blanket "retry all 4xx":

- Wrong role/SecretID on login or 403 from policy: fix credentials/permissions; retrying identical input rarely helps.
- Renewal rejected due to non-renewable/max TTL: switch to reauth or report an error per app policy; never retry infinitely.
- Lookup of a revoked token: do not retry expecting the token to revive.
- Network/503 errors: backoff + jitter, retry budget, and deadline, while **reconciling lost-response cases**.
- Revoke after timeout: verify whether the token is still valid or already revoked before treating the operation as failed; never silently resume using the old token.

## 13. Auditing, Metrics, and Information Security in Tests

Token lifecycle tests can easily leak bearer credentials via assertions, CI output, or HTTP traffic recorders. Recommendations:

1. **Disable raw HTTP body/header logging:** especially `X-Vault-Token`, `auth.client_token`, `secret_id`, and `lookup-self` responses containing token IDs.
2. **Never use tokens as test names, correlation IDs, or metric labels.** Use random non-secret test run IDs.
3. **Protect CI artifacts:** test reports store only status, duration, and normalized error codes; never dump full fixture configs.
4. **Prevent overly broad privileges:** fixture admin strictly for setup/cleanup; workload tests hold only required policies.
5. **Clean up fixtures:** revoke surviving tokens, SecretIDs, and test leases/secrets; stop the test Vault environment.
6. **Inspect via Vault audit logs:** when enabled, verify sensitive fields are handled properly and restrict access to audit logs. Never expose audit logs containing sensitive data in public output.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `vault_login_attempt_total` | Count of workload login attempts by outcome |
| `vault_token_renew_success_total` | Count of confirmed successful renewals |
| `vault_token_renew_failure_total` | Count of failed renewals |
| `vault_token_reauth_total` | Count of session re-authentications |
| `vault_token_ttl_seconds_remaining` | Remaining TTL of the active token |
| `vault_auth_forbidden_total` | API failures due to auth/policy |
| `vault_token_lifecycle_latency_seconds` | Latency of login/lookup/renew/revoke |

These are **application metrics you can instrument yourself**, not a default list built into Spring Vault or Vault. Never place token IDs/accessors, per-credential usernames, or secret payloads into metric labels. Read/collect TTLs strictly under valid permissions without flooding Vault with extra requests solely for metrics.

## 14. Minimum CI Test Plan

A CI pipeline can be ordered as follows:

| Group | Environment | PASS Condition |
| --- | --- | --- |
| Response mapper unit tests | No real Vault needed | Parses auth/lookup/renew responses and exceptions properly |
| Integration login | Test Vault + test AppRole | Valid login returns token; invalid login returns none |
| Authorization | Test Vault + KV v2 | Matching policy reads successfully; missing policy is denied |
| Renewal | Renewable service token | Renewal confirmed and token stays valid |
| Expiration | Short-TTL, non-renewable test token | Old token denied past TTL via bounded polling |
| Revocation | Dedicated token per test | After revoke, probe with old token is denied |
| Session recovery | Spring Vault + test auth method | App client follows configured reauth/renew policy |
| Failure injection | Test Vault/proxy | Backoff, timeouts, and error classification behave properly |
| Cleanup | Fixture admin | No test tokens/leases remain outside allowed scope |

**Do not run destructive lifecycle tests in parallel against the same token or shared parent token.** To speed up suites, issue separate tokens and roles/SecretIDs per test, avoiding shared state that introduces execution-order dependencies.

### 14.1. Essential assertions

Examples of checks that prevent false positives:

- The token used for lookup/renew/revoke must be **the exact token newly issued for that test**.
- New and old tokens are tracked in test memory, never printed to logs.
- Before expiry/revocation, at least one operation must **succeed with the old token** to confirm the fixture is valid.
- After expiry/revocation, obtain **HTTP evidence from Vault** that the old token is no longer accepted; never treat DNS/connection failures as token invalidation.
- Successful login is not enough: verify **policies actually permit/deny** access on the exact KV path.
- Successful renewal is not enough: read actual TTL and verify the token remains valid rather than assuming the requested increment was granted.
- Successful re-authentication is not enough: prove the post-recovery token **differs from the old token** when the scenario requires rotation.

## 15. Hands-On Exercise: Completing a Token Lifecycle Suite

**Scenario:** `orders-api` runs on Kubernetes and uses Spring Vault to read `secret/data/orders/config`. The development team wants to prove the application suffers no interruption when tokens require renewal, while still blocking revoked tokens.

Practice in test Vault:

1. Create a KV v2 mount, test secret, read-only policy, and test AppRole as shown. If your environment has Kubernetes auth configured for testing, also add a login test using a test ServiceAccount JWT.
2. Use the probe to log in, inspect `auth.client_token`, TTL, and policies, then read KV with **that exact token**.
3. Issue a short-TTL renewable token; call `renew-self`, read back TTL, and verify the same token remains valid.
4. Issue a **non-renewable** token, confirm KV reads work initially, wait via bounded polling, and confirm the old token expires.
5. Issue a dedicated token for revocation; call `revoke-self`, then verify both lookup and KV reads with that token are denied.
6. Configure a Spring Vault client with an appropriate session manager; test renew/reauth behavior while using the probe to confirm the old token never becomes valid again.
7. Deliberately test a token lacking the KV policy to prove permission errors are distinct from token expiration.
8. Simulate Vault 503s and timeouts during renew/revoke; verify uncertain states are never reported as successes.
9. Record metrics for login, renew, reauth, and auth failures; verify zero tokens/SecretIDs appear in CI logs or test reports.
10. Clean up all test tokens, test roles, and the isolated Vault environment per ownership rules.

**Self-check questions:**

1. How does a Vault auth token differ from a dynamic database credential lease?
2. Why can an unexpired token still be rejected when reading KV?
3. Why is using the root token to test an AppRole workload off-target?
4. Why does requesting a 60-second renewal increment not guarantee a final TTL of exactly 60 seconds?
5. What kind of token must be configured to test expiry without auto-renewal masking it?
6. Why does `VaultOperations.read()` succeeding after revocation not prove the old token is still alive?
7. Why can a timeout during revocation not immediately be assumed as a failed revocation?
8. Why is bounded polling needed instead of a single fixed sleep?
9. What effect can revoking a parent token have on child tokens?
10. Which data fields must be excluded from logs, traces, and assertions?

## 16. Conclusion

Testing **Vault token login, renewal, expiration, and revocation** requires verifying the entire workload identity lifecycle rather than stopping at a single passing secret read. Login tests must verify the token, policies, and real permissions; renewal tests must confirm Vault-reported state/TTL; expiry/revocation tests must use the **exact old token**, capture Vault evidence, and distinguish lifecycle errors from infrastructure failures.

With **Spring Vault**, because `ClientAuthentication` and `SessionManager` automatically acquire or refresh tokens, tests should separate a **fixed token probe** from the **lifecycle-managed application client**. Combining an isolated test Vault, bounded polling/timeouts, fault injection, security-conscious auditing, and strict cleanup yields a reliable integration suite for KV, tokens/leases, and workloads using Transit, PKI, or database secrets.

**References:** [HashiCorp Vault Token API](https://developer.hashicorp.com/vault/api-docs/auth/token), [HashiCorp AppRole auth](https://developer.hashicorp.com/vault/docs/auth/approle), and [Spring Vault Reference](https://docs.spring.io/spring-vault/reference/). When implementing, cross-check self-endpoint permissions, token types, lifetime limits, and APIs against your exact Vault and Spring Vault versions.
