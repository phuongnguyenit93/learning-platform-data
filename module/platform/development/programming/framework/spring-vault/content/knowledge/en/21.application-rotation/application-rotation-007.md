# Handling Active Connections When Old Credentials Are Revoked

## 1. The Credential Rotation Problem in Applications

In the **SPRING_VAULT** module, Java applications typically use `VaultTemplate` to authenticate with HashiCorp Vault via a workload identity, fetch **dynamic database credentials**, and connect to PostgreSQL, MySQL, or another service. Vault can issue temporary usernames/passwords accompanied by a `lease_id` and TTL; the application needs to use them, renew them, or replace them as the lease nears expiration.

The problem arises when **old credentials are revoked while the application still has active connections**. A connection pool can hold dozens of TCP connections already authenticated with the old username/password. If you merely swap the password in a Java variable when Vault issues new credentials, existing connections do not re-authenticate automatically, in-flight transactions can fail, and some new connections may still attempt to use old credentials.

For example: the Orders service uses HikariCP. Vault issues account `v_orders_a` with lease `L1` and a 20-minute TTL, then later needs to rotate to `v_orders_b` with lease `L2`. Simultaneously:

- Request A is executing a transaction using a connection from `v_orders_a`.
- Request B is about to borrow a new connection from the pool.
- A background job has just received a rotation signal from Spring Vault.
- Vault or a DBA may revoke `v_orders_a` before A finishes.

The goal is to **route new requests to the new credentials, drain old transactions, and handle early revocation**. Zero downtime requires coordinating TTLs, the backend, the pool, and retries.

### Expected Outcomes

After this lesson, you will be able to distinguish Vault leases from connection state, build a two-generation pool-switching workflow, handle in-use connections and errors when credentials are revoked, design `SecretLeaseContainer` usage with `RequestedSecret.rotating(...)`, and test recovery in Java applications.

## 2. Credentials, Leases, Connections, and Transactions Are Four Distinct Objects

| Object | Managed By | During Rotation or Revocation |
| --- | --- | --- |
| **Vault login token** | Auth method, `LifecycleAwareSessionManager` | Can be renewed/re-logged in to keep calling the Vault API. A new token does not automatically create a new database user. |
| **Dynamic secret lease** | Vault database secrets engine, `SecretLeaseContainer` | Has a TTL, `lease_id`, and renewability status; revocation can delete or remove privileges from the DB user. |
| **JDBC connection** | Driver, database, HikariCP, or another pool | Holds an already-authenticated session with the DB. Changing configuration passwords does not change the existing session. |
| **Transaction / business request** | Application, Spring transaction manager | May hold a connection throughout the transaction. When the backend terminates the session, the transaction can roll back or fail mid-flight. |

An unexpired login token does not prove database credentials remain valid: `VaultTemplate` may be using a new token while open connections still carry the old DB identity.

**Revocation behavior depends on the database and the revocation statements.** The backend may only block new logins or may terminate running sessions. PostgreSQL has constraints when dropping roles that still own sessions/dependent objects. Always test against your exact backend and Vault configuration; never assume every TCP connection stays alive or drops immediately.

### Cases Beyond Dynamic Database Credentials

- **KV v2 static secret:** carries versions and metadata; updating a value in Vault does not generate an automatic connection-pool replacement event for every application. If a static password is changed externally, a dedicated refresh mechanism is needed.
- **Transit encryption:** rotating Transit encryption keys does not require replacing JDBC connections; ciphertexts can carry key versions and separate decryption policies.
- **PKI certificate:** replacing a certificate in a keystore does not automatically switch open TLS sessions; TLS clients/servers have their own mechanisms for reloading key material and closing connections.
- **Vault token / lease:** login token TTL expiration can affect child leases depending on token hierarchy; never treat token renewal or re-login as a database credential rotation.

## 3. What Happens When Old Credentials Are Revoked?

Suppose pool P1 uses `user_a` and pool P2 uses `user_b`. There are four connection states to consider:

