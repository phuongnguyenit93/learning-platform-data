# Organizing Fixtures, Clocks, and Post-Test Resource Cleanup

## Objectives and Real-World Context

In the **Spring Vault** module, Java applications use `VaultTemplate`/`VaultOperations` to work with HashiCorp Vault: reading KV secrets, authenticating via workload identities and Vault ACL policies, managing token and lease lifecycles, calling Transit encryption, or issuing PKI certificates. Integration testing these features is harder than testing pure Java services because **Vault holds state and several APIs issue time-bound resources**.

A test suite can pass in isolation yet fail when run concurrently: test A overwrites test B's secret; token expiration shifts by a few seconds on a CI machine; a prior test leaves behind a role or database user; or tests use the root token and miss missing permissions. Such bugs make test results untrustworthy.

This lesson belongs to the **Testing** chapter and focuses on three coordinated practices: **fixtures, clocks, and post-test cleanup**. The running example uses the `orders-api` service, KV v2 mount `itest`, an injected `Clock` for business logic, and Vault running in a test container.

After studying this lesson, you will:

1. Layer unit tests and integration tests so Vault starts only when verifying real Vault APIs.
2. Design synthetic, repeatable fixtures isolated by `runId`/`testId` with zero production secrets.
3. Inject `java.time.Clock` and use `Clock.fixed(...)` to test "expiring soon" branches deterministically without `Thread.sleep(...)`.
4. Distinguish **application-evaluated** time from TTLs/leases, token lifetimes, and `NotAfter` governed by Vault/PKI.
5. Track ownership and scope cleanup accurately for KV v2, tokens, leases, Transit keys, certificates, and external resources.
6. Handle failed cleanup or lost responses after resource issuance without accidentally deleting another test's resources.

## 1. Three Test Loops to Keep Separate

| Layer | Goal | Dependencies | Clock | Cleanup |
|---|---|---|---|---|
| **Unit tests** | Business decisions: whether to rotate, expired check, retry/state transitions | Mock/fake for `VaultOperations` or business port | `Clock.fixed`/`Clock.offset` | Creates no Vault resources |
| **Integration tests** | Exact KV v2 endpoints, policies, auth, Transit, lease APIs, response mapping | Real Vault in isolated Testcontainers/dev test | Real Vault clock; app may inject its own Clock | Delete fixtures, revoke leases/tokens, stop container |
| **End-to-end** | Whole-system behavior: database credentials, TLS/mTLS, broker, scheduler, Vault | Isolated Vault and external backends | Multiple real clocks and network latency | Clean up both Vault **and** external backend resources |

Do not equate a mock `VaultOperations` returning data with Vault KV v2 being properly configured or a policy permitting workload access. Conversely, there is no need to start Vault just to test `expiresAt.minus(safetyWindow)`.

Decisions to make **before creating fixtures**:

- Is the test verifying Vault APIs, Java time logic, or coordination between Vault and a real backend?
- Does each test independently own a path/token/role, or merely **read** shared suite-managed configuration?
- Which component cleans up resources: `@AfterEach`, `@AfterAll`, JUnit extensions, container lifecycle, or a dedicated operator?
- If the test crashes or CI disconnects before cleanup, what TTLs/quotas/namespaces/container teardowns protect the environment?
- Could error/timeout cases have allocated unconfirmed resources? Are enough IDs tracked to revoke the right objects?

## 2. Fixture Contract: Synthetic, Deterministic, and Owned

A **fixture** includes input data, required Vault preconditions, and expected application state. A solid fixture does more than "provide a secret to read": it specifies engine type, version, role, policy, returned data, TTL/clock, and cleanup ownership.

| Fixture Attribute | Example | Why Specify Explicitly |
|---|---|---|
| `suiteRunId` | `ci-24872` or UUID | Distinguishes two concurrent CI runs |
| `testId` | `read-kv-v2-success` | Binds resources to one specific test |
| Mount | `itest` (KV v2) | Avoids confusing KV v1 with `data/metadata` APIs |
| Logical path | `runs/<runId>/<testId>/webhook` | Avoids overwriting application `secret/orders` or other tests |
| Data | `signing-key=fixture-not-a-real-secret` | Purely synthetic values, never taken from production |
| Expected | `get()` returns exact fields, version, or 403 | Tests assert only contract-level outcomes |
| Clock | `2032-04-05T10:00:00Z` | Tests time logic with fixed anchors |
| Cleanup owner | Current test or fixture manager | Deletes only the exact resources created |

