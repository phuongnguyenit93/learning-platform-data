# ManagedSecret and Version-Based Rotation Management Choices

## 1. Practical Problem and Learning Objectives

A Spring Boot application typically fetches secrets from HashiCorp Vault via `VaultTemplate` or `VaultOperations`. Obtaining a password, token, or certificate at startup **is not enough**: a secret can exceed its TTL, be revoked, or be reissued while the app is still running. If the app keeps using stale credentials, failures may surface only on the next JDBC connection attempt or when a new TLS handshake occurs.

In the **Upgrade and Compatibility** chapter of the **SPRING_VAULT** module, **ManagedSecret and Version-Based Rotation Management Choices** answers three questions:

1. What is `ManagedSecret`, which version introduced it, and how does it differ from `SecretLeaseContainer`?
2. For the Spring Vault/Spring Cloud Vault version in use, which API should manage **renewal** or **rotation**?
3. When a secret changes, how do you ensure the **secret consumer** such as HikariCP actually uses the new credential rather than merely updating an in-memory variable?

**Key compatibility milestone:** Spring Vault **4.1** (released June 2026) introduces `ManagedSecret` and `ManagedCertificate` to simplify dynamic secret management. Earlier Spring Vault lines already provided `SecretLeaseContainer` and `RequestedSecret` for renewal/rotation, yet 3.x/4.0 projects cannot assume the 4.1 `ManagedSecret` API exists.

This lesson presents Java examples, version selection tables, an upgrade workflow, common pitfalls, integration tests, and policy/workload-based operations. There is no additional `SPECIAL_NOTE` for this lesson.

## 2. Four Concepts Commonly Confused

### 2.1. Read Once, Renew Lease, and Rotate Secret Are Three Distinct Actions

| Approach | Typical Operation | Outcome | Risk When Misapplied |
| --- | --- | --- | --- |
| **Read once** | `vaultOperations.read("database/creds/orders-ro")` | Obtains credentials and lease at that point in time | No renewal or replacement when expired |
| **Renew lease** | Extend an existing lease before TTL | Keeps the current credential valid longer | Cannot renew indefinitely; bounded by permissions, max TTL, and secret type |
| **Rotate secret** | Request **new credentials** when old ones expire or per policy | Yields a new credential generation and new lease | Consumer must accept and apply new values; can disrupt connections |
| **Update KV v2 config** | Write a new secret version | Increments KV `version` | Does not create a lease or emit automatic rotation events |

**Renew** and **rotate** are not the same operation. For leased dynamic database secrets, the manager can **renew first** and only **rotate when the lease can no longer be kept** under the chosen mode. For non-leased secrets, do not assume an equivalent Vault renewal flow exists.

### 2.2. Separating Four Lifecycles

~~~mermaid
flowchart TD
    A[Workload identity: Kubernetes/JWT/AppRole] --> B[Vault auth token]
    B --> C[Vault Database secrets engine]
    C --> D[Leased DB credential]
    D --> E[Spring Vault lease manager]
    E --> F[Consumer: JDBC connection pool]
    G[KV v2 version] --> H[Versioned static config]
    I[PKI certificate validity] --> J[Separate TLS certificate rotation]
    K[Transit key version] --> L[Separate cryptographic key management]
~~~

- **Vault authentication token** lets the workload call Vault; it has its own TTL, policies, and renew/re-login rules.
- **Dynamic secret lease** tracks how long Vault manages a credential; the lease may be tied to the auth token that created it.
- **Connection pool** holds already-open JDBC connections. It does not automatically swap username/password just because Vault issued a new lease.
- **KV version, Transit key version, and X.509 certificate validity** are distinct mechanisms, not database credential leases.

Specifically, when the parent auth token expires or is revoked, leases issued under that session can be affected. A secret-rotation design must account for **session lifecycle**, not just the lease TTL clock.

## 3. Architecture of SecretLeaseContainer and ManagedSecret

### 3.1. SecretLeaseContainer Is the Foundational Orchestrator

`SecretLeaseContainer` is the Spring Vault component that manages `RequestedSecret` instances. It can:

