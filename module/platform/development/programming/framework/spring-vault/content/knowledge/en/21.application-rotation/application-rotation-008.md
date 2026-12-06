# Distinguishing PropertySource Updates from Captured Values in Beans

## 1. Scenario: Vault Rotated the Secret, Yet Java Still Uses the Old Value

A Java application running with **Spring Vault** or **Spring Cloud Vault** retrieves a database account from HashiCorp Vault. Initially Vault returns:

```text
report.username = report-user-v1
report.password = <REDACTED-V1>
```

After the old lease expires and credentials rotate, `LeaseAwareVaultPropertySource` stores the new pair:

```text
report.username = report-user-v2
report.password = <REDACTED-V2>
```

When calling `Environment.getProperty("report.username")` after the update, the application may see `report-user-v2`. Yet a bean created with:

```java
public ReportService(@Value("${report.username}") String username) {
    this.username = username;
}
```

still holds **`report-user-v1`**. Likewise, a `HikariDataSource` constructed from the old username/password does not automatically change its configuration or open connections simply because Spring `Environment` now contains a new value.

That is the boundary of the lesson **"Distinguishing PropertySource Updates from Captured Values in Beans"**, in the **Application Rotation** chapter of the **SPRING_VAULT** module. This topic directly relates to `VaultTemplate`, token and lease lifecycles, Database dynamic secrets, PKI, error handling, and integration testing.

**Learning objectives:**

- Distinguish the layers **Vault secret → PropertySource → Environment → bean → actual resource**.
- Explain why `@Value`, constructor arguments, and many `@ConfigurationProperties` beans retain values **from bind/instantiation time**.
- Know the conditions for `LeaseAwareVaultPropertySource` to update itself, and distinguish it from KV v2 which has no change-push mechanism.
- Choose between **dynamic lookup via Environment**, **conditional rebind/refresh**, and **atomic resource swapping**.
- Reproduce the phenomenon yourself with a pure Spring Java program, then test rotation against a real Vault.
- Design safe expiration handling, concurrency, logging, rollback, and readiness.

**Core principle:** *Updating the configuration source does not automatically update every object that already read from that source.*

## 2. Five Data Layers with Independent State

```mermaid
flowchart LR
    A["Vault secret: version / lease"] --> B["PropertySource in Spring Environment"]
    B --> C["Environment.getProperty() / Binder"]
    C --> D["Bean @Value / @ConfigurationProperties"]
    D --> E["HTTP client / JDBC pool / SSLContext"]
    A -->|"Renew / rotation / reload"| B
    B -.->|"Does not auto-update injected fields"| D
    D -.->|"Does not auto-replace active resources"| E
```

| Layer | Example | When Vault Changes a Secret | What Action Is Needed? |
| --- | --- | --- | --- |
| **1. Vault** | New KV v2 version, new Database credential | Vault stores/issues the new value and corresponding lease | Check permissions, path, version/lease, and TTL. |
| **2. PropertySource** | `LeaseAwareVaultPropertySource`, `VaultPropertySource`, Spring Cloud Vault property source | **May** be updated if proper lifecycle/reload is configured | Renew/rotate/reload or replace property source. |
| **3. Environment** | `environment.getProperty("report.password")` | Fresh lookups **can** return the new value | Must re-lookup with exact key and precedence awareness. |
| **4. Bound bean** | `@Value` field, constructor parameter, `@ConfigurationProperties` | Typically still carries the value from the prior bind | Rebind, refresh, or redesign into a dynamic provider. |
| **5. Resource** | `HikariDataSource`, HTTP auth interceptor, `SSLContext` | May still hold the old credential/certificate | Build new resource, verify and swap, clean up old resource. |

**Do not overlook layers 4–5.** In many rotation incidents, Vault and `PropertySource` worked properly; the bug was in a datasource/client that captured credentials at startup.

### Concepts to Separate