### Data design rules

1. **Use recognizable dummy values:** `fixture-not-a-real-secret`, host `db.example.test`, explicitly designated test card numbers; never enter customer data or copy real tokens.
2. **Let tests control paths:** e.g., `runs/<uuid>/webhook`; `UUID` isolates resources, while **expected values** stay fixed. Never use a UUID as an expected constant comparison value.
3. **Cover happy paths and failures:** existing path, missing field, wrong data type, deleted entry, missing policy, wrong KV v2 version, timeout.
4. **Freeze schemas:** document field names, serialization, and API versions; when schemas change, update fixtures/tests alongside business changes.
5. **Enforce setup ordering:** enable/mount engine first, create roles/policies before using restricted tokens, seed secrets before starting services; clean up in reverse order when needed.
6. **Never share mutable fixtures:** read-only data can be shared within a suite if immutable; tests that write, delete, or allocate dynamically must have distinct namespaces/paths/owners.

Example valid KV v2 payload at logical path `runs/<runId>/<testId>/webhook`:

```json
{
  "signing-key": "fixture-not-a-real-secret",
  "algorithm": "HMAC-SHA256",
  "enabled": true,
  "version": 1
}
```

A test checking a missing field should create **a separate entry lacking** `signing-key`. Never mutate a shared happy-path fixture and forget to restore it, as parallel tests will observe intermediate state.

### An auditable ownership diagram

```mermaid
flowchart TD
    S["JUnit suite / container"] --> M["Mount itest and shared config"]
    S --> A["Test A: runs/run-id/test-a"]
    S --> B["Test B: runs/run-id/test-b"]
    A --> A1["KV fixture A + isolated assertions A"]
    B --> B1["KV fixture B + isolated assertions B"]
    A1 --> X["Clean up A's exact path"]
    B1 --> Y["Clean up B's exact path"]
    X --> Z["Suite stops test container"]
    Y --> Z
```

The `itest` mount can be created **once at suite startup**; each test creates and cleans up only its own path. Never let one test delete the `itest` mount while other tests are still running.

## 3. Running an Isolated Vault with Testcontainers

Testcontainers provides `VaultContainer` to run Vault dev mode in Docker for integration tests. It supplies a Vault endpoint and test token, and supports `withInitCommand(...)` to bootstrap engines/configs. Docker must be ready locally or in CI.

Example Gradle dependencies (apply a Testcontainers BOM compatible with your library versions; **no need to hardcode versions on individual dependencies** when BOM-managed):

```groovy
dependencies {
    implementation 'org.springframework.vault:spring-vault-core'

    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation platform('org.testcontainers:testcontainers-bom:2.0.5')
    testImplementation 'org.testcontainers:testcontainers-vault'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
}

test {
    useJUnitPlatform()
}
```

Note that Testcontainers artifact/module coordinates changed across major releases: Testcontainers 2.x publishes the Vault module under `org.testcontainers:testcontainers-vault`; when using another BOM/version, consult documentation for that version. The Java package import remains `org.testcontainers.vault.VaultContainer`.

Java suite example using **one ephemeral container** and a dedicated KV v2 mount `itest`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.vault.VaultContainer;

import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Testcontainers
class VaultKvFixtureIT {

    // Token exists solely inside the test dev container; NEVER use in production.
    private static final String TEST_TOKEN = "vault-dev-test-only-token";

    @Container
    static final VaultContainer<?> VAULT =
        new VaultContainer<>("hashicorp/vault:1.19")
            .withVaultToken(TEST_TOKEN)
            .withInitCommand("secrets enable -path=itest -version=2 kv");

    private String path;

    @BeforeEach
    void seed() throws Exception {
        path = "runs/" + UUID.randomUUID() + "/webhook";
        var result = VAULT.execInContainer(
            "vault", "kv", "put", "-mount=itest", path,
            "signing-key=fixture-not-a-real-secret");
        assertEquals(0, result.getExitCode(), result.getStderr());
    }

    @Test
    void readsSeededKvV2() {
        VaultOperations vault = new VaultTemplate(
            VaultEndpoint.from(URI.create(VAULT.getHttpHostAddress())),
            new TokenAuthentication(TEST_TOKEN));

        VaultResponse response = vault.opsForKeyValue(
            "itest", KeyValueBackend.KV_2).get(path);

        assertNotNull(response);
        assertEquals("fixture-not-a-real-secret",
            response.getRequiredData().get("signing-key"));
    }

