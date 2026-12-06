# RequestedSecret with Renew or Rotate Mode

In a Java application using **Spring Vault**, reading a secret from HashiCorp Vault is only the first step. If the secret is dynamic login credentials for PostgreSQL, MySQL, MongoDB, or another service, Vault typically attaches a **lease**: a usage duration, a lease identifier, and renewal capability. Once the lease expires or is revoked, the credential may no longer be valid even though the application still holds the same username/password in memory.

Spring Vault provides `RequestedSecret` to describe **the secret path to manage and how to handle it once the lease expires**. There are two modes: **`RENEW`** and **`ROTATE`**. `SecretLeaseContainer` accepts this request, fetches the secret, schedules renewals, and publishes events so the application knows when a new credential arrives or a lease encounters issues.

This lesson belongs to the **Lease Lifecycle** chapter in the **SPRING_VAULT** module: using `VaultTemplate` to access Vault, workload authentication, least-privilege permissions, and safely managing token/lease lifecycles. The focus is on **selecting and operating `RequestedSecret`**, using database credentials as the running example; Transit encryption and PKI tasks have their own lifecycles that must be kept distinct.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **secret value**, **secret lease**, **Vault login token**, **TTL**, **renew**, and **rotation**.
2. Create `RequestedSecret.renewable(path)` or `RequestedSecret.rotating(path)` and understand the meaning of `RequestedSecret.Mode.RENEW`/`ROTATE`.
3. Register `RequestedSecret` with `SecretLeaseContainer` and observe creation, renewal, expiration, and rotation events.
4. Grasp the difference between **renewing the same credential** and **fetching a new credential and updating the application**.
5. Diagnose errors caused by expired leases/tokens, Vault policies, network connectivity, or database pools still holding old credentials.
6. Design integration tests for both modes without exposing authentication data.

## 2. Foundational Concepts

### 2.1. What Does a Leased Secret Look Like?

With the Vault Database secrets engine mounted at `database/`, an authorized application can request credentials at `database/creds/reporting`. Illustrative HTTP response (real values replaced with placeholders):

```json
{
  "request_id": "<request-id>",
  "lease_id": "database/creds/reporting/<lease-identifier>",
  "renewable": true,
  "lease_duration": 3600,
  "data": {
    "username": "v-reporting-<generated>",
    "password": "<sensitive-password>"
  }
}
```

Three key fields:

- `lease_id`: identifier Vault uses to manage the lifecycle of the **issued dynamic credential**. This is not a `Vault token`.
- `lease_duration`: granted TTL, typically in **seconds**; for example, `3600` equals one hour.
- `renewable`: indicates whether the lease **is eligible for renewal requests**. Actual renewal remains subject to engine, role, max TTL, and token status constraints.

When a lease is renewed successfully, Vault updates the lease expiration; **username/password usually stay the same**. When the application **fetches a new set of credentials**, Vault can return a different username/password and `lease_id`. Only that constitutes a credential-level **rotation**.

### 2.2. Secret Leases Differ from Vault Login Tokens

| Object | Where Does It Come From? | What Is It Used For? | Lifecycle |
| --- | --- | --- | --- |
| **Vault login token** | AppRole, Kubernetes, AWS, Token auth, etc. | Allows the app to call `VaultTemplate` with ACL policies | Separate TTL, renew, re-login, revoke |
| **Secret lease** | Issued by Vault alongside a dynamic secret | Tracks and bounds the lifetime of the credential | Separate TTL, renew, expire, revoke |
| **Dynamic credential** | E.g., `database/creds/reporting` | Logs into the target database | Only trustworthy while the lease remains valid |
| **RequestedSecret** | Created by the Spring Vault application | Describes which secret to track and the handling mode | Not itself a token, credential, or lease |

**Do not confuse renewing a Vault token with renewing a secret lease.** Login tokens may be managed by `LifecycleAwareSessionManager`; secret leases are managed by `SecretLeaseContainer`. If the Vault token that issued the lease expires or is revoked, leases tied to it may also be revoked, rendering individual secret renewal unable to save the credential.

### 2.3. When Does a Secret Have a Lease?