- **Snapshot:** an object holding a value read at creation or bind time, such as a `private final String password` field.
- **Live lookup:** every use calls a provider or `Environment.getProperty` to read the current value.
- **Rebind:** the framework re-binds properties onto a bean, potentially mutating existing fields.
- **Refresh:** recreating an object in `@RefreshScope` when refresh is triggered, or reloading configuration via an explicit mechanism.
- **Resource replacement:** creating a new client/pool/context from a **consistent** secret set, shifting traffic, and closing the old one. This is a larger operational step than mutating one field.

## 3. How Does Spring Vault Update PropertySources?

Spring Vault has `VaultPropertySource` and `LeaseAwareVaultPropertySource`. The latter pairs with `SecretLeaseContainer` to request leased secrets, renew or rotate them, and update data inside the property source via events.

According to Spring Vault Javadoc, `LeaseAwareVaultPropertySource` holds **mutable data**, updated by a **background thread**; when a lease expires or is revoked, properties may be **removed from the source**. Calling `getProperty(String)` / `getPropertyNames()` reflects the currently managed source data.

Example with plain Spring Vault:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "database/creds/report-read",
    propertyNamePrefix = "report.",
    renewal = VaultPropertySource.Renewal.ROTATE
)
public class ReportVaultPropertyConfig {
}
```

Purpose: read dynamic username/password from `database/creds/report-read` and expose keys prefixed with `report.` into `Environment`. `Renewal.ROTATE` specifies lifecycle/rotation management. For the annotation to work, `VaultTemplate`, `SecretLeaseContainer`, and supporting infrastructure beans must be properly registered per your version, usually via `AbstractVaultConfiguration`; with Spring Boot, Spring Cloud Vault auto-configuration may be used.

**Note:** `@VaultPropertySource` does **not enable renewal by default**. Do not merely add the annotation and assume all credentials will rotate while the app runs.

### Renewal and Rotation Do Not Mean the Same Thing

| `SecretLeaseContainer` Action | Secret Value | PropertySource Layer | Required App Action |
| --- | --- | --- | --- |
| **Renew** a renewable lease | Credential **typically stays the same**; TTL is extended | May not change username/password | Update deadline and monitor lease. |
| **Rotate** / fetch new secret | Username/password/key **may differ** | Replaces related properties with new data | Shift client/pool to new generation and verify. |
| Lease expired/revoked | Old value is no longer guaranteed | May be removed from the source | Stop using old credentials; fail closed if needed. |
| Read/renew error | New credentials may not exist | Source may keep or drop values depending on strategy | Observe errors, deadlines, retries, and readiness. |

`SecretLeaseContainer` emits events such as `SecretLeaseCreatedEvent`, `AfterSecretLeaseRenewedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseExpiredEvent`, and `SecretLeaseErrorEvent`. **Vault does not push expiration events directly to Java**; events reflect the container actively polling/tracking leases and can arrive late.

### KV v2 Differs from Leased Credentials

Running `vault kv put` to write a new version **does not push notifications** to `Environment` across all running applications. With KV v2, never assume `PropertySource` sees changes immediately. You need a **controlled reload/refresh/poll mechanism**, source-specific TTL lifecycles, or explicit re-reads via `VaultOperations` as needed.

For instance, when using `@VaultPropertySource("secret/apps/demo")`, verify how the KV v2 mount is recognized and **do not insert `data/`** into the annotation's logical path. When using `VaultOperations.opsForKeyValue("secret", KV_2)`, logical paths such as `apps/demo` likewise omit `data/`.

## 4. Why Does `@Value` Keep the Old Value?

Spring resolves `@Value("${report.password}")` placeholders when creating the bean or injecting fields/constructors. The value is used to build the object at that moment. If the property source changes later, Spring **does not track every `@Value` field and automatically reassign it**.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class SnapshotApiClient {

    private final String apiKey;

    public SnapshotApiClient(
            @Value("${payments.api-key}") String apiKey) {
        this.apiKey = apiKey; // Snapshot taken when the constructor runs.
    }

    public boolean isConfigured() {
        return apiKey != null && !apiKey.isBlank();
    }
}
```

