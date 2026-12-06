# ManagedSecret and SecretRegistrar Since Spring Vault 4.1

A Java application using **Spring Vault** often retrieves database login credentials from **HashiCorp Vault** via `VaultTemplate`. With dynamic secrets, Vault can issue a username/password pair with a short lease. If the application only reads credentials once at startup, once the lease expires or the account is revoked, new connections will fail. The application needs a mechanism to receive new credentials, deliver them to consumers, and manage the renew/rotation lifecycle.

Starting with **Spring Vault 4.1**, two key APIs for this problem are **`ManagedSecret`** and **`SecretRegistrar`**. `ManagedSecret` provides a declarative way to specify a secret to manage along with a callback to receive values when the secret is created or rotated. `SecretRegistrar` is the contract for registering `RequestedSecret` instances with a `SecretsRegistry`, typically implemented by `SecretLeaseContainer`.

This lesson belongs to the **Application Rotation** chapter. The goal is to understand the exact role of each API, implement callbacks that receive username/password with the proper data types, connect the lease lifecycle to Java consumers, design startup/shutdown behavior, and test realistic failure modes. This section belongs to the **SPRING_VAULT** module, where `VaultTemplate`, workload authentication, KV, Transit, PKI, tokens, and leases are all governed by Vault permission policies.

## 1. The Problem That ManagedSecret Solves

Consider an `orders-api` application connecting to PostgreSQL. Vault's Database secrets engine issues a temporary account:

~~~text
GET /v1/database/creds/orders-reader

lease_id: database/creds/orders-reader/...
lease_duration: 1800
renewable: true
data.username: v-orders-reader-...
data.password: [redacted]
~~~

The application can read the response using `VaultTemplate`. However, a single read operation does not automatically guarantee that:

- The lease will be renewed at the right time and within the limits permitted by Vault.
- When the lease cannot be renewed or expires, new credentials will be requested.
- The JDBC connection pool, HTTP client, or component holding the old password will switch to the new one.
- Permission errors, network errors, and TTLs will be tracked without leaking secrets.
- Renewal tasks and listener registrations will stop when the Spring `ApplicationContext` closes.

`SecretLeaseContainer` from earlier Spring Vault versions already handled requesting secrets, renewing/rotating by lease, and emitting events. Spring Vault 4.1 adds `ManagedSecret` to bind **secret path → consumer callback** declaratively, reducing boilerplate code for manually registering and filtering individual events.

### What ManagedSecret Actually Does and Does Not Do

| Capability | Belongs to ManagedSecret / Spring Vault Infrastructure? | What the Application Remains Responsible For |
| --- | --- | --- |
| Declare the secret path to rotate | Yes, via `ManagedSecret.rotating(path, callback)`. | Choosing the right path and Vault role, matching engine and permissions. |
| Register the secret with the registry | Yes, because `ManagedSecret implements SecretRegistrar`. | Ensuring the registry/container is created and started properly. |
| Receive the initial secret and new secrets on rotation | Yes, via the `SecretAccessor` callback. | Switching to the appropriate structure/consumer and handling update errors. |
| Renew the lease and request new secrets | Performed by `SecretLeaseContainer` per requested secret mode and TTL conditions. | Observing errors, defining SLAs and fallback strategies. |
| Replace active connections in a JDBC pool | Not guaranteed automatically. | Managing pool/connection rotation and stopping use of old credentials. |
| Authenticate the Vault token for every request | Belongs to `ClientAuthentication`/`SessionManager`. | Configuring workload auth, least-privilege policies, and token lifecycle. |
| Rotate PKI private keys/certificates | Separate APIs `ManagedCertificate`/`CertificateContainer` from 4.1. | Integrating TLS keystores/SSLContext/reloading per system design. |
| Rotate Transit keys | Not the purpose of `ManagedSecret`. | Using Transit key rotation mechanisms and appropriate policies. |

**Key distinction:** *renew* keeps the current lease valid longer when permitted by Vault; *rotation* acquires a new credential version. The `ManagedSecret.rotating` callback is invoked when receiving the initial new secret and when the secret is rotated; a **successful renewal does not necessarily re-invoke the callback as a rotation**.

## 2. Architecture and API Relationships Since Spring Vault 4.1

