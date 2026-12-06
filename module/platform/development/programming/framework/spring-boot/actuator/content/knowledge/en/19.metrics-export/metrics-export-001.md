# Pull-based scraping vs. push-based metrics publishing

Spring Boot Actuator helps an application expose operational visibility, while Micrometer records and forwards metrics to monitoring systems. However, data does not appear on dashboards automatically just because a `MeterRegistry` exists: you must determine who initiates collection, where data travels, and whether the export mechanism is actually running.

The two common models are **pull**, where the collector periodically fetches data from the application, and **push**, where the application or an intermediary proactively sends data out. This difference impacts networking configuration, authentication, instance lifecycles, failure visibility, and operational cost.

## 1. Separating measurement from data transport

Before picking pull or push, separate the stages:

```text
Event in the application
        |
        v
Instrumentation records into meter
        |
        v
Registry maintains / aggregates measurement state
        |
        v
Data export mechanism
        |
        v
Collection system and storage backend
        |
        v
Queries, dashboards, alerts
```

Counters still increment when events occur; timers still measure across task start and end boundaries. Pull or push primarily describes how measurement state transfers to the next hop, not how request durations are defined.

For instance, an 80 ms request is recorded by a timer as soon as it completes, whether the scraper runs every 15 seconds or the app publishes every 30 seconds. Those export intervals do not turn the request into a 15- or 30-second measurement.

`/actuator/metrics` is a useful endpoint for discovering and inspecting meters inside the application. It is not a universal export protocol for every backend and does not replace configuring the proper registry and transport path.

## 2. Pull model: the collector asks proactively

In a pull model, the application exposes a metrics read endpoint. The collector periodically calls that endpoint and stores received samples.

Common example:

```text
Spring Boot application
  Micrometer Prometheus registry
  /actuator/prometheus
             ^
             |
       periodic HTTP scrape
             |
         Prometheus
             |
             v
     storage / queries / alerts
```

Prometheus knows the target list from configuration or service discovery. It decides when to scrape, timeouts, and which target labels to attach. The application does not run an HTTP loop pushing data to Prometheus in this model.

### Key characteristics

- Collection connections are initiated from Prometheus or a collector toward the application.
- The application must expose an endpoint reachable by the collector per network policy.
- The collector directly observes call success, timeouts, auth failures, or malformed responses.
- Target identity and service discovery are core parts of the design.
- Each scrape reads a snapshot; it does not emit a separate log record for every individual request that happened.

Pull does not mean the endpoint must be public on the Internet. In production, the endpoint may be reachable only on an internal network, via a nearby collector, or across a controlled network path.

## 3. Push model: the exporter sends proactively

In a push model, the application or an agent/collector actively sends data to a receiver. The registry typically follows a publish schedule, or a separate pipeline batches and delivers data.

Illustrative flow:

```text
Spring Boot application
  Micrometer registry with push mechanism
             |
             | periodic send
             v
       Collector / metrics ingestion API
             |
             v
      Storage and query backend
```

Another example:

```text
Application -> local agent -> central collector -> backend
```

The application does not necessarily have to expose a metrics endpoint for the backend to call directly. However, outbound connectivity, destination address, credentials, and data contracts must be configured properly.

### Key characteristics

- The exporter initiates transmission.
- Publish schedules normally live in the registry, agent, or collector.
- Data may be sent in batches or over aggregation intervals.
- Delivery errors may need monitoring via logs, exporter/collector internal metrics, and backend ingestion status.
- Retry, queueing, drop, and shutdown behaviors depend on the implementation; never assume a durable persistent buffer always exists.

Push does not automatically guarantee real-time delivery, zero data loss, or per-event durable acknowledgment. Those properties must be verified at each hop of the pipeline.

## 4. Operational comparison table

| Aspect | Pull | Push |
|---|---|---|
| Who initiates transfer on the hop in question? | Collector calls the application's read endpoint. | Exporter sends to the receiver. |
| Typical network flow | Collector must reach the application. | Application or agent must reach the receiver. |
| Collection or export cadence | Collector's scrape interval. | Exporter's publish interval or schedule. |
| Detecting unresponsive targets | Scraper directly records scrape failures. | Requires heartbeats, data freshness checks, or exporter/receiver monitoring. |
| Instance discovery | Collector must discover targets. | Exporter must know the receiver and attach proper identity. |
| Typical authentication | Collector presents credentials when reading endpoint. | Exporter presents credentials when writing to receiver. |
| Short-lived applications | May exit before the next scrape. | May send before exiting if pipeline properly supports flushing. |
| Failing component | Endpoint or scrape path may fail to respond. | Exporter, receiver, or send path may fail. |
| Durability guarantees | No automatic durability for unscraped state. | No automatic durability for unsent or unacknowledged state. |

