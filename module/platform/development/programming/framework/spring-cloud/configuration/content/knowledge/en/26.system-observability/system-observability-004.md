# Observing Git Fetch Duration, Backend Access, and Retries

Spring Cloud Config sits on the startup and runtime path of many applications. When a Config Client requests configuration, the request travels over HTTP to Config Server, which then calls `EnvironmentRepository` to retrieve data from Git or the configured backend. If the backend is slow, fails authentication, is unreachable, or must re-fetch the repository, both Config Server response time and client startup time can increase.

To diagnose root causes accurately, measure each leg: the HTTP request, `EnvironmentRepository` processing, backend access, Git clone/fetch/checkout, and retries. An HTTP 200 does not guarantee configuration came from the latest commit; Config Server may be serving a cached local working copy while the Git remote is temporarily unavailable.

This lesson shows how to use Micrometer Observation, metrics, traces, health indicators, and logs to observe that flow; how to interpret `refreshRate`, `clone-on-start`, timeouts, and retries; and how to build dashboards and alerts that catch slow backends or stale configuration.

After this lesson, you will be able to:

- Describe the request path from Config Client through Config Server to Git/backends.
- Measure `EnvironmentRepository` processing time using built-in metrics and spans.
- Distinguish HTTP duration, backend read duration, and Git fetch duration.
- Understand the effects of lazy clone, the local working copy, and `refresh-rate`.
- Track repository health and the actual revision being served.
- Configure appropriate timeouts and retries for Config Client.
- Distinguish client retries from server-side Git re-fetches.
- Build repeatable dashboards, alerts, and diagnostic workflows.

## 1. Path of a Configuration Fetch

With a Git backend, Config Server does not read the Git remote directly for every file operation. The server manages a local working copy as a cache. When a request arrives, the server resolves application, profile, and label, inspects the local repository, optionally fetches the remote according to its refresh policy, and then reads configuration files to return an `Environment` to the client.

~~~mermaid
sequenceDiagram
    participant Client as Config Client
    participant HTTP as Config Server HTTP
    participant Repo as EnvironmentRepository
    participant Git as Git remote
    participant Local as Local working copy

    Client->>HTTP: GET /{application}/{profile}/{label}
    HTTP->>Repo: findOne(application, profile, label)
    Repo->>Local: Check clone and label
    alt Fetch needed per refreshRate
        Repo->>Git: fetch refs/objects
        Git-->>Repo: Fetch result
        Repo->>Local: Update working copy
    else Not yet time to fetch
        Note over Repo,Local: Use current local working copy
    end
    Repo->>Local: Read property sources
    Local-->>Repo: Configuration files
    Repo-->>HTTP: Environment + version
    HTTP-->>Client: HTTP response
~~~

Each leg can be measured separately:

| Leg | Duration to Observe | Signs When Slow |
|---|---|---|
| Client → Config Server | DNS, connect, TLS, HTTP response | Client startup is slow even when server processing is fast |
| Config Server HTTP | Queue/threads, controller, serialization | Multiple unrelated requests slow down together |
| `EnvironmentRepository.find` | Total Environment lookup time | Only configuration read requests are slow |
| Git remote access | Connect, auth, object fetch | Latency spikes or backend errors |
| Local repository | Label checkout, file reads, search paths | Git remote is fast yet server remains slow |
| Client retry | Call count and backoff wait time | Startup stretches across successive attempts |

A single Config Data import can trigger multiple calls to Config Server. Spring Boot first loads configuration with the `default` profile to discover active profiles, then makes another call for the active profiles. Thus, two or more requests at startup are not automatically an error or a retry. Compare application, profile, label, and trace ID before drawing conclusions. See [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html).

## 2. Built-In Metrics in Spring Cloud Config

Modern Spring Cloud Config creates a Micrometer Observation around `EnvironmentRepository`. This observation provides a timer, a long-task timer, and a span:

| Metric/Span Name | Type | Meaning |
|---|---|---|
| `spring.cloud.config.environment.find` | Timer | Time to complete an Environment lookup |
| `spring.cloud.config.environment.find.active` | Long task timer | Environment lookups currently in progress |

The observation attaches low-cardinality tags:

- `spring.cloud.config.environment.application`: requested application.
- `spring.cloud.config.environment.class`: `EnvironmentRepository` implementation class.
- `spring.cloud.config.environment.label`: Git label or backend label.
- `spring.cloud.config.environment.profile`: requested profile.

The tags documented by Spring Cloud Config conventions belong to the low-cardinality group. Still, actual tag values must be controlled: if `label` is a new commit SHA on every release, the number of label values grows unboundedly. For custom metrics, prefer stable branches/profiles; record commit SHAs in logs or traces to investigate specific releases.

Metrics help answer:

- How long are configuration read requests taking?
- How many Environment lookups have completed?
- How many operations are unusually long-running?
- Which backend is being used via the `class` tag?
- Which application/profile/label combinations frequently produce slow requests?

Timers can be analyzed by count, total time, max, and percentiles/histograms when the registry is configured. Long-task timers reveal in-flight operations, which is useful when a backend hangs or a fetch stalls.

**Important limitation:** `spring.cloud.config.environment.find` measures the entire Environment lookup operation. It is not a dedicated Git-fetch metric. If the repository skips fetching because the local working copy is still within `refreshRate`, the timer mainly reflects local repository reads and response assembly. If you need exact breakdowns of DNS, TLS, JGit fetch, checkout, and file reads, add instrumentation at those points.

