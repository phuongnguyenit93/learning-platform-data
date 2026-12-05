# Integrating Datadog, InfluxDB, or StatsD registries when needed

Spring Boot Actuator integrates Micrometer so applications can record metrics without tying business code to one monitoring vendor's API. The registry translates those measurements into data for a target system. Choosing a registry depends on the actual ingestion path: sending HTTP directly to Datadog, writing to InfluxDB, or emitting line protocol to a StatsD agent.

A backend name alone is not enough to pick dependencies. For example, Datadog can ingest directly from the Datadog registry or via DogStatsD using the StatsD registry. InfluxDB can ingest from the Influx registry or from Telegraf sitting in the middle. Two paths to the same backend have different configuration, failure points, and aggregation semantics.

## 1. Learning outcomes

After this lesson, you can:

- Choose a registry matching the metrics receiver and operational model.
- Configure dependencies, connection settings, and shared identity metadata.
- Distinguish Datadog API from DogStatsD, and direct InfluxDB from Telegraf.
- Verify a measurement end-to-end from application code to the final backend.
- Spot property namespace errors, wrong flavors, wrong agent addresses, and double-counted data.

The property snippets below use Spring Boot 3.5 as a baseline. Use your project's dependency management and consult version-matched docs before applying to another Spring Boot line. Do not mix legacy `management.metrics.export.<system>` keys into configs using `management.<system>.metrics.export`.

## 2. Choose the path before choosing dependencies

Three basic routes:

```text
Application -- Datadog registry / HTTP --> Datadog API

Application -- Influx registry / HTTP --> InfluxDB

Application -- StatsD registry --------> StatsD-receiving agent
                                              |
                                              v
                                       Storage backend
```

Micrometer documents two routes to Datadog: HTTP API and DogStatsD. For InfluxDB, the corresponding routes are direct export or Telegraf via StatsD. These are transport choices, not a requirement to enable both. [Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog), [Micrometer Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx).

| Deployment requirement | Registry to evaluate | Prerequisites |
|---|---|---|
| Application allowed to call Datadog API | `micrometer-registry-datadog` | API key, site, and proper HTTPS path. |
| Platform already runs Datadog Agent with DogStatsD | `micrometer-registry-statsd` | Agent listening on right address with Datadog flavor. |
| Writing directly to a compatible InfluxDB | `micrometer-registry-influx` | API, database or bucket, write permissions. |
| Platform uses Telegraf for StatsD ingestion | `micrometer-registry-statsd` | Telegraf StatsD input and backend output. |
| Dedicated StatsD daemon exists | `micrometer-registry-statsd` | Line protocol contract, transport, and final store. |

StatsD here is a protocol and agent-collection hop, not a time-series database with dashboards by itself. Packets reaching the daemon do not prove data was stored in the downstream backend.

## 3. Shared Spring Boot application setup

### 3.1. Base dependency

Maven example assuming a compatible Spring Boot parent or BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Next add the registry for your chosen route instead of adding all three at once just to experiment. For a single path, starting with one backend registry keeps data provenance clear.

Spring Boot auto-configures supported registries when the corresponding dependency is on the runtime classpath. An `enabled` property controls each exporter. Exposing HTTP endpoints is separate from enabling push registries. [Spring Boot Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

### 3.2. Shared identity and management endpoints

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Export routes in this lesson do not require exposing `/actuator/prometheus`. You do not need to expose `env`, `configprops`, or sensitive management endpoints for registries to ship metrics externally.

`service` and `environment` tags partition observation sets. Instance identity must also be designed across replicas: either via a properly scoped common tag or metadata enrichment by the agent/backend. Verify final output instead of assuming backends infer source identity automatically.

Keep tags bounded. Never put request IDs, user IDs, tokens, emails, or raw URLs containing private data into tags. Even a working registry causes high cost and data leaks with a bad tag schema.

### 3.3. One business measurement setup shared across all options

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Number of accepted orders")
                .tag("channel", "web")
                .register(registry);

        this.processing = Timer.builder("orders.processing")
                .description("Duration of completed order processing")
                .tag("operation", "submit")
                .register(registry);
    }

    public void measure(Runnable operation) {
        processing.record(operation);
    }

    public void accepted() {
        accepted.increment();
    }
}
```

Code calls `accepted()` at the business point where an order is genuinely accepted. `measure(...)` times the synchronous `Runnable` passed in; it does not automatically track asynchronous work after the `Runnable` returns.

When switching registries, you do not rewrite this class into multiple send calls. The registry or composite registry forwards the same measurement to configured routes. Avoid recording both via the injected registry and via the static API for one event merely to increase visibility.

## 4. Option A: sending directly to Datadog

### 4.1. Dependency and configuration

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-datadog</artifactId>
</dependency>
```