| State at Revocation Time | Possible Consequence | What the Application Must Do |
| --- | --- | --- |
| **Idle** in P1 | Connection remains open but may have lost privileges or been terminated by the backend. | Do not issue new checkouts from P1; close/evict old connections. |
| **Borrowed** from P1, SQL not started yet | The first SQL statement may fail because the session was killed or privileges revoked. | Detect error, roll back, and retry only when safe. |
| **Active transaction** via P1 | A statement can fail mid-transaction; commit status must be verified. | Mark transaction failed, roll back if possible; never switch to P2 mid-transaction. |
| **New checkout** after P2 is published | If the router still points to P1, requests can use old credentials. | Switch routing atomically; all new checkouts must select P2. |

Do not try to "swap username/password" on an already-open `Connection`. A JDBC `Connection` is typically bound to the session/authentication established by the server at connect time. Even when a pool supports mutating credential properties at runtime, old connections still have their own lifecycle; the easier-to-control approach is **building a new pool and shifting traffic**.

### Three Verifiable Goals

1. **No new checkouts from the old pool** once the system publishes the new pool.
2. **Already-started operations stay pinned to a single pool generation**, avoiding switching connections mid-transaction.
3. **The old pool is closed** once active operations finish or after a policy-defined drain deadline; all revocation-related errors are reported and classified.

Uninterrupted transition depends on whether Vault/the DB permits **two credentials to coexist** during cutover.

## 4. Cutover Strategy: Prepare, Switch, Drain, Retire

A safer workflow than mutating passwords directly:

~~~mermaid
sequenceDiagram
    participant V as Vault / Database backend
    participant R as Rotation coordinator
    participant P2 as Pool P2 (new credential)
    participant Route as Request router
    participant P1 as Pool P1 (old credential)
    participant Req as In-flight request
    R->>V: Request credential C2 + lease L2
    V-->>R: C2 / L2
    R->>P2: Initialize pool and run probe query
    P2-->>R: Health-check PASS
    R->>Route: Publish P2 atomically
    Route->>P2: New checkouts
    Req->>P1: Finish SQL/transaction while still valid
    R->>P1: Stop new checkouts; wait for drain
    P1-->>R: In-flight operations = 0
    R->>P1: Close old pool
    R->>V: Revoke L1 if policy and permissions allow
~~~

The order in this diagram applies when **we control when L1 is revoked**. If the lease already expired or Vault revoked it before P2 was ready, you cannot rescue a transaction already terminated by the backend simply by swapping pools. In that case, the application must recover at the business layer.

### Phase 1 — Prepare

Read or receive credential C2 and create **a new HikariDataSource** with `username`/`password` C2, matching P1's SSL/driver/options. Test a real connection and minimal query with a timeout and bounded connections. Do not treat "Vault returned credentials" as proof that the database is ready to accept C2; user creation or propagation delays can occur.

If prepare fails, **do not publish P2**. Keep P1 if still valid and retry within bounds; if L1 is already revoked, report degraded/unready.

### Phase 2 — Switch

Once P2 passes its health check, publish the pointer **atomically**: new operations pick P2, while operations already holding P1 finish on P1. Avoid arbitrarily swapping a singleton `DataSource` mid-way through a Spring `@Transactional` method.

### Phase 3 — Drain

Mark P1 **retiring**, block new borrows, count operations still using P1, and close it when in-flight reaches 0. Set a drain deadline for hung jobs/leaked connections that is shorter than the old lease's remaining time.

Closing P1 while operations remain can force rollbacks; ensure timeouts, idempotency, and failure handling are in place.

### Phase 4 — Retire

Close P1 and verify active connections/sessions drop to 0; if responsible for revoking lease L1, do so according to your designed permissions and procedure. With `SecretLeaseContainer`, verify **who manages renew/revoke** to avoid duplicate revocations or revoking before draining finishes. Never grant `sudo` or `sys/*` to an app merely because it needs to read database credentials.

When you do not control revocation, begin rotation **well before TTL expiration**, accounting for prepare, health check, the longest transaction, and network latency.

## 5. How Does Spring Vault Help Receive Rotation Signals?

With the **database secrets engine**, Vault returns a dynamic secret with `lease_id`, `lease_duration`, and `renewable`. In Spring Vault, `SecretLeaseContainer` tracks a `RequestedSecret`, renewing the lease while permitted or requesting a new secret per policy.

