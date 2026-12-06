# Lifecycle Testing with Short TTLs and Controlled Time in Spring Vault

## 1. Why Test the Lease Lifecycle Instead of Only Reading a Secret?

In a Java application using **Spring Vault**, `VaultTemplate` can read KV secrets, invoke Transit encryption, request PKI certificates, or fetch **dynamic credentials** from HashiCorp Vault. Reading data at startup only verifies the initial step; an application running for hours or days must also cope with **expired secrets**, **failed lease renewals**, **revoked credentials**, and **new replacement secrets**.

For example, `orders-service` needs to connect to PostgreSQL using a username/password issued by the Vault Database Secrets Engine. Vault returns a dynamic credential pair with a **lease ID**, **TTL**, and `renewable` flag. Without logic to keep credentials valid, the application may keep using a connection pool holding an invalidated account. If rotation changes the username/password while the connection pool never reloads it, receiving a new secret in Spring Vault is not enough to keep the system healthy.

Therefore, lifecycle testing must not stop at calling `vault.read("database/creds/readonly")` and declaring "got a username = PASS." This lesson belongs to the **Lease Lifecycle** chapter of the **SPRING_VAULT** module; it focuses on **shortening TTLs to reproduce the lifecycle**, **controlling time in unit tests**, **observing renew/rotation/revoke against real Vault**, and **verifying application reactions**.

Objectives after this lesson:

1. Distinguish **dynamic secret** leases, **Vault token** leases/TTLs, PKI certificate validity, and regular KV secrets.
2. Understand what to assert when leases are created, renewed, expired, revoked, or replaced.
3. Choose suitable `minRenewal` and `expiryThreshold` settings when testing short TTLs with `SecretLeaseContainer`.
4. Write unit tests without waiting on wall-clock time using a mocked `Clock` and an actively controlled test scheduler.
5. Write integration tests with explicit deadlines using a test Vault + backend, without relying on `Thread.sleep(...)` guesswork.
6. Verify downstream events and states with proper cleanup, metrics, audits, and error handling so tests stay non-flaky.

## 2. Know Exactly Which Object's TTL Is Counting Down

| Object | Issuer | Core Lifecycle | Appropriate Test |
| --- | --- | --- | --- |
| **Dynamic secret lease** | Database/AWS/dynamic credential engine | Issue credential → renew if allowed → expire or revoke → credential untrusted | `SecretLeaseContainer`, `vault lease lookup/renew/revoke`, backend verification |
| **Vault login token** | Auth method (AppRole, Kubernetes, cert, cloud auth, etc.) | Login → renew per token TTL → re-login or revoke | `SessionManager` / `LifecycleAwareSessionManager`, `vault token lookup` |
| **KV v1/v2 secret** | KV secrets engine | Stored data, version updates; does not auto-generate dynamic leases like DB | Test read/write/version/policy; **do not** use to simulate dynamic leases |
| **Transit response** | Transit secrets engine | Encrypt/decrypt, key rotation; not a dynamic credential lease | Test ciphertext, key version, policy, errors |
| **PKI certificate** | PKI secrets engine | `notBefore`/`notAfter`, issuance/revocation; may include lease info depending on endpoint/engine | Verify X.509 validity and client reaction; do not equate with DB leases |

A dynamic secret typically returns fields like:

```json
{
  "lease_id": "database/creds/readonly/<opaque-lease-id>",
  "lease_duration": 25,
  "renewable": true,
  "data": {
    "username": "<REDACTED>",
    "password": "<REDACTED>"
  }
}
```

Dummy values in the example illustrate structure only; never put real credentials into docs or logs. Vault's `lease_duration` usually represents duration in **seconds**. Never turn this value into a timezone-bound `Instant` or treat it as a Unix timestamp.

### 2.1. Lease ID Is a Management Key, Not a Credential

`lease_id` identifies a specific lease for lookup, renewal, or revocation. It is **not** a Vault token and must never be sent in `X-Vault-Token`. Reading `database/creds/readonly` again can issue a **new credential and new lease ID**, even when the role name stays unchanged.

Administrative operations in a test environment:

```bash
vault lease lookup "<LEASE_ID>"
vault lease renew -increment=20s "<LEASE_ID>"
vault lease revoke "<LEASE_ID>"
```

Permissions to call `sys/leases/lookup`, renew, or revoke must be granted explicitly via policy. Run these commands using an appropriately authorized test identity; never grant `sudo`/root tokens to an application solely to manage leases.

### 2.2. Parent Token and Secret Lease Are Linked Yet Have Different TTLs

Vault commonly binds leases issued by a **service token** to that token. If the parent token is revoked or expires, related child leases can be revoked. Conversely, **renewing the parent token does not automatically renew every secret lease**.

Test independently:

- **Token lifecycle:** login, TTL, token renewal, token revocation, re-login capability.
- **Secret lifecycle:** lease of `database/creds/readonly`, credential renew/rotation, revocation, and updating credentials in the DB client.
- **Token–lease relationship:** revoking the token can revoke dynamic credentials per Vault lease rules even while the secret lease still shows remaining TTL on paper.

