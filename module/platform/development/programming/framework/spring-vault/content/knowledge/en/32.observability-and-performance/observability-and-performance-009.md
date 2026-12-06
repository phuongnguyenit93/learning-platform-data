# Time-Bounded Secret Caching and Stale Data Control

A Java application using **Spring Vault** may read the same **HashiCorp Vault KV** value repeatedly even though the secret only changes a few times a day. Time-bounded caching (TTL) reduces latency, traffic to Vault, and authentication load. However, if a password has been rotated or a dynamic credential's lease has expired, **a copy left in RAM can become dangerous stale data**.

This lesson belongs to the **Observability and Performance** chapter of the `SPRING_VAULT` module: how to determine which secrets can be cached, design TTLs and staleness policies, implement caching with `VaultTemplate`/Caffeine, invalidate on rotation, measure performance, and test against Vault.

## 1. What Caching Helps With and What It Trades Off

Suppose `order-service` uses `VaultTemplate` to read `config/orders/runtime` from KV v2. Every read requires HTTP/TLS, a valid token with permissions, Vault availability, and processing time. If 100 pods continuously read the same secret, per-pod caching can dramatically cut request volume.

```mermaid
flowchart LR
    R["Business request"] --> S["Order service"]
    S --> C{"TTL-bounded KV cache"}
    C -->|"Hit, not expired"| V["Validated value"]
    C -->|"Miss / TTL expired"| T["VaultTemplate"]
    T --> H[("HashiCorp Vault")]
    H --> T
    T -->|"Validate, store with TTL"| C
```

| Characteristic | With Caching | Risks |
| --- | --- | --- |
| Latency | Cache hits do not wait on Vault | Changes made in Vault are not reflected immediately. |
| Vault load | Cuts repeated KV reads | Cold starts or synchronized cache expirations can still cause load spikes. |
| Availability | Unexpired values remain usable during brief connectivity blips | Caching can mask outages or permission changes. |
| Security | Reduces secret transmissions over the network | Creates extra plaintext copies in heap, heap dumps, or distributed caches. |

**Cache TTL is the maximum time the application expects a cached copy to remain fresh enough.** It does not prove the secret is still valid on the target system and does not automatically force the application to stop using a revoked credential.

## 2. Five Lifetime Concepts to Keep Separate

| Concept | Managed By | Impact |
| --- | --- | --- |
| **Cache TTL** | Java/Caffeine or cache backend | Upon expiry, the entry must be reloaded or rejected. |
| **Vault token TTL** | Vault authentication/token lifecycle | When the token expires, new Vault calls may be denied; cached values do not vanish automatically. |
| **Dynamic secret lease TTL** | Vault secrets engine | Dynamic credentials have their own leases and renew/revoke lifecycles. |
| **Credential/PKI validity** | Database, PKI, certificate `notAfter`, target policy | May not match cache TTL or token TTL. |
| **KV v2 version/retention** | KV secrets engine | Storage versioning and history; **not a push invalidation mechanism to applications**. |

Example: a pod reads a password from KV at 10:00 and caches it for 60 seconds. At 10:10:10, an administrator rotates the database password and updates KV; another pod that cached the value at 10:10:09 may keep using the old password for nearly 60 seconds. If the backend already stopped accepting the old password, a cache hit will not save the request.

For dynamic credentials or certificates with explicit expiration times, cache TTL must be shorter than **remaining validity minus a safety margin**:

\[
TTL_{cache} \leq \min(TTL_{app},\, TTL_{leaseRemaining}-margin,\,
TTL_{credentialRemaining}-margin)
\]

This is a design principle, **not a formula Spring Vault automatically enforces on all data**. When a revocation notice arrives, stopping use of the credential immediately may require invalidation without waiting for TTL. Likewise, an expired Vault token does not imply every previously fetched KV password is invalid: examine each secret type's own lifecycle.

### KV v2 Version Bumps Do Not Auto-Update Caches

`config/data/orders/runtime` can advance from version 7 to version 8. A `VaultOperations` client that already loaded version 7 into memory retains that value until cache logic refreshes or invalidates it. KV properties like `max_versions`, `delete_version_after`, and `created_time` govern Vault storage—they do not notify every Java process when versions change.

