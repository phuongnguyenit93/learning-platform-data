# SecretLeaseContainer and Tracking Leased Secrets

A Java application can call `VaultTemplate.read("database/creds/reporting")` to request dynamic database credentials from HashiCorp Vault. However, those credentials are **not permanent passwords**: Vault attaches a **lease** with an expiration duration and may revoke them before or when the lease expires. If the application reads the credential pair once and keeps it in a connection pool, new connections can start failing once the lease expires.

In Spring Vault, **`SecretLeaseContainer`** tracks secrets requiring lifecycle management, asks Vault to renew leases when possible, requests new secrets when configured for rotation, and emits **lifecycle events** so the application updates credential consumers. This is a core part of the **Client Architecture** chapter: `VaultTemplate` executes HTTP requests, `SessionManager` provides session tokens, and `SecretLeaseContainer` manages **the lifecycle of leased secrets**.

This lesson belongs to the **SPRING_VAULT** module, aimed at Java applications working with KV secrets, workload authentication and policies, token/lease lifecycles, Transit encryption, PKI, error handling, observability, and integration testing. The focus here is **dynamic secret** leases—especially credentials from the Database secrets engine.

After this lesson, you can:

- Explain the `lease_id`, `lease_duration`, and `renewable` fields of a Vault response.
- Distinguish **renewal**, **rotation** (requesting a new secret), and **revocation**.
- Register a `RequestedSecret`, choose between `RENEW` and `ROTATE`, and consume events from `SecretLeaseContainer`.
- Wire rotation events into credential consumers so connection pools do not retain expired credentials.
- Understand the relationship between `SessionManager` tokens and secret leases.
- Design timeouts, monitoring, authorization policies, and failure tests without leaking sensitive data.

## 1. What is a lease in Vault?

Some secrets engines generate **dynamic secrets** on demand. For instance, the Database secrets engine can generate a new username/password for the `reporting` role. Vault returns the data alongside a lease representing authorization to use those credentials for the granted window.

Conceptual HTTP response from `database/creds/reporting`:

```json
{
  "request_id": "<request-id>",
  "lease_id": "database/creds/reporting/<opaque-id>",
  "renewable": true,
  "lease_duration": 900,
  "data": {
    "username": "v-reporting-generated",
    "password": "<redacted>"
  }
}
```

| Field | Meaning | What to avoid assuming |
|---|---|---|
| `lease_id` | Lease identifier issued by Vault for tracking, renewal, or revocation | Neither a Vault token nor a database username |
| `lease_duration` | Lease duration, typically expressed in seconds in the response | Does not mean credentials stay valid indefinitely if kept in use |
| `renewable` | Indicates the lease may be eligible for renewal per Vault rules | Does not guarantee every renewal call succeeds |
| `data.username/password` | Credentials used by the workload | Must never be written to logs/traces or public HTTP responses |
| Request auth token | Identity that requested the secret per policy | Does not replace the lease ID or the secret's TTL clock |

**Leases are managed on Vault's side.** The application cannot extend `lease_duration` merely by mutating a Java variable. Renewing or revoking must call Vault; renewability also depends on role settings, max TTL, lease state, and permissions. A lease can also be revoked by an administrator or when its parent token becomes invalid.

### How do leased secrets differ from KV v2 and Transit?

| Example | Dynamic credential-style lease? | Appropriate management |
|---|---|---|
| `database/creds/reporting` | Usually has lease ID, TTL, renewable flag per role | `SecretLeaseContainer` to renew/rotate and update consumers |
| `secret/data/payments/db` (KV v2) | Not a dynamic database-style lease by default | Manage versions, CAS, policies, and separate config-refresh logic |
| `transit/encrypt/payments` | Ciphertext does not become a leased dynamic secret | Manage Transit keys/rotation and ciphertext per crypto policy |
| Certificate issued via PKI | Certificates have expiration dates and often lack Vault leases | Manage by expiry/re-issuance; Spring Vault 4.1 adds `CertificateContainer` |

Do not register every secret in `SecretLeaseContainer` expecting all of them to renew. The container can renew only leases Vault actually issues and marks renewable, and rotation must be compatible with the target endpoint.