A test receiving HTTP 403 when reading Vault may be caused by an invalid token or missing policy path capability; it **does not prove** the database credential's lease expired.

## 3. Identifying Milestones to Control

A TTL test can be modeled as:

- `t0`: request secret; Vault issues lease `L1` with `lease_duration = 25s`.
- `tRenew`: application schedules renewal before lease expires.
- `tExpiry`: lease validity deadline per Vault; may shift after successful renewal.
- `tRevoke`: operator or application proactively revokes the lease.
- `tRotate`: application requests a new secret and receives lease `L2` when replacement is needed.

```mermaid
sequenceDiagram
    autonumber
    participant App as Java workload
    participant SLC as SecretLeaseContainer
    participant Vault as HashiCorp Vault
    participant DB as Database backend

    App->>SLC: Register database/creds/readonly
    SLC->>Vault: Read dynamic secret
    Vault->>DB: Create temporary DB credential
    DB-->>Vault: Account created
    Vault-->>SLC: L1, TTL=25s, renewable=true, credential
    SLC-->>App: SecretLeaseCreatedEvent
    Note over SLC: TaskScheduler schedules before deadline
    SLC->>Vault: Renew L1 if lease eligible
    Vault-->>SLC: L1 with new TTL, or rejection
    alt Renew succeeds
        SLC-->>App: AfterSecretLeaseRenewedEvent
    else Lease no longer renewable
        SLC-->>App: Lease event or error per scenario
        SLC->>Vault: Request new secret when rotating mode needs it
        Vault->>DB: Create new credential
        Vault-->>SLC: L2, new credential
        SLC-->>App: SecretLeaseRotatedEvent
    end
    opt Revoke L1 per policy or cleanup
        SLC->>Vault: Revoke L1
        Vault->>DB: Revoke corresponding account
    end
```

The diagram shows a **logical model**, not a promise of identical event order across every backend or failed renewal. Spring Vault only knows to check leases at scheduled times; Vault does not push expiration events over the network to the application. If the scheduler thread lags, **`SecretLeaseExpiredEvent` may arrive later than when the lease actually became invalid**.

### 3.1. Do Not Treat `t0 + TTL` as Absolute Truth

The TTL in a response is the **remaining validity at the time Vault responded**, which may already have shrunk by the time the client receives it. Vault can enforce default TTL, max TTL, explicit max TTL, and role/backend limits. Calling `renew` with `increment=20s` **does not force Vault** to grant exactly 20 seconds; always read back the actual granted TTL.

For integration tests, capture the clock when **receiving the response**, compute a test deadline with tolerance for network/scheduler latency, and use `vault lease lookup` or a downstream check to inspect real state when needed. Never assert an event must arrive at the exact millisecond `t0 + 25_000ms`.

## 4. Designing a Three-Layer Test Suite

| Test Layer | Time Control | What Is Verified | Speed and Reliability |
| --- | --- | --- | --- |
| **Time-logic unit tests** | `Clock.fixed(...)` / `Clock.offset(...)` | Near-expiry, expired, renewable/non-renewable checks, renew/rotate decisions | Fast, deterministic, zero waiting |
| **Component tests: scheduler + mocked Vault** | Test `TaskScheduler` with virtual clock and task queue | Scheduling times, cancellation, retries, event dispatch, shutdown | Fast if scheduler test double honors contract |
| **Real Vault integration tests** | Real **short TTL**, finite deadlines, event/lease polling | Vault API, auth, backend credentials, renew, revoke, token–lease links | Slower, subject to network/OS jitter, needs tolerance |

**Principle:** use virtual time to prove formulas and ordering controlled by your application; use real Vault to prove the engine executes **lease APIs and credential lifecycles**; never force external integrations to run at exact millisecond precision.

Avoid two extremes:

1. Every unit test calling `Thread.sleep(30_000)`, making CI slow and flaky under load.
2. Every test mocking `VaultResponse` and claiming PostgreSQL credentials are definitely revoked on expiry. Mocks perform zero backend actions.

## 5. `SecretLeaseContainer` and TTL Control Points

In Spring Vault, `SecretLeaseContainer` manages leased secrets. Once started, it fetches registered secrets, tracks TTLs, schedules renewals, and can swap to new secrets depending on `RequestedSecret`.

| API | Practical Meaning in Tests |
| --- | --- |
| `requestRenewableSecret(path)` | Registers secret for **lease renewal**; does not assume automatic new credential issuance |
| `requestRotatingSecret(path)` | Registers secret to **renew and rotate** when needed; receives new secrets across lifecycles |
| `setMinRenewal(Duration)` | Minimum interval between renewal attempts, preventing rapid-fire renewals |
| `setExpiryThreshold(Duration)` | Buffer used to schedule renewal before lease expiration |
| `setTaskScheduler(TaskScheduler)` | Scheduler executing background tasks; also the injection point for component test schedulers |
| `setLeaseStrategy(...)` | Rule for handling renewal errors; verify version and configured policy |
| `addLeaseListener(...)` | Observes created, renewed, expired, rotated events |
| `addErrorListener(...)` | Observes errors fetching, renewing, rotating, or revoking secrets |
| `start()` / `stop()` | Starts or stops management; `stop()` halts scheduling without automatically revoking all leases |
| `destroy()` | Tears down lifecycle and can revoke container-managed leases; use carefully in tests |

