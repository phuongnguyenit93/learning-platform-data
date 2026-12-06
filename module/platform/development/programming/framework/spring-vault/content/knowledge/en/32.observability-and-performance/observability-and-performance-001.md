# Measuring Login, Read, and Encryption Latency

When a Java application uses **Spring Vault** to access HashiCorp Vault, a single secret call can directly impact API response times, startup duration, queue processing throughput, and stability under load. A system can still return correct results while experiencing p95/p99 spikes caused by excessive re-logins, repeated TLS handshakes, reading KV on every request, or unnecessary sequential Transit encryption calls.

In the **Observability and Performance** chapter of the `SPRING_VAULT` module, this lesson guides you through **measuring, interpreting, and improving the latency of three specific operations**:

1. **Login (`login`)**: the workload uses Kubernetes/JWT/AppRole or an appropriate authentication method to obtain a Vault token.
2. **Read (`read`)**: the application uses `VaultTemplate`/`VaultOperations` to read a secret, such as KV v2.
3. **Encrypt (`encrypt`)**: the application calls the Transit secrets engine to encrypt data without owning the encryption key itself.

The goal is a safe measurement setup using **Micrometer** that captures call counts, latency, percentiles, errors, and operational context, while **never leaking Vault tokens, plaintext, ciphertext, database passwords, or private keys** through logs/metrics/traces. The examples use Spring Boot and Spring Vault; all mounts, roles, keys, and thresholds are **hypothetical test-environment values**, not published Vault benchmarks or SLAs.

## 1. Properly Defining the Three Metrics to Measure

### 1.1. Login: `T_login`

`T_login` is the duration from **when the client initiates an authentication request to Vault** until it receives a usable token or receives the final error result for that attempt.

For example, a workload on Kubernetes using Vault Kubernetes auth reads the service account's existing JWT, sends a request to `auth/kubernetes/login`, Vault validates the role/identity, and returns `auth.client_token`. An AppRole flow uses `auth/approle/login` with `role_id`/`secret_id`. Do not confuse:

- **Creating the `VaultTemplate` bean** with **successful login**: depending on the configuration/session manager, the client might not contact Vault immediately when the bean is instantiated.
- **Token renewal** with **new login**: renewal typically uses a different endpoint and has different cost and failure characteristics.
- **A test login call** with **total startup time**: startup also includes loading configuration, creating the context, DNS resolution, reading KV, and connecting to other dependencies.

If the application uses `LifecycleAwareSessionManager`, login may occur at bootstrap or when the session needs re-authentication, **not necessarily on every request**. Calling `ClientAuthentication.login()` repeatedly just to collect metrics can generate unnecessary tokens, add load to Vault, and distort the performance picture. You should measure **directly at the actual login call in the lifecycle**.

### 1.2. Data Read: `T_read`

`T_read` is the duration of a single KV/secret read performed by the application, for example:

```text
VaultVersionedKeyValueOperations.get("apps/payments")
    -> HTTP GET /v1/secret/data/apps/payments
    -> Vault ACL + storage read + network response
    -> deserialize into Versioned<T>
```

Before measuring, you must decide **which path actually belongs in the measurement**:

- **Remote read**: time to call the Vault API, including network + HTTP client + server processing + parsing.
- **Cache hit**: time to retrieve a cached snapshot from the JVM, **not** Vault read time.
- **Cold start read**: may include connection initialization, DNS resolution, or the first authentication.

Mixing remote reads and cache hits into the same histogram without distinguishing them will make p95 look artificially good even if actual Vault call counts are rising or a subset of requests is slow. Reading KV v2 must use the right mount/version and handle `data.data`/`Versioned<T>`; do not mistakenly read KV v2 as KV v1 and measure the timing of a failed operation.

### 1.3. Encryption: `T_encrypt`

`T_encrypt` is the duration to send plaintext to `transit/encrypt/<key>` and receive valid ciphertext, for example using `VaultTransitOperations.encrypt(...)`.

In standard Transit, the payload travels over TLS to Vault, Vault uses the managed key to perform the encryption operation, and returns ciphertext in the form `vault:vN:...`. Vault Transit **does not store each plaintext/ciphertext record for the application**; if the system needs to store ciphertext, that is a **separate** database operation and must be measured separately.

Distinguish between:

- **Encrypt latency**: ends when the application receives the ciphertext.
- **Complete write latency**: may include input validation + encrypt + DB INSERT + commit.
- **Decrypt latency**: is a different operation with different permissions from encrypt; do not merge it into the encrypt metric.

Decrypt permission is not needed to measure encrypt. An encrypt-only workload can still measure encrypt latency and verify non-empty ciphertext without being granted overly broad Transit permissions.

## 2. Choosing Measurement Boundaries: Client, Network, and Vault Server

A Spring Vault call typically goes through multiple steps:

```mermaid
flowchart LR
    H["Business handler"] --> A["Spring Vault<br/>VaultOperations"]
    A --> B["SessionManager<br/>current token"]
    B --> C["HTTP client<br/>DNS / pool / TLS"]
    C --> D["Vault server<br/>auth + ACL + engine"]
    D --> C
    C --> A
    A --> H
```

**Latency measured around `VaultOperations` is client-side end-to-end latency**, which can include time to obtain a token from the session manager, serialization/deserialization, waiting on the connection pool, network/TLS, and processing on Vault. It is **not** a Vault server-only metric.

| Measurement Layer | Included Time | Useful Accompanying Signals |
|---|---|---|
| **Business operation** | Validation + Vault + other DB/API + mapping | Request latency, deadline, business error codes |
| **Spring Vault call** | From before `read/encrypt` until return or exception thrown | `operation`, `engine`, `outcome`, duration |
| **Authentication** | Actual login to obtain a token per workload | Auth method, login/reauthentication count, renewal failure |
| **HTTP transport** | Request/response to Vault, potentially including connection wait | HTTP method, route template, status, timeout |
| **Vault telemetry** | Server-side processing activity | Vault-provided metrics, health, audit events, resource pressure |
| **Network/TLS** | Connection setup and packet transmission | DNS, reconnects, handshake, proxy, network zone latency |

If you measure a request handler that performs **KV read, then encrypt, then DB write**, handler-level latency will be affected by all three. When operations are sequential, total time is roughly the sum of each step's cost plus other processing; when concurrency, caching, or retries are involved, you cannot simply add the three p95 values together to deduce request p95.

A useful formula for forming hypotheses, **not for summing percentiles**:

```text
T_request_observed
  = T_application_non_Vault
  + T_Vault_calls_on_critical_path
  + T_other_dependencies_on_critical_path
  + T_queue_or_contention
```

When suspecting a bottleneck, use tracing to inspect the actual dependency chain, then cross-reference with Vault telemetry and connection pool state.

## 3. Choosing Operational Metrics and Labels

A Micrometer `Timer` records call count, total time, and can export histogram buckets. A small but meaningful schema:

| Metric | Type | Unit | **Allowed** Labels |
|---|---|---|---|
| `vault.client.operation.duration` | Timer | seconds when exported to Prometheus | `operation=login/read/encrypt`, `engine=auth/kv-v2/transit`, `outcome=success/failure` |
| `vault.client.operation.attempts` | Counter (if retries must be distinguished) | count | `operation`, `engine`, `outcome` |
| `vault.session.renewal.failures` | Counter | count | `auth_method`, enum-like `reason` |
| `vault.client.cache.hit` | Counter | count | fixed `cache_name`, `result=hit/miss` |
| `vault.client.inflight` | Gauge | requests | `operation` with bounded values |

**Do not create labels from secret data or unbounded values**: token values, token accessors, usernames, tenant IDs, customer IDs, request IDs, plaintext, ciphertext, key/path names containing customer data, dynamic lease IDs, or raw exception messages. Those values cause **cardinality explosion**, consume memory on the monitoring backend, and can leak sensitive data.

Example of two acceptable series:

```text
vault.client.operation.duration{operation="read",engine="kv-v2",outcome="success"}
vault.client.operation.duration{operation="encrypt",engine="transit",outcome="failure"}
```

Do not use arbitrary Java method names or dynamic paths as the `operation` label; define a **fixed set of enum/static values** right in the adapter.

## 4. Implementing Timers for Spring Vault Calls

### 4.1. Duration Measurement Helper Using a Monotonic Clock

Java provides `System.nanoTime()` for measuring elapsed time; do not use `System.currentTimeMillis()` to calculate latency because the system clock can shift due to NTP. Micrometer `Timer` stores elapsed time with explicit units.

```java
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;

public final class VaultCallMetrics {

    private final MeterRegistry meters;

    public VaultCallMetrics(MeterRegistry meters) {
        this.meters = Objects.requireNonNull(meters);
    }

    // Only pass fixed, application-defined values for operation/engine.
    public <T> T measure(
            String operation, String engine, Supplier<T> action) {

        long started = System.nanoTime();
        boolean success = false;

        try {
            T result = action.get();
            success = true;
            return result;
        } finally {
            String outcome = success ? "success" : "failure";

            meters.timer(
                "vault.client.operation.duration",
                "operation", operation,
                "engine", engine,
                "outcome", outcome
            ).record(
                System.nanoTime() - started,
                TimeUnit.NANOSECONDS
            );
        }
    }
}
```

This helper counts **failed** calls as well because `finally` still executes when `action.get()` throws an exception. The Timer distinguishes outcomes without recording exception messages. If the wrapper receives a `null` result that the application treats as an error (for example, a required KV secret is missing), you must **validate inside the lambda** before returning so the outcome is not mistakenly counted as success.

