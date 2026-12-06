# Running Multiple Application Versions and Its Impact on Token and Lease Counts

In the **Observability and Performance** chapter, we examine what happens when a Java application using **Spring Vault** runs multiple versions in parallel: rolling updates, canary deployments, blue-green deployments, or replica scale-ups. For a window of time, new-version Pods have already logged in to Vault while old-version Pods are still running. Each instance may hold tokens, request leased database credentials, use PKI, Transit, or Vault Agent.

**Adding application versions does not directly create tokens or leases; the number of active authentication sessions, dynamic secret issuance calls, and resource lifecycles determine the growth.** Understanding this principle helps forecast Vault load before rollouts, prevent token/lease spikes, and distinguish normal scaling from resource leaks after Pods terminate.

In the **SPRING_VAULT** module, Java applications access HashiCorp Vault via `VaultTemplate`/`VaultOperations`, authenticate by workload identity, and use KV secrets, tokens/leases, Transit encryption, and PKI. This lesson ties those topics together to:

- Estimate token counts, dynamic leases, and request volumes when running multiple versions.
- Distinguish token renewal from re-login, and lease renewal from issuing new credentials.
- Understand the management scope of `LifecycleAwareSessionManager`, `SecretLeaseContainer`, and Vault Agent.
- Measure Vault, Spring Boot, and Kubernetes metrics accurately during deployments.
- Design safe rollouts, cleanup, alerting, and load tests.

## 1. Which Entities Need to Be Counted?

Vault does not natively know image tags like `orders:v1` or `orders:v2`. Vault tracks **logins, tokens, API requests, and leases**. Every application, version, or process is simply a source generating those operations.

| Entity | Example | Which Resources Can It Increase? |
| --- | --- | --- |
| Replica/Pod | 20 v1 Pods, 5 v2 Pods | Additional processes that may log in and read secrets |
| Spring Vault client/session | One `LifecycleAwareSessionManager` per JVM | One token session, or re-login when no longer renewable |
| Vault Agent sidecar | One Auto-Auth Agent per Pod | An independent token session alongside the Java client |
| Dynamic database secret | `database/creds/orders-readonly` | Each issuance can create a separate credential and lease |
| KV v2 read | `secret/data/orders/config` | Data read request; normally creates no new dynamic lease |
| Transit encrypt/HMAC | `transit/encrypt/orders-key` | Per-payload API traffic; creates no dynamic credential lease |
| PKI issue/sign | `pki/issue/orders-server` | New certificate; leased or not depending on role/backend config |

**Never assume one incoming HTTP request creates one Vault token.** A `VaultOperations` client configured for session reuse can perform thousands of KV reads using the same token. Conversely, a Pod running both Vault Agent Auto-Auth and direct Spring Vault login can hold two independent tokens.

### Tokens Differ from Leases

A **Vault token** is the output of authentication, carrying policies and lifetimes. For **service tokens**, Vault stores state and supports TTL/renew/revoke. **Batch tokens** carry lower storage overhead but omit many service-token features, notably individual token renewal/revocation and accessors in the same form. Do not switch to batch tokens merely to shrink metrics if the application relies on service-token lifecycles.

A **lease** tracks the lifetime of dynamic secrets and service tokens. For example:

~~~text
Pod v2 / Spring Vault session
    |
    +-- Kubernetes/AppRole login --> service token (TTL)
    |                               |
    |                               +-- GET database/creds/orders --> DB lease A
    |                               +-- GET database/creds/orders --> DB lease B
    |                               +-- GET secret/data/orders/config --> KV data
    |
    +-- Transit encrypt request --> ciphertext, not a DB lease
~~~

Two calls to `database/creds/orders` normally create two sets of database credentials with two leases, even under the same token. Reading KV v2 normally issues no dynamic lease. Therefore counting API calls alone cannot tell you total leases.

### Four Distinct Lifecycle Events

| Event | Nature | Does Resource Count Grow? |
| --- | --- | --- |
| Token **renew** | Extends existing token within allowed limits | Does not create a new token |
| Token **re-login** | Re-authenticates to obtain another token | Can increase temporarily while old token remains alive |
| Dynamic lease **renew** | Extends an issued credential's lease | Usually keeps the same lease/credential |
| Dynamic secret **rotation** | Requests a new credential on change/expiry | Can create a new lease overlapping the old lease |