### 5.1. Critical Issue When TTL Is Very Short

Spring Vault documentation notes common defaults on `SecretLeaseContainer` are **`expiryThreshold = 1m`** and **`minRenewal = 10s`**. If a backend issues only a **5-second** lease, the default threshold already exceeds the TTL: the container may immediately treat the lease as near/at expiry upon receipt, yielding unexpected results and rendering renewal tests meaningless.

For tests with ~**25–30 second** TTLs, configure smaller test thresholds, such as:

```java
container.setMinRenewal(Duration.ofSeconds(2));
container.setExpiryThreshold(Duration.ofSeconds(5));
```

These numbers are for test environments. **No single value fits every version, backend, or latency profile.** In real operations, pick TTLs/thresholds based on uptime targets, lease counts, renewal speed, and auth backend limits.

Illustrative timeline when Vault returns a 25-second TTL:

```text
t=0s            RequestedSecret receives lease L1, 25s TTL
t≈20s           Projected renewal time 5s before expiry
t≈20s + net     Vault returns new TTL if renewal succeeds
t>25s           If renewal did not succeed, lease risks expiring
```

**This is only an approximate timeline**: scheduler jitter, network faults, JVM pauses, and `minRenewal`/expiry predicate logic can shift real timings. Never assert strict equality like `event.timestamp == 20_000`.

### 5.2. Container Configuration for a Test Environment

JavaConfig example for a Spring test context assuming `VaultOperations` and `TaskScheduler` are configured:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;

@Configuration
class TestSecretLeaseConfiguration {

    @Bean
    SecretLeaseContainer secretLeaseContainer(
            VaultOperations vaultOperations,
            TaskScheduler taskScheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, taskScheduler);

        // Use these values only for short-TTL integration tests.
        container.setMinRenewal(Duration.ofSeconds(2));
        container.setExpiryThreshold(Duration.ofSeconds(5));

        // When Spring manages the bean, lifecycle is handled by the context.
        return container;
    }
}
```

Then register the secret during setup **before observing expected events**, for example:

```java
RequestedSecret requested = container.requestRotatingSecret(
        "database/creds/readonly");
container.addLeaseListener(listener);
```

In a Spring-managed context, `SecretLeaseContainer` is a lifecycle bean (`SmartLifecycle`). Registering listeners after a secret is fetched may miss `SecretLeaseCreatedEvent`; prepare listeners and registrations before `start()`, or use `register(secret, listener)` per the API contract. In tests instantiating the container manually, call `afterPropertiesSet()`, `start()`, and `destroy()` in proper lifecycle order.

**Duplicate bean warning:** if Spring Cloud Vault already creates/operates a `SecretLeaseContainer` for ConfigData, do not accidentally register/renew the same secret in a second container without clear ownership. Two independent lease managers can spawn duplicate credentials, duplicate renewals/revocations, and confusing audit logs.

## 6. Writing Zero-Wait Unit Tests with `Clock`

Any application policy relying on deadlines and renewal windows should accept `java.time.Clock` as a dependency. That lets tests shift time without altering the CI host's clock.

### 6.1. A Minimal Decision Policy

The example below is **custom application logic written to illustrate time testing**, **not internal `SecretLeaseContainer` implementation**:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

enum LeaseAction {
    KEEP,
    RENEW,
    ROTATE
}

record LeaseSnapshot(Instant expiresAt, boolean renewable) {}

final class LeaseDecision {

    static LeaseAction decide(
            LeaseSnapshot lease,
            Clock clock,
            Duration renewWindow) {

        Instant now = clock.instant();

        if (!now.isBefore(lease.expiresAt())) {
            return LeaseAction.ROTATE;
        }

        Instant renewFrom = lease.expiresAt().minus(renewWindow);
        if (lease.renewable() && !now.isBefore(renewFrom)) {
            return LeaseAction.RENEW;
        }

        return LeaseAction.KEEP;
    }
}
```

In this illustrative policy, a non-renewable lease is kept until expiry and then recommended for rotation; a renewable lease starts recommending renewal once remaining time is at or below `renewWindow`. Also validate `renewWindow >= 0` if turning this into production code, and define clear behavior when renewal fails.