## 2. Where does SecretLeaseContainer sit in the architecture?

`SecretLeaseContainer` lives in `org.springframework.vault.core.lease`. It takes `VaultOperations` and a configurable scheduler, tracks registered `RequestedSecret` entries, and emits events upon acquisition, renewal, rotation, expiration, or errors.

```mermaid
flowchart TB
    APP["Java application / credential consumer"] --> LISTENER["LeaseListener / ManagedSecret"]
    LISTENER <--> CONTAINER["SecretLeaseContainer"]
    REQUEST["RequestedSecret: path + mode"] --> CONTAINER
    TIMER["TaskScheduler: renew/rotation schedule"] <--> CONTAINER
    CONTAINER --> OPS["VaultOperations / VaultTemplate"]
    SESSION["ClientAuthentication + SessionManager"] --> OPS
    OPS --> API["Vault HTTP API"]
    API --> DB["Database secrets engine"]
    DB --> ROLE["Role: issues credentials + lease"]
    ROLE --> API
    API -->|"secret / lease events"| CONTAINER
    LISTENER --> POOL["DataSource / connection pool"]
```

Separation of responsibilities:

| Component | Responsibility |
|---|---|
| `VaultOperations` | Executes synchronous Vault API calls, authenticating via session token |
| `ClientAuthentication` / `SessionManager` | Acquires, reuses, or renews the **login token** per session policy |
| `SecretLeaseContainer` | Requests registered secrets, schedules renewals/rotations, emits events, and manages leases |
| `RequestedSecret` | Declares **the secret path** and **`RENEW` or `ROTATE` mode** |
| `TaskScheduler` | Schedules background renew/rotate tasks |
| `LeaseListener` / `LeaseErrorListener` | Receives lifecycle success/failure events |
| Credential consumer | Updates configuration, connection pools, or resources needing new secrets |

`SecretLeaseContainer` does not automatically turn a running `DataSource` into a password-swapping pool; the application must listen for events and update consumers. If the consumer fails to adopt new credentials, successful secret rotation in the container alone does not keep the business flow healthy.

## 3. Two modes of RequestedSecret: RENEW and ROTATE

`RequestedSecret` in `org.springframework.vault.core.lease.domain` pairs a Vault path with a `RequestedSecret.Mode`. Two common factory methods:

```java
import org.springframework.vault.core.lease.domain.RequestedSecret;

RequestedSecret renewable =
    RequestedSecret.renewable("database/creds/reporting");

RequestedSecret rotating =
    RequestedSecret.rotating("database/creds/reporting");
```

The path here is the **secrets engine API path**, with no leading `/` and not a full URL; it is also not a logical KV path.

| Mode | Container behavior | When the lease hits expiration limits |
|---|---|---|
| `RENEW` | Attempts to renew the lease when eligible | Lease expires; does not automatically fetch new credentials |
| `ROTATE` | Attempts renewal when possible while managing rotation lifecycle | Requests a new secret with a fresh lease once the old lease expires/is treated as expired |

Do not interpret `ROTATE` as “fetch a fresh username/password on every scheduler tick”. While the lease remains validly renewable, the container may **retain the current secret** and simply extend its TTL. Only when a new secret is needed does it call the issuance endpoint again. Event emission can lag behind actual server-side expiration because Vault **does not proactively push expiration events to Java clients**.

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Requested: container.start()
    Requested --> Active: SecretLeaseCreatedEvent
    Requested --> NotFound: SecretNotFoundEvent
    Requested --> Error: SecretLeaseErrorEvent
    Active --> Active: AfterSecretLeaseRenewedEvent
    Active --> Expired: Lease expiration detected
    Expired --> Requested: ROTATE - request new secret
    Expired --> Finished: RENEW - do not rotate
    Active --> Revoked: Revoke / shutdown per lifecycle
    Error --> Requested: Bounded retry if conditions permit
    Revoked --> [*]
    Finished --> [*]