## 3. Choosing TTLs Based on a Freshness Contract

Define the **maximum acceptable update lag** before picking a TTL in seconds. A single TTL for every secret type is rarely appropriate.

| Secret Type | Reasonable Strategy | Boundary to Guarantee |
| --- | --- | --- |
| KV v2 low-sensitivity parameters | Short-TTL cache-aside, invalidate on change | Update lag stays within configuration SLO. |
| KV connection passwords | Short TTL + rotation signal, swap connection pool | Control how long old credentials remain accepted. |
| Dynamic database credentials | Manage leases via Spring Vault or equivalent | Never exceed lease/revocation; pool must swap credentials. |
| PKI certificate/private key | Refresh before certificate expiry, reload TLS | Never use a certificate past `notAfter` or after revocation. |
| Vault tokens, AppRole SecretIDs | Delegate lifecycle to session/authentication manager | Dedicated TTL, usage limits, and revocation; never cache arbitrarily. |
| Response wrapping tokens | Never cache for reuse | `unwrap` consumes the token once. |
| Transit decrypt plaintext | Minimize or avoid caching | Reduce exposure in heap/memory dumps. |

When Spring Cloud Vault injects secrets into a `PropertySource` at bootstrap, a KV version increment **does not automatically update** already-created `@Value` beans. You need a supported application refresh mechanism or a runtime cache managed via `VaultTemplate`. Do not treat `SecretLeaseContainer` as something that automatically swaps credentials inside every downstream datasource/client: change events must be wired to dependent components.

## 4. Cache-Aside, Expiration, and Stale-if-Error

With **cache-aside**, a request looks up the entry; if absent or expired, the application reads from Vault, validates, and populates the new value. This is the simplest option for KV.

```mermaid
flowchart TD
    A["Read secret"] --> B{"Entry within hard TTL?"}
    B -->|"Yes"| C["Return validated copy"]
    B -->|"No"| D["Fetch Vault"]
    D --> E{"Succeeded and valid schema?"}
    E -->|"Yes"| F["Store value + fresh load timestamp"]
    E -->|"No"| G{"Stale policy allowed?"}
    G -->|"No"| H["Fail closed / report not ready"]
    G -->|"Yes, within hard TTL"| I["May serve stale conditionally"]
    G -->|"Past hard TTL"| H
```

Distinguish:

- **`expireAfterWrite`**: entry expires after time elapsed since write; cache hits do not extend TTL. Fits simple hard TTLs.
- **`expireAfterAccess`**: under continuous reads, an entry can live indefinitely. **Unsuitable** when you need an absolute age cap on a secret.
- **`refreshAfterWrite`**: eligible entries refresh on access, but may still serve the old value while reloading; **does not replace a hard TTL**.
- **Stale-if-error**: intentionally serving an old copy past a freshness threshold when Vault errors out. Permitted only if secret classification and business rules allow it.

For sensitive data, **default to fail closed**: once hard TTL expires and a fetch fails, return an error and handle the dependency outage. A low-sensitivity setting like a feature flag might permit up to 60 seconds of stale fallback, whereas a revoked password or lease-expired credential **must never** be served just because Vault is down.

If choosing stale-if-error, explicitly track **soft TTL**, **hard TTL**, load timestamp, `maxStale`, and stale-disallowed conditions. Plain Caffeine `expireAfterWrite` usually drops expired entries so they are unavailable for fallback; bounded stale fallback requires storing the value/metadata explicitly and checking age directly.

## 5. Cache Keys Must Include Identity and Namespace Scope

If an application manages multiple Vault namespaces/mounts, using just `app/runtime` as the key can return one domain's data to another.

```text
Scope A: endpoint=vault-prod, namespace=commerce, identity=orders,
         mount=config, path=app/runtime

Scope B: endpoint=vault-prod, namespace=finance, identity=billing,
         mount=config, path=app/runtime
```

Identical paths can hold completely different secrets. A strict logical key should include:

```text
(endpoint-alias, vault-namespace, identity-scope, mount,
 secret-path, optional-version)
```

Use **server-managed** scope names, never raw tokens, user-supplied namespaces, or unvalidated tenant inputs. When there are only a few scopes, keeping separate caches and `VaultTemplate` beans per identity reduces mistakes.

**Cache hits must still obey business authorization checks.** Vault ACLs are checked only when reading Vault, not re-checked each time Java reads from RAM. If access must stop immediately upon permission revocation, TTL alone does not enforce instant revocation; use reliable invalidation or authorization checks at point of use.

## 6. Spring Vault + Caffeine Practice: Hard TTL for KV v2

Assume Spring Boot already provides a `VaultOperations`/`VaultTemplate` bean configured with TLS and workload authentication. We cache **one fixed configuration** `orders/runtime` on KV v2 mount `config`, for at most 30 seconds, without returning expired data when Vault fails.

Caffeine dependency (version managed by your project BOM if present):

```xml
<dependency>
    <groupId>com.github.ben-manes.caffeine</groupId>
    <artifactId>caffeine</artifactId>
</dependency>
```

Java 17 example:

```java
import java.time.Duration;
import java.util.Map;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrdersRuntimeConfig {

    private static final String MOUNT = "config";
    private static final String PATH = "orders/runtime";
    private final VaultOperations vault;

    private final Cache<String, Config> cache = Caffeine.newBuilder()
            .maximumSize(16)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build();

    public OrdersRuntimeConfig(VaultOperations vault) {
        this.vault = vault;
    }

    public Config current() {
        // Cache.get synchronizes computation for the same key within the process.
        return cache.get(PATH, this::load);
    }

    private Config load(String path) {
        VaultResponse response = vault.opsForKeyValue(
                MOUNT, KeyValueBackend.KV_2).get(path);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required Vault configuration missing");
        }
        Map<String, Object> fields = response.getData();
        return new Config(
                requiredString(fields, "host"),
                requiredString(fields, "region"));
    }

    public void onAuthorizedRotationEvent() {
        // Triggered by a trusted rotation orchestration channel.
        cache.invalidate(PATH);
    }

    private static String requiredString(Map<String, Object> map, String key) {
        Object value = map.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalStateException("Invalid Vault configuration field");
        }
        return text;
    }

    public record Config(String host, String region) {}
}
```

Execution flow:

1. The first call to `current()` misses; `opsForKeyValue("config", KV_2)` resolves the KV v2 path `config/data/orders/runtime`.
2. Values pass schema validation and enter the cache. Subsequent hits read an immutable object from RAM.
3. Thirty seconds after write, the next request reloads from Vault. If fetching fails, the exception propagates to the caller: **no stale value is served automatically**.
4. When a verified rotation event arrives, `invalidate` removes the entry and the next read fetches again.
5. For a key within one process, `Cache.get(key, mappingFunction)` prevents duplicate concurrent fetches when multiple threads miss simultaneously.

`VaultResponse` may contain secret data: extract only required fields and never log the full response. `String` objects on the heap can survive after eviction until GC; `invalidate()` **does not guarantee immediate byte wiping**. For stricter credential protection, consider specialized in-memory secret handling, heap dump restrictions, and dedicated lifecycles.

**The 30-second TTL is illustrative.** Real values depend on staleness tolerance, rotation windows, request rates, pod counts, and Vault quotas. Calling `onAuthorizedRotationEvent()` is also an application-built integration hook: KV v2 does not invoke Java methods automatically when a version changes.

## 7. Invalidation, Versioning, and Races During Rotation

An `invalidate` event can arrive right while another request is fetching:

```mermaid
sequenceDiagram
    participant App as Consumer A
    participant Cache as Caffeine cache
    participant Vault as Vault KV
    participant Rot as Rotation controller
    App->>Cache: Miss, load version 7
    Cache->>Vault: GET version latest
    Rot->>Vault: Write version 8
    Rot->>Cache: Invalidate
    Vault-->>Cache: Version 7 response arrives late
    Note over Cache: Check generation when strict freshness is required
```

