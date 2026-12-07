# Impact of Application Shutdown, Registry Closing, or Destination Outages

Micrometer metrics first exist inside the application process. Instrumentation code updates Counter, Gauge, Timer, or other meters; MeterRegistry holds and translates measurements according to the registry's mechanism; an exporter or endpoint delivers data to the monitoring system. If the application stops, the registry is closed, or the backend loses connectivity, some data may not reach storage.

The key point is that metrics serve operational observability and are typically best-effort. MeterRegistry is not a durable event queue or a transaction ledger. The degree of data loss depends on pull vs. push model, registry type, publishing cadence, implementation retry/buffering capabilities, and how the application shuts down.

## 1. Tracing the path of a measurement

A measurement passes through several components before it can appear on a dashboard:

~~~mermaid
flowchart LR
    A["Application code"] --> B["Meter"]
    B --> C["MeterRegistry"]
    C --> D["Exporter or scrape endpoint"]
    D --> E["Metrics backend"]
    E --> F["Dashboards and alerts"]
    G["App stops / registry closes"] -.-> C
    H["Network or backend outage"] -.-> D
~~~

Each component has a distinct role:

- **Application code** records events or state. If code does not update a meter, the registry has no new data to export.
- **MeterRegistry** holds meters and measured values within the registry's lifecycle.
- **Exporter or endpoint** transfers data using a protocol supported by the backend.
- **Backend** ingests, stores, indexes, and serves data for queries.

A successful **increment()** call only confirms the meter in the process was updated. It does not prove the backend has received the data. Similarly, a scrape endpoint returning data does not mean Prometheus has successfully persisted that sample; scraping and writing data are two separate steps.

## 2. Distinguishing pull registries and push registries

How the application interacts with the backend determines what happens when the destination is disrupted.

| Model | How data is transferred | Example | When destination is disrupted |
|---|---|---|---|
| Pull | Backend actively reads the application's endpoint periodically | Prometheus | Failed scrapes yield no sample at that time; the application may be unaware the scraper is failing |
| Push or step | Registry actively sends data periodically | Some registries for StatsD, Datadog, or other push backends | Publisher may hit connection errors; retries, buffering, and step handling depend on the implementation |
| In-memory | Registry only holds data in memory | SimpleMeterRegistry | Data exists only inside the process and is never exported to a backend |

Prometheus is the classic pull example. The application must expose an endpoint for Prometheus to scrape; in Spring Boot, Actuator can auto-configure the Prometheus endpoint when the required dependency is present. If the endpoint is unreachable, Prometheus gets no sample for that scrape. [Micrometer Prometheus Documentation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)

With a push or step registry, the registry normally runs a periodic publish task. Data is sent according to each backend's schedule and rules. You cannot assume every push registry shares the same retry, buffering, or failed-data resend policy.

## 3. When the application stops

When the process stops, meter values stored in process memory end with that lifecycle. The big difference lies in whether the application has enough time for an orderly shutdown or is terminated abruptly.

### Orderly shutdown

During graceful shutdown, the application has an opportunity to:

1. Stop accepting new work.
2. Wait for in-flight requests and active messages to finish within a timeout.
3. Stop application-owned schedulers or workers.
4. Let the registry complete supported publish operations.
5. Close the registry and exporter resources according to the lifecycle.

If work keeps recording meters after the registry has closed, measurements may not be recorded or exported. Therefore, the registry must outlive the components that use it until they have stopped running.

Graceful shutdown reduces the risk of cutting off in-flight work, yet it does not guarantee every metric reaches the backend. If the backend is disconnected or the publish interval has not arrived yet, final data may still go untransferred.

### Abrupt shutdown

When a process is force-killed, the JVM crashes, a server loses power, or a container exceeds its termination grace period, cleanup code may not run. Data held only in memory that has not yet been scraped or published is lost along with the process.

Do not rely on a shutdown hook to guarantee exporting all metrics. Shutdown hooks do not run in every scenario, such as force kills or power loss. Use the framework lifecycle and treat final metric delivery as best-effort.

## 4. Pull registries when the application stops

