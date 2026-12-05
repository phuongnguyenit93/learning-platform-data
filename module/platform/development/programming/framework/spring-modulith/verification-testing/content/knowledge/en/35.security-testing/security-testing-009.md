# Cleaning Up Tokens and Credentials After Tests

In the `SPRING_MODULITH_VERIFICATION_TESTING` module, a test may create a temporary account, OAuth client, access token, refresh token, or session to verify functionality in `identity`, `orders`, and related integrations. If those credentials remain usable after the test ends, subsequent tests can suffer state pollution; worse, active tokens in an IdP, Redis, or database can be unintentionally reused.

This lesson shows how to design a **create → use → revoke → verify → erase traces** lifecycle with JUnit 5 and Spring Modulith. The focus is ensuring test-created authentication data is handled properly even when assertions fail, events run asynchronously, or CI processes are interrupted.

## 1. Define "clean" using verifiable postconditions

Cleaning up tokens does not simply mean calling `SecurityContextHolder.clearContext()` or clearing Java variables. Three distinct questions must be answered:

1. **Are credentials still usable?** Refresh tokens, opaque tokens, or client secrets must be revoked or disabled through the product's actual mechanism.
2. **Does stored state still exist?** Test records in the DB, Redis keys, sessions, and sandbox IdP resources must be deleted or expired per defined policy.
3. **Was sensitive information exposed?** No raw tokens or client secrets remain in logs, test reports, snapshots, CI artifacts, or temporary files.

For example, a test creates OAuth client `it-client-a1` and refresh token `rt-a1`. The postcondition is met when `rt-a1` can no longer be exchanged for a new access token, the client is disabled, resources from run `a1` are inactive, and the system logged no raw secrets. Deleting a row in a token table without revoking the token on the identity provider (IdP) **is insufficient**, because the two sides may manage state independently.

Distinguish three operations:

- **Revoke:** alter state so the token or client can no longer be used; may retain an audit trail.
- **Purge:** remove test fixture data after verifying revocation; generally done only in isolated test environments.
- **Expire:** a TTL-based safety net, especially important if a CI worker is killed before teardown runs.

## 2. Choose cleanup matching the credential type

Not every "token" in JUnit corresponds to an active credential on a server.

| Object created in test | Where state lives | How to clean up |
| --- | --- | --- |
| `@WithMockUser`, `with(user(...))`, or `with(jwt())` in Spring Security Test | Simulated test authentication context | Clear security context if manually managed; **no real token to revoke** |
| Stored opaque access tokens, refresh tokens | DB, Redis, or token store | Revoke via application service; delete test-owned keys/rows when permitted |
| Self-contained JWT access tokens | Signed token, usually verified without DB lookup | Cannot "delete" issued JWTs; bound TTL, check denylist/token version if supported |
| OAuth client credentials or API keys | IdP, secret store, credential table | Disable/revoke keys, delete temp sandbox client, verify key no longer works |
| Session cookies | Server session or Spring Session store | Invalidate and remove test-created sessions; never wipe other users' sessions |
| Files holding keys, certificates, or tokens | Temp dirs, CI artifacts, volumes | Use lifecycle-managed temp resources, delete files, minimize sensitive writes |
| Shared Testcontainers DB/Redis across tests | Container lives across the suite | Clean up data by test ID; **never assume** container is destroyed after each test |

Understand JWTs accurately: if an API validates only signatures and `exp`, deleting a refresh token **does not immediately invalidate** already-issued JWT access tokens. If immediate revocation is required, the app needs extra mechanisms (`jti` denylist, token versioning, introspection, or appropriately short-lived sessions). Test docs must state which guarantee actually exists rather than asserting "revoked" while access tokens remain valid.

## 3. Create owned fixtures and run in a sandbox

Each test should generate a unique `runTag`, such as `cred-it-<UUID>`, and attach it to the client or token metadata where the domain allows. Use the tag to locate resources belonging strictly to the current run, especially when CI executes in parallel. Never use production clients, personal accounts, or one fixed credential shared across multiple tests.