### 6.2. JUnit 5 Verifying Exactly Three Points in Time

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LeaseDecisionTest {

    @Test
    void keepsThenRenewsThenRotatesWithoutSleeping() {
        Clock atStart = Clock.fixed(
            Instant.parse("2030-05-01T00:00:00Z"),
            ZoneOffset.UTC);

        LeaseSnapshot lease = new LeaseSnapshot(
            Instant.parse("2030-05-01T00:00:25Z"),
            true);

        Duration renewWindow = Duration.ofSeconds(5);

        assertEquals(LeaseAction.KEEP,
            LeaseDecision.decide(lease, atStart, renewWindow));

        Clock atBoundary = Clock.offset(atStart, Duration.ofSeconds(20));
        assertEquals(LeaseAction.RENEW,
            LeaseDecision.decide(lease, atBoundary, renewWindow));

        Clock afterExpiry = Clock.offset(atStart, Duration.ofSeconds(25));
        assertEquals(LeaseAction.ROTATE,
            LeaseDecision.decide(lease, afterExpiry, renewWindow));
    }

    @Test
    void nonRenewableLeaseDoesNotRequestRenewal() {
        Clock time = Clock.fixed(
            Instant.parse("2030-05-01T00:00:23Z"),
            ZoneOffset.UTC);

        LeaseSnapshot lease = new LeaseSnapshot(
            Instant.parse("2030-05-01T00:00:25Z"),
            false);

        assertEquals(LeaseAction.KEEP,
            LeaseDecision.decide(
                lease, time, Duration.ofSeconds(5)));
    }
}
```

Benefits of this approach:

- No `sleep`; tests run fast and deterministically.
- Timestamp `t=20s` tests the **exact `renewWindow` boundary**.
- Easy to add cases 1 nanosecond before boundary, after boundary, expired lease, and `renewable=false`.
- Independent of host timezone because it uses `Instant`/`ZoneOffset.UTC`.
- Straightforward to add parameterized/property-based tests across many TTLs and renewal windows.

**Limitation:** `Clock.offset(...)` here only governs **`LeaseDecision.decide(...)`**. It does **not** advance time on an external HashiCorp Vault server or trigger scheduled tasks inside Spring's real scheduler.

## 7. Virtual-Time Scheduling Tests: Controlling Both `Clock` and Task Queue

To test `SecretLeaseContainer`'s own scheduling, a mocked `Clock` **alone is insufficient**. The container executes renew/rotate via `TaskScheduler`. A capable test double must:

1. Expose a controllable clock (matching the scheduler contract in your Spring version).
2. Store tasks scheduled by `Instant` or trigger.
3. Let tests call `advanceBy(Duration)` and **run due tasks** in deterministic order.
4. Support cancelling `ScheduledFuture` when the container stops/destroys.
5. Observe renew/revoke requests via a fake `VaultOperations` or HTTP test double.
6. Allow cleaning up all scheduled tasks after each test.

A test flow can look like:

```text
clock = 2030-05-01T00:00:00Z
fakeVault.read(database/creds/readonly) -> L1, 25s TTL, renewable=true
container.start()
assert event Created(L1)

testScheduler.advanceBy(19s)
assert renewCalls == 0

testScheduler.advanceBy(2s)
assert renewCalls >= 1
fakeVault.renew(L1) -> new TTL

assert event AfterSecretLeaseRenewed(L1)
```

This is **scheduler test pseudocode**, not a built-in `advanceBy` API on `TaskScheduler`. Building a test double must adhere to the interfaces, `ScheduledFuture` types, and clock methods of your Spring Framework version.

If using **Reactor virtual time**, note that it only controls the corresponding Reactor scheduler; it does not automatically control a real-thread `ThreadPoolTaskScheduler`. When testing imperative Spring Vault, control the exact scheduler `SecretLeaseContainer` actually uses.

### 7.1. Never Arbitrarily Shift the CI System Clock

Avoid altering machine time, OS timezones, or NTP settings in CI pipelines. Doing so affects all other processes (TLS, databases, JVM, Docker) and produces unreproducible failures. Use mocked `Clock`/schedulers for unit/component tests, and real time with bounded timeouts for integration tests.

## 8. Integration Testing with Real Vault and a 25-Second Lease

### 8.1. Preparing an Isolated Environment

Required pieces:

- **Test HashiCorp Vault** (isolated container/dev server) and test audit logging.
- A **database secrets engine** connected to a test PostgreSQL/MariaDB, with role `readonly` under mount `database`.
- Role configured with **`default_ttl ≈ 25s`** and **`max_ttl ≈ 90s`** in the test environment, with backend renewal enabled if testing renewal.
- Application Vault token holding only the permissions needed to fetch credentials and manage its leases; test operator holds lookup/revoke permissions per standard separation.
- An isolated database allowing account creation/revocation checks without touching real systems.

Example where the operator **already configured the database connection** and creates the test role:

```bash
# Example: database/config/test-pg was already configured by the operator.
# Verify exact command syntax for your backend/role before running.
vault write database/roles/readonly \
  db_name="test-pg" \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}';" \
  default_ttl="25s" \
  max_ttl="90s"
```

`creation_statements` syntax depends on the backend and database setup; the example uses PostgreSQL syntax. Ensure Vault has privileges to create and revoke accounts and role policies grant least privilege; if the database engine is not fully configured, `vault write` here **cannot complete setup by itself**.

**Why not use KV v2?** KV does not issue dynamic secret leases governing database credential lifetimes, even if metadata fields exist; KV tests provide zero proof of dynamic credential renewal or revocation.

### 8.2. Reading a Secret Lease Without Printing Credentials

```bash
# Fetch metadata only; do not echo username/password.
vault read -format=json database/creds/readonly \
  | jq '{lease_id, lease_duration, renewable}'

# In a dedicated test session, save lease ID for subsequent steps:
LEASE_ID="$(vault read -format=json database/creds/readonly \
  | jq -r '.lease_id')"