    @AfterEach
    void cleanOwnKvPath() throws Exception {
        if (path == null) {
            return;
        }
        // KV v2 metadata delete removes all versions at the EXACT owned path.
        var result = VAULT.execInContainer(
            "vault", "kv", "metadata", "delete", "-mount=itest", path);
        assertEquals(0, result.getExitCode(), result.getStderr());
    }
}
```

**Example scope:** Java 17+, Spring Vault supporting `opsForKeyValue(..., KV_2)`, working Docker/Testcontainers, and a Vault image version pinned per CI policy. Static `@Container` is started by Testcontainers before tests and stopped after the suite. Mount `itest` is created via `withInitCommand`; each `@BeforeEach` gets a unique path and `@AfterEach` deletes that exact path.

In this example, `TokenAuthentication` uses the **dev-container-only root token** to focus on verifying KV v2. To test **policies/auth**, issue a restricted token (or simulate real workload auth) and pass that token to `VaultTemplate`; root tokens can mask missing ACL bugs. `VaultEndpoint.from(URI)` uses the container's HTTP endpoint; **never** use plain HTTP or disable TLS verification on production clusters.

**Parallel execution note:** Testcontainers' JUnit Jupiter extension is documented primarily for sequential test execution; parallel execution of the extension is not guaranteed. Giving each test a distinct path prevents data collisions, yet **does not automatically prove** sharing the extension/container is safe under parallel tests. For parallelism, isolate containers per worker or validate infrastructure separately while bounding CI concurrency.

If fixture seeding fails halfway through, `@AfterEach` should still attempt to clean up any created path. KV v2 keys hold multiple versions; therefore `vault kv delete` only **soft-deletes** versions, whereas `vault kv metadata delete` erases **all versions and metadata** of the specified path. Deleting metadata destroys data: use it strictly on owned test paths inside isolated environments.

## 4. Injecting Clock for Repeatable Time-Based Tests

Many Spring Vault branches depend on time: preparing credential rotation before a lease's TTL runs out, warning "certificate expiring soon", bounding retries, or rejecting stale cached secrets. If services call `Instant.now()` or `System.currentTimeMillis()` directly and tests use `Thread.sleep(...)`, suites become slow and flaky under CI load.

**Decouple the time source from business logic**:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Services do not read system time directly; they accept `Clock` via constructor:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class RenewalWindow {

    private final Clock clock;
    private final Duration safetyWindow;

    public RenewalWindow(Clock clock, Duration safetyWindow) {
        if (safetyWindow.isNegative()) {
            throw new IllegalArgumentException("negative safety window");
        }
        this.clock = clock;
        this.safetyWindow = safetyWindow;
    }

    public boolean shouldRenew(Instant expiresAt) {
        // True right at the "expiresAt - safetyWindow" boundary.
        Instant renewFrom = expiresAt.minus(safetyWindow);
        return !clock.instant().isBefore(renewFrom);
    }
}
```

In real applications, you can declare a `RenewalWindow` bean or inject `Clock` and `safetyWindow` into business services directly. Deciding `shouldRenew` does not replace the renewal API: Vault can still reject renewal if the lease is non-renewable, the token lost permissions, or max TTL was reached.

### Boundary testing without sleeping

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RenewalWindowTest {

    private static final Instant EXPIRY =
        Instant.parse("2032-04-05T10:10:00Z");

    private boolean shouldRenewAt(String isoUtc) {
        Clock frozen = Clock.fixed(
            Instant.parse(isoUtc), ZoneOffset.UTC);
        return new RenewalWindow(
            frozen, Duration.ofMinutes(5)).shouldRenew(EXPIRY);
    }

    @Test
    void beforeSafetyWindow() {
        assertFalse(shouldRenewAt("2032-04-05T10:04:59Z"));
    }

    @Test
    void exactlyAtBoundary() {
        assertTrue(shouldRenewAt("2032-04-05T10:05:00Z"));
    }

    @Test
    void afterExpiry() {
        assertTrue(shouldRenewAt("2032-04-05T10:10:01Z"));
    }
}
```

The three tests run instantaneously and produce identical results regardless of machine timezone. `Clock.offset(...)` is also handy to simulate instants after a known anchor:

```java
Clock base = Clock.fixed(
    Instant.parse("2032-04-05T10:00:00Z"), ZoneOffset.UTC);
Clock tenMinutesLater = Clock.offset(base, Duration.ofMinutes(10));

assertEquals(Instant.parse("2032-04-05T10:10:00Z"),
             tenMinutesLater.instant());