| Mode | How to Register | Meaning for the Application |
| --- | --- | --- |
| `RENEW` | `RequestedSecret.renewable("database/creds/orders-ro")` | Attempts to renew the lease; does not automatically fetch a new credential set upon hitting limits like rotating mode. |
| `ROTATE` | `RequestedSecret.rotating("database/creds/orders-ro")` | Tracks the lease and fetches a new secret at the rotation point per backend/container conditions. |

Common events:

| Event | What Is It Used For? |
| --- | --- |
| `SecretLeaseCreatedEvent` | Receives the initial secret, extracts username/password, and prepares the initial pool. |
| `SecretLeaseRotatedEvent` | Receives replacement credentials and starts the build/switch/drain workflow. |
| `AfterSecretLeaseRenewedEvent` | Tracks lease renewal; no need to swap pools solely because TTL extended. |
| `SecretLeaseExpiredEvent` | Signals credentials may no longer be valid; check readiness and fall back. |
| `SecretLeaseErrorEvent` or `LeaseErrorListener` | Identifies read/renew/revoke failures, records metrics, and applies bounded recovery. |

Depending on version, `SecretLeaseRotatedEvent` is a subtype of `SecretLeaseCreatedEvent`. With multi-branch listeners, **handle rotated before created**, or use one shared branch for both while tracking generation state properly. `getSecrets()` contains sensitive credentials: never log raw events.

### A Very Important Limitation

When the container reaches rotation time, **do not assume the old credential stays valid long enough to drain**. The lease may have hit max TTL or already been revoked by the backend. If "zero downtime" is required, the coordinator must proactively fetch a new credential set **before** the old set expires and control revocation timing where the backend supports it. `SecretLeaseContainer` supplies signals and lifecycle management, but the application itself must swap the datasource/pool and handle active connections.

## 6. Java Pattern: Safely Managing Two Pool Generations with In-Flight Operations

The example below uses **Java 17, HikariCP, and Spring JDBC**. `RotatingJdbcPools` holds a pointer to an active pool. Each operation borrows a `Handle`; the handle stays bound to a specific pool until closed, even if another thread installs new credentials. Pointer swapping and reference-count updates are guarded by the same monitor to prevent races between borrowing and retiring.

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.function.Function;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class RotatingJdbcPools implements AutoCloseable {
    private final Object mutex = new Object();
    private final String jdbcUrl;
    private Generation current;
    private boolean stopped;

    public RotatingJdbcPools(String jdbcUrl) {
        this.jdbcUrl = jdbcUrl;
    }

    public void install(String username, String password) throws SQLException {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(jdbcUrl);
        config.setUsername(username);
        config.setPassword(password);
        config.setMaximumPoolSize(8);
        config.setConnectionTimeout(5000);
        HikariDataSource candidate = new HikariDataSource(config);

        // Validate using the new credentials before publishing.
        try (Connection connection = candidate.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute("SELECT 1");
        } catch (SQLException | RuntimeException failure) {
            candidate.close();
            throw failure;
        }

        Generation old;
        boolean closeOld = false;
        synchronized (mutex) {
            if (stopped) {
                candidate.close();
                throw new IllegalStateException("Pool manager already stopped");
            }
            old = current;
            current = new Generation(candidate);
            if (old != null) {
                old.retiring = true;
                if (old.inFlight == 0) {
                    old.closed = true;
                    closeOld = true;
                }
            }
        }
        if (closeOld) old.pool.close();
    }

    public Handle acquire() {
        synchronized (mutex) {
            if (stopped || current == null) {
                throw new IllegalStateException("No active DB credential");
            }
            current.inFlight++;
            return new Handle(current);
        }
    }

    public final class Handle implements AutoCloseable {
        private final Generation generation;
        private boolean released;

        private Handle(Generation generation) {
            this.generation = generation;
        }

        // A transaction always uses one generation from start to finish.
        public <T> T inTransaction(Function<JdbcTemplate, T> operation) {
            if (released) throw new IllegalStateException("Handle closed");
            var transactionManager =
                new DataSourceTransactionManager(generation.pool);
            var transaction = new TransactionTemplate(transactionManager);
            return transaction.execute(
                status -> operation.apply(new JdbcTemplate(generation.pool)));
        }

        @Override
        public void close() {
            boolean closePool = false;
            synchronized (mutex) {
                if (released) return;
                released = true;
                generation.inFlight--;
                if (generation.retiring && generation.inFlight == 0
                        && !generation.closed) {
                    generation.closed = true;
                    closePool = true;
                }
            }
            if (closePool) generation.pool.close();
        }
    }

    private static final class Generation {
        final HikariDataSource pool;
        int inFlight;
        boolean retiring;
        boolean closed;
        Generation(HikariDataSource pool) { this.pool = pool; }
    }

    @Override
    public void close() {
        Generation old;
        boolean closeOld = false;
        synchronized (mutex) {
            if (stopped) return;
            stopped = true;
            old = current;
            current = null;
            if (old != null) {
                old.retiring = true;
                if (old.inFlight == 0 && !old.closed) {
                    old.closed = true;
                    closeOld = true;
                }
            }
        }
        if (closeOld) old.pool.close();
    }
}
~~~