```

This diagram illustrates **conceptual** states. Events are not guaranteed to fire at the exact millisecond TTL reaches zero, and renew/rotation errors may follow different paths depending on `LeaseStrategy`.

### Duplicate registrations

A `SecretLeaseContainer` manages unique `RequestedSecret` registrations. Re-registering **the same path and mode** does not create an independent lifecycle or replay `SecretLeaseCreatedEvent` for each subscriber. If multiple components need the same credentials, coordinate distribution through a reliable internal hub rather than expecting late listeners to immediately receive prior values.

## 4. Lifecycle: start, stop, and destroy

`SecretLeaseContainer` implements `InitializingBean`, `DisposableBean`, and `SmartLifecycle`. When managed as a Spring bean, the container initializes, starts, and stops alongside the application context.

- **Register before starting:** `requestRotatingSecret(path)`, `requestRenewableSecret(path)`, or `addRequestedSecret(...)`. Register listeners before the container begins emitting events.
- **`afterPropertiesSet()`:** completes initialization when managing the container outside Spring.
- **`start()`:** requests registered secrets, schedules lease tracking, and emits events.
- **`stop()`:** pauses tracking/renewal/rotation and stops emitting events; **should not** be treated as revoking all active leases.
- **`destroy()`:** shuts down the container, stops renewals, and **revokes leases managed by the container** per contract; evaluate consumer impact during application shutdown.
- **`unregister(requestedSecret)`:** stops tracking a registration; not automatically equivalent to revoking the lease in Vault.

If a secret is registered **after the container has started**, handling depends on timing; late listeners may **miss the initial creation event**. Design initial credential loading and readiness checks so consumers do not run before secrets are ready.

## 5. Spring bean example for dynamic database credentials

Suppose the Vault Database secrets engine is mounted at `database`, and role `reporting` issues leased username/password pairs. The application already has a `VaultOperations` bean configured with HTTPS and workload auth, plus a `TaskScheduler` bean for background tasks.

Example creating the container, registering listeners, and forwarding results to an adapter responsible for updating pool credentials:

```java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

@Configuration
class ReportingLeaseConfiguration {

    @Bean
    SecretLeaseContainer reportingLeaseContainer(
            VaultOperations vault,
            TaskScheduler scheduler,
            DatabaseCredentialSink sink) {

        SecretLeaseContainer container =
            new SecretLeaseContainer(vault, scheduler);

        RequestedSecret requested =
            RequestedSecret.rotating("database/creds/reporting");

        container.addLeaseListener(event -> {
            if (!requested.equals(event.getSource())) {
                return;
            }

            if (event instanceof SecretLeaseCreatedEvent created) {
                Map<String, Object> secrets = created.getSecrets();
                Object user = secrets.get("username");
                Object pass = secrets.get("password");

                if (user instanceof String username
                        && pass instanceof String password) {
                    sink.replace(username, password);
                } else {
                    sink.markUnavailable();
                }
            } else if (event instanceof SecretLeaseExpiredEvent) {
                sink.markUnavailable();
            }
        });

        container.addErrorListener((event, error) -> {
            // Record metric/error category; never log secrets or raw bodies.
            sink.reportLeaseFailure();
        });

        container.addRequestedSecret(requested);
        return container; // Spring manages afterPropertiesSet/start/destroy
    }
}

interface DatabaseCredentialSink {
    void replace(String username, String password);
    void markUnavailable();
    void reportLeaseFailure();
}
```

**Notable points:**

1. `SecretLeaseRotatedEvent` is a subclass of `SecretLeaseCreatedEvent`, so the `instanceof SecretLeaseCreatedEvent` branch also handles rotated credentials.
2. `event.getSource()` returns the `RequestedSecret`, letting you filter registrations when one container tracks multiple paths.
3. `getSecrets()` returns a `Map<String, Object>` holding sensitive data; here only the two needed fields are extracted and never logged.
4. `DatabaseCredentialSink` is an application-defined interface; its implementation must handle **safe credential replacement**, readiness state, and connection pool transitions.
5. Never call `afterPropertiesSet()` or `start()` manually inside a `@Bean` factory method; the Spring container owns lifecycle callbacks. Outside a Spring container, initialize, start, and destroy in order yourself.

This example assumes an appropriate `TaskScheduler` bean exists. Configure a dedicated `ThreadPoolTaskScheduler`, monitor queue depth, and avoid running heavy work directly on scheduler threads. Never create a new scheduler per HTTP request.

### Creating the container outside Spring

In standalone Java programs or labs, you control the steps explicitly:

```java
SecretLeaseContainer container =
    new SecretLeaseContainer(vaultOperations, taskScheduler);

