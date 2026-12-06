# How Applications Receive Data from Lease Events

## 1. Context and Goals

A Spring Boot application connects to PostgreSQL using a dynamic account issued by HashiCorp Vault. The password has an expiration time and can change when Vault renews, rotates, or issues a **new secret**. If Spring Vault has already received the new credentials but the connection pool still holds the old username/password, business requests may fail when Vault revokes the old account. Rotation therefore has **two halves**: Vault manages the secret lifecycle, while **the application must receive and apply the new data to the active component**.

In the **SPRING_VAULT** module, Spring Vault provides `VaultTemplate` to call Vault using a workload identity and appropriate policies. `SecretLeaseContainer` tracks leases; callbacks such as `LeaseListener` allow the application to react when a secret is issued, renewed, or rotated. This lesson belongs to the **Application Rotation** chapter and focuses on **how to receive data directly from lease events**, especially `SecretLeaseCreatedEvent.getSecrets()` and `SecretLeaseRotatedEvent.getSecrets()`.

After this lesson, you will be able to:

1. Distinguish the **Vault server**, `SecretLeaseContainer`, **events**, and the secret consumer component in the application.
2. Register a `RequestedSecret` in *rotating* mode and register listeners before starting the container.
3. Properly read `event.getSource()`, `getSecrets()`, and `getLease()`, and identify creation, renewal, expiration, and error events.
4. Apply new credentials into runtime configuration and manage application state before and after rotation.
5. Design integration tests, restrict logging, and handle errors when a Vault token or lease becomes invalid.

## 2. The Event Model and Who Emits Events?

**Vault does not actively push lease events to the application's JVM.** Spring Vault's `SecretLeaseContainer` proactively requests secrets, schedules renewals or rotations, observes the results, and then **publishes local events** to `LeaseListener` / `LeaseErrorListener`. Callbacks may run on the thread calling `start()` or on a scheduler thread.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot application
    participant Container as SecretLeaseContainer
    participant Vault as HashiCorp Vault
    participant Consumer as Credential consumer
    App->>Container: Register RequestedSecret + listener
    App->>Container: start()
    Container->>Vault: GET database/creds/readonly
    Vault-->>Container: username,password,lease_id,TTL
    Container-->>Consumer: SecretLeaseCreatedEvent.getSecrets()
    Consumer->>Consumer: Validate + apply initial credential
    loop Within lease lifetime
        Container->>Vault: renew if eligible
        Vault-->>Container: new TTL/renewable
        Container-->>Consumer: AfterSecretLeaseRenewedEvent
    end
    Container-->>Consumer: SecretLeaseExpiredEvent if expiration detected
    Container->>Vault: GET new credential in rotating mode
    Vault-->>Container: new username/password/lease
    Container-->>Consumer: SecretLeaseRotatedEvent.getSecrets()
    Consumer->>Consumer: Replace credential and switch connections
~~~

The diagram illustrates the logical flow. In practice, event **ordering and timing** depend on the scheduler, TTL, Vault state, and lease strategy. The expiration event may be emitted **after the credential has actually expired**, so do not rely on it as a clock guaranteeing uninterrupted cutover.

## 3. Events the Application Must Know

| Event | When It Occurs | Useful Data | What Should the Application Do? |
| --- | --- | --- | --- |
| `SecretLeaseCreatedEvent` | First time the secret is fetched | `getSecrets()`, `getLease()`, `getSource()` | Validate data, configure the component consuming the secret |
| `SecretLeaseRotatedEvent` | Replacement secret received after rotation | `getSecrets()`, old/new lease | Update credentials, switch connection pool |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | New lease/TTL | Update deadline/metrics, **do not assume a new password** |
| `SecretLeaseExpiredEvent` | Container observed lease expiration | Lease and secret source | Stop using the expired credential, alert or lower readiness |
| `BeforeSecretLeaseRevocationEvent` | Before the container revokes the lease | Source and lease | Prepare controlled cleanup |
| `AfterSecretLeaseRevocationEvent` | After revocation succeeds | Source and lease | Finish cleanup and update status |
| `SecretNotFoundEvent` | Secret not found at path | Requested source | Report configuration error or missing data source |
| `SecretLeaseErrorEvent` | Error reading/renewing/rotating/revoking | Event metadata; exception via error listener | Record metrics and apply appropriate recovery handling |