When a service token is revoked or expires, dynamic leases tied to that token may also be revoked. Still, killing a Pod does not mean Vault instantly receives a revoke call; if graceful cleanup fails, Vault's TTL/expiration mechanism must clean it up later.

## 2. How Rolling Updates, Canaries, and Blue-Green Deployments Affect Counts

| Rollout Strategy | Concurrent Running Pods | Vault Resource Characteristics |
| --- | --- | --- |
| **Rolling update** | v1 and v2 overlap partially; may exceed desired replicas within surge limits | Peak depends on `maxSurge`, readiness, draining, and TTL |
| **Canary** | Small v2 group alongside v1 | Tokens/leases scale with **Pod count**, not just v2 traffic share |
| **Blue-green** | Both full application fleets may run simultaneously | Peak tokens/leases can nearly double if configured identically |

A canary receiving only **5% of traffic** can still run multiple Pods, each logging in to Vault and issuing dynamic secrets at startup. Likewise, a blue-green deployment receiving zero user traffic yet can still create nearly a full second fleet's worth of tokens/leases if `readiness` fetches secrets before opening traffic gates.

~~~mermaid
sequenceDiagram
    participant K as Kubernetes Deployment
    participant O as Pod v1
    participant N as Pod v2
    participant V as Vault
    K->>N: Start Pod v2
    N->>V: Login with workload identity
    V-->>N: Service token v2
    N->>V: Read KV / request DB credentials
    V-->>N: Secret + new lease if dynamic secret
    K->>K: v2 passes readiness
    K->>O: Drain traffic and terminate v1
    O->>V: Shutdown / revoke if successful
    Note over O,V: If Pod dies abruptly, resources can persist until TTL
~~~

Peak usage occurs **after new Pods acquire tokens/leases and before old tokens/leases disappear**. Consequently, token and lease graphs often drop more slowly than v1 Pod count graphs.

## 3. Estimating Token and Lease Counts Before Deployment

For each version `v`, define:

| Symbol | Meaning |
| --- | --- |
| `P_v` | Active Pods/instances |
| `S_v` | Independent Vault auth sessions per Pod (Java, Agent, etc.) |
| `D_v` | Average dynamic secret leases held per Pod |
| `T_old` | Tokens from stopped instances that are still valid |
| `L_old` | Dynamic leases from old instances not yet expired/revoked |

**Approximate** budgets:

\[
T_{\text{active}} \approx \sum_v P_v \times S_v + T_{\text{old}}
\]

\[
L_{\text{dynamic}} \approx \sum_v P_v \times D_v + L_{\text{old}}
\]

When those tokens are **service tokens**, a simplified model for leases tracked by Vault is:

\[
L_{\text{tracked}} \approx T_{\text{service}} + L_{\text{dynamic}} + L_{\text{other}}
\]

This is a **capacity budgeting** formula, not an exact identity across every metric. Batch tokens do not incur the same token-store cost as service tokens; backends, namespaces, replication, irrevocable leases, and real TTL states all influence totals.

### Concrete Numeric Example

Suppose `orders-api` runs 20 v1 Pods. Each Pod:

- Uses **one** Spring Vault session with one service token.
- Requests **one** dynamic database credential and maintains one lease for it.
- Runs no Vault Agent and has no leftover leases from prior rollouts.

| State | Pod v1 | Pod v2 | Service Tokens | DB Leases | Estimated Tracked Leases |
| --- | ---: | ---: | ---: | ---: | ---: |
| Steady state | 20 | 0 | 20 | 20 | 40 |
| Rolling, +5 v2 Pods | 20 | 5 | 25 | 25 | 50 |
| Blue-green, both fleets at 20 Pods | 20 | 20 | 40 | 40 | 80 |
| Complete with full cleanup | 0 | 20 | 20 | 20 | 40 |

If those 25 Pods at rolling peak also run **an Auto-Auth Vault Agent per Pod** while Java still logs in separately, the estimate becomes **50 service tokens**. If only Java requests DB credentials, DB leases remain 25, giving **75** tracked leases under this model. If the Agent also fetches DB credentials independently, DB leases climb further. Always inventory **the owner of each request** rather than extrapolating from version names.

