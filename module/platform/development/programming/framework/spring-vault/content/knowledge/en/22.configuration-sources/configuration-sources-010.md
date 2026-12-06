# Renewal and Rotation Modes of Configuration Sources

A Java application can bring secret values from HashiCorp Vault into Spring `Environment` as a **configuration source (`PropertySource`)**. This lets the application read keys like `reporting.username`, `reporting.password`, API keys, or sensitive configuration data without writing them directly in `application.yml`. However, if Vault issues **time-limited dynamic credentials**, configuration values become invalid when their lease expires. The configuration source therefore needs a **renewal** or **rotation (fetching new values)** policy.

Spring Vault provides three `@VaultPropertySource(renewal = ...)` modes: **`OFF`**, **`RENEW`**, and **`ROTATE`**. Spring Cloud Vault also manages the lease lifecycle of its integrated configuration sources via `spring.cloud.vault.config.lifecycle.*`. Both configurations deal with the same underlying mechanism, yet **do not share the same enum or the same default values**.

This lesson belongs to the **Configuration Sources** chapter in the **SPRING_VAULT** module. We will connect `PropertySource` concepts with `SecretLeaseContainer`, `VaultTemplate`, Vault tokens, ACLs, lease TTLs, application credential swapping, and integration testing. The running example uses the secret at `database/creds/reporting`, where Vault generates dynamic usernames/passwords for a Java service to access a database.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `VaultPropertySource` and `LeaseAwareVaultPropertySource` bring Vault data into Spring `Environment`.
2. Compare the meaning, renewal timing, and lease-expiry behavior of **`OFF`**, **`RENEW`**, and **`ROTATE`**.
3. Configure `@VaultPropertySource` per source and `spring.cloud.vault.config.lifecycle.*` in Spring Cloud Vault.
4. Explain why **a PropertySource receiving new values** does not mean beans, `@Value`, `@ConfigurationProperties`, or connection pools automatically update.
5. Distinguish leased dynamic secrets, static KV v2, secrets with TTL/`refresh_interval`, and Vault login token lifetimes.
6. Test invalid paths, lease expiry, renewal/rotation failures, configuration source precedence, credential leaks, and race conditions.

## 2. What is a PropertySource and where does Vault fit?

Spring `Environment` holds an ordered list of `PropertySource<?>` instances. When code calls `environment.getProperty("reporting.username")`, Spring searches sources in precedence order to return the first matching value. Values can come from application config files, environment variables, system properties, or Vault.

```mermaid
flowchart TD
    A["App queries reporting.username"] --> B["Spring Environment"]
    B --> C["Traverse PropertySources by priority"]
    C --> D["Vault-backed PropertySource"]
    D --> E["Current username value"]
    F["Vault: database/creds/reporting"] --> G["SecretLeaseContainer"]
    G -->|"Fetch / renew / rotate"| D
    E --> H["Bean / client consuming config"]
```

Distinguish two actions:

- **Property lookup:** Spring reads a value currently exposed by the `PropertySource`.
- **Property update:** a lease-management component receives a new secret and updates the `PropertySource`'s internal data. Consumers holding an old copy of the property may be **unaware** of this change.

A `PropertySource` is not an authentication mechanism on its own. To call Vault, Spring Vault still needs a **Vault login token** issued via AppRole, AWS IAM, Kubernetes, TLS certificate, or another auth method. Vault ACLs then determine which secret paths may be read and which leases may be renewed or revoked.

### Dynamic vs. static sources

| Vault source | Example path | Characteristics | What to keep in mind |
| --- | --- | --- | --- |
| **Dynamic Database secrets** | `database/creds/reporting` | Generates username/password and a lease | Suits renew/rotate |
| **Dynamic cloud credentials** | `aws/creds/reporting-role` | Generates access/secret keys or equivalent credentials | Can expire; consumers must refresh |
| **KV v1/generic with TTL metadata** | `secret/legacy-app` | May have `refresh_interval` without a lease ID | Spring Vault has TTL-based refresh logic per backend |
| **Static KV v2** | `secret/payment` (logical path) | Versioned; not a dynamic renewable lease by default | Reading latest version differs from watching changes |
| **PKI certificate** | `pki/issue/web-role` | Certificates have `notAfter` and separate re-issuance flows | Does not renew like a database lease by default |

