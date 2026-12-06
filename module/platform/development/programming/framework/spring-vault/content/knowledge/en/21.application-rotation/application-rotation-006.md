# Updating Credentials for a Connection Pool or HTTP Client

## 1. The Problem: Vault Issued New Credentials, Yet the App Still Uses the Old Ones

In the **Application Rotation** chapter of the **SPRING_VAULT** module, a Java application may use `VaultTemplate` to obtain short-lived database accounts, API keys from KV, PKI certificates, or tokens to call another service. HashiCorp Vault manages access policies, TTLs, and secret re-issuance, yet **the application must still update the component actively using the credentials**.

For example: at 10:00, Vault's database secrets engine issues account `v-db-001` to the application with a 30-minute lease. HikariCP uses this account to open 20 JDBC connections. When rotation occurs, Vault issues `v-db-002`; if the application only swaps `username/password` config variables without updating the pool, existing connections remain authenticated as the old account. When Vault revokes `v-db-001`, SQL requests can fail or the pool can fail to create new connections.

A similar situation occurs with HTTP clients: a `RestClient` carrying a fixed `Authorization: Bearer ...` header, an old API key cached in an interceptor, or an mTLS client whose `SSLContext` was built from a KeyStore before the certificate changed. The fact that Vault saved a new value **does not mean** the HTTP client is sending the new value.

After this lesson, you will be able to:

- Distinguish Vault **login tokens**, **dynamic secret leases**, KV static secrets, and TLS certificates used by applications.
- Receive creation/rotation events from `SecretLeaseContainer` or `ManagedSecret` and forward credentials to the right consumer.
- Choose how to swap credentials for a JDBC pool: update credentials for new connections or build a next-generation pool and shift traffic.
- Update HTTP bearer tokens/API keys **per request**; recognize when an HTTP/TLS client must be rebuilt.
- Design an update, verification, old-credential retirement, error-handling, metric, and integration-testing workflow without leaking secrets.

> **Lesson assumptions:** Vault's database secrets engine is mounted at `database/` with role `payments-ro`; the application's KV v2 lives at `kv-app/`. All hostnames, usernames, secret paths, and tokens below are illustrative only. Never put real credentials in source code or logs.

## 2. Selecting the Right Lifecycle and Component to Update

| Credential Type | Example Retrieved from Vault | Lifecycle | Consumer to Update |
|---|---|---|---|
| **Vault client token** | Login via Kubernetes, AppRole, AWS, mTLS | TTL, renew, revoke, and re-login | `VaultTemplate` / Vault HTTP client via `SessionManager` |
| **Dynamic database account** | `database/creds/payments-ro` returns `username/password/lease_id` | Lease, renew, revoke, rotation | JDBC `DataSource`, pool such as HikariCP, transactions using old connections |
| **API key in KV v2** | `kv-app/data/integrations/partner` | Versioned value; **no automatic lease rotation event** | HTTP header/interceptor or external service SDK config |
| **External service bearer token** | Vault KV or dedicated OAuth issuer | `expires_at`, revoke, refresh per issuer | HTTP client calling the external service |
| **Client mTLS certificate** | Vault PKI or KeyStore/Secret volume | Certificate expiry, re-issuance, and revocation | `SSLContext`, `KeyManager`, TLS connection pool |
| **Server truststore/CA** | Trust config for Vault/partner endpoints | CA rotation, new chain | `TrustManager`, SSLContext, and new TLS connections |

**Two distinct pairs to remember:**

1. `LifecycleAwareSessionManager` manages the **Vault client token used to call Vault**. Upon re-login, it does not automatically update the JDBC pool with new database credentials.
2. `SecretLeaseContainer` manages **secrets/leases**. It can re-fetch database username/password, but **does not automatically replace all JDBC connections** already open in the application.

Do not manually attach a static `X-Vault-Token` onto the HTTP client used by `VaultTemplate` when Spring Vault already provides `SessionManager`. The bearer token examples later in this lesson apply to **HTTP clients calling services outside Vault**.

## 3. Safe Update Model: Receive, Prepare, Switch, Retire

Credential rotation is a generational cutover process, not a single string assignment.

~~~mermaid
flowchart TD
    A[Vault issues or updates credential B] --> B[App receives event / reads new version]
    B --> C{Credential valid in syntax and scope?}
    C -- No --> D[Keep error state, alert; do not install broken value]
    C -- Yes --> E[Prepare new pool/client with B]
    E --> F{Probe connection succeeded?}
    F -- No --> G[Do not shift traffic; bounded retry]
    F -- Yes --> H[Route new requests to B]
    H --> I[Let old requests/transactions finish by deadline]
    I --> J[Close generation A connections and revoke A per policy]
    J --> K[Verify metrics, sanitized logs, complete]
~~~

Here **A** is the running credential and **B** is the new credential. The steps must satisfy:

- **Validity:** username/password are present with expected permissions; API tokens have valid format and lifetime; certificates have valid chains/private keys.
- **Consistency:** `username` and `password` belong to the same generation; concurrent threads must never observe `username-B` paired with `password-A`.
- **Smooth cutover:** new requests acquire B, while in-flight requests/transactions finish if credential A is still accepted by the server during transition.
- **Do not retire too early:** verify B genuinely works before revoking A; align overlap duration with TTL and security requirements.
- **Bounded behavior:** if B does not work, do not retain A indefinitely past TTL/retention; stop accepting new work when no valid credentials remain.
- **Observability:** log status and generation via safe IDs/fingerprints; never log secret values or token strings.

### Why Is an Overlap Window Needed?

Imagine transaction T1 using an already-open connection with account A, while T2 just acquired a connection using B. If A is revoked immediately before T1 commits, T1's behavior depends on the database and how users/sessions are revoked, and T1 may fail even though the pool was updated. Therefore, **lifecycle safety requires coordinating when B is issued and when A is revoked**; `softEvictConnections()` does not promise to finish all old transactions instantaneously.

For compromised credentials, security may mandate **immediate revocation**, accepting disruption to old requests. For scheduled rotation, using a brief overlap and deadline-bounded draining reduces errors. Exact policy depends on the system and access controls.

## 4. Receiving New Credentials from Spring Vault

### 4.1. SecretLeaseContainer and Events

`SecretLeaseContainer` manages leased secrets. It has two modes worth distinguishing:

| Mode | Behavior | Best Fit |
|---|---|---|
| `requestRenewableSecret(path)` | Fetches secret and prefers renewing the lease while permitted | Secrets that must keep the same credential across multiple renewal cycles |
| `requestRotatingSecret(path)` | Fetches secret, renews while possible, **fetches a new secret when lease requires rotation** | Database credentials intended to be replaced across lease lifecycles |

Useful events:

- `SecretLeaseCreatedEvent`: first receipt of secret data; **`SecretLeaseRotatedEvent` extends this class**, so an `instanceof SecretLeaseCreatedEvent` check also receives credentials after rotation.
- `AfterSecretLeaseRenewedEvent`: **lease renewal** succeeded; normally no need to change username/password if secret data did not change.
- `SecretLeaseExpiredEvent`: lease is considered expired; inspect which credential consumers are using and potentially stop issuing new connections.
- `SecretNotFoundEvent` / `SecretLeaseErrorEvent`: failed to retrieve data or Vault/network error; never treat this as valid empty credentials.

Vault **does not push events directly** to the JVM. The container actively calls Vault and schedules work by TTL. Expiration events can arrive **after actual expiration**, so never rely solely on events to permit using overdue credentials.

Example wiring events into a dedicated pool-coordination layer:

~~~java
import java.util.Map;

import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

public final class DatabaseLeaseRegistration {

    // This class is an adapter; PoolRotationCoordinator is implemented by the app.
    public static void register(
            SecretLeaseContainer container,
            PoolRotationCoordinator coordinator) {

        RequestedSecret target =
                container.requestRotatingSecret("database/creds/payments-ro");

        // Register before container.start() so the initial event is not missed.
        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!target.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseCreatedEvent created) {
                    Map<String, Object> values = created.getSecrets();
                    Object username = values.get("username");
                    Object password = values.get("password");

                    if (username instanceof String user
                            && password instanceof String pass
                            && !user.isBlank() && !pass.isBlank()) {
                        // Offload work to a separate bounded worker.
                        coordinator.enqueueRotation(user, pass);
                    } else {
                        coordinator.reportMissingFields();
                    }
                } else if (event instanceof SecretLeaseExpiredEvent) {
                    coordinator.reportLeaseExpired();
                }
            }

            @Override
            public void onLeaseError(
                    SecretLeaseEvent event, Exception exception) {
                if (target.equals(event.getSource())) {
                    coordinator.reportVaultError(
                            exception.getClass().getSimpleName());
                }
            }
        });
    }

    public interface PoolRotationCoordinator {
        void enqueueRotation(String username, String password);
        void reportMissingFields();
        void reportLeaseExpired();
        void reportVaultError(String errorType);
    }
}
~~~

This example intentionally **does not** create pools inside the callback, because the callback can execute on the startup thread or Spring Vault's lease worker thread. `enqueueRotation` must use a **bounded** queue, execute sequentially by generation, and bound retries. Never write the secrets `Map`, `password`, or `exception.getMessage()` to logs. If running on Java below 17, replace `instanceof` pattern matching with standard casts.

In self-managed Spring Vault Core setups, construct `SecretLeaseContainer` with `VaultOperations` and `TaskScheduler`, register listeners, and call `afterPropertiesSet()`/`start()` per lifecycle. In Spring Cloud Vault, prefer integrating with the framework-managed container/leases; **do not instantiate a second container** unnecessarily renewing the same secret.

### 4.2. ManagedSecret (Spring Vault 4.1+)

Spring Vault 4.1 adds `ManagedSecret` to declare callbacks receiving new credentials without manually handling every event. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.lease.ManagedSecret;
import org.springframework.vault.core.lease.ManagedSecret.UsernamePassword;

