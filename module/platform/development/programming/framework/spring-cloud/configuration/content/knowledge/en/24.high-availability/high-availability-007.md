# Avoiding Synchronized Retry and Refresh Storms After Infrastructure Recovery

## 1. Why Can a System Overload Right After Recovering?

When Config Server, Consul, a message broker, or the internal network fails, many Spring Boot applications encounter errors simultaneously. If every instance uses the same fixed retry schedule, they can retry at the exact same moment. Once infrastructure begins coming back online, the sudden burst of incoming requests can overwhelm the newly restored capacity.

This phenomenon is commonly known as a *thundering herd* or retry storm. It can turn a brief outage into a much larger incident:

- A freshly restarted Config Server is hit with hundreds of bootstrap requests at once.
- A recovering Consul agent causes many Config Watches to detect changes simultaneously and emit refresh events.
- A Spring Cloud Bus broadcast command triggers all clients to call Config Server within the same time window.
- Kubernetes simultaneously restarts Pods that crashed while the dependency was unavailable.
- Retry layers in the application, HTTP client, gateway, and service mesh stack up, multiplying the request count.

The goal of high-availability design is not simply to keep retrying until success. The system must spread out retry timing, cap generated work, recover in cohorts, and admit an instance back into traffic only when it is genuinely ready.

## 2. How Do Retry Storms and Refresh Storms Differ?

These two phenomena are related but occur at different stages:

| Phenomenon | Trigger | Where Do Requests/Work Spike? |
|---|---|---|
| Retry storm | Failed requests are retried synchronously. | Config Server, Consul, broker, database, or dependent services. |
| Startup storm | Many instances restart together after an outage. | Config Client bootstrap, service registration, cache warm-up, and dependency initialization. |
| Refresh storm | Many instances receive refresh events or watch notifications together. | Config Server, Consul KV, bean recreation, connection pools, and downstream services. |
| Recovery traffic surge | User traffic returns alongside retries/refreshes. | The entire service chain, especially recently recovered dependencies. |

Suppose there are 400 `order-service` instances. Config Server goes down for 30 seconds. When the server returns, all 400 instances send bootstrap or retry requests together. If one failed retry triggers multiple retries at other layers, actual load can far exceed the number of instances.

Do not treat the server returning HTTP 200 as proof that the entire system has recovered. The server may be up while CPU, connection pools, the Git backend, or the broker still lack capacity for normal load.

## 3. Backoff Reduces Frequency, Jitter Spreads Timing

### Exponential backoff

Exponential backoff increases the wait duration after each failure. A common formula:

\[
  d_n = \min(d_{max}, d_0 \times m^{n-1})
\]

Where:

- `d0` is the initial wait time.
- `m` is the multiplier, typically greater than 1.
- `dmax` is the maximum wait time.
- `n` is the sequence number of the next attempt.

For example, with `d0 = 1 second`, `m = 2`, and `dmax = 16 seconds`, the deterministic schedule is 1, 2, 4, 8, 16, 16 seconds. This reduces request frequency compared to continuous immediate retries.

### Why is backoff alone still not enough?

If all 400 instances fail at nearly the same time and share the 1, 2, 4, 8-second schedule, they still send requests in synchronized waves. Backoff reduces frequency, yet fails to break synchronization.

### Jitter

Jitter adds randomness to wait times so instances do not retry at the exact same instant. One option is *full jitter*:

\[
  d_n = U(0, \min(d_{max}, d_0 \times m^{n-1}))
\]

`U(0, x)` is a uniformly distributed random value between 0 and `x`. For instance, if the retry wait window is 8 seconds, instances can retry at distinct moments spread across 0–8 seconds.

Another option is *equal jitter*, which bounds the wait time between half and the full backoff window. Whichever variant you pick, enforce a time cap and a limit on total attempts.

```mermaid
flowchart TD
    F[Request fails] --> C{Recoverable error?}
    C -->|No| X[Stop retrying and report error]
    C -->|Yes| B[Calculate exponential backoff]
    B --> J[Add per-instance jitter]
    J --> D{Retry budget and deadline remaining?}
    D -->|No| X
    D -->|Yes| W[Wait until jittered timestamp]
    W --> R[Retry with bounded timeout]
    R --> S{Succeeded?}
    S -->|Yes| OK[Continue bootstrap or processing]
    S -->|No| F
```