RequestedSecret requested =
    container.requestRotatingSecret("database/creds/reporting");

container.addLeaseListener(event -> {
    if (requested.equals(event.getSource())) {
        // Consume and forward event to consumer.
    }
});

container.afterPropertiesSet();
container.start();

// At end of application lifecycle:
// container.destroy();
```

`vaultOperations` and `taskScheduler` are pre-existing dependencies. Do not call `stop()` and forget `destroy()` when the application owns the container and needs cleanup. In production, place cleanup in a controlled shutdown hook and understand what revocation means for in-flight consumers.

## 6. Recognizing lease events

The container emits events through `LeaseListener` and errors through `LeaseErrorListener`. Event classes reside in `org.springframework.vault.core.lease.event`.

| Event | Meaning | Recommended consumer action |
|---|---|---|
| `SecretLeaseCreatedEvent` | Secret acquired, possibly with a lease | Load initial credentials |
| `SecretLeaseRotatedEvent` | New secret acquired after rotation | Prepare and swap credentials at consumption site |
| `AfterSecretLeaseRenewedEvent` | Lease renewed successfully | Update TTL metadata; username/password typically stay unchanged |
| `SecretLeaseExpiredEvent` | Container determined lease expired | Stop issuing new connections with old credentials; await replacement |
| `SecretNotFoundEvent` | Secret not found at registered path | Report config/path/role error; update readiness |
| `BeforeSecretLeaseRevocationEvent` | About to revoke lease | Stop accepting dependent work if appropriate |
| `AfterSecretLeaseRevocationEvent` | Vault revoked lease | Clean up resources using revoked credentials |
| `SecretLeaseErrorEvent` | Error during read/renew/rotate/revoke | Record metrics/alerts and classify root cause |

Listeners may run on the **startup thread** or on **background worker threads** during renew/rotate. Therefore:

- Do not block for long inside callbacks; if pool updates are heavy, use a bounded queue/executor preserving update ordering.
- Consumers must be thread-safe, especially when expiration and new secret creation arrive close together.
- Do not assume every event fires exactly once under all network conditions; keep updates idempotent and instrumented.
- If initial secret retrieval fails, do not mark readiness healthy merely because the application context started.

### Why listeners do not fix connection pools automatically

Updating `username`/`password` on a pool configuration **does not re-authenticate already-open connections**. Many pools apply new credentials only when opening new connections; older sessions retain previous identities until closed or terminated by the database/Vault. A sound design should:

1. Receive a new credential pair and validate its schema.
2. Open a test/new connection with the new credentials under safe timeouts.
3. Route traffic to the newly ready pool/datasource or update config and drain old connections cleanly.
4. Close old resources with controlled draining to avoid abruptly failing active transactions.
5. Report the application ready only while the consumer holds valid credentials.

If an old lease expires unexpectedly, transition temporarily to a degraded/unavailable state. Never keep fallback hardcoded passwords in source code to mask rotation failures.

## 7. Configuring renewal timing and error strategies

Leases are governed by TTLs. `SecretLeaseContainer` uses the scheduler and thresholds to decide when to renew or consider a secret expired:

| Setting | Meaning |
|---|---|
| `setExpiryThreshold(Duration)` | Threshold window treating a lease as nearing/at expiration per container logic |
| `setMinRenewal(Duration)` | Minimum renewal interval to prevent overly frequent renewals |
| `setExpiryPredicate(Predicate<Lease>)` | Allows customizing lease expiration criteria |
| `setLeaseStrategy(LeaseStrategy)` | Controls how renew/lease errors are handled |
| `setTaskScheduler(TaskScheduler)` | Supplies the scheduler for background tasks |

Per Spring Vault 4.1 documentation, the default expiry threshold is **1 minute** and the default minimum renewal is **10 seconds**. These are container defaults, not Vault's default secret TTL.

Tuning example after measuring latency and role TTLs:

```java
import java.time.Duration;