~~~mermaid
flowchart TD
    A["Workload identity<br/>Kubernetes / AppRole / Cloud"] --> B["ClientAuthentication"]
    B --> C["SessionManager: Vault client token"]
    C --> D["VaultTemplate / VaultOperations"]
    D --> E["Vault Database engine"]
    E --> F["Dynamic username/password + lease"]
    H["ManagedSecret bean"] --> I["SecretRegistrar.registerSecret"]
    J["Custom SecretRegistrar bean"] --> I
    I --> K["SecretsRegistry"]
    K --> L["SecretLeaseContainer"]
    D --> L
    L --> M["Renew lease / request rotating secret"]
    M --> N["Secret lease events"]
    N --> O["ManagedSecret callback"]
    O --> P["Application credential consumer"]
    P --> Q["New connections / client reconfiguration"]
~~~

Components to know:

| API | Java Package | Role |
| --- | --- | --- |
| `ManagedSecret` | `org.springframework.vault.core.lease` | Declarative object defining a secret and a callback to receive new secrets. |
| `SecretRegistrar` | `org.springframework.vault.core.lease` | Functional interface with `registerSecret(SecretsRegistry)`, introduced in 4.1. |
| `SecretsRegistry` | `org.springframework.vault.core.lease` | Contract to `register`/`unregister` `RequestedSecret` entries; implemented by `SecretLeaseContainer`. |
| `SecretLeaseContainer` | `org.springframework.vault.core.lease` | Lifecycle component that requests secrets, renews leases, rotates by mode, emits events, and closes resources. |
| `RequestedSecret` | `org.springframework.vault.core.lease.domain` | Defines the path and `renewable` or `rotating` mode. |
| `ManagedSecret.SecretAccessor` | Nested type in `ManagedSecret` | Accesses secret data via `getRequiredString`, `getString`, `as(...)`, etc. |
| `ManagedSecret.UsernamePassword` | Nested type in `ManagedSecret` | Adapter with `from(SecretAccessor)`, `getUsername()`, `getPassword()`, and `applyTo(...)`. |
| `AbstractVaultConfiguration` | `org.springframework.vault.config` | Spring Vault configuration that can detect registrar beans and register them with the container before startup. |

`SecretsRegistry` does not run background jobs itself. Typically **`SecretLeaseContainer`** handles this, while `ManagedSecret` describes *what to register* and *who receives the secret*. When an application uses **Spring Cloud Vault/Spring Boot**, verify auto-configuration and the actual version in use; do not assume every context creates and discovers registrars identically to `AbstractVaultConfiguration`.

## 3. Lifecycle from Registration to Rotation

~~~mermaid
sequenceDiagram
    autonumber
    participant Spring as Spring ApplicationContext
    participant Registrar as ManagedSecret / SecretRegistrar
    participant Container as SecretLeaseContainer
    participant Vault as HashiCorp Vault
    participant Consumer as Application / credential consumer
    Spring->>Registrar: Create registrar bean
    Registrar->>Container: registerSecret(registry) before startup
    Spring->>Container: start()
    Container->>Vault: Read database/creds/orders-reader
    Vault-->>Container: Username/password, lease_id, TTL
    Container->>Registrar: Notify new secret
    Registrar->>Consumer: Callback updates credential
    loop By TTL and renewability
        Container->>Vault: Renew lease when eligible
        Vault-->>Container: Server-granted TTL or error
    end
    Container->>Vault: Request new secret when rotation needed
    Vault-->>Container: New credential, new lease
    Container->>Registrar: Callback with new secret
    Registrar->>Consumer: Prepare consumer for new credential
    Spring->>Container: stop / destroy on context close
~~~

The `lease_duration` returned by Vault and the scheduler's clock drive renewal decisions. A secret lease can expire while Vault is unavailable, so the application must never assume a new callback always fires at the exact scheduled second. Pool cutover time, status of old connections, and deadlines for old credentials must be tested separately.

## 4. Prerequisites Before Implementation

Examples throughout use a test/staging Vault with the Database secrets engine mounted at `database/`, role `orders-reader`, and a Java application running Spring Vault **4.1.x**.

Ensure that:

1. Vault has a real Database connection and role `orders-reader`; reading `database/creds/orders-reader` generates dynamic credentials with a lease. Only enable and configure the engine in an appropriately governed environment.
2. The workload has a valid auth method (AppRole, Kubernetes, GCP, etc.) to obtain a Vault token. Never place a root token or service account private key in source code.
3. The Vault token's policy allows `read` on the credential-issuing path, with no unnecessary administrative privileges.
4. The Java client uses HTTPS and verifies Vault's CA/hostname. Calls to Vault and the database have finite timeouts.
5. The Spring context has `SecretLeaseContainer`/registrars registered properly. If the application already uses Spring Cloud Vault auto-configuration, verify you do not create two containers for the same path.
6. The consumer has a safe way to swap credentials and observability for failed rotations.

Example Vault policy granting permission to read dynamic credentials:

~~~hcl
path "database/creds/orders-reader" {
  capabilities = ["read"]
}
~~~

When KV v2 is involved, `secret/data/...` is a different API path. Do not use `ManagedSecret` as an excuse to broaden permissions to `secret/*`. Some credentials are highly sensitive; logs should record operation status without recording `username`, `password`, full responses, or tokens.

## 5. Writing a ManagedSecret Bean Using the 4.1 API

### 5.1. Minimal Approach: Callback Receiving Username/Password

A Java configuration demonstrating the published Spring Vault 4.1 API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration(proxyBeanMethods = false)
class OrdersSecretConfiguration {

    @Bean
    ManagedSecret ordersDbCredentials(RotatingCredentialStore store) {
        return ManagedSecret.rotating(
                "database/creds/orders-reader",
                secrets -> secrets.as(UsernamePassword::from)
                        .applyTo(store::replace)
        );
    }
}
~~~

The snippet above creates a `ManagedSecret` bean. When a new secret arrives, `SecretAccessor` is adapted to `UsernamePassword`, and `applyTo` invokes `store.replace(username, password)`. The password type in the callback is **`CharSequence`**, not always `String`, so pay attention to data types when wiring to consumer APIs.

Below is a simple implementation for `RotatingCredentialStore`, illustrating updating the **username/password pair as a single snapshot**:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public final class RotatingCredentialStore {

    public record Credentials(String username, String password) {}

    private final AtomicReference<Credentials> current = new AtomicReference<>();

    public void replace(String username, CharSequence password) {
        if (username == null || password == null) {
            throw new IllegalArgumentException("Incomplete Vault credentials");
        }
        current.set(new Credentials(username, password.toString()));
    }

    public Credentials currentRequired() {
        Credentials result = current.get();
        if (result == null) {
            throw new IllegalStateException("Database credentials not available yet");
        }
        return result;
    }
}
~~~

To ensure the example above creates all necessary beans in Spring:

~~~java
@Bean
RotatingCredentialStore rotatingCredentialStore() {
    return new RotatingCredentialStore();
}
~~~

Register this `@Bean` method in the same `@Configuration` class or an imported configuration. **This is an illustrative store**, not one that directly swaps a connection pool. It keeps the password as a `String` in memory until replaced; real applications must limit lifetimes and copies, restrict access, clean up resources, and choose appropriate storage/handlers.

You can write the callback directly against the rotation-handling component instead of creating a store. What matters is that **updating both fields together** prevents a window using the new username with the old password, and the final consumer applies the new credentials to subsequent requests/connections.

### 5.2. Providing an Error Callback

`ManagedSecret.rotating` has an overload accepting a `Consumer<Throwable>` to handle secret-related errors:

~~~java
@Bean
ManagedSecret ordersDbCredentials(RotatingCredentialStore store) {
    return ManagedSecret.rotating(
        "database/creds/orders-reader",
        secret -> secret.as(ManagedSecret.UsernamePassword::from)
                        .applyTo(store::replace),
        failure -> {
            // Log error class name and status; never log password/token or HTTP body.
            System.err.println("Vault credential rotation error type: "
                    + failure.getClass().getSimpleName());
        });
}
~~~

The two `ordersDbCredentials` examples are **two alternative options** for the same bean; use only one in an application. In production, replace `System.err` with controlled metrics/loggers and alerting policies. The error callback cannot fix errors on its own: you must distinguish HTTP 403, expired tokens, lost connections, sealed Vault, secrets engine errors, or consumer errors.

### 5.3. Reading Secrets with SecretAccessor