Backoff and jitter should be paired with timeouts, attempt limits, and error classification. Unbounded retries can tie up client resources for too long and keep overloading the dependency.

## 4. Retry Only Transient Errors

Not every failure can be fixed by trying again.

| Error | Should You Retry? | Reason/Action |
|---|---|---|
| Connection reset, connect timeout | Bounded | Likely network blip or recovering server. Use timeouts and backoff with jitter. |
| HTTP 502, 503, 504 | Usually bounded | Gateway or server may be overloaded/temporarily unavailable. Honor `Retry-After` if present. |
| HTTP 429 | Bounded | Respect rate limits and `Retry-After`; do not accelerate retries. |
| HTTP 401, 403 | Do not retry repeatedly | Wrong credentials or missing permissions; fix token/authorization. |
| Certificate/hostname validation failure | Do not retry continuously | Fix trust chain, certificate, or hostname. |
| Invalid YAML syntax, invalid property | Do not retry | This is a configuration data bug; fix the revision. |
| Non-existent application/profile/label | Usually do not retry | Verify names and revision; distinguish 404 caused by a broken Git backend from 404 due to missing config. |
| Overloaded dependency | Pause or reduce retries | Retries can worsen overload; use circuit breakers, rate limits, and backpressure. |

With Config Server, distinguish an HTTP 404 caused by missing configuration from a 404 raised when the Git backend is unreachable. Inspect server logs and root causes before encoding a status code into retry policies.

## 5. Set a Retry Budget and Total Wait Deadline

A retry policy needs at least four bounds:

1. **Maximum attempts**: limits requests per bootstrap or operation.
2. **Per-request timeout**: prevents holding threads/connections indefinitely.
3. **Maximum backoff**: caps the wait interval between two attempts.
4. **Total deadline**: bounds total time the application waits for the dependency.

Total duration can be estimated as:

\[
  T_{total} \approx \sum_{i=1}^{N}(T_{request,i} + T_{delay,i})
\]

Where `N` includes the initial call plus retries. The deadline must align with startup timeouts, deployment rollouts, and application SLAs. Never simply raise `max-attempts` without calculating total wait time.

If an application has three nested retry layers—HTTP client, service layer, and gateway—each allowing three attempts, a single logical operation can trigger up to `3 × 3 × 3 = 27` calls at the lowest layer. Choose one primary layer responsible for retries and restrict retries in the other layers.

## 6. Configuring Retries for Spring Cloud Config Client

Spring Cloud Config Client supports retrying when Config Server is temporarily unavailable at startup. In current configuration, enable fail-fast and retry:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 10000
        multiplier: 2.0
```

Config Client's `max-attempts` includes the initial call. For example, `6` means one initial call and up to five retries. The values above are illustrative; choose timeouts, deadlines, and backoff based on instance count, Config Server capacity, and startup budget.

With Spring Boot Config Data import, you can declare a mandatory source:

```yaml
spring:
  config:
    import: "configserver:https://config.internal"
```

If the import lives in a profile-specific file such as `application-prod.yml`, retry properties may need to be placed as query parameters directly in the import URL so they are available when Config Data processes it:

```yaml
spring:
  config:
    import: "configserver:https://config.internal?fail-fast=true&max-attempts=6&initial-interval=1000&max-interval=10000&multiplier=2.0"
```

Current Spring Cloud Config 5.1 documentation notes that `spring.cloud.config.retry.useRandomPolicy` is deprecated and slated for removal. Earlier versions may support a random exponential policy via this property. Do not rely on deprecated properties for new designs; add jitter at the orchestration layer or via a custom retry mechanism compatible with your version.

For release trains prior to 5.1, how retries are enabled and required dependencies may differ. Cross-check documentation for your exact BOM version instead of copying newer config into older applications.

## 7. Retries for Spring Cloud Consul Config

Spring Cloud Consul provides retry properties used for Config and Discovery registration:

```yaml
spring:
  cloud:
    consul:
      retry:
        enabled: true
        initial-interval: 1000
        max-attempts: 6
        max-interval: 10000
        multiplier: 2.0