```

**Note:** the two `vault read` commands above issue **two different leases**. To test a single lease, run only the second command and then inspect it with `vault lease lookup "$LEASE_ID"`. Avoid leaking uncleaned secrets/leases; tests must revoke issued leases even if a test case fails.

To keep credentials off stdout, read once and print metadata only:

```bash
LEASE_ID="$(vault read -format=json database/creds/readonly \
  | jq -r '.lease_id')"

vault lease lookup "$LEASE_ID"
```

Do not write lease IDs to public logs if organizational policy treats such metadata as sensitive; hold lease IDs in short-lived test shells and clean up safely.

### 8.3. Testing Renewal Verified Against Real Outcomes

```bash
# Vault decides the exact allowed seconds, not necessarily = 20s.
vault lease renew -increment=20s "$LEASE_ID"

# Query remaining TTL after renewal.
vault lease lookup "$LEASE_ID"
```

Assertions to make:

- Renewal succeeds when the lease has `renewable=true` and has not reached max TTL.
- `lease_id` generally stays the same because **renewal extends the existing lease** without creating a new account.
- Post-renewal TTL is the **value Vault actually returned**, which may be less than the requested increment.
- After enough time or upon hitting max TTL, renewal may be rejected or stop extending; do not assume by default that this is a Spring Vault bug.

If testing that renewal **truly extended validity**, compare relative deadlines via `lease lookup` and verify the credential is still accepted by the backend **after passing the original deadline** (if backend policy allows). Never just assert HTTP 200 while ignoring credential usability.

### 8.4. Testing Revocation and Downstream Impact

```bash
vault lease revoke "$LEASE_ID"

# Once the backend finishes revoking, lookup may no longer find the lease.
vault lease lookup "$LEASE_ID"
```

Lookup after revocation usually returns not found or an equivalent error. More importantly, **the test DB account must no longer work per the backend's revocation contract**. When testing downstream effects, distinguish:

- **Opening a new connection** with the old username/password → must be rejected once the backend completes revocation, if configured to drop/revoke accounts.
- **Already open connections** may persist briefly or obey database/pool semantics. Never treat an existing open session still working as conclusive proof revocation failed.
- If Vault cannot reach the backend during revocation, you may encounter an **irrevocable lease** or operational error. Tests must surface real errors rather than assuming Vault always revokes instantaneously.

**Cleanup:** after every passing or failing test case, revoke all live test leases and clean up test accounts/containers per ownership. Never run `vault lease revoke -prefix database/creds` in shared environments, as that can wipe credentials of other workloads.

## 9. Observing `SecretLeaseContainer` Events in Integration Tests

Spring Vault emits events such as:

| Event | Explanation | What to Assert |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Container fetched initial secret and lease | Test receives event matching tracked `RequestedSecret` |
| `AfterSecretLeaseRenewedEvent` | Lease was renewed | Event arrives when backend permits and real renewal succeeds |
| `SecretLeaseExpiredEvent` | Container observed lease expiration | May arrive **after** actual expiration time |
| `SecretLeaseRotatedEvent` | Secret was replaced with a new secret | New credential/lease reaches consumer per design |
| `BeforeSecretLeaseRevocationEvent` / `AfterSecretLeaseRevocationEvent` | Before/after container-managed revocation | Distinguish container events from external revocations |
| `SecretLeaseErrorEvent` or `LeaseErrorListener` | Error during read, renew, rotate, or revoke | Test captures error class and handles retry/fallback properly |

### 9.1. A JUnit Pattern Waiting via Latch Instead of Guessing Sleeps

The test snippet below illustrates checking the **Created** event against a real Vault Database backend. `VaultOperations` is an injected integration test dependency; running it requires JUnit 5, Spring Vault, and a compatible `TaskScheduler`.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;

class SecretLeaseIntegrationTest {

    // Injected by Spring Test from the test application context.
    private final VaultOperations vaultOperations;

    SecretLeaseIntegrationTest(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    @Test
    @Timeout(30)
    void obtainsSecretLeaseAndCleansUp() throws Exception {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("lease-test-");
        scheduler.initialize();

        SecretLeaseContainer leases =
            new SecretLeaseContainer(vaultOperations, scheduler);

        try {
            leases.setMinRenewal(Duration.ofSeconds(2));
            leases.setExpiryThreshold(Duration.ofSeconds(5));

            RequestedSecret requested =
                leases.requestRotatingSecret("database/creds/readonly");
            CountDownLatch created = new CountDownLatch(1);

            leases.addLeaseListener(new LeaseListenerAdapter() {
                @Override
                public void onLeaseEvent(SecretLeaseEvent event) {
                    if (requested.equals(event.getSource())
                            && event instanceof SecretLeaseCreatedEvent) {
                        created.countDown();
                    }
                }
            });

            // Manually constructed container: initialize then start explicitly.
            leases.afterPropertiesSet();
            leases.start();

            assertTrue(
                created.await(10, TimeUnit.SECONDS),
                "Expected SecretLeaseCreatedEvent within deadline");
        } finally {
            // Lifecycle cleanup may revoke the test lease.
            try {
                leases.destroy();
            } finally {
                scheduler.shutdown();
            }
        }
    }
}
```