Do not assume `ROTATE` can "periodically re-read every KV v2 key" if the source provides neither a lease nor refresh signals. For KV v2, design explicit change detection, reload, or config rollout strategies as needed; `@VaultPropertySource` reads the latest version **when the source is loaded** without inserting `data/` into the path.

## 3. The Three Modes of `@VaultPropertySource.Renewal`

Spring Vault defines the `org.springframework.vault.annotation.VaultPropertySource.Renewal` enum with:

```java
VaultPropertySource.Renewal.OFF
VaultPropertySource.Renewal.RENEW
VaultPropertySource.Renewal.ROTATE
```

### `OFF` — disable lease management from the annotation

This is the **default value** of `@VaultPropertySource`. The source still loads initial data, yet **does not actively renew the lease** for the secret under this annotation setting. When dynamic credentials expire in Vault, values the application already read stop working.

`OFF` suits static configuration or applications that intentionally govern secret lifecycles through another component. It **does not mean** Spring deletes beans or issues new secrets upon expiry.

### `RENEW` — keep the current lease alive

When a secret has a renewable lease, Spring Vault sends renewal requests before the lease expires. The goal is to **keep the issued credential set valid as long as permitted**, up to `max TTL` or until Vault refuses renewal. Upon reaching terminal expiry, `RENEW` **does not request a replacement credential set** under its mode semantics.

When renewal succeeds, `username`/`password` typically remain unchanged; the **new TTL** on the lease is what updates. Never tie `AfterSecretLeaseRenewedEvent` listeners to logic that strictly expects a new DataSource replacement.

### `ROTATE` — renew, then fetch a new secret upon lease expiry

`ROTATE` **also attempts renewal first**. When the lease reaches terminal expiry, Spring Vault attempts to **fetch a new secret** from the same path, acquire a new lease, and update the property source contents. For dynamic credentials, the new payload may carry completely different username/password values and lease IDs.

If the backend, token, ACLs, or network prevent fetching a new secret, rotation can fail. There is no guarantee that new credentials appear at the exact instant the old lease expires, nor that all dependent resources inside the application have switched to the new credentials.

| Criterion | `OFF` | `RENEW` | `ROTATE` |
| --- | --- | --- | --- |
| Default for `@VaultPropertySource` | **Yes** | No | No |
| Reads initial secret | Yes | Yes | Yes |
| Automatically renews lease | No | Yes if eligible | Yes if eligible |
| Retains old credentials on successful renewal | No renewal from source | Yes | Yes |
| At terminal lease expiry | No renewal lifecycle | Stops at expiry; does not fetch new set | Attempts to fetch new secret/lease |
| Can swap username/password at runtime | Not from this mechanism | Not from renewal itself | **Yes**, if new fetch succeeds |
| Best fit | Static config or separate refresh mechanism | Jobs/secrets needing a stable credential while allowed | Long-lived workloads needing rotating credentials |

**Key point:** `ROTATE` does not mean "fetch a new password every few seconds." Scheduling depends on TTL, renewability, max lease duration, the scheduler, and Vault latency.

## 4. Illustrative Timeline with Database Credentials

Suppose Vault creates credential `A` at 09:00 with a 30-minute TTL, renewable up to a final non-renewable cutoff around 11:00.

| Time | `OFF` | `RENEW` | `ROTATE` |
| --- | --- | --- | --- |
| 09:00 | PropertySource reads A | PropertySource reads A | PropertySource reads A |
| 09:25 | No renewal | May renew lease A | May renew lease A |
| 10:15 | A may already be expired | Keeps using A after renewals | Keeps using A after renewals |
| Near 11:00 | No lease handling | Attempts renewals up to limit | Attempts renewals up to limit |
| Lease A expires | Source does not guarantee A is still valid | Does not fetch B | Attempts to fetch credential B and new lease |
| After expiry | App must handle per design | Must not assume A remains valid | Source may hold B if rotation succeeded |

```mermaid
flowchart TD
    A["PropertySource requests secret"] --> B["SecretLeaseContainer fetches secret A"]
    B --> C{"Renewal mode?"}
    C -- "OFF" --> D["No renewal scheduled by annotation"]
    C -- "RENEW" --> E["Renew A when eligible"]
    C -- "ROTATE" --> F["Renew A when eligible"]
    E --> G["Terminal expiry"]
    F --> H["Terminal expiry"]
    G --> I["Does not request new secret under RENEW"]
    H --> J["Vault issues secret B and new lease"]
    J --> K["PropertySource receives data B"]
    K --> L["App must update resources actually using B"]
```