For reactive `Mono`/`Flux` operations, a synchronous wrapper like the one above **only measures publisher assembly time**, not the actual request. You must attach `Observation`/Timer at the subscription point down to the appropriate terminal signal using the corresponding Reactor/Micrometer APIs; avoid calling `nanoTime` outside `Mono.defer(...)` and treating it as I/O duration.

### 4.2. Measuring Actual KV v2 Reads

Suppose the application already has a `VaultOperations` bean authenticated via workload identity. KV v2 is mounted at `secret/`, key `apps/payments`:

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

public final class MeasuredKvReader {

    private final VaultVersionedKeyValueOperations kv;
    private final VaultCallMetrics metrics;

    public MeasuredKvReader(
            VaultOperations vault, VaultCallMetrics metrics) {
        this.kv = vault.opsForVersionedKeyValue("secret");
        this.metrics = metrics;
    }

    public Map<String, Object> readRequiredSettings() {
        return metrics.measure("read", "kv-v2", () -> {
            Versioned<Map<String, Object>> versioned =
                Objects.requireNonNull(
                    kv.get("apps/payments"),
                    "Required KV secret not available"
                );
            return Objects.requireNonNull(
                versioned.getData(), "Required KV data absent"
            );
        });
    }
}
```

Here `kv.get(...)` is a **remote read**. It can result in `403` if the Vault policy lacks `read` on `secret/data/apps/payments`, or missing data if the key/version cannot be read. If the application uses caching, measure cache reads separately at a different layer; do not call this method just to populate histogram samples.

**Do not write `versioned.getData()` to logs or metrics.** `data` may contain secrets. If you need to check response quality, perform validation on the application side and record bounded error codes such as `missing/invalid/permission/timeout`.

### 4.3. Measuring Transit Encryption Operations

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;

public final class MeasuredTransitEncryptor {

    private final VaultTransitOperations transit;
    private final VaultCallMetrics metrics;

    public MeasuredTransitEncryptor(
            VaultOperations vault, VaultCallMetrics metrics) {
        this.transit = vault.opsForTransit("transit");
        this.metrics = metrics;
    }

    public String encrypt(String sensitiveText) {
        Objects.requireNonNull(sensitiveText);

        return metrics.measure("encrypt", "transit", () -> {
            Plaintext plain = Plaintext.of(
                sensitiveText, StandardCharsets.UTF_8
            );
            Ciphertext result = transit.encrypt("customer-pii", plain);
            if (result == null
                    || result.getCiphertext() == null
                    || result.getCiphertext().isBlank()) {
                throw new IllegalStateException("Transit ciphertext absent");
            }
            return result.getCiphertext();
        });
    }
}
```

This is the duration of **encrypt**, excluding the subsequent database INSERT of the ciphertext. If payloads vary in size, you can examine payload size by **fixed size buckets** (`small/medium/large`) in a lab environment. Do not attach raw exact payload sizes or ciphertext as labels; and do not log plaintext, HTTP body traces, or samples.

### 4.4. Measuring Login in the Actual Authentication Flow

In Spring Vault, `ClientAuthentication.login()` returns a `VaultToken`. To observe an **actual** login, you can wrap the call that `SessionManager`/bootstrap actually invokes:

```java
import java.util.Objects;

import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.support.VaultToken;

public final class MeasuredClientAuthentication
        implements ClientAuthentication {

    private final ClientAuthentication delegate;
    private final VaultCallMetrics metrics;

    public MeasuredClientAuthentication(
            ClientAuthentication delegate, VaultCallMetrics metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = metrics;
    }

    @Override
    public VaultToken login() {
        return metrics.measure("login", "auth", delegate::login);
    }
}
```

During authentication configuration, **use the wrapper instead of `delegate`** where the session manager obtains client authentication; do not invoke `delegate.login()` solely to measure it and discard the returned token. If an authentication flow also uses a special interface like `AuthenticationStepsFactory`, you must integrate measurement into the **chain actually used at runtime**, rather than a wrapper that bypasses the library's authentication steps mechanism.

Measuring around `login()` shows the time that method takes, though depending on the authentication type it **does not include** all steps happening outside it (reading JWT from the filesystem, TLS initialization, unwrapping a token before login, or looking up TTL after login). Document the boundary clearly in the metric description.

**Do not** put `VaultToken.getToken()` into `Timer` labels, logs, or exceptions. To know whether login succeeded, measure outcome and session renewal statistics rather than storing raw credentials in the observability system.

### 4.5. Registering and Exporting Metrics

With Spring Boot, add `spring-boot-starter-actuator` and the appropriate Micrometer registry (for example `micrometer-registry-prometheus`). Boot provides the `MeterRegistry` bean, which can be injected into `VaultCallMetrics`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class VaultMetricsConfiguration {

    @Bean
    VaultCallMetrics vaultCallMetrics(MeterRegistry registry) {
        return new VaultCallMetrics(registry);
    }
}
```

Example Boot configuration for Prometheus and histograms:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        vault.client.operation.duration: true
      slo:
        vault.client.operation.duration: 50ms,100ms,250ms,500ms,1s,2s
```