@Configuration(proxyBeanMethods = false)
class DatabaseCredentialConfiguration {

    @Bean
    ManagedSecret paymentsDatabaseCredentials(
            DatabaseLeaseRegistration.PoolRotationCoordinator coordinator) {

        return ManagedSecret.rotating(
                "database/creds/payments-ro",
                secrets -> secrets.as(UsernamePassword::from)
                        .applyTo((username, password) ->
                                coordinator.enqueueRotation(
                                        username, password.toString())),
                error -> coordinator.reportVaultError(
                        error.getClass().getSimpleName()));
    }
}
~~~

`ManagedSecret` registers via `SecretRegistrar`/`SecretsRegistry`, typically integrated through Spring Vault's lease-management configuration. A `@Bean ManagedSecret` **only works when actually registered with the container** under the right lifecycle; verify auto-configuration and your dependency version. The callback fires on initial credential arrival and on rotation; pool handling remains the application's responsibility.

> **Startup order warning:** components such as Spring Data JPA, Flyway, and Hibernate may need a DataSource immediately during initialization. If credentials arrive only after `SecretLeaseContainer.start()`, design dependency ordering or bootstrap controls so they do not open connections before valid credentials exist.

### 4.3. Static KV Does Not Emit Lease Rotations on New Versions

With KV v2, calling:

~~~java
var kv = vaultTemplate.opsForVersionedKeyValue("kv-app");
var response = kv.get("integrations/partner");
~~~

reads the **current value at request time**. An operator writing a new KV version **does not automatically notify** HTTP clients already holding an old API key. If the system needs runtime updates, design one of the following: bounded polling comparing versions/metadata, trusted webhooks/notifications emitted by an orchestrator, controlled refresh actions, or Pod rollouts. Always verify the update source and avoid aggressive polling that overloads Vault.

## 5. Connection Pools: What Happens When Username/Password Change?

A JDBC pool stores and reuses **physical connections** already authenticated against the database. After changing username/password, three states coexist:

1. **In-use** connections opened with credential A; they may hold uncommitted transactions.
2. **Idle** connections also opened with A, still sitting in the pool.
3. **Newly opened** connections will use credential B **only if the pool has been configured to use B**.

Therefore, updating a variable in Spring `Environment` or changing `spring.datasource.password` does not automatically refresh already-created physical connections. `@Value` fields in beans or one-time DataSource properties also do not automatically react to every Vault update.

### 5.1. Two Common Strategies

| Strategy | Implementation | Benefits | Limitations |
|---|---|---|---|
| **Update credentials on the running pool** | Apply new username/password for subsequent connections and call `softEvictConnections()` | Fewer objects to manage, potentially fast | Depends on HikariCP/driver mode; updating two fields may lack atomicity; in-use connections still hold A |
| **Create generation B pool and swap reference/routing** | Create pool B, probe connection, shift new checkouts, wait/drain pool A | Ideal when atomic credential-pair swaps and generation isolation are needed | Requires managing transactions, in-flight ref counts, deadlines, and closing old pools |

For high-uptime services, **generational pools** are usually easier to reason about when replacing both username and password or JDBC URL/TLS settings. Either way, plan for active connections and when the database invalidates the old account.

### 5.2. HikariCP: Updating for New Connections and Soft Eviction

HikariCP exposes `HikariConfigMXBean` to adjust certain runtime properties and `HikariPoolMXBean.softEvictConnections()` to flag connections for removal from the pool.

The snippet below illustrates controlling a **pool already verified to support runtime username/password updates**, combined with a maintenance window or checkout gating while updating both fields:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariConfigMXBean;

public final class HikariInPlaceRotation {

    public static void changeCredentialsForNewConnections(
            HikariDataSource pool, String username, String password) {

        HikariConfigMXBean config = pool.getHikariConfigMXBean();
        config.setUsername(username);
        config.setPassword(password);

        // Idle connections are evicted; in-use connections are marked
        // for removal upon return to the pool, depending on connection state.
        pool.getHikariPoolMXBean().softEvictConnections();
    }
}
~~~

**Four limitations you must understand before applying this:**

1. Under HikariCP's contract, changing `username/password` at runtime **only affects newly opened connections**; connections already authenticated as A do not become B.
2. Runtime mutability targets **`DataSource`-based configuration**. If the pool uses `jdbcUrl`/driver-class mode, do not assume `setUsername()/setPassword()` updates credentials for new connections.
3. Setting `username` and `password` in two separate calls is **not atomic** when multiple threads borrow connections concurrently. You need controlled gating/suspension or a generational pool-swap design. Never enable `suspendPool()` without understanding `allowPoolSuspension` configuration and the risk of threads blocking indefinitely.
4. `softEvictConnections()` removes idle connections, while borrowed connections may continue until returned to the pool. It **does not guarantee no request is still using A** at the moment it is called.

Newer HikariCP versions add support for updating credential pairs via a combined credentials object; use that only when **the API genuinely exists in your project's pinned version** and your driver mode supports it. Never add an API call from a newer version into a Spring Boot codebase pinned to an older Hikari without verifying dependencies.