- Read secrets when the container starts.
- Renew leases before the expiry threshold when renewable.
- In rotating mode, request new secrets once a lease is deemed expired.
- Publish events such as `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, `AfterSecretLeaseRenewedEvent`, `SecretLeaseExpiredEvent`, and `SecretLeaseErrorEvent`.
- Run background tasks via Spring's scheduler and lifecycle hooks.

It is neither a JDBC driver nor aware of how to swap pools. Applications need **listeners** or a higher-level abstraction to deliver new secrets to consumers.

### 3.2. What Does ManagedSecret Add in Spring Vault 4.1+?

`ManagedSecret` resides in `org.springframework.vault.core.lease` and implements `SecretRegistrar`. It declares **secret path + secret handler + error handler**. Once registered with `SecretsRegistry`/the container, `ManagedSecret` listens to lease events and invokes callbacks on initial acquisition or post-rotation replacement.

**Its main role is reducing listener boilerplate**, not changing Vault semantics. You must still verify TTLs, renewals, secret payloads, policies, network failures, and consumer updates.

~~~mermaid
sequenceDiagram
    autonumber
    participant Spring as Spring Context
    participant M as ManagedSecret
    participant C as SecretLeaseContainer
    participant V as Vault
    participant P as Pool Rotation Coordinator

    Spring->>M: Create ManagedSecret bean
    Spring->>C: Register SecretRegistrar before startup
    C->>V: GET database/creds/orders-ro
    V-->>C: username/password + lease
    C-->>M: Secret obtained event
    M->>P: Callback with initial credentials
    Note over C,V: Renew lease if possible
    C->>V: Renew lease before TTL
    V-->>C: Updated TTL
    Note over C,P: Renewal does not mean new credentials
    C->>V: Request new credentials when rotation needed
    V-->>C: New credential generation
    C-->>M: Rotation event
    M->>P: Callback with new credentials
    P->>P: Stage, verify, switch, drain old pool
~~~

### 3.3. ManagedSecret Is Not an Automatic Scheduler for Every Secret Type

Never assume `ManagedSecret` can automatically:

- Receive instant push notifications when someone edits `secret/data/...` in KV v2.
- Work for all Transit/PKI endpoints; e.g., rotating a Transit key does not rotate a username/password.
- Re-authenticate already open JDBC connections.
- Renew a revoked lease or extend beyond max TTL.
- Guarantee callbacks run on an HTTP request thread; callbacks run on lifecycle/scheduler threads.
- Balance transactions or drain traffic across Pods.

Those responsibilities belong to your application design and the specific secret type.

## 4. Version Selection Matrix

Below is a **decision matrix**, not an exhaustive compatibility matrix across all Spring Boot, Spring Framework, Spring Cloud, and JDK versions. Verify exact versions from your project's dependency tree, BOM, and release notes.

| Active Spring Vault Version | Available APIs | Recommendation |
| --- | --- | --- |
| **3.1.x / 3.2.x** | `SecretLeaseContainer`, `RequestedSecret`, lease event listeners | Manage renew/rotation via container; **do not import 4.1 `ManagedSecret`** |
| **4.0.x** | `SecretLeaseContainer` and 4.0 lifecycle APIs | Keep 4.0-compatible implementation; adopt `ManagedSecret` only after upgrading to a supporting line |
| **4.1.x+ with ManagedSecret API** | `ManagedSecret.rotating(...)`, `ManagedSecret.from(...)`, `SecretRegistrar`, `SecretLeaseContainer` | Prefer declarative callbacks for simple cases; use listeners when fine-grained control is required |
| **Spring Cloud Vault auto-configuration** | Cloud Vault-configured property sources and lease lifecycle | Check release train and active beans; never assume every registrar auto-registers across all versions |
| **Manual `VaultOperations` API** | `VaultTemplate.read()`, explicit lease API calls | Valid for custom orchestration; you must explicitly own lease/token lifecycles |

**Do not equate Spring Vault 4.1 with Spring Cloud Vault 4.1:** these are separate projects with distinct release schedules and dependency management. Use a compatible BOM verified by Spring Cloud docs; avoid forcing only one library up if the framework or Cloud Vault still expects older APIs.

### 4.1. Choose by Requirement, Not Version Alone

| Need | Approach |
| --- | --- |
| Single dynamic database credential, simple consumer callback, on Spring Vault 4.1+ | `ManagedSecret.rotating` |
| Renew lease only without automatically requesting a new secret on expiry | `RequestedSecret.renewable` with container; in 4.1+ can use `ManagedSecret.from` in that mode |
| Full control over events, lease metadata, errors, and revocation ordering | `SecretLeaseContainer` + `LeaseListener`/`LeaseErrorListener` |
| Spring Cloud Vault already manages lease/PropertySource | Keep one unified manager; verify consumer update wiring and avoid two managers |
| Static secret read only at startup with rolling deploys on config change | Read once + controlled rollout may be simpler |
| PKI certificate rotation | Consider `CertificateContainer`/`ManagedCertificate` where supported; do not force `ManagedSecret` |

## 5. `ManagedSecret` Example in Spring Vault 4.1+

### 5.1. Expected Payload from Vault Database Engine

Suppose the Database secrets engine defines role `orders-readonly` and the workload holds `read` policy on:

~~~hcl
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}
~~~

Vault can return:

~~~json
{
  "lease_id": "database/creds/orders-readonly/abcd...",
  "lease_duration": 900,
  "renewable": true,
  "data": {
    "username": "v-orders-ro-example",
    "password": "<REDACTED>"
  }
}
~~~

Credentials are redacted here. A new `GET database/creds/orders-readonly` request can **provision a brand-new user and lease**, unlike re-reading a static password.

### 5.2. Declarative Bean Registering a Managed Secret

Java example directly using the Spring Vault **4.1.x** API:

~~~java
package com.example.orders.vault;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration
public class DatabaseSecretConfiguration {

    @Bean
    ManagedSecret ordersDatabaseCredentials(
            PoolRotationCoordinator coordinator) {

        return ManagedSecret.rotating(
                "database/creds/orders-readonly",

                secrets -> secrets.as(UsernamePassword::from)
                        .applyTo((username, password) ->
                                coordinator.acceptNextCredentials(
                                        username, password)),

                failure -> coordinator.onLeaseOrRotationError()
        );
    }
}

/**
 * Application-implemented interface; not part of Spring Vault.
 * Never log or expose passwords in APIs.
 */
interface PoolRotationCoordinator {
    void acceptNextCredentials(
            String username, CharSequence password);

    void onLeaseOrRotationError();
}
~~~

**Key points to understand:**

1. `ManagedSecret.rotating(path, successConsumer, errorConsumer)` is a **4.1+ API**, source-incompatible with lines lacking `ManagedSecret`.
2. `UsernamePassword::from` converts the secret accessor into username/password values while validating required fields.
3. The callback fires on initial acquisition and **when a new secret arrives on rotation**; a successful lease renewal **does not** re-invoke the callback for new credentials.
4. `PoolRotationCoordinator` is **application code**—for instance, creating a new Hikari pool and switching traffic after health checks pass.
5. The error callback reports observable failure state without logging raw exceptions or bodies containing sensitive details.
6. A `ManagedSecret` bean must be **actually registered with `SecretsRegistry` before the container starts**; declaring a `@Bean` alone does not guarantee registration in every Spring Boot setup.

In configurations extending `AbstractVaultConfiguration` per Spring Vault 4.1, registrar beans can be discovered and registered before container startup. For Spring Boot apps using Spring Cloud Vault, verify your release train's auto-configuration and extension points, and **never spin up a second `SecretLeaseContainer` while Cloud Vault already manages the same secret**.

### 5.3. Choosing `renewable` Mode Instead of `rotating`

Not every application wants a brand-new database account when a lease expires. When business logic requires keeping the same account within its allowed lifetime without **automatically issuing a new account**, use `RequestedSecret.renewable(path)`.

In the 4.1+ API:

~~~java
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.domain.RequestedSecret;

ManagedSecret managed = ManagedSecret.from(
        RequestedSecret.renewable("database/creds/orders-readonly"),
        secrets -> {
            // Callback receives the initial secret when acquired by the container.
            // Application defines how the secret is used.
            String username = secrets.getRequiredString("username");
            onInitialCredential(username);
        },
        failure -> notifyLifecycleFailure()
);
~~~

`onInitialCredential` and `notifyLifecycleFailure` are illustrative application helpers, not Spring Vault APIs. With `renewable`, the manager renews the lease when permitted, yet **does not automatically request a new secret upon expiry** like `rotating` mode. Once max TTL is reached, you must have an explicit recovery policy.

**Never treat `renewable` mode as a promise that a lease lives forever**: Vault ultimately governs renewability and max TTL, and a revoked token or expired session can invalidate the lease.

## 6. On Older Lines: `SecretLeaseContainer` and Direct Listeners

If your app runs Spring Vault **3.x or 4.0**, stick to the mechanism supported by that version rather than trying to import `ManagedSecret`.

Java example (standalone container-level lifecycle pattern for a test Vault):

~~~java
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;

ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
scheduler.setPoolSize(2);
scheduler.initialize();

SecretLeaseContainer container =
        new SecretLeaseContainer(vaultOperations, scheduler);

RequestedSecret requested = container.requestRotatingSecret(
        "database/creds/orders-readonly");

container.addLeaseListener(new LeaseListenerAdapter() {
    @Override
    public void onLeaseEvent(SecretLeaseEvent event) {
        if (!requested.equals(event.getSource())) {
            return;
        }

        // SecretLeaseRotatedEvent subclasses CreatedEvent,
        // so it receives both initial and rotated values.
        if (event instanceof SecretLeaseCreatedEvent created) {
            var fields = created.getSecrets();
            Object username = fields.get("username");
            Object password = fields.get("password");

            if (!(username instanceof String user)
                    || !(password instanceof String pass)) {
                signalInvalidSecretStructure();
                return;
            }

            enqueuePoolRotation(user, pass);
        }
    }
});

container.afterPropertiesSet();
container.start();

// At fixture lifecycle end:
// container.destroy(); scheduler.shutdown();
~~~

`signalInvalidSecretStructure` and `enqueuePoolRotation` are application pseudo-helpers, not Spring Vault APIs. This example targets **Java 17+** for `instanceof` pattern matching; on older Java baselines, use traditional casts.

**Ordering matters:** register secrets and listeners **before calling `start()`** so you never miss the initial secret event. Inside a Spring context, let framework lifecycle/auto-configuration manage the bean rather than calling `afterPropertiesSet()` and `start()` a second time on an auto-started container.

`SecretLeaseContainer.stop()` stops renewals and rotation, which is not always equivalent to `destroy()`'s full container cleanup. Test in a lab whether old leases are revoked as intended, avoiding cleanup sequences that leave a connection pool serving traffic with a revoked account.

### 6.1. When Should You Keep Listeners Instead of Upgrading the Abstraction?

Keep listeners when you need:

- Custom handling of `AfterSecretLeaseRenewedEvent` for renewal metrics and logic.
- Distinct handling of `SecretLeaseCreatedEvent`, `SecretLeaseRotatedEvent`, `SecretLeaseExpiredEvent`, and errors.
- Fine-grained control over pool drain ordering, revocation, rollback, notifications, and application checkpoints.
- Compatibility with older Spring Vault lines or codebases whose lifecycle is already thoroughly tested.

`ManagedSecret` does not eliminate those detailed requirements; it simply reduces callback wiring boilerplate when your use case fits.

## 7. SecretLeaseContainer Lifecycle: Renew, Rotate, and Late Notifications

How it works step by step:

1. Register `RequestedSecret` with a path and mode.
2. When the container starts, it requests the initial secret from Vault and receives the lease and secret.
3. The container schedules renewal based on TTL, expiry threshold, and scheduler settings.
4. If the lease is renewable, it sends renewal requests when due.
5. Once the lease is considered expired and the secret is in rotating mode, the container requests a **new** secret and emits a rotation event.
6. If Vault is unreachable, policy fails, or the secret is missing, the container emits appropriate error/not-found events.

**Vault does not push events to the container when TTL expires.** The container polls/tracks time and calls Vault, so `SecretLeaseExpiredEvent` may fire **after the lease has already expired on the server**.

The Spring Vault 4.1 reference notes a default expiry threshold around **1 minute** and minimum renewal period around **10 seconds**; exact defaults depend on version and configuration. For ultra-short lease TTLs in integration tests, account for the expiry threshold: a lease shorter than the threshold may be treated as nearly expired immediately after issuance. Never hardcode rotation policies from default numbers without checking your project's Javadoc and config.

### 7.1. Distinguishing Renew and Rotate Events

| Event / Concept | Meaning | Typical Action |
| --- | --- | --- |
| `SecretLeaseCreatedEvent` | Initial secret and lease acquired | Initialize consumer generation 1 |
| `AfterSecretLeaseRenewedEvent` | Existing lease renewed | Update TTL metrics; **do not expect new username/password** |
| `SecretLeaseRotatedEvent` | New secret acquired on rotation | Stage new credential generation and switch consumer |
| `SecretLeaseExpiredEvent` | Container detected lease expiration | Stop issuing new connections with old credentials; reconcile |
| `SecretLeaseErrorEvent` | Request/renew/revoke error occurred | Report degraded state, classify, and retry boundedly |
| `SecretNotFoundEvent` | Requested secret was not found | Check path/role/policy without exposing secret data |

A key design question: **if a lease has actually expired before the rotation callback arrives, what will the app do?** Never keep serving traffic blindly regardless of credential validity. Bound credential lifetimes, maintain healthy Pod counts, or use controlled rolling restarts.

## 8. Applying New Credentials to HikariCP: More Than `setUsername`

Spring Vault documentation includes callback snippets like:

~~~java
ManagedSecret.rotating(
    "database/creds/orders-readonly",
    secrets -> secrets.as(UsernamePassword::from)
            .applyTo((user, password) -> {
                dataSource.setUsername(user);
                dataSource.setPassword(password.toString());
            })
);
~~~

This is **an illustration of receiving and passing credentials**, **not a guarantee that every JDBC connection switches accounts immediately**. In HikariCP, open connections stay in the pool and continue serving active transactions. Changing username/password on pool config mainly affects **new** connections, leaving existing connections authenticated as before. Consider concurrency, rollbacks, and how the database enforces revocation.

### 8.1. Safer Pattern: Staging and Pool Switching

~~~mermaid
flowchart TD
    A[Pool A, lease A credentials] --> B[Callback receives lease B secret]
    B --> C[Build separate Pool B]
    C --> D[Verify JDBC TLS, health, least privileges]
    D --> E{Is Pool B healthy?}
    E -- No --> F[Report degraded; do not mark rotation complete]
    E -- Yes --> G[Route new requests to Pool B]
    G --> H[Drain in-flight transactions on Pool A]
    H --> I[Close Pool A]
    I --> J[Revoke/clean up lease A when allowed]
~~~

**Note:** if code only receives `username`/`password` without knowing the old lease ID, it cannot safely decide when to revoke the old lease. Lease revocation must stay with one explicit owner (`SecretLeaseContainer` or a coordinator integrated with it) so two components never renew/revoke the same lease concurrently.

A clean coordinator interface:

~~~java
public interface PoolRotationCoordinator {

    // May be invoked from the secret manager's lifecycle thread.
    // Never log username/password or block the scheduler for long.
    void acceptNextCredentials(String username, CharSequence password);

    // Record metrics/alerts without printing raw HTTP responses or secrets.
    void onLeaseOrRotationError();
}
~~~

A production implementation can enqueue rotation onto a **bounded executor**, build the new pool on a dedicated worker, and switch only after `SELECT 1` and privilege checks succeed. Avoid keeping secret `CharSequence` values in queues longer than necessary; clear buffers where feasible and restrict visibility.

### 8.2. Startup Ordering and Dependencies

`ManagedSecret` requires a started lifecycle container, whereas a `DataSource` may attempt to open a JDBC connection during `@PostConstruct` or `InitializingBean.afterPropertiesSet()`. If the secret has not been acquired yet, startup fails before the callback runs.

Solutions:

- Wire dependencies/lifecycle so consumers open connections only after valid credentials arrive.
- Base readiness probes on a **verified pool generation**, not merely application context startup.
- When secrets are needed before another bean initializes, use framework-supported bootstrap mechanisms rather than hacking `BeanPostProcessor` ordering or introducing circular dependencies.
- Across multi-Pod deployments, use rolling deployments or readiness gates so rotation never drops full service capacity.

## 9. Do Spring Cloud Vault and `PropertySource` Update Consumers Automatically?

Spring Cloud Vault integrates Vault as a Spring Boot property/config source with lease lifecycle mechanisms. Illustrative config:

~~~yaml
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
      database:
        enabled: true
        backend: database
        role: orders-readonly
        username-property: spring.datasource.username
        password-property: spring.datasource.password
~~~

**Verify property syntax and bootstrap behavior against your project's Spring Cloud Vault release train.** This is a conceptual example, not a promise that one configuration works across every Spring Boot/Cloud version.

Even when `LeaseAwareVaultPropertySource` updates properties from a background thread, **already-instantiated beans are not automatically recreated** and HikariCP does not automatically replace all connections. Separate four questions clearly:

- **Did the property in Spring `Environment` change?**
- **Were beans reading that property refreshed/rebound?**
- **Do new JDBC connections use the new credentials?**
- **Were old connections drained or revoked safely?**

Do not bolt on manual `ManagedSecret` and `SecretLeaseContainer` beans if Spring Cloud Vault already owns that lease, unless you intentionally establish single ownership and verify two managers do not compete.

## 10. Upgrading from Listener Code to `ManagedSecret`

Suppose a system runs Spring Vault 3.2 using `SecretLeaseContainer` and listeners to push new credentials to a pool. Moving to Spring Vault 4.1+ **should not be a blind import swap**. Follow a controlled workflow.

### 10.1. Step 1 — Inventory Dependencies and Runtime

Record:

- Java and Spring Boot versions.
- Spring Framework, Spring Vault, Spring Cloud Vault, and Spring Cloud release train/BOM versions.
- HTTP client (JDK/Apache HttpClient), JDBC driver, and HikariCP versions.
- Vault server version, auth method, token TTL, and Database secrets engine plugin.
- Actually used APIs: `SecretLeaseContainer`, `VaultOperations`, property sources, listeners, session manager.
- Current ownership of renew, revoke, rotation, scheduler, and pooling.

A Maven command to **inspect** dependencies in your project environment (not meant to run while reading):

~~~bash
mvn dependency:tree \
  -Dincludes=org.springframework.vault:*,org.springframework.cloud:*
~~~

With Gradle, use `dependencies` or `dependencyInsight` in your project workflow. Never force a Spring Vault version manually while bypassing the BOM.

### 10.2. Step 2 — Choose a Migration Path

| Starting State | Goal | Action |
| --- | --- | --- |
| Complex, battle-tested renew/rotation listener | Preserve correctness | Keep `SecretLeaseContainer` after upgrading versions; verify APIs |
| Listener merely forwards username/password to one consumer | Reduce boilerplate | Move to `ManagedSecret.rotating` on 4.1+ |
| Spring Cloud Vault already owns the lease | Avoid dual managers | Keep auto-config and wire secret consumption via supported extension points |
| Need detailed lease events for auditing | Independent instrumentation | Keep controlled listeners/metrics without double-registering secrets |
| App can restart cleanly on credential change | Simplify operations | Rolling restarts may beat live pool rotation |

### 10.3. Step 3 — Separate Consumer from Lease Manager

Do not let one long callback read Vault, build pools, send alerts, and revoke leases all together. Introduce a boundary like `PoolRotationCoordinator`:

~~~text
Old flow:
SecretLeaseContainer -> LeaseListener -> mutate Hikari settings

New flow:
ManagedSecret / SecretLeaseContainer
       -> credential callback / event adapter
       -> PoolRotationCoordinator
       -> validate -> switch -> drain -> cleanup
~~~

If rollback is needed, swap only the adapter feeding the coordinator rather than rewriting pool lifecycle logic.

### 10.4. Step 4 — Never Let Two Managers Own the Same Lease

Each `RequestedSecret` needs a single clear lifecycle owner. When migrating to `ManagedSecret`, remove legacy registrations or share the registry properly to avoid:

- Calling `database/creds/role` twice and minting duplicate accounts.
- Two schedulers renewing/revoking the same lease.
- Callbacks firing twice and creating duplicate pools.
- Cleanup in one manager revoking credentials actively used by the other.

**Do not rely on registry deduplication of `RequestedSecret` to justify two independent lifecycle systems.** Two separate containers or managers will still create distinct credentials and leases.

### 10.5. Step 5 — Verify Before Rollout

Run mapping unit tests, integration tests against a test Vault Database engine, max TTL tests, token revocation tests, pool load/update tests, rolling deployments, and Vault outage tests. Once all pass, roll out to a small Pod group, monitor credential counts and connection errors, and only then expand.

## 11. Options for Other Secret Types

### 11.1. KV v2: Data Versioning Is Not a Lease Lifecycle

`secret/data/orders/config` carries `version` metadata supporting CAS for concurrent updates. **Changing a KV version does not automatically emit a lease event to `ManagedSecret`.** When dynamic config refresh is needed, options include:

- Framework-managed refreshable property sources supported by your version.
- Polling with caching/ETags or version checks with rate limits.
- Triggering rolling restarts/deployments on config updates.
- Dedicated configuration-distribution event mechanisms.

Never call `database/creds/role` on every incoming HTTP request as a generic refresh trick: that endpoint can **mint a new database user each time**.

### 11.2. Transit: Cryptographic Key Rotation Differs from Credential Rotation

Transit key rotation increments the **key version** inside Vault for new ciphertexts and may require a rewrap job for older ciphertexts. It does not rotate application usernames/passwords and does not share database lease semantics. Therefore, never use `ManagedSecret.rotating("transit/keys/...")` as a substitute for Transit key management.

### 11.3. PKI: `ManagedCertificate` Is a Distinct Abstraction

Spring Vault 4.1 introduces `ManagedCertificate` and `CertificateContainer` to support certificate rotation. An X.509 certificate has a `notAfter` timestamp, not always a renewable Vault lease. Certificate renewal typically means **issuing a fresh certificate** rather than renewing a database lease.

For TLS servers, receiving a new certificate/key also requires:

- Updating the `KeyStore`/SSL bundle via a supported mechanism.
- Reloading the framework's TLS context/listener.
- Verifying new handshakes present the right certificate chain.
- Handling key rotation, CA trust, CRL/OCSP, serial numbers, and revocation per policy.

Never assume a single `ManagedCertificate` bean automatically reconfigures every active TLS socket.

### 11.4. Response Wrapping Tokens and Auth Tokens

Wrapping tokens are typically single-use to unwrap a payload; they are not leased secrets rotated like database accounts. Vault authentication tokens have `SessionManager` and dedicated login/renewal; **never register an auth token as a database secret** and create two competing token managers.

## 12. Common Post-Upgrade Pitfalls and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Cannot resolve symbol ManagedSecret` | Running Spring Vault older than 4.1 or wrong dependency tree | Check actual resolved version, BOM, and imports |
| `ManagedSecret` bean exists but callback never runs | Not registered with registry or container never started | Check lifecycle, `SecretRegistrar`, and Spring configuration |
| First callback arrives too late | Pool opens inside `@PostConstruct` before secret arrives | Fix bean ordering, readiness, and bootstrap timing |
| Callback runs yet JDBC login still fails | Pool did not switch or new connections still use old credentials | Inspect Hikari generation and active/idle connections |
| Rotation mints excessive users | Dual managers, overly short TTL, aggressive retries, or Pod restarts | Audit ownership and default TTLs |
| Renewal succeeds without re-running callback | That is a **lease renewal**, not a new secret | Observe renew events separately; not a bug |
| Lease expires before rotation event | Vault does not push events; scheduler/callback delayed | Tune threshold/TTL, alerts, and failover |
| Auth/renew fails after upgrade | Session manager, policies, max TTL, or behavioral change | Re-test workload authentication |
| 403/404 reading `database/creds` | Wrong policy/mount/role or invalid token | Check auth and paths; never disable TLS |
| Timeout while issuing credentials | Vault may have created the user while response was lost | Reconcile via audit/leases; never retry blindly |
| Rollback fails due to duplicate bean lifecycles | Legacy container still active or conflicting auto-config | Enforce single ownership and follow rollback plan |