`ManagedSecret.SecretAccessor` provides methods such as:

~~~java
String username = secrets.getRequiredString("username");
String password = secrets.getRequiredString("password");
long retryHint = secrets.getLong("retry_hint", 0);
~~~

This snippet only illustrates usage when `secrets` is of type `ManagedSecret.SecretAccessor`. `getRequiredString` throws an error if the required field is absent; `getString` may return null. The `retry_hint` field is a hypothetical example, not a default field returned by Vault's Database engine.

Using `UsernamePassword::from` is convenient when the response genuinely contains a `username/password` pair. For secrets with a different schema, use `getRequiredString(key)` or a custom adapter. Do not force a KV secret or Transit response into the username/password adapter if the structure does not fit.

## 6. SecretRegistrar: The Registration Contract Implemented by ManagedSecret

Abbreviated definition in Spring Vault 4.1:

~~~java
@FunctionalInterface
public interface SecretRegistrar {
    void registerSecret(SecretsRegistry registry);
}
~~~

`SecretRegistrar` is a functional interface, and `ManagedSecret` is a built-in implementation. When you want custom listeners or registration conditions, you can create your own registrar.

Example of an **alternative** registrar using the `database/creds/billing-reader` path so it does not duplicate the `orders-reader` example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.SecretRegistrar;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseRotatedEvent;

@Configuration(proxyBeanMethods = false)
class BillingLeaseConfiguration {

    @Bean
    SecretRegistrar billingReaderRegistrar() {
        RequestedSecret requested =
                RequestedSecret.rotating("database/creds/billing-reader");

        return registry -> registry.register(requested, event -> {
            if (event instanceof SecretLeaseRotatedEvent) {
                // Signal application-level rotation without logging the secret body.
                System.out.println("Billing credential rotation event observed");
            }
        });
    }
}
~~~

At the API level, `SecretsRegistry.register(RequestedSecret, LeaseListener)` attaches a listener specifically for that secret, while `unregister(RequestedSecret)` removes the registration and associated listener. The listener example above **only observes events** and does not yet apply credentials to a billing pool. When data propagation is required, use `ManagedSecret` or process event contents in a controlled way.

If the application does not use `AbstractVaultConfiguration` or auto-configuration supporting registrar discovery, you must manually ensure `registerSecret(...)` is called with the right registry **before the container starts**. Simply declaring an arbitrary bean does not guarantee every version/configuration style will pick it up automatically.

### Manual Registration When Owning SecretLeaseContainer Yourself

In a test/manual setup, the core ordering looks like:

~~~java
SecretLeaseContainer container = new SecretLeaseContainer(vaultOperations);
ManagedSecret managed = ManagedSecret.rotating(
        "database/creds/orders-reader",
        secret -> secret.as(ManagedSecret.UsernamePassword::from)
                        .applyTo(credentialStore::replace));

managed.registerSecret(container);  // register before startup
container.afterPropertiesSet();
container.start();

// When finished, call container.destroy() per lifecycle/ownership.
~~~

`vaultOperations` and `credentialStore` are variables already created in the fixture or DI; this block illustrates API call order, not a standalone Java class. In a Spring context, prefer letting the container be a lifecycle-managed bean and avoid arbitrarily calling `start()` a second time. To prevent duplicate registrations, choose one ownership path: auto-configured registrar beans **or** manual registration into the container.

## 7. Renew and Rotation: What Exactly Triggers the Callback?

`RequestedSecret` has two modes:

| Mode | Usage | Accurate Expectation |
| --- | --- | --- |
| `RequestedSecret.renewable(path)` | Tracks a lease to renew it while still eligible. | The old lease continues to be used until expiration/non-renewability; do not treat this as a mechanism that forces new credential issuance. |
| `RequestedSecret.rotating(path)` | Renews when appropriate and requests a new secret after the lease is considered expired. | When a new secret is issued, the container emits a rotation event and `ManagedSecret` invokes the consumer. |

In Spring Vault 4.1, `ManagedSecret.rotating(path, callback)` creates a configuration suited for the rotation workflow. If the lease remains renewable and keeps getting renewed, **there will not necessarily be a new credential at every initial TTL interval**. If security policy requires forcing account replacement periodically, design TTL/max TTL/lease engine settings and rotation behavior accordingly rather than just looking at the `rotating` method name and assuming the callback runs every 15 minutes.