Usage within an operation:

~~~java
try (RotatingJdbcPools.Handle handle = pools.acquire()) {
    return handle.inTransaction(jdbc -> jdbc.queryForObject(
        "SELECT status FROM orders WHERE order_id = ?",
        String.class, orderId));
}
~~~

**Conditions for using this sample code:**

1. The operation/transaction must finish **before closing the handle**; never return a `Connection`, `ResultSet`, or lazy stream tied to the pool outside the scope.
2. If a transaction spans multiple repository calls, the entire transaction must use the **same handle and transaction manager**. Creating `TransactionTemplate` inside the handle illustrates scoping clearly; production code can pre-cache wrappers and integrate more efficiently with Spring transaction management.
3. When multiple rotation events arrive, **serialize the install process**. The sample only guards pointer publishing, not concurrent P2 probe executions. If P3 is published and a P2 task finishes late, the pool could downgrade without coordinator serialization.
4. This manager closes the old pool when all handles return, **without enforcing a drain deadline or handling leaked handles**. Production systems need timeouts, in-flight metrics, alerts, and forced termination/quarantine policies when limits are exceeded.
5. A borrowed handle does not stop the database from revoking the old username's privileges; an operation can still fail mid-flight. Rollback/retry must be handled at the business layer.

Use `try-with-resources`, track borrowed handles, and never store handles in singletons or unbounded queues.

## 7. Wiring `SecretLeaseContainer` into the Rotation Coordinator

The conceptual wiring example below creates a `RequestedSecret` and listens for new secrets. `rotationExecutor` should be a **single-threaded executor with a bounded queue**, ensuring credential events pass through an ordered queue; add queue-depth metrics and handle rejected tasks. The `RotatingJdbcPools` bean is configured separately with the JDBC URL.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

@Configuration
public class OrdersRotationConfiguration {
    @Bean
    SecretLeaseContainer ordersLeaseContainer(
            VaultOperations vault,
            RotatingJdbcPools pools,
            Executor rotationExecutor) {

        var container = new SecretLeaseContainer(vault);
        RequestedSecret requested =
            RequestedSecret.rotating("database/creds/orders-ro");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) return;

                // RotatedEvent can also be a CreatedEvent.
                if (event instanceof SecretLeaseCreatedEvent created) {
                    Map<String, Object> values =
                        new HashMap<>(created.getSecrets());
                    rotationExecutor.execute(() -> {
                        try {
                            String user = (String) values.get("username");
                            String pass = (String) values.get("password");
                            pools.install(user, pass);
                            // Report READY only after install succeeds.
                        } catch (Exception failure) {
                            // Report unhealthy and retry per policy.
                            // Never log values or password.
                        } finally {
                            values.clear();
                        }
                    });
                } else if (event instanceof SecretLeaseExpiredEvent) {
                    // Check pool/readiness status;
                    // do not assume old connections remain valid.
                }
            }
        });

        container.addRequestedSecret(requested);
        return container; // Spring manages start/stop/destroy.
    }
}
~~~

This is an integration skeleton illustrating **task ordering**. Production code must replace the error-handling block with real telemetry/alerts, validate `username/password` and matching `lease_id`, ignore stale events, configure queue timeouts, and handle executor rejection. Copying the map into an async task keeps secrets on the heap until completion; protect heap/logs, bound the queue, and disallow unauthorized dumps.

