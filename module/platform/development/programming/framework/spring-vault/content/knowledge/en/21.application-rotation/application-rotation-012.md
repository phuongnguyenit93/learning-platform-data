# Testing That an Application Keeps Running Across Multiple Rotations

## 1. Goal: Proving the Application Serves Requests After the Third and Tenth Rotations

In the **Application Rotation** chapter of **Spring Vault**, implementing a working renew/rotate mechanism only solves half the problem. For a Java application accessing **HashiCorp Vault** via `VaultTemplate` or `VaultOperations`, the next critical question is: **after multiple credential re-issuances, does the application still serve requests, stay secure, and remain self-healing?**

For example, `reporting-api` uses the **Database secrets engine** to receive dynamic PostgreSQL usernames/passwords, each bound by Vault to a lease and TTL. Spring Vault can renew the lease and read a new secret when rotation is needed. Yet the JDBC pool may continue holding old connections; an old lease's events may arrive after the new pool is active; the Vault token may expire mid-rotation; or one replica may succeed while another stalls. Therefore, **"reading a new secret" is not the same as "the whole application keeps operating."**

This lesson builds a three-tier testing strategy: **deterministic state unit tests**, **real Vault + PostgreSQL sandbox integration tests**, and **multi-round soak/chaos tests**. With adjustments, these techniques also apply to KV secrets, Transit encryption, PKI certificates, and other token and lease types.

After this lesson, you will be able to:

- Define invariants to test a service across at least three new credential issuance rounds.
- Distinguish lease **renewal**, secret **rotation**, and activating new credentials inside a database pool.
- Build a test fixture with Vault, PostgreSQL, workload authentication, least-privilege policies, and short TTLs in a test environment.
- Write Java/JUnit tests that catch out-of-order events, duplicate events, unusable new credentials, and late expiry events.
- Verify self-recovery after token revocation/re-login, temporary Vault/DB outages, and multiple concurrent instances.
- Measure PASS/FAIL criteria using real requests, cutover durations, lease states, and leftover resources.

## 2. Defining Precisely What "Keeps Running" Means

A test suite that merely runs `assertNotNull(username)` after three Vault calls does not prove continuity. You must verify the **data path**, **credential lifecycle**, and **process durability**.

| Invariant | How to Prove It | FAIL Condition |
|---|---|---|
| **I1 — Serves requests** | Run real PostgreSQL queries before, during, and after each rotation | Vault reads succeed while business queries repeatedly fail |
| **I2 — New credentials are genuinely used** | Query `current_user` on a **newly opened** connection; compare to active generation | Pool claims it rotated yet still opens connections with the old user |
| **I3 — Never reverts to an old generation** | Observe monotonically increasing generation numbers and check lease IDs | Late events overwrite newer credentials |
| **I4 — Only one active pool for new requests** | Inspect active connection source during swap | New checkouts randomly land on the old pool |
| **I5 — Old connections retired within bounds** | Count active/idle connections, closed pools, and revoked DB users | Old pools linger indefinitely; connection leaks |
| **I6 — No secret leaks** | Scan logs/traces/test output for tokens, passwords, and payloads | Raw Vault responses or connection strings with passwords logged |
| **I7 — Transient errors recover** | Break one credential issuance or pool warm-up; restore backend | App stays stuck even after Vault/DB recover |
| **I8 — No privilege expansion** | Vault returns 403 for other roles/paths | Workload reads or modifies secrets outside policy |

**Test SLAs should be quantified** per service requirements—for example: 100% of read-only checks succeed during normal cutover windows; disruption during forced failures stays below an agreed threshold; old pools drain within timeout; and zero leaks remain after 10 rounds. These thresholds are **illustrative assumptions**, not default guarantees from Spring Vault.

If a lease is unexpectedly revoked before new credentials are ready, zero downtime may not be achievable. A safe outcome must still **fail closed**, recover within budget, and avoid continuing to use known-invalid credentials.

## 3. Understanding What Must Be Rotated

Vault has similarly named mechanisms with different testing requirements.