### Events the Infrastructure Can Emit

| Event | Interpretation | Usage |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret/lease created. | Observe initial issuance, receive initial credentials. |
| `AfterSecretLeaseRenewedEvent` | Lease renewed. | Read actual granted TTL; do not confuse with password change. |
| `SecretLeaseRotatedEvent` | New secret issued after rotation. | Deliver new credentials to the consumer. |
| `SecretLeaseExpiredEvent` | Container detected lease expiration. | Alert, switch to fallback mode if old credentials are no longer usable. |
| `SecretLeaseErrorEvent` | Vault returned an error or I/O error occurred while managing secret. | Metrics/error handling, appropriate retries; never log bearer tokens. |
| `BeforeSecretLeaseRevocationEvent` and `AfterSecretLeaseRevocationEvent` | Lease revoked per lifecycle. | Correlate cleanup, audit; distinguish before/after. |

Vault does not push each of these events directly to Java. `SecretLeaseContainer` proactively calls Vault and emits events based on its schedule/observations, so expiration events can arrive **later** than the actual server-side lease expiration. Never use a delayed event as proof that credentials are still valid in the database.

### TTL Tuning of SecretLeaseContainer

Spring Vault 4.1 documentation lists reference defaults:

- **Expiry threshold:** 1 minute, determining when a lease is considered close to expiration/expired by container logic.
- **Minimum renewal TTL:** 10 seconds, reducing overly frequent renewals for short TTLs.
- The scheduler relies on `TaskScheduler`'s clock and the TTL granted by Vault.

When leases are very short (e.g., 10–20 seconds in tests), these thresholds can cause counterintuitive behavior. In real applications, measure actual TTLs and choose configurations fitting your SLA, network latency, and credential re-issuance capacity. Tuning client thresholds does not alter the maximum TTL limits enforced by Vault or the secrets engine.

## 8. The Real Problem: Updating a Connection Pool When Credentials Rotate

An easy snippet to write is:

~~~java
dataSource.setUsername(newUsername);
dataSource.setPassword(newPassword);
~~~

However, on an already-started pool, changing two configuration values **does not automatically recreate open connections**. Some pools lock configuration after startup or only read credentials when creating new connections. Inside a callback, updating individual properties separately can also create a transient state with the new username + old password.

### A Safer Rotation Architecture for JDBC

1. **Receive new credentials** as an atomic snapshot.
2. **Create new connections/pool** using the new credentials inside the DB management component; test connecting and running `SELECT 1` with the issued account.
3. **Switch consumers to the new pool** atomically or with proper synchronization.
4. **Let old transactions finish** within a deadline and then close the old pool; ensure they do not keep using credentials already revoked by Vault.
5. **Monitor transition errors**; if new credentials are invalid, report degraded state and decide on rollback only when the old account is still valid, without assuming it always is.
6. **Never write passwords** to logs, config dumps, traces, or exceptions.

~~~mermaid
flowchart LR
    A["ManagedSecret receives new credential"] --> B["Build pool B"]
    B --> C{"Test DB with new credential"}
    C -- "OK" --> D["Atomically switch A → B"]
    D --> E["Drain/close pool A"]
    C -- "Error" --> F["Alert and maintain state per SLA"]
~~~

Implementation details depend on Hibernate/JPA, HikariCP, Spring transaction management, and transaction lifetimes. Do not replace a `DataSource` bean when consumers already hold direct references to the old pool without a delegating data source or explicitly designed rotation integration. Updating the store in section 5 is the **data-ingestion step**, not proof that the DB pool has rotated successfully.

## 9. Startup and Dependency Ordering Between Spring Beans

In Spring, a consumer's `@PostConstruct` or `InitializingBean.afterPropertiesSet()` may run **before** `SecretLeaseContainer` starts and retrieves the first credentials. If a DataSource bean attempts to open connections immediately during initialization, it may see null credentials.

Spring Vault 4.1 documentation notes that `AbstractVaultConfiguration` eagerly starts the container during bean creation to provide secrets earlier. Nevertheless, **application-level** dependency ordering must still be designed and verified.

Several ways to structure this:

- Give the consumer a `NOT_READY` state until the first callback has supplied credentials and DB validation succeeds.
- Separate the **credential-receiving** component from the **connection-opening** component; avoid opening DB connections in constructors before secrets are issued.
- Ensure beans depend cleanly on the component owning initialization, avoiding circular bean dependencies among the pool, registrar, and container.
- If using a Spring Boot readiness probe, report ready only after the first secret has been applied and the consumer can actually reach the backend.
- If fail-fast startup is needed when Vault is unavailable, define clear timeouts/errors and test per version; do not hang indefinitely during bean initialization.

**Dependency trap:** if you declare `ManagedSecret mysqlCredentials(HikariDataSource dataSource)` while `dataSource` itself requires credentials from that callback to finish initializing, you risk a circular dependency. Documentation examples with `HikariDataSource` illustrate callback wiring; production systems need explicit dependency and lifecycle design, especially when the pool initializes eagerly.

## 10. Distinguishing Three Lifecycles in Spring Vault

In the Spring Vault module, an application may manage simultaneously:

| Lifecycle | Example | Primary API / Component |
| --- | --- | --- |
| **Vault token/session** | Token from Kubernetes/AppRole/GCP auth expires or gets renewed. | `ClientAuthentication`, `SessionManager`, typically `LifecycleAwareSessionManager`. |
| **Secret lease/rotation** | Dynamic database username/password renewed or re-issued. | `SecretLeaseContainer`, `RequestedSecret`, `ManagedSecret`, `SecretRegistrar`. |
| **PKI certificate** | Certificate/private key reaches `notAfter` and needs re-issuance/reload. | Since 4.1: `ManagedCertificate`, `CertificateRegistrar`, `CertificateContainer`. |

Renewing a Vault client token **does not mean** a dynamic secret was renewed, and a successful `ManagedSecret` callback **does not automatically update** a TLS private key. When a session token is revoked or hits max TTL, leases bound to that token can be affected; wire appropriate session/listeners to re-establish secret management after re-login.

With **KV v2** static secrets, a `VaultTemplate.opsForKeyValue(...).get(...)` call reads the current version but does not inherently generate a dynamic lease. Operator writes to KV do not automatically become rotation callbacks on every client. If the application must pick up KV changes, implement an explicit refresh strategy matching the API/version and test it thoroughly. Rotation improvements for certain non-leased secrets in Spring Vault 4.1 do not turn Vault KV into an event push service.

With **Transit encryption**, keys usually stay inside Vault and the application calls `transit/encrypt`, `transit/decrypt`, or `transit/sign` per policy. Transit key rotation has its own mechanism; never use `ManagedSecret.rotating` to pull key material into the JVM.

## 11. Common Failures and How to Diagnose Them

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Initial callback never runs | Registrar not registered, container not started, auth/Vault failure, wrong bean lifecycle. | Verify `SecretRegistrar`, `SecretsRegistry`, container start, and Vault HTTP calls. |
| Callback runs on startup but not on renewal | Renewal is not rotation. | Observe `AfterSecretLeaseRenewedEvent` and TTL; wait for an actual rotation before expecting a new callback. |
| Callback sees missing `username/password` | Path returns a different schema or wrong engine. | Inspect `database/creds/...` path and sanitized data; do not print secrets. |
| Vault returns `403` when requesting credentials | Wrong policy or invalid token. | Check auth role, mount path, token validity, and `read` capability. |
| Vault HTTP `5xx`/timeout on renewal | Vault/backend/network unavailable. | Inspect retries, remaining TTL, alerts, and recovery. |
| New credentials exist, JDBC still says authentication failed | Consumer has not replaced pool, connections still use old password. | Inspect pool refresh/rebuild mechanism and DB permissions of new credentials. |
| Uncontrolled creation of many DB accounts | Duplicate registrations, parallel manual secret reads, retry loops. | Ensure one owner/path, verify requested secret count and rotation schedule. |
| Context closed but renewal requests still run | Container created outside Spring, not destroyed, in-flight task. | Check bean lifecycle, `close()`, scheduler, and cleanup. |
| After token re-login, secrets stop working | Old lease bound to expired/revoked token, missing container/session listener. | Check auth events and re-acquire credentials per contract. |

### Minimal Vault Verification via CLI

In a test environment with appropriate permissions:

~~~bash
export VAULT_ADDR="https://vault.internal.example:8200"

