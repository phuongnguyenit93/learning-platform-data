# Measuring Configuration Latency, Errors, and Query Counts

Spring Cloud Config distributes configuration via requests between Config Client and Config Server. A client typically queries configuration at startup or when refreshed; it does not call Config Server every time a bean reads a property. Therefore, observing configuration behavior requires measuring the right events: client fetch counts, duration of each fetch, connection or processing errors, refresh counts, and how long Config Server takes to serve requests.

Three key indicators are **latency**, **errors**, and **request volume**. Latency shows how long clients wait to receive configuration. Error rate shows the reliability of Config Server and downstream sources like Git. Request count shows how much load startup, retries, or refreshes are generating. Combining these three metrics by application, instance, and operation type lets operations teams detect slow Config Servers, authentication failures, refresh storms, or a subset of replicas repeatedly re-fetching configuration.

This lesson covers using Micrometer, Spring Boot Actuator, Prometheus, structured logs, and tracing to observe the configuration flow from client to server and repository. You will also design custom metrics for Config Client, separate HTTP errors from post-response parse/bind errors, build dashboards, set alerts, and avoid leaking secrets or creating metrics with excessive cardinality.

After this lesson, you will be able to:

- Identify measurement points across Config Client, Config Server, and repositories.
- Distinguish Environment fetch requests from in-application property reads.
- Measure fetch counts, fetch duration, error rates, and refresh counts.
- Use Spring Boot's built-in HTTP metrics when HTTP client/server instrumentation is enabled.
- Create custom business metrics with Micrometer when tracking config fetches.
- Export metrics via Actuator and Prometheus.
- Write PromQL queries for p95 latency, request rate, and error ratio.
- Correlate logs, traces, and config revisions to investigate incidents.
- Bound cardinality and protect sensitive configuration data.

## 1. End-to-End Observability of the Configuration Fetch Flow

A configuration fetch can traverse multiple components:

~~~mermaid
flowchart LR
    A["Application startup / refresh"] --> B["Config Client"]
    B -->|"HTTP request"| C["Load balancer"]
    C --> D["Config Server"]
    D --> E["EnvironmentRepository"]
    E --> F["Git / Vault / backend"]
    D -->|"Environment response"| B
    B --> G["Parse, decrypt, bind"]
    G --> H["Application Environment"]
~~~

Each layer answers a different question:

| Measurement Point | Question | Example Metrics |
|---|---|---|
| Config Client | How long did the client fetch take? Were there retries or timeouts? | Fetch duration, attempt count, error count |
| Load balancer | Were requests skewed or timing out? | Upstream latency, retries, 5xx |
| Config Server HTTP | How many requests did the server receive and what status codes did it return? | HTTP request count, duration, status |
| Repository backend | How long did Git/Vault/Consul take to return data? | Repository lookup duration, backend errors |
| Client processing | Did the response parse, decrypt, and bind cleanly? | Parse/decrypt/bind failure count |
| Refresh lifecycle | How many refreshes occurred and what were their outcomes? | Refresh events, refresh success/failure |
| Runtime | Did the new configuration cause service errors? | Readiness, business error rate, latency |

Do not measure only HTTP 200 at Config Server. The server can return a successful response while the client still fails to parse, decrypt, validate, or bind it. Conversely, the client can time out even though the server finished processing the request if the response never reached the client.

## 2. Counting Configuration Queries Accurately

Config Client usually fetches the Environment by application, profile, and label at startup or upon a refresh request. A business request reading <code>@Value</code> or <code>@ConfigurationProperties</code> normally uses values already loaded in-process and does not issue a new request to Config Server.

Distinguish between:

- **Environment fetch:** a single logical client call to Config Server to retrieve property sources.
- **HTTP attempt:** an actual HTTP request sent; retries can produce multiple attempts for one logical fetch.
- **Refresh event:** a refresh instruction received from an endpoint or Bus.
- **Property access:** reading a value from the Environment or a bean, which normally does not call Config Server.
- **Server request:** an HTTP request received by Config Server; may include retries and requests from many clients.

For example, a startup fetch that times out twice and succeeds on the third attempt can be recorded as:

| Metric | Value |
|---|---:|
| Logical fetch | 1 |
| HTTP attempts | 3 |
| Failed attempts | 2 |
| Successful attempts | 1 |
| Startup config operation | 1 |

Looking only at HTTP requests on Config Server shows three requests. Counting only the startup fetch shows one. Both are useful, but they answer different questions.