```java
package example.shop.identity;

import java.util.UUID;

final class TestRunIds {
    private TestRunIds() {}

    static String newCredentialRunTag() {
        return "cred-it-" + UUID.randomUUID();
    }
}
```

Rules for using secrets in fixtures:

- Read client secrets only from CI secret stores or **sandbox** environment variables when tests require live integration; never commit passwords, refresh tokens, or private keys to the repository, YAML, or Markdown.
- When generating temporary secrets, use a cryptographically secure source like `SecureRandom`; avoid fixed passwords like `"test123"` in tests evaluating credential policies.
- Never log responses from token-issuing endpoints; mask `Authorization`, `Cookie`, `Set-Cookie`, `client_secret`, and bodies containing `access_token`/`refresh_token` when HTTP logging is enabled.
- Maintain an allow-list for sandbox URLs/tenants and fail fast if pointing to an unpermitted endpoint. Never rely on an environment name containing the word "test" as the sole proof that it is a sandbox.
- For `String` secrets, Java does not guarantee wiping every copy from memory; minimize retention time, avoid caching, and never write them to logs or artifacts.

Example checking an essential environment variable without printing the secret in error messages:

```java
static String requiredSandboxSecret() {
    String secret = System.getenv("SANDBOX_IDP_CLIENT_SECRET");
    if (secret == null || secret.isBlank()) {
        throw new IllegalStateException(
            "Missing SANDBOX_IDP_CLIENT_SECRET for isolated integration tests"
        );
    }
    return secret;
}
```

The environment variable above is for tests needing a real IdP connection. In-module tests with fakes or local token stores can generate temporary credentials themselves; do not force every unit test to depend on CI secrets.

## 4. Register cleanup immediately upon resource creation

Relying only on a delete call at the end of a `@Test` body is error-prone: an assertion can throw before execution reaches the delete line. JUnit 5 invokes `@AfterEach` after each test method under normal execution, yet cleanup must handle **multiple steps**: revoke tokens first, delete the client second, and keep running remaining steps if one throws.

A test-source-set helper can execute actions in reverse registration order (LIFO):

```java
package example.shop.identity;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

final class CleanupActions implements AutoCloseable {

    private final Deque<Runnable> actions = new ArrayDeque<>();

    void defer(Runnable action) {
        actions.push(Objects.requireNonNull(action));
    }

    @Override
    public void close() {
        RuntimeException firstFailure = null;

        while (!actions.isEmpty()) {
            try {
                actions.pop().run();
            } catch (RuntimeException exception) {
                if (firstFailure == null) {
                    firstFailure = exception;
                } else {
                    firstFailure.addSuppressed(exception);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
```

The most important usage pattern is **registering cleanup immediately after creating each resource**:

```java
UUID clientId = credentials.registerEphemeralClient(runTag);
cleanup.defer(() -> credentials.removeEphemeralClient(clientId));

var refreshToken = credentials.issueRefreshToken(clientId);
cleanup.defer(() -> credentials.revokeRefreshToken(refreshToken.id()));
```

When `close()` runs, the refresh token is revoked **before** the client is removed. Application-layer `revoke`/`delete` commands should be **idempotent**: calling them a second time on an already-revoked token or deleted client must not throw spurious errors. The helper tries every `Runnable` even if one throws a `RuntimeException`, while still propagating the failure to JUnit so CI does not report a false pass.

`@AfterEach` is not guaranteed to run if the JVM is killed, power fails, or the process is forcibly terminated; those cases require TTLs and backup orphan cleanup in the sandbox, covered in sections 8 and 10.

## 5. JUnit testing with `@ApplicationModuleTest`

Suppose the `identity` module exposes an application port managing credentials, where temporary client creation/removal methods are restricted to isolated test environments. This is an **illustrative contract**; in real projects, use the module's real service/repository and preserve production authorization and audit rules.

```java
package example.shop.identity;

import java.util.UUID;

public interface CredentialLifecycle {
    UUID registerEphemeralClient(String runTag);

    RefreshCredential issueRefreshToken(UUID clientId);

    boolean canExchangeRefreshToken(String rawRefreshToken);

    void revokeRefreshToken(UUID tokenId);

    long activeRefreshTokensForClient(UUID clientId);

    void removeEphemeralClient(UUID clientId);

    record RefreshCredential(UUID id, String value) {}
}
```