These are guiding trade-offs, not a strict rule forcing one model across all systems. A single architecture can use both across different hops.

## 5. Pull example with Spring Boot Actuator and Prometheus

### 5.1. Dependencies

An application using Spring Boot dependency management can add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Use compatible versions managed by Spring Boot instead of mixing arbitrary Micrometer versions. Having Actuator alone does not mean a Prometheus registry is present.

### 5.2. Expose the required endpoint

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

This configuration illustrates adding the Prometheus endpoint to exposure. Actual reachability still depends on ports, base paths, network policies, Spring Security, and environment proxies.

If a custom management port or base path is configured, Prometheus target config must match it. Exposing an endpoint does not automatically grant read access to every caller.

### 5.3. Prometheus-side configuration

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-a.internal:8080
          - orders-b.internal:8080
```

In this example:

- Prometheus initiates two scrape paths to two instances.
- The application does not need to know Prometheus's address to serve the endpoint.
- Each target keeps a distinct identity, supporting counter reset handling and per-replica diagnostics.

Static config is illustrative only. In environments where instances churn frequently, use an appropriate discovery mechanism. Avoid pointing a single target at a load balancer randomly distributing across multiple processes for service counters, because each scrape would read a different process's state under one target identity.

### 5.4. Verifying the data path

Check stage by stage:

1. The application has the proper registry and the endpoint returns accepted metrics format.
2. From Prometheus's vantage point, DNS, port, TLS, and permissions all succeed.
3. Targets appear in discovery or scrape config.
4. Scrapes succeed with expected sample counts and scrape durations.
5. Series carry expected names, labels, and units in the backend.
6. Queries or dashboards target the right service scope.

Opening the endpoint successfully from a developer workstation does not prove Prometheus can reach it from its own network.

## 6. Push example via Micrometer OTLP registry

One push option is using the Micrometer OTLP registry to send metrics to an OTLP-capable receiver. In a Spring Boot application with proper dependency management, the registry dependency can be:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

Actuator still provides application metrics integration. The OTLP registry governs how metrics are exported, independent of exposing `/actuator/prometheus`.

Example properties for Spring Boot lines supporting this config namespace:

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
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector.internal:4318/v1/metrics
        step: 30s
```

The example assumes the receiver accepts OTLP metrics over HTTP at the stated URL. Receiver port and address must match real deployment config; a gRPC-only endpoint does not become an HTTP endpoint just by renaming the host.

This is an illustrative snippet omitting TLS, authentication, payload limits, and full collector config. Before applying, verify property names for your exact Spring Boot and Micrometer versions; do not copy namespaces from another version line unverified.

Points to keep separate:

- You can push metrics without exposing Prometheus if the push registry is active.
- Exposing `health` does not confirm the collector received data.
- `step: 30s` tunes export/aggregation cadence per registry mechanics, not making every measured request take 30 seconds.
- Metrics registries do not configure trace or log export; those have separate pipelines and configs.
- A collector receiving requests does not prove the final backend stored them; monitor downstream hops too.

An application can run multiple registries, yet only enable export paths with a clear purpose. Leaving two pipelines running indefinitely after a migration inflates cost or risks double-counting where data converges.

## 7. Pull or push is a property of each individual hop

A common mistake is labeling an entire architecture with one word when the data path has multiple hops.

Example:

```text
Spring Boot <-- scrape -- Collector -- OTLP push --> Backend
```

- The hop from application to collector operates as pull: the collector actively reads the endpoint.
- The hop from collector to backend operates as push: the collector sends data onward.

Another example:

```text
Spring Boot <-- scrape -- Prometheus -- remote write --> Remote backend
```

Prometheus remote write pushes already-scraped data to a downstream system. It does not turn reading `/actuator/prometheus` from the application into push.

Similarly, an agent co-located on the same machine as the app can pull locally and then push externally. That satisfies environments allowing only outbound traffic from the deployment zone while application code still uses a pull-oriented registry endpoint.

When reviewing networking and security, draw every arrow explicitly: who initiates the connection and who holds credentials. A single label across the whole system rarely suffices for accurate configuration.

## 8. Do not confuse transport direction with metric semantics

Pull and push do not automatically dictate whether counters are cumulative or delta.