**Additional requirements to actually run:** configure a Spring Test context and inject `VaultOperations`, e.g., via `@SpringBootTest` with proper constructor injection or supplying `VaultOperations` from a test fixture. The snippet shows the **core test body**, not a standalone copy-paste file with all annotations/fixtures.

When testing renewal, add a `CountDownLatch renewed` and check `event instanceof AfterSecretLeaseRenewedEvent`; configure backend TTL so renewal has room to occur, then wait up to a tolerant deadline such as `renewed.await(35, TimeUnit.SECONDS)`. Do not force every test to wait 35 seconds: separate real-TTL renewal tests into an **integration suite**, while keeping virtual-time unit/component tests in milliseconds.

**Avoid overclaiming:** merely seeing `AfterSecretLeaseRenewedEvent` proves the container received a successful renewal—not that the application updated its **connection pool** or that the database credential still works past the original deadline. Verify consumer/backend separately as needed.

### 9.2. When Testing Real Rotation

Use `requestRotatingSecret("database/creds/readonly")`, configure the backend so renewal becomes ineligible or reaches max TTL, and observe:

1. `SecretLeaseCreatedEvent` with lease `L1`.
2. Final renewal attempt or lease invalidation condition.
3. `SecretLeaseRotatedEvent`/new lease `L2` when the container rotates.
4. System adopts the new credential and can open new DB connections.
5. Old credential ceases working per revocation policy.

Do not assert `L2` differs by a specific byte count from `L1` based on changeable formats; verify at least lease IDs or an appropriate identity/version if the backend genuinely creates a new lease. Never send usernames/passwords to telemetry; use secret-safe test fixtures.

## 10. Failure Cases to Test with Short TTLs

| Case | How to Trigger in Test Env | Correct Outcome to Observe |
| --- | --- | --- |
| **Non-renewable** | Test backend returns `renewable=false` or matching test double | Does not renew blindly; follows chosen rotation/expiration mechanism |
| **Max TTL reached** | Test role has low `max_ttl` and runs enough renew cycles | Renew cannot extend forever; new credential required to keep running |
| **Vault HTTP 429/5xx** | Test proxy simulates errors on `sys/leases/renew` | Bounded retry/backoff, no unbounded task/login growth |
| **Vault network loss** | Inject network fault in test while keeping JVM running | Emits error event, telemetry, and recovers when network returns |
| **External lease revocation** | Operator revokes only test lease `L1` | Subsequent renew/lookup reflects revoked state; consumer drops old credential |
| **Parent token revoked** | Revoke the Vault **test token** owning the lease | Separates session token vs. secret lease errors; verifies revocation cascade |
| **Delayed scheduler** | Fake scheduler holds tasks until past expiry | Does not assume renew revives expired leases; rotates per policy |
| **Backend revocation failure** | Disconnect test DB while Vault attempts revocation | Records error/irrevocable status; never falsely claims account disabled |
| **Shutdown mid-renewal** | Close container with scheduled tasks pending | Stops using secret after cleanup; scheduler threads/resources cleaned up |
| **Rotated yet pool holds old password** | Pool opened connections with L1 before receiving L2 | Pool/consumer reloads new credential or restarts per architecture |

For APIs with side effects such as PKI issuance, never retry blindly in a loop simply because a lease event arrived late. Tests must verify idempotency or clean up every created artifact.

### 10.1. Separating Transport, Auth, and Lease Errors

A renewal failure can originate from:

- Token calling `sys/leases/renew` is no longer valid.
- Token is valid, yet Vault policy lacks renew permission.
- Lease is non-renewable, expired, or past max TTL.
- Vault/backend unreachable, HTTP 5xx, or timeout.
- Wrong lease endpoint due to version or mount path configuration.
- Scheduler thread blocked or shut down.

All of these can prevent the app from refreshing credentials, yet remediation differs. A `permission denied` should not be retried repeatedly like a network timeout.

## 11. Why Events Do Not Replace Verifying the In-Use Credential

`SecretLeaseContainer` manages requesting, renewing, or rotating **secrets**. Yet the application has a second half: **delivering the new secret to where it is used**.

For example, a JDBC connection pool `DataSource` is constructed from the initial username/password. When Vault issues a new lease, the application may receive `SecretLeaseRotatedEvent`, yet:

- A `HikariDataSource` may have initialized with the old password and retained it.
- The connection pool may keep old connections alive or fail when opening new ones.
- Updating a `Map`/property source does not automatically make pre-existing beans reload credentials.
- Rotation requires dedicated wiring/connection pool lifecycle logic with its own tests.

Thus, integration tests should measure **concrete business outcomes**:

```text
Phase 1: DB request succeeds using account from lease L1
Phase 2: Lease renews or rotates L1 → L2
Phase 3: Application actually switches to valid credential
Phase 4: Subsequent DB requests succeed over new session/connection
Phase 5: Credential L1 is revoked per backend policy
```

If a system has connection paths that cannot refresh at runtime, that is an architectural decision: pool restarts or rolling application restarts may be needed when secrets change. Never treat a single success event as end-to-end proof all operations updated.

