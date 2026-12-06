# Choosing Between Startup and On-Demand Secret Retrieval

## 1. The Application Integration Problem with Spring Vault

When using **Spring Vault**, a Java application accesses HashiCorp Vault through `VaultTemplate` (the `VaultOperations` interface), authenticates with a workload identity, and may only read paths permitted by Vault policies. Vault can provide static secrets from KV, leased dynamic credentials (such as database accounts), or perform Transit and PKI operations. One architectural decision directly affects startup behavior, latency, and secret lifecycles:

> **Should the application fetch secrets immediately at initialization (eager/startup) or call Vault only when a feature actually needs them (lazy/on-demand)?**

Suppose the `orders-api` service needs:

- A payment service API key stored in **KV v2** at `secret/data/orders/payment`, used by nearly every payment request.
- A partner reporting integration key used only by an overnight job; not needed to serve other APIs.
- Dynamic database credentials from `database/creds/orders` with a finite lifetime and possible revocation.
- A Transit key for encrypting values on write: the application simply **calls Vault Transit**, rather than pulling the raw private key out of Vault.

An "eagerly load everything at startup" strategy could prevent the entire `orders-api` from starting just because the overnight job's configuration is missing. Conversely, a "read Vault on every HTTP request" strategy can add latency, increase Vault load, and widen the blast radius of transient Vault network issues. Choosing the right retrieval timing must be based on each secret's **criticality, usage frequency, lifecycle, and failure policy**.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **startup/eager**, **on-demand/lazy**, **TTL-cached**, and **hybrid** approaches.
2. Decide on a retrieval strategy using a matrix of business impact, latency, rotation, and failure handling.
3. Write Spring Vault code that reads KV v2 under both styles, validates missing/malformed data, and keeps secrets out of logs.
4. Explain why **static KV**, **leased dynamic credentials**, **Transit**, and **PKI** cannot share a single caching rule.
5. Design readiness, timeouts/retries, authorization, observability, and integration tests for your chosen strategy.

## 2. Four Secret Access Strategies

~~~mermaid
flowchart TD
    A[Application needs a secret value] --> B{Essential to serve traffic?}
    B -->|Yes| C{Has a lease or rotates at runtime?}
    C -->|Yes| D[Initial load + runtime lease/rotation management]
    C -->|No| E[Load at startup + refresh policy per secret type]
    B -->|No| F{High usage frequency?}
    F -->|Low| G[Read on demand, fail per feature]
    F -->|High| H[Read on demand + bounded TTL cache]
~~~

Four common approaches:

| Strategy | When Vault is called | Advantages | Cost / risks |
| --- | --- | --- | --- |
| **Startup (eager)** | During bootstrap, bean creation, or startup hook | Detects missing secrets early; first request doesn't wait on Vault | Can block startup; data goes stale without refresh |
| **On-demand (lazy)** | When an endpoint/job needs the secret | Avoids startup dependency on rarely used secrets; minimizes unnecessary secret retention | First request incurs Vault latency; Vault failures surface on business paths |
| **On-demand + TTL cache** | First use or after cache expiration | Limits read volume and latency; suits frequently used KV | Introduces stale-data window; invalidation and concurrency add complexity |
| **Hybrid / lifecycle-managed** | Load essential secrets at startup; load optional secrets on demand; manage leases/rotation actively | Balances readiness and flexibility | Requires explicit lifecycle rules per secret type |

**No single choice fits all data.** An application often combines multiple strategies at once. What matters is establishing a contract per secret: **who may read it, when it is read, how long it may be used, when it refreshes, and what happens if reading fails**.

### 2.1. Loading at Startup: What Fits Best?

Use startup loading when a missing secret means the application cannot perform its **core function** or initialize an essential component—such as a required mTLS identity certificate before accepting connections, mandatory encryption config for initializing a pipeline, or credentials for opening a critical connection.

Characteristics:

- **Fail fast**: if the secret is missing, returns `403`, or has an invalid schema, fail before accepting traffic.
- **No hot-path overhead**: the first request does not wait on a Vault round-trip.
- **Clear readiness**: the application is ready once required secrets are loaded, validated, and installed into their consumers.
- **Staleness risk**: if a secret changes in Vault, the loaded value does not update automatically. Staying current requires refresh/rotation and updating the actual consumer.