Histogram buckets allow Prometheus to compute percentiles across multiple instances. Enabling histograms for **all timers** with high cardinality will explode series count; here they are enabled only for a metric with controlled labels. `slo` in the example defines **observation bucket boundaries**, not a business SLO commitment by itself.

`/actuator/prometheus` is an operationally sensitive endpoint: restrict access to the monitoring system over an appropriate network/identity boundary. Do not publicly expose metrics endpoints, health details, or Actuator configuration.

## 5. Computing p50, p95, p99, and Error Rate Correctly

### 5.1. Percentiles Are Not Averages

| Metric | Interpretation | Used For |
|---|---|---|
| `count` | Number of calls in the observation window | Determining whether sample size is sufficient |
| `mean` | Total time divided by call count | Tracking overall trend; easily hides slow tails |
| `p50` | 50% of samples have latency at or below this threshold | Typical experience |
| `p95` | 95% of samples are at or below this threshold | Alerting on tail latency |
| `p99` | 99% of samples are at or below this threshold | Severe bottlenecks in the tail |
| Error rate | Proportion of failed outcomes | Distinguishing slow-but-working from fast-but-failing |

**p95 is not the maximum latency.** If an interval has very few login calls, computing p99 lacks statistical meaning; instead, observe startup/login failure rate, total time to ready, and per-attempt duration rather than building a p99 dashboard from a handful of samples.

A **hypothetical dataset to illustrate how to read numbers**, not a Spring Vault or HashiCorp benchmark:

| Operation | Sample Count | p50 | p95 | p99 | Initial Interpretation |
|---|---:|---:|---:|---:|---|
| `read` remote KV v2 | 10,000 | 18 ms | 55 ms | 120 ms | Tail latency needs cross-checking against transport and server |
| `encrypt` Transit, small payload | 10,000 | 24 ms | 80 ms | 180 ms | Compare by payload size and concurrency |
| `login` at bootstrap | 10 | 95 ms | — | — | Too few samples: do not draw reliable p95/p99 conclusions |

Do not invent SLOs from hypothetical numbers. SLOs must be finalized based on your application's API needs, measurements under realistic load, error budgets, and operational capacity.

### 5.2. Prometheus Histogram Queries

When `vault.client.operation.duration` is exported to Prometheus, the Timer typically produces metrics such as `_seconds_count`, `_seconds_sum`, and `_seconds_bucket`. Compute p95 by operation and engine from the histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation, engine) (
    rate(
      vault_client_operation_duration_seconds_bucket{
        outcome="success"
      }[5m]
    )
  )
)
```

Measure **failure latency** separately because a `403` request can often be faster than a successful request, whereas timeouts are significantly slower. If both are mixed into success p95, a widespread authentication outage could make average latency drop while the service is broken.

To observe successful calls per second:

```promql
sum by (operation, engine) (
  rate(
    vault_client_operation_duration_seconds_count{
      outcome="success"
    }[5m]
  )
)
```

Error rate during an interval with sufficient requests:

```text
Error rate = count(outcome="failure")
           / count(outcome="success" or "failure")