## 12. Time-Testing Rules for Less Flaky CI

1. **Measure state, not sleep:** replace `Thread.sleep(25000)` with waiting on an observable condition (event, lease lookup, renewal count) bounded by a deadline.
2. **Short TTLs with safe headroom:** backend TTL 20–30 seconds, renewal threshold a few seconds; never set a 1-second TTL and demand the entire TLS/Vault/DB pipeline finish in 1 second.
3. **Separate suites:** run fake-clock unit tests frequently; run real-Vault integration tests in an appropriate pipeline stage.
4. **Relative time comparisons:** use `Duration` and monotonic clocks for in-process timeouts where possible; avoid relying on CI wall-clock timezones/NTP.
5. **Explicit deadlines:** every wait must have a timeout, e.g., 10 seconds for Created and a wider bound for Renewed.
6. **Allow controlled jitter:** events can lag due to scheduler/network; assert within reasonable time bounds rather than exact milliseconds.
7. **Isolate resources:** give each test its own Vault namespace/mount/role/DB or unique test identifiers so tests never collide on leases.
8. **Cleanup in `finally`:** stop/destroy containers, shut down schedulers, revoke test leases, clean up DB credentials/containers, and prevent leaked background threads.
9. **Never fabricate TTLs:** Vault returns real TTLs bounded by max TTL; read responses/lookups and assert against real values.
10. **Never log secrets:** DB credentials, Vault tokens, auth JWTs, SecretIDs, and private keys must never appear in test reports or build logs.

### 12.1. Writing Reliable Assertions

**Flaky assertion:**

```java
Thread.sleep(20_000);
assertEquals(1, events.getRenewedCount()); // fragile to machine and network speed
```

**More stable approach:**

```java
assertTrue(
    renewedEvent.await(35, TimeUnit.SECONDS),
    "Expected renewal before test deadline"
);
```

You can use Awaitility or deadline-bounded polling when checking a stateful predicate. If polling, pick a gentle interval to avoid overloading Vault and state expected terminal conditions clearly. For pure unit tests, skip `await`: advance the fake clock to the target instant and invoke the decision function immediately.

**Never hardcode one deadline across every environment:** laptops, CI containers, and Vault test clusters have different latencies. Base timeouts on real latency budgets while still protecting tests from hanging forever.

## 13. When Should You Use Testcontainers?

Testcontainers is useful for spinning up test Vault, test PostgreSQL, and supporting containers. However:

- `VaultContainer` alone only starts Vault; to test **dynamic database leases**, you must still mount/configure the database secrets engine, database connection, role, and test policies.
- Never use Vault dev/root tokens in production application code. A root token may be used by test fixtures **strictly for setup** to create narrow-privilege tokens for the application under test.
- Never assert lease revocation solely from a Vault response: verify actual rejection at the database with a fresh connection.
- When launching multiple containers, wait for Vault and PostgreSQL readiness before starting TTL clocks. Never start timing while Docker is still pulling images.
- Configure network aliases, Vault URL, TLS, and secret mount paths accurately so containers communicate cleanly; DNS failures are not lease lifecycle bugs.

A concise integration flow:

```mermaid
flowchart LR
    J[JUnit + Spring Vault] -->|Login + lease API| V[(Vault test)]
    V -->|Create/renew/revoke credentials| D[(PostgreSQL test)]
    J -->|Connection via dynamic credential| D
    J -->|Lease events / metrics| O[Test assertions]
```

For the **SPRING_VAULT** module, Testcontainers verifies the Spring-to-Vault boundary, while real workload auth mechanisms (Kubernetes/Azure/AWS) may still require environment-specific tests. Using test containers does not prove all cloud IAM identities have been verified.

## 14. Monitoring Signals and Security in Tests

To confirm a test case follows the proper lifecycle, record **non-sensitive** signals:

| Signal | Meaning |
| --- | --- |
| `lease_created_total`, `lease_renewed_total`, `lease_rotated_total` | Lifecycle event counts |
| `lease_renew_failures_total` | Categorized renewal failures and reasons |
| `lease_remaining_ttl_seconds` | Remaining TTL gauge; never use lease ID as a metric label |
| `vault_request_duration_seconds` | Vault request latency by endpoint class |
| `db_connection_failures_total` | Verifies downstream impact on credential expiry/rotation |
| `scheduler_queue_depth` or worker status | Detects renewal task backlogs |
| Vault audit records at `sys/leases/renew`/`revoke` | Evidence whether Vault received corresponding calls |

These are **application-designed example metric names**, not default metrics emitted out of the box by Spring Vault. Separate metrics for **Vault token renewal** and **secret lease renewal**, because the two processes run on distinct timelines. Never expose usernames/passwords, JWTs, Vault tokens, raw lease IDs, or secret bodies in public labels/logs.

### 14.1. Event Listeners Run Across Multiple Threads

Spring Vault may dispatch events on the **container startup thread** or a **renewal worker thread**. Test listeners must be thread-safe, using `CountDownLatch`, `ConcurrentLinkedQueue`, or `AtomicInteger`. Never use an unsynchronized `ArrayList` and assert from another thread.