A single <code>busrefresh</code> also does not equal one Config Server query. One Bus event can be broadcast to many clients; each matching client executes its own fetch. With retries, actual request counts grow even higher.

## 3. Built-In HTTP Metrics from Spring Boot

Spring Boot Actuator and Micrometer can provide HTTP metrics for server and client when the corresponding components are instrumented.

On the server side, the standard metric is:

- <code>http.server.requests</code>: duration and count of incoming HTTP requests to the application.
- Common tags: <code>method</code>, <code>uri</code>, <code>status</code>, <code>outcome</code>, <code>exception</code>.

On the client side, <code>http.client.requests</code> may be recorded when the HTTP client is supported and instrumented—such as RestClient, WebClient, or RestTemplate depending on your Spring Boot configuration and version.

Do not assume every version of Spring Cloud Config Client emits a fixed metric name like <code>config.client.requests</code>. Whether <code>http.client.requests</code> is present also depends on which HTTP client Config Client uses and which instrumentation is enabled. Inspect actual metrics at <code>/actuator/metrics</code> or in Prometheus before building dashboards.

### Server Metrics for Config Server

Environment requests usually appear in <code>http.server.requests</code>. Filter by URI template, method, and status to see:

- How many GET requests were received.
- Which requests returned 2xx, 4xx, or 5xx.
- p50, p95, and p99 latency.
- Which requests are abnormally slow per Config Server instance.

The URI tag should be the route template recorded by the framework; do not inject URLs containing dynamic values, tokens, or arbitrary labels into tags.

### Client Metrics for Config Client

If the HTTP client is instrumented, <code>http.client.requests</code> helps observe Config Server call durations and response statuses. If no suitable metric exists, or you need to distinguish startup, refresh, retry, parse, and bind, add custom metrics at the Config Client boundary.

## 4. Enabling Actuator and the Prometheus Endpoint

Add Actuator and the Prometheus registry dependency matching your project's Spring Boot version. Example configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        http.server.requests: true
        http.client.requests: true
        config.client.fetch: true
~~~

<code>micrometer-registry-prometheus</code> provides the registry for Prometheus scraping. The endpoint is typically:

~~~http
GET /actuator/prometheus
~~~

You can inspect a specific metric via:

~~~http
GET /actuator/metrics/http.server.requests
~~~

<code>/actuator/metrics</code> is useful for spot checks, whereas the Prometheus endpoint serves scraping and time-series storage. Management/metric endpoints should be restricted to a management port or private network and protected with appropriate authentication/authorization. Never expose all of Actuator to the Internet just so Prometheus can read metrics.

### Verify Actual Metrics

Before building a dashboard:

1. Trigger a Config Client request to Config Server.
2. Check <code>http.server.requests</code> on Config Server.
3. Check <code>http.client.requests</code> on the client if HTTP instrumentation is present.
4. Check that the Prometheus endpoint exposes the expected metrics and tags.
5. Confirm failed requests are also recorded.
6. Verify URI tags contain no tokens, secrets, or sensitive dynamic values.

If client metrics do not appear, check HTTP client instrumentation and dependencies before creating a duplicate-named metric or concluding Config Client is not fetching.

## 5. Designing Custom Metrics for Config Client

When you need to separate a logical fetch from individual HTTP attempts, create configuration-meaningful metrics. A metric set can include:

| Metric | Type | Meaning |
|---|---|---|
| <code>config.client.fetch</code> | Timer | Duration of one logical fetch |
| <code>config.client.fetch.attempts</code> | Counter | Number of actual HTTP attempts |
| <code>config.client.fetch.errors</code> | Counter | Number of failed fetches |
| <code>config.client.refresh.events</code> | Counter | Number of refresh events received |
| <code>config.client.refresh.failures</code> | Counter | Number of incomplete/failed refreshes |
| <code>config.client.config.age</code> | Gauge | Age of the currently active revision |
| <code>config.client.last.success</code> | Gauge | Timestamp of the last successful fetch, if needed |

These are metric names defined by your application/platform team, not default names guaranteed by Spring Cloud Config. Pick a consistent naming convention and document units, meaning, and instrumentation boundaries clearly.

A Micrometer Timer automatically tracks recording count and total duration. With histogram enabled, it also emits buckets for computing percentiles in Prometheus. Thus, <code>config.client.fetch</code> both measures latency and reports logical fetch count via the <code>_count</code> suffix.

### Recommended Tags

Bounded, easily grouped tags:

- <code>application</code>: service name from a controlled list.
- <code>trigger</code>: <code>startup</code>, <code>refresh</code>, <code>bus</code>, or <code>scheduled</code>.
- <code>outcome</code>: <code>success</code> or <code>error</code>.
- <code>error_type</code>: error category such as <code>timeout</code>, <code>network</code>, <code>http_4xx</code>, <code>http_5xx</code>, <code>parse</code>, <code>decrypt</code>, <code>bind</code>, <code>other</code>.

Avoid tags whose values are nearly unique per request:

- Tokens, passwords, secrets, or Environment contents.
- Arbitrary property keys.
- Full URLs with query strings.
- Exception messages.
- Commit SHAs or labels that change on every release.
- Request IDs, trace IDs, or user IDs.

Keep high-cardinality values in controlled logs/traces rather than Prometheus labels.

## 6. Recording Fetch Duration and Errors with Micrometer

The following example illustrates a wrapper measuring one logical fetch. <code>trigger</code> must come from a fixed set of values, never arbitrarily from requests:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.Timer.Sample;

import java.util.function.Supplier;

public final class ConfigFetchMetrics {

    private final MeterRegistry registry;

    public ConfigFetchMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String trigger, Supplier<T> fetch) {
        Sample sample = Timer.start(registry);
        String outcome = "success";
        String errorType = "none";

        try {
            return fetch.get();
        } catch (RuntimeException ex) {
            outcome = "error";
            errorType = classify(ex);
            throw ex;
        } finally {
            sample.stop(Timer.builder("config.client.fetch")
                .tag("trigger", trigger)
                .tag("outcome", outcome)
                .register(registry));

            if ("error".equals(outcome)) {
                Counter.builder("config.client.fetch.errors")
                    .tag("trigger", trigger)
                    .tag("error_type", errorType)
                    .register(registry)
                    .increment();
            }
        }
    }

    private String classify(RuntimeException ex) {
        // Map to a small fixed set of error categories.
        // Never use the exception message as a metric tag.
        Throwable cause = ex;
        while (cause != null) {
            if (cause instanceof java.net.SocketTimeoutException) {
                return "timeout";
            }
            cause = cause.getCause();
        }
        return "other";
    }
}
~~~

This wrapper measures elapsed time from invoking <code>fetch</code> until a result returns or an exception escapes. It has no visibility into internal Config Client retries or parsing if those sit outside the supplier. Place the wrapper around the exact boundary you intend to measure.

To count individual HTTP attempts, instrument at the HTTP client layer or retry callback. If the wrapper wraps the retry template, the Timer counts one logical fetch; if placed inside, it can count each attempt. Name and document metrics accurately according to placement to avoid misinterpretation.

In real applications, error classification should cover bounded categories: network/timeout, HTTP authorization, HTTP server, repository, parse, decrypt, and bind. Specific exception classes can be mapped to categories; avoid tagging with messages or error payloads that might contain sensitive data.

## 7. Measuring Repository Backend Duration Separately

The time Config Server takes to return an Environment can include several stages:

- Receiving and authenticating the request.
- Resolving application/profile/label.
- Reading property sources from the repository.
- Fetching or updating the Git clone if needed.
- Decrypting <code>{cipher}</code> values.
- Building and serializing the response.

<code>http.server.requests</code> measures total server request handling duration, but does not reveal which stage dominates. If Git or Vault is the bottleneck, instrument backend operations separately.

Custom metrics can include:

| Metric | Meaning |
|---|---|
| <code>config.server.repository.lookup</code> | Time spent reading <code>EnvironmentRepository</code> |
| <code>config.server.git.fetch</code> | Time spent in Git fetch/pull when that operation runs |
| <code>config.server.git.clone</code> | Time spent cloning the repository |
| <code>config.server.decrypt</code> | Time spent decrypting properties |
| <code>config.server.environment.errors</code> | Errors constructing the Environment |

Not every request fetches Git from upstream. A request may read an existing local clone. Therefore, Environment request count and Git fetch count do not necessarily match. Instrument at the exact repository operation to measure how often the backend is actually invoked.

If using multiple backends such as Git, Vault, or Consul, include a <code>backend</code> tag with a small value set such as <code>git</code>, <code>vault</code>, <code>consul</code>. Do not tag private repository names or URLs containing credentials.

## 8. Classifying Errors to Pinpoint the Failing Layer

A dashboard showing only <code>status=5xx</code> cannot explain all configuration failures.