A startup hook running after the web server starts binding its port **does not always mean** the port isn't receiving connections yet. In Spring Boot, combine it with **readiness** (which normally transitions to accepting traffic only after startup runners finish) or lifecycle guards that block traffic until secrets are installed. Never equate `ApplicationRunner` with "no sockets are open yet."

### 2.2. Fetching On Demand: What Fits Best?

Use on-demand retrieval when a secret belongs to an optional feature, a low-traffic tenant, or a scheduled job whose execution condition arises only after the application is already serving other features.

Examples:

- A report-export job reads a partner token when the job begins running, rather than at deployment time.
- A rarely used admin endpoint accesses dedicated credentials only after checking authorization.
- A tenant-specific feature loads that tenant's configuration only after authentication and valid routing.

On-demand **reduces startup coupling**, but does not eliminate Vault dependency: failures move to execution time. It requires timeouts, bounded retries, meaningful error responses, and a caching policy if concurrent calls occur.

## 3. Decision Matrix by Secret Characteristics

| Data / operation | Recommended strategy | What to avoid |
| --- | --- | --- |
| Static KV v2, required on almost every request | Startup + controlled refresh, or lazy + short cache | Calling Vault on every request; caching forever despite rotation |
| Static KV, rarely used | On-demand; optional short cache if allowed | Blocking startup when an optional job lacks config |
| Per-tenant KV, many tenants | On-demand + bounded cache per tenant/TTL if needed | Prefetching every tenant; allowing unbounded cache growth |
| Dynamic database credentials with lease | Acquire when opening connections or at startup if DB is essential; **manage lease/rotation** | Using a KV TTL cache for leased credentials |
| PKI certificate or private key for TLS identity | Issue/load before accepting TLS traffic; replace before `notAfter` | Issuing once and ignoring certificate expiration |
| Transit encrypt/decrypt | Call Vault per business operation; plan batching and load | Trying to extract Transit keys onto the application heap to encrypt locally |
| Secret for a single short job | Fetch right before the job; discard afterward | Holding from startup unnecessarily |
| Values requiring near-real-time revocation | Strict refresh/invalidation policy or per-use server check | Multi-hour caching regardless of revocation needs |

**Questions to guide the decision:**

1. If the secret cannot be read **at startup**, should the application refuse to start or keep serving remaining features?
2. Does the secret **rotate while the application is running**, and how quickly must changes take effect?
3. Is it **versioned KV** or a **leased dynamic secret**? Who controls its lifetime?
4. Are the read rate and Vault round-trip latency acceptable on the request critical path?
5. If Vault becomes unreachable, is using a stale value permitted, and for how long at most?
6. Must secrets be isolated per tenant/workload or capped in memory?

Do not decide based solely on "we use Spring Boot" or "microservices." Retrieval timing policy must follow each secret's **business contract and lifecycle**.

## 4. Common Assumptions for the Java Examples

The examples use **Java 17+, Spring Vault, and Vault KV v2** mounted at `secret/`, holding test data:

~~~bash
# Practice only on dev/test Vault with non-sensitive sample data.
vault kv put -mount=secret orders/payment apiKey="demo-placeholder-not-real"
vault kv get -mount=secret orders/payment
~~~

The same path has two representations:

| Access method | Path |
| --- | --- |
| Vault CLI (KV-aware) | `vault kv get -mount=secret orders/payment` |
| Vault HTTP API / `VaultOperations.read(...)` | `secret/data/orders/payment` |
| Vault ACL for KV v2 reads | `path "secret/data/orders/payment"` with capability `read` |

A KV v2 JSON response looks like:

~~~json
{
  "data": {
    "data": {
      "apiKey": "demo-placeholder-not-real"
    },
    "metadata": {
      "version": 4,
      "created_time": "2026-11-20T09:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
~~~

The `data.data` field holds the business values; `data.metadata.version` indicates the KV v2 version, **not a lease TTL**. With `VaultOperations.read("secret/data/orders/payment")`, `VaultResponse.getData()` typically maps the **outer** `data` JSON object, so actual secret entries reside inside `response.getData().get("data")`. Using Spring Vault's `opsForVersionedKeyValue(...)` yields a different shape because the library abstracts away the KV v2 wrapper.

Never assemble Vault paths directly from request-supplied tenant strings. When tenant-scoped paths are needed, authenticate the tenant, verify ownership, and constrain paths/mounts via allowlists before calling Vault, paired with narrowly scoped tokens/policies.

### 4.1. Minimal Read Policy

~~~hcl
path "secret/data/orders/payment" {
  capabilities = ["read"]
}
~~~

The workload token requires `read` on the **actual KV v2 path**. Grant `list` only if the application truly needs to enumerate keys; avoid `secret/*` or write/update capabilities for read-only services. `secret/metadata/...` serves a different purpose from `secret/data/...` and is not automatically implied by read permission.

## 5. Building a Strictly Validated Secret Reader

The shared reader below separates Vault access and schema parsing from the choice of **when** to call it. That lets you reuse the **exact same reader** for startup or on-demand flows without duplicating code.

~~~java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class PaymentSecretReader {

    private static final String PATH = "secret/data/orders/payment";
    private final VaultOperations vault;

    public PaymentSecretReader(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    public PaymentSecret readFresh() {
        // Spring Vault automatically attaches the configured session/auth token.
        VaultResponse response = vault.read(PATH);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Required payment secret is missing");
        }

        Map<String, Object> envelope = response.getData();
        Object valueObject = envelope.get("data");

        if (!(valueObject instanceof Map<?, ?> values)) {
            throw new IllegalStateException(
                    "Invalid KV v2 payload structure");
        }

        Object rawApiKey = values.get("apiKey");
        if (!(rawApiKey instanceof String apiKey) || apiKey.isBlank()) {
            throw new IllegalStateException(
                    "Missing or invalid payment API key");
        }

        long kvVersion = -1L;
        Object metaObject = envelope.get("metadata");
        if (metaObject instanceof Map<?, ?> metadata) {
            Object version = metadata.get("version");
            if (version instanceof Number number) {
                kvVersion = number.longValue();
            }
        }

        return new PaymentSecret(apiKey, kvVersion);
    }

    // The secret value still resides on the JVM heap.
    // Do not let IDEs/log frameworks auto-generate a toString containing raw secrets.
    public record PaymentSecret(String apiKey, long kvVersion) {
        @Override
        public String toString() {
            return "PaymentSecret[apiKey=REDACTED, kvVersion="
                    + kvVersion + "]";
        }
    }
}
~~~

**Key points to understand:**

- `VaultOperations.read(...)` returns `null` when the path is not found and can throw exceptions on network/TLS failures, unauthorized access, expired tokens, or Vault unavailability. **Never** convert all of these into `null` or a default key.
- The parser fails when `data.data.apiKey` is missing or has the wrong type; falling back to a cached stale value must be an explicit operational policy decision.
- KV `version` helps observe which revision was loaded; never log `apiKey`, raw responses, or secret maps.
- `PaymentSecret` holds a `String` because many application APIs require one; Java cannot guarantee zeroing string copies from the heap. Hold references only as needed and never pass the object to external serializers/APIs.
- This targets **KV v2**. A KV v1 mount has a different JSON structure and path. Do not reuse this parser verbatim for Transit, database credentials, or PKI.

If your Spring Vault version supports it, you can choose `opsForVersionedKeyValue("secret")` for KV v2 to work with values and metadata via a dedicated API. This lesson uses `VaultOperations.read(...)` so the HTTP structure is explicit and consistent with the examples that follow.

## 6. Option A: Loading Secrets at Startup

For essential secrets, we want to **read, validate, and install them into consumers** before the application accepts traffic. A simple example uses `ApplicationRunner` and a holder retaining the snapshot:

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class PaymentSecretHolder {

    private final AtomicReference<PaymentSecretReader.PaymentSecret>
            current = new AtomicReference<>();

    public void install(PaymentSecretReader.PaymentSecret secret) {
        current.set(Objects.requireNonNull(secret));
    }

    public PaymentSecretReader.PaymentSecret current() {
        PaymentSecretReader.PaymentSecret value = current.get();
        if (value == null) {
            throw new IllegalStateException(
                    "Payment secret has not been initialized");
        }
        return value;
    }
}
~~~

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentSecretStartupConfiguration {

    @Bean
    PaymentSecretReader paymentSecretReader(
            org.springframework.vault.core.VaultOperations vault) {
        return new PaymentSecretReader(vault);
    }

    @Bean
    PaymentSecretHolder paymentSecretHolder() {
        return new PaymentSecretHolder();
    }

    @Bean
    ApplicationRunner loadPaymentSecretOnStartup(
            PaymentSecretReader reader, PaymentSecretHolder holder) {

        return args -> {
            PaymentSecretReader.PaymentSecret secret = reader.readFresh();
            holder.install(secret);
            // Never log secret.apiKey().
        };
    }
}
~~~

If Vault returns 403, the path is missing, or the payload is invalid, the exception fails the startup runner and aborts normal startup. This is **intentional fail-fast behavior** when the payment service cannot operate safely.

In Spring Boot, pair readiness state with whether the holder has been populated. Orchestrators normally route traffic only after readiness confirms application startup completed; do not rely solely on an open TCP port. If multiple runners exist, verify dependency ordering or use appropriate lifecycle hooks so consumers never access the holder before `install`.

### 6.1. Startup Snapshots Do Not Auto-Update

Suppose the KV secret advances from version 4 to version 5 while the application is running. `holder.current()` still holds the old snapshot until **a refresh mechanism** invokes `reader.readFresh()` and `holder.install(newSecret)`.

A safe refresh workflow for KV:

1. Read the new version on a dedicated managed thread with bounded timeouts/retries.
2. Validate structure, values, permissions, and compatibility with the consumer.
3. Test installation/connectivity if the consumer requires it (e.g., an HTTP client using the new API key).
4. **Atomically swap** the reference only after the new value is confirmed working.
5. Retire the old identity/client without logging or exporting values.
6. Track applied version, last refresh timestamp, and latest error.

If a secret has been **revoked** at the provider, keeping an old snapshot in memory will not keep it working. Distinguish *values in memory* from *values accepted by the target system*.

### 6.2. Loading Secrets via PropertySource at Startup

When secrets serve as **application configuration**, another integration style applies:

- **Spring Vault `@VaultPropertySource`**: loads key-value pairs into `Environment`/`PropertySource` declaratively; refresh behavior depends on configuration and usage.
- **Spring Cloud Vault**: commonly uses Spring Boot Config Data, such as `spring.config.import: "vault://"` after adding the starter and configuring auth.

~~~yaml
# Illustrative Spring Cloud Vault config (requires matching dependencies).
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
~~~

This is a **directional example**; configure the Kubernetes service account, auth mount/path, TLS CA, and KV context for your environment. `spring.config.import` belongs to **Spring Cloud Vault**, not a method on `VaultTemplate`. Binding a property to `@Value` or a singleton `@ConfigurationProperties` bean **does not guarantee the bean rebinds automatically** whenever Vault changes. Supporting rotation requires explicit refresh/rebind mechanics and consumer reconfiguration, including connection pools.

PropertySource approaches work nicely for configuration secrets and startup dependencies; for per-request, per-tenant, or workflow-driven secrets, a service calling `VaultOperations` directly gives tighter timing control.

## 7. Option B: Reading On Demand

Instead of running `reader.readFresh()` at startup, call it only inside the feature that actually needs the secret:

~~~java
public final class PaymentService {

    private final PaymentSecretReader reader;
    private final RemotePaymentClient paymentClient;

    public PaymentService(
            PaymentSecretReader reader, RemotePaymentClient paymentClient) {
        this.reader = reader;
        this.paymentClient = paymentClient;
    }

    public PaymentResult charge(PaymentCommand command) {
        // Read only when an authenticated/authorized payment request arrives.
        PaymentSecretReader.PaymentSecret secret = reader.readFresh();

        return paymentClient.charge(
                secret.apiKey(),
                command);
    }

    // Application-owned illustrative interfaces, not part of Spring Vault.
    public interface RemotePaymentClient {
        PaymentResult charge(String apiKey, PaymentCommand command);
    }
    public record PaymentCommand(String orderId) {}
    public record PaymentResult(String providerReference) {}
}
~~~

**Assumption:** the controller/API already checked caller authorization and validated inputs before entering `charge`. Calling Vault **does not** replace application-level authorization. The code uses placeholder business types and isolates the payment client to keep boundaries clear; never place keys into URLs, query strings, or exception messages.

Advantage: if no payment requests arrive, the application never reads the payment KV secret. Drawback: **every charge request performs a Vault read**. Across many pods and high traffic, total calls can grow large, putting Vault latency and timeouts directly on the critical path.

### 7.1. Account for Cluster-Wide Load

If one pod handles 20 payment requests/second across 50 pods, per-request reads generate **1,000 KV reads/second** to Vault for a single secret. Compare that against SLOs, quotas, Vault HA capacity, connection limits, and TLS/auth overhead.

Scaling Vault isn't the only option: for **shared static KV secrets permitted to be cached**, time-bounded caching significantly lowers call volume. For **operations that must execute inside Vault**, such as Transit encrypt/decrypt, you cannot replace the call by caching results in the same way.

## 8. Option C: On-Demand with a TTL Cache for Static KV

The example below caches **a single static KV v2 value** for 30 seconds after a successful read, using synchronization so concurrent threads do not stampede Vault upon expiration:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class CachedPaymentSecretProvider {

    private static final Duration MAX_AGE = Duration.ofSeconds(30);

    private final PaymentSecretReader reader;
    private final Clock clock;
    private volatile CacheEntry cached;

    public CachedPaymentSecretProvider(
            PaymentSecretReader reader, Clock clock) {
        this.reader = Objects.requireNonNull(reader);
        this.clock = Objects.requireNonNull(clock);
    }

    public PaymentSecretReader.PaymentSecret get() {
        Instant now = clock.instant();
        CacheEntry snapshot = cached;

        if (snapshot != null && now.isBefore(snapshot.expiresAt())) {
            return snapshot.secret();
        }

        synchronized (this) {
            // Double-check to prevent multiple threads from reloading concurrently.
            now = clock.instant();
            snapshot = cached;
            if (snapshot != null && now.isBefore(snapshot.expiresAt())) {
                return snapshot.secret();
            }

            // On read failure, NEVER extend TTL or silently serve an expired entry.
            PaymentSecretReader.PaymentSecret refreshed = reader.readFresh();

            // Compute expiry after read completes so slow calls do not stretch
            // cache lifetime based on an earlier timestamp.
            cached = new CacheEntry(
                    refreshed, clock.instant().plus(MAX_AGE));

            return refreshed;
        }
    }

    public synchronized void invalidate() {
        cached = null;
    }

    private record CacheEntry(
            PaymentSecretReader.PaymentSecret secret,
            Instant expiresAt) {}
}
~~~

With this design:

- The first request reads Vault; subsequent requests before `expiresAt` reuse the cached snapshot.
- Cache expiration triggers at most **one reload at a time per JVM**. Multiple pods still maintain separate caches and reload independently.
- If Vault fails when the cache has expired, the method **throws an exception** instead of silently serving an expired snapshot.
- `invalidate()` lets a controlled operational event trigger a reload on the next access; KV v2 itself **does not push invalidation events** to this cache.
- `MAX_AGE` is an **application stale-data policy**, not a KV TTL/lease, and does not guarantee the partner still accepts the value.

### 8.1. When Can Stale Data Be Used If Vault Briefly Fails?

Some systems adopt **stale-if-error** to preserve availability during brief Vault outages. That choice requires strict boundaries:

| Secret type | Consider stale-if-error? | Conditions |
| --- | --- | --- |
| Static config KV insensitive to rotation | Yes, if acceptable | Explicit maximum age, error alerting, never exceed approved window |
| Partner API keys subject to rotation/revocation | Use extreme caution | Old key may be rejected by partner; handle upstream auth failures |
| Dynamic database credentials | **Never use a pure KV TTL cache** | Leases expire/revoke; must renew/rotate per lease lifecycle |
| External API access tokens with expiry | Only within actual token lifetime | Never extend token lifetime via cache TTL |
| Private keys / TLS certificates | Never past `notAfter` / policy | Reissue and install new identity before expiration |

**Fail closed** is usually right for mandatory secrets, cryptographic material, or cases where revocation must take effect rapidly. If stale-if-error is permitted, cap it with a pre-approved policy (e.g., a separate `maxStaleAge`) rather than endlessly extending the cache whenever Vault fails.

### 8.2. Per-Tenant Caching: Avoid Unbounded Growth

If an application holds one secret per tenant, the cache key must include an **authenticated** tenant ID, paths must be constructed from an allowlist, and the cache needs:

- A cap on total entries and memory budget.
- TTL, eviction/expiration, and per-key reload concurrency control.
- Invalidation rules when a tenant is suspended or transferred.
- Aggregated metrics, avoiding high-cardinality or sensitive tenant IDs in metric labels.
- Per-tenant Vault policies or paths if stronger isolation is required.

Never share a single unkeyed cache across tenants if any bug could serve tenant A's secret while processing tenant B.

## 9. Leased Dynamic Secrets Require Their Own Lifecycle

**Dynamic secrets** like `database/creds/orders` differ from KV:

~~~json
{
  "lease_id": "database/creds/orders/...",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-orders-...",
    "password": "<dynamic-password>"
  }
}
~~~

This structure is illustrative. When Vault issues dynamic credentials, the response includes lease metadata; the TTL governs **credential validity**, not just a cache refresh preference. Once a lease expires or is revoked, the database may reject the credentials immediately.

Therefore:

1. **When to issue?** If the database is essential, acquire before accepting traffic and initializing the connection pool. For a rare job, issue when the job starts.
2. **While in use:** track `lease_id`, `lease_duration`, and `renewable`; renew when permitted, or issue new credentials on expiry/non-renewal.
3. **On rotation:** update the connection pool/client **in a coordinated way**. Replacing a `String` password alone does not update already-open connections.
4. **When done:** release resources and consider revoking the lease per policy; the root auth token/session and the secret lease are two independent lifecycles.

Spring Vault provides **`SecretLeaseContainer`**, which requests, renews, and rotates leased secrets via `RequestedSecret` and lease events. Use this integration point when dynamic credential lifecycles are needed rather than imitating it with an arbitrary TTL in `CachedPaymentSecretProvider`. If using `@VaultPropertySource`/Spring Cloud Vault for dynamic secrets, verify lease behavior and how consumers receive rotations in your target version. <u>Lease renewal does not automatically mean a connection pool has switched to new credentials.</u>

### 9.1. Token TTL Is Not Cache TTL Either

The Spring Vault client authenticates as a workload and manages its Vault session token, which may require renewal or re-login upon expiration. A still-cached KV secret **does not prove** the Vault token remains valid for the next read. Conversely, successfully renewing the Vault token does not extend a dynamic credential's `lease_duration` unless that lease is renewed separately.

| Clock | Governs | How to handle |
| --- | --- | --- |
| **Token TTL** | Permission to call Vault APIs | `SessionManager` / authentication / workload re-login |
| **Dynamic secret lease TTL** | Validity of Vault-issued credentials | Renew/rotate/revoke and update consumer |
| **KV cache TTL** | Acceptable staleness inside the app | Re-read, invalidate, handle errors |
| **PKI certificate `notAfter`** | X.509 identity validity | Reissue/sign new cert, swap TLS identity |
| **Transit key version** | Encryption key version managed by Vault | Vault executes operations; plan rotate/rewrap per policy |

Never use a cache TTL as a substitute for token or secret lease lifecycles.

## 10. Hybrid: Applying This to a Real Service

A practical layout for `orders-api`:

~~~text
                   Start orders-api
                           |
                 Workload auth to Vault
                           |
              +------------+-------------+
              |                          |
      Mandatory secrets?          Optional features
              |                          |
   KV payment / TLS identity      Reporting job secret
              |                          |
    Validate, install at runtime   Skipped at startup
              |                          |
            READY                   When job runs
              |                          |
     Bounded refresh/rotate          Read once
              |                          |
      Consumer updated            Process, discard
              |
       Payment API serves
~~~

Concrete decision table:

| Application part | Retrieval timing | Readiness condition | Refresh |
| --- | --- | --- | --- |
| Payment adapter needing KV API key | Startup if payments cannot operate without key; or lazy + cache if optional endpoint | Key exists, valid format, usable by client | Controlled poll/version check or reload |
| Overnight reporting job | On-demand when job starts | Does not block main API readiness | Fresh read per job or short cache |
| Essential database pool | Startup to build pool | Valid leased credentials, connection test passes | `SecretLeaseContainer`/renew/rotate + pool update |
| TLS mTLS server | Before accepting TLS traffic | Valid, unexpired key + cert + chain | Reissue + hot reload if server supports |
| Transit encryption | Per business request needing encryption | Vault Transit reachable and token authorized | Vault manages key versions; app never caches raw key |

**Dependency rule:** if a secondary feature is required in some deployments and optional in others, express it explicitly via `required=true/false` in profile/feature config rather than failing startup unpredictably based on runtime state.

## 11. Controlling Errors, Latency, and Resilience

### 11.1. Three Distinct Failure Categories

| Failure | Examples | Appropriate handling |
| --- | --- | --- |
| **Config or authorization** | 403, wrong mount, missing path, invalid schema | Fail fast for essential components; report redacted path/error code; never retry endlessly |
| **Transient** | Timeouts, Vault unreachable, sealed node / HA leader election | Timeouts, bounded retries with jitter/backoff; report degraded/unknown appropriately |
| **Secret no longer valid** | Expired/revoked lease, partner API key disabled, expired cert | Reissue/rotate and update consumer; do not keep reusing old credentials indefinitely |

At startup, bounded retries can ride out brief Vault failovers, but **never hide errors forever**; the final outcome must accurately reflect readiness or deployment failure. For on-demand paths, translate exceptions into intentional business errors without leaking paths, tokens, usernames/passwords, or raw Vault responses.

### 11.2. Preventing Cascading Failures

- Configure **connect timeouts**, **read timeouts**, and circuit breakers on Vault calls aligned with SLOs.
- Limit concurrency to avoid cache stampedes when reloading expired entries.
- Retry only safely idempotent reads/operations. Endpoints that **issue new state**—such as `pki/issue` or `database/creds/role`—can mint duplicate credentials if a response is lost.
- Isolate dependencies between core APIs and infrequent jobs so an optional job cannot bring down the whole process.
- Monitor secret-fetch duration at startup and on request paths; tune cache TTLs from actual rotation needs and traffic.
- When Vault is briefly down, **do not fail liveness** and restart every workload continuously. Separate process liveness from dependency readiness.

### 11.3. Readiness vs. Liveness

**Liveness** answers whether the process is healthy or needs restarting; normally it should not call Vault on every liveness probe. **Readiness** answers whether the instance can serve traffic **right now** given its critical dependencies.

Example: the payment adapter loaded a valid KV key, the upstream provider still accepts it, and Vault loses connectivity for a few seconds. Liveness should remain healthy. Readiness depends on policy: the instance may keep serving from a valid snapshot within allowed bounds, whereas if fresh credentials are required before every transaction, readiness should flip to not ready. Base readiness on *actual serviceability*, not merely an HTTP `200` from `/sys/health` as proof that every secret is readable.

## 12. Security When Reading and Caching Secrets

Both startup and on-demand flows must follow common rules:

1. Use **workload authentication** (Kubernetes auth / AppRole or equivalent), HTTPS, and trusted CAs; never hard-code root tokens.
2. Scope Vault policies to exact engines, paths, and capabilities; grant `read` only where needed.
3. Authenticate users/tenants **before** selecting paths. Never let clients pass arbitrary paths that turn the app into a secret-reading proxy.
4. Never print raw `VaultResponse`, `apiKey`, database passwords, private keys, JWTs, or tokens into logs, traces, or metrics.
5. Minimize secret copies and lifetime in memory; use dedicated secret managers where appropriate. With JVM `String`, old bytes cannot be reliably wiped.
6. Cache only necessary fields with bounded capacity and TTL; never place secrets in unprotected distributed caches.
7. Exceptions and HTTP responses expose only error codes/categories; never include Vault values in client messages.
8. On rotation, update consumers safely and retire old resources; never assume changing a field on a singleton updates already-open connections.
9. On secret revocation, match stale-data policy to risk. Revoked credentials will fail upstream regardless of cache status.
10. Review multi-tenant boundaries: a single shared Vault token with access to all paths creates wide blast radius if application authorization fails.

## 13. Observability Without Leaking Secrets

Recommended signals:

| Metric / Signal | Meaning | Never record |
| --- | --- | --- |
| `vault_secret_fetch_duration` | Fetch latency by secret category/stage (startup, on-demand, refresh) | Secret values or unfiltered inputs |
| `vault_secret_fetch_errors_total` | Errors by cause: auth, not found, timeout, malformed, sealed | Raw responses or session tokens |
| `vault_secret_cache_hit_ratio` | Whether caching reduces calls and latency | Cache keys containing PII/secrets |
| `vault_secret_cache_age_seconds` | Snapshot age to monitor staleness | Snapshot values |
| `vault_lease_remaining_seconds` | Remaining time on dynamic credential leases | Dynamic usernames/passwords |
| `vault_secret_applied_version` | KV v2 version currently installed in consumer | Secret or payload contents |
| `vault_secret_refresh_failures_total` | Whether runtime rotation refreshes are failing | Failed response bodies |

Usually attach only allowlisted labels such as `service`, `secret_category`, `result`, and `deployment`. Exact paths can leak tenant IDs or internal layouts, so keep them off public dashboards. Use sanitized traces/spans to measure Vault request time and cache-lock wait time.

## 14. Integration Testing Practices

Use an isolated dev/test Vault with dummy secrets. Provision KV v2 at `secret/`, a workload policy reading the target path, and `VaultOperations` configured with matching TLS/auth. Tests never need production keys or credentials.

### 14.1. Scenarios to Verify

| Scenario | Startup strategy | On-demand / cache strategy |
| --- | --- | --- |
| KV secret exists, valid schema | Startup succeeds; holder holds snapshot | First read succeeds, cache populated |
| Secret missing or lacks `read` permission | Startup fails or readiness stays false | Only the secret-using feature fails cleanly |
| KV v2 structure differs from expected | Parser fails; never installs empty data | Request fails; error is not cached |
| Secret updated from version 4 → 5 | Unchanged until refresh; receives v5 after refresh | Picks up v5 after TTL/invalidation |
| Concurrent requests after cache expiry | Not applicable without lazy cache | At most one reload per JVM if synchronized as shown |
| Vault times out for a few seconds | Bounded startup retry or clear failure | Secret-dependent request fails; stale entry not extended forever |
| Workload token expires | New reads/refreshes may fail | Cached reads still work, next fetch requires valid auth |
| Dynamic credential lease expires | Renewal/rotation must handle it | Cannot rely on a plain KV TTL cache |
| Startup with optional secret missing | Does not block core readiness if designed optional | Optional feature fails when invoked |
| Simulated rotation | Installs new snapshot and consumer updates | TTL/invalidation and consumer respond properly |

### 14.2. Unit Testing Cache Decisions Without a Real Vault

Inject a fake `Clock` into `CachedPaymentSecretProvider` and advance instants deterministically instead of `Thread.sleep` to test TTL; stub `PaymentSecretReader` per test scenario. Since the example uses a concrete class, if easier mocking is desired you can extract a small interface:

~~~java
@FunctionalInterface
public interface SecretLoader<T> {
    T load();
}
~~~

Then let the cache accept `SecretLoader<PaymentSecret>` or `Supplier<PaymentSecret>` so you can verify:
- Within TTL, the same value is returned and `load()` is invoked once.
- At/past the deadline, `load()` is invoked again.
- When reload throws, an expired value is **not** returned under the default policy.
- Concurrent threads do not multiply refresh calls inside a single JVM.

### 14.3. What Integration Tests Must Prove

An integration test against a real Vault verifies that Spring Vault maps `secret/data/...` accurately, the token has the right ACL, new versions are read properly, timeout/auth errors behave as designed, and logging rules redact secrets. For dynamic credentials, add a test database to verify actual lease renewal/rotation and connection pool switching. Comparing cached strings alone does not prove proper lease management.

Never generate dynamic credentials in an unbounded test loop, never put secrets into JUnit assertion messages, and never use a shared environment's root token.

## 15. Architecture Decision Checklist

- [ ] Every secret is classified: required at startup, used only on demand, or requiring a lifecycle manager.
- [ ] Failure policy when Vault is unreachable is defined: fail fast, degraded, or bounded stale-if-error.
- [ ] KV v2 reads `secret/data/...` properly, parses `data.data`, and tracks versions when needed.
- [ ] If bootstrap properties are used, the team understands how Spring Vault `PropertySource` and Spring Cloud Vault Config Data differ from `VaultTemplate.read`.
- [ ] Startup secrets have explicit readiness criteria and a refresh mechanism if rotated.
- [ ] On-demand secrets have timeouts, concurrency limits, exception handling, and matching SLOs.
- [ ] KV caches have TTL/size/invalidation policies and are never confused with token TTLs or dynamic secret leases.
- [ ] Dynamic credentials renew/rotate by lease and update connection pools rather than holding stale passwords.
- [ ] PKI certificates are issued/installed prior to TLS traffic and replaced before `notAfter`.
- [ ] Transit operations remain inside Vault without exporting raw keys to the JVM.
- [ ] Workload auth and Vault ACLs enforce least privilege, and paths/tenants are validated.
- [ ] Secrets never appear in logs, traces, metrics, exceptions, or HTTP responses.
- [ ] Secret updates, Vault downtime, token expiration, lease revocation, concurrent requests, and startup failures have all been tested.

## References

- Spring Vault, [VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html) — `read` and `opsFor...` methods.
- Spring Vault, [VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html) — synchronous client implementation and callbacks.
- Spring Vault, [Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html) and [SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html) — lease lifecycles, renewal, and rotation.
- Spring Vault, [Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html) — `@VaultPropertySource` and secret configuration at context startup.
- Spring Cloud Vault, [Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html) — Config Data `spring.config.import`.
- HashiCorp Vault, [KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv) and [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2) — paths, versions, and response envelopes.
- HashiCorp Vault, [Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases) and [Lease, Renew, Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease) — dynamic credentials and lease lifecycles.