Secrets engines that generate dynamic credentials, such as Database, typically return a renewable lease. Conversely, reading a static KV v2 value does not mean Vault creates a **renewable dynamic lease** for that value. Do not assume every secret has a `lease_id` or can be renewed/rotated by the same mechanism.

## 3. What Is `RequestedSecret`?

The class `org.springframework.vault.core.lease.domain.RequestedSecret` is an **immutable specification of a secret to track**. It contains:

- **`path`**: the Vault path to fetch the secret from, e.g., `database/creds/reporting`, **without a leading `/`**.
- **`mode`**: the strategy when the lease can no longer be extended, either `RENEW` or `ROTATE`.

Spring Vault provides these factories:

```java
import org.springframework.vault.core.lease.domain.RequestedSecret;

RequestedSecret renewable =
        RequestedSecret.renewable("database/creds/reporting");

RequestedSecret rotating =
        RequestedSecret.rotating("database/creds/reporting");

RequestedSecret explicit =
        RequestedSecret.from(RequestedSecret.Mode.ROTATE,
                             "database/creds/reporting");
```

The snippet above shows **three independent illustrative options**. Real applications usually register **only one mode per credential source** to avoid managing two competing lifecycles on the same path.

You can inspect `requestedSecret.getPath()` and `requestedSecret.getMode()`. The exact Java enum constants are `RequestedSecret.Mode.RENEW` and `RequestedSecret.Mode.ROTATE`.

**Note:** a `RequestedSecret` object only captures the request. Calling `RequestedSecret.rotating(...)` alone will **not** create credentials, renew leases, or start background jobs. It must be registered with an active `SecretLeaseContainer`.

## 4. Comparing `RENEW` and `ROTATE`

Both modes **attempt renewal** if the lease is eligible. The key difference lies in **behavior once the lease hits its limit and expires**:

| Criterion | `RequestedSecret.Mode.RENEW` | `RequestedSecret.Mode.ROTATE` |
| --- | --- | --- |
| Meaning | Keep the existing lease/credential alive as long as possible | Keep the existing lease alive, then acquire a new secret |
| On container start | Fetches initial secret | Fetches initial secret |
| When `renewable=true` and renewable | Sends renewal requests | Sends renewal requests |
| When lease reaches max expiration | Detects expiry; **does not automatically fetch replacement credentials** per mode | Detects expiry and **requests a new secret with a new lease** |
| Username/password on successful renew | Usually unchanged | Usually unchanged |
| Username/password after successful rotation | No automatic re-acquisition loop | May change completely |
| When service must outlive max TTL | Needs another mechanism to handle expiration | Can continue automatically with new credentials if consumers apply them |
| Suitable use case | Workflows with clear end points where credential must remain stable during lease | Databases/services needing continuous credential replacement at runtime |

**`ROTATE` does not mean "never renew."** More precisely: for a renewable lease, `ROTATE` **still renews first**, and once it can no longer extend and the lease expires, the container attempts to **fetch a new secret**. There is no guarantee rotation happens at an exact instant or with zero gap between credentials; that depends on Vault, scheduler, network, and consumers.

### Illustrative Timeline

Suppose Vault issues a database credential `A` at 09:00 with a 30-minute TTL, renewable, but with total lifetime capped until 11:00:

| Milestone | `RENEW` | `ROTATE` |
| --- | --- | --- |
| 09:00 | Receives credential A and lease L1 | Receives credential A and lease L1 |
| 09:25 | Container may renew L1 while eligible | Container may renew L1 while eligible |
| 10:30 | Continues renewing A if Vault permits | Continues renewing A if Vault permits |
| Around 11:00 | L1 expires; A is no longer guaranteed valid | L1 expires; container attempts to fetch credential B and lease L2 |
| After limit | Needs a separate re-issuance mechanism if connectivity is still required | Consumer receives notice to switch to B and prepares new connections |

These timestamps only illustrate the **mechanism**, not a default Spring Vault schedule. Different secrets engines, roles, or tokens impose different caps; expiry events may be emitted later than the actual expiration timestamp.

