# Backoff, Random Jitter, and Preventing Startup Thundering Herds

When many Java instances start up together, they typically must authenticate to **HashiCorp Vault**, read KV configuration, acquire dynamic credentials, or prepare Transit/PKI before serving traffic. If Vault or the network slows down, hundreds of instances can retry simultaneously, creating a **retry storm** that makes it even harder for Vault to recover. In **Spring Vault**, `VaultTemplate`, workload authentication, token/lease renewal, and how applications wait for secrets all shape this load.

This lesson belongs to the **Errors and Resilience** chapter of the `SPRING_VAULT` module. It covers **exponential backoff**, **jitter** (randomized delay), how to decide *whether retrying is permitted* by operation and error code, implementing bounded helpers in Java, as well as startup strategies, monitoring, and integration testing.

## 1. Why Does Simultaneous Startup Trigger a "Retry Storm"?

Suppose a deployment brings up hundreds of pods of an order service almost simultaneously. Each pod must: (1) authenticate to Vault via Kubernetes auth; (2) read two KV v2 secrets; (3) open database connections. Just a few startup calls per pod turn into a massive burst of requests within a few seconds.

If every pod retries immediately upon seeing HTTP `503`, load on Vault spikes at the exact moment the cluster is resource-constrained. If every pod waits a fixed 1 second and retries, they collide again one second later. Even with **exponential backoff without jitter**, pods sharing the same failure count follow nearly identical schedules.

```mermaid
flowchart LR
    P1["Pod 1: start"] --> V["Vault"]
    P2["Pod 2: start"] --> V
    P3["Pod ...: start"] --> V
    PN["Pod N: start"] --> V
    V -->|"429 / 503 / timeout"| R["Pods retry together"]
    R -->|"Synchronized spike"| V
```

**Retries are a new source of load.** When Vault is overloaded, adding extra attempts does not increase Vault's capacity; it can keep the cluster degraded, causing logins, token renewals, and unrelated applications to fail together.

The problem has two distinct layers:

- **Spreading out initial calls:** prevent every instance from hitting Vault in the exact same second during rollouts or restarts.
- **Spreading out retries on transient errors:** increase waits across failures, add jitter, and cap total request volume.

Simply adding retries to `VaultTemplate` without managing pod concurrency, timeouts, and side-effecting operations is insufficient.

## 2. Fixed Backoff, Exponential Backoff, and Jitter

**Backoff** is the wait interval between retry attempts. With `base = 200 ms`, multiplier `2`, and `cap = 3,000 ms`, the capped wait ceiling by retry count is:

\[
c_n = \min(3000,\;200\times 2^{n-1})\ \text{ms}, \quad n=1,2,\ldots
\]

`n=1` denotes **the wait after the first failed request**, not a delay before the initial call.

| Retry Attempt | Capped Exponential Ceiling | Without Jitter | Full Jitter |
| --- | ---: | ---: | --- |
| 1 | 200 ms | Wait exactly 200 ms | Pick randomly in `[0, 200]` ms |
| 2 | 400 ms | Wait exactly 400 ms | Pick randomly in `[0, 400]` ms |
| 3 | 800 ms | Wait exactly 800 ms | Pick randomly in `[0, 800]` ms |
| 4 | 1,600 ms | Wait exactly 1,600 ms | Pick randomly in `[0, 1,600]` ms |
| 5 onward | Grows up to 3,000 ms cap | Many clients still align schedules | Keeps spreading up to cap |

The durations in this table are **example configurations**, not default values of Spring Vault or Vault.

### Common Variants

- **Fixed backoff:** every wait is identical; trivial to implement, yet prone to synchronized waves.
- **Capped exponential:** wait grows up to a ceiling; reduces retry rate, yet does not fully break synchronization.
- **Full jitter:** each wait picks randomly between `0` and the exponential ceiling. A pragmatic choice to spread requests over time.
- **Equal jitter:** keeps at least half the ceiling deterministic and randomizes the rest; avoids near-`0` waits, though completion can be slower under certain loads.
- **Decorrelated jitter:** the next wait ceiling depends on the previous wait; spreads timestamps differently, at the cost of tracking prior delay state.