JUnit runs inside the `identity` module package so `@ApplicationModuleTest` bootstraps the containing module. The test creates credentials, checks usability before and after revocation, and guarantees cleanup even if mid-test assertions fail:

```java
package example.shop.identity;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.TestSecurityContextHolder;

@ApplicationModuleTest
class CredentialCleanupIT {

    @Autowired CredentialLifecycle credentials;

    private final CleanupActions cleanup = new CleanupActions();
    private final List<UUID> clientsCreated = new ArrayList<>();

    @Test
    void refreshTokenCannotBeUsedAfterRevocation() {
        String runTag = "cred-it-" + UUID.randomUUID();
        UUID clientId = credentials.registerEphemeralClient(runTag);
        clientsCreated.add(clientId);
        cleanup.defer(() -> credentials.removeEphemeralClient(clientId));

        var refresh = credentials.issueRefreshToken(clientId);
        cleanup.defer(() -> credentials.revokeRefreshToken(refresh.id()));

        assertThat(credentials.canExchangeRefreshToken(refresh.value()))
            .isTrue();

        credentials.revokeRefreshToken(refresh.id());

        assertThat(credentials.canExchangeRefreshToken(refresh.value()))
            .isFalse();
    }

    @AfterEach
    void revokeDeleteAndVerify() {
        try {
            cleanup.close();

            for (UUID clientId : clientsCreated) {
                assertThat(credentials.activeRefreshTokensForClient(clientId))
                    .isZero();
            }
        } finally {
            TestSecurityContextHolder.clearContext();
            SecurityContextHolder.clearContext();
        }
    }
}
```

Key points to read accurately in this example:

- `CredentialLifecycle` needs a **real implementation** bootstrapped in the test context; defining the interface does not create a bean. `canExchangeRefreshToken(...)` must verify usability against the real auth/token store mechanism, not return hardcoded fake results.
- `removeEphemeralClient` must delete only the client with the test tag and handle associated token rows per test policy; the token count query must still work after client deletion. Otherwise, run the verification check before purging.
- Register client removal immediately after client creation, and revocation immediately after token issuance. If `isTrue()` or `isFalse()` fails, JUnit still invokes `@AfterEach` per its normal lifecycle.
- Calling revoke in the test body proves **business behavior**; calling revoke in `@AfterEach` is **cleanup insurance**. Thus the service must handle repeated revocation gracefully.
- To verify real HTTP/token flows through a gateway, use `@SpringBootTest` and send requests through the filter chain. `@ApplicationModuleTest` suits credential lifecycles inside a module, but does not automatically load application-wide security or IdP configuration.

To keep tests independent, use isolated test DB fixtures and separate credentials per case. Never share one fixed `"integration-test"` client across concurrent test methods.

## 6. Test the cleanup mechanism itself when a step fails

Reliable cleanup must still delete the client even if revoking in the token store throws an error. You can test the standalone helper with JUnit without creating real tokens. Place this test in the test source set under the same package as `CleanupActions`:

```java
package example.shop.identity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.ArrayList;
import org.junit.jupiter.api.Test;

class CleanupActionsTest {

    @Test
    void stillDeletesClientWhenRevocationThrows() {
        var actions = new CleanupActions();
        var executed = new ArrayList<String>();

        actions.defer(() -> executed.add("delete-client"));
        actions.defer(() -> {
            executed.add("revoke-token");
            throw new IllegalStateException("token store unavailable");
        });

        assertThatThrownBy(actions::close)
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("token store unavailable");

        assertThat(executed)
            .containsExactly("revoke-token", "delete-client");
    }
}
```

The right outcome is that **both actions run, yet the test still fails**. If revocation fails and cleanup swallows the exception, CI reports green while the token might remain active.