```mermaid
flowchart TD
    A["Register RequestedSecret"] --> B["SecretLeaseContainer.start()"]
    B --> C["Vault issues secret + Lease"]
    C --> D{"Lease eligible for renewal?"}
    D -- "Yes" --> E["Send sys/leases/renew"]
    E --> F{"Renew succeeded?"}
    F -- "Yes" --> D
    F -- "No / reached max TTL" --> G["Lease expired or no longer renewable"]
    D -- "No" --> G
    G --> H{"RequestedSecret.Mode"}
    H -- "RENEW" --> I["Emit expired event; do not automatically request new secret"]
    H -- "ROTATE" --> J["Request new secret from original path"]
    J --> K["New lease + SecretLeaseRotatedEvent"]
    K --> L["Consumer swaps in-use credential"]
```

In practice, transient network errors during renewal may be handled by `LeaseStrategy` rather than immediately treating the lease as expired. The diagram intentionally simplifies error branches to contrast the two modes clearly.

## 5. What Does `SecretLeaseContainer` Execute?

`org.springframework.vault.core.lease.SecretLeaseContainer` is a Spring lifecycle component (implementing `SmartLifecycle`) managing multiple `RequestedSecret` entries. The container:

1. Accepts registrations of secrets to track.
2. On `start()`, fetches secrets and lease metadata from Vault.
3. Schedules renewals on a `TaskScheduler` thread when leases qualify.
4. Applies `minRenewal`, `expiryThreshold`, and `LeaseStrategy` to handle timing/errors.
5. Dispatches events to `LeaseListener` and `LeaseErrorListener`.
6. In `ROTATE` mode, requests a new secret after the old lease expires and continues tracking the new lease.

### Registration Pattern

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.scheduling.TaskScheduler;

// vaultOperations and scheduler are injected from Spring configuration.
SecretLeaseContainer container =
        new SecretLeaseContainer(vaultOperations, scheduler);

RequestedSecret secret =
        RequestedSecret.rotating("database/creds/reporting");

container.addRequestedSecret(secret);
container.afterPropertiesSet();
container.start();
```

**Only use the code above when managing the container's lifecycle manually.** If the container is a Spring bean or Spring Cloud Vault auto-configured one, let the framework handle initialization/start/stop and avoid creating a parallel container. Once `start()` runs, the container may emit the initial secret event immediately; listeners must be registered beforehand.

The container also offers convenience methods:

```java
RequestedSecret s1 =
        container.requestRenewableSecret("database/creds/readonly");

RequestedSecret s2 =
        container.requestRotatingSecret("database/creds/reporting");
```

These two calls **register the secret** and return the tracked `RequestedSecret`; you do not need to call `addRequestedSecret(...)` again for those same objects.

In Spring Vault 4.1+, there are also `register(RequestedSecret, LeaseListener)` and `unregister(RequestedSecret)` APIs via `SecretsRegistry`. Registering a duplicate `RequestedSecret` is treated by the container as one registration, though you should not rely on that to attach conflicting modes for the same path.

## 6. Handling Events to Update Credentials

Common events:

| Event | When Emitted? | What Should the Application Do? |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Container receives secret initially | Accept and apply initial credential |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeds | Update TTL/metric state; do not assume credential changed |
| `SecretLeaseExpiredEvent` | Container determines lease expired | Mark old credential untrustworthy |
| `SecretLeaseRotatedEvent` | New secret acquired in `ROTATE` mode | Swap credential and refresh dependent resources |
| `SecretNotFoundEvent` | Secret not found at path | Alert on invalid path/role or deleted secret |
| `SecretLeaseErrorEvent` | Vault or I/O error fetching/renewing/revoking secret | Record error and act per operational policy |
| `BeforeSecretLeaseRevocationEvent` / `AfterSecretLeaseRevocationEvent` | Before/after revoke | Track cleanup, coordinate connection closing if needed |

**Caution:** `SecretLeaseRotatedEvent` **extends** `SecretLeaseCreatedEvent`. If code checks `instanceof SecretLeaseCreatedEvent` first, rotation events will match that branch too and risk being double-counted or treated as initial issuance.

### Java Example Receiving Credentials and Renew/Rotate Events

This snippet uses Java 11+ and Spring Vault APIs under `org.springframework.vault.core.lease`. The callback receives the secret map—**never write the map contents to logs**:

```java
import java.util.Map;
import java.util.function.Consumer;