If v1 Pods are force-killed without token cleanup, old unexpired tokens/leases coexist with v2 and push measurements higher than the table. That is why you must watch both **running Pod count** and **unexpired resources**.

### Estimating Startup Request Waves

Suppose a Pod needs at least 1 login, 3 KV reads, and 2 dynamic credential requests—**6 Vault requests/Pod** total. When 30 Pods start over 10 seconds:

\[
R_{\text{startup}} \approx \frac{30 \times 6}{10} = 18\ \text{requests/second}
\]

This is only the average across those listed API calls: it omits token lookups, retries, renewals, Transit/PKI, multi-step auth, or other calls. Spreading 30 Pod startups across 2 minutes lowers the average rate substantially; still monitor **short-window peaks**, not just the whole-rollout average.

## 4. Spring Vault Manages Tokens at JVM Scope

### `LifecycleAwareSessionManager`

Spring Vault provides `LifecycleAwareSessionManager` to acquire tokens via `ClientAuthentication`, track TTLs, renew tokens, and re-login when necessary. Within one process, the manager coordinates multiple threads requesting tokens instead of minting a fresh token per request.

Key scaling behaviors:

1. **Each JVM/Pod is its own session scope**; two Pods sharing a Kubernetes service account normally perform two logins and hold two separate tokens.
2. When a Spring-managed `VaultOperations` and session manager are reused via dependency injection, thousands of KV reads share one valid token.
3. If application code constructs multiple independent `VaultTemplate`, `ClientAuthentication`, and `SessionManager` instances inside one process, login sessions can exceed Pod count.
4. `LoginToken`s returned by login methods have lifecycles managed by `LifecycleAwareSessionManager` and can be revoked on clean manager shutdown. Static `VaultToken`s have different semantics: Spring Vault docs note the manager does not automatically revoke such tokens the way it revokes `LoginToken`s.
5. If a process receives `SIGKILL`, loses its node, or terminates mid-shutdown, cleanup may not run; finite TTLs remain an essential fallback.

**Token renewal does not mint a new token.** Token counts rise due to **re-logins**, restarts, or independent session managers—especially when old tokens have not yet been revoked or expired.

### `SecretLeaseContainer` Manages Dynamic Secrets

`SecretLeaseContainer` tracks `RequestedSecret`s, renews/rotates leases, and emits listener events. Multiple identical registrations **within one container** are coalesced per its semantics; **separate Pods do not share containers** or leases.

| Behavior | Meaning |
| --- | --- |
| `start()` | Begins tracking/fetching registered secrets |
| `renew(...)` | Renews eligible leases |
| `rotate(...)` | Fetches new secrets per rotation policy |
| `stop()` | Stops background activities; not equivalent to revoking all leases |
| `destroy()` | Performs container lease cleanup/revocation on lifecycle completion |

For example, 20 Pods each registering `database/creds/orders-readonly` normally receive 20 independent dynamic credential sets. During rotation, one Pod can briefly hold both old and new credentials. A Spring Vault renewal/rotation event does not mean **HikariCP/JDBC connection pools have already adopted the new credentials**: pool/client updates require dedicated design and testing.

### Vault Agent Can Add Another Token

~~~text
Pod orders-v2
  +-- Spring Boot: Spring Vault auth -> Token A
  |                                  +-- DB lease(s) if any
  +-- Vault Agent: auto_auth -------> Token B
                                     +-- KV/DB/PKI templates if configured
~~~

If Java only reads files rendered by the Agent, it might not need session/token A at all. If Java needs per-payload Transit encryption while the Agent manages KV files, running both makes sense but must be accounted for. Avoid having both the Agent and Java rotate the same credential without a clear lifecycle owner.

## 5. Why Scaling Down Does Not Make Leases Vanish Immediately

A Pod deletion event **does not prove**:

- The Spring context closed cleanly and the session manager/lease container ran cleanup.
- Vault received and finished processing the revocation request.
- The database backend revoked the old username/password.
- Connection pools in the old Pod drained every in-flight transaction.
- Telemetry updated instantaneously after the operation finished.