In integration tests, you can also assert the postcondition `activeRefreshTokensForClient(clientId) == 0` after teardown. If the IdP or DB updates asynchronously, replace immediate assertions with a bounded wait check. Never commit a permanently failing `fail()` test to CI; use a mutation check on a temporary branch or helper unit tests like the one above to verify error paths.

Another failure mode occurs when a test creates a client on the server successfully but fails **before receiving the ID back**. `@AfterEach` does not know which resource to delete. Server-side tagging by run ID, TTLs on test clients, and a sandbox orphan-sweeper job are needed to handle that failure mode.

## 7. Scoped cleanup in databases, Redis, and session stores

In a dedicated test database, delete dependent rows first and then the client. If the schema supports `client_id` and `test_run_tag`, parameterized deletion looks like:

```sql
-- Illustrative fixture schema; adapt table/column names to your project.
DELETE FROM issued_refresh_token
WHERE client_id = :clientId
  AND test_run_tag = :runTag;

DELETE FROM oauth_client
WHERE id = :clientId
  AND test_run_tag = :runTag;
```

Placeholders `:clientId` and `:runTag` correspond to `NamedParameterJdbcTemplate` or driver parameter binding—**never** raw string concatenation. Wrap both operations in an appropriate transaction to avoid half-deleted state. If the product requires revoke/audit events prior to deletion, call the revocation application service **before** running the test-fixture purge step. Use direct SQL only when the DB is truly an isolated test database or test-owned fixture schema.

For Redis, namespace by run tag (e.g., `it:credential:<runTag>:<tokenId>`), set TTLs, and delete only the exact key list created by the test. Avoid `FLUSHALL`, deleting broad shared prefixes, or uncontrolled scans on shared Redis instances. With Spring Session, invalidate only the specific session created; never invalidate all sessions to make a test look clean.

Notes on transactions:

- `@Transactional` on a test typically rolls back only changes within the **test-managed transaction**. It does not delete resources in an IdP, Redis, or a standalone HTTP server.
- `@SpringBootTest(webEnvironment = RANDOM_PORT)` sends requests to the server on a separate thread; the JUnit thread's transaction **does not automatically wrap** transactions created by those HTTP requests.
- Message listeners, scheduled jobs, or async events may write to the DB in separate transactions. Wait for related work to finish and clean up using the exact owner ID.
- `@DirtiesContext` rebuilds or closes the Spring context, which **does not mean** tokens were revoked or external data was cleaned up.

If a test has rollback enabled yet needs a cleanup step to verify or remove data committed by async processing, run that step outside the rolled-back test transaction and target only resources tagged with the current run tag.

## 8. Tokens issued via events, async processing, and external IdPs

In Spring Modulith, events like `TokenIssued`, `ClientRotated`, or `RefreshTokenRevoked` may be handled by listeners after the transaction. If you delete the client the moment the publisher returns, an in-flight listener might recreate a token or write an orphaned row. The test sequence should be:

1. Trigger the module operation and wait for expected outcomes/events via `@ApplicationModuleTest`'s `Scenario` or a bounded wait in integration tests.
2. Revoke tokens or disable the client via the application service or IdP API.
3. Wait until the revoked state is confirmed by the system, especially when DB, cache, or IdP updates have latency.
4. Purge fixtures and assert zero active tokens remain for the client or run tag.

If the project uses Awaitility (an additional test dependency), verify async results with a bounded assertion rather than arbitrary `Thread.sleep(...)`:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;

// After sending the revoke request for clientId:
await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
    assertThat(credentials.activeRefreshTokensForClient(clientId)).isZero()
);
```

Timeouts must align with the test environment's SLA and allow tests to **fail clearly** if revocation never completes. Never retry infinitely, and never inflate timeouts just to mask synchronization bugs.

For out-of-process sandbox IdPs, record client/token IDs right after creation, call authenticated revoke/delete endpoints, and treat `404` from prior deletion as an idempotent success if the API contract permits. When the IdP rejects or times out, log only **non-sensitive IDs** and error codes for CI reporting—never write client secrets or refresh tokens to reports. Revoking a refresh token on an IdP generally **does not guarantee** invalidating previously issued JWT access tokens; verify your provider's exact semantics.

## 9. Clean up security contexts, temporary files, and test logs

Alongside server-side credentials, a test thread may hold a principal in `SecurityContextHolder` (ThreadLocal) or `TestSecurityContextHolder`. Spring Security Test manages lifecycles automatically for `@WithMockUser`, yet whenever tests set context manually, clear it in a `finally` block:

```java
import org.junit.jupiter.api.AfterEach;
import org.slf4j.MDC;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.TestSecurityContextHolder;