```

Never alter the OS clock or mutate a global `static` variable for tests. Such hacks break parallel tests and corrupt TLS, thread schedulers, or the Java runtime itself.

### What may be mocked, and what may not?

| Time Source | Affected by `Clock.fixed`? | Proper Way to Test |
|---|---|---|
| Business logic using `clock.instant()` | **Yes** | Boundary unit tests with `Clock` |
| Application cache **designed** with the same `Clock` | Yes | Test hits/misses/expiry without sleeping |
| Scheduler retry timings using own clock/executor | Not by default | Inject scheduler/fake executor or test via events |
| Token/lease TTL computed by Vault server | **No** | Integration tests with real Vault, short TTLs, and bounded polling |
| `NotAfter` embedded in PKI certificate | **No** | Read `X509Certificate.getNotAfter()` and test app logic against that instant |
| Network, TLS handshake, Docker, database timings | **No** | Bounded timeouts/retries, observe real events |

**Critical warning:** Setting `Clock.fixed` in Java **does not make the Vault server expire leases or tokens any faster**. Even when `RenewalWindow` in a unit test says "time to renew", Vault still decides whether to accept `renew` using its own real clock and lease state.

### Boundaries, time zones, and clock skew

Use `Instant` and `Duration` for internal TTL/expiry tracking; convert to `ZoneId` only for user display. For example, "expiration date in Asia/Ho_Chi_Minh" is a display concern, while comparisons should rely on UTC instants. Also test `expiresAt == now`, `expiresAt - safetyWindow == now`, different time zones, a few seconds of clock skew, and negative TTLs if metadata is malformed.

For Vault-issued secrets, computing `Instant.now(clock).plusSeconds(leaseDuration)` when **receiving the response** is a client-side estimate; it is not guaranteed to match exact server expiration due to latency/clock skew. Use safety windows rather than making critical decisions on millisecond margins. When Vault provides explicit expiration timestamps, parse and interpret them per that API's contract.

## 5. Testing TTLs/Leases on Real Vault: Await Conditions, Never Fixed Sleeps

Integration tests for `SecretLeaseContainer`, `SessionManager`, dynamic database credentials, and revocation require **real Vault time**. A test using `Thread.sleep(2000)` and asserting the lease is definitely revoked after 2 seconds is flaky: server load, scheduler ticks, database backend latency, and TTL revocation processing all vary.

A better approach is **bounded polling** on observable state, for example:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.Duration;

// isKnownLeaseActive(leaseId) checks an existing lease;
// NEVER re-call database/creds/<role> to issue a new dynamic secret.
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertFalse(isKnownLeaseActive(leaseId)));
```

This is an **illustrative snippet** using Awaitility: `leaseId` and `isKnownLeaseActive` must be provided by the test suite, with permissions to look up the lease or query the test backend state. Lookup/revoke responses vary across plugins/versions; avoid helpers that treat any generic exception as proof of revocation when it could be HTTP 403 or a network error.

Without Awaitility, you can poll using a `System.nanoTime()` deadline and short sleeps inside **integration tests**, keeping it separate from business unit tests. Set an upper bound, pick sensible poll intervals, and retry only transient errors.

**Specifically for dynamic database secrets:** `GET /database/creds/<role>` **issues new credentials**. Never poll that endpoint to "check if the old user is still alive"; polling it creates extra users/leases. Look up the **known lease ID** or query the test database directly for that user/permissions.

## 6. Resource Registry: Record Resources Where Created

Fixtures are safe only if every created resource has a **pre-defined owner, ID, and cleanup action**. For KV v2, the owner is the path; for dynamic database secrets, `lease_id`; for service tokens, token/accessor; for PKI certificates, serial; for external resources, backend-assigned IDs.

| Resource Created in Tests | Identifier to Retain | Appropriate Cleanup | Warning |
|---|---|---|---|
| KV v2 fixture | Mount and isolated path | `vault kv metadata delete -mount=itest <owned-path>` or metadata API | Deletes all versions; only on test-created paths |
| KV v1 fixture | Mount and isolated path | `vault kv delete` by path | No KV v2-style version history |
| Transit test key | Mount and isolated key name | Delete key only if permitted and guaranteed unshared | Transit keys may disallow deletion by default; never delete shared keys |
| Child **service token** | Secret token ID or controlled accessor | Revoke **exact token/accessor** | Revoking parent may cascade to child tokens and leases |
| Dynamic database credential | `lease_id` and owner/job | Revoke exact lease after closing consumer | Backend may delay/fail revocation on error |
| PKI leaf certificate | Serial/issuer | Revoke per policy or let expire in isolated environment | Lost private keys cannot be "retrieved" |
| External test DB user | DB username/role or ID | Verify resource was revoked by Vault/backend | Stopping Vault container does not prove user vanished from external DB |
| Container/port/network | Testcontainers resource ID | Testcontainers `@Container`/try-with-resources | Account for CI crashes or container reuse |