container.setExpiryThreshold(Duration.ofSeconds(45));
container.setMinRenewal(Duration.ofSeconds(10));
```

Apply these settings **before starting the container**. Avoid setting `expiryThreshold` arbitrarily larger than the secret's TTL, as this can trigger unexpected expiration and rotation behavior. Use short-TTL tests to observe real behavior before production rollout.

### Vault does not push events when leases expire

The container relies on **client-side clocks/schedulers** and Vault interaction results to detect expiration. During JVM pauses, blocked event loops/schedulers, clock skew, or network outages, expiration events may **arrive late**. Thus, events do not replace readiness checks, TTL guards, and consumer-side protections.

### Retries must understand secret issuance side effects

A request to `database/creds/reporting` can **create a new dynamic account**. If Vault created credentials yet the response was lost to a timeout, blind retries can mint an extra account and lease. Enforce timeouts, retry budgets, backoff, and monitor active lease/credential counts; never assume “no response” means the server did not issue a secret.

## 8. How do Vault auth sessions and secret leases relate?

A workload may hold a **Vault token** with one TTL while receiving **dynamic database credentials** with a different lease TTL. `SessionManager` handles the token lifecycle; `SecretLeaseContainer` handles registered secrets and leases.

```mermaid
flowchart LR
    ID["Kubernetes/AppRole workload"] --> LOGIN["ClientAuthentication.login()"]
    LOGIN --> TOKEN["Vault token TTL"]
    TOKEN --> SESSION["SessionManager"]
    SESSION --> VAULTOPS["VaultOperations"]
    VAULTOPS --> ISSUE["database/creds/reporting"]
    ISSUE --> LEASE["Dynamic secret lease TTL"]
    LEASE --> CONTAINER["SecretLeaseContainer"]
    CONTAINER --> POOL["Consumer / DataSource"]
```

Example:

| Component | Illustrative TTL | Consequence on expiration |
|---|---|---|
| Vault login token | 30 minutes | Requests using old token fail; child leases may also be revoked |
| Database credentials | 15 minutes | Database account may be revoked by Vault/become unusable |
| PKI certificate | 1 hour | TLS handshakes using the expired certificate fail |

**Renewing the token does not automatically renew database leases.** Conversely, if the parent Vault token expires or is revoked, Vault may revoke leases issued under it even if the container believes time remains. Spring Vault provides session-auth integration listeners to restart secret acquisition after re-login; configure these when wiring sessions and containers manually.

Spring Vault 4.1 documentation also discusses `SessionLeaseContainer` for coordinating leases with authentication sessions and callbacks `getAuthenticationListener()` / `getAuthenticationErrorListener()`. Do not assume instantiating `SecretLeaseContainer` automatically tracks and recovers from every token login failure.

### PKI certificate lifetimes need a dedicated mechanism

PKI certificates carry their own `notAfter` timestamp, and many PKI setups do not use leases for certificate renewal. Spring Vault 4.1 includes `CertificateContainer` to monitor and re-issue certificates across their lifecycle. Use `SecretLeaseContainer` for dynamic secrets and the appropriate tool for certificates; do not treat lease renewal as X.509 certificate renewal.

## 9. Using ManagedSecret in Spring Vault 4.1

When you simply need to deliver credentials to a consumer, Spring Vault **4.1** introduces `ManagedSecret`, a higher-level abstraction for registering secrets and handling events via callbacks. Built atop `SecretLeaseContainer`, it saves applications from writing full event switches manually.

Example following 4.1 API conventions:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration
class ManagedReportingCredentials {

    @Bean
    ManagedSecret reportingCredentials(DatabaseCredentialSink sink) {
        return ManagedSecret.rotating(
            "database/creds/reporting",
            secrets -> secrets.as(UsernamePassword::from)
                .applyTo(sink::replace)
        );
    }
}
```

A `ManagedSecret` bean can be collected and registered via `SecretRegistrar`/`AbstractVaultConfiguration`. This pattern applies to 4.1; older versions lack this API. The `replace` callback must still handle **pool transitions** and readiness as discussed above, rather than simply assigning passwords to a Java field.