import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.*;

public final class DatabaseSecretLifecycle {

    public static SecretLeaseContainer start(
            VaultOperations vaultOperations,
            TaskScheduler scheduler,
            Consumer<Map<String, Object>> applyCredentials) throws Exception {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vaultOperations, scheduler);

        RequestedSecret requested =
                RequestedSecret.rotating("database/creds/reporting");

        LeaseListenerAdapter listener = new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }
                if (event instanceof SecretLeaseRotatedEvent) {
                    // New credential after previous lease ended.
                    applyCredentials.accept(
                            ((SecretLeaseRotatedEvent) event).getSecrets());
                } else if (event instanceof SecretLeaseCreatedEvent) {
                    // Initial credential; RotatedEvent already handled above.
                    applyCredentials.accept(
                            ((SecretLeaseCreatedEvent) event).getSecrets());
                } else if (event instanceof SecretLeaseExpiredEvent) {
                    // Mark old credential invalid, trigger alert.
                } else if (event instanceof AfterSecretLeaseRenewedEvent) {
                    // Update metrics; credential remains the current set.
                }
            }

            @Override
            public void onLeaseError(SecretLeaseEvent event, Exception error) {
                if (requested.equals(event.getSource())) {
                    // Alert by error type; avoid logging tokens/passwords or response bodies.
                }
            }
        };

        // Register listeners BEFORE starting the container.
        container.addLeaseListener(listener);
        container.addErrorListener(listener);
        container.addRequestedSecret(requested);
        container.afterPropertiesSet();
        container.start();
        return container;
    }
}
```

`applyCredentials` is a callback **implemented by the application**, for example creating a new connection pool and routing traffic to it. The snippet demonstrates lease management and **does not guarantee automatic updates to every existing DataSource or connection**. In Spring Boot applications, you can use `ManagedSecret.rotating(...)` in newer Spring Vault versions to register and apply secrets more cleanly; check API availability for your version.

## 7. Renewal Does Not Equal Rotation

Consider credential `A` with a Vault-generated username/password:

### Renewal

```text
09:00  Vault issues credential A, lease L1, 1-hour TTL
09:50  Spring Vault requests renewal of L1
09:50  Vault renews L1 successfully
       Application keeps using credential A
```

Renewal does not produce a new username/password; its purpose is to **extend the lease validity while Vault permits**.

### Rotation

```text
09:00  Vault issues credential A, lease L1
...    Renews L1 while permitted
11:00  L1 reaches its lifetime limit
11:00+ Container receives credential B, lease L2
       Application updates wherever the credential is held
```

For database credentials, Vault may have already deleted/revoked the old user upon lease expiration. Existing connections behave according to database and connection pool settings; never assume all old connections vanish instantly or that all new connections automatically adopt credential B.

With `ROTATE`, the **new** request requires `read` permission on the credential issuance path and a still-valid Vault token. If the new request fails after the old lease expires, the application must handle the window without valid credentials.

## 8. Database Pool Integration: Where Rotation Actually Matters

For a Java application using HikariCP/JDBC:

1. Container fetches credential A and emits `SecretLeaseCreatedEvent`.
2. DataSource configuration initializes pool A with credential A.
3. When `SecretLeaseRotatedEvent` arrives with credential B, the application prepares pool B and **verifies B connects successfully**.
4. Shifts traffic to pool B in a controlled way.
5. Drains/closes pool A, monitors authentication errors, and cleans up the lease.

Merely calling `dataSource.setUsername(...)`/`setPassword(...)` on an existing pooled object does not necessarily change credentials on already open connections. Successful rotation in Vault **does not guarantee the service is using the new credential**.

```mermaid
sequenceDiagram
    participant Vault as HashiCorp Vault
    participant Container as SecretLeaseContainer
    participant App as Java Application
    participant DB as Database
    Container->>Vault: GET database/creds/reporting
    Vault-->>Container: Credential A, lease L1
    Container-->>App: SecretLeaseCreatedEvent(A)
    App->>DB: Create pool with A
    loop While L1 is renewable
        Container->>Vault: Renew L1
        Vault-->>Container: New TTL
        Container-->>App: AfterSecretLeaseRenewedEvent
    end
    Note over Vault,Container: L1 reaches limit and expires
    Container->>Vault: GET database/creds/reporting
    Vault-->>Container: Credential B, lease L2
    Container-->>App: SecretLeaseRotatedEvent(B)
    App->>DB: Create and verify new pool with B
    App->>App: Switch to pool B, drain pool A