```

In a system with no requests during that period, the denominator is 0; do not display `0% errors` and conclude the system is healthy. Display `no data` alongside the sample count. Over 1-minute vs. 5-minute windows, percentiles have different sensitivity; a brief incident can be smoothed out in a longer window.

## 6. Distinguishing Login, Token Renewal, and Secret Reads

A common cause of increased latency is **re-logging in before every request**. Example handler:

```java
// ANTI-PATTERN: re-logging in on every request.
public String handleRequest(ClientAuthentication authentication) {
    VaultToken token = authentication.login();
    // Then creates a new client and reads a secret using the token each time.
    // Can spike QPS on the auth mount, token store, and network/TLS.
    return "not-a-production-example";
}
```

Instead, configure `ClientAuthentication` properly, delegate token/session management to `VaultTemplate`/`SessionManager`, and only perform a new login when genuinely needed. `LifecycleAwareSessionManager` can automatically renew tokens when the token is renewable and Vault conditions permit.

What to distinguish on a dashboard:

- `login` spike: may be due to rollouts, pod restarts, non-renewable tokens, auth configuration failures, or excessive session recreation.
- `renew` spike: inspect token lifecycle, refresh thresholds, shortened TTLs, or renewal schedule contention.
- `read` spike: the application reads KV on every request, bulk cache misses, uncontrolled retries, or genuine request volume growth.
- `encrypt` spike: business traffic, payload sizes, improper batching, client pool pressure, or Transit server pressure.

Even with just the three-type `vault.client.operation.duration` metric, you still need to monitor **call counts** per type to distinguish a slow operation from a surge in operation volume.

### Token Expiry Does Not Always Increase Latency

An expired token can cause `read/encrypt` to fail fast with `403`, without necessarily raising p95. Therefore **error rate and session state** are mandatory companions to latency. Never optimize milliseconds by ignoring errors, granting extra permissions to tokens, or falling back to a root token.

### Cold Start Needs Its Own Metrics

If each pod logs in only once at startup, the login sample volume is small. You should measure:

1. Time from process start until the first workload token is valid.
2. Time to read and validate required secrets at startup.
3. Time until `ApplicationReadyEvent` and readiness UP.
4. Bootstrap failure rate and retry counts by reason.

Do not mix "first read with TLS handshake" and "steady-state read" and conclude caching/transport is stable. You can compare cold vs. warm using **two dashboards or two benchmark scenarios** instead of putting request ID/pod UID into metric labels.

## 7. Caching and Performance: Measuring the Right Trade-offs

KV v2 holding static secrets usually does not need to be read from Vault on every HTTP request. A verified cache/snapshot can reduce overall `T_read`, at the risk of using stale secrets after an operator rotates keys.

```mermaid
flowchart TD
    A["Request needs KV secret"] --> B{"Snapshot valid<br/>per freshness policy?"}
    B -->|"Yes"| C["Read in-memory cache"]
    B -->|"No"| D["Read KV from Vault<br/>+ validate"]
    D --> E{"Read succeeded?"}
    E -->|"Yes"| F["Atomically publish new snapshot"]
    F --> C
    E -->|"No"| G["Fail closed / readiness DOWN<br/>per business policy"]
```

When measuring performance with caching:

| Metric | Where to Measure | Meaning |
|---|---|---|
| `vault.client.operation.duration{operation=read}` | Only around remote KV calls | Real Vault interaction performance |
| `vault.client.cache.hit{result=hit}` | At cache lookup | Reduction in requests sent to Vault |
| `vault.client.cache.hit{result=miss}` | At cache lookup | Risk of stampede after expiry |
| `secret.snapshot.age` | Internal state, per fixed secret group | Detecting staleness and rotation risk |
| Business request duration | Handler or HTTP server observation | Actual user-perceived performance |

Using `AtomicReference` to swap snapshots prevents reading half new credentials and half old credentials. If multiple requests experience a cache miss simultaneously, single-flight or synchronized refresh is needed so hundreds of threads do not call Vault concurrently. However, do not cache Transit/decrypt plaintext indefinitely just to cut latency: evaluate the threat model, data policy, and secret lifecycle.

**Transit encryption generally cannot be replaced by caching ciphertext** because Vault produces different ciphertext for the same plaintext by default and business requirements call for encrypting each record under the current key/version. Do not deduplicate encrypt results by plaintext or reuse cached ciphertext for other data without an approved security design.

## 8. Common Causes of Tail Latency

| Observed Symptom | Hypothesis to Verify | Measurement / Action |
|---|---|---|
| High `read` p95 after each rollout | DNS, new connection creation, TLS handshake, initial login | Compare cold/warm, connection reuse, startup metrics |
| `encrypt` p99 spikes under high concurrent requests | Connection pool waiting, Vault CPU, proxy/bandwidth | Thread/HTTP pool metrics, Vault telemetry, load profile |
| Login time grows with pod count | Auth method pressure, external identity validation, rollout burst | Login QPS, Vault auth status, rollout staggering |
| Timeouts appear before p95 increases | Network jitter or pool exhaustion, timeout too short | Failure count + failure duration, client pool, transport |
| Good p95 but very low throughput | Few samples, requests rejected fast, circuit breaker open | Count/QPS, error rate, saturation, rejection count |
| `read` count far exceeds API traffic | Repeated reads at every service layer, cache misses, retries | Ratio of read QPS / business request QPS |
| `encrypt` slows down with payload size | Serialization/Base64/network outweighs cryptography | Benchmark across fixed size groups |
| Good auth latency but Vault requests fail | Token issued but ACL forbids engine endpoint | Analyze `403` responses and effective policies |
| Latency spikes during Vault failover/leadership change | Redirects/retries/network routing, storage backend | Timestamped tracing and Vault server telemetry |

Investigation should move from **high-level metrics -> traces of slow requests -> Vault/transport signals -> testing one variable at a time**. Avoid changing TTL, connection pool, cache, and retries simultaneously, leaving you unable to tell what improved the metrics.

### HTTP Connections and TLS

In production, use TLS with full certificate verification. Reusing connections via HTTP pooling/keep-alive can reduce handshakes; however, pool settings must match concurrency, timeouts, and Vault/proxy limits. Never solve p99 by disabling TLS, skipping certificate validation, or exposing Vault on the unprotected public internet.

### Timeouts, Retries, and Rate Limits

- Set connect/read timeouts aligned with the request latency budget and SLO.
- Use bounded retries with exponential backoff and jitter for transient errors. Measure **attempt duration** separately from **logical operation duration** if retries occur inside the adapter.
- For `429` or `5xx`, avoid creating a retry storm when Vault is overloaded; apply appropriate concurrency limits and circuit breakers.
- For `403` due to ACLs or `400` due to invalid input, retrying repeatedly will not fix the root cause.
- Avoid changing semantics on retry: re-encrypting can yield different ciphertext, and re-logging in can yield a different token. Ensure idempotency at the business layer if results are persisted to a DB.

Do not set arbitrarily huge timeouts to mask problems; doing so holds threads, exhausts pools, and worsens tail latency for remaining requests.

## 9. Combining Tracing, Logging, and Vault Telemetry

### 9.1. Instrumentation Must Avoid Double Counting

Spring Boot Actuator, Micrometer Observation, and some HTTP clients may already provide HTTP/client instrumentation. Adding `VaultCallMetrics` at the Spring Vault layer **and** HTTP transport instrumentation represents **two distinct measurement layers**, not duplicate events that should be summed together.

For example:

```text
Trace: POST /payments
  ├─ span business: process-payment
  ├─ span vault logical: encrypt
  │    └─ HTTP client span: POST /v1/transit/encrypt/{key}
  └─ span database: INSERT ciphertext