```

Per Spring Cloud Consul 5.1 documentation, startup retries use `spring-retry` and `spring-boot-starter-aspectj`; defaults are six attempts, an initial interval of 1000 ms, and a multiplier of 1.1. You can supply a `RetryOperationsInterceptor` bean with ID `consulRetryInterceptor` for finer-grained retry control.

The standard properties above describe deterministic exponential backoff. Do not assume they automatically add jitter. If many instances start simultaneously, add one of these mechanisms:

- Customize the retry interceptor to use randomized backoff per your Spring Retry version.
- Add randomized startup delays at the deployment platform layer.
- Limit how many instances start concurrently.
- Roll out in waves and wait for readiness before expanding.

Retries cannot fix an invalid ACL token, a policy lacking permissions, an invalid TLS certificate, or a hostname mismatch. Fail retries early on those errors and fix the configuration.

## 8. Using Resilience4j for Application-Controlled Calls

When an application calls a configuration endpoint or other dependency itself at runtime, Resilience4j lets you define retries by attempt count, exception types, and interval function.

Java example using exponential backoff with randomization:

```java
import io.github.resilience4j.core.IntervalFunction;
import io.github.resilience4j.retry.RetryConfig;

import java.io.IOException;
import java.net.SocketTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeoutException;

IntervalFunction backoffWithJitter =
    IntervalFunction.ofExponentialRandomBackoff(
        Duration.ofMillis(500),
        2.0,
        0.5,
        Duration.ofSeconds(20));

RetryConfig config = RetryConfig.custom()
    .maxAttempts(5)
    .intervalFunction(backoffWithJitter)
    .retryExceptions(IOException.class, TimeoutException.class)
    .ignoreExceptions(IllegalArgumentException.class)
    .build();