```

To minimize disruption, evaluate **pool cutover timing, connection establishment time, timeouts, grace periods**, revocation policies, and the ability to issue new credentials before old ones lose validity. `ROTATE` mode automatically requests a new secret after expiry, **but does not create a safe overlap window by itself**; if true zero-downtime is required, design a consumer/rotation strategy tailored to the database.

## 9. TTL Tuning: `expiryThreshold` and `minRenewal`

`SecretLeaseContainer` must decide **when** to renew. It uses `TaskScheduler` and the remaining lease duration.

| Parameter | Role | Default per Spring Vault 4.1 Reference |
| --- | --- | --- |
| `expiryThreshold` | Renewal lead time before lease expiration | About **1 minute** |
| `minRenewal` | Prevents rapid-fire renewals when TTL is very short | About **10 seconds** |
| `LeaseStrategy` | Handles leases on renewal errors | Depends on configured strategy |
| `TaskScheduler` | Schedules background tasks | Uses application clock/scheduler |

Example configuring parameters on a manually constructed container:

```java
import java.time.Duration;

container.setExpiryThreshold(Duration.ofSeconds(30));
container.setMinRenewal(Duration.ofSeconds(10));
```

These values are **illustrative only**; base them on real TTLs, network latency, Vault stability, scheduler load, and DataSource creation time. If a role only grants a 20-second TTL, setting `expiryThreshold=1m` may trigger renewal/expiry determination too early; test with realistic TTLs.

**Do not infer "guaranteed renewal at exact minute 25"** from `expiryThreshold`: tasks can be delayed by a busy scheduler, clock drift, slow I/O, or unreachable Vault. Design health/readiness around actual credential state rather than projected schedule times alone.

### Spring Cloud Vault Configuration Example

If the application uses Spring Cloud Vault, there are dedicated lifecycle properties for secrets:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 1m
      session:
        lifecycle:
          enabled: true
          refresh-before-expiry: 5s
          expiry-threshold: 7s
```

`spring.cloud.vault.config.lifecycle.*` manages **secret leases**, while `spring.cloud.vault.session.lifecycle.*` manages **login tokens**. These are two independent configuration groups. When using Spring Cloud Vault auto-configuration, avoid declaring a duplicate `SecretLeaseContainer` for the same secret in application code if the framework already registered it.

## 10. Renewal Errors and `LeaseStrategy`

Renewals can fail for many reasons unrelated to normal TTL expiration:

| Error | Possible Cause | Handling Approach |
| --- | --- | --- |
| HTTP timeout on renew | Network/TLS issue, overloaded Vault | Bounded retry, alert, and check remaining TTL |
| Lease not found | Lease already revoked, expired, or wrong ID | Do not keep using credential as if valid |
| Renewal rejected | Role/lease non-renewable, reached max TTL | `ROTATE` will need to request a new secret once lease expires |
| Token lost permissions | Vault login token expired/revoked, ACL error | Recover session, verify dependent leases |
| Fetching new credential fails | Wrong path, DB backend failure, missing `read` | Maintain error state, alert, never claim rotation succeeded |
| Pool keeps failing after rotate | Consumer didn't update credential or pool wasn't swapped | Check pool cutover and new connections |

Spring Vault provides `LeaseStrategy` to decide whether to **retain or drop lease state after a renewal error**. Different strategies (`DropOnError`, `RetainOnError`, `RetainOnIoError` in applicable versions) change how the container reacts to errors. Choose a strategy based on availability goals and safety rules: **retaining a lease in local state does not mean the credential is still valid in Vault**.

For example, on transient network errors, retaining state and retrying can make sense if time remains on the lease. If the lease was revoked, continuing to use the old credential can trigger 403/DB authentication failures. Handle `LeaseErrorListener` and verify actual expiration rather than relying solely on exception messages.