| Error Category | Examples | Observation Point |
|---|---|---|
| Network/timeout | DNS failure, connect timeout, read timeout | Client HTTP, load balancer |
| Authentication/authorization | Config Client receives 401/403 | HTTP response, security audit |
| Not found | Wrong application/profile/label | Config Server response and logs |
| Repository | Git fetch, credentials, or clone error | EnvironmentRepository/Git instrumentation |
| Parse | Invalid YAML/Properties | Client processing or server parser |
| Decrypt | Bad ciphertext or missing key | Config Server decrypt processing |
| Bind/validation | Type mismatch or constraint violation | Client startup/refresh logs |
| Refresh lifecycle | Event received, but bean/resource recreation fails | Refresh events and application logs |

Some parse/decrypt errors can happen on the server before the response is sent. Bind errors may only appear after the client receives the response. Collect metrics on both sides to tell them apart.

### Separating HTTP Error Rate from Config Operation Error Rate

For example, Config Server returns HTTP 200, yet the client fails to bind a property. The HTTP server error rate may be 0, while the config operation failure rate is above 0. Conversely, the client may time out before receiving the response even though the server completed the request.

Therefore, track separately:

- HTTP request success/error at Config Server.
- HTTP fetch success/error at Config Client.
- Config parse/decrypt/bind success/error.
- Refresh operation success/error.
- Business health after new configuration takes effect.

## 9. PromQL for Latency, Request Count, and Error Ratio

Suppose a Micrometer Timer named <code>config.client.fetch</code> is exported via Prometheus. The metric name is typically normalized to <code>config_client_fetch_seconds_*</code>.

### p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(config_client_fetch_seconds_bucket[5m])
  )
)
~~~

This chart shows that 95% of logical fetches completed within the p95 value over a 5-minute window. Histograms must be enabled on the Timer and scraped sufficiently.

### Fetch Count in One Hour

~~~promql
sum(increase(config_client_fetch_seconds_count[1h]))
~~~

Timer <code>_count</code> counts recordings by the wrapper. If the wrapper sits outside retries, this is the logical fetch count; if inside retries, it can be the attempt count.

### Fetch Failure Ratio

~~~promql
sum(rate(config_client_fetch_seconds_count{outcome="error"}[5m]))
/
clamp_min(sum(rate(config_client_fetch_seconds_count[5m])), 1)
~~~

This is the ratio of recorded fetches with outcome error. If you need an independent error counter, you can use <code>config_client_fetch_errors_total</code>:

~~~promql
sum(rate(config_client_fetch_errors_total[5m]))
~~~

### Config Server Request Rate

Spring Boot's HTTP server metric is typically exported under a name similar to:

~~~promql
sum by (uri, status) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

Tag/metric names may vary by version and registry. Check actual output at <code>/actuator/prometheus</code> before using queries in dashboards.

### Config Server p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Keep the number of URI groups small using route templates. Do not group by raw URLs or paths containing arbitrary labels.

## 10. Designing Operational Dashboards

An effective dashboard should provide an overview first and then allow drill-down to a failing application or instance.

| Panel | Content | Operational Question |
|---|---|---|
| Config fetch rate | Logical fetches/second and HTTP attempts/second | Is there a sudden spike? |
| Fetch latency | p50, p95, p99 | How long are clients waiting? |
| Fetch error ratio | Error/total by trigger | Is startup or refresh failing? |
| Config Server requests | Request rate by URI/status | Where is server load coming from? |
| Repository latency | Git/Vault/Consul operation duration | Which backend is slow? |
| Refresh events | Event count, success, failure | Is there a refresh storm or Bus issue? |
| Retry attempts | Attempt count per logical fetch | Is there a lingering transient failure? |
| Config age | Age of running revision | Are instances running stale config? |
| JVM and process | CPU, heap, threads, connection pools | Is the server running out of resources? |

Include filters for <code>application</code>, <code>trigger</code>, <code>outcome</code>, <code>backend</code>, and instance from scrape targets. Be careful when allowing label or revision selection in dashboards; use logs/tracing to inspect release details instead of generating thousands of metric series.

## 11. Setting Alerts Based on SLOs and Root Causes

Alerts should be based on impact and sufficiently stable time windows. Examples:

- p95 config fetch exceeds startup budget over multiple consecutive windows.
- Error ratio spikes on <code>trigger=startup</code>.
- Client refresh failures surge after a Bus event broadcast.
- Config Server 5xx errors rise alongside repository latency.
- Retries per logical fetch spike abnormally.
- An instance's config age exceeds policy limits.
- A Config Server replica fails to serve the right revision or repeatedly loses readiness.