### Reverse-order cleanup principle

When tests create multiple dependent resources, clean up **consumers before providers**:

1. Stop submitting new test requests/jobs; wait for in-flight credential operations to finish.
2. Close DataSources, connection pools, listeners, or HTTP clients using the credentials.
3. Revoke **instance/test leases** and test-created child tokens using an appropriately authorized token.
4. Delete **test-owned** KV paths/roles/Transit keys when cleanup is genuinely required in an isolated environment.
5. Stop Vault/Testcontainers last so cleanup commands still have an authenticated endpoint.

Never revoke the login/root token needed for cleanup before cleanup completes. Never delete a shared mount while other tests still use it.

```mermaid
flowchart TD
    A["Test creates fixture"] --> B["Record owner + resource ID"]
    B --> C["Execute use case and assertions"]
    C --> D["Stop consumer / close connection pool"]
    D --> E{"Known revocation ID available?"}
    E -->|Yes| F["Revoke exact lease/token/serial"]
    E -->|No| G["Record UNKNOWN state for reconciliation"]
    F --> H["Delete test-owned KV path"]
    G --> H
    H --> I["Stop test container"]
```

**Why track resources immediately upon creation?** Because failures can occur on the very next line. If credential issuance returns a `lease_id` and a subsequent assertion fails, `@AfterEach`/`finally` still needs to know which lease to revoke. If the response is lost after Vault allocated the resource, you cannot guess `lease_id`; mark state unknown and reconcile rather than calling the issuance endpoint again for a "replacement ID".

### LIFO-style cleanup registry