For safe secret transitions, some systems use **two-phase rotation**: provision the new credential, keep old and new valid during a brief overlap window, update all consumers, then revoke the old credential. Without overlap support, you need a switchover window and planned controlled downtime.

When **immediate retirement of an old version** is required, one `invalidate` call is not enough:

- Attach **generation/version** to events and cache entries; never publish fetch results older than an already-seen generation.
- Wait for critical consumers to confirm reloading the new version before revoking old credentials.
- Check live state in connection pools and actual dependencies, not merely that `invalidate` was called.
- Handle lost events, missed process signals, and slow in-flight responses.

Do not assume every `invalidate()` call eliminates races against an executing loader. When strict version accuracy is required, design lifecycles with generation/acknowledgment tracking and test real implementation concurrency.

## 8. Preventing Cache Stampedes and Cold Starts

Each pod keeps its own local cache. `Cache.get` coalesces fetches **within a single process**; when 100 pods boot together or expire TTLs simultaneously, Vault can still receive 100 near-simultaneous misses.

| Measure | Role | Limitation |
| --- | --- | --- |
| Per-key atomic load | Stops multiple threads from fetching one key together | Does not coordinate across pods. |
| TTL jitter or preload timing | Spreads synchronized misses | Must never exceed the security hard TTL. |
| Staggered rollouts, startup jitter | Smooths login/KV read spikes during deploys | Constrained by startup SLOs. |
| Backoff + jitter on errors | Prevents retry storms | Requires retry budgets and endpoint classification. |
| Concurrency limits | Protects Vault and thread pools | Needs slot acquisition timeouts. |
| Shared cache | Reduces cross-pod fetches | Adds secret-leak, ACL, invalidation, and storage-management risks. |

Rough estimate with `N` pods and a `T`-second TTL under steady traffic per pod:

\[
\mathrm{averageRefreshRate}\approx N/T
\]

For instance, 120 pods caching one path for 60 seconds average roughly **2 reads/second** once staggered, yet startup can still trigger 120 reads at once. This estimates only one key, before accounting for multiple keys, retries, token renewals, and cache evictions.

Never push plaintext secrets into Redis or a distributed cache just to save a few requests without matching encryption, namespace/identity isolation, auditing, and revocation designs.

## 9. When Vault Fails: Serve Stale or Fail Closed?

Policy across three age zones:

| Zone | Condition | Behavior |
| --- | --- | --- |
| **Fresh** | Within soft TTL | Cache hit allowed if secret has not been revoked. |
| **Grace** | Past soft TTL, within hard TTL | Serve stale only if policy allows and the error is tolerable. |
| **Expired/revoked** | Past hard TTL, lease expired, revoked, or strict invalidation | Never serve stale copy. |

Example **application-defined business config**, not standard Spring Vault properties:

```yaml
app:
  vault-cache:
    feature-flags:
      fresh-ttl: 30s
      max-stale-on-error: 60s
    database-credential:
      fresh-ttl: 15s
      max-stale-on-error: 0s
```

If using stale-if-error, explicitly store `loadedAt`, `softExpiresAt`, and `hardExpiresAt`, use a monotonic clock for durations, and validate at read time. **Never serve stale** when a credential is revoked, a lease expired, an urgent policy change demands immediate blocking, a `403` permission error occurs, or age cannot be verified.

When fresh credentials are mandatory, application readiness can report not-ready rather than serving invalid secrets. Liveness should not restart pods repeatedly just because Vault is down; mass restarts only worsen login bursts.

## 10. Classifying Refresh Errors and Retries

| Signal | Action |
| --- | --- |
| Fetch succeeds, schema valid | Atomically publish new value and update load timestamp. |
| KV secret does not exist | Report missing config; avoid long negative-caching while a secret is being provisioned. |
| `400`/bad input | Fail fast and fix request/path. |
| `403`/ACL, token | Fix auth/policy; never read from a higher-privileged identity's cache. |
| `404` | Verify secret path, namespace, and KV v1/v2. |
| `429` on business APIs | Bounded backoff + jitter; honor `Retry-After` if present. |
| `5xx`/timeout/transient read failure | Retry **reads** with bounded count and deadline; follow stale policy once budget runs out. |
| Dynamic credential lease expired | Stop using credential; renew/rotate per contract and update consumers. |
| Invalidation overlapped with fetch | Check generation before publishing if strong freshness is required. |