Event classes belong to the `org.springframework.vault.core.lease.event` package. Every `SecretLeaseEvent` has `getSource()`, returning the `RequestedSecret` corresponding to the registered path, and `getLease()` which may be null. **Only `SecretLeaseCreatedEvent` and its appropriate subclasses have `getSecrets()`**, returning a `Map<String,Object>` containing the secret fields returned by Vault.

In particular, `SecretLeaseRotatedEvent extends SecretLeaseCreatedEvent`. When using an `instanceof` chain, check `SecretLeaseRotatedEvent` first if rotation-specific logic is needed; if you only need to **load the new credentials**, both can be handled with `SecretLeaseCreatedEvent`.

## 4. Distinguishing Renew and Rotate

For a dynamic secret from `database/creds/readonly`:

- **Renew:** Vault extends the lifetime of a lease that is still eligible for renewal. Usually the username/password **does not change**. The listener updates TTL metadata and does not fabricate a username/password from a renew event.
- **Rotate:** the application receives a **different** set of credentials when the container requests a new secret. `SecretLeaseRotatedEvent.getSecrets()` provides the new data for reconfiguration on the application side.
- **Expire:** the old lease loses validity. Vault may have already revoked the user/credential; the expire event can arrive late.
- **Revoke:** requests early revocation of a lease; distinct from renewal and does not automatically generate a new secret.

The two ways of registering a `RequestedSecret` behave differently:

~~~java
RequestedSecret renewOnly =
        container.requestRenewableSecret("database/creds/readonly");

RequestedSecret rotateWhenNeeded =
        container.requestRotatingSecret("database/creds/readonly");
~~~

**Renewable** mode focuses on keeping the current lease alive and stops on expiration; **rotating** mode can fetch another secret after the lease expires. The container can still **renew eligible leases** in rotating mode. If the goal is to apply new credentials, choose rotating when appropriate for the business logic and engine.

**Remember:** `renewable: true` in Vault's response means *renewal may be requested*; it does not promise infinite extension. Max TTL, secret type, policy, Vault token, backend, and scheduler configuration determine the outcome.

## 5. Preparing the Environment and Choosing a Secrets Engine

This hands-on lab assumes Vault is running in a dev/test environment with:

- The **Database secrets engine** at `database/`, with a `readonly` role configured against a test database. The read path is `database/creds/readonly`.
- The **application's Vault token** issued by workload authentication (Kubernetes, AppRole, cloud IAM, etc.) with permission to read that path.
- Spring Boot configured with Spring Vault, a `VaultOperations` or `VaultTemplate` using that token, and a Spring `TaskScheduler` for container scheduling.

Minimal policy for **reading dynamic credentials**:

~~~hcl
path "database/creds/readonly" {
  capabilities = ["read"]
}
~~~

Reading a secret at this path typically issues a username/password along with `lease_id`, `lease_duration`, and `renewable`. Renewing/revoking leases may require separate capabilities on the lease management API; follow your Vault policies and appropriate APIs. **Never assign a root token** to the application to work around permission-denied errors.

**A Vault dev server by itself does not create PostgreSQL, the database secrets engine, or roles.** To run the full lab, you must configure the database plugin, connection, role, and credential-issuing admin account **in a sandbox database**. Never use a production database or secrets containing real data in hands-on exercises.

## 6. Registering Listeners Before the Container Starts Running

The Java example below configures Spring Vault 3.2+/4.x using the `SecretLeaseContainer` API. We register a `RequestedSecret` in rotating mode; the `RotatingDatabaseAccess` class in section 7 is responsible for receiving new secrets and providing credentials for connections **created after the event**.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration
public class LeaseRotationConfiguration {

