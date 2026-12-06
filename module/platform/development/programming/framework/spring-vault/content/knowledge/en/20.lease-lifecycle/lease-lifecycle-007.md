# TaskScheduler, Expiry Threshold, and Minimum Renewal Interval

In a Java application using **Spring Vault** to fetch dynamic credentials from HashiCorp Vault, information such as a database username and password is usually valid only for a bounded period. Vault returns a **lease** with a time to live (TTL), renewability, and a `lease_id` identifier. If the application does not manage the lease, the credential may be revoked while the connection pool still attempts to use it. If it renews too frequently, the application can generate unnecessary load on Vault.

The **Lease Lifecycle** chapter focuses on three coordinating elements in `SecretLeaseContainer`: **`TaskScheduler`** for scheduling background tasks, **`expiryThreshold`** defining the lead time before lease expiration to act proactively, and **`minRenewal`** preventing consecutive renewals from firing too closely together. These mechanisms support Java services fetching secrets via `VaultTemplate`, but they differ from the **Vault login token** lifecycle managed by `SessionManager`. This lesson also connects to KV secrets, Transit encryption, PKI, policies, error handling, and integration testing.

## 1. What Is a Lease and Which Data Needs Scheduling?

Suppose the Vault database secrets engine is mounted at `database`, and role `report-readonly` is authorized to issue temporary database accounts. The application calls `GET /v1/database/creds/report-readonly` and receives a response like:

```json
{
  "lease_id": "database/creds/report-readonly/example-lease-id",
  "lease_duration": 300,
  "renewable": true,
  "data": {
    "username": "v_demo_reader",
    "password": "fake-secret-for-test-only"
  }
}
```

Each field has a distinct meaning:

| Field | Meaning | How the Application Uses It |
| --- | --- | --- |
| `lease_id` | Lease identifier to renew or revoke via API | Not `X-Vault-Token`, not the role name |
| `lease_duration` | Valid TTL, in **seconds**, at issuance/renewal time | Basis for calculating the next scheduled action |
| `renewable` | Vault indicates renewal may be attempted | `true` does not guarantee infinite renewal; still subject to max TTL/role/policy |
| `data.username`, `data.password` | Dynamic credential for the target system | Must be protected and updated wherever used if replaced |

**A secret lease is distinct from a Vault login token.** The token sent in `X-Vault-Token` has its own TTL. When the parent token expires or is revoked, Vault may revoke child leases attached to that token. Renewing the Vault token does not mean all dynamic credentials were renewed; conversely, a valid lease does not replace the Vault token's permissions needed to invoke renew/revoke. Moreover, **static KV v2** does not inherently carry a renewable lease; reading a static secret via `VaultTemplate.opsForKeyValue` does not turn it into a dynamic credential.

## 2. Three Components That Govern Processing Timing

```mermaid
flowchart TD
    A["Vault issues dynamic secret<br/>lease_id + TTL + renewable"] --> B["SecretLeaseContainer records lease"]
    B --> C["TaskScheduler schedules using clock"]
    C --> D{"Lease renewable and enough time left?"}
    D -- "Yes" --> E["Send renew request to Vault"]
    E --> F{"Vault approves?"}
    F -- "Yes" --> G["Update TTL, schedule next attempt"]
    F -- "No" --> H["Handle error via LeaseStrategy<br/>and events"]
    D -- "No / expired" --> I{"RequestedSecret mode?"}
    I -- "Rotating" --> J["Request new secret when rotation needed"]
    I -- "Renewable" --> K["Report expiration; do not auto-reissue via rotate mode"]
    G --> C
```

| Element | Spring Vault API | Role |
| --- | --- | --- |
| Scheduler | `TaskScheduler`; passed via constructor or `setTaskScheduler(...)` | Executes checks/renewals on background threads |
| Expiry threshold | `setExpiryThreshold(Duration)` | Sets buffer before TTL expires to begin processing |
| Minimum renewal interval | `setMinRenewal(Duration)` | Prevents renewals from being scheduled too frequently |
| Error-handling rule | `setLeaseStrategy(LeaseStrategy)` | Decides whether to retain or drop lease after error |
| Managed target | `RequestedSecret`, `requestRenewableSecret`, `requestRotatingSecret` | Specifies path to track and secret behavior |