- **Cumulative:** values represent accumulated totals since a starting point.
- **Delta:** values represent changes within a reporting interval.
- **Step aggregation:** the registry organizes data into aggregation intervals; components may have distinct representations.

Prometheus typically operates on periodically scraped cumulative counters. Some push registries emit step-based or delta-temporality data. Yet push pipelines carrying cumulative data exist too.

Therefore, never blindly apply `rate()` to every number arriving over push. Inspect the data-type and backend contract. A pre-computed rate does not need `rate()` applied again; a delta representing one interval does not mean the same thing as a cumulative counter.

Histograms, percentiles, and max also vary across registries. Picking push does not make client-side percentiles summable across instances, and picking pull does not automatically guarantee histograms have SLO-aligned buckets.

## 9. Connection loss: what can survive and what can be lost?

### 9.1. When a pull fails

If the process stays alive retaining cumulative counters, the next successful scrape sees the new total covering events from the gap. However, the backend cannot recover fine-grained timestamps missed during the outage.

Example:

```text
Scrape A: counter = 100
Scrape B: failed
Scrape C: counter = 150
```

The backend detects a total increase of 50 between surviving samples, yet cannot tell how those 50 events clustered across seconds inside the gap from this counter alone.

A gauge that rose and fell completely during a missed scrape leaves no trace. A time-windowed max can also expire before the next successful collection.

If the application restarts before data is scraped, in-memory state from the old process can be lost.

### 9.2. When a push fails

Outcome depends on the registry and pipeline:

- Bounded retries may occur.
- Data may sit in a temporary queue or buffer.
- An aggregation interval may be dropped.
- Subsequent cumulative exports may still preserve part of the total event count.
- When queues fill, exporters may drop data or apply backpressure/throttling.

Never assume the app blocks business requests until metrics are persisted, nor assume every registry maintains a disk-backed queue. Verify these properties from the implementation and config.

A collector with a persistent queue only protects data that reached the collector under its configured limits. It cannot rescue state that never left a crashed application.

### 9.3. Metrics do not replace a business ledger

Whether using pull or push, never use an observability counter to reconcile financial transactions or prove every individual event was processed. Measurements can reset, vanish before collection, undergo window extrapolation, or suffer pipeline errors.

Business records belong in storage and messaging mechanisms built with appropriate durability guarantees. Metrics serve operational trends, health ratios, and distributions.

## 10. Application lifecycle and short-lived jobs

### 10.1. Long-running services

Long-lived HTTP services with stable discovery naturally fit scraping. Collectors observe each instance, centralize collection schedules, and detect unresponsive targets directly.

Push also works for long-running services when infrastructure, backends, or network policies favor it. Do not choose based on which looks newer; evaluate network topology, operations, and metric contracts.

### 10.2. Jobs finishing before a scrape

A batch job running for two seconds can complete entirely between 15-second scrapes. With no live target left to scrape afterward, Prometheus may collect zero metrics for that run.

Options to consider include:

- An export mechanism matched to job lifecycle with shutdown flush handling.
- A collector or receiver outliving the job.
- Job status telemetry emitted by a longer-lived orchestrator component.
- Pushgateway in batch scenarios matching its model.

Never assume calling push right before `exit` always suffices. Calls may be async, unflushed, or fail. Verify registry closing behavior, shutdown deadlines, and send permissions inside the job runtime environment.

### 10.3. Pushgateway is not a default replacement for scraping

With Pushgateway, jobs push metrics to the gateway, and Prometheus scrapes the gateway:

```text
Batch job -- push --> Pushgateway <-- scrape -- Prometheus
```

That uses both mechanisms across two hops. The gateway persists metric groups on its own lifecycle and does not automatically know a job disappeared the way discovery knows a target vanished. You need policies for grouping keys, updates, and cleaning stale data.

Never push per-request or per-ephemeral-pod metrics into a gateway under ever-new keys that are never cleaned up. That leaves stale data lingering indefinitely, inflates cardinality, and produces confusing alerts. Using a gateway demands an explicit lifecycle design.

## 11. Observing the metrics export pipeline itself

A blank dashboard can mean zero application traffic or a broken export path. You must be able to separate those two states.

### For pull

Watch signals such as:

- Whether targets appear in discovery.
- Whether scrapes succeed.
- Whether scrape duration or sample count shifts unexpectedly.
- What HTTP status and body the endpoint returns on errors.
- Whether final labels still match dashboard filters.

Prometheus's `up` speaks to scrape health, not application readiness or downstream business health.

### For push

Watch telemetry exposed by exporters and collectors:

- Timestamp or freshness of the last successful delivery.
- Send errors, auth failures, or rejected payloads.
- Retries, queue depth, drops, and buffer utilization if exposed.
- Whether receivers accepted data yet the downstream exporter failed to forward it.
- Whether the final backend stores series with expected labels.

No errors in application logs does not prove data reached the final backend. Conversely, a brief send failure need not erase an entire cumulative counter if the pipeline retains state properly.

A metrics backend outage also should not automatically fail application readiness and pull healthy instances out of traffic. Health policies should reflect serving ability and prevent observability outages from cascading into broader service outages.

## 12. Networking, authentication, and sensitive data

### Pull

The collector needs permission to reach endpoints. Clarify:

- Which management ports and paths are open.
- Which network sources are allowed to read.
- Authentication and TLS setup if applicable.
- Whether discovery accidentally targets unintended endpoints.

### Push

The exporter needs permission to send to receivers. Clarify:

- Receiver address and egress rules.
- Write permissions to the right tenant or project.
- How credentials are provisioned, stored, and rotated.
- Rate limits, payload limits, and rejection handling.

In both models, keep secrets, tokens, emails, user data, and URLs with private data out of labels. Metrics are widely viewable and often retained for long spans. Controlling data at the source matters as much as securing transport.

Never hard-code credentials in source code or shared example configs. Use deployment secret stores and least-privilege read or write credentials.

## 13. Choosing a mechanism by deployment constraints

| Condition | Consideration |
|---|---|
| Prometheus and discovery exist for long-lived services | Direct pull or pull via collector is usually natural. |
| Apps cannot accept inbound connections from central zones | Local agent/collector or push registry where suitable. |
| Backend requires a specific ingestion API | Registry or collector supporting that API. |
| Very short-lived batch jobs | Export and state lifecycle built for jobs; don't rely solely on periodic scraping. |
| Centralized credential management needed | Collectors can decouple backend credentials from individual apps, depending on architecture. |
| Need direct per-target unresponsiveness detection | Pull gives direct scrape signals; push needs freshness checks. |
| Multi-backend pipeline | Evaluate collector routing vs. multiple registries, watching cost and duplication. |

Beyond the table, clarify operations: which team owns collectors, who handles full queues, who maintains discovery, and who investigates missing data. An architecture is only as sound as its diagnostic path.

## 14. Migrating from one mechanism to another

When changing export paths, do not merely swap dependencies or URLs. Verify these contracts:

1. **Metric names:** registries may normalize names and suffixes differently.
2. **Units:** timers or gauges must be interpreted accurately by dashboards.
3. **Labels:** service, instance, environment, and cluster remain intact.
4. **Time semantics:** did cumulative, delta, step, or distribution windows change?
5. **Histograms:** are buckets, quantiles, and aggregability compatible with new queries?
6. **Lifecycle:** how are shutdowns, restarts, and vanished targets handled?
7. **Pipeline monitoring:** can you still distinguish zero traffic from missing data?

You can run both in parallel during a bounded transition window to compare. If both paths land in the same backend, prevent double-counting or separate sources clearly. Once the new path is verified, retire the old path per operational plan.

Never compare two dashboards using different windows or aggregations and blame the exporter. Compare identical measurement sets, scopes, units, and timeframes.

## 15. Check your understanding

**If `/actuator/prometheus` exists and opens in a browser, have metrics reached Prometheus?**

Not necessarily. You still need target configuration, network reachability, access permissions, and a successful scrape from Prometheus's location.

**If Prometheus is not exposed, can an application still export metrics externally?**

Yes. Push registries can send metrics to receivers without needing a Prometheus endpoint. Export paths and diagnostic endpoints are separate configurations.

**Prometheus scrapes an application and remote-writes to another backend. Is the application using pull or push?**

The application-to-Prometheus hop is pull. The Prometheus-to-backend hop is push. Always specify which hop you mean.

**Does push guarantee zero lost metric batches on network failures?**

Not automatically. Check retries, queues, persistence, temporality, and shutdown flushing of the specific pipeline.

**Why do short-lived jobs need dedicated design?**

They can exit before a scrape or before an async push completes. They need appropriate receivers, data lifecycles, and flush-on-exit handling.

**Does switching from pull to push make client-side p95s summable across instances?**

No. Aggregability depends on the distribution data structure, not on which side initiates the network connection.

When designing metrics export for Spring Boot Actuator, define every transport hop, data identity, and failure signal for that hop. Both pull and push power solid observability when measurement contracts, lifecycles, and operational ownership are explicit.