### 5.3. Solid Alternative: Pool B, Probe, Promote, Drain A

The code below illustrates **building and verifying the new pool**. The `PoolGenerationRouter` interface and `retireAfterDrain` represent a contract the **application must implement** to route DataSource access for requests/transactions, track active connection usage, and close the old pool once drained.

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.time.Duration;
import java.util.function.Supplier;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class PoolGenerationRotator {

    public interface PoolGenerationRouter {
        // Atomically switch new connection borrows to next.
        HikariDataSource promote(HikariDataSource next);

        // Close old only after no transactions/connections from the old
        // generation remain, or once the deadline is handled per policy.
        void retireAfterDrain(HikariDataSource old, Duration deadline);
    }

    private final Supplier<HikariConfig> newBaseConfig;
    private final PoolGenerationRouter router;

    public PoolGenerationRotator(
            Supplier<HikariConfig> newBaseConfig,
            PoolGenerationRouter router) {
        this.newBaseConfig = newBaseConfig;
        this.router = router;
    }

    public void rotate(String username, String password) throws SQLException {
        HikariConfig cfg = newBaseConfig.get(); // Create a FRESH config every time
        cfg.setUsername(username);
        cfg.setPassword(password);

        HikariDataSource candidate = new HikariDataSource(cfg);
        try (Connection connection = candidate.getConnection()) {
            if (!connection.isValid(3)) {
                throw new SQLException("Candidate connection is invalid");
            }
        } catch (SQLException | RuntimeException ex) {
            candidate.close(); // Do not swap pool if B is unverified
            throw ex;
        }

        HikariDataSource previous = router.promote(candidate);
        if (previous != null) {
            router.retireAfterDrain(previous, Duration.ofSeconds(60));
        }
    }
}
~~~

**This code is not a complete DataSource router:** the application must implement `PoolGenerationRouter` with concurrency safety. Merely checking `getActiveConnections()==0` and closing the pool is **insufficient** if a thread has already obtained a reference to pool A but has not yet called `getConnection()`. The router needs locking or reference counting covering in-flight borrows, active transactions holding connections, and requests using the old pool.

Choose a retirement deadline matching real transaction durations. Once past the deadline, enforce an explicit policy: reject new work, cancel hung transactions safely, or raise an incident alert. **Never close pool A immediately after `promote()`** while work may still be using A.

When credentials change alongside database migrations or user policies, verify B has proper query permissions, transaction isolation/schema settings, and DB TLS connectivity; `connection.isValid()` only shows the connection works, **not** that the role is authorized for all business SQL queries.

### 5.4. Ordering Around Lease Expiration and Credential Revocation

An illustrative timeline:

| Time | Vault / Database | Application |
|---|---|---|
| T+0 | Issues A, 30-minute lease | Creates pool A, app Ready |
| T+20 | Lease A still valid | Tracks TTL, renews if permitted |
| T+28 | Prepares cutover if lease is expiring or rotation triggered | Requests B, creates pool B and probes connection |
| T+29 | Both A and B usable if overlap policy allows | New requests use B, A transactions drain |
| T+30 | Lease A expires or Vault/database revokes A | Pool A must retire; monitor old-connection errors |
| T+31 | B continues valid | Application issues connections exclusively from B |

The milestones in this table are conceptual, **not a fixed Spring Vault schedule**. `requestRotatingSecret` may renew A and only request B after the lease expires or can no longer be renewed; designing **proactive overlap before A expires** requires a corresponding early-issuance mechanism for B—never assume the container always emits B before A is revoked.

If a role has a very short TTL or does not support issuing two concurrent credentials, prioritize shortening transaction lifetimes, splitting workers, or choosing an appropriate restart/switch policy. Never assume database user A stays valid after Vault revokes its lease.

## 6. HTTP Clients: Rotating Bearer Tokens or API Keys

For HTTP clients calling a **service outside Vault**, there are two distinct cases:

- If credentials live only in **per-request headers**, you can keep the HTTP client instance and read fresh credentials **on every send**.
- If credentials live in the **TLS handshake or connection factory configuration** (client certificate, private key, truststore), you must rebuild the TLS/client configuration or use a verified hot-reload mechanism.

### 6.1. Reading Bearer Tokens Per Request via a RestClient Interceptor

Instead of building a `RestClient` with a static `defaultHeader("Authorization", "Bearer " + tokenA)`, use a holder supporting atomic updates:

~~~java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

public final class PartnerTokenHolder {

    public record Credential(
            String bearerToken, Instant validUntil, long generation) {}

    private final AtomicReference<Credential> active =
            new AtomicReference<>();

    public void install(Credential candidate) {
        if (candidate == null || candidate.bearerToken() == null
                || candidate.bearerToken().isBlank()
                || candidate.validUntil() == null
                || !candidate.validUntil().isAfter(Instant.now())) {
            throw new IllegalArgumentException("Invalid credential");
        }

        active.updateAndGet(previous -> {
            if (previous != null
                    && candidate.generation() <= previous.generation()) {
                return previous; // Do not overwrite with older event/version
            }
            return candidate;
        });
    }