With the pull model, the application does not send a final data packet to Prometheus. It simply serves current data via an endpoint. Prometheus periodically accesses this endpoint and stores samples if scraping succeeds.

When the application prepares to stop:

- If Prometheus scrapes successfully before the endpoint stops serving, the last sample can be stored.
- If the endpoint stops before the next scrape, that scrape fails and no new sample is recorded.
- If the application restarts at the corresponding address or target identity, Prometheus scrapes the new process's fresh values.
- There is no generic application-side flush operation to force Prometheus to store a final sample.

In Spring Boot, the Actuator Prometheus endpoint must be exposed and secured appropriately. If running a dedicated HTTP server to serve PrometheusMeterRegistry.scrape(), that HTTP server's lifecycle must also be managed; closing the registry does not necessarily replace stopping an application-created server.

A scrape gap when a target stops does not mean metric values are 0. It means the backend received no new samples. Dashboards and alerts should clearly distinguish **zero** from **no data** or an unavailable target.

## 5. Push and step registries when the application stops

Push registries typically have a periodic publisher. Some data may be sitting in the accumulation state of the current step when the application begins shutting down.

Do not assume calling **close()** always triggers a final publish. The general contract of **MeterRegistry.close()** is to release resources; once closed, the registry accepts no new meters and publishing stops. This contract does not promise that all unsent values will be flushed successfully before closing. [MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)

Some specific registries or exporters may offer dedicated flush, shutdown, or publish operations. Check the documentation for the exact implementation and version in use. Even if a final publish step exists, it still requires time, network connectivity, and an available backend; it cannot guarantee success while the destination is disrupted.

With step registries, how windowed data is computed and published depends on the implementation. If the process stops before the next publish cycle, data in the unsent step may not reach the backend. Test mid-step shutdown scenarios rather than assuming the registry automatically sends the remainder.

## 6. What does closing MeterRegistry mean?

**MeterRegistry.close()** ends the lifecycle of the registry. Per the general API, a closed registry stops accepting new meters and halts publishing. Some implementations also release schedulers, threads, clients, or dedicated resources. [MeterRegistry Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)

Closing a registry only ends collection and export from that registry. It does not delete samples already ingested by the backend; retention of older samples follows the backend's retention policy.

After closing:

- Do not continue using the registry to register new meters.
- Do not expect new recordings to continue being published.
- Do not reuse a closed registry when partially restarting an application; create a new registry tied to the new lifecycle.
- Do not call close from a service that merely uses an injected registry.
- Only the registry owner or lifecycle-managing container should be responsible for closing it.

In Spring Boot, the registry is managed as a bean and closed when the ApplicationContext ends. Business components should only receive the registry via dependency injection. In standalone Java applications, the code that creates the registry must take responsibility for closing it when the program exits.

Example of manual registry management:

~~~java
MeterRegistry registry = createRegistry();

try {
    runApplication(registry);
} finally {
    registry.close();
}
~~~

This example demonstrates lifecycle ownership. If a registry requires a final publish, perform it using the API supported by that specific registry before calling close, and allow sufficient time for that operation. Do not call an assumed **flush()** method on the generic MeterRegistry, as that API does not exist as a universal contract.

## 7. When the metrics destination is disrupted

The backend may temporarily fail to receive data due to network loss, DNS failure, expired TLS or certificates, bad credentials, rate limits, quotas, timeouts, or backend maintenance.

The impact depends on the export model:

### With pull

The application usually just serves the endpoint. If Prometheus or the scraper cannot connect, the scrape fails. The application can continue handling requests and updating meters normally, while the backend has no samples during the disconnection period.

Once the scraper recovers, it retrieves the current state of the registry. Intermediate states that rose and fell between two scrapes cannot be reconstructed from a current Gauge.

### With push

The publisher sends data and may encounter network or backend errors. Retries, backoff, buffering, retry limits, and handling of failed step data depend on the registry or exporter.

There is no general guarantee that Micrometer buffers failed batches indefinitely and replays them once the backend recovers. One registry may retain cumulative state in memory; another may use step-based data or bounded buffers. When a buffer fills up, the publisher may drop data, block tasks, or log errors depending on the implementation.

### Which values may survive and which may not?