## 11. Interaction with the Vault Token Lifecycle

Suppose `database/creds/reporting` is fetched using Vault token `T1` with a short TTL. Secret lease `L1` may have a longer TTL, yet if `T1` expires and Vault revokes leases attached to `T1`, `L1` may become invalid as well.

This has three implications:

1. Renewing `L1` and renewing `T1` are two separate jobs that must both function.
2. After re-logging in with Vault token `T2`, the application may need to re-fetch dynamic secrets and start fresh leases; do not assume `L1` remains usable.
3. `SecretLeaseContainer` provides `AuthenticationListener`/`AuthenticationErrorListener` support to coordinate with the session manager in compatible Spring Vault versions. When configuring manually, verify wiring so secrets are re-managed after re-login events.

Spring Vault documentation describes `SessionLeaseContainer` providing authentication listeners to support restarting secrets after re-login. In production designs, verify behavior for your exact library version and role/token policies.

**Do not equate database secret leases with Transit encryption:** Transit performs encrypt/decrypt operations via API and does not issue a database-style dynamic credential lease per ciphertext. For PKI certificates, you may need `CertificateContainer` or time-based re-issuance mechanisms; certificates do not inherently carry renewable leases like database credentials.

## 12. Least-Privilege ACLs and Inspection Commands

A workload that only needs dynamic credentials from one role:

```hcl
path "database/creds/reporting" {
  capabilities = ["read"]
}
```

When the container needs lease management operations, determine appropriate permissions for Vault renew/revoke APIs and environment policies. For example, modern endpoints are `sys/leases/renew` and `sys/leases/revoke`; policies may need `update` on the corresponding paths. Do not grant `sys/leases/*` or all of `database/*` merely to renew one lease.

CLI examples to **inspect** in a test environment:

```bash
# Fetch dynamic data. Command may print passwords; never run into shared logs.
vault read database/creds/reporting

# Replace <lease-id> with the actual lease_id from Vault's response.
vault lease lookup <lease-id>
vault lease renew <lease-id>
```

**Do not put the credential-issuing command above in public CI logs.** `vault lease revoke <lease-id>` revokes the corresponding credential; only run it in lab environments on leases you control, never against production service credentials.

Typically, the `RequestedSecret` path is the **secret read path**, not `sys/leases/renew`. The container itself uses the lease ID to call the renewal endpoint while Vault ACLs enforce permissions.

## 13. Lifecycle During Container Startup, Stop, and Destruction

Proper operation must account for both startup and shutdown:

- **Before `start()`:** register `RequestedSecret`, listeners, and error listeners. Ensure the login token is ready.
- **During `start()`:** the container can fetch secrets and emit events immediately. Components needing credentials in `@PostConstruct` must manage initialization order: data may not exist yet if the event has not fired.
- **While running:** track renewals and rotations via events; do not assume secrets automatically update inside already-initialized beans.
- **`stop()`:** halts renewal/rotation schedules and event publishing; **does not mean all active leases immediately expire**.
- **`destroy()`:** cleans up the container and **revokes managed leases** per lifecycle/conditions. Review shutdown policies since revocation can immediately disable database accounts.
- **`unregister(...)` (newer APIs):** removes a registration to stop renew/rotation tracking for that secret. Do not interpret unregister as an unconditional lease revocation command.

In a multi-replica deployment, each replica should generally hold its own lease/credential. Never share one dynamic credential issued to replica A across the entire cluster indefinitely if you want workload isolation and per-workload revocation control.

## 14. Behavioral Integration Test Suite

Run against a **test Vault** and an isolated test database instance with a dynamic credential role. Shorten TTL/max TTL reasonably to observe renewal/rotation; never test directly against credentials serving production.