    public String tokenForRequest() {
        Credential snapshot = active.get();
        if (snapshot == null
                || !snapshot.validUntil().isAfter(
                        Instant.now().plusSeconds(15))) {
            throw new IllegalStateException(
                    "Partner credential unavailable or near expiry");
        }
        return snapshot.bearerToken();
    }
}
~~~

`generation` is a version number **supplied by an authoritative update source or managed in verified order by the application**. Never use arbitrary local machine timestamps to decide which credential is newer when multiple workers/Pods experience clock skew. The `15s` buffer is merely an illustrative margin; real designs must reflect latency, clock skew, and issuer policy. For API keys without TTLs, use an appropriate version/validity model instead of assuming `validUntil` exists.

Declaring the HTTP client for the partner:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerHttpClientConfiguration {

    @Bean
    PartnerTokenHolder partnerTokenHolder() {
        return new PartnerTokenHolder();
    }

    @Bean
    RestClient partnerRestClient(PartnerTokenHolder credentialHolder) {
        return RestClient.builder()
                .baseUrl("https://partner.example.invalid")
                .requestInterceptor((request, body, execution) -> {
                    // Read the active snapshot for THIS specific request.
                    request.getHeaders().setBearerAuth(
                            credentialHolder.tokenForRequest());
                    return execution.execute(request, body);
                })
                .build();
    }
}
~~~

Once `credentialHolder.install(...)` receives token B, HTTP requests **started afterward** carry bearer B without rebuilding `RestClient`. Requests sent earlier may still carry A because their HTTP headers were already constructed; coordinate when A is revoked and how retries behave. Never use this holder to replace how Spring Vault attaches `X-Vault-Token` for `VaultTemplate`.

If the partner expects an API key via a custom header, replace `setBearerAuth(...)` with `request.getHeaders().set("X-API-Key", credentialHolder.tokenForRequest())` after verifying the partner's contract. Never place API keys in URL query strings where proxies/access logs can record them.

### 6.2. Why HTTP 401 Retries Require Care

A request receiving HTTP `401 Unauthorized` might have used an expired bearer token A. However, the application could also be rejected for audience, scope, disabled account, or clock skew; retrying with the same A is usually futile.

Appropriate workflow:

1. Distinguish `401` due to token expiration from `403` due to missing permissions or configuration; inspect issuer, scope, and environment.
2. Only request/read new credentials from an authenticated source; if OAuth refresh is needed, use the issuer's refresh token flow rather than an unrelated Vault login.
3. Retry **at most once or within a strict bound**, after the holder has updated. Automatically replay only safe/idempotent requests or requests carrying an idempotency key and replayable body.
4. If the new credential is still rejected, surface a clear error, apply backoff/circuit breaking, and alert; avoid infinite `401 → refresh → 401` loops.

An HTTP POST payment or Transit/PKI write operation can cause side effects; never replay blindly when the client does not know whether the server already processed the earlier request.

## 7. mTLS HTTP Clients: Reloading SSLContext and Connection Pools

API keys or bearer tokens travel in HTTP headers, whereas **mTLS client certificates** are used during the **TLS handshake**. That is why an interceptor updating `Authorization` does not solve certificate rotation.

Suppose an application's HTTP client calls a partner requiring a client certificate:

1. At startup, the JVM loads a KeyStore containing client certificate A, private key A, and a truststore containing the partner's CA.
2. Apache HttpClient, JDK HttpClient, Reactor Netty, or the corresponding HTTP client builds an `SSLContext`/TLS engine/connection manager from those inputs.
3. The application uses a connection pool where TLS sessions are reused.
4. After Vault PKI issues cert B, the KeyStore file on disk is replaced with B. **The existing HTTP client may still retain SSLContext A and A's TLS connections**.

Therefore, the reliable approach without a verified hot-reload mechanism is:

- Issue B and verify key pair, certificate chain, SAN/EKU, and validity period; ensure the partner **trusts B**.
- Create a **new SSLContext** from B with the appropriate truststore. Never disable certificate verification or hostname verification just to "make it work."
- Build a **new HTTP client/connection manager** using SSLContext B and call a side-effect-free probe endpoint.
- Atomically switch references for **new** requests to client B; allow client A's requests/HTTP streams to finish within a deadline.
- Close client/connection pool A after draining, and only then retire cert A at an administratively approved time.

~~~mermaid
flowchart LR
    C[Vault PKI / certificate B] --> V[Validate cert + key + trust]
    V --> T[SSLContext B]
    T --> N[HTTP client B]
    N --> H{mTLS handshake + health check OK?}
    H -- No --> X[Keep error state, investigate; do not switch]
    H -- Yes --> S[Route new requests to B]
    S --> D[Drain HTTP client A]
    D --> R[Retire A and close pool]
~~~