Per current Spring Vault documentation, `SecretLeaseContainer` defaults **`expiryThreshold` to 1 minute** and **`minRenewal` to 10 seconds**. When overridden, both values are non-negative `Duration`s. `TaskScheduler` provides the clock and executes tasks over time; it does not issue leases or alter Vault policies.

### `expiryThreshold`: Preparing Before TTL Expires

Suppose Vault issues a 5-minute lease at 10:00:00, and the application configures `expiryThreshold=45s`. The expected schedule targets around **10:04:15**, leaving 45 seconds before the 10:05:00 deadline. If renewal succeeds and Vault returns a new TTL, the schedule must be recomputed from the **new TTL**, rather than repeating a fixed interval from application startup.

```text
10:00:00                      10:04:15            10:05:00
   |----------------------------|---------------------|
   Receive 300s TTL lease       Renewal window      Old deadline
                              (45 seconds left)
```

This is a **conceptual model to understand the threshold**, not a guarantee Spring Vault will send the HTTP request at that exact millisecond. Actual timing depends on the scheduler, `minRenewal`, HTTP latency, actual granted TTL, and system load. If Vault rejects renewal due to max TTL or role changes, `expiryThreshold` cannot extend the credential's lifetime.

### `minRenewal`: Avoiding Tight Renewal Loops

With very short-TTL leases, setting `expiryThreshold` larger than the TTL can make the system always perceive the lease as "about to expire." `minRenewal` enforces a minimum interval before attempting the next renewal, curbing continuous request bursts.

Illustrative examples:

| Initial TTL | Expiry threshold | Min renewal | What to Watch For |
| --- | --- | --- | --- |
| 30 minutes | 1 minute | 10 seconds | Wide preparation window, usually low pressure |
| 5 minutes | 45 seconds | 10 seconds | Reasonable buffer for network errors and retries |
| 30 seconds | 1 minute | 10 seconds | Threshold exceeds TTL; inspect actual schedule to avoid overly early or tight renewals |
| 8 seconds | 5 seconds | 10 seconds | Lease shorter than min renewal; risks expiring before next processing attempt |

No single pair of numbers fits every application. Base settings on the TTL **real Vault returns**, network latency, credential criticality, and secrets engine renewal limits. For extremely short leases, review the Vault role/TTL configuration first rather than blindly dropping `minRenewal` to 0.

## 3. What Does `TaskScheduler` Actually Do?

`TaskScheduler` is a Spring Framework interface capable of executing tasks at a designated time. `SecretLeaseContainer` uses the scheduler to schedule renewal/rotation work **on background threads**. Simply creating a `TaskScheduler` does not automatically register secrets or send renew requests; a container managing `RequestedSecret` and running its lifecycle is required.

In Spring applications, `ThreadPoolTaskScheduler` is straightforward to configure:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class LeaseSchedulerConfiguration {

    @Bean("vaultLeaseScheduler")
    ThreadPoolTaskScheduler vaultLeaseScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("vault-lease-");
        scheduler.setRemoveOnCancelPolicy(true);
        return scheduler;
    }
}
```

When declared as a Spring bean, `ThreadPoolTaskScheduler` is initialized and shut down by the container along the standard lifecycle. Pool size `2` **is illustrative only**: measure tracked secret counts, Vault latency, and listener workload to size it properly. If a scheduler thread is blocked by slow HTTP or heavy listener work, other leases may renew late.

Keep in mind:

- The scheduler relies on the **application host's clock**. Clock skew, CPU starvation, or host sleep shifts when leases are checked.
- Do not write listeners that run slow database calls or uncontrolled synchronous network queries on the renewal thread itself.
- Do not share the scheduler with long-running batch tasks if their load can delay lease renewals.
- Set finite timeouts on the Vault HTTP client; a hung request can tie up a worker indefinitely.
- Multiple application instances can hold separate leases. Never assume two schedulers in two pods manage the exact same lease unless a lease ID was intentionally shared.

## 4. Configuring `SecretLeaseContainer` in Java

The example below assumes the Spring Vault project already has a `VaultOperations` bean authenticated securely via workload identity. The container tracks dynamic database credentials at `database/creds/report-readonly`. Imports match Spring Vault 3.2+/4.x:

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.AfterSecretLeaseRenewedEvent;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;
import org.springframework.vault.support.LeaseStrategy;

@Configuration
class DatabaseLeaseConfiguration {

    @Bean
    SecretLeaseContainer databaseSecretLeaseContainer(
            VaultOperations vaultOperations,
            @Qualifier("vaultLeaseScheduler") TaskScheduler scheduler) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, scheduler);

        container.setExpiryThreshold(Duration.ofSeconds(45));
        container.setMinRenewal(Duration.ofSeconds(10));
        container.setLeaseStrategy(LeaseStrategy.retainOnIoError());

        RequestedSecret requested = container
                .requestRotatingSecret("database/creds/report-readonly");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseCreatedEvent) {
                    // Secret received; pass credential to a dedicated manager component.
                }
                if (event instanceof AfterSecretLeaseRenewedEvent) {
                    // Renewal succeeded; record metric, do not log lease/credential.
                }
                if (event instanceof SecretLeaseExpiredEvent) {
                    // Emit alert; stop using invalid credential.
                }
            }
        });

        return container;
    }
}
```