**Never treat every exception as a trigger to rotate:** 403 policy failures, 404 wrong mounts, expired tokens, timeouts, and genuine TTL expiry each need different handling. On a timeout after sending `database/creds/...`, Vault may already have provisioned an account; immediate retries can leak extra users.

## 13. Security and Operations While `ManagedSecret` Runs in Background

Automation does not replace core security controls:

1. **Workload identity:** Kubernetes, JWT, or AppRole scoped to the role; never use a root token in apps.
2. **Least-privilege policy:** `read` only on required roles; grant renew/revoke per design and actual endpoints.
3. **TLS:** verify certificate chains and hostnames when Spring Vault calls Vault and when JDBC connects to the database.
4. **No secret logging:** never log `username/password`, tokens, `VaultResponse`, raw error bodies, or HTTP headers.
5. **Single lifecycle owner:** clearly define who logs in, renews tokens, renews/revokes leases, and swaps pools.
6. **Bounded executors:** offload heavy pool work from secret callbacks onto bounded workers without blocking schedulers.
7. **Readiness:** report ready only after the active credential generation passes health checks.
8. **Cleanup:** on Pod drain/shutdown, stop issuing connections, close pools, and clean up leases per ownership rules.
9. **Never hardcode sensitive versions:** check how Spring Vault updates impact APIs, HTTP clients, and auto-configuration.
10. **Never print secret-bearing exceptions:** error callbacks should log standardized error codes, operations, timestamps, and non-sensitive correlation IDs.