**Updating a truststore used to verify TLS servers** also requires refreshing the TLS client/SSLContext if the runtime lacks hot-reload support. If only a cert for a downstream service changes, the Vault client token managed by `SessionManager` does not inherently need re-login. Conversely, if **the cert used to authenticate to Vault via cert auth** changes, ensure Spring Vault's next login uses the new TLS client credential and check constraints on renewing the old token.

### 7.1. Spring Vault CertificateContainer

For certificates issued by Vault PKI, Spring Vault provides `CertificateContainer` to manage certificates and re-issuance upon expiry. Not every PKI response has a renewable lease like database secrets; **certificate rotation is usually re-issuance**. Even when the container issues a new certificate, the application must still propagate it to the `SSLContext`/HTTP client or server TLS stack according to its reload strategy.

A PKI-based system may also need to handle OCSP/CRL, trust bundles, intermediate CA rotation, server name verification, and overlap windows. Do not pass `SecretLeaseContainer.requestRotatingSecret("pki/issue/...")` assuming all certificates auto-renew like database credentials; pick the appropriate PKI/certificate lifecycle API.

## 8. Coordinating Spring Cloud Vault, SessionManager, and Consumer Lifecycles

Spring Cloud Vault can inject database credentials into the Spring Environment, for example:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.example.internal:8200
      database:
        enabled: true
        backend: database
        role: payments-ro
        username-property: spring.datasource.username
        password-property: spring.datasource.password
      config:
        lifecycle:
          enabled: true
~~~

This is an **example of binding secrets as properties**, requiring the right starter/dependencies, auth method, and pre-created database role. Spring Cloud Vault integrates with the lease lifecycle, yet **binding credentials to `spring.datasource.*` at startup does not mean the DataSource/Hikari pool automatically updates username/password after every lease rotation**. Spring Cloud Vault documentation also notes limitations on obtaining new credentials and reconfiguring the DataSource once the database role's max lease time is reached.

If the goal is **updating the pool at runtime**, prefer a tested design using `SecretLeaseContainer` or `ManagedSecret`, a pool-coordination layer, and proper readiness checks. Be explicit about choosing between auto-config and manual configuration so two containers do not manage/revoke the same lease.

### 8.1. Vault Client Token Expiration Can Cascade to Leases

A Vault database lease is tied to the **Vault client token that requested the secret**. If the session token is revoked or hits its final expiration limit, dependent leases may be revoked along with it. Therefore:

- `LifecycleAwareSessionManager` handles renewing/re-logging in the **Vault token**.
- `SecretLeaseContainer`/`SessionLeaseContainer` handles **secret leases** and coordinates restarting secret management when a new session is issued.
- The application's `PoolGenerationRotator`/HTTP credential holder handles the **consumers using the credentials**.

`SessionLeaseContainer` provides `getAuthenticationListener()` and `getAuthenticationErrorListener()` to wire into `SessionManager` in corresponding lease-management architectures. Never catch only an `AfterLoginEvent` and assume database credentials and all connections have been refreshed.

### 8.2. Differences Between Dynamic Database Credentials and KV v2

| Action | Database Secrets Engine | KV v2 |
|---|---|---|
| Reading data | `database/creds/<role>` returns username/password pair and lease | `kv-app/data/<path>` returns versioned data |
| Lifetime model | Vault lease TTL, renewable/max TTL, revoke | KV values do not inherently carry database-style renewable leases |
| On expiration | Credential can be revoked in the database | Old versions persist unless deleted/destroyed per KV policy |
| Receiving updates | Lease container renews/rotates or app requests new | Controlled version/metadata polling or notification source |
| Consumer | DataSource/JDBC pool | HTTP headers, caches/configs, downstream SDKs |

When rotating a **static API key in KV v2**, you can read metadata/version and fetch the new value via `VaultTemplate.opsForVersionedKeyValue("kv-app").get("integrations/partner")`, then invoke `PartnerTokenHolder.install(...)` with the verified new generation. **KV v2 does not automatically push events to applications merely because a new write occurred.** If using Spring Environment refresh mechanisms, verify that beans/HTTP clients actually adopt the new value rather than only updating a property source.