Exact renewal/rotation timestamps are **not fixed**. Different engines and roles have different max durations; scheduling is also influenced by `expiryThreshold`, `minRenewal`, internal clocks, and network failures. The timeline only illustrates semantics.

## 5. Configuring `@VaultPropertySource` Per Source

For plain Spring Vault, import `@VaultPropertySource` from `org.springframework.vault.annotation`. Example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration(proxyBeanMethods = false)
@VaultPropertySource(
        value = "database/creds/reporting",
        propertyNamePrefix = "reporting.",
        renewal = VaultPropertySource.Renewal.ROTATE,
        ignoreSecretNotFound = false)
public class ReportingVaultProperties {
}
```

When Vault returns the map:

```json
{
  "lease_id": "database/creds/reporting/<lease-id>",
  "renewable": true,
  "lease_duration": 1800,
  "data": {
    "username": "v-reporting-a",
    "password": "<protected-password>"
  }
}
```

the property source contributes **`reporting.username`** and **`reporting.password`**. The `reporting.` prefix prevents collisions with generic `username` keys from other sources. The payload above is abbreviated compared to a full Vault response.

To renew only without fetching replacement credentials after terminal expiry:

```java
@Configuration(proxyBeanMethods = false)
@VaultPropertySource(
        value = "database/creds/reporting",
        propertyNamePrefix = "reporting.",
        renewal = VaultPropertySource.Renewal.RENEW)
class RenewOnlyReportingConfig {
}
```

The configurations above are **two independent variants**—do not activate both simultaneously for the same source in one application, as that can create two lease-management streams and colliding property names.

### Meaning of annotation parameters

| Parameter | Meaning | Recommendation |
| --- | --- | --- |
| `value` | One or more Vault secret paths | Match exact backend mount/path |
| `propertyNamePrefix` | Prepends prefix to keys | Separate keys across engines/workloads |
| `renewal` | `OFF`, `RENEW`, or `ROTATE` | Base on TTL and consumer update capability |
| `ignoreSecretNotFound` | Allows ignoring missing sources; defaults to `true` | Set `false` for required secrets |
| `vaultTemplateRef` | Bean name of `VaultTemplate` used to reach Vault; defaults to `vaultTemplate` | Point to the right client, namespace, and TLS settings |

If a `@Configuration` class uses `@VaultPropertySource` while beans need credentials immediately at startup, design proper initialization ordering. Never place pool-swapping logic inside the constructor of a bean in a way that creates a circular dependency on the Vault connection itself.

### KV v2 paths

For KV v2, logical paths like `secret/payment` are handled by Spring Vault via mount detection; **do not manually insert `data/`** into `@VaultPropertySource(value = ...)`. The HTTP path `/v1/secret/data/payment` is a lower-level API detail; the annotation takes a logical path. Vault permissions must still match the final API endpoint—do not infer ACLs from property names.

## 6. Underlying Implementation: `LeaseAwareVaultPropertySource`

When lifecycle management is enabled, Spring Vault uses `org.springframework.vault.core.env.LeaseAwareVaultPropertySource`. It is an `EnumerablePropertySource` that fetches secrets through `SecretLeaseContainer` using a matching `RequestedSecret`.

The Spring Vault documentation explicitly notes that **this source's contents can be updated from background threads and are mutable**, and **properties are removed when the lease expires or is revoked**.

Programmatic construction example (placed during `Environment` setup before the application needs the properties):

```java
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.vault.core.env.LeaseAwareVaultPropertySource;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;

// environment and leaseContainer are provided by Spring configuration.
RequestedSecret request =
        RequestedSecret.rotating("database/creds/reporting");

LeaseAwareVaultPropertySource propertySource =
        new LeaseAwareVaultPropertySource(
                "vault-reporting", leaseContainer, request);

environment.getPropertySources().addFirst(propertySource);
```

This is a **registration illustration**, not a standalone Spring Boot class: `environment` and `leaseContainer` must be initialized, registered, and lifecycled in the right order. The `LeaseAwareVaultPropertySource` constructor **requests the secret via the container** upon creation; avoid duplicate registrations or having two containers manage the same source unnecessarily.

### Relationship with `RequestedSecret.Mode`

`@VaultPropertySource.Renewal` has **three** values, whereas `RequestedSecret.Mode` has only **`RENEW` and `ROTATE`**:

```java
RequestedSecret renew =
        RequestedSecret.renewable("database/creds/reporting");

