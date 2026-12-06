# Secret Registration Order and Consumer Initialization in Spring Vault

In a Java application using **Spring Vault** to access HashiCorp Vault, fetching dynamic secrets and creating objects that consume those secrets must follow a strict **initialization order**. If the application creates a JDBC connection pool before Vault issues the username/password, the pool may start up with empty credentials. If the application registers listeners after `SecretLeaseContainer` starts, it can **miss the first secret event**. Both issues often appear only at startup or during credential rotation, causing hard-to-reproduce failures.

This lesson belongs to the **Application Rotation** chapter of the **SPRING_VAULT** module. Its goal is to understand when secrets are registered, fetched, and delivered to consumers such as JDBC pools, HTTP clients, or services needing certificates/credentials, so you can build safe startup, rotation, and error-handling flows.

## 1. Distinguishing Registration, Secret Fetching, and Consumer Initialization

`SecretLeaseContainer` is Spring Vault's mechanism for managing leased secrets: requesting secrets from Vault, tracking TTLs, renewing, and rotating when needed. The container can operate as a Spring `SmartLifecycle` bean. The documentation and API distinguish three operations:

| Operation | Meaning | Are Credentials Ready to Use? |
| --- | --- | --- |
| Creating a `RequestedSecret` | Describes the path and RENEW/ROTATE mode. | **Not yet.** This only defines the requirement. |
| `register(requestedSecret)` or `requestRotatingSecret(path)` | Adds the secret to the managed set. | **Not necessarily**; if the container is already running, registering may trigger fetching immediately. |
| `SecretLeaseContainer.start()` | Container starts fetching registered secrets, emitting events, and scheduling leases. | Only after the **request succeeds** does the application have valid credentials. |
| Consumer receives new secret | Application validates, prepares, and applies credentials to the client/pool. | Ready only after the consumer **confirms successful application**. |
| Subsequent renew/rotate | Container manages lease lifecycle by TTL/strategy. | Must update the consumer whenever **the secret changes**. |

`SecretLeaseContainer` is not a store holding a ready-to-use username/password the moment the bean is constructed. A registered `RequestedSecret` does not guarantee that the secret exists, is readable, or has been delivered to the consumer.

### 1.1. Safe Initialization Order

The sequence of operations at the application level can be represented as:

~~~mermaid
sequenceDiagram
    participant Cfg as Spring configuration
    participant Store as Credential holder
    participant Lease as SecretLeaseContainer
    participant Vault as Vault
    participant App as JDBC/HTTP consumer
    Cfg->>Store: Create unready holder
    Cfg->>Lease: Create container and TaskScheduler
    Cfg->>Lease: Register lease listener + error listener
    Cfg->>Lease: Register RequestedSecret (ROTATE)
    Cfg->>Lease: Initialize and start container
    Lease->>Vault: Fetch initial secret
    alt Valid secret
        Vault-->>Lease: data + lease
        Lease->>Store: SecretLeaseCreatedEvent
        Store->>Store: Validate and record credential
        Store-->>App: Allow initializing/applying credential
        App->>App: Verify real connection
    else Secret error
        Vault-->>Lease: 403/404/timeout...
        Lease->>Store: LeaseErrorListener / SecretNotFoundEvent
        Store-->>App: No credentials yet; unready
    end
    Lease->>Vault: Renew / rotate when needed
    Vault-->>Lease: New lease or secret
    Lease->>App: Swap credentials in a controlled way
~~~

The practical sequence must ensure:

1. **Create the receiver** (holder/handler/consumer callback) **without needing credentials during constructor execution**.
2. **Register normal and error listeners** before any event can possibly be emitted.
3. **Register the right `RequestedSecret`** and lease-handling mode.
4. **Start the container**, letting Vault issue real data and Spring Vault emit events.
5. **Validate and apply the initial secret** to the consumer; publish readiness only after the consumer can actually use it.
6. **Listen for future rotation/expiry/error events**; deliver new data to the consumer without continuing to use expired old credentials.

In particular, events can arrive on the **thread calling `start()`** or a scheduler worker thread; never assume all callbacks always run on the same thread.

## 2. Registering Listeners Before Secrets Are Activated