In multi-Pod deployments, each Pod can hold its own credentials and leases. Rolling hundreds of Pods at once forces the Vault Database plugin to create and clean up many accounts concurrently, straining DB connection limits and Vault throughput. Cap startup concurrency and monitor active lease counts.

## 14. Metrics and Audit Signals to Guide Rotation Decisions

| Suggested Metric / Event | Meaning |
| --- | --- |
| `vault_managed_secret_initial_total` | Count of initial credential acquisitions |
| `vault_managed_secret_rotated_total` | Count of new credentials received on rotation |
| `vault_lease_renew_success_total` | Count of successful lease renewals |
| `vault_lease_renew_failure_total` | Failed renewals requiring investigation before TTL |
| `vault_managed_secret_errors_total` | Request/callback errors by standardized category |
| `vault_lease_seconds_remaining` | Remaining TTL on active lease |
| `jdbc_pool_generation_switch_total` | Count of switches to a new pool generation |
| `jdbc_pool_rotation_failure_total` | New pool failed initialization or health check |
| `jdbc_pool_active_connections` | Active connections in use |
| `vault_reauth_failure_total` | Vault re-authentication failures after token expiry/revocation |

These are **suggested application metric names**, not metrics emitted automatically by Spring Vault. To avoid high cardinality and leaks, never place tokens, generated usernames, passwords, private keys, certificate private material, or lease IDs into metric labels.