# Check that the expected engine/role exist; do not print secrets.
vault secrets list

# Request test credentials and output only lease metadata.
vault read -format=json database/creds/orders-reader |
  jq '{lease_id_present: (.lease_id != ""),
       ttl_seconds: .lease_duration,
       renewable: .renewable}'
~~~

Note that reading `database/creds/...` can **create a new account** in the database. Avoid using it for polling or repeated loops in CI. The raw response contains the password, so filter only metadata using trusted tooling and never save the full body.

## 12. Testing All Three Layers Properly: Callback, Lease, and Consumer

### 12.1. Unit Testing the Callback Receives Valid Values

Test `RotatingCredentialStore` independently to prove updating the credential pair is atomic at the reference level:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RotatingCredentialStoreTest {

    @Test
    void replacesWholeCredentialSnapshot() {
        RotatingCredentialStore store = new RotatingCredentialStore();

        store.replace("orders-a", "secret-a");
        store.replace("orders-b", new StringBuilder("secret-b"));

        assertEquals("orders-b", store.currentRequired().username());
        assertEquals("secret-b", store.currentRequired().password());
    }

    @Test
    void failsBeforeFirstSecretIsAvailable() {
        RotatingCredentialStore store = new RotatingCredentialStore();

        assertThrows(IllegalStateException.class, store::currentRequired);
    }
}
~~~

This tests application logic; **it does not prove `ManagedSecret` was registered by Spring or that Vault rotated**. Never use real passwords in unit tests. When testing `ManagedSecret` callbacks, you can create a fake registry and emit lease events with fixtures/mocks matching the exact library version API; avoid claiming Vault issued new credentials simply because `store.replace` succeeded.

### 12.2. Integration Testing with a Real Vault Database Engine

Stand up a test Vault instance with a Database engine attached to a test PostgreSQL/MySQL and a role with a short TTL that is still wide enough for CI. Run:

1. Verify test workload auth and `read database/creds/orders-reader` policy. Do not use a root token for business requests.
2. Start the Spring `ApplicationContext` with `ManagedSecret` + container and wait for the initial callback with a bounded deadline.
3. Verify the consumer actually uses the new credentials to connect to the test DB.
4. When Vault renews the lease, verify the rotation callback is not miscounted as a renewal; observe TTL/lease events separately.
5. When the lease expires or cannot be renewed, wait for real scheduled rotation; verify the callback receives different credentials and the new connection pool succeeds.
6. Verify the old account is revoked per engine/backend under test conditions. Tests must check the database itself, not only Vault HTTP status.
7. Close the context, verify the scheduler/containers stop, no new accounts keep being created, and no resources are held indefinitely.
8. Revoke test accounts, leases, and roles; never touch other environments.

Do not use `Thread.sleep(10000)` as proof of rotation: CI timing, scheduler clocks, expiry thresholds, and server TTLs can all vary. Use bounded polling and read real state. While token/lease remain valid, Vault may succeed in renewing without issuing new credentials; to test rotation, conditions must cause the lease to actually be replaced as designed.

### 12.3. Minimum Error Matrix

| Case | Fault Input | Expected Behavior |
| --- | --- | --- |
| Vault role lacks permission | Login OK but `read database/creds/...` returns 403 | Error callback/metric records failure; never log token/password. |
| Vault unavailable at startup | HTTP timeout or 503 | Readiness is NOT OK; error hits deadline, does not hang bean initialization. |
| Non-renewable lease | `renewable=false` | Mechanism requests new credential per rotation mode; does not loop renewing infinitely. |
| Lease hits max TTL | Server grants shrinking TTL or rejects renewal | Does not assume `increment` was granted; rotates upon expiry. |
| Database rejects new credentials | New account lacks permissions or DB outage | Does not report end-to-end rotation success while pool cannot connect. |
| Callback throws exception | Consumer update fails | Error observed and handled per contract; never silently swallowed. |
| Vault token revoked | Renew/read returns 403 | Distinguishes token session from secret lease; attempts reauth when supported. |
| Container closed during active renewal | `ApplicationContext.close()` in test | No new tasks spawned, no thread leaks, cleanup observed. |

## 13. Monitoring, Security, and Operations

In production, measure both **rotation events** and **rotation taking actual effect in the consumer**:

| Signal | Benefit | Never Put in Metrics/Logs |
| --- | --- | --- |
| Secret acquisition/rotation count | Know whether and how often the callback runs. | Secret data, raw username/password. |
| Lease renewal success/failure | Detect failed renewals, approaching max TTL. | Tokens, full Vault responses. |
| Granted TTL / remaining TTL | Alert prior to expiry, tune schedules. | Verbatim Lease ID in public metric labels. |
| Pool switch success/failure | Confirm new connections genuinely use new credentials. | Passwords, connection URLs containing credentials. |
| Database authentication failures | Detect revoked old users or unswapped pools. | Sensitive connection details. |
| Vault login/reauth failures | Separate workload identity/token failures from secret lease failures. | JWTs, AppRole secret IDs, Vault tokens. |
| Shutdown duration and leftover tasks | Detect container/scheduler leaks or deadlocks. | Request/response bodies containing secrets. |

When rotation fails repeatedly, classify HTTP `403` (token/role/policy), `5xx` (Vault/backend), DNS/TCP/TLS, non-renewable lease, and consumer callback errors. Retry with bounded backoff/jitter relative to remaining TTL; never generate new DB accounts every few milliseconds. Log error type, operation, logical service, and timestamp, avoiding HTTP wire logging because responses contain dynamic credentials.

Applications need an explicit policy when no new credentials are available: fail fast, reject DB-dependent requests, or let old connections complete while old credentials remain valid. Never continue using revoked credentials or fall back to a root token. For credentials issued by one application and unintentionally shared, closing the context can revoke the associated lease; manage ownership and scope per instance.

## 14. Implementation Checklist and Self-Assessment Exercises

Before introducing `ManagedSecret` into a real project, the development team must confirm:

1. **Version:** the project uses Spring Vault 4.1+; do not use new APIs against 3.x/4.0 libraries.
2. **Right secret:** `ManagedSecret.rotating(path, ...)` points to an actual credential-issuing engine/path allowed by policy.
3. **Right registration:** `SecretRegistrar` beans are discovered by infrastructure, or `registerSecret(registry)` is called before container startup.
4. **Right lifecycle:** container/scheduler belong to `ApplicationContext` or have an explicit `destroy()` flow; no duplicate secret owners.
5. **Right schema:** `UsernamePassword::from` is used only when the response has username/password; callbacks handle `CharSequence` properly.
6. **Right handoff:** consumers apply new credentials rather than just updating two config properties; pool connection refresh is verified.
7. **Right schedule:** distinguish renew from rotate, use actual TTL returned by Vault, include buffers and handling for non-renewable leases.
8. **Right bootstrap:** consumers requiring secrets before readiness have proper ordering and readiness checks.
9. **Right permissions:** workload-based auth, least-privilege Vault token policies; never use root/shared tokens to fix rotation failures.
10. **Right observability and testing:** integration tests with Vault + backend, negative cases, callback failures, token expiry, and context shutdown.

Self-practice questions:

- A lease is renewed successfully three times, yet the `ManagedSecret.rotating` callback ran only at the beginning. Is this necessarily a bug?
- Why can `SecretRegistrar` be a lambda, whereas `SecretLeaseContainer` is the component running scheduled tasks based on TTL?
- When an application has a `HikariDataSource` serving traffic, why does merely calling `setUsername` and `setPassword` fail to prove rotation succeeded?
- When a Vault token expires, how are secret leases and the session manager related? What must be tested after re-login?
- If you want to rotate a PKI certificate for application TLS, which API is more appropriate than `ManagedSecret`?

**Takeaway:** starting in Spring Vault 4.1, `ManagedSecret` describes **which secret to manage and where to send new data**, while `SecretRegistrar` standardizes **registering management requests** with `SecretsRegistry`. `SecretLeaseContainer` is responsible for tracking TTLs, renewing, and rotating. The indispensable part in the Java application is ensuring callbacks actually push new credentials into consumers, verifying connections after rotation, handling errors safely, and closing resources per lifecycle.

### Spring Vault 4.1 API References

- [Spring Vault – Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html).
- [ManagedSecret API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html).
- [SecretRegistrar API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretRegistrar.html).
- [SecretsRegistry API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretsRegistry.html).
- [SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html).