**Important:** listening to `SecretLeaseCreatedEvent` and installing P2 is only sufficient when the new secret genuinely arrives **before** revocation disables P1. If `SecretLeaseContainer` emits the event after expiry, the pool switcher still needs to handle disruption. To coordinate proactive overlap, design a **credential rotation orchestrator** authorized to obtain a new lease before expiry and defer old revocation appropriately for the backend, rather than relying solely on an after-the-fact event.

Do not re-register the same `RequestedSecret` every time the workload re-logs in. `LifecycleAwareSessionManager` handles tokens; `SecretLeaseContainer` handles leases; database rotation is the application step applying secrets to consumers.

## 8. Handling Transactions and Retries When the Old Pool Is Invalidated

Even after P2 is published, transactions currently using P1 can be revoked mid-flight. This is a **business-layer failure**, because the DB may return an error right before or right after a write operation.

### Do Not Blindly Retry Every Request

| Operation Type | When the Old Connection Fails | Recommended Policy |
| --- | --- | --- |
| Side-effect-free `SELECT` | Can usually retry after acquiring a connection from P2. | Bounded retries, backoff, timeouts, and error tracking. |
| Writes with clear transactions and guaranteed rollback | Can retry the **entire transaction** if idempotent. | Use idempotency keys or version/CAS conditions. |
| Sending payments, emails, external events | May have produced side effects even if the DB returned an error. | Never auto-retry without deduplication; use outbox/dedupe. |
| COMMIT timeout, uncertain state | May have committed while the client missed the response. | Query by business key/transaction ID before deciding to retry. |
| Authentication error on P1 checkout | Likely caused by revoked credentials. | Switch to P2 if ready; measure failure and block further P1 checkouts. |

Do not treat every `SQLException` or HTTP `403` as an expired-credential error: distinguish SQLState, vendor error codes, DNS, network partitions, deadlocks, connection timeouts, and Vault ACLs. For example, SQLState `28xxx` typically relates to authorization/authentication errors, though exact codes and behavior depend on driver/backend.

### Transactions Must Stay Within One Generation

Correct flow:

~~~text
Request / Business transaction
     |
     +--> acquire Handle(P1) --------> SELECT / UPDATE / COMMIT
                                      |
                                      +--> close Handle(P1)

                     ROTATE P1 -> P2

Request started after publish --> acquire Handle(P2) -> ...
~~~

Never swap connections mid-transaction or violate consistency rules by continuing a P1 transaction with a P2 statement. When P1 fails after revocation, the transaction normally must roll back, and only then decide whether to retry a **fresh operation** from the beginning if business semantics allow.

## 9. Drain Deadlines, Readiness, and Controlled Rollback

### Finite Deadlines

Hung operations can pin P1 indefinitely. Track `in_flight_per_generation`, `retiring_age_seconds`, `old_pool_active_connections`, and **max drain duration**. Once exceeded, choose to abort operations or pull the instance out of traffic per SLO.

If L1 expires in 30 seconds while transactions run for 5 minutes, you must increase overlap, shorten transactions, or accept rollbacks.

### Startup and Shutdown

**Startup:** readiness passes only after credentials are received, the pool is built, and the DB probe succeeds.

**Shutdown:** stop accepting traffic, drain up to the deadline, close pools, and then revoke leases if authorized; never revoke credentials still shared by other replicas.

**Failed rotation:** keep P1 if still valid and retry before expiry; if already revoked, report unready. Prevent a late P2 event from overwriting a newer P3 generation.

### Multiple Replicas

Each replica should have its own session manager, leases, and pools whenever feasible. If sharing credentials, define lease ownership and revocation permissions clearly to avoid disrupting the entire cluster.

## 10. What Must Integration Tests Prove?

Test with a real Vault and database in a lab configured to create/revoke users. Mocking `VaultTemplate` cannot verify effects on live DB sessions.

| ID | Scenario | Outcome to Verify |
| --- | --- | --- |
| ROT-01 | P1 active; C2/L2 issued; P2 build PASS | P2 published only after health check; new checkouts use C2. |
| ROT-02 | Request A already acquired P1 while P2 is published | A retains P1 until completion; never switches transaction manager/connection mid-flight. |
| ROT-03 | P1 has two handles, one closes | P1 is not closed yet; closes when the last handle returns. |
| ROT-04 | P2 cannot connect (bad credential/TLS) | P2 is cleaned up; P1 stays active if valid; explicit rotation error recorded. |
| ROT-05 | Credential C1 revoked before A commits | A receives real error; controlled rollback/retry, never reports false success. |
| ROT-06 | P3 event arrives after P2, but P2 finishes late | P3 remains the active pool; generation never moves backward. |
| ROT-08 | Vault token re-logins while old lease has not rotated | Does not duplicate secret registrations or swap pools if credentials did not change. |
| ROT-09 | L1 revoked, Pod shutdown | Verify session state per backend and drain before closing pools. |