```

This example illustrates configuring a Resilience4j Retry; `maxAttempts` includes the initial call. Add predicates suited to your application's actual response types and exceptions.

This code does not automatically replace bootstrap retries inside Spring Cloud Config Client or Spring Cloud Consul. To customize bootstrap retries, use the extension points provided by your Spring Cloud version or orchestrate from the startup platform.

## 9. Circuit Breakers and Retry Caps When a Dependency Is Overloaded

Backoff and jitter can still generate substantial request volume when client counts are large. A circuit breaker pauses calls to a dependency for a period when error rates cross a threshold.

The lifecycle typically includes:

- **Closed**: requests are allowed through; failures are recorded.
- **Open**: requests are temporarily blocked to give the dependency time to recover.
- **Half-open**: only a few probes are allowed through to check whether the dependency has recovered.
- **Back to Closed**: once probes succeed sufficiently.

Do not let all instances transition to half-open at the exact same moment. Spread out probe timing, limit concurrent probes, and add jitter to circuit reopen timers if supported by the library.

Additional safeguards:

- **Retry budget**: cap the ratio of retry requests to original requests within a time window.
- **Rate limiting**: limit request rates to Config Server or Consul.
- **Bulkhead/concurrency limit**: limit requests concurrently waiting on the dependency.
- **Queue/backpressure**: pace work rather than letting all instances send immediately.
- **Load shedding**: reject non-essential work while the system is overloaded.

A circuit breaker does not replace timeouts and retry budgets. It is a protective layer preventing a failing dependency from being hammered with continued load.

## 10. Avoiding Refresh Storms from Spring Cloud Bus

Spring Cloud Bus can broadcast refresh events to many clients. If you broadcast an event right after Config Server recovers, all clients may simultaneously:

1. Receive the event.
2. Call Config Server to fetch property sources.
3. Rebind `@ConfigurationProperties`.
4. Invalidate the `RefreshScope` cache.
5. Recreate beans and reconnect to downstream services on next access.

A single event can therefore trigger heavy request and initialization load. Bus delivers events; it does not guarantee clients refresh on randomized schedules or in waves.

Load-reduction strategies:

- Use destinations to target a single service or instance group rather than broadcasting across the whole Bus.
- Roll out refreshes by service cohort and wait for the previous cohort to stabilize.
- Coalesce rapid configuration changes into one refresh for the same revision.
- Add client-side delay/jitter before executing refresh if your architecture has an appropriate custom event handler.
- Avoid emitting multiple events for the same commit/revision.
- Track how many clients processed the event rather than relying solely on the HTTP response from the publishing endpoint.

Example command targeting a service:

```bash
curl -X POST http://config-admin:8080/actuator/busrefresh/order-service:**
```

Confirm the `order-service` group is stable before dispatching the event to the next group. If a full-system refresh is required, use concurrency-limited waves instead of an uncontrolled broadcast.

## 11. Spreading Config Watch and Periodic Refreshes

With Consul Config Watch, multiple clients may watch the same KV index. When Consul recovers or a KV change is applied, many blocking queries can complete around the same time and emit `RefreshEvent`.

To reduce bursts:

- Choose `watch.delay` and `watch.wait-time` aligned with Consul load; avoid overly short polling.
- If using a custom scheduler/watch wrapper, add a stable per-instance startup offset and jitter on reconnect.
- Coalesce consecutive KV edits into a single refresh when business rules allow.
- Watch only the application contexts that genuinely need watching.
- Monitor refresh counts and bean recreation counts after each index change.

Do not inject random sleeps into ordinary business requests. Apply jitter only to retries, reconnects, scheduled refreshes, or event handling that needs spreading; avoid adding unnecessary latency to normal request paths.

## 12. Recovering Layer by Layer

After a major outage, bringing every component back simultaneously can create cascading cross-load. Follow the dependency order:

1. **Network/DNS/TLS**: verify routing, name resolution, certificates, and cross-zone connectivity.
2. **Consul/Config Server**: restore quorum/agents, Git backend, caches, and endpoint health.
3. **Message broker**: restore broker, consumer groups, and queue lag if refreshes use Bus.
4. **Canary applications**: start or refresh a small number of instances to verify the new configuration.
5. **Wave expansion**: scale up instances and traffic as metrics show remaining dependency capacity.
6. **Complete rollout**: open full traffic only once errors, latency, and backlogs stabilize.

Config Server may already return health UP while the Git backend remains slow. The broker may accept connections while consumer lag remains high. A Consul agent may answer health endpoints while KV requests are still rejected by ACLs. Readiness must therefore reflect actual ability to perform required work, not just process liveness.

## 13. Using Readiness, Startup, and Liveness Probes Correctly

In Kubernetes, the three probes serve distinct roles:

| Probe | Question | Usage During Config/Consul Outages |
|---|---|---|
| Startup | Has the application finished initialization? | Allows bounded bootstrap/retry duration. |
| Readiness | Is the instance fit to receive traffic? | Can keep a Pod out of the Service while mandatory configuration or critical dependencies are not ready. |
| Liveness | Is the process deadlocked or unrecoverable? | Should not fail solely because Config Server/Consul is temporarily unavailable if the process itself is healthy. |

If the liveness probe depends directly on Config Server and Config Server goes down, Kubernetes may mass-restart running Pods. Those restarts generate extra bootstrap requests right when the dependency is weak. Use readiness to control traffic and startup probes to allow bounded startup; reserve liveness for failures that genuinely require restarting the process.

Example Deployment limiting rollout rate:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  replicas: 20
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 2
```

`maxUnavailable` and `maxSurge` cap how many Pods are replaced or added during a rollout. They pace rollouts, yet do not automatically add jitter to application retries. Combine them with retry policies and readiness probes.

## 14. Using Last-Known-Good Config and Controlled Fallbacks

A running instance typically retains loaded property sources in the Spring `Environment`. When Config Server briefly loses connectivity, the instance can keep using in-memory configuration while business dependencies remain healthy. A newly started instance may lack that configuration and fail if the Config Data import is mandatory.

Options:

- Preserve enough running instances to serve traffic while fixing the dependency.
- Use tested local/default configuration for values that can genuinely fall back safely.
- If storing a last-known-good snapshot, attach explicit revision/label, timestamp, checksum, and expiration policies.
- Never reuse stale secrets or revoked credentials merely to keep availability up.
- Validate mandatory properties before allowing an instance to receive traffic.

`optional:configserver:` or `optional:consul:` permits a configuration source to be unavailable in certain Config Data scenarios. It does not supply a recent snapshot on its own and does not prove local values are safe. Fallbacks must be engineered explicitly.

## 15. Controlling Config Server and Consul Load During Recovery

Even when clients jitter retries, servers still need to cap incoming work.