When a test creates **multiple** resources, record each cleanup action right after its setup step succeeds. A **last-in-first-out (LIFO)** registry tears down dependent resources in reverse creation order.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class TestResourceRegistry implements AutoCloseable {

    @FunctionalInterface
    public interface CheckedCleanup {
        void run() throws Exception;
    }

    private final Deque<CheckedCleanup> actions = new ArrayDeque<>();

    public void onCleanup(CheckedCleanup action) {
        actions.push(action);
    }

    @Override
    public void close() throws Exception {
        Exception first = null;

        while (!actions.isEmpty()) {
            try {
                actions.pop().run();
            } catch (Exception ex) {
                // Even if one cleanup fails, keep cleaning other resources.
                if (first == null) {
                    first = ex;
                } else {
                    first.addSuppressed(ex);
                }
            }
        }

        if (first != null) {
            throw first; // Fail test loudly if any cleanup failed.
        }
    }
}
```

Usage example in a test (excerpt; `vault` is `VaultOperations` with appropriate permissions and `path` is within test scope):

```java
try (TestResourceRegistry resources = new TestResourceRegistry()) {
    // KV fixture seeded at test-owned path.
    // Register cleanup IMMEDIATELY after setup succeeds.
    resources.onCleanup(() -> {
        vault.delete("itest/metadata/" + path);
    });

    // If the test also acquires a dynamic lease:
    // VaultResponse issued = vault.read("database/creds/orders-test");
    // String leaseId = issued.getLeaseId();
    // if (leaseId != null) {
    //     resources.onCleanup(() ->
    //         vault.write("sys/leases/revoke",
    //             Map.of("lease_id", leaseId)));
    // }

    // Run assertions. Upon exiting try (even on test failure),
    // registry invokes cleanups in reverse order.
}
```

In this snippet, `vault.delete("itest/metadata/" + path)` makes a **direct HTTP DELETE to the KV v2 metadata endpoint**, unlike `opsForKeyValue(...).delete(path)`, which does not guarantee permanently erasing all versions. Use only when the test token has `delete` permission on `itest/metadata/...` or via an organization-approved fixture-admin. Never grant metadata deletion permissions to production workloads merely for test convenience.

In real applications, when creating a connection pool from issued credentials, **register lease cleanup first, and register closing the connection pool second**; thanks to LIFO, the pool closes before the lease is revoked. The registry only solves cases where **the application received the ID**. If token/credential issuance timed out and lost the response, the registry has no ID to revoke; record `UNKNOWN` status and hand off to reconciliation instead of minting a second lease.

Some tests may **destroy the entire container** as a final backstop. That is an additional cleanup layer, not a substitute for a registry when containers interact with external databases/cloud credentials or run against persistent test Vault clusters.

## 7. Testing Authorization and Authentication with Dedicated Fixtures

Never run all assertions with the dev Vault **root token**. Root tokens bypass ACL restrictions, letting `GET KV` tests pass even when the real workload lacks read permissions.

To test `orders-api` policies, the fixture-admin creates a narrow policy, such as for **one** specific path:

```hcl
path "itest/data/runs/run-42/read-webhook" {
  capabilities = ["read"]
}
```

Then create a short-TTL service token with that policy and **without** the root policy. Tests use that restricted token to:

1. Read `itest/data/runs/run-42/read-webhook` and receive a successful response.
2. Call `vault.write`/`kv.put` on the same path and assert rejection due to missing `create`/`update`.
3. Read `itest/data/runs/run-42/another-webhook` and assert rejection because it lies outside the ACL.
4. Test an expired or revoked token to confirm the app classifies auth errors instead of retrying forever.

Here `run-42` is an illustrative name; in CI, parameterize paths/policies by `runId` or isolate mounts/namespaces for the suite. Use the fixture-admin to create policies/roles and tokens, then inject the **restricted token** into the test's `VaultTemplate`. Never let controllers or application services fall back to a root token to bypass permissions.

For cleanup, record the token ID or **service token accessor** when available, then revoke that exact token via fixture-admin. Token accessors are not direct login credentials, yet can look up/revoke tokens if the caller has permission; keep them out of public logs. For batch tokens, management capabilities differ from service tokens: do not build every test assuming token accessors exist.

### Testing the workload's real auth mechanism

If production uses Kubernetes Auth or AppRole, tests using `TokenAuthentication` prove endpoints and policies only **after a token has been obtained**. They **do not** verify that the Vault auth role binds the right ServiceAccount/namespace or that AppRole `role_id/secret_id` distribution and login work. Add a dedicated integration/end-to-end test group for your active auth method.

With Spring Cloud Vault, properties like `spring.cloud.vault.uri`, `authentication`, and `token` can be supplied to the test profile; if the app uses `spring.config.import=vault://`, **Config Data bootstrap timing** matters. Do not assume `@DynamicPropertySource` always configures Vault ahead of every import phase; choose an initialization strategy matching your Spring Boot/Spring Cloud Vault version, or instantiate a test `VaultOperations` bean directly as shown earlier.

## 8. Engine-Specific Fixtures and Test Cases

Not every engine shares the same data lifecycle. A well-structured suite organizes fixtures around resource semantics and required permissions:

### KV v2: versioning and delete permissions

- Test latest and explicit versions via `VaultVersionedKeyValueOperations` when verifying versions/CAS.
- Assert `get(path) == null` after delete/soft-delete where applicable, without confusing it with **permanently destroyed data**.
- For metadata tests, distinguish `data/<path>` from `metadata/<path>`. `read` on data paths does not grant `delete` on metadata.
- If a test expects versions to increment with each `put`, give it a **unique path**; sharing paths makes version numbers depend on prior test order.

### Transit: assert properties, never guess ciphertext

- Create a suite-dedicated Transit key (e.g., `itest-orders-key`) once at bootstrap.
- Verify `encrypt → decrypt` recovers exact original bytes, `rewrap` preserves decryptability, and roles/policies reject disallowed operations.
- **Never hardcode ciphertext** or assert encrypting identical plaintext always yields the same string; standard Vault encryption produces distinct outputs across calls.
- Never delete a Transit key used by other tests; in ephemeral containers, container teardown can act as the suite's key cleanup boundary.

### Dynamic database credentials: leases and real backends

- Test end-to-end only when a dedicated test database and valid Vault Database engine role/connection exist.
- Record `lease_id` and issued username immediately upon receiving the response; **never log passwords** to logs/test reports.
- Execute expected DB operations, close the pool/connections, then revoke the exact lease. Verify state at the test database through a reliable mechanism.
- Never re-call `GET database/creds/<role>` just to inspect an old credential, because each call can create **a brand-new credential**.
- If backend revocation fails, surface test failure/pending cleanup; TTL expiration does not always guarantee instant user removal from the DB.

### Tokens and leases: ownership, TTLs, and uncertain outcomes