    @Bean
    public TaskScheduler vaultLeaseScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-");
        return scheduler;
    }

    @Bean
    public SecretLeaseContainer orderDatabaseLease(
            VaultOperations vault,
            TaskScheduler vaultLeaseScheduler,
            RotatingDatabaseAccess database) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, vaultLeaseScheduler);

        RequestedSecret requested = container.requestRotatingSecret(
                "database/creds/readonly");

        // Register callbacks BEFORE Spring starts the container.
        container.addLeaseListener(event -> {
            if (!requested.equals(event.getSource())) {
                return;
            }

            // RotatedEvent extends CreatedEvent.
            if (event instanceof SecretLeaseRotatedEvent rotated) {
                database.accept(rotated.getSecrets(), rotated.getLease());
            } else if (event instanceof SecretLeaseCreatedEvent created) {
                database.accept(created.getSecrets(), created.getLease());
            } else if (event instanceof AfterSecretLeaseRenewedEvent renewed) {
                database.renewed(renewed.getLease());
            } else if (event instanceof SecretLeaseExpiredEvent expired) {
                database.expired(expired.getLease());
            }
        });

        container.addErrorListener((event, exception) -> {
            if (requested.equals(event.getSource())) {
                database.leaseError();
                // Record metrics/alerts here. Do not log secret contents.
            }
        });

        // Spring calls afterPropertiesSet(), manages SmartLifecycle,
        // and starts/stops the bean in ApplicationContext.
        return container;
    }
}
~~~

Points to read carefully:

1. `requested.equals(event.getSource())` filters events for the right path/mode. A single container can track multiple secrets; **never** update a datasource from an event belonging to a different key.
2. `container.addLeaseListener(...)` and `addErrorListener(...)` are called **before the bean is started**. Listeners added late can miss the initial secret event.
3. `SecretLeaseRotatedEvent` is checked **before** `SecretLeaseCreatedEvent`; both carry `getSecrets()`.
4. `AfterSecretLeaseRenewedEvent` only updates the lease lifecycle; do not treat renewal as receiving a new password.
5. `SecretLeaseExpiredEvent` is used to mark the credential for that specific expired lease as expired; the event does not mean you should manually call a secret-issuance API again inside the listener.
6. `addErrorListener` receives a **separate exception** to detect failures. Do not print `getSecrets()`, username, password, token, or `VaultResponse` into logs.
7. `SecretLeaseContainer` is a Spring `SmartLifecycle`. When managed as a bean, avoid manually calling `start()` again or creating another container with the same registration without lifecycle control.

The scheduler configuration above is just one simple approach. If Spring Cloud Vault or `AbstractVaultConfiguration` already provides `SecretLeaseContainer` and a scheduler, **reuse it and register listeners on the right container** per your project configuration to avoid two containers fetching dynamic credentials and competing to control the same resource.

### Does Rotating Mode Guarantee Switching Before Expiration?

No. Spring Vault can renew an eligible lease **up until the lease expires**, and only then fetch a new secret. When Vault blocks renewal due to max TTL, or rotation happens after expiry, there can be a window with no valid credentials. If the application requires uninterrupted switching, design **earlier pre-issuance and preparation of new credentials before expiration**, adjust the rotation strategy to match requirements, or use a credential-management pattern suited to the system. Never claim that `requestRotatingSecret` automatically provides a "zero downtime" pool transition.
## 7. Receiving and Using New Credentials in the Application

The following example reads **username/password** from `getSecrets()`, stores **an immutable snapshot** using `AtomicReference`, and uses that snapshot when creating new JDBC connections. This pattern is for hands-on learning; production systems typically require a connection pool and a pool-switching strategy.

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.vault.core.lease.domain.Lease;

@Component
public final class RotatingDatabaseAccess {

    private final String jdbcUrl;
    private final AtomicReference<Snapshot> active = new AtomicReference<>();
    private final AtomicLong renewalCount = new AtomicLong();
    private final AtomicLong errorCount = new AtomicLong();

    public RotatingDatabaseAccess(
            @Value("${app.db.jdbc-url}") String jdbcUrl) {
        this.jdbcUrl = jdbcUrl;
    }

    public void accept(Map<String, Object> secrets, Lease lease) {
        if (lease == null || !lease.hasLeaseId()) {
            throw new IllegalArgumentException("Missing dynamic secret lease");
        }

        Object user = secrets.get("username");
        Object pass = secrets.get("password");
        if (!(user instanceof String username) || username.isBlank()
                || !(pass instanceof String password) || password.isBlank()) {
            throw new IllegalArgumentException(
                    "Incomplete dynamic database credentials");
        }

        // Publish username, password, and active lease atomically together.
        Snapshot next = new Snapshot(
                username, password, Objects.requireNonNull(lease.getLeaseId()),
                Instant.now().plus(lease.getLeaseDuration()));
        active.set(next);
        // Do not log secrets, snapshot, or lease ID.
    }