```mermaid
flowchart TD
    A["Initial Vault call"] --> B{"Succeeded?"}
    B -->|"Yes"| DONE["Return result"]
    B -->|"No"| C{"Error eligible for retry?"}
    C -->|"No"| FAIL["Return clear failure"]
    C -->|"Yes"| D{"Attempts and time remaining?"}
    D -->|"No"| FAIL
    D -->|"Yes"| E["Pick jitter within backoff cap"]
    E --> W["Cancellable wait"]
    W --> A
```

**Bounds must accompany jitter:** maximum attempts, maximum total duration, per-request timeouts, concurrency caps, and shared load budgets. Jitter cannot stop unbounded traffic if every pod keeps retrying forever.

## 3. Which Errors Should Be Retried in Vault?

Vault's System API assigns special meanings to certain HTTP status codes; retry decisions must consider **the endpoint and operation type**, not just generic status numbers.

| Outcome | Typical Scenario | Recommended Policy |
| --- | --- | --- |
| `400 Bad Request` | Invalid payload, bad Transit context, invalid request config | **Do not retry unchanged**; fix inputs. |
| `403 Forbidden` | Invalid/expired token, missing Vault ACL, or wrong auth role | Do not keep retrying the same request; resolve auth/policy at the right layer. |
| `404 Not Found` | Wrong mount/path, missing KV secret; sometimes Vault masks resource state | Do not retry unconditionally; inspect path and permissions. |
| `412 Precondition Failed` | Can reflect temporary eventual consistency in Vault Enterprise | Short retry with backoff allowed when context and operation are safe. |
| `429 Too Many Requests` | Quota/rate limit reached on a business API | Retry with backoff + jitter, honoring `Retry-After` if provided and within budget. |
| `500`, `502`, `503`, `504` | Server/proxy failure, cluster temporarily unavailable | Bounded retry **only for eligible operations**; escalate if prolonged. |
| Timeout / connection reset | Network failure, Vault did not respond in time | Retry allowed for **reads**; for writes, execution may have succeeded so enforce idempotency. |
| `501` from `/sys/health` | Vault node is uninitialized | Never treat as transient recoverable by continuous retries. |
| `503` from `/sys/health` | Node is sealed or unavailable | Diagnose and wait for recovery; health differs from retrying business APIs. |

**A critical trap:** `429` on **`/v1/sys/health`** defaults to **normal HA standby**, whereas `429` on a business API can mean quota limits. Never assume every `429` is a rate limit or every `429` is standby. `503` must likewise be cross-checked against health, responses, and overload signals.

If Vault sends a **`Retry-After`** header when rejecting for rate limits, honor the server-suggested delay; some quotas require enabling response headers to emit it. If `Retry-After` exceeds the business deadline, return a degraded/budget-exhausted failure—**do not force a shorter wait to fire early**.

## 4. Safe Re-Reads vs. Issuing New Secrets

Before enabling retries, classify each operation by side effects and what happens if **the server completed execution while the client lost the response**.

| Spring Vault / Vault Operation | Safe to Retry When Response Is Ambiguous? | Reason |
| --- | --- | --- |
| `opsForKeyValue(...).get(...)`, secret read | **Usually yes**, on transient errors | Read operation, issues no new credentials; enforce attempt/timeout caps. |
| `opsForSys().health()` | **Bounded**, depending on probe purpose | Do not poll aggressively; interpret health codes by node role. |
| Transit `decrypt` | **Usually yes**, with same ciphertext/key/context | Cryptographic read operation, issues no credentials; still respect quotas. |
| Transit `encrypt` | **Not by default** when outcome is unknown | Encryption can emit new ciphertext each call; avoid duplicate business writes or inconsistent data. |
| KV v2 `write` | **Conditional** | If write succeeded before timeout, repeating can create a new version; use CAS/readback as needed. |
| `database/creds`, PKI `issue` | **Never automatically** | Each call can create a brand-new lease/credential or certificate. |
| Creating AppRole SecretID, token, response wrapping | **Never automatically** | Can mint extra secrets/tokens; wrappers have single-use semantics. |
| `sys/wrapping/unwrap` | **Never blindly retry** | Token may already be consumed even though the response dropped. |
| Renew/revoke lease or token | **Per specific contract** | Ambiguous outcomes can alter credential state; inspect lease and session. |

**Idempotent** means repeating an operation causes no business effect beyond executing it once. HTTP `GET` is often easier to handle than `POST`, yet **never infer idempotency from HTTP method alone**: understand the endpoint and Vault's response semantics.