| Data type | While backend is disconnected | After reconnecting |
|---|---|---|
| Gauge | Reflects only current state in the process | Can export current value; past intermediate states are not replayed |
| Cumulative counter | In-process value can continue increasing | Registry/backend can observe the new cumulative level if the implementation retains it; not guaranteed for all step registries |
| Timer count and total time | Can continue accumulating in the registry | Recovery depends on the registry, statistical windows, and publish mechanism |
| Histogram or percentile | Distribution state is kept as implemented | No universal guarantee of replaying missed buckets in full |
| Durable logs or business events | Can persist in a separate store | Can be replayed according to that store's policy |

For pull, this table should be read with the understanding that the backend sees values only when scraping. For push, data remaining in the registry or buffer does not equate to durable persistence.

## 8. Impact when the application restarts

In-memory meters normally restart along with a new process. Counters and cumulative measurements such as Timer count/total time can reset. This is normal behavior for metrics tied to a process.

With Prometheus, operations like **rate()** are designed to handle counter resets when the backend observes samples before and after the reset. However, rate() cannot reconstruct samples that were never scraped while the application was stopped or the backend was disconnected.

For example, an instance counted 1,000 requests and then restarted. The new process's counter may restart from 0 and keep climbing. Rate queries can detect the reset from stored samples, while raw counter charts show a drop. This does not indicate business events were reversed.

Gauges have different semantics. After a restart, a Gauge reads the current state of the new process. It may be lower, higher, or equal to the previous value. Do not use a Gauge to compute cumulative growth across restarts.

For deployment and restart analysis, maintain stable identifying dimensions such as service, environment, and an appropriate instance identifier. Distinguish process start time from service identity; never use request IDs or high-cardinality identifiers as tags.

## 9. Designing graceful shutdown in Spring Boot

Spring Boot supports graceful shutdown for embedded web servers. During shutdown, the server stops accepting new requests and gives in-flight requests a chance to finish within a configured timeout. Exact mechanisms and defaults can vary across Spring Boot versions and web servers. [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)

Example configuration for versions supporting explicit graceful mode:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

The timeout should be chosen based on request processing times, background workers, and actual shutdown steps. Do not set a timeout shorter than the time required to finish running work. In container environments, the platform's termination grace period must also be long enough to accommodate draining, application shutdown, and margin.

A practical shutdown sequence:

1. Mark the instance out of rotation or deregister it from service discovery.
2. Stop accepting new requests, messages, or jobs.
3. Wait for running requests and workers to finish within limits.
4. Stop application-owned schedulers and producers.
5. Perform a final publish if the specific registry supports it and the backend is available.
6. Close MeterRegistry along with exporter resources.
7. Close custom HTTP servers or transports if created by the application.
8. Terminate the process.

Do not add a custom JVM shutdown hook to manage the registry if the Spring ApplicationContext already owns its lifecycle. Competing cleanup mechanisms can close the registry prematurely or repeatedly.

## 10. Do not use metrics as durable data storage

Metrics can lose samples due to failed scrapes, failed pushes, full buffers, process restarts, or abrupt shutdowns. This is a property to factor into observability system design.

Do not use a Counter as the sole source of truth for:

- Payment reconciliation.
- Accounting ledgers.
- Order history or transaction status.
- Audit trails requiring completeness for every event.
- Work queues requiring reprocessing after crashes.

If zero loss of business events is required, store events in a database, transactional outbox, message broker, or durable event log. Metrics can be derived from durable sources or emitted alongside them to support dashboards and alerts.

A Counter in Micrometer indicates how many events instrumentation recorded within the registry's lifetime. It does not replace transaction commits, message acknowledgements, or durable storage mechanisms.

## 11. Monitoring the metric export pipeline itself

When the backend loses connectivity, operations teams need to know whether the exporter is sending successfully. Looking only at business dashboards can mistake a data gap for zero traffic.

Monitor the following signals via logs, health checks, or independent telemetry:

- Last successful publish time and elapsed delay since then.
- Number of failed publishes, timeouts, or backend rejections.
- Pending batch count and buffer usage if exposed by the exporter.
- Dropped batches or retries exceeding limits.
- Processing duration of a publish attempt.
- Scrape target status and scrape errors on the backend side.
- Process status, readiness, and restart times.