    public void renewed(Lease lease) {
        if (lease == null || !lease.hasLeaseId()) {
            return;
        }
        active.updateAndGet(current -> {
            if (current == null || !Objects.equals(
                    current.leaseId, lease.getLeaseId())) {
                return current;
            }
            // Renewal only updates timing, not credentials.
            return new Snapshot(
                    current.username, current.password,
                    current.leaseId,
                    Instant.now().plus(lease.getLeaseDuration()));
        });
        renewalCount.incrementAndGet();
    }

    public void expired(Lease lease) {
        if (lease == null || !lease.hasLeaseId()) {
            return;
        }
        // Late expiration event for an old lease must not wipe new credentials.
        active.updateAndGet(current ->
                current != null && Objects.equals(
                        current.leaseId, lease.getLeaseId())
                    ? null : current);
    }

    public void leaseError() {
        errorCount.incrementAndGet();
        // Metrics, alerts, and retries per application-configured error policy.
    }

    public boolean isReady() {
        Snapshot current = active.get();
        return current != null
                && Instant.now().isBefore(current.expiresAt);
    }

    public Connection newConnection() throws SQLException {
        Snapshot current = active.get();
        if (current == null
                || !Instant.now().isBefore(current.expiresAt)) {
            throw new IllegalStateException(
                    "No currently usable credentials");
        }
        return DriverManager.getConnection(
                jdbcUrl, current.username, current.password);
    }

    private static final class Snapshot {
        final String username;
        final String password;
        final String leaseId;
        final Instant expiresAt;

        Snapshot(String username, String password,
                String leaseId, Instant expiresAt) {
            this.username = username;
            this.password = password;
            this.leaseId = leaseId;
            this.expiresAt = expiresAt;
        }
        // Do not add a toString that exposes the password value.
    }
}
~~~

Example URL configuration using a sandbox PostgreSQL instance:

~~~yaml
app:
  db:
    jdbc-url: jdbc:postgresql://localhost:5432/lease_demo
~~~

The corresponding JDBC driver and a valid Vault role are required. **Never** put real username/password values into the YAML file: the data arrives via `SecretLeaseCreatedEvent` or `SecretLeaseRotatedEvent`.

Key takeaway: `accept()` validates the data before replacing `active`. After rotation, **newly opened** connections use the new credentials. `renewed()` only extends the observed deadline of that exact lease. `expired()` matches the lease ID before marking unavailable, preventing an expiration event from a **previous lease** from deleting a snapshot just received from rotation.

`Instant.now()` here is only a client-clock TTL estimate. Vault/the database is the authority on real validity; you must have safety margins, monitoring, and handling for backend credential rejection. `DriverManager` opens a separate connection every time and does not replace a production connection pool design. Also protect heap dumps, debuggers, metrics, and exceptions from leaking passwords.

## 8. Applying Events to a Connection Pool Without Breaking In-Flight Requests

The example in section 7 proves **delivering new secrets** to where credentials are used, but `DriverManager` creating a connection each time is unsuitable for high-traffic systems. When using HikariCP, Tomcat JDBC pool, or another pool, the application must also handle the lifecycle of **connections already created with old credentials**.

A design-safe pool switching workflow:

1. The listener receives `SecretLeaseCreatedEvent` or `SecretLeaseRotatedEvent`, extracts, and validates complete username/password fields.
2. Initialize a **candidate pool** with the new credential pair, without routing business requests to it yet.
3. Open a test connection in the sandbox database, verifying authentication and minimal privileges; ensure the JDBC URL/database/tenant match configuration.
4. Only when the candidate connection is valid should the router switch so **subsequently issued connections** use the new pool.
5. Let transactions on the old pool drain gracefully; close the old pool according to a defined drain/timeout limit.
6. If the candidate fails, record an operational error and keep the system in a safe state. Only continue using the old credentials if the lease and backend are genuinely still valid.
7. Decouple cleanup from the event-handling callback if connection operations/waiting on transactions take significant time.

~~~mermaid
flowchart TD
    A["Event carries new secret"] --> B["Read complete username + password"]
    B --> C{"Data validation passed?"}
    C -->|No| F["Report error, do not publish credential"]
    C -->|Yes| D["Prepare candidate pool"]
    D --> E{"Test connection succeeded?"}
    E -->|No| F
    E -->|Yes| G["Switch routing atomically"]
    G --> H["New requests use new pool"]
    G --> I["Drain old pool then close"]
    F --> J["Health/alert and fail-closed policy"]