## 9. Common Failures When Switching Credentials

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Vault returns credential B, yet JDBC reports `password authentication failed` | Pool still opens new connections with A or uses a driver mode incompatible with runtime updates | Inspect running pool, `DataSource` origin, generation, and connection counts; consider pool B |
| After changing username/password, random SQL requests fail | Non-atomic two-field update; some A connections revoked mid-transaction | Switch by pool generation, synchronize transition window, and drain with deadline |
| After changing password, many idle connections still use A | Pool retains already-authenticated physical connections | `softEvictConnections()` or build a new pool; check old DB session validity |
| Pool B health check passes, yet business queries get `permission denied` | B lacks schema/table/transaction privileges | Test safe role-representative SQL before shifting all traffic |
| `SecretLeaseCreatedEvent` never fires | Container not started, listener registered late, wrong `RequestedSecret` path, or missing Vault permissions | Check container lifecycle, auth policy, registration, and error events |
| Lease expired, yet app still issues connections with A | Relying solely on delayed callbacks or unswitched pool | Track TTL/expiry in consumer, cap usage of A, and fail closed when no valid credential exists |
| HTTP returns 401 after key rotation | Request carried old header, holder un-updated, or token expired | Check data source and per-request interceptor; bounded retry when safe |
| HTTP returns 403 even with valid new token | B has wrong scope/audience/role | Verify issuer/partner permissions; avoid tight retry loops or arbitrary privilege escalation |
| mTLS client still presents cert A | TLS context/connection pool not rebuilt | Create SSLContext/client B and switch by generation; verify partner sees cert B |
| TLS error `PKIX path building failed` | Truststore lacks server's new CA | Update truststore, rebuild TLS client; never disable TLS verification |
| Vault timeout during rotation | Cannot fetch B while A nears TTL expiry | Backoff/jitter, set `degraded` state, adjust readiness and deadline for A |
| New credential overwritten by stale event | Multiple async workers/events updating out of generation order | Serialize updates per path, check version/sequence, and use atomic swaps |
| Rotation succeeds, yet connections/clients leak | Pool A or HTTP connection manager not retired | Track in-flight requests, enforce timeouts, close resources, and monitor generation counts |

Never conflate Vault login token `401/403` errors with database `SQLState 28P01` or partner HTTP `401` errors: the three layers have separate credential sources and remediation paths. Logs should record the **operation phase** such as `lease_fetch`, `pool_candidate_validate`, `pool_promote`, `http_send`, and `tls_handshake` to speed up diagnosis.

## 10. Monitoring and Risk Control

A rotation system must observe both **Vault events** and **consumer behavior**:

| Signal | Meaning |
|---|---|
| `vault_lease_rotate_success_total` / `vault_lease_rotate_fail_total` | Whether new credential generations are being received |
| `pool_candidate_validation_failure_total` | Whether credential B can actually open JDBC connections |
| `pool_generation_active` / `pool_retiring_count` | How many pool generations are active; whether any pool A has not drained |
| HikariCP active/idle/pending connections | Evaluates borrow pressure and availability during rotation |
| DB authentication failures by SQLState | Detects revoked credentials, wrong passwords, or permission issues |
| HTTP 401/403, TLS handshake failures per partner | Detects invalid headers/tokens or certificates |
| Time to credential expiry / remaining lease TTL | Identifies expiration risk before updates complete |
| Requests/transactions still using generation A | Indicates when A can safely be retired |

Never write **passwords, bearer tokens, SecretIDs, private keys, raw Vault lease responses, Authorization headers**, or URLs containing secrets into logs, traces, or metric labels. Instead use bounded labels like `component=database|partner-http`, `phase=prepare|validate|promote|retire`, and `result=ok|error`; generation may be recorded in protected logs, but avoid high-cardinality values as metric labels.

### Readiness and Handling Missing Valid Credentials

If the application has never received credentials or all credentials have expired, endpoints requiring database/partner access should not report Ready. Conversely, liveness should not depend directly on Vault to prevent cascading Pod restarts during a Vault outage. A single `SecretLeaseErrorEvent` does not necessarily mean the service is down if the active pool still uses valid unexpired credentials.

When rotation fails, classify clearly:

- **Transient error:** Vault/network timeout; retry with bounds and backoff, without exceeding A's usable deadline.
- **Config/authorization error:** Vault `403` on database credentials path, wrong role, cert B wrong issuer; fix configuration—tight retries will not help.
- **Consumer error:** Hikari pool B fails to connect, partner rejects cert/token B; roll back shifted traffic only if A is still valid, otherwise block dependent requests.
- **Emergency credential revocation:** prioritize stopping reuse of A even if some requests fail; follow security policy.

## 11. Integration Testing Plan

You cannot prove rotation succeeded merely by mocking `VaultTemplate.read(...)` or asserting that a `password` variable changed. You must verify that **new connections genuinely use B** and generation A connections retire.

### 11.1. Database Pool Tests

Use Vault dev/Testcontainers + a test database (e.g., PostgreSQL) with the database secrets engine and a short-TTL role; isolate each test with its own namespace/role and synthetic data:

1. **Initial issuance:** Vault issues A, `SecretLeaseCreatedEvent` fires, coordinator builds pool A and opens a JDBC connection using A.
2. **Receive credential B:** trigger rotation via TTL/lease timing in the lab or controlled rotate call; verify event B is read and candidate pool B passes connection probing.
3. **Shift traffic:** new requests borrow from pool B; old A connections drain/close once transactions finish. Do not assert solely on config username strings.
4. **Revoke A:** have Vault revoke lease A; verify new borrows no longer use A, queries via B continue working, and pool A eventually closes.
5. **Transient Vault outage:** inject failure when requesting B; verify the app does not install null/blank credentials; monitor readiness as A nears expiration.
6. **B rejected:** configure the test DB role so B lacks required permissions or fails validation; ensure pool B is not promoted and alerts fire.
7. **Concurrency:** drive concurrent requests/transactions while rotating repeatedly; verify no cross-generation username/password mismatches, no connection leaks, and no dropped requests beyond policy.
8. **Pod restart:** verify session token, lease, and pool are recreated with the new Pod's credentials; never serialize old Pod's credential A onto a volume.