When creating containers and registrars outside auto-configuration, register `ManagedSecret` with `SecretsRegistry`/container per API contract and ensure startup order. Avoid running two independent containers managing the same secret unless lease/token ownership is intentionally isolated, as revocations/rotations can interfere.

## 10. Least privilege, security, and operations

The workload token must be permitted by Vault to **request credentials** at the exact path:

```hcl
path "database/creds/reporting" {
  capabilities = ["read"]
}
```

This policy is a minimal example for **reading the credential-issuance endpoint**. Renewing or revoking leases also depends on lease APIs, identity, token ownership, and Vault policies; verify actual required permissions rather than granting `sys/*` or `database/*` broadly just to silence errors. Root tokens are inappropriate as default identities for production services.

Core principles to maintain:

- Protect transport to Vault with **HTTPS/TLS**, verifying certificates and hostnames.
- Use workload authentication (Kubernetes, AppRole, or equivalent); never hardcode tokens, secret IDs, or database passwords in source code.
- Never write `lease_id`, usernames/passwords, tokens, or full `SecretLeaseCreatedEvent.getSecrets()` maps to logs or traces; lease IDs can also authorize sensitive management actions.
- Bound the number of tracked secrets; a dynamic credential request can create real accounts in databases.
- Monitor **create/renew/rotate/revoke** counts, auth/permission errors, timeouts, consumer update latency, and pool connections still holding stale credentials.
- When a lease expires with no replacement available, **reject credential-dependent work** or shed load cleanly; never use public fallback passwords.

## 11. Failure classification and response

| Situation | Possible cause | Recommended action |
|---|---|---|
| `SecretNotFoundEvent` at startup | Wrong mount/role/path or disabled backend | Inspect `database/creds/reporting` and read permissions |
| `SecretLeaseErrorEvent` during renewal | Network/TLS failure, token denied, non-renewable lease | Inspect status code, apply bounded retry, verify lease validity |
| Login token expired | `SessionManager` failed to renew/re-login or workload proof expired | Restore auth session and re-verify child leases |
| Lease near expiry and renewal fails | Max TTL reached or Vault outage | Prepare rotation or unavailable state |
| Rotated yet DB connections still fail | Consumer/pool has not adopted new credentials | Inspect readiness, new pool creation, and old pool draining |
| Multiple DB users proliferating | Duplicate registrations/clients or excessive create retries | Check instance counts, active lease metrics, and retry budgets |
| Scheduler lags or long JVM pause | Lease expires before callback runs | Monitor scheduler lag and consumer readiness |
| Shutdown invalidates active credentials | `destroy()` executes revocation | Stop inbound traffic and close resources before revoking |

Never write `catch (Exception e) { return oldPassword; }`. Retaining an invalidated old password spreads failures across the pool. Instead, classify the root cause, emit safe metrics, and mark the workload ready only when valid credentials exist.

## 12. Testing SecretLeaseContainer

### 12.1. Unit testing event consumers

Separate **event-to-update conversion** from Vault I/O code. In unit tests, construct synthetic events with dummy data and verify the consumer:

1. Processes only events matching its `RequestedSecret`.
2. Extracts `username/password` accurately without logging sensitive values.
3. Replaces credentials on both `SecretLeaseCreatedEvent` and `SecretLeaseRotatedEvent`.
4. Marks the consumer unavailable upon `SecretLeaseExpiredEvent`.
5. Rejects updates when fields are missing or have unexpected types.

Mocking or faking `DatabaseCredentialSink` verifies consumer logic without provisioning real database users. This test **does not prove** Vault can renew leases or that pools transition connections properly.

### 12.2. Integration testing with dedicated test Vault and database

Provision a dev/test Vault with the Database secrets engine wired to a **test database**, a short-TTL `reporting` role, and least-privilege policies. Use test containers or an isolated Vault instance; never test against production databases.