~~~

**Simply calling `setUsername()` or `setPassword()` on an active DataSource is not enough.** For example, with HikariCP, runtime configuration changes depend on version and connection type; changing the password may only affect **newly created** connections. Two independent setters also risk creating a **mismatched username/password pair** without proper coordination. For your project's database and JDBC driver, verify the Hikari API in use, then choose atomic pair updates/controlled connection eviction or replacing with a new pool.

Even when a pool swap succeeds, existing connections on the old pool may keep running or fail depending on the backend and the old user's state. Rotation must be tested with **long-running transactions, busy connections, retries, and cutover boundaries**; do not only test that the application received the event.

## 9. Events Alone Do Not Guarantee Availability

Three independent conditions determine whether a database request can succeed:

- **Valid Vault token:** `VaultTemplate` and `SecretLeaseContainer` hold a workload token to read/renew leases per policy.
- **Valid secret lease:** the dynamic credential has not expired or been revoked; renewal is subject to Vault limits.
- **Consumer has applied the secret properly:** the datasource/pool or other client is using the right credential and endpoint.

For example, `AfterSecretLeaseRenewedEvent` appearing means the lease was renewed, but if the datasource holds the wrong username/password, the application still fails. Conversely, `SecretLeaseCreatedEvent` already contains the right password, but if the consumer is not ready yet, business requests can still fail.

### Readiness Should Reflect Applied Credentials

In a system using dynamic credentials, readiness should at a minimum prove that:

1. The initial secret has been received and schema-validated.
2. The component using the credential (especially the connection pool) has been prepared.
3. A valid credential is available with enough safety time margin.
4. No persistent rotation failure exceeds acceptable policy limits.

**Do not make receiving a single event the sole condition for returning READY.** When the app starts, `SecretLeaseContainer` may not have fetched the secret yet; business endpoints must handle an "unready" state rather than falling back to a static password.

### Event Timing and TTL

`SecretLeaseContainer` calculates renew/rotate schedules based on TTL and the scheduler. Spring Vault documentation describes **expiry threshold** and **minimum renewal time** parameters; default thresholds can be adjusted by version and lease characteristics. An expiration event may arrive **later than the actual deadline**, so blocking expired credentials requires checking TTL and backend errors rather than waiting solely on `SecretLeaseExpiredEvent`.

When Vault's `max_ttl` prevents further renewal, the container may need to acquire replacement credentials; the application must plan for the transition window. Changing renew/rotate schedules must be verified against backend policy to avoid generating too many temporary accounts or increasing load.

## 10. Spring Vault 4.1+: ManagedSecret When Manual Event Handling Is Unnecessary

With Spring Vault 4.1+, **`ManagedSecret`** is a higher-level abstraction above `SecretLeaseContainer` that binds lifecycle-managed secrets to the component receiving the data. A pattern in the Spring Vault documentation looks like:

~~~java
// Sketch for Spring Vault 4.1+ (verify against your project's API version):
@Bean
ManagedSecret databaseCredentials(RotatingConnectionPool pool) {
    return ManagedSecret.rotating(
        "database/creds/readonly",
        secrets -> secrets.as(UsernamePassword::from)
                .applyTo((user, pass) ->
                        pool.installNewCredentials(user, pass)));
}
~~~

This snippet is an **integration sketch**: `RotatingConnectionPool` and `UsernamePassword` are application-implemented types; match the `ManagedSecret` API in your version before compiling. It illustrates pushing data processing into a consumer when secrets are issued/rotated, reducing the need to write manual `LeaseListener` code.

**Choose one registration strategy per path:** use `ManagedSecret`/registrar or an appropriate manual listener, avoiding registering two consumers simultaneously competing to update the same datasource. When using `Spring Cloud Vault` or `AbstractVaultConfiguration`, inspect auto-configured beans and startup ordering. Business components should not access the database with unissued credentials.

Beyond database credentials, Spring Vault flows also involve **KV secrets**, Transit encryption, and PKI. Do not apply the "renew database lease" rule to every data type: static KV may carry no lease, Transit returns ciphertexts/keys via its own API, and PKI certificates have validity/re-issuance lifecycles and dedicated rotation containers/mechanisms. Choose the mechanism matching each secrets engine's semantics.

## 11. Hands-On Verification of Lease Events