Do not alert on a single isolated failed request if the system retries and subsequent attempts succeed. However, authentication, decrypt, or bind errors may warrant immediate alerting because retries cannot fix the underlying cause.

When designing SLOs, distinguish:

- **Availability:** rate of successful config operations.
- **Latency:** time taken for clients to obtain configuration.
- **Freshness:** whether active configuration matches the released revision.
- **Correctness:** whether configuration parses, binds, and behaves properly.

Strong HTTP availability does not prove strong config freshness or correctness.

## 12. Combining Structured Logs with Metrics

Metrics show trends and magnitude. Logs help locate a specific operation.

A useful log event might look like:

~~~json
{
  "event": "config.fetch.completed",
  "application": "orders-service",
  "profile": "prod",
  "trigger": "startup",
  "outcome": "success",
  "duration_ms": 184,
  "attempt": 1,
  "config_revision": "release-2026.11.20",
  "config_server_instance": "config-server-2",
  "correlation_id": "9b1f..."
}
~~~

This is an illustrative example. Log only the metadata needed for investigation:

- Application and profile.
- Trigger and outcome.
- Duration and attempt number.
- Accepted revision/label.
- Config Server instance or backend.
- Correlation ID/trace ID.
- Error category and HTTP status if applicable.

Never log plaintext secrets, tokens, passwords, the entire Environment, raw response bodies, or sensitive ciphertexts. Do not log verbatim exception messages if they may contain URLs with credentials or property values.

An operation can emit <code>config.fetch.started</code>, <code>config.fetch.retrying</code>, and <code>config.fetch.completed</code>. This lets operators observe intervals between attempts and the final cause.

## 13. Distributed Tracing for Configuration Requests

Tracing connects requests from Config Client to Config Server and HTTP dependencies when components are instrumented and propagate trace context.

A trace might look like:

~~~text
orders-service
  └── config.fetch
       └── HTTP GET Config Server
            └── Config Server request
                 └── EnvironmentRepository lookup
                      └── Git operation (if instrumented)
~~~

Spans should carry attributes with appropriate cardinality and sensitivity:

- <code>service.name</code>
- <code>config.trigger</code>
- <code>config.application</code>
- <code>config.profile</code>
- <code>config.outcome</code>
- <code>http.response.status_code</code>
- <code>config.backend</code>

Do not attach tokens, secrets, property values, full responses, or raw query strings to spans. <code>label</code> or commit hash can be useful in logs, but weigh cardinality before adding them as trace attributes or metric tags.

Trace propagation over HTTP can work automatically when Micrometer Tracing/OpenTelemetry instrumentation is configured. Git operations or non-HTTP libraries may require custom spans. Do not assume traces from Config Client automatically span every Git backend operation.

## 14. Observing Refresh and Spring Cloud Bus

A refresh workflow has multiple milestones:

1. Operator or automation sends a refresh request.
2. Client receives the request or Bus event.
3. Client re-fetches the Environment.
4. Property sources are updated.
5. Refresh-capable beans are rebound or recreated.
6. Readiness and business metrics confirm application stability.

Keep dedicated metrics for refresh events and fetches:

| Indicator | Meaning |
|---|---|
| <code>config.client.refresh.events</code> | Number of refresh events received |
| <code>config.client.refresh.failures</code> | Number of failed refresh operations |
| <code>config.client.fetch</code> with <code>trigger=refresh</code> | Fetch duration following refresh |
| <code>config.client.fetch</code> with <code>trigger=bus</code> | Fetch triggered by Bus |
| <code>config.client.refresh.duration</code> | Duration of full refresh workflow if instrumented |

A successfully published Bus event does not mean every client has finished refreshing. Count events at the publisher and outcomes at each client. With fan-out, client fetch count can greatly exceed publisher event count.

Without centralized acknowledgements, dashboards must display outcomes per instance or service. Never declare a rollout complete solely from an HTTP 200 on <code>/actuator/busrefresh</code>.

## 15. Cardinality and Protecting Configuration Data

Each tag combination creates a time series. If a tag holds nearly unique values, Prometheus can create massive series counts, driving up memory, storage cost, and query latency.

Examples to avoid as tags:

~~~text
config.label = 8f9a2d... (commit SHA changing every release)
config.key = customer.12345.api-token
config.url = https://config.internal/app/profile/unique-label
config.exception = full exception message
config.trace_id = ...
~~~