If `payments.api-key` is initially token A and the PropertySource later changes to token B, `SnapshotApiClient` still holds **token A**. A `final` field makes the snapshot obvious, yet even non-final fields injected via setters/fields **do not automatically update without a rebind or bean-recreation mechanism**.

Similarly:

```java
@Bean
DataSource applicationDataSource(
        @Value("${report.username}") String username,
        @Value("${report.password}") String password) {
    return buildDataSource(username, password);
}
```

Even when `Environment` has the new username/password, the initially created `DataSource` still uses the credentials from pool creation unless reconfiguration/replacement logic exists. The snippet above is *design pseudocode*; `buildDataSource` represents the actual pool builder.

## 5. Runnable Example: PropertySource Changes, Snapshot Does Not

The example below **needs no Vault server**, using only `spring-context` (Spring Framework 6+, Java 17+) to simulate a changing `PropertySource`. It uses dummy strings `dummy-v1` and `dummy-v2`, not real secrets.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.core.env.MapPropertySource;

public final class PropertySourceSnapshotDemo {

    static final class CapturedBean {
        private final String key;

        CapturedBean(@Value("${demo.api-key}") String key) {
            this.key = key;
        }

        String value() {
            return key;
        }
    }

    static final class LiveLookupBean {
        private final Environment environment;

        LiveLookupBean(Environment environment) {
            this.environment = environment;
        }

        String value() {
            return environment.getRequiredProperty("demo.api-key");
        }
    }

    public static void main(String[] args) {
        Map<String, Object> mutable = new ConcurrentHashMap<>();
        mutable.put("demo.api-key", "dummy-v1");

        try (AnnotationConfigApplicationContext ctx =
                     new AnnotationConfigApplicationContext()) {

            // Simulate a PropertySource that can be updated at runtime.
            ctx.getEnvironment().getPropertySources().addFirst(
                new MapPropertySource("simulated-vault", mutable));

            ctx.register(CapturedBean.class, LiveLookupBean.class);
            ctx.refresh();

            CapturedBean captured = ctx.getBean(CapturedBean.class);
            LiveLookupBean live = ctx.getBean(LiveLookupBean.class);

            if (!"dummy-v1".equals(captured.value())
                    || !"dummy-v1".equals(live.value())) {
                throw new AssertionError("Unexpected initial values");
            }

            mutable.put("demo.api-key", "dummy-v2");

            // Snapshot is unchanged, while lookup at call time sees the new value.
            if (!"dummy-v1".equals(captured.value())
                    || !"dummy-v2".equals(live.value())) {
                throw new AssertionError("PropertySource behavior changed");
            }
        }
    }
}
```

**Conclusions proven by the example:**

- `MapPropertySource` references a mutable map; mutating the map makes subsequent lookups see the new value.
- `CapturedBean` received `dummy-v1` via injection once; `@Value` does not self-update.
- `LiveLookupBean` holds a **reference to `Environment`**, calling `getRequiredProperty()` at use time, so it sees `dummy-v2`.
- There are no rebind events, `@RefreshScope`, or Vault in this example; the difference between **lookup vs. snapshot** alone produces this result.

**Limitation:** this result **holds only when the source actually updates** and key `demo.api-key` is not shadowed by another `PropertySource` with **higher precedence**. In practice, `Environment` may prioritize system properties, command-line arguments, or other sources depending on ordering and configuration.

## 6. When to Use Dynamic Environment Lookups?

Depending on the case, you can avoid snapshots by holding `Environment` and looking up values on demand:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class DynamicEndpointProvider {

    private final Environment environment;

    public DynamicEndpointProvider(Environment environment) {
        this.environment = environment;
    }

    public String endpointForNewRequest() {
        String endpoint = environment.getProperty("payments.endpoint");
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalStateException(
                "payments.endpoint is unavailable");
        }
        return endpoint;
    }
}
```

**Suitable for:** simple configuration, values with minimal stateful coupling, where each new request can read a single field from an updated source.

**Not suitable if:**