**Prerequisites**: a dev/test Vault environment with a real database secrets engine and `readonly` role, a sandbox JDBC database, an application token with required read/renew permissions per policy, and a Java runtime and Spring Vault dependencies matching the code above.

### Step 1 — Verify Vault Issues Dynamic Secrets

In Bash, inspect the role and fetch a sample secret. **Do not print the raw response** because it contains username/password:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"

# VAULT_TOKEN issued for the test environment.
vault status
vault read database/roles/readonly

# Example printing lease metadata only, not credentials.
vault read -format=json database/creds/readonly \
  | jq '{lease_id_present:(.lease_id != ""),
         lease_duration, renewable}'
~~~

Note: every call to `database/creds/readonly` can **issue a new credential**. The metadata-only command above still creates a real lease; clean up test leases per operator procedure after the lab finishes. In CI tests, record the ID in a secure internal variable so the exact object can be revoked rather than creating untracked leases.

If the role does not exist yet, a Vault dev server will not create it automatically. You must prepare the sandbox database/role per the Vault Database Secrets Engine documentation before continuing; do not switch to static KV and expect equivalent dynamic lease events.

### Step 2 — Start Spring Boot with Listeners Registered

Expected sequence:

~~~text
ApplicationContext initializes
  -> creates VaultOperations and scheduler
  -> creates RotatingDatabaseAccess
  -> creates SecretLeaseContainer + rotating RequestedSecret
  -> registers LeaseListener and LeaseErrorListener
  -> SmartLifecycle start
  -> Vault reads database/creds/readonly
  -> SecretLeaseCreatedEvent (carries username/password)
  -> RotatingDatabaseAccess.accept(...)
  -> application can open new connections
~~~

To avoid leaking secrets while checking, only print signals such as `lease.created.count`, `lease.rotated.count`, `credential.applied`, and `connection.probe.success`; never print the event object directly because some events hold `getSecrets()`.

### Step 3 — Observe Renewal and Rotation

In a sandbox with a short TTL and an explicit max TTL limit, let the application run across multiple lease-management cycles. Verify:

- Initial issuance: `SecretLeaseCreatedEvent` fires and the consumer loads the credentials.
- On successful renewal: `AfterSecretLeaseRenewedEvent` indicates the lease was extended; no need to overwrite username/password.
- When Vault can no longer renew and the container creates a new secret: `SecretLeaseRotatedEvent` fires, and the consumer receives the new credential pair.
- When the old lease expires: `SecretLeaseExpiredEvent` may fire and **must not** invalidate the new lease's snapshot.
- When the database plugin or Vault loses connectivity: `LeaseErrorListener` records a sanitized error.

**Do not promise that rotation occurs at an exact second.** The container may renew multiple times before rotating; TTL/renewability/max TTL conditions and the scheduler affect timing. If you need to test proactive rotation, the container API provides `rotate(RequestedSecret)`; use it only on a registered object with appropriate permissions, inside a sandbox environment.

### Step 4 — Verify the Consumer Uses the Received Secret

In internal Java test code:

~~~java
// Example short connection probe with the active credentials.
try (Connection connection = databaseAccess.newConnection()) {
    if (!connection.isValid(3)) {
        throw new IllegalStateException("Database probe failed");
    }
}
~~~

After rotation, open a **new** connection and verify database authentication. With a real pool, test both the new connection pool and transactions still running on the old pool to prove cutover actually works.

## 12. Callback and Consumer Test Matrix

| Scenario | Input / Event | Outcome to Verify |
| --- | --- | --- |
| Initial secret | `SecretLeaseCreatedEvent` with valid username/password | Credential installed, new connection succeeds |
| Secret missing field | `getSecrets()` lacks `password` or has blank value | Data rejected, corrupted snapshot not published |
| Wrong source | `RequestedSecret` event for a different registered path | Listener ignores; active data unchanged |
| Successful renewal | `AfterSecretLeaseRenewedEvent` with same lease ID | Observed TTL updated; password unchanged |
| Successful rotation | `SecretLeaseRotatedEvent` with new lease/credential | Consumer receives new pair, new connections use new pair |
| Late expiration | `SecretLeaseExpiredEvent` for old lease arrives after rotation | Does not erase new credentials |
| Current expiration | `SecretLeaseExpiredEvent` matching active lease ID | Stops creating new connections with expired credentials |
| Issuance failure | Error listener receives exception during read/rotate | Metrics/alerts; no secret leak; lower readiness if needed |
| Vault token revoked | Auth/session error, container cannot read secrets | Classify workload/token failure and re-authenticate appropriately |
| Database temporarily unreachable | Secret present but connection probe fails | Do not publish unverified new pool |
| Container not started | No secret-creation event yet | Database-dependent APIs wait for readiness |
| Container stopped/destroyed | Lease scheduling stops | Clean up per policy, do not keep credentials alive indefinitely |