Instead, use bounded tags:

~~~text
application = orders-service
trigger = startup | refresh | bus
outcome = success | error
error_type = timeout | network | http | parse | decrypt | bind | other
backend = git | vault | consul
~~~

Keep high-resolution details in access-controlled logs/traces. Metrics endpoints are also a source of operational intelligence; protect them so outsiders cannot infer service names, topology, or internal activity.

## 16. Investigation Workflow: Slow Config Client Fetch

Suppose p95 fetch rises from 200 ms to 4 seconds and `orders-service` startup begins timing out.

Follow this sequence:

1. **Scope the impact:** all applications or only `orders-service`? All Config Server replicas or a single node?
2. **Check client latency:** did <code>config.client.fetch</code> and <code>http.client.requests</code> increase?
3. **Check request rate:** is there a spike in retries or refresh events?
4. **Check server latency:** did <code>http.server.requests</code> rise at the same time?
5. **Check repository:** is Git fetch/clone or backend lookup slow?
6. **Check status codes:** are there 401/403, 404, 5xx, or timeouts?
7. **Open traces:** is the delay in the network, Config Server, repository, or response processing?
8. **Cross-check logs:** application/profile/label/revision, retry attempts, and Config Server instance.
9. **Check resource load:** CPU, heap, thread pools, connection pools, and network.
10. **Remediate and verify:** fix the offending layer, then confirm latency and error ratio return within SLO.

If client latency is high while server request latency is low, the issue may lie in DNS, TLS handshake, load balancer, network, or client processing. If server latency rises alongside Git fetch latency, the backend repository may be the bottleneck. If HTTP is 200 yet clients report errors, inspect parse/decrypt/bind.

## 17. End-to-End Configuration and Operations Example

A Config Server with Actuator and Prometheus registry:

~~~yaml
management:
  server:
    port: 9001
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: config-server
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

A Config Client can enable similar application tags:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        http.client.requests: true
        config.client.fetch: true
~~~

When deploying to production:

1. Add the Micrometer Prometheus registry to the appropriate applications.
2. Expose metrics endpoints on a private management network.
3. Configure Prometheus to scrape Config Server and clients.
4. Create custom metrics for logical fetches, attempts, and refreshes if HTTP metrics are insufficient.
5. Attach bounded tags for application, trigger, outcome, and error type.
6. Build dashboards for latency, request count, error ratio, and repository latency.
7. Configure alerts aligned with SLOs and startup budgets.
8. Test timeout, HTTP 401/403, slow repository, and YAML parse error scenarios.
9. Verify logs/traces contain no secrets or full Environment dumps.
10. Practice incident triage from dashboard to trace and logs.

## 18. Configuration Measurement Checklist

- [ ] Defined measurement boundaries across client, server, and repository.
- [ ] Distinguished logical fetch, HTTP attempt, refresh event, and property access.
- [ ] Verified <code>http.server.requests</code> on Config Server.
- [ ] Verified HTTP client instrumentation before relying on <code>http.client.requests</code>.
- [ ] Added a Timer for fetch duration and count.
- [ ] Added Counters for errors and refresh failures.
- [ ] Instrumented parse, decrypt, bind, or repository operations separately when needed.
- [ ] Enabled histograms for metrics requiring p95/p99 calculation.
- [ ] Placed the Prometheus scrape endpoint inside a secured network.
- [ ] Dashboard displays request rate, latency, error ratio, retries, and config age.
- [ ] Alerts distinguish startup, refresh, and Bus-triggered fetches.
- [ ] Logs include application/profile/revision/correlation ID without secrets.
- [ ] Traces connect client/server/backend where instrumentation supports it.
- [ ] Avoided raw URLs, property keys, tokens, exception messages, or trace IDs as metric tags.
- [ ] Tested network, timeout, 4xx/5xx, repository, parse, decrypt, and bind failures.
- [ ] Validated metrics and dashboards under retries, refresh storms, and multiple replicas.

To observe Spring Cloud Config effectively, measure across client, server, and repository. HTTP metrics show whether requests reached the server and how long they took; custom fetch metrics show whether logical configuration retrieval succeeded; logs and traces pinpoint whether the root cause sits in the network, backend, or client-side processing. Accurately counting fetches and retries, tracking latency/error ratios, bounding cardinality, and keeping secrets out of telemetry enable operations to detect issues early while protecting configuration data.