```

If both an HTTP client interceptor and a method aspect emit a span named `vault.encrypt` for the **exact same request** with identical start/end times, dashboards can mislead readers about call counts. Define clearly: method-level metrics count logical calls, HTTP-level metrics count attempts, and traces represent parent-child relationships.

### 9.2. Safe Trace Attributes

Allowed attributes:

- `vault.engine=transit`, `vault.operation=encrypt` from a fixed list.
- `http.request.method=POST`, `http.response.status_code`, safe error category.
- Normalized `server.address`/target environment if it does not expose sensitive systems.
- Correlation/trace ID in a controlled trace backend.

**Do not record** `X-Vault-Token`, AppRole secret ID, JWT, Base64-encoded plaintext, full ciphertext, DB passwords, PKI private keys, or response bodies. Beyond direct secrets, paths may contain tenant/customer IDs; use route templates (such as `/transit/encrypt/{key}`) or fixed endpoint groups instead of dynamic raw URLs.

If sending Transit request bodies through an HTTP tracing library that auto-captures payloads, **disable body capture/redact directly in the HTTP instrumentation**, not merely by stripping fields after the trace has left the process.

### 9.3. Splitting Roles Between Client Telemetry and Vault Server Telemetry

| Side | What It Can Tell You | What It Cannot Prove Alone |
|---|---|---|
| Java-side Micrometer | Call duration from the app, outcome, retries, cache hits | Exactly how much time was spent on the Vault server |
| Java Tracing | Business operation chain, HTTP calls, wait time | Server/storage internals if Vault is not instrumented |
| Vault Telemetry | Request health, storage/backend, auth engine, resources, and version-specific errors | End-to-end user-facing latency of the whole application |
| Vault Audit Device | Who called which endpoint and related outcome per audit policy | Complete latency measurements or a substitute for tracing |
| Network/Infra Metrics | TCP connect, DNS, TLS, proxy, CPU/memory | Whether secret structure and Vault permissions are correct |

Vault audit logs are valuable for investigating `403` errors and anomalous behavior; however, protect audit devices and do not echo raw bodies or tokens through application logs. Correlate using Vault request IDs where available alongside synchronized timestamps to pinpoint slow layers.

## 10. Reproducible Benchmarking Process

A trustworthy benchmark must answer **what operation is measured, under what load, under what conditions, and with how many samples**. A claim like "Vault read takes 10 ms" is meaningless without payload size, network topology, pod count, cache state, and measurement method.

### 10.1. Preparing the Test Environment

1. Use an isolated test Vault containing no production secrets; record the Vault version, storage backend, TLS setup, node topology, and latency between application and Vault.
2. Provision narrow policies per workload: `read` on `secret/data/apps/payments`, `update` on `transit/encrypt/customer-pii`, and login under a test auth role.
3. Use dummy plaintext; never use real tokens or credentials in fixtures.
4. Pin the versions of Spring Boot, Spring Vault, HTTP client, connection pool settings, timeouts, and JVM flags.
5. Choose concurrency, QPS, payload sizes, and cache hit ratios before measuring.
6. Ensure metrics include histogram buckets, error rates, request counts, and trace sampling without logging secrets.

### 10.2. Running Three Separate Experiment Groups

| Experiment | How to Measure | Pitfalls to Avoid |
|---|---|---|
| **Login** | Run realistic bootstrap cycles across test instances/jobs, counting auth requests and time to usable token | Do not call login in a tight hot loop like an encrypt benchmark |
| **Read** | Measure remote KV v2 reads with cache disabled, then measure read-through cache separately | Do not mix microsecond cache hits with HTTP reads |
| **Encrypt** | Send dummy payloads across fixed size buckets (small, medium, large) with controlled concurrency | Do not use ciphertext or plaintext as metric labels |

Each experiment needs at least a **warm-up** phase to stabilize the JVM/connection pool, followed by a formal measurement phase. For measurements with too few samples, do not publish p99; when latency is unusually high, compare both sample counts and errors.

A result-recording template (fill in actual numbers after running):

| Run | Operation | Payload Group | Concurrent Clients | Count | Error % | p50 | p95 | p99 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| A | login | n/a | Per starting instance count | … | … | … | … | n/a if few samples |
| B | read | 1 KB KV data | 1 | … | … | … | … | … |
| C | read | 1 KB KV data | 32 | … | … | … | … | … |
| D | encrypt | 128 B | 1 | … | … | … | … | … |
| E | encrypt | 128 B | 32 | … | … | … | … | … |
| F | encrypt | 16 KB | 32 | … | … | … | … | … |

Do not compare Run B and Run E and conclude Transit is intrinsically slower than KV: payload, endpoint, permissions, network, backend, and concurrency all differ. Change only **one group of variables** between runs when the goal is to evaluate that variable's impact.

### 10.3. Load Testing Combined with Failure Injection

Test additionally:

- Slow down or disconnect Vault in a controlled way; verify that the timer records failure duration and the client times out within its deadline.
- Let a token's TTL expire; observe login/renew failures, `read/encrypt` `403`s, and recovery.
- Shrink the connection pool; observe p99, pending connections, and saturation.
- Trigger a simultaneous spike of 50 instances during rollout; observe login burst and time to ready.
- Simulate `429`/`5xx`; verify backoff/jitter and retry caps do not generate unintended extra QPS.
- Enable KV caching and trigger simultaneous invalidation; verify single-flight prevents a stampede.
- Rotate the Transit key in the test Vault; verify encryption still succeeds and metric labels do not explode by key version.

Disconnection/ACL tests should run on a **lab Vault**, without disrupting shared clusters or production. For long-running synthetic monitoring, use dummy data and restricted endpoints/roles, avoiding unnecessary decrypt calls or certificate issuance.

## 11. Testing Measurement Code with Micrometer

An important unit test checks that **both successes and failures are recorded**, without generating labels from secret content.

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VaultCallMetricsTest {

    @Test
    void recordsBothSuccessAndFailureWithoutSecrets() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            VaultCallMetrics metrics = new VaultCallMetrics(registry);

            String ciphertext = metrics.measure(
                "encrypt", "transit", () -> "vault:v1:example"
            );
            assertEquals("vault:v1:example", ciphertext);

            assertThrows(IllegalStateException.class, () ->
                metrics.measure("encrypt", "transit", () -> {
                    throw new IllegalStateException("demo failure");
                })
            );

            Timer success = registry.find("vault.client.operation.duration")
                .tags("operation", "encrypt", "engine", "transit",
                      "outcome", "success")
                .timer();
            Timer failure = registry.find("vault.client.operation.duration")
                .tags("operation", "encrypt", "engine", "transit",
                      "outcome", "failure")
                .timer();

            assertNotNull(success);
            assertNotNull(failure);
            assertEquals(1, success.count());
            assertEquals(1, failure.count());
        } finally {
            registry.close();
        }
    }
}
```