These metric, span, and tag names are documented in Spring Cloud Config [Observability](https://docs.spring.io/spring-cloud-config/reference/observability.html). Check the documentation for your exact release train, as names or support levels can vary between versions.

## 3. Enabling Metrics and Exporting Data

Spring Boot Actuator uses Micrometer to collect metrics. To let Prometheus scrape Config Server, add the corresponding registry:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Expose the necessary endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
~~~

Prometheus scrapes `/actuator/prometheus`. `/actuator/metrics` is helpful for inspecting meter names and tags during diagnostics, but should not be used as the metrics backend for production scraping. Use a registry/Prometheus or equivalent monitoring system for continuous collection.

Several platform metrics are also useful when investigating Config Server:

| Metric Family | Used to Diagnose |
|---|---|
| `http.server.requests` | Request count, status, and latency of Config Server |
| `jvm.memory.*` | Heap and non-heap pressure when processing many files |
| `jvm.gc.*` | Garbage collection pauses |
| `jvm.threads.*` | Thread usage and contention/blocking |
| `process.*`, `system.*` | CPU, file descriptors, and process resources |
| `disk.*` | Capacity and filesystem health holding the local clone |

Default meters depend on the server runtime and libraries on the classpath. Inspect actual meters at `/actuator/metrics` before writing dashboard queries.

Do not expose `metrics`, `prometheus`, or health details publicly if endpoints can leak internal details. Protect them with network policies, authentication, and proper authorization.

## 4. Observing Git Fetch Duration

By default, the Git backend clones the remote repository on the first request—a lazy clone. Consequently, Config Server can start up cleanly even if the Git URI is wrong or the Git server is unreachable; the failure surfaces only on the first configuration request targeting that repository.

You can require cloning at startup:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          clone-on-start: true
          timeout: 5
          refresh-rate: 30
~~~

Meaning:

- `clone-on-start: true`: validates and clones the repository while Config Server starts up, surfacing configuration source errors early.
- `timeout`: time limit for establishing an HTTP/SSH connection to Git; currently defaults to 5 seconds.
- `refresh-rate`: interval in seconds controlling update fetches from Git.

`timeout` is the Git connection timeout, not the total time to finish cloning/fetching, reading files, and returning the HTTP response. A large fetch or a repository with many objects can still take longer.

### Understanding `refresh-rate`

| Value | Behavior |
|---|---|
| `0` (default) | Fetches Git updates on every matching request |
| Positive number, e.g., `30` | Checks/fetches updates only at the configured interval |
| Negative number | Does not refresh the repository from remote |

`refresh-rate: 0` helps the server pick up new commits immediately, but each request can add load to the Git remote. When many clients start simultaneously, the Git provider may be hit with a burst of fetches.

Setting a positive `refresh-rate` reduces fetch frequency and backend load, at the cost of extra delay before new configuration appears in the local working copy. Choose the interval based on freshness requirements, Config Client count, and Git provider limits.

### Tracking Fetch Success and Freshness

Do not measure latency alone. Record:

- Timestamp of the latest successful fetch.
- Timestamp of the latest failed fetch.
- Revision/commit SHA of the local working copy.
- Desired revision from the release pipeline.
- Time elapsed since the last successful fetch.
- Repository/remote corresponding to the request.

Config Server can keep returning configuration from its local working copy if the Git remote goes down after a successful clone. With a positive `refresh-rate`, a failed fetch may not fail the current request; the local copy keeps the old revision. When Git recovers, the next fetch updates the local copy.

If the local working copy was modified or diverged from the remote, fetch may fail to overwrite conflicting changes. `force-pull` can force the server to reset the working copy to the remote state, discarding local changes. Enable it only when the local clone is treated as a disposable cache with no manual changes to preserve.

Hence, HTTP 200 and health UP do not prove the server is serving the latest commit. Compare the returned revision against the desired revision. With multiple Config Server replicas, each instance maintains its own local working copy and may drift in freshness; dashboards must break metrics down by instance.

## 5. Tracking Backend Access and `EnvironmentRepository`

Spring Cloud Config supports more than just Git. A server can use the native filesystem, Vault, JDBC, SVN, or a composite repository depending on modules and configuration. The `spring.cloud.config.environment.class` tag identifies which `EnvironmentRepository` implementation served the request.

When a backend is slow, inspect both total `environment.find` duration and backend-specific metrics if provided by its library.

Example indicators:

| Backend | Components to Observe |
|---|---|
| Git | DNS/TLS, auth, remote fetch, fetched object count, checkout, and filesystem cache |
| Native filesystem | Disk latency, access permissions, file count, and search paths |
| JDBC | Connection pool, query latency, locks, and database availability |
| Vault | Token/auth, API latency, lease/secret backend, and rate limits |
| Composite | Latency and errors of each member repository; aggregation order/strategy |

Do not assume Git metrics apply to JDBC or Vault. With a composite repository, a single slow member can drag out the entire request or make the outcome depend on error-handling strategy.

If a backend lacks granular instrumentation, create a custom Observation in the adapter or a wrapper around the backend operation. The example below illustrates timing a dedicated fetch phase. `fetchFromRemote()` represents an actual adapter call; it is not a built-in `EnvironmentRepository` API:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.stereotype.Component;

@Component
public class GitFetchObservation {

    private final ObservationRegistry observationRegistry;

    public GitFetchObservation(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public <T> T observeFetch(java.util.function.Supplier<T> fetchFromRemote) {
        return Observation.createNotStarted(
                "config.git.fetch",
                observationRegistry
            )
            .lowCardinalityKeyValue("backend", "git")
            .observe(fetchFromRemote);
    }
}
~~~

An Observation can produce both timers and spans when corresponding handlers are registered. Attach stable tags such as backend or repository class. Never place commit SHAs, tokens, URLs containing credentials, user IDs, or large numbers of arbitrary branch names into metric tags. Keep high-cardinality values in controlled traces/logs or store them as a revision field.

## 6. Config Server Health Indicator

Config Server includes a Health Indicator that checks whether `EnvironmentRepository` is operational. By default, the indicator asks the repository for configuration for application `app`, profile `default`, and the default label.

If production uses different applications/profiles/labels, configure probes aligned with actual workloads:

~~~yaml
spring:
  cloud:
    config:
      server:
        health:
          repositories:
            orders-prod:
              name: order-service
              profiles: prod
              label: main
            payments-prod:
              name: payment-service
              profiles: prod
              label: release
~~~

The health indicator can be disabled via `spring.cloud.config.server.health.enabled=false`. Separate DOWN status behavior can be configured per operational requirements.

The health indicator is useful for detecting repositories unable to return data. However, it does not replace a revision freshness check. If Config Server is serving a stale local working copy, the health probe can pass even when the Git remote cannot update. Catch that scenario by tracking fetch failures and the local copy's revision.

On the Config Client side, there is also a health indicator checking Config Server. Results are cached to reduce requests; the current default TTL is 5 minutes and can be adjusted via `health.config.time-to-live` (milliseconds). Keep this cache in mind when reading dashboards so an old cached UP is not mistaken for a fresh check.

## 7. Observing HTTP Requests and Distributed Traces

Aggregated metrics tell you requests are slow; traces pinpoint which leg caused the delay. An ideal trace for a configuration fetch includes:

1. Config Client initiates the config fetch request.
2. Config Server receives the HTTP request.
3. `EnvironmentRepository.find` begins.
4. Git/backend access starts and finishes.
5. Server reads property sources and returns the response.
6. Config Client completes loading configuration.

Spring Cloud Config declares the `spring.cloud.config.environment.find` span around `EnvironmentRepository`. Spring Boot uses Micrometer Observation and Micrometer Tracing to correlate metrics with traces. Logs can automatically include `traceId` and `spanId` when Micrometer Tracing is configured.

Example log with useful metadata:

~~~text
timestamp=2026-11-27T10:15:00Z
service=config-server
instance=config-server-2
application=order-service
profile=prod
label=main
revision=8f31c42
event=config-fetch-completed
duration_ms=842
result=success
traceId=...
~~~

Never log property values, passwords, tokens, or entire configuration responses. For client-server correlation, propagate trace context via a properly instrumented HTTP client. For custom clients that do not propagate trace context automatically, configure propagation explicitly.

To inspect JGit fetch duration separately, create a custom span/observation around the fetch operation. The `environment.find` span covers overall repository work; do not infer Git fetch percentage solely from the aggregate metric.

## 8. Distinguishing Client Retries from Server-Side Git Fetches

Two mechanisms are often confused:

- **Config Client retry:** re-issuing the HTTP request to Config Server when the client cannot fetch configuration, especially important at startup.
- **Git refresh/fetch:** Config Server checking the Git remote and updating its local working copy per `refresh-rate`.

Client retry does not configure retries for JGit. If the Git remote is failing while Config Server still returns its local working copy, the client may receive HTTP 200 with an old revision; client retry cannot detect stale data when the response succeeds.

`spring.cloud.config.retry.*` properties belong to Config Client. Standard Git backend configuration has no equivalent server-side Git retry property group; if dedicated retries are needed for fetch or custom backend operations, implement them in the repository/adapter layer or rely on Git provider and infrastructure resilience.

If Config Server has no local clone and Git is unreachable, requests fail. Client retry then re-calls Config Server, but while the backend remains down, extra attempts only add load. Track the root cause on the server and backend.

### Configuring Retries at Startup

With Spring Cloud Config 5.1, retries can be enabled as follows:

~~~yaml
spring:
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1s
        max-interval: 2s
        multiplier: 1.1
      request-connect-timeout: 2000
      request-read-timeout: 5000
~~~

In this configuration:

- `fail-fast: true` prevents the application from continuing startup if required configuration cannot be obtained.
- `retry.enabled: true` enables retries for config fetch requests.
- `max-attempts` includes the initial attempt. A value of 6 means one initial call and up to five retries.
- `initial-interval` is the initial wait duration.
- `multiplier` increases wait duration exponentially.
- `max-interval` caps wait time between attempts.
- `request-connect-timeout` and `request-read-timeout` bound connecting to and reading responses from Config Server.

In the example, `max-interval: 2s` is an illustrative application choice; pick values based on startup budgets and real timeouts. Do not let total retry duration exceed the container startup window allowed by orchestration.

Prior to Spring Cloud Config 5.1, retries relied on Spring Retry and required that dependency on the classpath. Starting with 5.1, retries use Spring Framework's retry mechanism; set `spring.cloud.config.retry.enabled=true`. Check your exact version's documentation before upgrading because dependencies and enablement changed.

If `spring.config.import` is placed inside a profile file like `application-prod.yml`, retry settings may need to be passed as query parameters on the `configserver:` URL itself per Config Client documentation. Do not assume profile-specific properties are available early enough to govern that profile's import.

## 9. Retries, Multiple Config Server URLs, and Error Boundaries

Multiple Config Server URLs can be configured so the client tries servers in order. With a list of URLs in `spring.cloud.config.uri`, the default strategy is `always`, which does not mean every HTTP error triggers fallback: responses like 500 or 401 do not make the client try the next URL. With `connection-timeout-only`, the client switches URLs only when Config Server is down or a connection timeout occurs. Not all errors represent availability failures:

- Connection errors or timeouts may indicate a server is temporarily unavailable.
- HTTP 401 usually indicates credential or authorization failure.
- HTTP 400 usually indicates an invalid request.
- HTTP 404 may indicate missing application/profile/label, though with a Git backend, remote Git call failures can also surface as 404 depending on context.

`spring.cloud.config.multiple-uri-strategy` controls how multiple URLs are tried when using `spring.cloud.config.uri`. With multiple `spring.config.import` locations, if `fail-fast` is enabled the client stops on the first failed call; if disabled, the client tries locations in order until one succeeds. `multiple-uri-strategy` does not apply to import locations. Verify which endpoint configuration style you use before expecting failover behavior.

Never retry permanent configuration errors—such as wrong credentials, wrong application name, or nonexistent labels—indefinitely. Retries must have bounds, backoff, and jitter so clients do not all retry in lockstep. During prolonged backend outages, shed load, alert, and restore the backend instead of arbitrarily raising `max-attempts`.

## 10. Measuring Retries and Backend Failures

Config Client retries should be observed with:

- Config Server request count per startup.
- Retry count and total backoff duration.
- Final error after exhausting attempts.
- Called Config Server URL/instance.
- HTTP status and exception class.
- Requested application/profile/label.

Config Server should track:

- `EnvironmentRepository.find` invocation count.
- Timer and long-task timer.
- Fetch success/failure per repository.
- Time since last successful fetch.
- Local revision currently served.
- Git connection timeouts, authentication failures, DNS/TLS failures.
- Local clone disk usage and filesystem read errors.

If default metrics lack detailed retry counters, add custom counters/observations in a client retry interceptor or retry controller component. Name metrics clearly, e.g., `config.client.retry.attempts` and `config.git.fetch.failures`; these are application-defined metric names, not defaults built into Spring Cloud Config.

A retry that eventually succeeds is still a signal worth tracking. Watching only final success rates can hide an intermittent backend and rising startup times.

## 11. Designing Operational Dashboards

A dashboard should separate Config Client, Config Server, and backends into distinct observation rows:

| Area | Recommended Panels |
|---|---|
| Client | Startup config fetch duration, retry attempts, fetch errors, request count by profile |
| Server HTTP | Request rate, p50/p95/p99 latency, status codes, thread usage |
| EnvironmentRepository | `environment.find` count, duration, active long tasks, backend class |
| Git | Fetch duration, fetch failures, last successful fetch age, local revision |
| Other backends | Latency, timeouts, error rate, and pool/connection status |
| Freshness | Desired revision vs. revision served by the server |
| Runtime | CPU, heap, GC, threads, and disk usage |

With multiple Config Server replicas, include instance ID on the dashboard to spot a replica with a stale local working copy or isolated Git connectivity issue. A load-balanced request succeeding on replica A does not prove replica B is in sync.

### Alert Suggestions

- `environment.find` p95 exceeds SLO across multiple consecutive windows.
- Long-task timer rises or repository operations remain active abnormally long.
- Git fetches fail repeatedly or time since last successful fetch exceeds freshness limit.
- Desired revision differs from served local revision for too long.
- Client retries surge or multiple instances fail startup.
- Config Server health reports DOWN for a production repository.
- HTTP 5xx/404 spikes coincide with Git backend errors.
- Disk holding local clones approaches full or Config Server restarts wipe local cache during a remote outage.

Set thresholds from your system's baseline and SLOs. A large repository has different latency characteristics from a small one; do not apply one fixed threshold across all environments.

## 12. Investigation Workflow for Slow Config Client Fetches

When an alert fires, proceed in order:

1. Identify which client is slow, which profile/label it requested, and its startup timestamp.
2. Check HTTP durations on both client and server.
3. Locate the corresponding trace and inspect the `environment.find` span.
4. If `environment.find` is slow, check Git/backend access and the local filesystem.
5. Cross-check `refresh-rate` to determine whether the request needed a remote fetch or read the local copy.
6. Check DNS, TLS, credentials, Git provider rate limits, and `git.timeout`.
7. Check server health and the local revision being served.
8. Check client retry attempts, connect/read timeouts, and multiple Config Server URLs.
9. Once the backend recovers, confirm the new revision was fetched and clients loaded the desired revision.

Common diagnostic patterns:

| Observation | Possible Cause | Where to Check |
|---|---|---|
| HTTP server slow, `environment.find` also slow | Backend or repository processing is slow | Inspect traces, Git fetch, and disk |
| HTTP server fast yet client startup slow | DNS/connect/TLS, response read, or client retries | Inspect client trace, timeouts, and attempt counts |
| `environment.find` fast yet config is stale | Server returns un-updated local working copy | Compare revision, last fetch, and refresh-rate |
| Only one Config Server replica slow | Replica-specific clone/cache, network, or disk issue | Compare metrics by instance |
| Startup slow only on first request | Lazy clone or downloading many Git objects | Enable clone-on-start to detect early and measure startup |
| Client retries rising while Git fetches stay flat | Client cannot reach Config Server or server errors before backend | Check HTTP, network, and server health |
| HTTP 200 while remote backend is down | Server still serves local working copy | Check freshness, not status code alone |

## 13. Testing Backend and Retry Scenarios

A staging test suite should simulate:

- **Cold start:** clear the local clone in test, start Config Server, and measure initial clone duration.
- **Warm request:** request the same application/profile/label again to measure local working copy efficiency.
- **Refresh rate:** push a Git commit, call continuously, and observe when local revision updates with `refresh-rate: 0` vs. a positive value.
- **Git latency:** inject controlled network delay to observe the timer and long-task timer.
- **Git unavailable:** sever remote connectivity after a successful clone; verify the server can serve the local copy and revision stays unchanged.
- **No local clone:** restart Config Server while Git is down; verify requests fail when lazy clone has no cache.
- **Client retry:** make Config Server unavailable during startup, then restore it before attempts exhaust.
- **Authentication failure:** supply invalid credentials to verify clear error reporting without infinite retries.
- **Multiple replicas:** create a scenario where one replica fetches and another fails; compare revisions and health.
- **Recovery:** restore Git, verify the next fetch updates the revision, and confirm clients receive the new configuration.

Record start/end timestamps, application/profile/label, Config Server instance, revision, HTTP status, retry count, and backend outcome. Never use production repositories or disrupt backends serving live traffic for tests.

## 14. Common Issues

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Config Server starts cleanly but first request fails | Lazy clone did not run during startup | Enable `clone-on-start` to validate repository early |
| Every request is slow and Git provider is overloaded | `refresh-rate: 0` fetches on every request | Choose a positive refresh rate aligned with freshness SLO |
| Config Server returns 200 yet clients use stale config | Local working copy still served during Git outage | Track revision and last successful fetch |
| Client startup takes a long time after an outage | Cumulative retry/backoff or excessive timeouts | Size retry budget and timeouts to startup budget |
| Retries do not run in Config Client 5.1 | `spring.cloud.config.retry.enabled` not enabled | Explicitly enable retry and `fail-fast` as required |
| Retries do not work in older versions | Missing Spring Retry dependency or interceptor | Check release train and dependencies |
| Health UP yet Git lacks new commits | Repository health check can succeed from local clone | Add revision-based freshness checks |
| Only one replica returns stale config | That replica's local working copy is out of sync | Compare fetch timestamps and revisions per instance |
| Git timeout does not bound overall operation as expected | `git.timeout` limits connection establishment only | Add HTTP client timeouts and monitor full request duration |
| Dashboard explodes in time series count | Commit SHAs or arbitrary labels placed in metric tags | Use low-cardinality tags; put revisions in logs/traces |

## 15. Production Checklist

- Enable Actuator metrics and the right registry; secure management endpoints.
- Monitor `spring.cloud.config.environment.find` and `.active`.
- Monitor the `spring.cloud.config.environment.find` span.
- Separate HTTP request latency from backend fetch latency.
- Explicitly decide `clone-on-start` per fail-fast requirements.
- Choose `refresh-rate` based on freshness SLO and Git provider load.
- Track local revision and timestamp of the last successful fetch.
- Configure Git connection timeout and Config Client connect/read timeouts.
- Enable bounded retries for Config Client startup when needed.
- Distinguish client retries from Config Server Git fetches.
- Configure health probes for actual production applications/profiles/labels.
- Monitor each Config Server replica and its local working copy individually.
- Never log secrets or config values.
- Never put commit SHAs, tokens, or arbitrary branches into metric tags.
- Test Git outages, cold clones, retry exhaustion, and recovery.
- Mark rollouts successful only after verifying the actual served revision.

## 16. Self-Check

1. Which part of the request does `spring.cloud.config.environment.find` measure?
2. Why is `environment.find` alone insufficient to determine exact JGit fetch time?
3. How do `refresh-rate: 0`, a positive value, and a negative value differ?
4. Why can Config Server return HTTP 200 while the Git remote is unreachable?
5. How does `clone-on-start` change when Git errors are detected?
6. Which application/profile/label does Config Server Health Indicator check by default?
7. How do client retry and Git refresh/fetch differ in component and timing?
8. In Spring Cloud Config 5.1, does `max-attempts: 6` mean six retries or six total calls?
9. Why should wrong Git credentials or missing labels not be retried indefinitely?
10. What data must be tracked to detect a Config Server replica serving a stale revision?

Deploy a Config Server and a Config Client in staging using a Git repository with at least two commits. Enable `clone-on-start`, Prometheus metrics, and tracing. Measure the initial clone, a warm request, and a request after pushing a new commit. Try setting `refresh-rate` to 0 and then to a positive value, comparing fetch counts and update latency. Next, disconnect the Git remote after the local clone exists to observe the server serving the old revision; restart the server while the remote remains down to verify cold-start failure. Finally, induce a Config Server connectivity error to test client retries, then correlate retry count with traces and startup duration. Record desired vs. applied revisions at every step.

## References

- [Spring Cloud Config — Observability](https://docs.spring.io/spring-cloud-config/reference/observability.html)
- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Health Indicator](https://docs.spring.io/spring-cloud-config/reference/server/health-indicator.html)
- [Spring Cloud Config — Config Client, Retry, Multiple URLs and Timeouts](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