A controlled rollout sequence:

1. Start v2 in waves, waiting for readiness to prove auth and required secrets are ready.
2. Stop routing new traffic to v1 and give in-flight requests time to finish.
3. Close database/HTTP clients and the Spring context in order, letting token/lease components clean up.
4. Watch v1 Pod count fall alongside token counts and lease counts over time, accounting for metric lag.
5. If counts do not return to baseline after the expected TTL window, inspect tokens/leases **by exact owner and scope** before revoking.

A common failure mode is a crash-looping service: new Pods keep logging in and requesting credentials while old Pods die before cleanup, driving lease counts up even though Ready replicas stay flat. **Overly long TTLs** prolong the bloat; overly short TTLs inflate renewal/rotation traffic or cause mid-request expiration failures. Pick a TTL balanced against processing times, restarts, network delays, and security goals.

Never revoke old tokens before old Pods' connection pools and requests have drained: Vault can revoke dynamic leases attached to that token, invalidating database credentials mid-transaction.

## 6. Observing Three Layers on One Timeline

~~~mermaid
flowchart LR
    K[Kubernetes: Pod v1/v2, Ready, Terminating] --> D[Rollout dashboard]
    A[Java: auth, read, renew, rotate, errors, latency] --> D
    V[Vault: tokens, leases, expiration, rate limits] --> D
    D --> O[Distinguish normal surge from lifecycle leaks]
~~~

### Built-In Vault Metrics

| Metric | Use | Interpretation Caveats |
| --- | --- | --- |
| `vault.token.count` | Unexpired/unrevoked tokens in token store | Updated periodically, e.g., every 10 minutes; not real-time Pod count |
| `vault.token.count.by_auth` | Service tokens grouped by auth method | Check Kubernetes/AppRole; labels and availability vary by version |
| `vault.expire.num_leases` | Leases eligible for eventual expiration | Includes both token leases and dynamic leases, not just DB |
| `vault.expire.num_irrevocable_leases` | Leases that could not be auto-revoked | Not a substitute for total active leases |
| `vault.expire.leases.by_expiration` | Buckets of leases nearing expiration | Forecasts expiration/revocation waves |
| `vault.expire.register`, `vault.expire.register-auth` | Cost of registering leases/token leases | Detects registration pressure during scale-outs |
| `vault.expire.renew`, `vault.expire.renew-token` | Renewal processing time | Separates renewals from fresh logins |
| `vault.expire.lease_expiration`, `vault.expire.lease_expiration.error` | Expiration successes and errors | Tracks cleanup backlogs/failures |

Metric names in Vault docs often use dots, while Prometheus exporters may emit underscores such as `vault_expire_num_leases`. Check actual metric names in your cluster's monitoring before writing PromQL/alerts. Never assume every metric/label is enabled by default.

A monitoring service with dedicated permissions can scrape `GET /v1/sys/metrics`:

~~~bash
# Run only with a protected monitoring token; never log the token.
curl --silent --show-error --fail \
  --header "X-Vault-Token: $VAULT_MONITORING_TOKEN" \
  "$VAULT_ADDR/v1/sys/metrics?format=prometheus"
~~~

This endpoint must be configured, access-controlled, and TLS-protected; query the right node/namespace per your Vault architecture. **Never grant cluster-wide metrics read permissions to an application token that only needs to read KV.**

### Pitfalls of `sys/leases/count`

`GET /v1/sys/leases/count?type=irrevocable` **counts only irrevocable leases**, not all active leases. Use `vault.expire.num_leases` to track total expirable leases, alongside `vault.expire.num_irrevocable_leases` when needed.

`LIST /sys/leases/lookup/<prefix>` can list lease IDs, but requires `sudo`, adds load, and exposes sensitive metadata. Never use cluster-wide list operations as a routine dashboard source. `sys/leases/tidy` and `revoke-prefix` are heavy administrative commands, not routine ways to make lease graphs look "tidy" after a rollout.

### Spring Boot Application Metrics

Metrics to instrument yourself rather than assuming Spring Vault exports them out of the box:

- Login attempts, login failures, and token renewal/re-login events by application version.
- KV reads, DB credential fetches, Transit/PKI calls: request durations, `403`/`429`/`5xx` errors, and timeouts.
- Number of tracked `RequestedSecret`s **per instance**; lease renew/rotation/error events.
- Time from container start until Vault dependencies satisfy readiness.
- Timestamp when application connection pools or TLS contexts **apply new credentials/certificates**, not only when Vault issued them.

You can use Micrometer with custom names like `app_vault_login_attempts_total`, `app_vault_dynamic_lease_registrations`, and `app_vault_read_duration_seconds`. These are custom metric examples, **not** default metrics emitted by Spring Vault. Keep tags low-cardinality: `service`, `environment`, `version`, and `operation` from a predefined set. Never put raw tokens, lease IDs, SecretIDs, passwords, secret-bearing URLs, or request payloads in metrics/logs/traces.

## 7. Java Example: Shared Vault Client with Secret-Free Telemetry

Example using Java 17+, Spring Vault, and Micrometer. The `VaultOperations` bean is preconfigured with workload authentication and TLS trust. The service reads a KV v2 secret via the **injected client**, measuring duration and failure counts without logging in per HTTP request.

~~~java
import java.util.Map;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersConfigReader {

    private final VaultKeyValueOperations kv;
    private final Timer readTimer;
    private final Counter failures;

    public OrdersConfigReader(VaultOperations vault, MeterRegistry meters) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
        this.readTimer = Timer.builder("app.vault.kv.read")
                .tag("operation", "ORDERS_CONFIG_READ")
                .register(meters);
        this.failures = Counter.builder("app.vault.kv.failures")
                .tag("operation", "ORDERS_CONFIG_READ")
                .register(meters);
    }

    public String apiKey() {
        return readTimer.record(() -> {
            try {
                VaultResponse response = kv.get("orders/config");
                if (response == null) {
                    throw new IllegalStateException(
                            "Required Vault configuration missing");
                }
                Map<String, Object> data = response.getRequiredData();
                Object value = data.get("apiKey");
                if (!(value instanceof String key) || key.isBlank()) {
                    throw new IllegalStateException(
                            "Required configuration field missing");
                }
                return key; // Return to internal business caller only.
            } catch (RuntimeException ex) {
                failures.increment();
                throw ex; // Upper layer handles error safely.
            }
        });
    }
}
~~~

This snippet measures only **KV read timing/errors**, not token/lease lifecycles. To observe logins/renewals and lease events, attach listeners/instrumentation compatible with your Spring Vault version. Never call `log.error(..., ex)` or print raw responses when exceptions could carry sensitive data.

If the application caches KV results, Vault request counts will be lower than business secret usages. Caching reduces load, provided it is paired with refresh lifetimes, staleness policies, and behavior during temporary Vault disconnects.

## 8. Reducing Load Peaks While Multiple Versions Run

### Limiting Simultaneously Starting Pods

An illustrative Deployment rollout configuration:

~~~yaml
# Spec excerpt, not a complete Kubernetes manifest.
spec:
  replicas: 20
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 5
      maxUnavailable: 0
~~~