For credential-issuing operations, a timeout represents an **indeterminate** state. A certificate-issuing `POST` may already have issued a certificate even though the client never received it. Unconditional retries spawn extra leases/certificates, add load, and complicate cleanup. Design reconciliation workflows, business identifiers, or controlled re-issuance mechanisms.

## 5. Two Load-Reduction Layers: Before First Request and After Failure

### A. Stagger Bootstrap Timing

Each pod can apply a short random startup delay within an approved window **before its first Vault call**. When a rollout starts hundreds of pods, this reduces the chance they all log in or read config simultaneously.

Illustrative example:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class StartupSpread {
    public static void beforeFirstVaultCall() throws InterruptedException {
        long delayMs = ThreadLocalRandom.current().nextLong(0, 3_001);
        Thread.sleep(delayMs);
    }
}
```

This code is **for a blocking bootstrap thread**, never for an event-loop or per-request HTTP thread. If interrupted, propagate the failure or restore the interrupt flag—never swallow it silently. Pick the delay window based on startup SLOs rather than hardcoding 3 seconds everywhere.

### B. Spread Out Retries After Failures

After each retryable transient error, sample a fresh jitter value. Never compute one random delay once and share it across instances. Each instance should schedule waits independently, and you must separate **application-level waits** from automatic retries in HTTP clients/SDKs/proxies to avoid hidden request multiplication.

A simple retry budget:

```text
MAX_ATTEMPTS = 5       # initial call + up to 4 retries
BASE_DELAY = 200 ms
MAX_DELAY = 3 s
TOTAL_BUDGET = 8 s     # excludes initial startup jitter
PER_REQUEST_TIMEOUT = 2 s (example; configured on HTTP client)
```

Total budget must align with the request/workflow deadline. A helper measuring time only **between calls** cannot replace `connect timeout` and `read/response timeout` on the HTTP client.

## 6. Java Pattern: Bounded Retry for Vault **Read** Operations

The snippet below is strictly for relatively idempotent read operations such as reading KV. It must never automatically retry `write`, `issue`, `unwrap`, or credential generation. This Java 17 helper works in Spring Boot with `VaultTemplate`, assuming Spring Web is present for HTTP exception types.

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

public final class VaultReadRetry {

    private static final int MAX_ATTEMPTS = 5;
    private static final long BASE_DELAY_MS = 200L;
    private static final long CAP_DELAY_MS = 3_000L;
    private static final long TOTAL_BUDGET_MS = 8_000L;

    private VaultReadRetry() {}

    public static <T> T call(Supplier<T> readAction) {
        long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(TOTAL_BUDGET_MS);

        for (int attempt = 1; ; attempt++) {
            try {
                return readAction.get();
            } catch (RuntimeException failure) {
                if (attempt >= MAX_ATTEMPTS || !isTransient(failure)) {
                    throw failure;
                }

                long remaining = TimeUnit.NANOSECONDS.toMillis(
                        deadline - System.nanoTime());
                if (remaining <= 0) {
                    throw failure;
                }

                // attempt=1 is the first wait after a failed request.
                long ceiling = Math.min(
                        CAP_DELAY_MS, BASE_DELAY_MS << (attempt - 1));
                long upper = Math.min(ceiling, remaining);
                long jitterMs = ThreadLocalRandom.current()
                        .nextLong(upper + 1L); // Full jitter: [0, upper].

                try {
                    Thread.sleep(jitterMs);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Vault retry interrupted", ex);
                }
            }
        }
    }

    private static boolean isTransient(Throwable failure) {
        // VaultException may wrap the HTTP client's exception.
        for (Throwable cause = failure; cause != null;
                cause = cause.getCause()) {
            if (cause instanceof RestClientResponseException http) {
                int code = http.getStatusCode().value();
                return code == 412 || code == 429
                        || code == 500 || code == 502
                        || code == 503 || code == 504;
            }
        }

        // Treat transport errors as retryable only when the caller confirmed
        // this is a safe READ. Never apply this branch to POST.
        for (Throwable cause = failure; cause != null;
                cause = cause.getCause()) {
            if (cause instanceof ResourceAccessException) {
                return true;
            }
        }
        return false;
    }
}
```

Key considerations for production code:

1. This helper tracks only **attempt count and sleep intervals**. Configure per-request timeouts, cancellation, and deadlines on the Spring Vault HTTP client. If one call hangs too long, total elapsed time can still exceed `TOTAL_BUDGET_MS`.
2. It inspects the cause chain because Spring Vault can wrap exceptions, yet **not every HTTP error preserves its original cause**. Test against your exact Spring Vault version; when status cannot be determined, this helper refuses to retry to avoid looping on misconfigurations.
3. For quota `429` carrying `Retry-After`, this illustrative helper **does not** yet parse that header; production code should honor the header within overall budget constraints.
4. `Thread.sleep` is suitable only for bounded bootstrap/background workers. For WebFlux or async requests, use non-blocking schedulers/timers.
5. Add a **bulkhead/semaphore** and retry metrics to cap total concurrent load when multiple requests inside the same instance fail together; the limits above apply per single call.
6. Never wrap non-idempotent operations with this helper merely because they throw `RuntimeException`.

Reading KV v2 via `VaultOperations`:

```java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

public final class RuntimeConfigurationReader {
    private final VaultOperations vault;

    public RuntimeConfigurationReader(VaultOperations vault) {
        this.vault = vault;
    }

    public VaultResponse read() {
        VaultResponse response = VaultReadRetry.call(
                () -> vault.opsForKeyValue(
                        "config", KeyValueBackend.KV_2)
                        .get("orders/runtime"));
        if (response == null || response.getData() == null) {
            // A genuinely missing secret is not a transient failure.
            throw new IllegalStateException("Required config is missing");
        }
        return response;
    }
}
```

In production configuration, `config` is the **KV v2 mount**, while `orders/runtime` is the relative path; Spring Vault inserts `/data/` for the KV v2 API automatically. Never probe alternative mounts randomly to "recover" from errors; mount selection is an authorization decision, not backoff.

## 7. Workload Authentication: Avoid Re-Logging In per Secret

Spring Vault uses `ClientAuthentication` to log in to Vault and manages tokens through `SessionManager`. `VaultTemplate` should be reused as a long-lived bean. In standard Spring setups, `LifecycleAwareSessionManager` schedules renewals for renewable tokens and handles token lifecycles per configuration; `SimpleSessionManager` does not auto-renew.

Common mistakes that inflate bootstrap load:

- Creating a fresh `VaultTemplate`/login client for every `get()` call, flooding Vault with logins and failing to reuse sessions.
- Discarding the session on any KV read error and **re-logging in on every retry**, even when the token is still valid.
- Mixing multiple auth mechanisms (AppRole, Kubernetes) without separating token/namespace scopes, causing one workload's session to overwrite another's.
- Ignoring token max TTL, causing an entire fleet of pods to expire together and re-authenticate simultaneously.
- Spawning extra `SecretLeaseContainer` instances or schedulers per request, multiplying renewals/rotations unnecessarily.

```mermaid
sequenceDiagram
    participant Pod as Java Pod
    participant Session as SessionManager
    participant Vault as Vault
    Pod->>Session: Obtain session token
    Session->>Vault: Log in when needed
    Vault-->>Session: Token and TTL
    Session-->>Pod: Valid active token
    Pod->>Vault: Read KV using token
    Vault-->>Pod: Secret
    Note over Session,Vault: Renew/re-login per lifecycle, not on every read
```

**Do not add unbounded retries to token renewal.** Leases and tokens have real lifetimes. If renewal misses its window, credentials may be revoked, halting dependent tasks. Monitor TTL, renewal latency, error counts, and re-login triggers; stagger renewals across pods when scheduling permits.

## 8. Preventing Thundering Herds in Kubernetes and Spring Boot

No single backoff number fits every cluster. Coordinate **rollout strategy, readiness, traffic, and Vault capacity**.

| Mechanism | Effect | Condition |
| --- | --- | --- |
| Rolling update with bounded `maxSurge` | Caps how many new pods start per wave | Do not starve unrelated deployments sharing rollouts. |
| Jitter before initial login/read | Spreads initial burst | Keep short enough not to breach startup SLOs. |
| Backoff + full jitter on error | Desynchronizes subsequent retries | Permit only on safe retryable operations. |
| Timeouts + retry budget | Prevents requests from hanging indefinitely | Combine with an overall bootstrap deadline. |
| Per-instance semaphore/bulkhead | Caps concurrent Vault requests inside a pod | Monitor queue depth and slot-wait timeouts. |
| Controlled refresh/caching | Eliminates redundant KV reads | Requires explicit TTL and secret rotation plan. |
| Vault Agent where appropriate | Offloads part of auth/reading/renewal from the app | Do not assume the agent eliminates all cluster traffic. |
| Vault-side rate-limit quotas | Protects the cluster from misbehaving clients | Clients must handle rejections and honor quotas. |