In a Spring environment, `SecretLeaseContainer` implements `SmartLifecycle` and `InitializingBean`; the framework handles bean initialization/start/stop. **Do not call `afterPropertiesSet()` and `start()` manually again** on a bean managed by `ApplicationContext`. If instantiating the container manually in a program without Spring lifecycle management, invoke initialization/start and destroy per the API contract.

Attach listeners **before the container starts** to avoid missing the first `SecretLeaseCreatedEvent`. When the same path is registered multiple times, the container merges identical `RequestedSecret` registrations; however, if you construct multiple separate containers for the same path, each container may request and manage **its own lease**.

**Important when using Spring Cloud Vault:** the starter may already register a `SecretLeaseContainer` via auto-configuration to manage property sources. Do not add a second bean for the same secret without clarifying which bean owns renewal/rotation. The example above is for cases where you deliberately manage a dedicated container; verify the bean graph and credential application flow before shipping.

### Renewable vs. Rotating

`SecretLeaseContainer` offers two convenience options:

```java
RequestedSecret a = container
        .requestRenewableSecret("database/creds/report-readonly");

RequestedSecret b = container
        .requestRotatingSecret("database/creds/report-readonly");
```

These two calls represent **two alternative modes for illustration**, not something to register side-by-side for the same application expecting them to cooperate on a single lease.

| Mode | While Lease Is Valid and Renewable | When Lease Expires |
| --- | --- | --- |
| Renewable | Renews as appropriate | Emits expiration event; does not automatically switch to a new secret via rotating mode |
| Rotating | Still attempts renewal when possible | Requests a new secret per container rotation policy after detecting expiration |

For dynamic database credentials, rotating is usually helpful if credentials cannot be renewed past max TTL. However, **receiving a new credential does not automatically update all open database connections**: a listener or `ManagedSecret` component must apply the new username/password to the client/pool and refresh connections appropriately.

## 5. Configuring Spring Cloud Vault via YAML

If the application uses **Spring Cloud Vault Config**, the corresponding properties live under `spring.cloud.vault.config.lifecycle`:

```yaml
spring:
  config:
    import: vault://
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        role: reporting-service
        kubernetes-path: kubernetes
      config:
        lifecycle:
          enabled: true
          expiry-threshold: 45s
          min-renewal: 10s
      database:
        enabled: true
        backend: database
        role: report-readonly
```

Explanation:

| Property | Applies To | Role |
| --- | --- | --- |
| `spring.cloud.vault.config.lifecycle.enabled` | Secret/property source lifecycle | Enables lease management and rotation; usually enabled by default |
| `spring.cloud.vault.config.lifecycle.expiry-threshold` | Secret lease | Renews before TTL expires, expressed as a `Duration` |
| `spring.cloud.vault.config.lifecycle.min-renewal` | Secret lease | Prevents overly frequent renewals |
| `spring.cloud.vault.database.backend` | Database secrets engine | Vault mount holding database credentials |
| `spring.cloud.vault.database.role` | Database secrets engine | Role issuing dynamic credentials |
| `spring.cloud.vault.authentication` | Vault session/login | Selects workload authentication; Kubernetes here |