Vault audit logs help correlate `database/creds`, renew/revoke calls, and error timestamps. Also emit application events `STAGED`, `VERIFIED`, `SWITCHED`, `DRAINED`, and `DEGRADED` with non-sensitive correlation IDs. Never rely on app logs alone to assume Vault revoked an account if a revoke request timed out; verify against the backend.

## 15. Integration Testing the Upgrade Path

A proper upgrade strategy tests **runtime behavior**, not just successful compilation.

### 15.1. Baseline Tests

Use isolated test Vault and PostgreSQL instances, a short-TTL `orders-readonly` role with bounded max TTL, a role-scoped read policy, and a test JDBC consumer. Never use production Vault or real credentials.

| Test | Expected Outcome |
| --- | --- |
| **Bean registration** | 4.1+ `ManagedSecret` registers properly and initial callback runs once per secret |
| **Version fallback** | Legacy Spring Vault branch runs via `SecretLeaseContainer` without referencing `ManagedSecret` |
| **Renew existing lease** | Renewal succeeds and updated TTL is observed; not misreported as credential rotation |
| **Rotate credential** | Receives new username/password and builds a new pool generation |
| **Verify and switch** | New pool connects successfully before traffic switches |
| **Drain old pool** | In-flight transactions finish or time out cleanly; old pool closes |
| **Revoke old lease** | New connections with old credentials are rejected per plugin semantics |
| **Lease max TTL** | Cannot renew forever; at max TTL follows rotate/recovery policy |
| **Vault token revoke** | Session manager re-logins if allowed rather than treating old lease renewals as valid |
| **403/404** | Classifies auth/role/path errors without infinite retries |
| **Network timeout on issue** | No unbounded credential-minting loop; reconciles cleanly |
| **Two managers** | Startup validation/config prevents duplicate ownership registration |
| **Startup ordering** | Credential-dependent beans activate only after callback/readiness |
| **Rolling deployment** | Mixed old/new Pods operate within SLA without excessive disruption |