**Liveness probes must not depend directly on Vault reads.** If Vault blips and every pod restarts, each restart triggers new logins and reads, creating a feedback loop that multiplies load. Readiness may report `not ready` when the app **strictly requires** valid secrets before serving traffic. Depending on business needs, some apps can continue serving non-Vault routes using valid credentials in a controlled degraded mode.

Example Spring Boot Actuator probe (assuming the readiness endpoint is enabled):

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

This YAML **does not automatically enable** Actuator readiness; matching application configuration is required. Keep liveness independent of transient dependency errors. For large fleets, coordinate rollouts across namespaces/deployments so aggregate load stays within Vault quotas.

## 9. Specific Rules for KV, Transit, PKI, and Dynamic Credentials

### KV v2

KV reads are strong candidates for bounded retries. KV v2 writes with CAS are different: if the initial write succeeded and the response dropped, repeating with the old CAS is rejected. That can be a **signal that an earlier write succeeded**, yet you still need readback/version validation rather than bumping to the new CAS and writing again blindly.

### Transit

Calling `decrypt` with the same ciphertext, key, and context is generally safe to retry on network failures. `encrypt` can generate fresh ciphertext every call; even with identical plaintext and key, do not expect byte-identical outputs. Applications must decide whether repeating encryption fits the business transaction, especially if an earlier result was already persisted.

### Database Dynamic Secrets and PKI

Endpoints issuing dynamic credentials or certificates create new resources accompanied by leases or certificate lifecycles. Blind retries after timeouts can spawn **multiple credentials or certificates**, increasing load and cleanup overhead. Clearly separate *pre-request* errors from *post-send unconfirmed* errors; the latter require reconciliation per your issuance workflow.

### AppRole SecretID, Wrapping, and Tokens

Creating SecretIDs, tokens, and `response wrapping` also carry side effects. In particular, wrapping tokens are **single-use unwrap**: if Vault processed unwrap and the response dropped, retrying the old token cannot recover the secret. Investigate and **issue a new wrapped token via a trusted process**, never turning unwrap into an auto-retried call.

## 10. Real-World Scenario: Deploying 300 Pods

Suppose each pod needs one login and two KV reads at startup. If 300 pods start simultaneously, Vault can receive **900 near-simultaneous requests** right at boot, before counting token renewals or retries.

An improved design includes:

1. Roll out in small batches via deployment policies; avoid launching 300 new pods simultaneously unless required.
2. Have each pod pick startup jitter within a window sized to SLOs and measured Vault capacity.
3. Reuse `VaultTemplate`/`SessionManager` per pod; read and cache required secrets with explicit lifecycles.
4. Retry KV reads only on transient errors using backoff + full jitter, bounded attempts, and deadlines.
5. On config/policy `403`, `400`, or `404`, **fail fast with diagnostics** rather than probing paths or trying other tokens.
6. Treat dynamic credentials, PKI, and wrapping as side-effecting operations with reconciliation and controlled re-issuance.
7. If Vault stays unavailable past budget, keep pods unready per business requirements, alert, and let deployment/recovery automation decide next steps.

The figure 900 is a **back-of-the-envelope initial request count**, not a forecast of Vault throughput. Tune limits using load tests on your actual cluster, auth method, network latency, quotas, and storage configuration.

## 11. Integration Testing and Load Simulation

A reliable test suite verifies both **recovery after transient errors** and **refusal to retry inappropriately**. Use an HTTP mock server to test Java helpers, and a test Vault cluster to verify authentication, quotas, leases, and pod startup behavior.

| Case | Stimulus | Expected Result |
| --- | --- | --- |
| R01 | KV read: first `503`, next `200` | Retries with jitter, returns data, stays within budget. |
| R02 | KV read: `403` | Fails immediately in one call; no infinite re-logins. |
| R03 | KV read: `404` | No unconditional retry; reports missing path/secret. |
| R04 | KV read: `429` quota | Bounded retry; honors `Retry-After` when header is present. |
| R05 | Vault Enterprise temporary `412` | Bounded retry with backoff; inspect outcome. |
| R06 | Connection reset during read | Eligible for retry; restores interrupt/deadline state properly. |
| R07 | HTTP client always returns `503` | Caps at configured attempts; returns error instead of looping. |
| R08 | Many pods start concurrently | Login/read timestamps spread out; concurrency and quotas respected. |
| R09 | `pki/issue` succeeds in Vault then response drops | Does not auto-issue a second certificate. |
| R10 | `sys/wrapping/unwrap` times out after server processing | Does not blindly retry old token. |
| R11 | Token expires and renewal fails | Session lifecycle handles properly; never uses expired secrets. |
| R12 | Quota `429` vs. health standby `429` | Classified by endpoint; does not lump all 429s together. |