| Subject | What Does Renew/Rotate Mean? | Useful Verification |
|---|---|---|
| **Vault token** | Renew token or re-login via workload identity | New token calls Vault successfully; revoked token is never reused |
| **Database dynamic credential** | Renew a lease; when new issuance is needed, re-read `database/creds/<role>` | New lease/username; JDBC pool opens real connections with new credentials |
| **Database static role** | Vault rotates the password of a fixed username | Pool uses new password; username stays the same |
| **KV v2** | Write a new version; app refreshes/invalidates cache | Version changes; each replica reads new value within SLA; KV has no dynamic lease |
| **Transit** | Rotate key version in Vault, not a per-encryption lease | Encrypt new data and decrypt old/new ciphertexts per key policy/capabilities |
| **PKI** | Re-issue X.509 certificate/key and reload TLS context | New handshakes use new cert; verify expiry, trust, and revocation |

**Primary lab scope:** Database dynamic credentials. This case exposes the full interplay among **leases**, **tokens**, **new secrets**, and **connection pools**. The other types are compared at the end to avoid mechanically applying Database secrets engine conclusions to KV/PKI.

### Two Spring Vault Modes You Must Understand Correctly

`SecretLeaseContainer` registers secrets via `RequestedSecret.renewable(path)` or `RequestedSecret.rotating(path)`. Per Spring Vault, **rotating mode still renews a lease while possible**, and only requests a new secret after the lease expires under container policy. It **does not guarantee issuing a new user/password on every scheduler tick**.

A **successful renewal** test may keep the exact same lease and DB user. To test *multiple true rotations*, there must be at least three **new credential/lease issuances**, usually by hitting max TTL in the fixture or triggering controlled rotation at test boundaries. Tests must not equate three renewal events with three rotation events.

## 4. Fixture Model and Application Flow

```mermaid
flowchart LR
    TEST["JUnit / Testcontainers<br/>test orchestrator"] --> API["reporting-api<br/>Spring Boot"]
    TEST --> V["Vault sandbox<br/>Database secrets engine"]
    TEST --> DB["PostgreSQL sandbox"]
    API --> AUTH["Spring Vault<br/>ClientAuthentication + SessionManager"]
    AUTH --> V
    V --> DB
    API --> LC["SecretLeaseContainer<br/>rotating secret"]
    LC --> V
    LC --> G["Credential / pool coordinator"]
    G --> P["Pool G1 / G2 / G3<br/>generation switching"]
    P --> DB
    TEST -. "inject faults / assert" .-> G
```

Prepare a **test-only** environment, using Testcontainers or equivalent containers:

1. **PostgreSQL** with database `appdb`, table `report_data` holding a few synthetic rows, and an admin account dedicated to the Vault Database plugin.
2. **Vault** with an appropriate auth method and the Database secrets engine mounted at `database`; configure `postgresql-database-plugin` pointing to the PostgreSQL hostname **on the same container network**.
3. Dynamic role `reporting-readonly` with `creation_statements` creating test users granted `SELECT` and `revocation_statements` properly revoking users/privileges. Configure short `default_ttl` and `max_ttl` to observe multiple rotation rounds without making them so short that startup/CI noise dominates results.
4. The application's Vault policy grants only `read` on `database/creds/reporting-readonly` plus required renew permissions per Vault ACL. The test administrator uses **separate** credentials to proactively revoke leases/tokens or configure backends.
5. The application includes `SecretLeaseContainer`, a datasource/pool-switching component, and an endpoint **executing real queries**. Tests observe request results, lease generations, active connection counts, and metrics.

### Example Sandbox Vault Role Configuration

Assuming the test operator enabled `database` and created `database/config/appdb` with an admin PostgreSQL connection:

```bash
# Illustrative command for an isolated test environment only.
vault write database/roles/reporting-readonly \
  db_name=appdb \
  creation_statements='CREATE ROLE "{{name}}" WITH LOGIN PASSWORD '\''{{password}}'\'' VALID UNTIL '\''{{expiration}}'\''; GRANT CONNECT ON DATABASE appdb TO "{{name}}"; GRANT USAGE ON SCHEMA public TO "{{name}}"; GRANT SELECT ON ALL TABLES IN SCHEMA public TO "{{name}}";' \
  default_ttl=90s \
  max_ttl=4m
```

In real runs, place SQL statements into a **test-harness fixture file** to avoid shell quoting bugs, grant least PostgreSQL privileges, verify the plugin handles renew/revoke properly, and apply `ALTER DEFAULT PRIVILEGES` if tests create new tables. The example above does not itself initialize the Database secrets engine, PostgreSQL admin role, or container network.

Example workload policy:

```hcl
path "database/creds/reporting-readonly" {
  capabilities = ["read"]
}
```

Lease renewal permissions are governed by Vault ACLs and the corresponding `sys/leases/renew` endpoint by version/configuration; test with a real token before granting extra permissions. Never grant `sudo` or global `sys/leases/revoke-prefix` to a workload just to enable rotation.

### Beware Short TTLs in Tests

`SecretLeaseContainer` has a default **expiry threshold** around **1 minute** and minimum renewal around **10 seconds** in Spring Vault documentation. If you set a `20s` lease TTL while keeping a `60s` threshold, the container may consider the lease nearly expired from the start. Tests will behave erratically and become sensitive to CI machine speed.

Pick one of two approaches:

- **Real integration:** TTL around 90 seconds or longer, max TTL wide enough for several cycles plus pool warm-up time; tune thresholds if needed.
- **Deterministic unit tests:** use fake clocks/schedulers and controlled callbacks to test generation logic **without waiting for real wall-clock time**.

In real applications, never copy lab TTLs into production config. Production TTLs must be designed from threat models, pool creation time, and service requirements.

## 5. Application State Machine During Rotation

A resilient application has more than just two states ("has credential / no credential"). At a minimum model:

```mermaid
stateDiagram-v2
    [*] --> UNREADY
    UNREADY --> ACTIVE: Receive C1 and pool G1 health check
    ACTIVE --> PREPARING: Receive C2 from Vault
    PREPARING --> ACTIVE: G2 fails, G1 still valid
    PREPARING --> SWITCHING: G2 health check OK
    SWITCHING --> ACTIVE: Swap G1 -> G2, drain G1
    ACTIVE --> DEGRADED: Active lease revoked/expired
    DEGRADED --> PREPARING: Request C3 or bounded retry
    DEGRADED --> UNREADY: No valid credentials left
    UNREADY --> PREPARING: Vault/DB recovered
```

Code-level invariants:

- Every credential set has a `leaseId` and a monotonically increasing **internal generation number** (*generation*); **never infer ordering by comparing lease IDs**, which are opaque strings.
- Issue new connections exclusively from the **currently active pool**. Pool transitions must perform atomic swaps with reference counting/draining for active requests.
- A candidate is activated only after **valid schema, successful TLS/DB connection, and passing probe query**.
- `SecretLeaseExpiredEvent` for L1 must never invalidate an already-active L2/L3.
- Under duplicate events, retries, or async callbacks, pool counts must never grow unboundedly nor revert to old credentials.
- After errors, the system must have a recovery path; while lacking valid credentials, readiness drops and requests fail cleanly.

**Boundary note:** Spring Vault emits lease events as the client polls/reconciles; Vault does not push instant notifications to every JVM. Therefore verify both DB-side signals and retries when the backend already revoked credentials before the client received `SecretLeaseExpiredEvent`.

## 6. Java Example: Testable Multi-Generation Pool Management

To write unit tests independent of HikariCP or Vault, separate credential ingestion logic from pool creation. The Java 17 example below is a **simplified coordination core**, omitting full active JDBC transaction tracking; `PoolHandle.retire()` must be implemented by blocking new checkouts and draining old connections.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record CredentialCandidate(
        long generation,
        String expectedPreviousLease,
        String leaseId,
        String username,
        String password) {

    CredentialCandidate {
        if (generation <= 0 || leaseId == null || leaseId.isBlank()
                || username == null || username.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalArgumentException("Invalid credential");
        }
    }

    @Override public String toString() {
        return "CredentialCandidate[REDACTED]";
    }
}

interface PoolHandle {
    boolean probe(); // Verify real connection/query works.
    void retire();   // Block new checkouts; drain and close old pool.
}

interface PoolFactory {
    PoolHandle create(CredentialCandidate candidate);
}

public final class RotationGate {
    private record Active(long generation, String leaseId, PoolHandle pool) {}

    private final PoolFactory factory;
    private final AtomicReference<Active> active = new AtomicReference<>();