Timing tests can use a `Clock` or fake delay to verify positive duration measurement, but **never hardcode assertions like "real encryption must take under 20 ms"** in CI since they easily flake with scheduler/network jitter. For integration tests, use a test Vault, verify the response is correct, and assert the `Timer` count increments appropriately rather than merely asserting the metric is registered.

### Recommended Integration Scenarios

| Scenario | Evidence to Collect | Expected Result |
|---|---|---|
| Workload login | Login timer, auth count, effective token policy | Login succeeds, metric recorded once per actual login |
| Failed login | Invalid role/JWT in lab | Failure outcome increments, no token/JWT logged |
| Successful KV v2 read | Read timer, correct key/version | Data accurate, latency recorded |
| Deleted KV secret | Read failure timer, Vault status | `null` not treated as success, handler fails closed |
| Token lacking KV permissions | `403` and failure timer | No fallback to a default secret |
| Transit encrypt | Ciphertext `vault:vN:...`, encrypt timer | Plaintext/ciphertext not logged |
| Encrypt-only token calling decrypt | `403` and test audit entry | Extra permissions not granted just to measure latency |
| Vault timeout | Timeout + failure timer + business error | No infinite hang or retry storm |
| High concurrency | Histogram p95/p99, pool saturation | Bottleneck visible without tag cardinality growth |
| Secret rotation/cold start | Time to readiness, login/read counts | Metrics reflect actual time, not merged with cache hits |