- Credentials consist of **username and password that must change together**; two `getProperty` calls can straddle a rotation and mix new username/old password.
- A client cached the token in an interceptor, connection pool, or SSL context at initialization; reading a new string from `Environment` does not replace that resource.
- The property source just expired its lease and removed keys; fresh lookups may return `null` or fall back to a **fallback value** from a lower-priority source. Control fallback behavior carefully since it could yield invalid credentials.

For multi-field secret sets, **dynamically reading individual fields does not guarantee atomicity**. A safer design reads an entire generation, validates fields together, and publishes them as an immutable snapshot.

## 7. `@ConfigurationProperties`: One-Time Binding and Conditional Rebinding

In Spring Boot, `@ConfigurationProperties` works well for structured configuration. However, **startup binding does not turn the bean into a live view** of the `PropertySource`.

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "payments")
public class PaymentSettings {

    private String endpoint;
    private String apiKey;

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
```

In an application **without Spring Cloud Context refresh support installed/enabled**, changing a source does not make `PaymentSettings` rebind automatically. With **Spring Cloud Context**, `EnvironmentChangeEvent` can trigger **`ConfigurationPropertiesRebinder`** to rebind eligible `@ConfigurationProperties` beans.

```java
import java.util.Set;

import org.springframework.cloud.context.environment.EnvironmentChangeEvent;
import org.springframework.context.ApplicationContext;

public final class ConfigurationReloadSignal {
    private final ApplicationContext context;

    public ConfigurationReloadSignal(ApplicationContext context) {
        this.context = context;
    }