This is a **dedicated property group for secret leases**. `spring.cloud.vault.session.lifecycle.refresh-before-expiry` and `spring.cloud.vault.session.lifecycle.expiry-threshold` belong to the **Vault login token** lifecycle, not aliases for `config.lifecycle.*`. Never mix up one group to tune the other.

Property sources updating credentials in the Spring `Environment` also do not guarantee every bean or connection pool is reconfigured. Verify the refresh capabilities of the specific client—for instance, whether HikariCP or the datasource supports runtime credential replacement—before claiming rotation works end-to-end.

Depending on the Spring Cloud Vault version, `config.lifecycle.lease-strategy` may also be exposed to select renewal error handling. Check your resolved library version; do not invent YAML properties from Java methods if your Spring Cloud Vault branch does not support binding them.

## 6. How the Scheduler Coordinates with the Vault Renewal API

A typical dynamic lease lifecycle:

```mermaid
sequenceDiagram
    participant App as Java app
    participant S as TaskScheduler
    participant C as SecretLeaseContainer
    participant Vault as HashiCorp Vault
    App->>C: Register database/creds/report-readonly
    C->>Vault: GET /v1/database/creds/report-readonly
    Vault-->>C: lease_id, TTL, renewable, credentials
    C->>S: Schedule renewal per TTL and thresholds
    S-->>C: Trigger near expiration
    C->>Vault: POST /v1/sys/leases/renew
    Vault-->>C: New TTL/renewable or error
    alt Renew succeeds
        C->>S: Recompute next schedule time
    else Renew no longer possible
        C-->>App: Lease event / error
        C->>Vault: Request new secret when in rotating mode
    end
```

In modern Vault, the lease renewal endpoint is typically `POST /v1/sys/leases/renew`; the exact endpoint Spring Vault calls is abstracted through `LeaseEndpoints` for Vault version compatibility. Example HTTP request for understanding the payload—do not construct manually when `SecretLeaseContainer` already manages it:

```http
POST /v1/sys/leases/renew HTTP/1.1
Host: vault.internal.example:8200
X-Vault-Token: <VALID_VAULT_CLIENT_TOKEN>
Content-Type: application/json

{
  "lease_id": "database/creds/report-readonly/example-lease-id",
  "increment": "60s"
}
```

Vault may grant a renewal **shorter than requested**, reject renewal, or allow the lease to live only up to max TTL. In tests, never assume `increment=60s` is guaranteed to return a 60-second TTL. When a lease is non-renewable, lacks a `lease_id`, or has expired, the application must switch strategies appropriately; changing `expiryThreshold` cannot make a non-renewable lease renewable.

**Token interaction:** Vault uses the active token to authorize renewals; an expired token can cause renewal failures while leases tied to that token may be revoked. For long-running applications, coordinate `SessionManager`/token re-login and lease restart mechanisms. Spring Vault includes authentication listeners on `SecretLeaseContainer` in supported versions to hook into login token events; do not assume re-logging in keeps old leases alive automatically.

## 7. When Renewal Fails: Do Not Accelerate the Scheduler Indefinitely

`LeaseStrategy` allows `SecretLeaseContainer` to decide whether to **retain or drop** lease metadata after encountering an error:

```java
container.setLeaseStrategy(LeaseStrategy.dropOnError());
container.setLeaseStrategy(LeaseStrategy.retainOnError());
container.setLeaseStrategy(LeaseStrategy.retainOnIoError());
```

These lines show **three mutually exclusive options to choose from**, not three lines to call sequentially in real configuration. `retainOnIoError()` is often considered when retaining leases across transient network errors while dropping them per policy on other errors; the final choice depends on credential type and application sensitivity.

| Case | Indicator | Handling Worth Considering |
| --- | --- | --- |
| Vault renew succeeds | Returns new TTL | Update schedule, keep using credential |
| Timeout or transient I/O error | Request fails to reach Vault or response lost | Retain state in a controlled manner if lease isn't truly expired; bounded retry |
| Vault returns `403` | Token lacks permissions, token revoked, or invalid lease | Classify token/session, policy, and lease; no infinite retry |
| Lease reached max TTL | Vault refuses to extend TTL further | Transition to rotation if a new credential is needed |
| Non-renewable lease | `renewable=false` | Do not loop renewals; use rotate strategy or dedicated re-issuance |
| Scheduler blocked / clock skew | No renewal before expiry despite healthy Vault | Inspect thread pool, clock, queue latency, HTTP timeouts |
| Application shutdown | `destroy`/lifecycle stops container | Verify revocation per Spring Vault contract and resource cleanup |