RequestedSecret rotate =
        RequestedSecret.rotating("database/creds/reporting");
```

These two modes govern `SecretLeaseContainer` behavior. `OFF` is the decision **not to enroll the property source in renewal lifecycle management**, so there is no `RequestedSecret.Mode.OFF`. Avoid confusing the two similarly named enums.

### Lease event processing sequence

```mermaid
sequenceDiagram
    autonumber
    participant Vault as HashiCorp Vault
    participant Lease as SecretLeaseContainer
    participant PS as LeaseAwareVaultPropertySource
    participant Env as Spring Environment
    participant App as Application
    Lease->>Vault: GET database/creds/reporting
    Vault-->>Lease: Secret A, lease L1
    Lease-->>PS: SecretLeaseCreatedEvent(A)
    App->>Env: getProperty("reporting.username")
    Env->>PS: Lookup
    PS-->>Env: username A
    Env-->>App: username A
    Lease->>Vault: Renew L1 before expiry
    Vault-->>Lease: TTL extended
    Lease-->>PS: AfterSecretLeaseRenewedEvent
    Note over Lease,Vault: L1 reaches terminal expiry
    Lease->>Vault: GET new secret (ROTATE)
    Vault-->>Lease: Secret B, lease L2
    Lease-->>PS: SecretLeaseRotatedEvent(B)
    App->>Env: getProperty("reporting.username")
    Env->>PS: Lookup
    PS-->>Env: username B
```

`SecretLeaseRotatedEvent` extends `SecretLeaseCreatedEvent`. When writing listeners that distinguish the two, check rotated before created, or intentionally use the shared supertype if handling both initial issuance and rotation. `AfterSecretLeaseRenewedEvent` does not imply a new secret was issued.

## 7. Spring Cloud Vault ConfigData and Lease Lifecycle

In Spring Boot using **Spring Cloud Vault Config**, Vault `PropertySource` entries are normally registered early via the **ConfigData API** (`spring.config.import: "vault://"`). This mechanism can create multiple sources from KV and other enabled secret backends.

The following `application.yml` shows only source selection and lease scheduling; authentication methods and credentials for Spring Cloud Vault must be configured separately:

```yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      database:
        enabled: true
        backend: database
        role: reporting
        username-property: spring.datasource.username
        password-property: spring.datasource.password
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

Here, Spring Cloud Vault configures the database backend to fetch dynamic credentials under role `reporting` and populate `spring.datasource.username`/`spring.datasource.password`. Mount names, role names, and property names must match your real environment; this YAML omits authentication, TLS truststores, and application dependencies.

**Note on defaults:** in Spring Cloud Vault, `spring.cloud.vault.config.lifecycle.enabled` **typically defaults to `true`** to manage leases for integrated configuration sources. This **differs** from `@VaultPropertySource(renewal = OFF)` in plain Spring Vault. Never extrapolate one mechanism's defaults onto the other.

### Two independent lifecycle groups

| Config group | Controls | What breaks if disabled? |
| --- | --- | --- |
| `spring.cloud.vault.config.lifecycle.*` | Leases attached to secrets/config sources | Secret leases may not be renewed or rotated |
| `spring.cloud.vault.session.lifecycle.*` | **Vault login token** used to call the API | Token can expire without session-managed renewal/re-login |

The login token and secret leases are linked: if the Vault token that created a dynamic secret expires or is revoked, child leases can be revoked alongside it. **Enabling secret lifecycle while disabling session lifecycle** does not guarantee the secret renewal engine retains long-term permission to call Vault.

Spring Cloud Vault versions can differ in property names, default endpoints, and integrated secret backends. Always check documentation for **your running Spring Cloud Vault + Spring Boot version**, rather than copying legacy `bootstrap.yml` settings without checking the ConfigData API.

### Is ConfigData renewal/rotation identical to @VaultPropertySource?

`@VaultPropertySource` controls **a single source** via the `Renewal` enum. `spring.cloud.vault.config.lifecycle.enabled` is a **global lifecycle switch** and schedule/strategy settings for configuration sources managed by Spring Cloud Vault.

`enabled=true` does not blindly assign `Renewal.ROTATE` to every source: each backend has its own lease characteristics and policies. Verify whether the actual source has a lease, whether it supports renewal/rotation, and whether consumers actually update.