Never lump all HTTP 429s together: `429` from **`/sys/health`** can indicate normal standby status, unlike quota throttling on operational endpoints. Never blindly retry endpoints that issue credentials, mint PKI certificates, write KV, or call `sys/wrapping/unwrap`; after a timeout, the server may have completed the side effect.

Use `SessionManager`/`LifecycleAwareSessionManager` properly for tokens, renewals, and re-logins instead of instantiating a new `VaultTemplate` and logging in on every cache miss. Cache entry expiration and Vault token expiration are **two separate failure classes**.

## 11. Monitoring: Measuring Freshness Alongside Performance

| Suggested Metric | Purpose |
| --- | --- |
| `vault_cache_hit_total`, `vault_cache_miss_total` | Calculate hit rate and Vault read request counts. |
| `vault_cache_load_duration_seconds` | Track p50/p95/p99 secret load latency. |
| `vault_cache_load_failure_total` | Separate `permission`, `not_found`, and `transient`. |
| `vault_cache_entry_age_seconds` | Inspect the age of data actually being served. |
| `vault_cache_stale_served_total` | Alert when stale fallbacks rise or approach hard TTL. |
| `vault_cache_invalidation_total` | Track received rotation/revocation signals. |
| `vault_lease_renewal_failure_total` | Detect dynamic credentials at risk of expiry. |
| `vault_token_renewal_failure_total` | Detect workload identity lifecycle failures. |

Caffeine provides `recordStats()` and `cache.stats()`, which integrate with Micrometer/Spring Boot Actuator. Set server-managed tags such as `cache=orders-runtime`, `backend=kv-v2`, `result=transient`. **Never use raw tokens, SecretIDs, passwords, PII-containing paths, or ciphertexts in metric labels, logs, or traces.** Avoid high cardinality across thousands of tenants/keys.

A system with a 99% cache hit rate can still fail every DB connection after a rotation. Also monitor **target dependency auth errors**, consumer secret versions, rotation timestamps, and convergence lag until all pods switch to the new version.

## 12. Correctness Test Matrix

Write unit tests using a fake ticker to control TTLs, alongside integration tests against a test Vault/KV v2 instance and properly scoped workload accounts.

| Case | Scenario | Expected Result |
| --- | --- | --- |
| C01 | Two requests for the same key before expiry | Correct value returned; Vault called once. |
| C02 | Past hard TTL, KV unchanged | Re-fetched; data age resets. |
| C03 | New KV version exists, TTL not expired | Old value persists only within the committed stale window. |
| C04 | Invalidation event received | Next read fetches the new version. |
| C05 | Past hard TTL and Vault returns 5xx | Sensitive credentials **fail closed**, never serving stale copies. |
| C06 | Vault returns `403` | Never falls back to a higher-privileged token/namespace. |
| C07 | 20 threads miss on the same key | Atomic loader collapses duplicate in-process fetches. |
| C08 | 100-pod cold start | Measure request spike and rollout/jitter effectiveness. |
| C09 | Rotation happens mid-load | Never publishes stale load result after newer generation if policy requires. |
| C10 | Dynamic credential lease expires before cache TTL | Never uses expired credential. |
| C11 | Two namespaces share mount and path | Never mixes values or read permissions. |
| C12 | Stale-if-error for low-sensitivity config | Served only within defined `maxStale`; errors out past hard TTL. |
| C13 | Process restarts while Vault fails | Never falls back to disk-stored plaintext violating policy. |
| C14 | Secret revoked or deleted | Follows revocation/invalidation policy and surfaces clear error. |

**Illustrative** timing test; to run, inject a fake `Ticker` into the Caffeine builder and mock `VaultOperations`:

```java
// Pseudocode: ticker and vaultFixture are test fixtures.
ticker.setTime(Duration.ZERO);
assertEquals("ap-south", service.current().region()); // fetch #1
ticker.advance(Duration.ofSeconds(20));
assertEquals("ap-south", service.current().region()); // hit

vaultFixture.setRegion("eu-west");
ticker.advance(Duration.ofSeconds(11)); // total 31s > 30s TTL
assertEquals("eu-west", service.current().region()); // fetch #2

service.onAuthorizedRotationEvent();
assertEquals("eu-west", service.current().region()); // reload
```

Never call `Thread.sleep(30000)` in unit tests; a fake ticker verifies age boundaries deterministically. Against real Vault, also test KV v2 versions, workload permissions, TLS, token lifecycles, and application reload timing. Cross-pod races require dedicated stress/integration tests; mocks cannot prove reliable rotation event delivery.

## 13. Secret Version Transition Procedure

A controlled KV password transition workflow:

1. **Inventory** workloads, cache TTLs, active versions, connection pools, and staleness limits per group.
2. **Prepare the new credential**; if the backend allows it, maintain overlap between old and new credentials during the transition window.
3. **Write the new KV version** in the right namespace/mount/path, recording the change's version/generation.
4. **Emit refresh signals** or orchestrate staggered restarts; wait for critical consumers to confirm loading the new version.
5. **Verify functionally** using the workload identity: log in to DB, open new connections, check error rates—do not merely check that `cache.invalidate` ran.
6. **Revoke the old credential** once completion criteria are met, and monitor for errors on slow consumers.
7. **Recover cleanly** if events are lost, caches hold wrong versions, or Vault briefly errors; avoid falling back indefinitely to old credentials.

If the target system cannot support two concurrent active credentials, schedule a maintenance window or an atomic swap per SLO. Short TTLs shrink the stale window but **do not eliminate every race**.

## 14. Protecting Cached Data

- Cache only required fields; never retain an entire `VaultResponse` unnecessarily.
- Never share plaintext caches across identities/namespaces without proper permission isolation and encryption.
- Never write secrets to disk, heap dumps, telemetry, exceptions, or distributed caches against policy.
- Never treat eviction/GC as immediate secure erasure of `String` bytes from RAM.
- Never cache wrapping tokens for re-unwrapping; manage Vault tokens/leases with dedicated mechanisms.
- Separate **readiness** (whether valid secrets exist to serve traffic) from **liveness** (whether the process is alive) to avoid pod restart loops during Vault outages.
- Preserve TLS, workload authentication, and Vault ACLs; caching is never an authorization substitute.

## 15. Self-Check Knowledge Questions

1. Why does bumping a KV v2 version in Vault not automatically update values inside a Caffeine cache?
2. How do cache TTL, Vault token TTL, dynamic lease TTL, and certificate validity differ?
3. Why can `refreshAfterWrite` return stale data, and when is a hard TTL needed?
4. Why should stale-if-error never be enabled for revoked or lease-expired credentials?
5. What elements belong in a cache key to prevent mixing namespaces/identities?
6. What happens when a rotation occurs concurrently with an in-flight secret load?
7. Why do 100 pods sharing a 60-second TTL still risk a cache stampede?
8. Which metrics detect whether a cache is serving excessively old data?
9. Why does a high cache hit rate not prove the application is still using a valid DB password?
10. What must be verified before revoking the old credential during a rotation workflow?

**Passing criteria:** ability to pick TTLs and staleness bounds per secret type, implement cache-aside with Spring Vault, reason about invalidation/races, track data age, and test that expired credentials stop being used.

## References

- Spring Vault — [Key-Value Secrets](https://docs.spring.io/spring-vault/reference/vault/vault-key-value.html): KV v1/v2 via `VaultOperations`.
- Spring Vault — [Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/lease-renewal.html): leases, renewal, and rotation.
- HashiCorp Vault — [KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioning and metadata.
- HashiCorp Vault — [Leases](https://developer.hashicorp.com/vault/docs/concepts/lease): TTL, renewal, and revocation.
- Caffeine — [Expiration](https://github.com/ben-manes/caffeine/wiki/Expiration), [Refresh](https://github.com/ben-manes/caffeine/wiki/Refresh).