`LeaseStrategy` governs behavior after **renewal errors**; it does not make a lease already revoked by Vault valid again. For credentials accessing production databases, ensure expired credentials are never used even if local state retains the lease.

Lease events may fire on the **container startup thread** or a background thread. Never print the entire event object since it can contain secrets or sensitive metadata. Instead, track auth method name, engine type, event type, latency, and sanitized error counts.

## 8. Watching `SecretLeaseEvent` and Updating Resources

Key event types:

| Event | When Emitted | Application Action |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret and (if any) lease fetched | Apply credential safely to client; never log password |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded | Update TTL and status metrics |
| `SecretLeaseExpiredEvent` | Container marks lease expired per TTL/predicate | Stop using old credential, transition unhealthy if needed |
| `SecretLeaseRotatedEvent` | New secret acquired in rotating flow | Swap credential in consumers; refresh connections as needed |
| `SecretLeaseErrorEvent` | Vault or I/O error during lease operation | Emit metric/alert, classify root cause |
| `SecretNotFoundEvent` | Secret not found at registered path | Check path/mount/role/policy |

For a database connection pool, the listener receiving `SecretLeaseRotatedEvent` is only a **signal**. Mutating `username/password` on a `DataSource` does not guarantee existing connections using old credentials are replaced or that open connections won't be dropped when the account expires. Inspect driver/pool behavior; rebuilding the pool or using a dedicated credential rotation mechanism may be required.

For static KV v2 secrets, do not rely on renewal events to infer a new secret version exists; KV v2 version metadata and secret updates are a separate flow. For Transit encryption, ciphertexts do not carry auto-renewing leases. PKI certificates have their own **X.509 expiration timestamp**; newer Spring Vault versions provide `CertificateContainer` to manage certificate re-issuance—do not treat secret lease renewal as a drop-in replacement for all PKI flows.

## 9. Verifications Worth Writing

### Parameter Verification Without Real Vault

For Java configuration, you can verify parameters set on the container:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;

class LeaseTuningTest {