If the exporter reports its own errors solely through the disconnected backend, those alerts may never arrive either. Therefore, local logs, health endpoints, or agent/sidecar-level monitoring may be necessary independent channels.

Do not attach arbitrary values such as full URLs, exception messages, or request IDs as tags on exporter metrics. Those tags drive up cardinality and make the observability system itself harder to operate.

## 12. Testing shutdown and backend outages

Instrumentation testing should cover both registry lifecycle and data transport paths. An in-memory registry can verify meter state, but integration tests with an exporter/backend are needed when verifying publishing behavior.

| Scenario | What to verify |
|---|---|
| Graceful shutdown | Running requests finish within timeout; workers stop before registry closes |
| Abrupt shutdown | Confirm unpublished in-memory data is lost and dashboards show a gap |
| Closing registry | Registry transitions to closed, stops publishing, and is not reused |
| Push backend timeout | Errors are logged; retries/buffering follow exporter configuration |
| Backend recovery | Verify which data resumes sending and which data was lost |
| Pull scrape failure | Scraper reports an error or missing sample; application is not misread as having zero metrics |
| Process restart | Counter resets are handled properly in rate queries; Gauges reflect the new process state |
| Mid-step shutdown | Verify the specific registry's behavior for data that has not yet reached its publish cycle |

An integration test for a push registry should use a mock HTTP endpoint returning success, timeouts, and server errors in sequence. Verify call counts, wait times, retries, and publisher shutdown. With a pull registry, scrape the endpoint before shutdown, stop the server, and confirm the scraper cannot fetch samples afterward.

Do not rely on long Thread.sleep() calls to verify exact publish schedules. If the implementation supports controllable clocks or schedulers in tests, use them; otherwise set explicit timeouts and assert on observable outcomes rather than assuming exact wall-clock moments.

## 13. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking increment() means the backend persisted it | Overestimates data durability | Separate meter update, publish/scrape, and backend storage |
| Closing the registry before workers finish | Loses final measurements or stops publisher early | Drain work before closing |
| Assuming close() always flushes | Final step data may go unsent | Check API and behavior of the specific registry |
| Assuming Prometheus scrapes after app stops | No endpoint left to scrape | Scrape before shutdown if needed and accept timing limits |
| Assuming every push registry retries infinitely | Drops batches when buffer fills or process stops | Check the implementation's retry/buffer policy |
| Treating a metrics gap as zero | Wrong dashboards and alerts | Distinguish no data, target down, and zero |
| Using a Counter as a transaction ledger | Incomplete after crash/restart | Persist events in a durable system |
| Closing an injected registry from a service | Other components lose publishing capability | Let the owner or Spring manage the lifecycle |
| Not monitoring the exporter | Fails to notice data stopped reaching the backend | Monitor publish errors, scrapes, and last success time |

## 14. Operational checklist

- [ ] Identified whether the registry uses pull, push, or in-memory only.
- [ ] Know the scrape or publish interval and exporter timeout.
- [ ] Clearly defined who owns MeterRegistry and who calls close.
- [ ] Do not close the registry while requests or workers are still recording meters.
- [ ] Do not assume close() performs a final flush.
- [ ] Checked backend-specific flush/publish APIs if a final send is required.
- [ ] Configured graceful shutdown and timeouts suited to the workload.
- [ ] Set container termination grace period long enough for the shutdown sequence.
- [ ] Have separate alerts for target down, scrape failure, or publish failure.
- [ ] Understand how Counter and Timer reset upon process restart.
- [ ] Distinguish zero from no data on dashboards.
- [ ] Persist critical business events in durable storage.
- [ ] Tested backend outages, mid-step shutdowns, and restarts before deployment.

Application shutdowns, registry closures, and backend disruptions can all create gaps in metrics, yet their causes and remedies differ. Identify your pull/push model, manage registry lifecycles properly, drain work before closing, and verify the publishing behavior of your specific registry. For data requiring absolute completeness, use a durable event store; metrics serve as operational observability signals.

## References

- [Micrometer Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)
- [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