Example addition to application config:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: true
        api-key: ${DATADOG_API_KEY}
        uri: ${DATADOG_API_URI:https://api.datadoghq.com}
        step: 30s
```

`api-key` authorizes ingestion; `uri` must match the chosen site or proxy; `step` is the reporting cadence. Spring Boot also supports `application-key` for sending extra metadata. You do not need an application key in every app if you are only exporting measurements. [Spring Boot: Datadog](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.datadog).

Environment variables in the example illustrate external config references. Real secrets should come from your environment's secret store. Never commit keys to source control or log resolved configurations verbatim.

### 4.2. Operational flow

```text
Meters in JVM
     |
     v
DatadogMeterRegistry
     |
     | scheduled HTTP publish
     v
Datadog API for the right site
     |
     v
Data becomes searchable and queryable
```

This path places API connectivity and credentials inside the application. It fits when operations accept that model and manage keys, egress, and ingest quotas.

When data does not appear, check in order:

1. Was the registry actually created and enabled?
2. Is the key provisioned for the right environment, account, and scope?
3. Does `uri` match the account's site?
4. Can the app resolve DNS and open HTTPS through proxies or firewalls?
5. Are publish cycles hitting payload rejections, rate limits, or auth errors?
6. Is the Datadog UI querying the right service, environment, host, and time range?

Do not treat successful application startup as proof the exporter shipped metrics. Nor is the absence of a Prometheus HTTP endpoint an error on a direct Datadog route.

### 4.3. When DogStatsD is required

If the platform requires all metrics to pass through Datadog Agent, use the StatsD registry with the Datadog flavor below. That is a different route from the Datadog HTTP registry.

Do not enable both routes emitting the same metric into one account merely because both mention Datadog. If running both in parallel for evaluation, keep sources distinguishable and prevent dashboards from summing duplicate copies of one measurement.

## 5. Option B: sending directly to InfluxDB

### 5.1. Dependency

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-influx</artifactId>
</dependency>
```

Micrometer Influx supports InfluxDB 1.x and v2 APIs. The registry aggregates and publishes by interval, so do not assume every exported field behaves like a Prometheus cumulative counter. [Micrometer Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx).

### 5.2. Illustrative configuration for API v2

```yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v2
        uri: ${INFLUX_URI}
        org: ${INFLUX_ORG}
        bucket: ${INFLUX_BUCKET}
        token: ${INFLUX_TOKEN}
        step: 30s
```

`org`, `bucket`, and `token` specify the v2 write target. `uri` is the server base address used by the registry, not a browser UI URL copied from the address bar. `api-version` is set explicitly so the contract is easy to audit. InfluxDB v2 properties are listed in Spring Boot 3.5 configuration reference. [Spring Boot: Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Prepare the bucket and write permissions beforehand. Tokens should carry only permissions needed for the app's dataset, and endpoints must satisfy deployment TLS policies.

### 5.3. Distinguishing from API v1

The `db`, username/password, and retention policy concepts of the v1 route cannot be mechanically substituted for v2's org/bucket/token. A valid token for one API also does not prove the URL points to the right API.

Specifically, the InfluxDB product name or deployment package alone is not enough to infer protocol compatibility. When using a version, managed service, or proxy differing from the APIs supported by the registry, verify the write contract before deploying. Do not assume the v2 snippet fits every InfluxDB-branded offering.

### 5.4. Verification flow

```text
Application
    |
    | HTTP batches per step
    v
InfluxDB API
    |
    v
Right org and bucket
    |
    v
Query by time and tags
```

When data fails to appear:

- Confirm the server accepts the matching API version and is reachable from the app.
- Verify `org`, `bucket`, and `token` belong to the intended scope.
- Inspect write-permission errors, server rejections, or timeouts.
- Wait through at least one publish cycle and query the matching time range.
- Look up meters by the schema exported by the registry rather than reusing PromQL queries verbatim.

InfluxDB bucket retention is a backend storage policy. It is neither the registry's `step` nor the JVM's distribution expiry.

## 6. Option C: sending to a StatsD agent

### 6.1. Dependency and configuration

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
```

Example for an agent accepting DogStatsD over UDP:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        host: ${STATSD_HOST:127.0.0.1}
        port: ${STATSD_PORT:8125}
        protocol: udp
        flavor: datadog
```

Spring Boot provides properties for StatsD `host`, `port`, `protocol`, and `flavor`. Match the agent's actual listener; identical ports do not guarantee identical line protocols. [Spring Boot: StatsD](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.statsd).

Using `127.0.0.1` only works when the agent is reachable in the same network namespace. Agents in separate containers, separate hosts, or non-shared loopback topologies need a dedicated address. Never switch to a generic service name without understanding UDP traffic routing and load balancing effects.

### 6.2. Picking flavor for the receiver

| Receiver | Flavor to match |
|---|---|
| Datadog Agent DogStatsD | `datadog`. |
| Telegraf with matching config | `telegraf`, or another format explicitly enabled on the input. |
| Classic StatsD daemon | `etsy`. |

Flavors differ in line syntax and how dimensions are encoded. Never swap the backend downstream while keeping old tag assumptions. Micrometer documents Etsy, DogStatsD, and Telegraf as separate line protocol variants. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

When targeting Telegraf, app config can keep matching host/port/protocol and change:

```yaml
management:
  statsd:
    metrics:
      export:
        flavor: telegraf
```

Telegraf still needs both its input and desired output configured. Receiving StatsD lines does not automatically configure InfluxDB buckets or tokens on the output side.

### 6.3. Send cadence differs from HTTP batch registries

Do not apply "every metric waits for `step` before sending" thinking to StatsD. By default, event updates can be emitted to the agent promptly, while gauges follow their own polling mechanism. Agents also maintain their own flush or aggregation intervals.

Consequently, multiple stages exist simultaneously:

```text
Time counter/timer recorded in app
       |
       v
Time StatsD line enters send pipeline
       |
       v
Agent aggregation or flush schedule
       |
       v
Backend storage and display schedule
```

Shrinking one interval in the app does not automatically speed up every remaining hop. Check meter semantics and agent settings before tuning frequencies.

### 6.4. UDP and proof of delivery

UDP provides no per-metric end-to-end acknowledgment. Having zero exceptions inside the application does not prove the agent received, parsed, and forwarded every line.

Inspect the agent: listeners, lines received, parse errors, drops or queue metrics if available, and output status. Initializing `StatsdMeterRegistry` also does not block synchronously waiting for backend readiness; early data can be dropped. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

Never treat StatsD as a durable transport for individual business transactions. When exact reconciliation data is needed, use durable stores and reliable messaging rather than deriving totals from metrics.

## 7. Choosing parameters from observability questions

### Reporting frequency

`step` on HTTP registries controls export cadence and aggregation windows. Short intervals surface changes faster while raising call rate, payload volume, and cost. Long intervals cut send traffic while delaying visibility or smoothing brief spikes.

Never set `step` equal to a business timeout expecting them to govern each other. A 5-second request still measures as 5 seconds whether the registry exports every 30 seconds or not.

### Latency distributions

Counts and averages do not reveal the tail. If percentiles or SLOs are required, check which distribution types the registry and backend support, which tags survive, and whether values aggregate across instances.

Do not assume `.publishPercentileHistogram()` produces Prometheus-style `_bucket` series on every backend. Another registry may use its own distribution format or encoding. Build dashboards against actually exported data.

Client-side percentiles also do not become summable across instances merely because they travel over HTTP or StatsD. Computing service-wide p95 requires aggregable distribution data with compatible units and scopes.

### Cardinality and cost

A counter with 10 channel values and 3 result values already spawns many combinations. Timers carrying distributions require more state or series. Multiplied across instances, environments, and backends, cost grows rapidly.

Start with tags answering concrete operational questions. Never attach campaign, customer, or free-form exception strings just for ad-hoc filtering later. Design meters before scaling replicas or adding registries.

## 8. Separating configuration per environment

An application should not try to push to production backends from every local dev run. Gate exporters using environment-specific configuration:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: ${DATADOG_EXPORT_ENABLED:false}
```

Place keys, URIs, and required credentials in profiles or config sources active only when that route is enabled. Avoid declaring mandatory secret placeholders globally assuming `enabled: false` always bypasses config resolution errors.

The same principle applies to Influx and StatsD. In environments lacking an agent, disable the exporter rather than repeatedly sending to a non-existent address as normal behavior.

When multiple registry dependencies sit on the classpath, audit every enabled exporter. A transitive dependency brought in by a shared library can alter topology unexpectedly. Never infer from "no errors in logs" that only one export path is active.

## 9. Verifying from a controlled event

Verification should trace one measurement end-to-end:

1. Choose a dev or staging environment with clearly identifiable `service` and `instance` tags.
2. Confirm the intended registry is created, enabled, and backing the `MeterRegistry` used by code.
3. Trigger a known number of events with bounded tags, e.g., calling order acceptance a controlled number of times.
4. Inspect the meter inside the app over an authorized management channel if needed.
5. For HTTP exporters, verify publish success and confirm error handling without leaking secrets.
6. For StatsD, confirm the agent receives expected formatting and check agent output logs/metrics.
7. Locate the metric in the backend by name, tags, unit, and actual timeframe.
8. Check again under zero new traffic to see how no-data, zero, and retained values behave.

Do not demand dashboard numbers match your test count verbatim in a random snapshot. The backend may display rates, interval sums, interpolated values, or multi-instance aggregates. Identify which quantity the chart renders first.

Seeing a meter in `/actuator/metrics` only verifies part of the path. It does not prove Datadog API accepted it, InfluxDB wrote to the right bucket, or the StatsD agent forwarded it cleanly.

## 10. Common troubleshooting table

| Symptom | First things to check |
|---|---|
| Expected registry missing | Runtime dependency, auto-configuration, `enabled` flag, custom beans. |
| Config looks right yet has no effect | Does property namespace match your Spring Boot version? |
| Datadog rejects sends | Key, site URI, permissions, quotas, and API responses. |
| InfluxDB returns auth or write errors | API version, org/bucket/token, or matching v1 contract. |
| StatsD throws no exception yet backend stays empty | Network namespace, host/port, UDP listener, flavor, agent parsing and output. |
| Tags missing after passing through agent | Flavor support and agent/backend mapping or drop rules. |
| Latency off by a factor of 1,000 | Registry branch time unit and dashboard unit conversion. |
| Count nearly double expected | Two routes publishing to one destination, or event recorded twice. |
| Data only visible locally | Code writing to a manually created in-memory registry or wrong environment config. |
| Metrics missing for first few minutes | Export schedule, lazy meter creation, agent startup lag, query filters. |
| Missing data after brief shutdown | Unflushed in-memory events, step interval hadn't fired, or pipeline incomplete. |

If an observability backend fails, do not automatically fail business readiness probes. Keep health policies aligned with serving ability while monitoring exporter errors via dedicated channels so outages don't cascade.

## 11. Practical selection scenario

Suppose `orders-api` runs multiple replicas in Kubernetes. Platform engineering runs Datadog Agent on cluster nodes, allows only the agent to send telemetry outbound, and avoids distributing API keys to every application.

Under those constraints, the StatsD route with the Datadog flavor is a strong candidate: apps emit to the platform-provided listener while the agent holds credentials and forwards externally. Deployment still requires verifying agent address, network path, source identity tags, and drop observability.

In another environment lacking agents yet allowing apps to call APIs with managed secret rotation, the Datadog HTTP route may fit better. Same backend, different choice driven by infrastructure constraints.

With self-managed InfluxDB, operators may choose direct writes to minimize moving parts. If Telegraf already standardizes metrics ingestion, sending StatsD to Telegraf fits existing operations. Weigh agent maintenance and error-handling ownership, not just lines of application YAML.

## 12. Check your understanding

**If you already run Datadog Agent, must you add `micrometer-registry-datadog`?**

No. If taking the DogStatsD route, the application uses the StatsD registry with the matching flavor. The direct Datadog registry is a separate API route.

**If you have an InfluxDB v2 token, can you reuse the v1 `db` and password configuration?**

No. Align API version, URI, write target, and auth method. Org/bucket/token concepts are not aliases for v1 properties.

**If StatsD UDP sends without throwing errors, are metrics guaranteed to be on the dashboard?**

No. Verify the agent received and parsed lines, its output succeeded, the backend persisted data, and queries match the right scope.

**Do you need to expose all Actuator endpoints to enable the registries in this lesson?**

No. Push routes do not depend on exposing management endpoints publicly. Expose only needed endpoints with proper access controls.

**Does switching registries keep all metric names, units, and dashboard formulas unchanged?**

Not guaranteed. Registries and backends can alter name normalization, distributions, and time semantics. Check real exported output before migrating dashboards.

**Why record measurements once through an injected registry?**

To keep a clean instrumentation contract. Registry infrastructure handles fan-out to targets; business code should not duplicate recording calls per backend.

When choosing Datadog, InfluxDB, or StatsD, explicitly document receiver, protocol, credentials, instance identity, and delivery proof. A well-configured registry establishes an explainable, diagnosable observability path from the application to the final store.