### 15.2. Example `ManagedSecret` Callback Test

For **unit tests** without Vault, test your coordinator via an application-defined event/callback abstraction rather than forcing `ManagedSecret` to run a real scheduler inside unit tests.

Illustrative pool-rotation test (JUnit 5 + AssertJ, pseudocode with test fixture):

~~~java
@Test
void acceptsNewCredentialOnlyAfterPoolHealthCheck() {
    coordinator.acceptNextCredentials("user-v2", "test-password-v2");

    // fixture waits for bounded rotation task to finish
    fixture.awaitRotationCompleted();

    assertThat(fixture.activePoolGeneration()).isEqualTo(2);
    assertThat(fixture.newPoolPassedHealthCheck()).isTrue();
    assertThat(fixture.oldPoolIsDraining()).isTrue();
}

@Test
void doesNotSwitchPoolIfNewCredentialsFail() {
    fixture.failNextJdbcLogin();

    coordinator.acceptNextCredentials("bad-user", "bad-password");
    fixture.awaitRotationAttempt();

    assertThat(fixture.activePoolGeneration()).isEqualTo(1);
    assertThat(fixture.healthStatus()).isEqualTo("DEGRADED");
}
~~~

`fixture` and coordinator methods represent **project-provided test scaffolding**, not standalone runnable code. Real integration tests must boot a context with a registered `ManagedSecret`, Vault Database engine, and PostgreSQL to verify initial/rotation callbacks, SQL grants, and lease behavior.