Per Spring Vault documentation, the container can accept registrations while running. If a secret has already been fetched and emitted `SecretLeaseCreatedEvent` before you attach a listener, Spring Vault **does not replay the initial payload to late-registered listeners**; the new listener will typically only see future renewal/rotation events.

### 2.1. Error-Prone Ordering

The following example **should not be used**:

~~~java
SecretLeaseContainer container = new SecretLeaseContainer(vaultOperations, scheduler);
container.afterPropertiesSet();
container.start();

// Wrong: container is already running; the secret request may be processed immediately.
RequestedSecret secret = container.requestRotatingSecret("database/creds/orders");

// Listener attached after requesting: may have already missed SecretLeaseCreatedEvent.
container.addLeaseListener(event -> {
    // May never receive the initial secret.
});
~~~

Consequence: a bean waiting for username/password from the event may never receive initial data even though Vault issued it successfully. Lease renewal still runs in the background, making logs misleadingly suggest the application is ready.

### 2.2. Registering in the Right Order

Example for Spring Vault **4.1+**:

~~~java
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

SecretLeaseContainer container =
        new SecretLeaseContainer(vaultOperations, scheduler);

RequestedSecret requested = RequestedSecret.rotating("database/creds/orders");

// Add listeners and error handlers before triggering secret retrieval.
container.addLeaseListener(event -> {
    if (!requested.equals(event.getSource())) {
        return;
    }

    if (event instanceof SecretLeaseCreatedEvent created) {
        // event.getSecrets() is sensitive data; pass it to the holder.
        credentialHolder.accept(created.getSecrets());
    } else if (event instanceof SecretLeaseExpiredEvent) {
        credentialHolder.markExpired();
    }
});

container.addErrorListener((event, exception) -> {
    if (requested.equals(event.getSource())) {
        credentialHolder.markDegraded();
        // Record metrics and exception type; do not log payload/token.
    }
});

container.register(requested);  // Spring Vault 4.1+
container.afterPropertiesSet();
container.start();             // Begin receiving events.
~~~

In **3.x/4.0** versions, `addRequestedSecret(requested)` or `requestRotatingSecret(path)` also supports secret registration; `SecretsRegistry.register(...)` was added in Spring Vault 4.1. Always consult the Javadoc for your dependency version.

There is a concise variant for **4.1+**:

~~~java
// Register a dedicated listener bound to RequestedSecret:
container.register(requested, event -> {
    if (event instanceof SecretLeaseCreatedEvent created) {
        credentialHolder.accept(created.getSecrets());
    }
});
~~~

With this variant, the container automatically associates the listener with `requested`. You should still register the error listener before secrets are activated, and avoid adding two listeners handling the same event in a way that causes duplicate updates.

### 2.3. Duplicate Registration Does Not Replay the Initial Value

In Spring Vault 4.1, if the same `RequestedSecret` is registered multiple times, the container manages it as **a single registration**. Re-registering to "request an event replay" is not a snapshot retrieval mechanism. If a new consumer created later needs credentials, use a **holder/managed state** storing the current credentials or redesign initialization lifecycles instead of relying on duplicate registration.

Furthermore, calling `unregister(requested)` stops the container from managing renewal/rotation for that registration and removes listeners bound specifically to that registration. Consumers still holding old credentials must still be closed/revoked properly by the application.

## 3. Spring Bean Lifecycle Traps: Constructor, @PostConstruct, and SmartLifecycle

A Spring application typically progresses through stages:

~~~text
Register BeanDefinition
   -> Instantiate @Bean / constructor
   -> Injection and @PostConstruct / afterPropertiesSet
   -> LifecycleProcessor triggers SmartLifecycle.start()
   -> ApplicationReadyEvent / serving traffic
~~~

This is the general model, though certain configurations may start the container eagerly. The critical point: **a consumer's `@PostConstruct` may execute before `SecretLeaseContainer.start()` retrieves the secret**.

Faulty example:

~~~java
@Component
final class OrdersClient {

    private final CredentialsHolder credentials;

    OrdersClient(CredentialsHolder credentials) {
        this.credentials = credentials;
    }

    @PostConstruct
    void initialize() {
        // Fails if SecretLeaseContainer has not loaded credentials yet:
        DbCredentials current = credentials.requireCurrent();
        // Creates connection pool immediately; prone to startup failure.
    }
}
~~~