Hold on! Notice in the source file line 334 had `~~~yaml` and line 343 had `~~~` (matching tilde fences!). Make sure we close with `~~~`, not ` ``` `! Good catch—let's double check line 334 and 343 of source: both are `~~~`. Let's make sure we keep `~~~` exact.

Continuing translation:
Under normal rollouts, the controller can spin up up to 5 extra Pods above desired replicas; terminating Pods and readiness still affect actual live Pod count. This setting **does not directly cap Vault requests per Pod**. If each Pod requests multiple credentials and retries concurrently, request peaks can still be huge.

Useful mitigations:

1. **Reuse one session manager** and `VaultOperations` per process. Never construct Vault clients or log in per request.
2. **Bound concurrency and startup rate** by total Vault requests/Pod; add jitter where renewal/rotation schedules might synchronize.
3. **Choose balanced TTLs:** too short raises renewal/rotation traffic; too long keeps tokens/leases alive after Pods die.
4. **Manage dynamic credentials by lifecycle:** avoid issuing multiple credentials within the same Pod for the same need unnecessarily, while preserving isolation across distinct workloads.
5. **Monitor startup readiness** and back off on Vault 429/timeouts; prevent all Pods from re-logging in simultaneously.
6. **Coordinate Vault Agent alongside Java:** define who reads KV, who requests DB credentials, who owns rotation, and who closes tokens/leases.
7. **Drain before shutdown:** never revoke credentials that old Pods still use for active transactions.

### Rate Limits and Lease Count Quotas

Vault offers configurable **rate limit quotas** to bound API traffic per namespace/mount/path scope. When hitting limits or encountering outages, applications can receive 429s and must retry with backoff, jitter, deadlines, and max attempts.

**Lease count quotas** depend on Vault version/edition; HashiCorp docs describe this feature for Enterprise. Hitting a lease quota can fail new credential issuance calls while static KV reads still succeed. Never guess the cause from 4xx counts alone: check active configured quotas alongside audit logs and metrics.

Do not mechanically switch from service tokens to batch tokens: batch tokens do not support renewal and have different lease semantics. Choose token types matching auth methods, TTLs, policies, and recovery requirements.

## 9. Spotting Anomalies on Dashboards

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Tokens/leases rise as v2 rolls out | Normal surge with both versions running concurrently | Compare v1/v2 Pod counts and sessions/leases per Pod |
| Tokens double relative to Pod count | Both Java and Agent logging in, or multiple session managers | Inventory Auto-Auth and Java client identities |
| Tokens flat yet DB leases climb | One token requesting multiple credentials, rotation overlap | `database/creds` endpoint calls, `RequestedSecret` registrations |
| Tokens keep rising after rollout | Crash loops/re-logins, shutdown skipping cleanup | Restart counts, login rates, TTLs, and token revoke events |
| Leases drop slowly after scale-down | Long TTLs, cleanup errors, or metric lag | Lease lifetimes, expire/revoke errors, scrape intervals |
| Vault latency/429s spike during canary | Login bursts, rate quotas, storage/audit bottlenecks | Per-endpoint RPS, quotas, register/renew times |
| Database runs out of accounts/connections | Credentials and pools multiplying with Pod count | DB engine leases, max connections, Hikari pool sizes |
| `vault.token.count` lags by minutes | Metric updates periodically | Recent login events and application metrics |
| `sys/leases/count` looks very low | Counting `irrevocable` only, not all leases | Use `vault.expire.num_leases` and check lease types |

**Do not jump to calling something a "lease leak" one second after a rollout finishes.** Account for TTLs, metric lag, remaining terminating instances, rotation state, and other workloads sharing Vault. Conversely, never ignore steady upward drift once Pod counts stabilize.

## 10. Hands-On Rollout Integration Testing

Prepare a **dedicated lab environment**: a test Vault instance, KV v2 `secret/`, a dynamic database role, and a Spring Boot service with workload auth. Use dummy values—never put real tokens or passwords into test outputs.

1. **Baseline:** run 4 v1 Pods, each with one Spring Vault session and one database lease; measure Ready Pods, login events, token/lease metrics, and KV reads.
2. **Canary:** add 2 v2 Pods; expect tokens/DB leases to rise roughly in step with the 2 new Pods, accounting for metric refresh intervals.
3. **Blue-green:** keep 4 v1 Pods and scale v2 up to 4 Pods; measure peak tokens, leases, startup RPS, latency, and DB connections.
4. **Graceful scale-down:** drain v1, close Spring contexts cleanly, and observe the drop; verify against TTLs and lease revocation/expiration.
5. **Crash test:** force-kill a lab Pod abruptly and observe surviving tokens/leases until Vault expires them at TTL.
6. **Vault errors:** inject timeouts and 429s during startup/rotation; verify retry/backoff and readiness without request storms.
7. **Dual client:** add Vault Agent Auto-Auth inside the Pod, confirm token counts rise above the Java-only baseline, and verify which component owns DB credential issuance.

| Case | Passing Criteria |
| --- | --- |
| 4 v1 Pods, one session/Pod | Roughly 4 service tokens and 4 DB leases belonging to the lab, plus any baseline noise |
| Adding 2 v2 Pods | Grows with new Pod count, not canary traffic percentage |
| Each HTTP request reads KV only | Creates no extra dynamic DB leases when reusing sessions |
| Token renew | Does not create a new token from the renewal itself |
| Token re-login | Issues a new token, while the old token cleans up per lifecycle |
| Graceful shutdown | Spring-managed resources clean up per contract and permissions, subject to telemetry lag |
| Force kill | Tokens/leases may survive until TTL despite Pod loss |
| Quota/429 error | App uses backoff/jitter, no infinite concurrent retries |
| Vault Agent + Java | Session/token counts reflect both if both log in independently |

Do not assert exact per-second counts when metrics update periodically, TTLs vary, and other cluster workloads exist. Use a dedicated lab namespace/mount, record a pre-test baseline, and compare deltas over appropriate windows. Avoid running `revoke-prefix` on shared mounts.

## 11. Pre-Release Checklist

- [ ] Calculated concurrent v1/v2 Pods, `maxSurge`, canary duration, and blue-green overlap.
- [ ] Identified independent Vault sessions per Pod, including both Java and Agent.
- [ ] Categorized static KV secrets, dynamic database credentials, PKI, and Transit APIs.
- [ ] Estimated peak tokens/leases, adding headroom for crashes, re-logins, and rotations.
- [ ] Verified `LifecycleAwareSessionManager` and `SecretLeaseContainer` operate and clean up with lifecycle.
- [ ] Tuned TTLs, retries, backoff, jitter, and concurrency to match Vault/DB backend capacity.
- [ ] Dashboards show Pod Ready/Terminating, login/renew/rotation events, and token/lease metrics on one timeline.
- [ ] Tested both graceful scale-down and force-kill in a lab environment.
- [ ] Documented active rate/lease quotas and procedures when hitting limits.
- [ ] Confirmed zero tokens, lease IDs, private keys, passwords, or raw Vault responses appear in logs.

## 12. Takeaways

**When multiple application versions run simultaneously, token counts scale with active authentication sessions and dynamic lease counts scale with unexpired secret issuances.** Rolling updates, canaries, and blue-green rollouts alter concurrent Pod counts; Spring Vault, Vault Agent, and dynamic secret rotations determine the exact resource footprint.

To manage performance, forecast **Pods × sessions/tokens/leases**, add leftovers from old Pods, and watch `vault.token.count`, `vault.expire.num_leases`, renewal/revocation cost, and login rates on the same timeline as rollouts. Token renewals are not new tokens; reading KV v2 is not requesting database credentials; and stopping a Pod does not guarantee every lease vanishes instantly.

### Self-Check Questions

1. 20 v1 Pods transition to 20 v1 + 5 v2 Pods, each holding one service token and one DB lease. Why do estimated tracked leases rise from 40 to 50?
2. If a Pod runs both direct Spring Vault and Vault Agent Auto-Auth, which variable in the token formula changes?
3. Why does `vault.expire.num_leases` not equal database credential count, and why doesn't `/sys/leases/count?type=irrevocable` represent all leases?
4. What is the difference in token count between a successful `renew` and a `re-login`?
5. Do 1,000 KV v2 reads using the same session manager create 1,000 dynamic leases?
6. Why can token/lease counts drop more slowly than old Pod counts after a rollout?
7. Which metrics distinguish a blue-green surge from token growth caused by a crash loop?
8. Why can revoking an old Pod's token before draining finishes break database transactions?

### References

- [HashiCorp Vault — Token Concepts, Service and Batch Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [HashiCorp Vault — Telemetry Metrics](https://developer.hashicorp.com/vault/docs/internals/telemetry/metrics/all)
- [HashiCorp Vault — Key Metrics for Common Health Checks](https://developer.hashicorp.com/vault/docs/internals/telemetry/key-metrics)
- [HashiCorp Vault — System API Leases](https://developer.hashicorp.com/vault/api-docs/system/leases)
- [HashiCorp Vault — System API Metrics](https://developer.hashicorp.com/vault/api-docs/system/metrics)
- [HashiCorp Vault — Resource Quotas](https://developer.hashicorp.com/vault/docs/concepts/resource-quotas)
- [Spring Vault — Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault — SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)
- [Spring Vault — LifecycleAwareSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [HashiCorp Vault — Agent Templates and Secret Renewal](https://developer.hashicorp.com/vault/docs/agent-and-proxy/agent/template)