When a listener does heavy work, it can stretch scheduler tasks. In production, listeners should offload heavy work appropriately while preserving ordering/transactional semantics during credential swaps. In tests, listeners should record minimal event data to avoid introducing artificial lag.

## 15. Summary of Essential Test Scenarios

| ID | Setup | What to Prove |
| --- | --- | --- |
| L1 | Renewable lease, 25s TTL, 5s threshold | Container fetches lease and renews successfully when Vault permits |
| L2 | Non-renewable lease | Does not renew; expiry/rotation matches chosen mode |
| L3 | 90s max TTL, multiple renewals | Does not extend indefinitely; respects max TTL |
| L4 | Proactively revoke L1 | Lease becomes invalid; backend revokes credential per policy |
| L5 | Parent token expires/revoked | Child leases can be revoked via token/lease relationship |
| L6 | Vault renew endpoint returns 5xx/429 | Bounded retry, error event, and recovery when conditions permit |
| L7 | Vault denies renew due to ACL | Error classified cleanly; no infinite retry |
| L8 | Scheduler delayed past tExpiry | Detects expiration properly; executes rotation/fallback |
| L9 | Secret rotated L1 → L2 | App loads new credential; new DB connections work |
| L10 | Container destroyed | Cleans up tasks/test leases; no dangling credentials/threads |
| L11 | Two instances/pods request same role | Independent lease IDs and lifecycles per workload; no shared credentials |
| L12 | Repeated KV v2 reads | Does not create dynamic leases from KV; contrasts with database engine |

When running the full suite, not every test case needs to wait 25–90 real seconds. Most of L2, L6, L7, L8, and state transitions can use fake clocks/schedulers/HTTP clients, while a small subset (L1/L4/L5/L9) runs as real integration tests.

## 16. Self-Assessment Questions

1. Why is `vault.read("secret/data/orders")` on KV v2 unsuitable for verifying dynamic secret lease lifecycles?
2. Distinguish Vault token TTL from database credential TTL in an application using `SecretLeaseContainer`.
3. Why can a 5-second lease TTL combined with `expiryThreshold = 1m` cause an integration test to behave unexpectedly?
4. How do `setMinRenewal(...)` and `setExpiryThreshold(...)` affect scheduling differently?
5. Why does `Clock.offset(...)` speed up unit tests without making a Vault server expire leases sooner?
6. Once `SecretLeaseCreatedEvent` fires, can you be sure the JDBC pool already uses the new credential? Why or why not?
7. What is the difference between `requestRenewableSecret(...)` and `requestRotatingSecret(...)`?
8. Why doesn't `vault lease renew -increment=20s` guarantee the TTL extends by exactly 20 seconds?
9. Why can `SecretLeaseExpiredEvent` fire later than when Vault actually revoked the credential?
10. When an operator proactively revokes a lease, what should be verified beyond `vault lease lookup`?
11. How do you distinguish a renewal failure caused by token/policy from one caused by a non-renewable lease?
12. Why must revocation tests check **new** DB connections as well as old pool state?
13. When a test fails before assertions, how should Vault leases and schedulers be cleaned up?
14. When do you need integration tests with real Vault + database, and when are fake-clock unit tests sufficient?

## 17. Pre-Production Checklist

- [ ] Correctly identify dynamic secrets with lease IDs/TTLs; never infer them from KV or Transit responses.
- [ ] Login tokens and secret leases are managed by their proper components with least-privilege policies.
- [ ] Role/backend TTL, renewability, and max TTL have been configured by operators and verified by readback.
- [ ] Renewal thresholds match real TTLs, latency, and lease counts.
- [ ] Listeners/schedulers have clear lifecycles, leaking neither threads nor credentials on shutdown.
- [ ] Rotation is applied at the secret **consumers** (connection pools/beans), beyond merely receiving events.
- [ ] Unit tests use mocked clocks for time-based decisions.
- [ ] Component tests control `TaskScheduler` and Vault HTTP responses/errors.
- [ ] Integration tests use isolated Vault and backends, finite deadlines, and thorough cleanup.
- [ ] Test renewal success, non-renewable, max TTL, revoke, expired, network failure, token revocation, and consumer reload.
- [ ] Use selective audits/metrics without logging credentials or raw Vault tokens.
- [ ] Never run broad prefix revocations in shared environments.

## 18. Key Takeaways and References

**Core point:** short TTLs let you observe lease lifecycles quickly, yet **controlled time** makes tests trustworthy. Use mocked `Clock` and schedulers for Java-owned logic, and use real Vault to verify lease APIs, token–lease relationships, and database behavior. With Spring Vault, `SecretLeaseContainer` manages renewal/rotation; events reflect container-observed state, while the backend and consumers confirm real validity.

Official references to verify by version:

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API — Lease](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/Lease.html)
- [Spring Vault API — Lease Events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Lease CLI Commands](https://developer.hashicorp.com/vault/docs/commands/lease)
- [HashiCorp Vault — Renew Lease](https://developer.hashicorp.com/vault/docs/commands/lease/renew)
- [HashiCorp Vault — Manage Dynamic Credential Leases](https://developer.hashicorp.com/vault/tutorials/db-credentials/manage-dynamic-leases)