### How Do You Test Randomized Algorithms?

Do not write unit tests asserting an **exact** random millisecond count. Separate *ceiling calculation*, jitter generation, and sleeping into injectable components; use a `Clock`, fake scheduler, or deterministic random source in tests to verify:

- Delay ceilings grow 200 → 400 → 800 ms and never exceed 3 seconds.
- Sampled delays always stay within `[0, ceiling]` and never exceed remaining budget.
- Attempt count and total budget are always enforced.
- HTTP 400/403/404 never enter the retry branch.
- When the thread is interrupted, execution stops and restores the interrupt flag.
- Across simulated multi-instance runs, instances do not share identical fixed retry schedules.

In load tests, watch **requests/sec to Vault over time**, p95/p99 latency, login success rate, 429/5xx counts, retry counts, and time to readiness. Do not look solely at single-pod startup time.

## 12. Monitoring and Reducing Operational Risk

Useful metrics include: `vault_request_total` split by operation and status, `vault_retry_total` by reason, in-flight request count, quota rejection rate, login duration, token renewal failures, lease renewal lag, pods waiting on Vault, and secret cache age. Classify errors by endpoint group (KV read, Transit decrypt, PKI issue, etc.) and application scope, omitting full secret paths if they contain sensitive identifiers.

When high-load alerts fire:

- Inspect the Vault cluster, HA active/standby, seal status, network, quotas, and storage; health codes differ from business APIs.
- Slow down or pause rollouts; cap concurrent clients.
- Verify no **multi-layer** retry loops exist (Spring Vault, HTTP client, proxy, app loop, Kubernetes restarts).
- Use logs and traces with non-sensitive request/correlation IDs; never log tokens, SecretIDs, plaintext, ciphertext, lease credentials, or HTTP bodies containing secrets.
- After the incident, audit credentials/leases/certificates that may have been issued during indeterminate requests.

**Never disable TLS or widen Vault ACLs to make retries "succeed".** Security/configuration defects must be fixed at their root; retrying them only hides the bug and adds load.

## 13. Self-Check Questions

1. Why do a fixed 1-second wait or exponential backoff without jitter still produce synchronized request spikes?
2. With `base=200 ms`, multiplier `2`, `cap=3 s`, what is the ceiling on the third retry? Which interval does full jitter sample from?
3. Why does a `429` from `/sys/health` differ from a quota `429` on a KV read endpoint?
4. Why are KV reads usually safe to retry while `pki/issue` or `unwrap` must not be blindly retried on timeout?
5. How does a retry budget differ from a per-HTTP-request timeout?
6. Why does creating a new `VaultTemplate` and logging in on every read worsen a "thundering herd"?
7. If pods restart every time Vault blips, are readiness and liveness designed properly?
8. Which metrics prove that jitter actually reduced peak load on Vault?

**Completion criteria:** learners can separate retryable errors from configuration bugs requiring fixes; apply exponential backoff with jitter capped by attempts/deadlines/concurrency; protect side-effecting operations; and verify via tests/metrics that simultaneous rollouts do not cause Spring Vault to trigger an overloading request storm.

## References

- HashiCorp — [Vault HTTP API](https://developer.hashicorp.com/vault/api-docs): meaning of HTTP statuses such as `412`, `429`, and `503`.
- HashiCorp — [Vault quotas](https://developer.hashicorp.com/vault/docs/enterprise/quotas): request limits and cluster protection mechanisms.
- HashiCorp — [Vault rate-limit response headers](https://developer.hashicorp.com/vault/api-docs/system/quotas-config): optional headers including `Retry-After`.
- Spring Vault — [Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): reusing clients and managing sessions.
- Spring Vault — [Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): lease lifecycles, tokens, and renewal scheduling.
- AWS Architecture Blog — [Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/): why jitter reduces synchronized contention.