- Run multiple Config Server instances behind a load balancer where architecture allows.
- Ensure the Git backend/cache does not fetch remotes overly frequently on every client call.
- Use bounded connection pools and reasonable timeouts.
- Cap concurrency on configuration and refresh endpoints.
- Protect Consul with capacity planning for KV reads, blocking queries, and ACL checks.
- Check broker queue depth/consumer lag before dispatching additional refresh events.
- Prevent cache stampedes by coalescing cache misses and staggering cache refreshes.
- Reserve capacity for health checks, administrative traffic, and critical requests.

Do not scale Config Server replicas indefinitely when the Git/Consul backend is the bottleneck. Scaling the front tier without checking downstream capacity can merely shift the overload point.

## 16. Example Retry Load Calculation When Many Clients Recover

Suppose 600 clients bootstrap together after an outage. Each client is allowed up to 6 calls within 30 seconds.

- Maximum total requests in that window is `600 × 6 = 3,600` requests.
- If evenly distributed, average load is about `3,600 / 30 = 120` requests/second.
- If all clients share the same retry schedule, load concentrates into sharp bursts around each backoff mark; peak load can far exceed the average.
- Adding full jitter and rolling out by cohort spreads requests over time and lowers peak concurrency.

This is an illustrative calculation, not a benchmark for Config Server. In real designs, measure processing time, connection pools, Git/Consul latency, error rates, and each dependency's capacity.

## 17. Observing Recovery Progress

Do not measure only request success rate. Track how much load retries and refreshes are generating.

| Metric | What to Observe |
|---|---|
| Config fetch request rate | Requests per second reaching Config Server, broken down by application/profile. |
| Retry attempt count | Number of retries, distributed by attempt number and client instance. |
| Retry delay histogram | Actual wait times; confirms jitter is spreading retry schedules. |
| HTTP 429/5xx/timeouts | Signs that the server is overloaded or the backend remains unstable. |
| Config Server latency | p50/p95/p99 and in-flight request count. |
| Consul KV latency/watch errors | Recovery health of the config store and watch loops. |
| Bus queue depth/consumer lag | Whether refresh events are queuing up or draining smoothly. |
| Refresh count per instance | Detects clients repeatedly refreshing or receiving duplicate events. |
| Ready replica count | Instances genuinely eligible to receive traffic. |
| Config revision/label | Confirms all clients use the intended revision. |
| Bean recreation errors | Detects `@RefreshScope` targets failing to reinitialize after refresh. |

Logs should include application name, instance ID, revision/label, attempt number, delay, and correlation/event ID. Never log secrets or full sensitive configuration.

## 18. Post-Outage Recovery Procedure

A playbook applicable to Config Server, Consul, or the broker:

1. **Stop amplification**: pause unnecessary automated rollouts/restarts; reduce or block unbounded retries.
2. **Stabilize dependencies**: confirm network, DNS, TLS, Consul, Git backend, Config Server, and broker are ready.
3. **Verify configuration**: call the endpoint from one canary client; confirm application/profile/label and property sources match expectations.
4. **Let a small cohort retry**: start a few instances or one service first; observe latency, error rates, and resources.
5. **Expand in waves**: increase client count once the prior wave stabilizes; maintain concurrency caps and jittered intervals.
6. **Scoped refreshes**: use Bus destinations or per-service refreshes instead of an immediate system-wide broadcast.
7. **Verify behavior**: check bean rebinding, `@RefreshScope`, database/API connections, and business health.
8. **Ramp traffic gradually**: increase traffic share as readiness and dependency capacity stabilize.
9. **Close the incident**: record timeline, peak request rate, retry counts, revisions, and changes made.
10. **Improve**: refine backoff, jitter, retry budgets, rollout policies, alerts, and game-day drills.

If load spikes again, step back to load shedding and wave-based expansion. Do not send another broadcast refresh just to test whether the system is healthy yet.

## 19. Common Errors