| Scenario | Expectation |
|---|---|
| Container starts | Requests credentials and emits `SecretLeaseCreatedEvent` |
| Renewable lease within lifetime | Performs renewal and emits `AfterSecretLeaseRenewedEvent` when Vault allows |
| Lease hits max TTL / non-renewable | `ROTATE` mode fetches new secret and emits `SecretLeaseRotatedEvent` |
| `RENEW` mode reaches expiry | Does not automatically switch to rotation |
| Lease revoked in Vault | Credentials stop working; app reports failure/rotates per policy |
| Parent token revoked | Dependent leases may be revoked; verify session recovery and re-acquisition |
| Vault returns `403` or drops connection | Error listener receives failure state; payloads are not logged |
| Start/stop/destroy | Verify scheduling, renewal stop, and revocation per lifecycle contract |
| Pool consumer updates | New connections use new credentials; old connections drain cleanly |
| Late listener registration | Define initial secret loading clearly so updates are not missed |

Because lease tests depend on **wall-clock time, max TTL, and schedulers**, avoid relying solely on `Thread.sleep(...)` and expecting exact millisecond firing. Inspect Vault audit/metrics, wait on bounded conditions, and verify event sequences against Vault capabilities.

### 12.3. System fault testing

Inject timeouts during credential issuance, block the network temporarily at renewal time, force token expiration, and simulate the database rejecting stale credentials. Measure request counts, recovery latency, pool transitions, and alerts. Confirm end users never receive error messages containing lease IDs, passwords, or Vault tokens.

## 13. Practice exercise: tracking credentials for reporting-service

**Scenario:** `reporting-service` runs on Kubernetes, using `VaultTemplate` and Kubernetes authentication to request credentials at `database/creds/reporting`. Credentials have a short TTL and feed a datasource. The service also reads KV v2 for slowly changing config, though KV v2 is not rotated by a Database lease.

### Implementation steps

1. On test Vault, configure the Database secrets engine and `reporting` role issuing users/passwords on the test database. Grant only `read` on `database/creds/reporting` to the workload.
2. Configure `VaultOperations` with HTTPS, a workload-appropriate `SessionManager`, and a `TaskScheduler` for the lease container.
3. Create `RequestedSecret.rotating("database/creds/reporting")`, register listeners before container startup, and attach `DatabaseCredentialSink`.
4. On `SecretLeaseCreatedEvent`, validate credentials and initialize the datasource; on `SecretLeaseRotatedEvent`, open connections with the new account and swap pools cleanly.
5. On `SecretLeaseExpiredEvent` or unrecoverable errors, transition the service to unavailable/degraded per business requirements; never use expired passwords.
6. Test successful renewal, max-TTL-triggered rotation, Vault timeouts, revoked tokens, and shutdown; verify metrics rather than relying solely on logs.
7. Verify all requests use TLS, listeners never log passwords/tokens, and active transactions drain properly.

### Self-check questions

1. What problem does `SecretLeaseContainer` solve that `VaultTemplate.read(...)` does not solve on its own?
2. When do `RENEW` and `ROTATE` behave differently? Why does `ROTATE` not necessarily generate new secrets on every scheduler cycle?
3. Why can `SecretLeaseExpiredEvent` arrive later than the exact moment Vault revokes a lease?
4. Does `SessionManager` renewing the Vault token automatically extend a database lease? What impact does a revoked token have on child leases?
5. If a listener receives a new username/password, is that enough for existing open pool connections to change identity automatically?
6. What differentiates `stop()`, `destroy()`, and `unregister(...)`?
7. When should you consider `ManagedSecret` or `CertificateContainer` instead of managing `SecretLeaseContainer` manually?

**Key takeaway:** `SecretLeaseContainer` manages **leased secrets** through `RequestedSecret` registrations, a scheduler, and lifecycle events. `RENEW` attempts to keep the current lease alive; `ROTATE` requests a fresh secret once the old lease expires. Credential consumers must adopt rotated values and protect connection pools, while `SessionManager` manages login tokens. Coordinating these distinct lifecycles keeps Java access to Vault stable and secure.

## References

- [Spring Vault 4.1 — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
- [Spring Vault API — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html).
- [Spring Vault API — RequestedSecret](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html).
- [Spring Vault API — SecretLeaseCreatedEvent](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html).
- [Spring Vault API — ManagedSecret (4.1)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html).
- [Spring Vault API — Lease Events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html).