- For test-minted tokens, use test roles and short TTLs; track IDs/accessors in a controlled registry.
- Test `lookup`/`renew` on the **exact known token/lease**, avoiding `token/create` calls to "get another one like last time".
- For timeouts after an issuance request, mark outcomes unconfirmed; fault-injection tests must prove no automatic retry causes duplicate issuance.
- Never revoke a shared **parent token** to clean up one child token; doing so cascades to other children and dependent leases.

### PKI: certificates and private keys

- Use a suite-dedicated root/intermediate CA; test roles restrict dummy DNS domains like `svc.example.test` and short TTLs.
- Inspect CN/SAN, chain, EKU, `NotBefore`/`NotAfter`, and real handshakes when testing TLS, rather than merely asserting "PEM exists".
- Private keys returned from `issue` are secrets: never attach responses/PEMs to assertion messages, snapshot tests, or CI artifacts.
- If a test issues a certificate and needs revocation, track the exact serial with sufficient policy permissions; `@AfterEach` cannot "revoke" an X.509 certificate simply by deleting a local file.
- Use `Clock.fixed` for application "expiring soon" branches, while knowing it **does not** alter the CA-signed `NotAfter`.

### Enterprise Transform/engines

To test `VaultTransformOperations`, run integration tests strictly against **Vault Enterprise/HCP with Transform entitlement**. OSS Vault in Testcontainers cannot be mocked as FPE/tokenization and claimed as an engine test. In unit tests, fake ports or mocks test application logic only; conditional test groups require licensed environments.

## 9. Parallel Suites, CI, and Reproducing Failures

Parallelizability has **two independent layers**: data isolation and test-tooling lifecycles. `runId` prevents data overwrites, yet using one Vault container with a stateful extension lacking parallel support can still fail on startup/teardown or shared Spring application contexts.

Operational rules:

1. **Isolated CI runs:** each job gets its own container or job-scoped Vault namespace/mount. Never accidentally point to production clusters through a missing environment variable.
2. **Isolated test IDs:** each test writes UUID-scoped KV paths; dynamic leases, tokens, and certs have clear owners; tests needing custom role configs use distinct names or separate containers.
3. **Testcontainers JUnit extension:** if parallel safety for your version is unverified, run `@Testcontainers` tests sequentially; scale out across **multiple CI workers** with independent containers rather than sharing one container inside one JVM.
4. **Time anchors:** unit tests use `Clock.fixed` and UTC; integration tests use deadlines and polling, avoiding exact-second assertions.
5. **Reproducibility:** record test class, scenario, `runId`, Vault image/Spring Vault/Testcontainers versions, and normalized exceptions; never record real secrets.
6. **CI retries:** if pipelines allow re-running failed tests, each retry needs a fresh fixture scope and cleanup for leftover resources from the failed attempt. Retrying tests does not fix resource leaks by itself.

### When a test passes alone but fails in the suite

| Symptom | Common Cause | Fix |
|---|---|---|
| Unexpected KV version | Multiple tests share one path | Separate paths via `runId`/`testId`, initialize fresh state |
| Random 403s | Token revoked by another test or TTL expired | Dedicated tokens, adequate TTLs, never revoke shared parent |
| Timeouts differ between local and CI | Fixed `Thread.sleep`, slow Vault/backend | Fake `Clock` in unit tests; deadline polling in integration tests |
| DB users survive after tests | Cleanup skipped or backend revoke failed | Registry + backend state assertions + reconciler |
| Suite reports secret pre-exists | Reused container or colliding paths | Disable unintended reuse; scope paths and clean up |
| Mock tests pass, production fails reading Vault | Wrong mount, KV version, or real policy | Integration tests with workload token and real test mount |
| Deleted KV still shows metadata/versions | KV v2 soft-delete | Clean up test-scoped metadata when truly needed |
| Test creates two dynamic credentials | Retried an allocating endpoint | Disable auto-retry and record indeterminate state |

## 10. Test Matrix and Completion Criteria