## 8. The Biggest Trap: PropertySource Changes While Beans Stay Static

Suppose `LeaseAwareVaultPropertySource` updates `reporting.username` from A to B. Applications consume properties in three common ways:

| Read pattern | When the property source changes | Limitation |
| --- | --- | --- |
| `environment.getProperty("reporting.username")` on each use | Can read the new value at call time | Two separate property reads can span two different generations |
| `@Value("${reporting.username}")` injected into a field | Field is typically assigned **at bean creation** | Does not re-inject automatically when the source updates |
| `@ConfigurationProperties` bound to startup bean | Bound fields usually keep old values | Does not rebind automatically without an explicit refresh/rebind mechanism |
| Initialized DataSource/HTTP client/TLS context | Keeps using credentials/config applied at creation | Must reconfigure the resource or swap to a fresh instance |

**This is not a Vault bug.** `PropertySource` is a configuration lookup table; Spring does not automatically orchestrate updates across every object that consumed values from it. Spring Cloud `@RefreshScope` / refresh events (when properly configured and triggered) are a separate concern and **do not automatically fire just because a lease was renewed or rotated**.

### Misleading example

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
class StaticReportingCredentials {
    @Value("${reporting.username}")
    private String username;

    @Value("${reporting.password}")
    private String password;

    // These two fields do not automatically change when PropertySource rotates.
}
```

If a `DataSource` is built from these two fields at startup, the Vault lease may rotate while the `DataSource` still uses credential A.

### Reading Environment per call still has a race condition

```java
String username = environment.getProperty("reporting.username");
// Right here, PropertySource updates from A to B.
String password = environment.getProperty("reporting.password");
// Can mix username A with password B.
```

`LeaseAwareVaultPropertySource` can update data from a background thread; **never treat two `getProperty(...)` calls as an atomic transaction**. Whenever multiple fields belong together (username/password, certificate/private key, endpoint/token), publish **an immutable snapshot** atomically as a single unit.

## 9. Publishing New Credentials Atomically and Updating Real Resources

A solid pattern for multi-threaded Java applications:

1. Spring Vault receives `SecretLeaseCreatedEvent` or `SecretLeaseRotatedEvent` for the target path.
2. The handler reads **all of `event.getSecrets()` within the same event**.
3. Validate required fields and construct an immutable snapshot.
4. Swap a single reference atomically so readers always observe **one coherent version**.
5. If secrets back a database/TLS connection, prepare and verify the new resource **before publishing**; then drain the old resource safely according to in-flight requests.

### Example using `AtomicReference`

```java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.*;

record ReportingCredential(String username, String password) {
    ReportingCredential {
        Objects.requireNonNull(username);
        Objects.requireNonNull(password);
        if (username.isBlank() || password.isBlank()) {
            throw new IllegalArgumentException("Missing database credential");
        }
    }
}

final class CredentialSnapshotStore {
    private final AtomicReference<ReportingCredential> current =
            new AtomicReference<>();