@AfterEach
void clearThreadLocalState() {
    try {
        TestSecurityContextHolder.clearContext();
        SecurityContextHolder.clearContext();
    } finally {
        MDC.clear(); // Needed only if the test writes data into MDC.
    }
}
```

This clears context only for the **current thread**. If tests spawn executors, async tasks, or custom threads, clear context inside each task via `try/finally`; clearing on the JUnit thread is no substitute. Never use `SecurityContextHolder.clearContext()` as proof that a refresh token on an IdP was revoked.

Leakage sources to audit during JUnit/CI runs:

- Avoid `andDo(print())` or raw request/response logging in token-exchange tests; configure redaction before emitting logs or artifacts.
- Use `@TempDir` for single-use test files; avoid writing private keys or raw tokens to disk. For resources outside `@TempDir`, delete them in teardown and restrict file permissions.
- Never include tokens in assertion messages, snapshots, test reports, or exception logs. Verify rejection via statuses/responses without printing the token value.
- If a test modifies system properties, static caches, or MDC, restore prior state; those objects can outlive tests and cause cross-test contamination.
- Under parallel JUnit execution, never share mutable token or client ID fields across tests; use independent run tags and per-test cleanup.

## 10. CI quality gates and hands-on cleanup verification

Run credential lifecycle tests alongside module and integration suites in the pipeline. `ApplicationModules.of(...).verify()` remains essential to block forbidden module dependencies, yet it **does not check** token revocation, session cleanup, or IdP client deletion. Quality gates need evidence at the right state layer.

| Scenario to test | Mandatory postcondition |
| --- | --- |
| Test succeeds after issuing a refresh token | Token can no longer exchange for new credentials; test client is inactive |
| Assertion throws mid-test | `@AfterEach` still executes revoke/delete per JUnit lifecycle |
| Revocation throws an exception | Subsequent cleanup steps still run, yet the test/job **fails** |
| Two CI jobs run concurrently | Job A's cleanup never deletes Job B's credentials |
| Event listener completes late | Zero active tokens or orphaned rows remain after awaiting events and teardown |
| JVM is terminated before `@AfterEach` | TTLs and sandbox janitor sweep orphan credentials by run tag/age |
| Tests write logs and artifacts | Contain no raw tokens, passwords, client secrets, or auth cookies |

**Hands-on exercise with clear pass criteria:**

1. In the `identity` module, provide a port or use the real application service to register an ephemeral client, issue a refresh token, revoke it, and delete the client; create at least two test cases with two distinct run tags.
2. Apply `CleanupActions` in `@AfterEach`. Add assertions that the token works before revocation and fails afterward; after cleanup, query active token count for the client and verify it equals `0`.
3. Run `CleanupActionsTest` from section 6 to confirm that when revocation fails, client deletion is still attempted and JUnit still reports failure.
4. Add an integration test against a real DB/Redis or sandbox IdP if your system uses them; verify resources are removed by run tag. Never use production databases or tenants.
5. In CI, require every cleanup exception to fail the job, confirm zero active fixtures remain for the run ID post-suite, and configure TTL-based orphan cleanup for killed processes.

A useful counter-check is temporarily removing the revoke call on a test branch: assertions on refresh token usability must fail. Then restore revoke. If the test stays green, it may only be checking bean presence or deleting the wrong data rather than verifying the security lifecycle.

**References:** [Spring Modulith – Integration Testing](https://docs.spring.io/spring-modulith/reference/testing.html), [Spring Security – Test support](https://docs.spring.io/spring-security/reference/servlet/test/index.html), [JUnit 5 – Test lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-annotations).