### 15.3. Version-Specific Testing

In CI, you can run two test suites:

- **Legacy branch:** built with the older dependency/BOM, testing `SecretLeaseContainer` event listeners and live operations.
- **4.1+ branch:** built with the supported BOM/version, testing `ManagedSecret` registration, callbacks, lifecycle, and startup ordering.

Do not try to compile source referencing `ManagedSecret` against a 3.2 classpath. You can isolate adapter modules, profiles, or upgrade branches, provided **each build uses one consistent dependency set**.

## 16. Hands-On Exercise: Choosing and Upgrading Credential Management

**Scenario:** `orders-api` uses Spring Vault to read `database/creds/orders-readonly` for PostgreSQL, with HikariCP on each Pod. The project currently runs Spring Vault 3.2 with listeners and is evaluating an upgrade to Spring Vault 4.1+.

Perform in a test environment:

1. Inventory Spring Boot/Cloud/Vault, Java, Hikari, auth method, Database plugin, and Vault server versions.
2. Confirm whether the active version **lacks/includes `ManagedSecret`**, and build a decision table for legacy listeners vs. declarative API.
3. Configure a test Vault Database role with a short TTL sufficient for the scheduler, a least-privilege `read` policy on the path, and no root token in the workload.
4. Under 3.2 configuration, run `SecretLeaseContainer` with `requestRotatingSecret`, listening to initial and rotated events.
5. Under 4.1+ configuration, declare `ManagedSecret.rotating` and verify the bean registers with the registry before startup.
6. Build a coordinator that receives new credentials, opens a new pool, verifies JDBC login, and then switches traffic rather than only calling `HikariDataSource.setPassword()`.
7. Verify lease renewal is **not** confused with a new-credential event; test reaching max TTL.
8. Simulate token revocation, Vault timeout during issuance, 403 policy denials, PostgreSQL downtime, and failed health checks on the new pool.
9. Observe rotation, renewal, error, pool generation, and leased connection metrics; confirm logs contain no tokens or passwords.
10. Roll back the adapter in test, ensuring no duplicate lease managers remain and all test leases/DB users are cleaned up.