### 11.2. HTTP Client Bearer Token Tests

With `MockRestServiceServer` or MockWebServer, stage two mock responses:

- Install token `fake-A` into the holder; the first request must carry `Authorization: Bearer fake-A`.
- Install token `fake-B` with a higher generation; the second request must carry `Authorization: Bearer fake-B`.
- Attempt to install an older generation; ensure the third request still uses B.
- When `validUntil` has passed or is within the safety margin, the client refuses to send the overdue token.
- If the partner returns `401`, retry only safe requests within bounds; `403` due to scope must not be misinterpreted as "Vault must re-login."

For mTLS, MockRestServiceServer **does not exercise TLS handshakes** because HTTP is mocked in-JVM. Use an HTTPS test server requiring client certificates to verify real switching from cert A to cert B, including certificate chains and truststores.

### 11.3. Acceptance Criteria

| Condition | Evidence |
|---|---|
| Credential B issued by Vault with right permissions and validity | Redacted lease response and/or Vault audit; no secrets logged |
| Consumer genuinely uses B | New JDBC connection / new HTTP header / new TLS certificate verified |
| A is no longer used past deadline | Pool A closed, in-flight old work finished, no new requests using A |
| Bad credential B causes no bad traffic | Pool/client B rejected before promotion |
| No backward generation overwrites | Concurrency tests, generation/sequence checks monotonic |
| Vault outages do not cause infinite retry loops | Timeout, backoff, metrics, and readiness tests |
| No secret leaks | Logs/traces/CI artifacts contain no tokens/passwords, private keys, or raw responses |

## 12. Operational Checklist

- [ ] Classify credentials clearly: Vault token, dynamic database credential, KV v2 API key, partner bearer token, or mTLS certificate.
- [ ] Identify B's source and lifetime: lease event, KV version, token issuer, or PKI; do not rely on assumed callbacks.
- [ ] Prepare consumer B **before** retiring A; validate with a side-effect-free endpoint/query.
- [ ] For JDBC pools, ensure username/password B belong to the same generation, new connections stop using A, and old transactions drain by deadline.
- [ ] Verify HikariCP mode/version before using runtime setters; if unsure, choose the pool-generation strategy.
- [ ] For HTTP bearer/API keys, read the active credential at **request creation time**; handle token expiry and safe retries.
- [ ] For mTLS, reload KeyStore/truststore, SSLContext, and HTTP connection manager or use a tested hot-reload mechanism.
- [ ] Add serialization/generation guards so delayed callbacks cannot overwrite newer credentials with older ones.
- [ ] Never block Vault/lease callbacks for long, perform heavy I/O, or run unbounded network retries inside callbacks.
- [ ] Ensure both Vault client tokens and secret leases have managed lifecycles; configure re-login/lease restart where appropriate.
- [ ] Emit metrics for errors, TTLs, pool generations, in-flight work, and readiness; log event types without logging secrets.
- [ ] Test against isolated Vault/database/HTTPS servers before rollout; verify TTL/revoke and outage cases.

## 13. Summary

In **SPRING_VAULT**, credential rotation is complete only when **the component consuming the credentials is actually updated**. `VaultTemplate`, `SecretLeaseContainer`, and `ManagedSecret` help applications fetch new secrets/leases; JDBC pools or HTTP clients still require a dedicated mechanism to transition to the new generation.

For databases, updating pool properties usually affects only new connections; building pool B, probing, switching connection routing, and draining A gives stronger control over concurrency and transactions. For HTTP bearer tokens, an interceptor reading tokens per request can suffice; for mTLS clients, refresh the TLS context and connection manager. Always coordinate old-credential revocation timing, verify post-conditions, and protect secrets from logs and metrics.

## References

- Spring Vault Reference — [Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html), covering `SecretLeaseContainer`, `ManagedSecret`, `SessionLeaseContainer`, and `CertificateContainer`.
- Spring Vault API — [`SecretLeaseContainer`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html).
- Spring Vault API — [`ManagedSecret`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.html) and [`ManagedSecret.UsernamePassword`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/ManagedSecret.UsernamePassword.html).
- Spring Vault API — [Lease events](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/event/package-summary.html).
- Spring Cloud Vault Reference — [Secret Backends / Database](https://docs.spring.io/spring-cloud-vault/reference/secret-backends.html).
- HikariCP — [`HikariConfigMXBean` API](https://github.com/brettwooldridge/HikariCP/blob/dev/src/main/java/com/zaxxer/hikari/HikariConfigMXBean.java) and [`HikariPoolMXBean` API](https://github.com/brettwooldridge/HikariCP/blob/dev/src/main/java/com/zaxxer/hikari/HikariPoolMXBean.java).
- Spring Framework Reference — [REST Clients (RestClient)](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).
- HashiCorp Vault — [Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases) and [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2).