Separate **unit tests** of the parser/snapshot from **integration tests** against Vault and the database: unit tests verify how `Map<String,Object>` is accepted and that old-lease events do not override new leases; integration tests verify Vault permissions, TTLs, and opening real JDBC connections after rotation. Do not write tests that merely call the implementation and assert on a just-assigned field; what matters is **allowed, rejected, and credential-switching** behavior.

## 13. Common Pitfalls

**"Vault will push lease events directly into Spring Boot."** No. Spring Vault tracks leases using requests and a scheduler; events are an in-JVM mechanism emitted after it observes the result.

**"`AfterSecretLeaseRenewedEvent` means I must reload a new password."** No. Renewing a lease does not mean the secrets engine issued a different username/password. Only created/rotated events carry secret data that needs re-applying.

**"Listening only to `SecretLeaseExpiredEvent` is enough."** No. The event may arrive after the lease has actually expired. Consumers need TTL tracking, readiness, retry policies, and a path to fetch new credentials; backend responses remain the final verification source.

**"After rotation, changing DataSource properties switches all connections automatically."** No. Already-open connections can keep using old privileges. You need a pool replacement strategy, connection probing, and draining.

**"A Vault 403 error is a database password error."** Not necessarily. A 403 from Vault can come from an expired workload token, a policy missing capabilities, or a wrong path. Database login failure is a separate boundary and must be diagnosed independently.

**"Reusing the Vault token is equivalent to renewing secret leases."** No. The session manager coordinates tokens; secret leases have their own `lease_id`, TTL, and renewability. Losing the Vault session can also trigger revocation of associated leases.

**"Logging the event makes debugging easier."** Logging raw events can expose credentials, lease metadata, or sensitive data. Only log status, classified error codes, controlled role/path names, and correlation IDs; never log secrets.

## 14. Questions and Completion Criteria

1. When must credentials be read from `SecretLeaseCreatedEvent.getSecrets()`, and why is `AfterSecretLeaseRenewedEvent` different?
2. Why is `requested.equals(event.getSource())` needed when a container manages multiple paths?
3. If an expired event for lease A arrives after the consumer has already loaded lease B, how must the application handle it?
4. Why should the username/password pair be replaced atomically as a single snapshot?
5. A `SecretLeaseRotatedEvent` arrives, but the sandbox database rejects the new password. What must happen before routing new connections?
6. How does `SecretLeaseContainer` differ from `LifecycleAwareSessionManager` in scope of responsibility?
7. Which events and checks are needed to prove a real pool has switched over to new credentials?

**Hints:** (1) Created/Rotated carry new secrets, renew only extends; (2) avoid cross-source mix-ups; (3) do not overwrite/invalidate B; (4) avoid mismatched pairs; (5) probe candidate and fail closed; (6) managing secret leases differs from token sessions; (7) event + test new connection + switch pool + drain/clean up old pool.

**Technical completion criteria:** the application registers listeners before startup; receives the initial secret via `getSecrets()` and applies it to the consumer; implements logic for renew/rotate/expire/error; never misuses lease IDs; verifies with at least one real database query in a sandbox; never leaks secrets; and behaves safely when credentials are no longer usable.

### References

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — SecretLeaseCreatedEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html)
- [Spring Vault — SecretLeaseRotatedEvent API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseRotatedEvent.html)
- [Spring Vault — Lease event package](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html)
- [Spring Vault — Lease API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/Lease.html)
- [HashiCorp Vault — Lease lifecycle](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HikariCP — Runtime configuration FAQ](https://github.com/brettwooldridge/HikariCP/wiki/FAQ)

**Receiving data from lease events in an application** means connecting Vault's secret lifecycle management with Java's runtime resource updates. `SecretLeaseContainer` notifies when new secrets are available; the application must **validate, install, switch over, and handle errors** so new credentials are actually used at the right time.