A useful concurrency test uses **`CountDownLatch`**:

1. Thread A acquires P1, starts a transaction, and waits on the latch between two SQL statements.
2. Thread B receives credential C2, builds/health-checks P2, and publishes the pointer.
3. Thread C acquires and queries, verifying the connection belongs to generation P2.
4. Thread A is released from the latch, commits or hits the revocation error per test setup; after closing the last handle, P1 must retire.
5. Verify events and metrics contain no usernames/passwords, tokens, sensitive `lease_id`s, or raw secret payloads.

These tests must verify **real database behavior** and separate Vault authentication/ACL failures, DB connection failures, and transaction failures. For revocation tests, do not rely on a generic "request failed": inspect exact SQLState/responses and secret-filtered logs.

## 11. Monitoring and Safe Operations

Monitor three signal groups:

- **Vault:** leases issued/renewed/revoked, time to expiry, `sys/leases/...` and auth errors.
- **Connection pool:** active/idle/pending counts, retiring generations, drain duration, and health-check failures.
- **Business layer:** latency, rollbacks, post-revocation errors, retries, and ambiguous commit states.

Never log values from `SecretLeaseCreatedEvent.getSecrets()`, Vault tokens, database passwords, or authorization header values. You may log classified paths, internal generation IDs, error categories, request IDs, and non-sensitive lease metadata per organizational policy.

High-priority alert patterns: old credential nearing expiration while P2 is unready; retiring pool exceeding drain deadline; rising transaction errors after rotation; P1 still receiving new checkouts after publish; replicas receiving `403` from Vault or losing DB privileges. Every alert should include generation metadata and timestamps for investigation.

### Pre-Deployment Checklist

- [ ] Have a plan to issue new credentials **before revocation deadline** with enough overlap for build, switch, and drain.
- [ ] Pool P2 is tested with a real connection and permission check before publishing.
- [ ] New checkouts use only the active generation; active transactions stay pinned to a single generation.
- [ ] Old pool stops taking new checkouts and closes after draining or reaching the policy deadline.
- [ ] Mid-transaction revocation errors roll back and classify properly; retries occur only when idempotent.
- [ ] `SecretLeaseContainer` and session manager follow proper lifecycles without duplicate registrations on re-login.
- [ ] Each replica has clear lease ownership; never revoke shared credentials.
- [ ] Metrics, audits, readiness probes, and end-to-end tests with real Vault + DB are in place.

### Self-Assessment Questions

1. Why does updating the password on HikariCP not guarantee already-open connections use the new identity?
2. After Vault revokes old credentials, is an active transaction always allowed to commit? What must be verified on the database?
3. Why must P2 be built and probed before switching the pointer away from P1?
4. Why is `SecretLeaseRotatedEvent` insufficient to claim zero downtime?
5. If a transaction fails right at COMMIT, can the entire operation be retried without checking actual state?
6. Does `LifecycleAwareSessionManager` re-logging in force `SecretLeaseContainer` to create new credentials?
7. When is `RequestedSecret.rotating(...)` more suitable than `RequestedSecret.renewable(...)`?
8. A retiring pool has one leaked handle: what policy must be prepared so overdue credentials are not retained indefinitely?

## Official References

- [Spring Vault — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault API — RequestedSecret](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html)
- [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases)
- [HashiCorp Vault — Lease, renew, and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HikariCP — Configuration and pool lifecycle](https://github.com/brettwooldridge/HikariCP)

**Takeaway:** Complete credential rotation must bridge two lifecycles: **Vault issuing/revoking leased secrets** and **the application migrating operations from the old pool to the new pool**. For active connections, keep transactions consistent, drain within TTL bounds, prepare controlled retries, and accept that credentials already revoked by the backend cannot be "rescued" simply by swapping a password in Java.