Even if `@DependsOn("secretLeaseContainer")` is added, the dependency typically only forces **the container bean to be created first**, without guaranteeing the secret has finished being **requested and applied**. Therefore `@DependsOn` alone is not synchronization for asynchronous data.

Spring Vault's `AbstractVaultConfiguration` eagerly starts the container during bean creation to support early credential access in certain setups. Even so, documentation still requires ensuring proper **dependency ordering** for your specific application. When using **Spring Boot + Spring Cloud Vault**, generally reuse the bean/container from auto-configuration rather than creating a second instance for the same secret.

### 3.1. Principles for Splitting Bean Creation

| Bean Type | When to Create? | When Does It Actually Start Using Secrets? |
| --- | --- | --- |
| `VaultTemplate`, `VaultOperations`, and session manager | During base Vault configuration. | Once a valid token/auth exists to call Vault. |
| `TaskScheduler` | Before the container. | When the container schedules renew/rotate tasks. |
| `CredentialsHolder` (state-only holder) | Early, requires no credentials. | Updated via events. |
| `SecretLeaseContainer` | After foundational dependencies. | Starts after listeners and registrations are ready. |
| JDBC/HTTP consumer depending on credentials | Can create an **unconnected wrapper** early. | Connects/serves traffic only after credentials are received and verified. |
| Readiness/health | Created with application infrastructure. | Reports READY after both secret and consumer work. |

Order components by **data readiness conditions**; the moment Spring invokes a constructor is insufficient to guarantee external secrets are available.

## 4. The Holder Pattern: Receiving Initial Secrets Before the Consumer Acts

A holder can store the **latest credential snapshot** and report readiness status without opening connections inside callbacks. The illustrative code (Java 17+) below is independent of how Spring beans are wired:

~~~java
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class DbCredentialState {

    public record DbCredentials(String username, String password) {
        // Do not auto-log/serialize this record.
    }

    private final AtomicReference<DbCredentials> current =
            new AtomicReference<>();
    private final AtomicBoolean degraded = new AtomicBoolean(true);

    public void accept(Map<String, Object> secrets) {
        Object username = secrets.get("username");
        Object password = secrets.get("password");

        if (!(username instanceof String user) || user.isBlank()
                || !(password instanceof String pass) || pass.isBlank()) {
            throw new IllegalArgumentException(
                    "Dynamic secret missing valid username/password");
        }

        current.set(new DbCredentials(user, pass));
        degraded.set(false);
    }

    public DbCredentials requireCurrent() {
        DbCredentials snapshot = current.get();
        if (snapshot == null || degraded.get()) {
            throw new IllegalStateException(
                    "Credentials not ready for use yet");
        }
        return snapshot;
    }

    public void markDegraded() {
        degraded.set(true);
    }

    public void markExpired() {
        current.set(null);
        degraded.set(true);
    }
}
~~~

This pattern illustrates **readiness decisions**. In a real application, a transient renewal error does not necessarily mean the credential has expired; do not equate `degraded=true` with "credential revoked" without evidence. Depending on the use case, you can also store TTL deadlines and allow reading unexpired credentials while new requests are controlled.

Using the holder in the `SecretLeaseContainer` example from section 2:

~~~java
DbCredentialState credentialHolder = new DbCredentialState();

SecretLeaseContainer container = new SecretLeaseContainer(vaultOperations, scheduler);
RequestedSecret requested = RequestedSecret.rotating("database/creds/orders");

container.addLeaseListener(event -> {
    if (!requested.equals(event.getSource())) return;

    if (event instanceof SecretLeaseCreatedEvent created) {
        credentialHolder.accept(created.getSecrets());
    } else if (event instanceof SecretLeaseExpiredEvent) {
        credentialHolder.markExpired();
    }
});

container.addErrorListener((event, error) -> {
    if (requested.equals(event.getSource())) {
        credentialHolder.markDegraded();
    }
});

container.register(requested);
container.afterPropertiesSet();
container.start();

// Consume only after the initial fetch has provided valid data.
// Do not assume start() always succeeds; if it fails, handle fail-fast.
DbCredentialState.DbCredentials initial = credentialHolder.requireCurrent();

// Example: create DataSource/HTTP client from initial once credentials are present.
~~~