| Axis | Minimum Test | What to Verify |
|---|---|---|
| Valid KV fixture | Seed an isolated path, call `get` | Returns exact fields and types |
| Missing/invalid KV data | Missing `signing-key`, wrong type, or absent path | Service fails cleanly; never falls back to default secrets |
| KV versioning | Write two versions to **one isolated path** | Reads expected version; metadata cleanup works |
| Authorization | Read-only token attempts writes/other paths | HTTP 403 on unauthorized operations |
| Clock before boundary | `now < expiry - safetyWindow` | Rotation not requested yet |
| Clock at boundary | `now == expiry - safetyWindow` | Triggers rotation rule |
| Clock past expiry | `now > expiry` | Expired credentials rejected per policy |
| Real lease | Issue credential via test Vault with `lease_id` | Renew/revoke verified against policy and backend |
| Fault during issuance | Vault processes request but response lost | No duplicate-issuance retry; records `UNKNOWN`/reconciles |
| Cleanup on assertion failure | Deliberately fail an assertion post-setup | `@AfterEach`/`finally` still cleans up tracked path/lease |
| Cleanup when Vault fails | Revoke times out or returns 403 | Test reports cleanup error; never claims cleanup succeeded |
| Parallel/CI runs | Two runs with distinct `runId` | Zero data collisions and no unsupported shared lifecycle |
| PKI/Transit | Round-trip/chain and permissions | Assert crypto contracts; never snapshot secrets/keys |

**Completion criterion:** Tests can be re-run in a clean environment producing identical business outcomes; dummy data is seeded accurately and cleaned up within scope; time branches never rely on fixed sleeps; single failures never lose resource tracking; and reports leak zero credentials.

### Fault-injection exercise: cleanup still runs when tests fail

In a lab, write a test that creates a KV path and deliberately throws `AssertionError` after seeding. JUnit `@AfterEach` still runs on normal test failures, deleting the path. Next, make Vault unavailable **before cleanup**: the test must report that cleanup could not be verified rather than failing silently. When a process receives `SIGKILL` or a CI node loses power, JUnit callbacks may **not** run; container teardown/TTLs and reconciliation jobs in shared environments must cover those cases.

Never treat "waiting for the container to stop" as proof that a database user in an **external database outside the container** was revoked. An ephemeral Vault container can vanish while credentials issued externally still require independent revocation/cleanup.

## 11. Checklist for Test Authors

1. **Fixtures:** purely synthetic values, explicit expected contract and owner; isolated paths/IDs per write test.
2. **Versions/config:** document KV v2, mounts, policies, TTLs, Vault image version, and engine settings.
3. **Auth:** set up with fixture-admin; test business flows using workload-scoped tokens.
4. **Clock:** inject `Clock`, use UTC/`Instant`, test exact boundaries; never alter the system clock.
5. **Real TTLs:** test with real Vault and deadline polling; never expect `Clock.fixed` to expire server leases.
6. **Resources:** record lease IDs/token accessors/cert serials/paths immediately on receipt; clean up consumers first, then revoke.
7. **Cleanup errors:** never swallow exceptions or report SUCCESS when unconfirmed; retain info for reconciliation.
8. **Safety:** never log tokens, passwords, private keys, KV payloads, sensitive ciphertext, or issuance HTTP bodies.
9. **Repeatability/CI:** isolate every run, avoid shared mutable fixtures; inspect artifacts/logs safely and clean up resources from killed jobs.
10. **Right layer:** unit tests verify logic, integration tests verify Vault contracts, end-to-end tests verify external backends and real lifecycles.

**Core principle:** A reliable Spring Vault test suite requires **fixtures with clear ownership, controllable time at the right layer, and verifiable cleanup**. Creating a secret to test against is only half the job; the other half is ensuring the next test starts from an independent state with time-bound resources managed safely.

## Official Documentation

1. [Testcontainers for Java — HashiCorp Vault module](https://java.testcontainers.org/modules/vault/): `VaultContainer`, `withVaultToken`, `withInitCommand`, and `execInContainer`.
2. [Testcontainers — JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container`, and parallel execution limitations.
3. [Spring Vault — VaultKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): `put`, `get`, `delete`, and KV version differences.
4. [Spring Vault — VaultVersionedKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html): versioning/CAS, delete, and destroy in KV v2.
5. [Spring Vault — Vault client and secrets engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): `VaultOperations.opsForKeyValue` and KV v2 usage.
6. [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data`, `metadata`, soft delete, destroy, and full metadata deletion.
7. [HashiCorp Vault — Lease, renew and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease IDs/TTLs, renewal/revocation, and backend boundaries.
8. [HashiCorp Vault — System lease HTTP API](https://developer.hashicorp.com/vault/api-docs/system/leases): lease lookup/renew/revoke and required permissions.
9. [HashiCorp Vault — Token concepts](https://developer.hashicorp.com/vault/docs/concepts/tokens): token accessors, service/batch tokens, and revocation effects.
10. [Java SE — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): `systemUTC`, `fixed`, `offset`, and time-based unit testing strategies.