| Symptom | Cause | How to Handle |
|---|---|---|
| Config Server overloads as soon as it starts | All clients retry at the exact same time. | Add jitter, cap retries, roll out in waves, and apply rate limits. |
| Exponential backoff still produces spikes | Clients follow the same deterministic schedule. | Use full/equal jitter or stagger startup times. |
| Refresh broadcast increases 5xx errors | All clients fetch Config Server and recreate beans simultaneously. | Target destinations by service, split into cohorts, and coalesce events. |
| Pods restart continuously while Config Server is down | Liveness probe depends on Config Server. | Separate readiness/liveness and use a startup probe with a deadline. |
| Clients keep retrying 401/403 forever | Retrying all errors without classification. | Stop retrying auth/authorization errors and fix credentials/policies. |
| Multiple retry layers generate huge request volume | Nested retries across app, HTTP client, gateway, and mesh. | Pick one primary retry layer, cap total attempts and deadlines. |
| Consul recovers yet Config Watch still causes bursts | Many watch requests receive index updates together. | Stagger watch scheduling/reconnects and cap refresh concurrency. |
| Existing instances run while new instances fail to start | Running processes keep in-memory config; new startups need the mandatory source. | Preserve existing capacity, restore Config Server, and use tested fallbacks if appropriate. |
| Retries climb while success rate stays flat | Dependency remains overloaded or error is permanent. | Open circuit breaker, shed load, and investigate root cause. |

## 20. Hands-On Lab

### Step 1: Simulate synchronized client failures

Run multiple client instances in a lab environment pointing to a test Config Server. Briefly stop the server and record the timestamps of failed requests.

**Expected result:** observe clients beginning retries nearly simultaneously under a fixed schedule.

### Step 2: Add exponential backoff

Configure max attempts, initial interval, multiplier, and max interval for Config Client or Consul Config per your active version.

**Expected result:** lower request frequency compared to constant-interval retries.

### Step 3: Add jitter

Use Resilience4j or a custom retry interceptor for appropriate calls, or add jitter to platform startup schedules. Compare per-instance retry timestamp histograms.

**Expected result:** requests spread out instead of clustering around fixed timestamps.

### Step 4: Test retry caps and circuit breakers

Set max attempts/deadlines, classify retryable vs. non-retryable errors, then simulate 503, 403, and timeouts.

**Expected result:** 503/timeouts are retried within limits; 403 stops early and is handled as a permission error.

### Step 5: Test cohort-based refresh

Run multiple clients connected to Bus. Send `busrefresh` to one service or instance group first, observing Config Server request rate and refresh count. Then test a broadcast for comparison.

**Expected result:** understand the load impact of Bus-wide vs. scoped refreshes.

### Step 6: Practice wave-based recovery

Restore Config Server, allow only a small group of clients to bootstrap/refresh, confirm readiness, and expand to the next group. Test configuring liveness without depending on Config Server.

**Expected result:** establish a controlled recovery playbook and avoid restart storms.

## 21. Self-Check

1. How do a retry storm and a refresh storm differ?
2. Why can plain exponential backoff still produce synchronized bursts?
3. How does jitter alter a retry schedule?
4. How does full jitter differ from equal jitter?
5. Why are retry budgets, request timeouts, and total deadlines necessary?
6. How does Spring Cloud Config Client's `max-attempts` count the initial call?
7. What should be noted about `useRandomPolicy` in Spring Cloud Config 5.1?
8. Does Spring Cloud Consul retry automatically guarantee jitter?
9. Why should 401/403 or invalid certificate errors never be retried indefinitely?
10. How can nested retries across multiple layers multiply request volume?
11. Why can a `busrefresh` broadcast create heavy load right after an outage?
12. How can Config Watch and refresh events be staggered?
13. What roles do readiness, startup, and liveness probes play during recovery?
14. Why can an existing process keep running while a new instance fails to bootstrap?
15. Which metrics indicate the system is recovering steadily?

Upon completing this lab, learners can design bounded retries with jitter, control refreshes by cohort, use readiness and wave rollouts for gradual recovery, and monitor load to prevent turning a brief outage into a prolonged retry storm.

## References

- [Spring Cloud Config Client – Retry](https://docs.spring.io/spring-cloud-config/reference/client.html): fail-fast, retry properties, max attempts, and version-specific random policy.
- [Spring Cloud Consul – Retry](https://docs.spring.io/spring-cloud-consul/reference/retry.html): retrying when Consul is unavailable, default backoff, and custom `consulRetryInterceptor`.
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry): retry predicates, attempt limits, and `IntervalFunction`.
- [AWS Builders' Library – Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): timeouts, backoff, jitter, and avoiding synchronized retries.
- [Kubernetes – Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): distinguishing probes and cascading restart risks.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): `maxUnavailable`, `maxSurge`, and rolling updates.