    void attach(SecretLeaseContainer container, RequestedSecret requested) {
        // Register before the container begins fetching secrets.
        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }
                // RotatedEvent extends CreatedEvent: this branch
                // intentionally handles both initial issuance and rotation.
                if (event instanceof SecretLeaseCreatedEvent created) {
                    Map<String, Object> secrets = created.getSecrets();
                    ReportingCredential next = new ReportingCredential(
                            Objects.toString(secrets.get("username"), ""),
                            Objects.toString(secrets.get("password"), ""));
                    current.set(next); // publish BOTH fields together
                }
            }
        });
    }

    ReportingCredential requireCurrent() {
        ReportingCredential value = current.get(); // single atomic read
        if (value == null) {
            throw new IllegalStateException("No valid credential available yet");
        }
        return value;
    }
}
```

`RequestedSecret requested` is the exact request managed by `SecretLeaseContainer`, such as `RequestedSecret.rotating("database/creds/reporting")`; the `container` must be started and stopped via Spring lifecycle hooks. If an application uses `@VaultPropertySource`, this example illustrates **a dedicated consumer** of lease events; avoid spawning a second independent container and lease for the same path unnecessarily.

This example shows only **how to publish fields together**. Production code also needs lease ID correlation, expiry/stale handling, health checks, error listeners, and database pool cutover logic. Never log `ReportingCredential`, because `record.toString()` can expose the password.

### When the consumer is a connection pool

Replace the entire pool following **prepare → validate → atomic swap → drain**. Swapping a pointer in `AtomicReference<HikariDataSource>` does not protect requests still using the old pool from premature closure; use borrow/return handles, reference counting, or equivalent coordination.

Never assume calling `HikariDataSource.setUsername(...)` followed by `setPassword(...)` is atomic, or that existing connections re-authenticate automatically. Once Vault revokes the old credential, requests opening new connections with A fail; monitoring and readiness must reflect that state.

## 10. Precedence Order and Unexpected Fallback Risks

Spring `Environment` searches property sources in **precedence order**. A Vault source added via `sources.addFirst(...)` has higher priority than existing sources; `addLast(...)` has the opposite effect.

Suppose:

```text
Higher priority → VaultPropertySource: reporting.password = "<secret-B>"
Lower priority  → application.yml: reporting.password = "fallback-demo"
```

While the dynamic source holds a value, lookups return `<secret-B>`. If a `LeaseAwareVaultPropertySource` removes the property upon lease expiry or revocation, lookups can **fall back to the value in the lower-priority source**. This creates serious security and correctness consequences: an old password or test placeholder in `application.yml` could accidentally be used.

Therefore:

- Never put **production fallback passwords** in application config files.
- For required secrets, fail fast or block readiness when the Vault source has no value.
- When multiple `PropertySource` entries define the same key, establish explicit priority for each source.
- Prefer prefixed property names to reduce collisions across sources.
- Never treat `ignoreSecretNotFound=true` as suitable for every secret; that default is meant for genuinely optional sources.

`@VaultPropertySource` placed on component-scanned classes has registration order that is hard to control precisely. When precedence is a strict business requirement, programmatic configuration of `ConfigurableEnvironment.getPropertySources()` is clearer.

## 11. Cases Where ROTATE Mode Does Not Directly Apply

### Static KV v2 secrets

KV v2 stores **versions**, which are not equivalent to issuing a new database lease. If someone updates `secret/payment` from version 2 to version 3, a Spring `Environment` that read version 2 at startup does not automatically receive a "lease expiry event" to load version 3.

`@VaultPropertySource(value = "secret/payment")` reads the active version when the source loads. To observe subsequent changes automatically, design an **explicit refresh/reload mechanism** (deployment-driven event, bounded polling, context restart/refresh) and update affected beans/resources.

### Transit encryption

The Transit API creates ciphertexts or decrypts via Vault keys; it does **not** issue username/password secrets with dynamic leases like `database/creds`. Rotating a Transit key version does not turn a `VaultPropertySource` into a credential source needing `ROTATE`. When rotating Transit key versions, use the Transit API and appropriate key policies.

### PKI certificates

X.509 certificates have `notBefore`/`notAfter` validity windows and require **re-issuance**. Modern Spring Vault includes `CertificateContainer` for managing certificates, since many certificates do not use database-style renewable leases. Never apply database lease `RENEW` semantics to private keys/certificates without checking engine behavior.

### Non-renewable secrets or secrets without lease IDs

If a backend has no renewable lease, `RENEW` cannot make it renewable. For generic sources carrying `refresh_interval`, the Spring Vault documentation describes TTL-based refresh even without a lease ID; behavior still depends on the backend and library version.

## 12. Vault ACLs and Token Lifecycle

Suppose a service only needs database credentials from role `reporting`. A minimal Vault ACL starts with:

```hcl
path "database/creds/reporting" {
  capabilities = ["read"]
}
```

When lease management is enabled, verify the exact endpoints Spring Vault calls and grant the matching capabilities. For modern endpoints:

```hcl
# Illustrative API paths; scope permissions per actual role/policy.
path "sys/leases/renew" {
  capabilities = ["update"]
}