    @Test
    void appliesExpiryAndRenewalDurations() {
        VaultOperations vaultOperations = mock(VaultOperations.class);
        SecretLeaseContainer container = new SecretLeaseContainer(vaultOperations);
        container.setExpiryThreshold(Duration.ofSeconds(45));
        container.setMinRenewal(Duration.ofSeconds(10));

        assertEquals(Duration.ofSeconds(45), container.getExpiryThreshold());
        assertEquals(Duration.ofSeconds(10), container.getMinRenewal());
    }
}
```

This JUnit 5 and Mockito snippet only checks configuration fields. It does not prove the scheduler fires HTTP requests on time. Behavioral testing requires a fake HTTP server and a controllable scheduler/clock.

### HTTP Contract Tests and Integration Tests

A fake Vault HTTP server can serve the following response sequence:

```text
GET  /v1/database/creds/report-readonly -> lease_id=A, TTL=300, renewable=true
POST /v1/sys/leases/renew                -> lease_id=A, TTL=120, renewable=true
POST /v1/sys/leases/renew                -> 403, lease no longer renewable
GET  /v1/database/creds/report-readonly -> lease_id=B, TTL=300, new credential
```

Use a test schedule that **actually controls time** or reasonable bounded waits to verify call counts, request ordering, and lease events. Mocking `VaultOperations` to return canned secrets does not verify when `TaskScheduler` triggers.

| Scenario | What to Verify |
| --- | --- |
| TTL longer than expiry threshold | Renewal occurs before expiry with desired buffer |
| TTL shorter than expiry threshold | No tight renewal loop; respects `minRenewal` floor |
| Renew returns unexpected TTL | Next schedule uses the TTL **actually returned by Vault** |
| `renewable=false` | No infinite renewal loop |
| Renewal fails with `403` | Error event/`LeaseStrategy` activates; does not silently keep using dead credential |
| Network timeout | Scheduler is not blocked forever; recovery is bounded |
| Rotating mode | Secret B is requested when A expires; downstream receives new credential |
| Multiple requested secrets | One delayed job does not push other leases past expiration |
| Parent token revoked | System detects new token/session and handles child leases appropriately |
| Shutdown | Stops background tasks and revokes leases per contract; no dangling threads |

With an isolated Vault integration test, configure a real database secrets engine or equivalent test environment, set short TTLs, and use a policy with only the permissions needed to read/renew/revoke credentials. Observe lease expiration, impact on the database user, and ability to re-establish connections after rotation. Never use production credentials or databases in tests, and always clean up leases, tokens, roles, and test resources.

## 10. How to Choose Thresholds in Operations

A practical decision process:

1. **Measure the TTL Vault actually grants** per engine/role; do not infer solely from role config since Vault may enforce a lower cap.
2. **Measure renewal latency** at p95/p99 and scheduler delay under load, including when Vault is slow.
3. **Choose `expiryThreshold`** larger than your budget for network latency, scheduler drift, and allowed error retries, while smaller than typical TTLs so renewals don't trigger immediately upon issuance.
4. **Choose `minRenewal`** large enough to prevent tight renewal loops; if TTL is only a few seconds, fix the Vault TTL configuration first.
5. **Review rotation policy:** non-renewable credentials or those hitting max TTL must be re-issued, and downstream consumers must adopt the new values.
6. **Monitor metrics** after rollout; tune based on renewal success rate, requests/sec, late renewals, and application readiness.

Useful metrics include active leases, renewal attempts/successes/failures per engine, remaining time at renewal, scheduler execution delay, rotating events, database authentication failures, and Vault token re-login counts. Never put `lease_id`, Vault tokens, or real usernames/passwords into metric labels, as doing so risks leaking secrets and causing high cardinality.

When a lease expires because a task ran late, the cause could be an undersized thread pool, slow listeners, CPU starvation, clock drift, Vault network failures, or slow Vault renewal responses. **Do not assume increasing `expiryThreshold`** solves every case; first pinpoint where the delay originates.

## 11. Hands-on Exercise

**Scenario:** a Java service fetches database credentials from `database/creds/report-readonly`. Vault grants a 5-minute TTL lease with `renewable=true`. The application uses Spring Cloud Vault or Spring Vault Core with `SecretLeaseContainer`, and Vault occasionally responds 2–5 seconds slowly.

1. Explain the differences between `TaskScheduler`, `expiryThreshold`, and `minRenewal`, and why they are not interchangeable.
2. Configure `expiryThreshold=45s` and `minRenewal=10s`. Mark the expected renewal window on a 5-minute TTL timeline and explain why this is only an estimate.
3. Create a dedicated `ThreadPoolTaskScheduler` and add `SecretLeaseContainer` in rotating mode; register listeners before lifecycle start.
4. Build test fixtures for lease A, successful renewal, rejected renewal, and lease B; verify the scheduler, events, and credential swap on rotation.
5. Set an 8-second TTL in tests to observe interaction with `minRenewal=10s`; propose fixes on the Vault role or application configuration.
6. Revoke the parent Vault login token in a test environment, inspect dependent leases, and recover through the appropriate auth/token lifecycle workflow.
7. Emit renewal success/failure and latency metrics without exposing `lease_id`, Vault tokens, or database passwords.

**Completion criteria:** learners correctly configure `TaskScheduler`/lease thresholds, distinguish renewal from rotation, explain why renewal is never guaranteed, detect delayed schedulers, and test behavior when credentials must be replaced.

## References

- Spring Vault — [Credential Rotation, TTL Tuning, and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
- Spring Vault — [SecretLeaseContainer JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html).
- Spring Vault — [LeaseStrategy JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/LeaseStrategy.html).
- Spring Cloud Vault — [Application Properties: config.lifecycle](https://docs.spring.io/spring-cloud-vault/reference/appendix.html).
- HashiCorp Vault — [Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease).
- HashiCorp Vault — [System Lease API](https://developer.hashicorp.com/vault/api-docs/system/leases).