    public RotationGate(PoolFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public boolean promote(CredentialCandidate candidate) {
        PoolHandle next = factory.create(candidate);
        if (!next.probe()) {
            next.retire();
            return false;
        }

        while (true) {
            Active old = active.get();
            if (old == null && candidate.expectedPreviousLease() != null) {
                next.retire();
                return false;
            }
            if (old != null &&
                    (candidate.generation() <= old.generation()
                    || !old.leaseId().equals(candidate.expectedPreviousLease()))) {
                next.retire();
                return false;
            }
            Active replacement = new Active(
                    candidate.generation(), candidate.leaseId(), next);
            if (active.compareAndSet(old, replacement)) {
                if (old != null) old.pool().retire();
                return true;
            }
        }
    }

    public void expireIfCurrent(String leaseId) {
        while (true) {
            Active old = active.get();
            if (old == null || !old.leaseId().equals(leaseId)) return;
            if (active.compareAndSet(old, null)) {
                old.pool().retire();
                return;
            }
        }
    }

    public String activeLeaseId() {
        Active current = active.get();
        return current == null ? null : current.leaseId();
    }

    public boolean canServe() {
        Active current = active.get();
        return current != null && current.pool().probe();
    }
}
```

Key characteristics of this pattern:

- `expectedPreviousLease` requires the next rotation step to chain directly from the **currently active lease**. Initial creation uses `null`; an old L1 event arriving after L3 is rejected.
- `generation` must be assigned by the **lifecycle coordinator** in accepted event order; Spring Vault **does not supply such a generation ID**. If callbacks run multi-threaded, serialize events through an ordered queue and cross-check `previousLease` from `SecretLeaseRotatedEvent`.
- `probe()` in unit tests is a fake; in real integration it must **open a new connection and query the DB**. Never rely solely on `DataSource.isWrapperFor(...)` or object state to claim credentials are valid.
- `retire()` is a **contract**: never abruptly kill transactions using old connections before the drain deadline. Production implementations must coordinate checkouts, active request counts, transaction timeouts, and old-lease deadlines.
- If pool G2 fails to initialize, retain G1 **only while G1's credentials remain accepted by the backend**. If G1 expired/was revoked, transition to unready.

In real integration, guard `factory.create(...)`/`probe()` with timeouts, close cleanup in `finally`, bound concurrent candidates, and support recovery from `active=null`. This example focuses on testable invariants, not a full production Hikari pool manager.

## 7. Deterministic Unit Tests: Traversing Three New Rounds and Two Failures

A test can use fake pools to verify generation-switching rules **immediately**, without waiting for Vault TTLs. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class RotationGateTest {
    static final class FakePool implements PoolHandle {
        boolean healthy;
        boolean retired;
        FakePool(boolean healthy) { this.healthy = healthy; }
        @Override public boolean probe() { return healthy && !retired; }
        @Override public void retire() { retired = true; }
    }

    static final class FakeFactory implements PoolFactory {
        final List<FakePool> created = new ArrayList<>();
        String failLeaseId;
        @Override public PoolHandle create(CredentialCandidate c) {
            FakePool p = new FakePool(!c.leaseId().equals(failLeaseId));
            created.add(p);
            return p;
        }
    }

    private static CredentialCandidate next(
            long generation, String previous, String lease) {
        return new CredentialCandidate(
                generation, previous, lease,
                "test-user-" + generation,
                "test-password-" + generation);
    }

    @Test
    void continuesServingAfterThreeRotations() {
        FakeFactory factory = new FakeFactory();
        RotationGate gate = new RotationGate(factory);

        assertTrue(gate.promote(next(1, null, "L1")));
        assertTrue(gate.canServe());

        assertTrue(gate.promote(next(2, "L1", "L2")));
        assertEquals("L2", gate.activeLeaseId());
        assertTrue(gate.canServe());

        assertTrue(gate.promote(next(3, "L2", "L3")));
        assertEquals("L3", gate.activeLeaseId());
        assertTrue(gate.canServe());

        assertTrue(factory.created.get(0).retired);
        assertTrue(factory.created.get(1).retired);
        assertFalse(factory.created.get(2).retired);

        gate.expireIfCurrent("L1"); // Late old event.
        assertEquals("L3", gate.activeLeaseId());
        assertTrue(gate.canServe());
    }

    @Test
    void doesNotPromoteUnhealthyOrStaleCredential() {
        FakeFactory factory = new FakeFactory();
        RotationGate gate = new RotationGate(factory);
        assertTrue(gate.promote(next(1, null, "L1")));

        factory.failLeaseId = "L2";
        assertFalse(gate.promote(next(2, "L1", "L2")));
        assertEquals("L1", gate.activeLeaseId());

        factory.failLeaseId = null; // Backend recovers.
        assertTrue(gate.promote(next(2, "L1", "L2")));
        assertTrue(gate.promote(next(3, "L2", "L3")));

        assertFalse(gate.promote(next(2, "L1", "L2")));
        assertEquals("L3", gate.activeLeaseId());
        assertTrue(gate.canServe());
    }
}
```

This test verifies **three credential generations**, not merely three renewal calls. It also checks the health gate, recovery after failure, stale events, and old-pool retirement. Fake `retire()` only sets a boolean; real HikariCP/DB tests later prove zero connection leaks and proper handling of active transactions.

**Important limitation:** an application must not assume a third event fires if the second event failed. Recovery paths require bounded retries or requesting fresh dynamic credentials per Vault state; `expectedPreviousLease` lets tests detect chain breaks instead of silently attaching the wrong pool. In real tests, if the source already revoked L1, transition to unready and request new credentials with a valid Vault session.

## 8. Connecting Spring Vault Lease Events to the Coordinator

In Spring Vault, register paths on `SecretLeaseContainer` and attach listeners **before starting the container**. Abbreviated example:

```java
SecretLeaseContainer leases =
        new SecretLeaseContainer(vaultOperations, taskScheduler);
RequestedSecret requested = leases.requestRotatingSecret(
        "database/creds/reporting-readonly");

leases.addLeaseListener(new LeaseListenerAdapter() {
    @Override
    public void onLeaseEvent(SecretLeaseEvent event) {
        if (!requested.equals(event.getSource())) return;

        if (event instanceof SecretLeaseRotatedEvent rotated) {
            // rotated.getPreviousLease() and getCurrentLease()
            // help identify the L1 -> L2 link; sync with active state.
            enqueueForPoolWarmup(rotated);
        } else if (event instanceof SecretLeaseCreatedEvent created) {
            // Initial issuance event; also initializes the pool.
            enqueueForPoolWarmup(created);
        } else if (event instanceof SecretLeaseExpiredEvent expired) {
            invalidateIfStillActive(expired.getLease());
        } else if (event instanceof AfterSecretLeaseRenewedEvent renewed) {
            recordRenewedTtl(renewed.getLease());
        }
    }

    @Override
    public void onLeaseError(SecretLeaseEvent event, Exception error) {
        if (requested.equals(event.getSource())) {
            recordLeaseErrorWithoutSecrets(error);
        }
    }
});
// When managing manually: call afterPropertiesSet() then start() once.
// If declared as a Spring-managed bean, avoid calling start() a second time.
```

`enqueueForPoolWarmup`, `invalidateIfStillActive`, `recordRenewedTtl`, and `recordLeaseErrorWithoutSecrets` are **application pseudocode**, not built-in Spring Vault APIs. You must implement a bounded executor preserving order per requested path, then map `created.getSecrets()` to credentials, `created.getLease()` to lease ID, and invoke `RotationGate`/the pool manager. Do not copy this snippet as a standalone class without imports and bean wiring.

**Event type check ordering is crucial:** `SecretLeaseRotatedEvent` is a subclass of `SecretLeaseCreatedEvent`. If you check `SecretLeaseCreatedEvent` first, rotation events fall into the "initial issuance" branch, skewing round-counting tests. The snippet above handles `rotated` first.

Spring Vault has its own thresholds and scheduler; expire/rotate events **do not mean Vault guarantees old credentials stay valid until your callback finishes**. For strict continuous SLAs, prepare the new set *before* the old deadline, switch pools cleanly, and only then revoke the old set when allowed. Default `requestRotatingSecret` does not itself create overlapping credentials for zero downtime.

## 9. Integration Testing: Running Across Multiple Real Credentials

`RotationGate` unit tests protect internal logic. **Integration tests** must traverse the real layers: Vault creates the user, PostgreSQL accepts it, the pool opens/closes connections, and the API returns business results.

### 9.1. Successful Verification Sequence

1. Start **isolated** PostgreSQL and Vault instances on a container network, creating schema `report_data` and a read role.
2. Configure Spring Vault login with a **test** token/role. Prefer workload auth mimicking production; if using a direct test token, document clearly that this test **does not verify workload login**.
3. Start `SecretLeaseContainer`. Wait for `SecretLeaseCreatedEvent` via a bounded latch or condition. Verify pool G1 opens a **new physical connection** and `SELECT current_user, COUNT(*) FROM report_data` succeeds.
4. Trigger a **new round**: let L1 hit its non-renewable limit, or drive rotation via a fixture-permitted mechanism; wait for `SecretLeaseRotatedEvent` and verify C2/L2 differ from before. Repeat to obtain C3/L3 and C4/L4.
5. After each round, continuously run real queries from one or more threads; verify `current_user` on **new connections** matches Cn and generation state increases.
6. Verify G(n-1) serves no **new checkouts**, drains, and closes within timeout. Once the backend revokes the old lease, attempt opening a new connection with the old credentials and verify behavior per PostgreSQL/plugin semantics; do not assume already-open sessions drop immediately.
7. Stop the container and revoke test tokens/leases; verify no unexpected test users remain in the database.

### 9.2. Waiting Conditions in Tests

**Never use** `Thread.sleep(120000)` to "wait for rotation." Schedulers, JVM pauses, Docker latency, and the Vault backend make such tests both slow and flaky.

Use conditional polling with a deadline, such as Awaitility:

```java
await()
    .atMost(Duration.ofMinutes(5))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        assertEquals("L3", rotationState.activeLeaseId());
        assertTrue(reportingService.canReadDatabase());
    });
```

`L3` here is a **symbolic value** for a test double; with a real Vault, lease IDs are unpredictable. In integration tests, wait for `generation >= 3`, verify the lease ID **differs from the previous lease**, and read real application state. On timeout, report stage/generation and error code without dumping raw secret responses into test logs.

### 9.3. Reading the Actual User from a Real Connection

Example `JdbcTemplate` check verifying the active PostgreSQL user:

```java
String databaseUser = jdbcTemplate.queryForObject(
        "SELECT current_user", String.class);
long rowCount = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM report_data", Long.class);

assertNotNull(databaseUser);
assertTrue(rowCount >= 0);
```

When verifying a new generation, ensure `JdbcTemplate` points to the **active new datasource** and a fresh connection. If a transaction/scope already held an old connection beforehand, `current_user` may still reflect the old user—which is **evidence to inspect**, not necessarily a bug if the transaction started before the swap and is within the drain window.

## 10. Mandatory Failure Matrix: Multiple Rounds Expose Subtle Bugs

| Scenario | How to Stage in Sandbox | Assertions Required |
|---|---|---|
| **F1 — Renewal succeeds** | Configure role allowing renewals before max TTL | Lease ID unchanged; pool is not needlessly rebuilt |
| **F2 — Multiple rotations** | Let lease hit limit, repeat at least three times | G1 → G2 → G3 → G4, each generation serves real requests |
| **F3 — New pool health check fails** | Temporarily reject candidate connections or block DB | No swap; error recorded; recovers when DB is ready |
| **F4 — Late old-lease expiry event** | Emit L1 event after G3 is active | G3 stays open, generation does not decrease |
| **F5 — Duplicate/late rotation event** | Replay L2 event after G3 is active | No spurious active pool created, no revert to L2 |
| **F6 — Token revoked** | Sandbox admin revokes service token T owning L2 | T rejected; related leases handled; re-login T2, issue L3, switch pool |
| **F7 — Vault timeout during rotation** | Briefly drop network from app to Vault | Bounded retries; never use stale overdue credentials; recovers when network returns |
| **F8 — Slow/failing DB revocation** | Break Vault→DB during revocation | Signals revocation failure/irrevocable lease; does not report clean teardown |
| **F9 — Multiple replicas** | Run 2–3 instances with separate leases | One instance rotating/revoking does not break others due to shared tokens |
| **F10 — Mid-round restart** | Restart JVM after receiving L2 but before swap | Properly initializes fresh session/credentials without relying on lost RAM state |
| **F11 — Token max TTL and renew fails** | Tune sandbox role/token to force re-login | Does not expect old lease renewal to rescue token; creates new session and credentials |
| **F12 — Concurrent load** | Run read-only requests across 10 rotation rounds | Throughput/latency meet SLO, no uncontrolled errors, no leaks |

Some tests must **separate test cases**: for example, token revocation can invalidate credentials before a new candidate is ready. In that case, the right criterion is **fail closed + recover within a defined budget**, rather than demanding 100% request success when security required forced revocation.

## 11. Soak Testing and Resource Leak Control

Memory leaks and connection leaks often surface only after many rounds, as each rotation opens another pool, leaves schedulers/listeners running, or caches old credentials.

Design a **bounded soak test**, e.g., 10 rounds with ~20 DB read requests per round (numbers are illustrative test targets):

```text
for generation in 1..10:
    wait until new lease/credential is ACTIVE
    assert fresh DB connection passes SELECT
    submit 20 read-only requests during next rotation window
    verify result correctness and per-generation error rate
    verify old pool drains and new checkouts use current pool
    record live connections, pool count, lease age and failures

after all rounds:
    assert one active pool per process
    assert no unbounded growth in threads, pools or live connections
    assert no dynamic DB users left beyond expected active leases
    inspect logs/traces for secret leakage
```

Track **pools created/closed**, total PostgreSQL JDBC connections, heap trend, and scheduler/worker thread counts; distinguish resources validly draining from resources overdue for cleanup. Never rely solely on `System.gc()` or single-point heap object counts to conclude there is no leak.

If the backend creates a new user each round, monitor **active DB roles** within test scope; after successful TTL/revocation, old user counts should drop per plugin behavior. If revocation fails, report the real error and clean up manually per sandbox runbook—never "force" delete traces just to turn a test green.

### What Do Multiple Replicas Do Differently?

Two `reporting-api` replicas **should not share one long-lived service Vault token** if one replica stopping can revoke that token. Each replica should own its session/leases/credentials per architectural policy, track its own generations, and never overwrite another replica's runtime configuration.

If a use case requires the same static credential across all replicas, tests must evaluate synchronized cutover across old/new windows, unlike per-instance dynamic-secret leases. Never apply identical test assumptions to both models.

## 12. Observability: What Must Metrics Prove?

For testing and operations, emit signals containing zero secrets:

| Metric / Event | Meaning |
|---|---|
| `vault_login_total{result}`, `vault_token_renew_total{result}` | Separates session/token events from secret leases |
| `vault_lease_renew_total{result,role}` | How many times leases renewed and whether errors occurred |
| `vault_secret_rotation_total{result,role}` | New credential sets issued, errors/timeouts |
| `app_pool_generation_active` | Generation increases monotonically, never drops backward |
| `app_pool_switch_duration_seconds` | How long new pool warm-up and swap take |
| `app_pool_old_active_connections` | Whether old pools drain on time |
| `app_db_authentication_failures_total` | Failures from expired/transitioning credentials |
| `app_readiness_state` | Whether the app has valid credentials/pools to serve |

These are **illustrative application-defined metric names**, not guaranteed default metrics exported by Spring Vault.

Never put usernames, passwords, Vault tokens, dynamic lease IDs, or arbitrary tenant-identifying secret paths into **labels**. Lease IDs can be used internally for state correlation, while exporting numeric/bounded generation codes in metrics to prevent leaks and label cardinality explosions.

In integration tests, assert on both **metric changes** and **business outcomes**. A `rotation_success=1` metric alone does not prove active connections use the new credentials; pair it with real DB queries and pool inspection.

## 13. Anti-Patterns That Create "False-Green" Tests

| Insufficient Test | Why the Conclusion Is Wrong | What to Test Instead |
|---|---|---|
| Reading `database/creds` three times and asserting different usernames | Only tests Vault user creation, not app usage of new users | Call business/JDBC APIs through the active pool each round |
| Counting three `AfterSecretLeaseRenewedEvent`s as three rotations | Renewals typically retain the same lease/credential | Count `SecretLeaseRotatedEvent` and verify different lease IDs |
| Fake `DataSource` returning true for all queries | Bypasses real PostgreSQL auth failures | Integration test opening physical connections and running queries |
| Fixed `Thread.sleep` duration | Depends on CI timing; does not prove conditions happened | Await conditions, deadlines, and generation state |
| Updating only username/password in an object after event | Already-open JDBC connections retain old identity | Build/warm up new pool and drain old pool |
| Assuming all events arrive in order | Slow/duplicate callbacks can corrupt state | Test stale expiries, duplicate rotations, generation guards |
| Running app with root/admin token | Fails to test workload permissions/renew and missing privileges | Test with least-privilege role/policy |
| Skipping token-revocation tests | Misses cascading revocation of dynamic leases | Inject token revocation before lease TTL |
| Not measuring connections after 10 rounds | Gradual leaks go unnoticed | Compare pool/connection counts and cleanup |
| Printing full `VaultResponse` on test failure | Leaks plaintext in CI logs | Log error codes/generations; verify sanitized output |

## 14. Acceptance Criteria and How to Read Results

To conclude **an application keeps running across multiple rotations**, retain a test report containing:

1. **Environment:** Vault, PostgreSQL, Spring Vault, Java, and Testcontainers versions; auth method, role policy, TTL/max TTL/threshold settings.
2. **Round count:** at least three consecutive *new credential* rounds (G1→G2→G3→G4) plus intermediate renewals if supported.
3. **Evidence after each round:** new lease ID (abbreviated/masked), database user on a **new** connection, business query PASS, warm-up/swap duration, old pool retirement/draining.
4. **Failure evidence:** token revocation, Vault timeouts, DB auth failures, and stale events all follow policy. Document permitted disruptions and recovery time bounds.
5. **Resource health:** connection counts, pool counts, remaining DB users, schedulers/listeners, with zero unbounded growth.
6. **Zero secret leakage:** CI logs, application logs, traces, and test reports contain no real usernames/passwords, signed JWTs, or Vault tokens.

### Illustrative Test Report Template

| Round | Active Lease | Query on New Connection | Old Pool | Result |
|---|---|---|---|---|
| G1 | L1 (real ID masked) | PASS | None yet | PASS |
| G2 | L2 | PASS with C2 | G1 retired/drained | PASS |
| G3 | L3 | PASS with C3 | G2 retired/drained | PASS |
| G4 | L4 | PASS with C4 | G3 retired/drained | PASS |
| Late L1 event | Still L4 | PASS with C4 | No impact on G4 | PASS |
| Brief Vault fault | L4 or unready per TTL | Within chosen SLA | Revoked set not used | PASS if recovered per policy |

This is an **expected-result template**, not an actual project test run. Mark "PASS" only once your test runner has collected the corresponding evidence.

## 15. Hands-On Exercises

**Scenario A — Multiple rotations yet pool never swaps.** A Spring Boot service receives three `SecretLeaseRotatedEvent`s with distinct lease IDs, yet PostgreSQL `current_user` from the app stays stuck on round one's user. Describe possible causes, an instrumentation strategy, and an integration test suite sufficient to isolate the bug.

**Scenario B — Connection failure on round three.** G1 and G2 work fine; while preparing G3, Vault returns credentials yet PostgreSQL rejects the new user. Define when G2 may be kept, when to transition to unready, how to bound retries, and how to avoid creating dozens of junk DB users.

**Scenario C — Token revocation and late events.** After G3 is active, the token of the session that issued L2 is revoked and `SecretLeaseExpiredEvent(L2)` arrives afterward. Write an assertion ensuring G3 is not invalidated by L2, and analyze the risk if G3 was also issued under that same revoked session/token.

**Scenario D — 10 rounds, multiple replicas.** Two independent replicas rotate 10 times; one replica restarts mid-pool-switch. Design a test checking readiness, token/lease ownership, DB user cleanup, pool counts, and permitted disruption. Distinguish genuine errors from valid drain windows.

**Scenario E — Switching engines.** If the credential is a KV v2 API key, a static DB role, a Transit key, or a PKI certificate, which assertions must change? Explain why you cannot always assert on a `new lease_id`.

A complete solution clearly separates **events in Vault**, **state in the JVM**, **target-system serviceability**, **failure safety policies**, and **measurable multi-round evidence**.

## 16. Official References

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, events, TTL tuning, session/lease coordination, and PKI.
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): `requestRotatingSecret`, lifecycle, and renew/rotate behavior.
- [Spring Vault — SecretLeaseRotatedEvent Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseRotatedEvent.html): rotate events and previous/current leases.
- [Spring Vault — SecretLeaseCreatedEvent Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html): `getSecrets()` and `getLease()`.
- [Spring Vault — Lease Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/Lease.html): lease ID/TTL/renewable.
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease limits and revocation.
- [HashiCorp Vault — PostgreSQL database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases/postgresql): creating and revoking dynamic database credentials.
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases): dynamic vs. static roles and rotation policies.
- [Testcontainers for Java — Documentation](https://java.testcontainers.org/): managing integration containers in tests.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): structured Java testing and assertions.