    public void changed() {
        // Publish only after the PropertySource has genuinely updated.
        context.publishEvent(new EnvironmentChangeEvent(
            context,
            Set.of("payments.endpoint", "payments.api-key")));
    }
}
```

**Preconditions for this snippet:** the application has the **Spring Cloud Context** dependency and the change-detection path (Vault lease event/reload hook) has **verified the source truly holds the new values**. `EnvironmentChangeEvent` itself **does not call Vault to re-read**, does not discover new KV v2 versions, and does not update other objects holding copies of those fields. Never publish the event merely on rumors that a secret changed before `Environment` data is updated.

**Concurrency caution:** rebinding a mutable bean does not guarantee every thread observes a consistent pair of fields mid-rebind. One request may see the new `endpoint` with the old `apiKey`, or another bean may still retain copies from earlier startup. For credentials, prefer **immutable snapshots + atomic swaps** or rebuilding a self-contained resource.

## 8. `@RefreshScope`: Triggered Bean Recreation, Not Automatic Everywhere

Spring Cloud Context provides `@RefreshScope`. A bean in this scope is typically accessed through a proxy; on refresh, **the cached target instance is evicted**, and the next call constructs a new bean resolving fresh values from `Environment`.

Example for a simple client, illustrating object recreation only:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentClientConfig {

    @Bean("paymentClient")
    @RefreshScope
    public PaymentClient paymentClient(
            @Value("${payments.api-key}") String apiKey) {
        return new PaymentClient(apiKey);
    }

    public static final class PaymentClient {
        private final String apiKey;

        public PaymentClient(String apiKey) {
            this.apiKey = apiKey;
        }

        public boolean isConfigured() {
            return !apiKey.isBlank();
        }
    }
}
```

To request refreshing an already-created bean (once `Environment` is known to hold new values):

```java
import org.springframework.cloud.context.scope.refresh.RefreshScope;

public class ClientRefreshCoordinator {

    private final RefreshScope refreshScope;

    public ClientRefreshCoordinator(RefreshScope refreshScope) {
        this.refreshScope = refreshScope;
    }

    public void refreshClientAfterSourceUpdate() {
        refreshScope.refresh("paymentClient");
    }
}
```

**Accurate lifecycle notes:**

- Merely placing `@RefreshScope` on a bean is not enough; you need a **trigger** such as `RefreshScope.refresh("paymentClient")`, `refreshAll()`, or a protected `ContextRefresher.refresh()` / Actuator `/refresh` workflow.
- Refreshing beans does not necessarily happen alongside `EnvironmentChangeEvent`. Publishing rebind events and refreshing refresh-scoped beans are **two distinct operations**.
- If the property source **does not hold the new value yet**, refreshing simply recreates the bean from the old source.
- Refresh does not atomically swap every resource in the system. Never blindly apply `@RefreshScope` to `HikariDataSource`: per Spring Cloud Commons documentation, `HikariDataSource` is among the beans **non-refreshable** by default.
- With Java records or constructor-bound `@ConfigurationProperties`, verify refresh limitations for your Spring Cloud version; do not assume every immutable type supports rebinding.

**Governance note:** never expose `/actuator/refresh` or `/actuator/env` publicly to all users. These endpoints can alter live runtime configuration and must be authorized, audited, and protected by policy.

## 9. The Right Approach for Multi-Field Credentials: Immutable Generation + Resource Swap

A production implementation typically has three independent parts:

1. **Update source:** receives new credentials from `SecretLeaseContainer` lease events or a controlled Vault reload process.
2. **Rotation handler:** validates complete username/password and lifetime, creates the resource (e.g., a HikariCP pool), tests connectivity, and publishes only if valid.
3. **Active access point:** references **one complete resource generation**; new requests use the new generation, while old resources drain/close by deadline.

```mermaid
sequenceDiagram
    participant Vault as Vault Database Engine
    participant Lease as SecretLeaseContainer
    participant Manager as Rotation manager
    participant Pool as DataSource holder
    participant App as Java requests
    Vault-->>Lease: New username + password + lease
    Lease->>Manager: SecretLeaseRotatedEvent
    Manager->>Manager: Validate complete credential set
    Manager->>Manager: Create new pool and test connection
    Manager->>Pool: Atomically swap generation N -> N+1
    Pool-->>App: New requests use generation N+1
    Manager->>Manager: Drain and close generation N
```

Example logic publishing **a pair of values from the same generation** rather than two independent fields:

```java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

public final class CredentialSnapshotHolder {

    public record Credentials(
            long generation,
            String username,
            String password,
            Instant safeUntil) {

        public Credentials {
            if (generation <= 0
                    || username == null || username.isBlank()
                    || password == null || password.isBlank()
                    || safeUntil == null) {
                throw new IllegalArgumentException(
                    "Incomplete credential generation");
            }
        }
    }

    private final AtomicReference<Credentials> current =
            new AtomicReference<>();

    public void publish(Credentials candidate) {
        current.updateAndGet(old ->
            old == null || candidate.generation() > old.generation()
                ? candidate : old);
    }

    public Credentials forNewConnection() {
        Credentials snapshot = current.get();
        if (snapshot == null
                || !Instant.now().isBefore(snapshot.safeUntil())) {
            throw new IllegalStateException(
                "No currently usable database credentials");
        }
        return snapshot;
    }
}
```

**This illustrates a snapshot, not a HikariCP pool manager.** In production, assign generation numbers when **starting** the rotation flow and prevent delayed callbacks from overwriting newer versions. Compute `safeUntil` conservatively from Vault TTL/lease, current time, and a safety margin; when measuring durations inside a single JVM, prefer a monotonic clock for decisions. Never log `Credentials` or include them in responses.

In a real resource manager, **replace the entire pool** after probing. Do not merely mutate the password on a running pool while old connections are still borrowed. When the new pool fails to build, hold DEGRADED state **only while the old pool remains within its safe deadline**; once overdue, fail closed and report unready.

### Events Do Not Mean Resources Have Switched

`SecretLeaseRotatedEvent` is proof that Spring Vault **received a new secret**, not proof that downstream accepted that secret. Treat resource creation, probing, atomic swapping, and draining the old pool as separate steps. An `onLeaseEvent` callback should not block the scheduler with long connection probes or tight retries; offload heavy work to a bounded executor ordered by generation.

## 10. Spring Cloud Vault: Configuring Lifecycle Properly

When using Spring Cloud Vault Config, properties managing **secret leases** look like:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      config:
        lifecycle:
          enabled: true
          min-renewal: 10s
          expiry-threshold: 30s
```

Properties under `spring.cloud.vault.config.lifecycle` manage **renewal/rotation of leased secrets**. They are **distinct** from `spring.cloud.vault.session.lifecycle`, which governs the **Vault login token** lifecycle. Even when the token renews, if the dynamic database credential lease expires, the application still loses the ability to open DB connections.

**The configuration above does not promise `@Value` auto-updates.** It only enables the source to manage secrets; the application must still pick a bean/resource update strategy.

For KV v2, Spring Cloud Vault typically loads config via **ConfigData** (`spring.config.import=vault://`) or the version's bootstrap mechanism. Illustrative example:

```yaml
spring:
  application:
    name: payments
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      kv:
        enabled: true
        backend: secret
```

Running `vault kv put -mount=secret payments apiKey=...` does not mean every application using `vault://` immediately picks up the new version. Verify the ConfigData/Environment reload workflow, refresh triggers, and bean states. When accessing KV v2 via `VaultOperations`, pass the logical path without `data/`.

## 11. Decision Matrix by Secret Type

| Need | Recommended Read / Application Pattern | Limits to Manage |
| --- | --- | --- |
| Infrequently changing config value (feature flag, endpoint) | `Environment.getProperty` on demand or controlled refresh | Requires source to actually be updated; precedence can shadow data. |
| Bean reading a secret in constructor to call an API | `@RefreshScope` with trigger, or recreate client via factory | Must recreate the real client; probe before serving. |
| Dynamic database username/password pair | Lease events + immutable credential generation + pool swap | Never split username/password; manage deadlines, connection draining, and rollback. |
| PKI certificate/private key | Rotation event/reload + new `SSLContext` | Old TLS contexts/connections do not auto-update; validate cert validity. |
| Versioned KV v2 secret | Controlled reload/poll/refresh or explicit Vault read | No push event on `kv put`; manage versions and 403/404 errors. |
| Transit encryption | Call `VaultTemplate`/Transit API, manage token and key rotation via engine API | No per-encryption username/password lease. |
| Multi-instance cluster | Each instance updates via its own trigger/leases, with monitoring | Refreshing one instance does not refresh all replicas. |

**When should you restart the service?** With complex stateful dependencies, poorly designed hot-swapping, or rare rotation cycles, a **controlled rolling restart** after updating the source can be safer than patching multiple beans live. Ensure old secrets remain valid during the overlap window and each replica boots with the right version.

## 12. Permissions, Consistency, and Failure Scenarios

### 12.1. Secret Rotation Is Governed by Two Permission Systems

To read KV v2, example policy:

```hcl
path "secret/data/payments" {
  capabilities = ["read"]
}
```

For dynamic database credentials, the role/auth path and lease/renew APIs are governed by **Vault ACLs and engine policies**. A bean failing to see new values can stem from lease expiry, lost token permissions, failed renewal, precedence, or missing rebind. Do not lump all of these together as "PropertySource doesn't work."

### 12.2. Diagnostic Table

| Symptom | Root Cause Check | Remediation |
| --- | --- | --- |
| Vault issued new credential, `Environment` changed, `@Value` stays old | Bean holds a snapshot | Switch to dynamic provider/refresh or replace resource. |
| `Environment.getProperty` stays old | PropertySource not updated, wrong key, or shadowed by higher-priority source | Check lifecycle/reload, path, property names, and precedence. |
| `@ConfigurationProperties` stays old despite source change | Missing `EnvironmentChangeEvent`/rebind, or incompatible dependency | Trigger rebind properly; re-test without real secrets. |
| `@RefreshScope` still uses old bean | Missing refresh trigger, wrong bean name/scope | Verify scope, `refresh` call, and source data at refresh time. |
| Logs show rotated yet JDBC keeps failing | Old pool not replaced / old connections not drained | Create new pool, test connection, atomic swap, then close old pool. |
| Two reads yield username/password from different generations | Separate reads mid-rotation | Use full-set immutable snapshot + generation ID. |
| PropertySource drops keys on lease expiry, app still connects | Bean/pool still retains credential snapshot | Block usage past safe deadline; report appropriate error status. |
| KV v2 secret changed, no instances see it | No reload trigger; app loads only at startup | Design controlled refresh or rolling restart. |
| `403 permission denied` on Vault read/renew | Token lacks Vault policy or expired | Inspect auth/token lifecycle and policies for path/lease. |
| `404` / secret absent | Wrong mount/path/version, path deleted | Separate missing secret from auth errors; avoid ambiguous fallbacks. |
| Vault `5xx` / timeout | Network/Vault outage, delayed renew/rotation | Bounded retries, deadlines, readiness, and alerting. |

**A dangerous bug:** the property source removes old keys on expiration, while a lower-priority source still defines `report.password` for another environment. `Environment.getProperty` can fall through to that fallback. For critical secrets, verify **which source supplied the value** alongside policies, and never allow production environments to silently pick up default credentials.

## 13. Test Plan Proving the Difference

Two verification layers are needed: unit tests **without Vault** to prove snapshot behavior, and integration tests **with Vault + downstream** to prove rotation works end-to-end in the real application.

| Case | Action | Expected Outcome |
| --- | --- | --- |
| A — Snapshot | Run `PropertySourceSnapshotDemo`, change `dummy-v1` → `dummy-v2` | `CapturedBean` stays v1; `LiveLookupBean` sees v2. |
| B — Precedence | Add a higher-priority PropertySource containing the same key | `Environment` returns the higher-priority source's value even after Vault updates. |
| C — `@ConfigurationProperties` | Update source and inspect bean before/after `EnvironmentChangeEvent` | Bean sees the new value only once rebind is properly triggered. |
| D — RefreshScope | Update source, read bean before/after `refresh("paymentClient")` | Bean proxy yields a new target after refresh, reading from updated source. |
| E — Dynamic credentials | Vault Database issues credential v1 then v2 | Events record rotation, PropertySource gets v2, new pool logs into DB. |
| F — Split reads | Change username/password under concurrent readers | Snapshot design keeps pairs consistent; never mixes generations. |
| G — Rotation failure | Pool v2 fails to connect | Broken pool is never published; v1 kept until deadline, then UNAVAILABLE. |
| H — Out-of-order events | Worker handling v1 finishes after v2 | Generation v2 is never overwritten by stale events. |
| I — Lease expired | Let secret expire / revoke externally | Source drops/updates state; bean snapshot may lag, app blocks past deadline. |
| J — KV v2 put | Write new KV version while app is running | Do not expect auto-push; after controlled reload/refresh app sees new version. |
| K — Token expired | Revoke Vault login token or remove policy | Distinguishes 403 error rather than misreporting stale bean credentials. |
| L — Multi-instance | Run two replicas, refresh one | Other replica is not necessarily updated; requires dedicated rollout/trigger. |
| M — PKI | Replace certificate/key in source | Active SSLContext is unchanged; requires reload and TLS handshake test. |
| N — Logging | Exercise error/retry/refresh scenarios | Never prints secrets, tokens, lease IDs, or event payloads into logs/traces. |

**Unit tests:** build a `MapPropertySource` with a fake map and assertions as in section 5; avoid tests that merely mirror implementation without verifying behavior. Concurrency tests must force concurrent username/password changes and prove snapshots/resources never mix generations.

**Integration tests:** use Vault dev/Testcontainers, a test Database, short TTLs, and least-privilege read policies. Verify events, `Environment` values, bound beans, active pools, and real database login success **layer by layer**. Checking only that the `PropertySource` updated without opening a new connection does not prove application rotation succeeded.

### Metrics to Observe

- Timestamps for lease received/renew/rotate/expired and **application lag to apply** new credentials.
- Current local version/generation (never use secrets or lease IDs as metric labels).
- Refresh/rebind status, failed pool-creation counts, and old-resource drain duration.
- Requests still using credentials past the **safe deadline** (target: 0).
- Vault HTTP `403`, `404`, `429`, `5xx` codes and downstream authentication failures.

Never put passwords or keys into metrics, logs, Actuator `/env`/`/configprops`, or event objects. Even with framework masking, restrict access to management endpoints.

## 14. Misconceptions to Avoid

1. **"When Vault changes a secret, `@Value` updates automatically."** False: `@Value` is resolved at injection/creation time and does not observe the property source.
2. **"PropertySources are always mutable."** False: `LeaseAwareVaultPropertySource` is designed to update, whereas other sources may be snapshots.
3. **"A new KV v2 version automatically emits a lease rotated event."** False: writing to KV v2 does not push events to applications.
4. **"`Environment.getProperty` returning new data means the datasource is using it."** False: the datasource/client remains the resource created earlier.
5. **"Adding `@RefreshScope` alone is enough without a trigger."** False: you need an invalidation/refresh trigger and an updated source.
6. **"`EnvironmentChangeEvent` automatically fetches from Vault."** False: the event signals rebinding from the current `Environment`, not fetching new source data.
7. **"`@ConfigurationProperties` rebinding atomically updates all fields."** False: readers can observe intermediate states; credentials need snapshots.
8. **"As long as credential v1 still connects, it's safe to keep forever."** False: leases can hit deadlines/revocation; track TTLs and deadlines separately.
9. **"Receiving `SecretLeaseRotatedEvent` means the pool has rotated."** False: the event carries the new secret, while building/probing/swapping the pool is the app's job.
10. **"Refreshing one replica refreshes the whole cluster."** False: each instance must receive a trigger or undergo a proper rollout.

## 15. Self-Check Questions

1. Compare `Vault secret`, `PropertySource`, `Environment`, `@Value` beans, and JDBC pools regarding when each updates.
2. If `Environment.getProperty("report.password")` already returns v2, why does a `@Value` field still hold v1?
3. How does `LeaseAwareVaultPropertySource` change its contents on renew, rotate, and lease expiration/revocation?
4. Why can two `Environment.getProperty` calls return username v2 and password v1?
5. Do `EnvironmentChangeEvent` and `RefreshScope.refresh()` serve the same purpose? Which layer does each affect?
6. Why is placing `@RefreshScope` on `HikariDataSource` usually the wrong solution?
7. When is dynamic lookup appropriate, and when is an atomic swap of a resource generation mandatory?
8. A new KV v2 version was written via `vault kv put`: what extra mechanism is needed for running beans to pick up the value?
9. When a secret's lease expires and is removed from the property source, what can happen to bean snapshots and fallback configs?
10. Design a test proving rotation succeeded **all the way to the database connection**, not just in `PropertySource`.

**Takeaway:** Credential rotation spans multiple layers: **Vault changes secret → PropertySource receives new data → bean rebinds/recreates → resource adopts new credential → downstream accepts it**. `@Value` and constructors hold **snapshots**; `Environment` can perform live lookups if the source updated. When secrets back JDBC/HTTP/PKI resources, you need consistent generations, validation, atomic swaps, deadlines, and observability to genuinely complete rotation.

## 16. References

- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html): `VaultPropertySource`, `@VaultPropertySource`, renewal/rotation, and configuration sources.
- [Spring Vault Javadoc — LeaseAwareVaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html): mutable source data, background updates, property removal on expiry/revocation.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, events, and secret lifecycles.
- [Spring Vault Javadoc — SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): renew/rotate, scheduler, and event boundaries.
- [Spring Cloud Vault — Config Lifecycle](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html): `spring.cloud.vault.config.lifecycle` and leased secret permissions.
- [Spring Cloud Vault — Common Application Properties](https://docs.spring.io/spring-cloud-vault/reference/appendix.html): `enabled`, `min-renewal`, `expiry-threshold`, and lifecycle properties.
- [Spring Cloud Commons — EnvironmentChangeEvent and RefreshScope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html): `@ConfigurationProperties` rebinding, bean refreshing, HikariDataSource limits, and AOT.
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease TTLs and revocation impact.
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioning and KV secret operations.