## 12. Mistakes That Make Measurements Misleading

| Mistake | Consequence | Fix |
|---|---|---|
| Using `currentTimeMillis` and subtracting wall-clock times | Time can go negative or jump on clock sync | Use `nanoTime`/Micrometer `Timer` |
| Measuring `VaultTemplate` bean creation as login latency | May not have sent an auth request yet | Instrument actual auth calls and session lifecycle |
| Calling login repeatedly to gather many p99 samples | Creates unnecessary tokens, impacts Vault | Measure actual bootstrap/reauthentication; use p99 only with enough samples |
| Mixing cache hits and remote KV reads | Artificially low p95 | Measure cache and remote reads separately |
| Reporting only p95 latency for successful requests | Hides permission/timeout errors | Track count/error rate + failure duration |
| Adding `token`/`userId`/`secretPath` to labels | Metadata leakage and high cardinality | Use operation/engine/outcome enums |
| Logging Transit request bodies to debug errors | Can expose Base64-encoded plaintext | Disable body capture, log error category |
| Measuring per-HTTP-attempt and treating it as one business call | Retries create multiple attempts | Measure logical operation and transport attempts separately |
| Setting huge timeouts so p99 fails less often | Threads stay blocked, throughput drops | Align timeouts to deadlines, bound retries/backoff |
| Only increasing cache TTL to reduce read latency | Uses stale secrets after rotation/revocation | Design proper freshness/rotation and permissions |
| Seeing `403` and granting `root` to benchmark | Destroys least-privilege boundaries | Fix policies for the exact Vault endpoints |
| Computing p99 across a handful of login samples | Percentiles are unreliable | Report count/time-to-ready; do not infer tails from too few samples |

## 13. Practical Checklist and Self-Check Questions

### Pre-Dashboard Checklist

- [ ] Clearly defined where `login`, remote `read`, and `encrypt` start and end.
- [ ] Login is instrumented in the real lifecycle, without extra login calls just for measurement.
- [ ] Micrometer `Timer` measures duration with a monotonic clock and records failure outcomes.
- [ ] Labels contain only fixed-list operation/engine/outcome values.
- [ ] Appropriate histogram buckets are enabled when aggregating p95/p99 across instances.
- [ ] QPS/count and error rate accompany latency; `no data` is distinguished.
- [ ] Cache hits/misses are measured separately from Vault remote reads.
- [ ] Auth renewal, token expiry, timeout/retry, and transport telemetry are present to explain tail latency.
- [ ] Tracing and HTTP instrumentation do not record request/response bodies containing secrets.
- [ ] Dashboards separate cold start from steady state; low-sample logins do not report meaningless p99.
- [ ] Benchmarks record load, payload group, concurrency, Vault version/topology, JVM, and timeouts.
- [ ] Per-workload ACLs are never widened for debugging or measurement.

### Self-Check Questions

1. Why does measuring `new VaultTemplate(...)` not necessarily measure login latency?
2. If every request calls `ClientAuthentication.login()`, which metrics help you spot this design flaw?
3. What client-side timing layers are included in a single `opsForVersionedKeyValue("secret").get("apps/payments")` call?
4. Why can `read` p95 drop when cache hits are frequent even if remote Vault reads have not gotten faster?
5. What must the Timer `finally` block do when Transit throws an exception so the error rate is not hidden?
6. Why is `vault:v3:...` neither a good metric label value nor something that should be logged?
7. In Prometheus, why must you aggregate by `le` before calling `histogram_quantile(...)`?
8. Why is startup login p99 across just 10 logins insufficient for drawing conclusions?
9. If a token is revoked and requests start failing very quickly, what wrong conclusion could looking only at p95 latency lead to?
10. How do you distinguish a slow Vault server from waiting on the HTTP client's connection pool or TLS handshake?
11. Why should logical operation latency and retry attempt latency be tracked separately?
12. Is it acceptable to disable TLS or use a Vault root token to lower latency in a production benchmark? Why or why not?

**Key takeaway:** A solid Spring Vault observability setup measures the **actual duration of login, data reads, and encryption**, always alongside **request volume, error rates, token lifetimes, caching, network behavior, and Vault telemetry**. Numbers are only trustworthy when boundaries are clear, sample counts are sufficient, and secret security is never traded for debugging convenience.

## Official Documentation

- [Spring Vault — Authentication and Session Management](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — VaultTemplate/VaultOperations](https://docs.spring.io/spring-vault/reference/vault/core.html)
- [Spring Vault — KV and Transit Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Boot — Metrics and Observability with Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Actuator and Prometheus](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [HashiCorp Vault — Telemetry](https://developer.hashicorp.com/vault/docs/internals/telemetry)
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit)
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