| Test Case | Setup / Action | Expectation |
| --- | --- | --- |
| 1. RENEW init | `RequestedSecret.renewable(path)`, valid Vault token | Container fetches initial secret, emits `SecretLeaseCreatedEvent` |
| 2. ROTATE init | `RequestedSecret.rotating(path)` | Fetches initial credential and lease |
| 3. Renew succeeds | Renewable lease, below max TTL | `AfterSecretLeaseRenewedEvent`, credential not treated as changed |
| 4. RENEW expires | Wait for max TTL | Emits `SecretLeaseExpiredEvent`, does not automatically fetch new credential |
| 5. ROTATE expires | Wait for max TTL, backend healthy | `SecretLeaseRotatedEvent`, new secret and lease fetched |
| 6. Non-renewable | Vault returns non-renewable lease | No successful renewal; post-expiry behavior matches mode |
| 7. Token expires | Token revoked or hits max TTL | Dependent leases may be revoked; alert and session recovery |
| 8. Vault disconnected | Temporarily block network during renewal | Error event handled; no secret logged |
| 9. Invalid path | `database/creds/no-role` | `SecretNotFoundEvent` or appropriate lease error; no new credential |
| 10. Missing ACL | Token lacks read permission on path | Request fails; not masked by stale credential |
| 11. DB pool swaps credential | Consumer swaps pool on `SecretLeaseRotatedEvent` | New connections use new credential; old pool drained |
| 12. Fast startup event | Register listener before `start()` | First `SecretLeaseCreatedEvent` is not missed |
| 13. Shutdown | Stop/destroy per contract | Renewals stop; verify lease/revoke state per chosen lifecycle |
| 14. Duplicate registration | Re-register same `RequestedSecret` | Container tracks only one equivalent registration |

Use assertions on **event types, lease ID/TTL, timestamps, and DB connection success/failure** only. Never compare by printing plaintext passwords into test reports. Test real pool cutover behavior, since lease APIs may succeed while application connections still retain expired credentials.

## 15. Common Choices

| Need | Choice | Notes |
| --- | --- | --- |
| Short-lived job needing a stable credential until lease ends | `RequestedSecret.renewable(path)` | Job must handle final lease expiration |
| Long-running service needing periodic dynamic secret replacement | `RequestedSecret.rotating(path)` | Requires listener/consumer to apply new credentials |
| Reading a static KV v2 secret only | `VaultTemplate.opsForKeyValue(...)` | Do not assume a renewable lease exists |
| Managing secrets as Spring Cloud Vault configuration | Enable `spring.cloud.vault.config.lifecycle.*` | Understand when property sources and beans refresh |
| Using Spring Vault 4.1+ with a cleaner secret management API | `ManagedSecret.rotating(...)` | Provides callbacks to push secrets to consumers, reducing boilerplate listener code |
| Managing PKI certificates | `CertificateContainer` / re-issuance flow | X.509 validity differs from database dynamic secret leases |

## 16. Self-Check Questions

1. Does `RequestedSecret.rotating(path)` request a new secret every time `expiryThreshold` is reached? Why or why not?
2. In `RENEW` mode, when the lease hits max TTL, does the container automatically generate a new database username/password?
3. Why should `SecretLeaseRotatedEvent` be checked before `SecretLeaseCreatedEvent` in a listener?
4. If the listener receives credential B while the Hikari pool still uses A, has the system truly rotated at the application layer?
5. How can expiration of Vault token T1 affect secret lease L1?
6. How do `stop()`, `destroy()`, and `unregister(...)` differ?
7. Why should you never test renew/revoke on a production lease?

**Notes:** `RequestedSecret` describes **path + mode**, while `SecretLeaseContainer` performs fetching/renewing/rotating and emits events. **`RENEW` keeps the current credential until the lease expires; `ROTATE` also renews while possible, and then requests a new credential after the lease expires.** To keep the application running reliably, you must update the components actually using the credential, keep the Vault login token valid, and handle errors/TTLs properly.

## References

- [Spring Vault Reference — Credential Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault Javadoc — RequestedSecret](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html)
- [Spring Vault Javadoc — RequestedSecret.Mode](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.Mode.html)
- [Spring Vault Javadoc — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault Javadoc — SecretLeaseCreatedEvent](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html)
- [Spring Vault Javadoc — SecretLeaseRotatedEvent](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseRotatedEvent.html)
- [Spring Cloud Vault — Lease lifecycle management](https://docs.spring.io/spring-cloud-vault/reference/lease-renewal.html)
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