path "sys/leases/revoke" {
  capabilities = ["update"]
}
```

Never widen `database/*` or `sys/leases/*` indiscriminately. For some lease operations, Vault allows the owning token to manage its own leases within token/lease context without broad sys policies; test actual policies before granting extra capabilities.

In addition, KV v2 access may need mount discovery via `sys/internal/ui/mounts/...`, and login tokens have their own lookup/renew/revoke APIs. Spring Vault handles those via `VaultTemplate`/session managers rather than the property renewal enum.

**Separate the two lifecycles:**

```mermaid
flowchart TD
    A["Workload authentication"] --> T["Vault token T (TTL, policies)"]
    T --> S["PropertySource reads dynamic secret A"]
    S --> L["Secret lease L (TTL, renew, revoke)"]
    L --> R["RENEW or ROTATE"]
    T --> U["Session renewal / re-login"]
    U --> V["Token T2 when needed"]
    R --> W["PropertySource updates"]
    W --> X["App applies credentials to resources"]
```

When parent token `T` is revoked or expires, Vault can revoke child lease `L`. Even with `ROTATE` configured properly, fetching replacement credentials will fail if the session lacks permissions or cannot re-authenticate.

## 13. Designing Monitoring and Error Handling

The failures below are commonly mistaken for "`@VaultPropertySource` is broken":

| Symptom | Possible cause | How to check / resolve |
| --- | --- | --- |
| Values load at startup then never change | `renewal` defaults to `OFF` or static secret has no lease | Identify source and mode; design refresh if KV v2 |
| Lease renewal succeeds yet username stays identical | `RENEW`/`ROTATE` is **renewing** the same credentials | Expected behavior; observe lease TTL |
| Lease expires without new credentials | Using `RENEW`, backend/ACL error, or new fetch failed | Use `ROTATE` where appropriate; inspect lease errors |
| Source has B while bean still uses A | `@Value` or `@ConfigurationProperties` bound at startup | Implement refresh/rebind or consumer snapshot/resource swap |
| Username and password come from different versions | Two separate `Environment` reads across a rotation | Publish an immutable snapshot from a single secret event |
| DB `403`/authentication failed after rotation | Pool has not rotated credentials; new connections use A | Prepare/validate/swap/drain the pool |
| Environment returns old fallback secret | Vault source removed property after expiry/revoke, exposing lower source | Audit precedence; remove sensitive fallbacks |
| `403` on initial secret read | Vault token lacks `read` on path or wrong role | Inspect ACLs, mount, auth method, and filtered error responses |
| All secrets stop renewing after a few hours | Vault login token reached TTL and failed re-login | Check `session.lifecycle` and auth credentials |
| Renewals fail with intermittent network errors | Timeout, network/TLS, Vault unavailable | Bounded retry/backoff and alerts before terminal expiry |

`SecretLeaseContainer` provides error-handling strategies such as `DropOnError`, `RetainOnError`, and `RetainOnIoError` depending on version. **Retaining a lease in internal state after an I/O error does not prove it remains valid on Vault**; monitor actual TTLs and dependent resource health.

### Recommended metrics

- `vault_secret_lease_renew_success_total` / `vault_secret_lease_renew_error_total` by engine, role, and error class.
- `vault_secret_rotation_success_total` / `vault_secret_rotation_error_total`, plus latency between event and consumer cutover.
- `secret_lease_remaining_seconds` and `vault_login_token_remaining_seconds` (two separate gauges).
- `credential_generation_active` or internal version state without exposing full secrets or lease IDs as high-cardinality labels.
- `database_pool_cutover_duration_seconds`, active borrowers on old pools, and `readiness`.

Never log usernames/passwords, tokens, private keys, full `event.getSecrets()` maps, or secret-bearing Vault responses. Log event type, normalized path/role, error code, request ID, and timestamp with appropriate access controls.

## 14. Integration Testing for PropertySource

Run these cases against a test Vault using a dynamic secret role with short enough TTL and max TTL to observe transitions, plus a real test database when validating credential rotation.

| Test case | Configuration / action | Expected outcome |
| --- | --- | --- |
| 1. `OFF` | `@VaultPropertySource` without `renewal` | Reads initial secret; no annotation-driven lease renewal |
| 2. `RENEW` | Renewable secret, short TTL | Lease renews; retains same credentials |
| 3. `ROTATE` | Renewable secret reaches max TTL | Source fetches new secret/lease when backend allows |
| 4. Non-renewable secret | `RENEW` or `ROTATE` | Do not assume renewable; expiry follows mode/backend |
| 5. Required secret missing | `ignoreSecretNotFound=false` | Source init/load fails explicitly |
| 6. Prefix | `propertyNamePrefix="reporting."` | Exposes `reporting.username`/`reporting.password` |
| 7. Precedence | Two sources share a key; toggle `addFirst/addLast` | Resolved value matches configured order |
| 8. Expiry/revoke | Revoke test lease and observe lease-managed source | Property removed/warned per lifecycle; verify fallback |
| 9. `@Value` retains snapshot | Create bean with A, then rotate source to B | Old bean does not automatically pick up B |
| 10. Thread safety | Rotation occurs between two lookups | Exposes mixed-value risk; snapshots prevent it |
| 11. Pool transition | Consumer prepares pool B and swaps | New connections use B; old requests drain |
| 12. Token session expiry | Revoke Vault login token and attempt lease renewal | Failure classified by session/lease; re-login follows policy |
| 13. Disable Spring Cloud lifecycle | `config.lifecycle.enabled=false` | Automatic renewal/rotation from this mechanism stops |
| 14. KV v2 version change | Update KV v2 outside application | Do not assume PropertySource emits dynamic-lease events |
| 15. No secret logging | Enable controlled integration logs | Zero credentials/tokens appear in logs |

Tests should verify **current `Environment` contents**, **TTL/lease IDs**, and **live connections of the secret-consuming resource**. Asserting only that `Environment` returns B after rotation does not prove a `DataSource` or TLS context actually uses B.

### Minimal assertion skeleton

```text
start Vault test backend with dynamic role
load Spring configuration with renewal = ROTATE
assert Environment has username/password A
assert no plaintext credential was logged

wait for terminal lease expiry in bounded test window
assert PropertySource eventually exposes a complete secret B
assert lease B differs from lease A where backend guarantees new lease

if a live DataSource exists:
    assert connection pool has cut over to B
    assert new database connection succeeds with B

stop application context
assert scheduled lease management stopped
```

This is **pseudocode** describing test assertions, not standalone runnable Java/JUnit. For time-based tests, use bounded timeouts and fake clocks where appropriate instead of arbitrary long sleeps. Never use production credentials in unit or integration tests.

## 15. Which Mode Should You Choose?

| Purpose | Choice | Operational condition |
| --- | --- | --- |
| Read static KV config at startup | `OFF` or an independent refresh mechanism | Never confuse KV versions with dynamic leases |
| Short-lived job keeping one dynamic credential | `RENEW` | Have a plan to stop/fail when max lease TTL arrives |
| Long-running service swapping dynamic credentials | `ROTATE` | Consumers must update real tokens, pools, or clients |
| Let Spring Cloud Vault manage config-source leases | `config.lifecycle.enabled=true` | Verify backend support and token lifecycle |
| Beans binding properties only at startup | Explicit refresh/rebind or dedicated consumer | Mutating a PropertySource does not update old beans |
| Secrets needing consistency across multiple fields | Immutable snapshot + atomic publish point | Never read paired properties across two generations |
| Per-source lease control in plain Spring Vault | `@VaultPropertySource(renewal=...)` | Avoid duplicating or colliding with Cloud Vault sources |

**Core principle:** a configuration source is only responsible for **providing and updating lookup values**. `RENEW` keeps the current lease alive, and `ROTATE` can bring a new secret into the `PropertySource`, yet the application must still **synchronize consumption of the new values** and govern Vault login tokens, ACLs, TTLs, and target-resource failures. That is the difference between "the PropertySource refreshed" and "the application runs reliably on rotated credentials."

## 16. Self-Check Questions

1. Why does `@VaultPropertySource`'s default `OFF` not contradict `spring.cloud.vault.config.lifecycle.enabled=true`?
2. When `RENEW` succeeds, do `username`/`password` in the source necessarily change?
3. Why does `ROTATE` not mean "no renewal" and does not guarantee fixed-interval rotation?
4. If a bean receives `@Value("${reporting.password}")` at startup, why can it keep using A after `Environment` already returns B?
5. Why can reading `reporting.username` and `reporting.password` in two separate `getProperty` calls still fail even if the PropertySource is thread-safe?
6. If the Vault source removes `reporting.password` after expiry, what happens if `application.yml` defines a key with the same name?
7. State the differences among Vault token TTL, dynamic lease TTL, and KV v2 version.
8. When should you use `CertificateContainer` or certificate issuance flows instead of `Renewal.ROTATE` on a database credential source?

## References

- [Spring Vault — Property Sources and @VaultPropertySource](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault — VaultPropertySource.Renewal (OFF, RENEW, ROTATE)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/annotation/VaultPropertySource.Renewal.html)
- [Spring Vault — LeaseAwareVaultPropertySource](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/env/LeaseAwareVaultPropertySource.html)
- [Spring Vault — Credential Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — RequestedSecret.Mode](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.Mode.html)
- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Lease lifecycle management](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html)
- [HashiCorp Vault — Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