**Limitation of this pattern:** The snippet above assumes the initial event has already been processed by the time `requireCurrent()` is checked, which works for demonstrating synchronous startup in a lab but **is not a contract guaranteeing all startup variants are synchronous**. In production, if secret loading occurs asynchronously or involves retries, use a **ready signal** with a timeout/failure guard rather than assuming bean creation succeeded.

### 4.1. Waiting on a Bounded Signal When Synchronous Consumer Startup Is Required

Example at the orchestration layer, using a `CompletableFuture` completed when the **first secret** arrives:

~~~java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<DbCredentialState.DbCredentials> initialSecret =
        new CompletableFuture<>();

// Inside a listener registered before start:
if (event instanceof SecretLeaseCreatedEvent created) {
    credentialHolder.accept(created.getSecrets());
    initialSecret.complete(credentialHolder.requireCurrent());
}

// After starting the container, on a worker/startup step permitted to block:
DbCredentialState.DbCredentials initial = initialSecret.get(
        Duration.ofSeconds(15).toMillis(), TimeUnit.MILLISECONDS);
~~~

This snippet is an **illustrative fragment** depending on existing variables and listeners. Never place `get(...)` inside a callback on the scheduler or event thread itself; doing so risks deadlocking the signal producer. In production, a timeout should lead to fail-fast or readiness=false with managed retries.

### 4.2. Readiness Is Distinct from Bean Creation

An `OrdersService` bean can exist in the Spring context while its dependencies are not yet ready. Only advertise **READY** after:

1. Receiving a valid secret from Vault.
2. Verifying all required fields and data types are present.
3. Creating or updating the consumer with the new secret.
4. Testing required connectivity/transport if applicable.
5. Confirming the consumer is serving with the new credentials.

Do not treat `SecretLeaseCreatedEvent` by itself as proof that the connection pool has been updated successfully.

## 5. The ManagedSecret Pattern for Spring Vault 4.1+

Spring Vault 4.1 adds **`ManagedSecret`** and **`SecretRegistrar`**. `ManagedSecret` links a `RequestedSecret` to a data-consuming callback, helping you avoid low-level manual listener registration in common cases.

Example bean registering a username/password pair into a holder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration(proxyBeanMethods = false)
class ManagedCredentialsConfiguration {

    @Bean
    DbCredentialState dbCredentialState() {
        return new DbCredentialState();
    }

    @Bean
    ManagedSecret ordersCredentials(DbCredentialState state) {
        return ManagedSecret.rotating(
                "database/creds/orders",
                secrets -> secrets.as(UsernamePassword::from)
                        .applyTo((username, password) ->
                                state.accept(
                                        java.util.Map.of(
                                                "username", username,
                                                "password", password.toString()))),
                failure -> state.markDegraded());
    }
}
~~~

`ManagedSecret.rotating(path, secretsConsumer, errorConsumer)` invokes the callback **on initial secret retrieval and on rotation**. The callback gets typed data access via `UsernamePassword::from`; the error callback receives corresponding errors. With `AbstractVaultConfiguration` on Spring Vault 4.1+, `SecretRegistrar` beans are discovered/registered before the container starts.

**Implementation precondition:** `ManagedSecret` was added in **4.1+**. If a project uses 3.x/4.0, use `SecretLeaseContainer` + listeners as in section 2 or upgrade with compatibility testing. Never assume declaring `@Bean ManagedSecret` makes credentials immediately present inside another bean's constructor; callbacks still depend on lifecycle startup and Vault returning the secret.

### 5.1. Why You Should Not Create an Active Pool Inside a ManagedSecret Constructor

Examples in the Spring Vault documentation may wire callbacks directly to Hikari pool setters, yet some DataSources initialize/test connections immediately inside `@Bean`, `afterPropertiesSet`, or `@PostConstruct`. If an active connection pool is built **before credentials are populated**, startup can fail.

Therefore, when using `ManagedSecret` with a complex consumer:

- You can create **configuration objects or holders** early while deferring real connections.
- Ensure managed secrets are registered before the container begins emitting events.
- If a pool requires credentials right in its constructor, construct the pool **after receiving credentials**, via a controlled startup orchestrator/ready signal.
- On rotation, prepare the new pool and verify it before routing traffic.

This approach works well for JDBC, Redis, Kafka, HTTP clients, or any library holding credentials inside a long-lived instance.

## 6. Rotation Does Not Mean the Consumer Has Switched Credentials