**Self-Check Questions:**

1. Which Spring Vault line introduced `ManagedSecret`?
2. Why does `ManagedSecret` not completely replace `SecretLeaseContainer`?
3. When `renew` succeeds, do you necessarily receive a new username/password?
4. What is the key difference between `RequestedSecret.renewable` and `RequestedSecret.rotating`?
5. Why does a `ManagedSecret` bean existing not guarantee its callback will run?
6. Why can an updated secret in Spring `Environment` still leave JDBC connections using old credentials?
7. What must happen before revoking the lease of an old connection pool?
8. If the Vault auth token is revoked, what can happen to associated leases?
9. Why shouldn't `ManagedSecret` be used by default to manage KV versioning or Transit key rotation?
10. Which scenarios must be included in integration tests before upgrading production?

## 17. Conclusion

**ManagedSecret** is a high-level abstraction introduced in **Spring Vault 4.1** to declare a managed secret along with callbacks for initial acquisition and rotation. Built atop `SecretLeaseContainer`/`RequestedSecret` and `SecretRegistrar`, it cuts listener boilerplate for fitting use cases, yet **does not replace connection pools, solve all token/lease failures on its own, or turn every secret type into a renewable lease**.

**Version-based choice:** on Spring Vault **3.x/4.0**, stay with `SecretLeaseContainer` and event listeners; on **4.1+**, adopt `ManagedSecret` where registration, callbacks, and lifecycle are supported by your real application setup. Either way, Spring Boot applications still require workload authentication, least-privilege policies, proper startup ordering, TTL validation, single ownership per lease, safe consumer rotation, metrics/auditing, and integration tests before rollout.

### Reference Sources for Version Comparison

- [Spring Vault 4.1 — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): container model, `ManagedSecret`, and TTL tuning.
- [Spring Vault 4.1 — ManagedSecret JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html): `rotating`, `from` factories, and `SecretRegistrar`.
- [Spring Vault 4.1 — SecretLeaseContainer JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): renewal, rotation, registration, and lifecycle.
- [Spring Vault 3.2 — SecretLeaseContainer JavaDoc](https://docs.spring.io/spring-vault/reference/3.2/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): option for legacy lines.
- [Spring Vault 4.1 Generally Available (2026-06-10)](https://spring.io/blog/2026/06/10/spring-vault-4-1-available/): milestone introducing the new APIs.
- [Spring Cloud Vault Documentation](https://docs.spring.io/spring-cloud-vault/reference/): compatibility and auto-configuration per release train.

Code snippets are provided for learning and design purposes; before promoting to production, verify compilation, bean lifecycles, and API contracts against pinned dependencies.