Suppose Vault issues dynamic database credentials:

~~~json
{
  "lease_id": "database/creds/orders/<lease-id>",
  "lease_duration": 1800,
  "renewable": true,
  "data": {
    "username": "v-orders-01",
    "password": "<REDACTED>"
  }
}
~~~

After one cycle, Vault may issue a new `v-orders-02` / password pair. The container emits `SecretLeaseRotatedEvent` (a subtype of `SecretLeaseCreatedEvent`); the listener receives the new data. However:

- `HikariDataSource#setUsername` and `setPassword` may change configuration for **new connections**, but already-open connections do not re-authenticate automatically.
- HTTP clients using Basic/Auth headers may have already cached old credentials.
- Active transactions may continue on pre-rotation connections.
- If the old lease expires or is revoked, new connections with the old username/password can be rejected.

Design consumer replacement as a verified operation:

~~~mermaid
flowchart TD
    A[Receive SecretLeaseCreatedEvent / RotatedEvent] --> B[Read new credential]
    B --> C[Validate fields and TTL]
    C --> D[Prepare new consumer / pool]
    D --> E{Test connection succeeded?}
    E -->|Yes| F[Switch traffic to new consumer]
    F --> G[Stop issuing new connections from old pool]
    G --> H[Close old pool by drain deadline]
    E -->|No| I[Keep readiness degraded, alert]
    I --> J[Bounded recovery attempts]
~~~

**Safety note:** avoid immediately marking state "READY" right after storing the new password. State should reflect that the consumer **has actually connected**. Also avoid discarding old consumer state before a recovery path exists if the old lease is still valid; once the lease expires, stop using old credentials.

### 6.1. Minimizing Impact on In-Flight Requests

Applications can use an `AtomicReference<DbClient>` to select the new client for new requests while allowing in-flight requests to complete on the old client within the lease's safe window. You need:

1. A plan to **drain/close** old connections.
2. Buffer time before the old lease expires.
3. Handling for requests using a credential that was revoked.
4. Ordering synchronization when multiple rotations or startup retries happen.

Never run long-blocking JDBC operations on the `SecretLeaseContainer` callback thread. The callback should dispatch update work to a bounded executor and observe the result; a long-blocking callback can delay other renewals.

## 7. @DependsOn, @PostConstruct, SmartLifecycle, and ApplicationReadyEvent

Spring mechanisms are often used for "ordering," yet they solve different problems:

| Mechanism | What Does It Guarantee? | Does It Guarantee Secrets Loaded Successfully? |
| --- | --- | --- |
| Constructor injection | Dependency beans are created first. | **No**; it may just be an empty holder. |
| `@DependsOn` | Enforces bean creation order and some lifecycle relationships. | **Does not itself guarantee** Vault returned the secret or the consumer applied it. |
| `@PostConstruct` / `InitializingBean` | Bean initialization runs after injection. | **No** if the container has not started or Vault failed. |
| `SmartLifecycle` + phase | Controls relative start/stop order among lifecycle beans. | **Not strictly**; you still must verify data events and readiness. |
| `ApplicationReadyEvent` | Spring Boot signals the app has finished startup. | **Insufficient** if secrets failed to load or the consumer is still broken. |
| **Bounded-timeout ready signal with consumer check** | Application itself verifies data and target backend work. | **Yes, within the scope of conditions you check**. |

With `SmartLifecycle`, beans with lower phases generally start first. However, do not rely solely on library default phases; verify the version and when `SecretLeaseContainer` emits events. Events may fire on the start thread or via the scheduler. Startup orchestration should therefore rely on **credentials having been received and applied**, not an assumed bean creation order.

For applications using `AbstractVaultConfiguration`, Spring Vault may start the container early to satisfy property sources/consumers needing secrets during bean initialization. For **Spring Boot + Spring Cloud Vault**, check auto-configuration instead of creating a second container. Having two containers manage the same path causes multiple leases, duplicate renew/revoke tasks, and hard-to-control events.

## 8. When Initial Secret Fetch Fails: Fail-Fast or Degraded?

If Vault returns 403, 404, or is temporarily unreachable during initial secret retrieval, an explicit decision per application requirements is needed:

| Service Type | Behavior Before Secret Arrives |
| --- | --- |
| Service where every API depends on the database | May fail startup or report readiness=false until secret is retrieved and connection succeeds. |
| Service with one Vault-dependent feature | Keep that feature unavailable without blocking unrelated features if safe. |
| Scheduled job | Do not accept new jobs until valid secrets exist; retry with bounded backoff. |
| Previously had credentials, renewal just failed | Evaluate remaining TTL and lease state before deciding if still usable. |

Event examples:

- `SecretLeaseCreatedEvent`: secret retrieved; proceed to verify the consumer.
- `SecretNotFoundEvent`: secret not found at the path; may need to verify mount/path.
- `SecretLeaseErrorEvent` or `LeaseErrorListener`: exception querying Vault or interacting with the lease.
- `SecretLeaseExpiredEvent`: container detected lease expiration; may be observed **late** compared to real expiration due to scheduling.

Never fabricate dummy usernames/passwords or fall back to a Vault root token just to make startup "succeed." That hides authorization bugs and introduces security risk.

### 8.1. Recovering After the Session Token Changes

The Vault token owning a lease can expire or be revoked, cascading to associated leases. After `SessionManager` logs back in, the application may need to re-request dynamic secrets and update consumers rather than keeping credentials from the old session.

Spring Vault can link authentication notifications to secret management via `SecretLeaseContainer.getAuthenticationListener()` and `getAuthenticationErrorListener()` (depending on version configuration). When applying this, test that re-login actually results in re-acquiring secrets and updating consumers properly.

**Session token renewal** and **dynamic secret lease renewal** are two separate lifecycles. Extending a token's life does not automatically renew database credentials, and remaining credential TTL does not guarantee its owning token remains valid after revocation.

## 9. Observing Registration Order and Readiness Without Leaking Secrets

Some startup failures appear only for a few seconds. Add metrics/tracing at key checkpoints:

| Event / Metric | Example Safe Data |
| --- | --- |
| Secret registration | Controlled logical path, ROTATE/RENEW mode, timestamp. |
| Container start | Start timestamp, registration count. |
| First secret acquired | Duration from start to event, valid parse status. |
| Consumer applied | Duration from secret event to successful probe connection. |
| Rotation applied | Successful rotation count, pool switch duration. |
| Lease error / expired | Exception type, count, readiness status. |

**Never write** dynamic `username`, `password`, full `lease_id`, `client_token`, SecretID, cloud JWT, or full Vault JSON responses to logs. Metric tags must have low cardinality; never use lease IDs or usernames as tags.

When investigating "container started but service cannot connect to database," check in order: when listeners were registered, when registration occurred, whether `SecretLeaseCreatedEvent` was received, whether the consumer applied credentials, and whether readiness updated accurately.

## 10. Integration Testing Initialization Order

Use an isolated test Vault, a test database, and a workload token with least-privilege ACLs. Never use a root token when testing real auth/lease workflows.

| Test Case | Input Scenario | Expected Behavior |
| --- | --- | --- |
| Listener registered before start | Attach listener, register `RequestedSecret`, start. | Receives initial secret event and consumer has valid credentials. |
| Late listener | Start, register secret while running, attach listener afterward. | May **miss** the initial event; test illustrates the risk, not a design pattern. |
| Consumer created too early | `@PostConstruct` calls `requireCurrent()` while holder is empty. | Controlled fail-fast; never connects with blank values. |
| Consumer waits for readiness | Attach listener before start, wait for event with timeout. | Consumer initializes cleanly once secret and connection are valid. |
| Vault denies secret read | Token lacks `read` on database credential path. | Error listener receives error; readiness=false. |
| Rotation | Lease expires/triggers rotation. | Receives new credentials, builds new pool, consumer serves from new pool. |
| Duplicate registration | Register the same `RequestedSecret` twice in 4.1+. | Only one registration managed; do not expect initial event replay. |
| Session re-login | Old token expires/revoked, auth method logs back in. | Secret re-requested per configured mechanism; consumer stops using old revoked lease. |
| Slow consumer | New pool creation is slow. | Callback does not block long; readiness becomes READY only after probe connection succeeds. |

### 10.1. Testing Ordering with an Event Recorder

In tests, record states **without containing secrets**:

~~~text
listener_registered
secret_registered
container_started
first_secret_received
consumer_initialized
consumer_ready
~~~

Expected ordering:

~~~text
listener_registered < secret_registered <= container_started
container_started <= first_secret_received < consumer_ready
~~~

`consumer_initialized` (creating the wrapper/holder) may happen earlier than `first_secret_received`, but the moment it **starts using real credentials** must occur after valid secrets are applied.

In tests, assert only on recorded event ordering; never log raw payloads as evidence.

## 11. Self-Assessment Exercises

**Question 1.** A JDBC bean reads username/password from a holder inside `@PostConstruct`, while `SecretLeaseContainer` only starts after the Spring context finishes instantiating singletons. Why does this fail?

**Answer:** `@PostConstruct` can run **before** the container's `SmartLifecycle.start()`. The holder has not received `SecretLeaseCreatedEvent` yet and thus has no credentials. Defer connection creation or ensure an early secret-fetch pipeline with readiness checks.

**Question 2.** If `container.register(requested)` was called while the container was already running, and `addLeaseListener` was attached afterward, is the listener guaranteed to receive the initial secret?

**Answer:** No. The container may have already fetched the secret and emitted the event before the listener was attached; Spring Vault does not guarantee replaying the initial payload once a registration is active. Always attach listeners **before** registering/starting.

**Question 3.** `SecretLeaseRotatedEvent` was emitted, yet the Hikari pool still uses the old password. Is rotation complete?

**Answer:** The container fetched the new secret, but **the consumer has not finished switching credentials**. You must build/verify the new pool, switch traffic, and drain/close the old pool within lease limits.

**Question 4.** `@DependsOn("secretLeaseContainer")` is placed on the consumer bean. Can readiness checks be skipped?

**Answer:** No. `@DependsOn` controls Spring bean initialization order; it does not verify that Vault requests succeeded or that the connection pool is using new credentials.

**Question 5.** Re-registering the same `RequestedSecret` after the container is already running—will it automatically replay `SecretLeaseCreatedEvent` for a new consumer?

**Answer:** Never assume so. The 4.1 API manages duplicate registrations as a single registration and does not replay the initial payload. New consumers should read snapshots from a state holder or be orchestrated to receive new secrets cleanly.

**Question 6.** When should `ManagedSecret` be used instead of manual listener registration?

**Answer:** When using Spring Vault 4.1+ and wanting to bind secret rotation directly to a credential-receiving callback. You still must ensure consuming beans do not use credentials before the first callback runs.

**Question 7.** If the initial secret cannot be read because Vault returns 503, should a dummy database password be generated so startup reports READY?

**Answer:** No. 503 is a transient failure requiring retry/backoff or fail-fast/degraded handling per system requirements. Readiness is READY only after real secrets are received and the consumer works.

## 12. Key Takeaways and Reference Sources

- **Proper order:** create consumer state → attach listeners → register `RequestedSecret` → start container → wait for first secret → apply to consumer → advertise readiness.
- **Start activates retrieval:** merely instantiating `SecretLeaseContainer` or `RequestedSecret` does not mean Vault has issued credentials.
- **Late listeners can miss events**; re-registering an already-active secret does not replay the initial payload under the 4.1+ contract.
- **`@PostConstruct` and `@DependsOn` do not solve all races** because bean initialization and external secret fetching follow separate lifecycles.
- **`ManagedSecret` 4.1+** simplifies callback registration, but does not automatically guarantee the connection pool is initialized and working.
- **Rotation completes at the application level only** when the consumer genuinely uses the new credentials; manage existing pools/connections carefully.
- **Readiness is conditional**, while fetch/renew/rotation errors must be observed and recovered without exposing secrets.

Official documentation:

1. [Spring Vault – Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): lifecycle, listener order, ManagedSecret, and consumer initialization.
2. [Spring Vault – SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): `register`, `start`, lease management.
3. [Spring Vault – SecretsRegistry Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretsRegistry.html): registration and non-replay of initial events.
4. [Spring Vault – ManagedSecret Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html): secret and error callbacks.
5. [Spring Vault – SecretLeaseCreatedEvent Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/SecretLeaseCreatedEvent.html): `getSecrets()` payload.
6. [HashiCorp Vault – Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): lease TTL and server interaction.

By controlling **when registration happens**, **when secrets arrive**, and **when consumers are truly ready**, a Spring Vault application avoids premature initialization errors, missed initial events, and stale credentials after rotation.
