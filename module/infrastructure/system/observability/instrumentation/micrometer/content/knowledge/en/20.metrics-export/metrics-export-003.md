# StatsD Registry and the Semantics of Sending to a Metrics Aggregator

StatsD is a lightweight metrics protocol commonly used to send measurements from an application to an agent or aggregator process. Micrometer provides StatsdMeterRegistry to convert Counter, Gauge, Timer, and other meters into lines formatted according to a StatsD dialect and send them to a configured address.

Unlike Prometheus pull, StatsD typically operates on a push model: the application sends data to a StatsD agent, which aggregates samples over a period of time and forwards them to a backend. Therefore, you must clearly understand three components: the registry inside the application, the transport protocol from the application to the agent, and the flush/forward mechanism from the agent to the storage system.

## 1. Architecture for Sending Metrics via StatsD

Basic flow:

~~~mermaid
flowchart LR
    A["Application code"] --> B["Micrometer MeterRegistry"]
    B --> C["StatsD registry"]
    C -->|"UDP or TCP"| D["StatsD agent / aggregator"]
    D --> E["Metrics backend"]
    E --> F["Dashboards / Alerts"]
~~~

Business code records meters through the Micrometer API. The StatsD registry converts meters into StatsD-formatted lines and sends them to the agent. The agent receives the lines, aggregates measurements according to its rules, and then flushes or forwards them to the backend.

In common deployments, the agent runs close to the application, such as on the same host, in a sidecar container, or as a node daemon. The application only needs to know the agent's host and port. The final backend can be any monitoring system or metrics platform supported by the agent.

The StatsD agent is not necessarily the final storage backend. It is usually an intermediate receiver to reduce the application's network dependencies and perform aggregation before forwarding.

## 2. StatsD Line Protocol

Classic StatsD uses text lines with a simple structure:

~~~text
<metric_name>:<value>|<type>
~~~

Examples:

~~~text
orders.created:1|c
orders.queue.depth:12|g
orders.create.duration:25|ms
~~~

Where:

- metric_name is the name of the metric.
- value is the value being sent.
- type indicates the data type, such as c for counter, g for gauge, and ms for timing in the classic StatsD dialect.

StatsD has many variants. Some dialects add sampling rates, tags, or other data types. Consequently, the exact line format depends on the flavor configured in Micrometer.

### Common Data Types

| Micrometer meter type | Meaning when sent | Example StatsD representation |
| --- | --- | --- |
| Counter | Incremental event count | orders.created:1\|c |
| Gauge | State value at send time | orders.queue.depth:12\|g |
| Timer | Execution duration and related statistics | Timing format, commonly using the ms suffix in the classic dialect |
| DistributionSummary | Distribution of a quantity such as payload size | Histogram/distribution format depending on flavor and agent |

The examples only illustrate common syntax. How Micrometer converts a Timer or DistributionSummary into one or more lines, as well as how the agent aggregates them, depends on the StatsD flavor and receiver features.

## 3. Choosing a StatsD Flavor Compatible with the Agent

StatsD does not have a single extended format implemented identically by every agent. Micrometer lets you choose a flavor to generate lines compatible with the receiver.

Common flavors:

| Flavor | Characteristics | When to use |
| --- | --- | --- |
| Etsy | Classic StatsD protocol, basic metric/value/type syntax | Traditional StatsD-compatible agents |
| Datadog | Supports DogStatsD extensions, including Datadog-formatted tags | Datadog Agent or DogStatsD-compatible receivers |
| Telegraf | Dialect supported by Telegraf's StatsD input plugin | Telegraf acting as the receiving and forwarding agent |

For example, the Datadog flavor can represent tags in the form:

~~~text
orders.created:1|c|#service:order-service,channel:web
~~~

The agent must support this exact extension to understand the tags. If Datadog syntax is sent to an agent that only understands classic StatsD, the tags portion may be ignored or the line may be parsed incorrectly.

Choose the flavor based on the documentation of the running agent, not just the final backend. If Telegraf receives the data and forwards it to another backend, the direct receiver is still the Telegraf StatsD input plugin.

## 4. UDP and TCP: Meaning of the Transport Protocol

StatsD commonly uses UDP because datagrams are small, require no connection setup, and have low overhead. Micrometer can also be configured to use TCP if the agent supports it.

| Criterion | UDP | TCP |
| --- | --- | --- |
| Transfer type | Independent datagrams | Connection-oriented byte stream |
| Delivery acknowledgment | No ACK at the UDP layer | TCP acknowledges transmission at the transport layer |
| Reliability | Packets can be lost without the sender knowing | More reliable within a connection, though failures can still occur on disconnect |
| Overhead | Low, suitable for small metric packets | Higher due to connection and stream management |
| Backpressure | No direct backpressure mechanism from receiver over UDP | Backpressure can arise when the receiver or network is slow |
| Best suited for | Local agents, metrics not requiring per-packet guarantees | Environments needing more reliable transport where the agent supports TCP |

### UDP: Fast and Best-Effort

With UDP, the application sends datagrams to the agent without waiting for per-packet acknowledgment. If the agent stops, the network drops packets, buffers fill up, or datagrams are discarded, the application generally does not know exactly which metrics were lost.

The advantage is lightweight sending without maintaining connections. This is why UDP is often suitable for agents running on the same host or node. However, do not use StatsD/UDP as a channel for transaction storage or data that must never be lost.

### TCP: Acknowledged Transport but Can Cause Blocking

TCP guarantees byte order and retransmits within a connection on recoverable network errors. However, the application may be affected when the agent cannot keep up reading, connections are reset, or sending is blocked by backpressure.

TCP does not guarantee that data has been durably stored by the backend. It only provides reliability at the transport layer between sender and receiver. If the agent receives data and then fails before flushing to the backend, metrics can still be lost.

Only choose TCP when the StatsD agent actually opens a TCP listener and supports the right dialect. Do not change the protocol in the application without updating the corresponding receiver configuration.

## 5. Adding the StatsD Registry Dependency

With Spring Boot, add Actuator and the StatsD registry:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-statsd")
}
~~~

Let the Spring Boot BOM manage the Micrometer version so modules share compatible versions. The registry is auto-configured when the dependency is present and export is appropriately configured.

Business code continues to use MeterRegistry without needing to know whether metrics will be sent via UDP or TCP:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCreated(String channel) {
        registry.counter(
            "orders.created",
            "channel", channel
        ).increment();
    }
}
~~~

In a real application, channel must be normalized to a bounded set of values such as web, mobile, partner, or other. Do not put order codes or request IDs into tags.

## 6. Configuring StatsD in Spring Boot

Example application.yml for a Datadog-compatible agent running on the same network as the application:

~~~yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        host: statsd-agent
        port: 8125
        protocol: udp
        flavor: datadog
        step: 30s
        max-packet-length: 1400
~~~

Meaning of properties:

| Property | Role |
| --- | --- |
| enabled | Enables or disables StatsD export |
| host | Host or address of the StatsD agent |
| port | Port the agent is listening on |
| protocol | Selects udp or tcp matching the receiver |
| flavor | Selects dialect such as etsy, datadog, or telegraf |
| step | Publish interval of the registry |
| max-packet-length | Packet length limit as supported by the registry configuration |

Property names and default values may vary across Spring Boot/Micrometer versions. Cross-check your project version's configuration metadata before use; only declare properties that the registry version actually supports.

If the agent only supports classic StatsD over UDP, choose flavor etsy and protocol udp. If using Telegraf, verify that the StatsD input plugin is enabled with the exact protocol, port, and dialect the registry will send.

## 7. Micrometer Step Differs from Agent Flush Interval

These are two distinct intervals:

1. Micrometer step: the interval at which the registry collects and publishes data from the application to the StatsD agent.
2. Agent flush interval: the interval at which the agent aggregates received data and forwards it to the backend.

Example:

~~~text
Application / Micrometer      StatsD Agent              Backend
        |                         |                       |
        |-- publish step 30s ---->|                       |
        |                         |-- aggregate/flush ---->|
        |                         |     every 10s          |
        |                         |                       |
~~~

If Micrometer publishes every 30 seconds and the agent flushes every 10 seconds, the agent still only receives new data after the application sends the next batch. A short flush interval does not cause the application to send metrics more frequently.

| Setting | Effect |
| --- | --- |
| Decrease Micrometer step | Application sends more frequently, data reaches agent faster, and sending overhead increases |
| Increase Micrometer step | Fewer sends, but data updates more slowly |
| Decrease agent flush interval | Agent forwards received data to the backend more frequently |
| Increase agent flush interval | Agent aggregates longer, reducing forward frequency but increasing display latency |

Choose the two intervals independently according to freshness requirements, network load, and agent/backend capacity.

## 8. Packet Length, Buffering, and UDP Limits

UDP datagrams have a practical size limit depending on the network and socket configuration. Oversized packets can undergo IP fragmentation; when one fragment is lost, the entire datagram cannot be reassembled. Some agents or network policies also limit accepted packet sizes.

max-packet-length helps the registry cap packet length according to its configurable capabilities. Do not arbitrarily set a large value just to pack as many metrics as possible into a single packet.

Factors affecting packet size:

- Number of meters published in a single step.
- Number of tags per meter.
- Length of metric names and tag values.
- Histograms or distributions generating additional measurements.
- Flavors with more verbose tag syntax.

If packets are truncated or exceed limits, some metrics may fail to reach the agent. Check agent logs/metrics, packet sizes, and registry configuration. With high data volumes, consider reducing cardinality, adjusting step, setting an appropriate packet limit, or choosing a more suitable transport/collector.

## 9. Aggregation at the StatsD Agent

StatsD agents typically receive samples and group them by metric name and dimensions over a flush interval. Aggregation details depend on the implementation:

- Counters usually sum the deltas received during the interval.
- Gauges usually retain or forward the latest value according to agent rules.
- Timings/histograms can be aggregated into count, sum, mean, percentiles, or buckets.
- Sampling rate, tags, and extended metric types depend on the flavor.

Do not assume every StatsD agent computes percentiles or histograms identically. If dashboards require p95/p99, confirm the agent supports corresponding timing aggregation and configure flush/retention appropriately.

For counters, understand delta semantics. The registry sends the increment generated within the step; the agent sums the received deltas. Do not interpret each counter packet as a cumulative total since application startup.

For gauges, if the application sends the value 12 and then does not send again for a long time, the backend may continue displaying the last value or consider the series stale depending on the agent and backend. Therefore, determine how stale metrics are handled on the receiving system.

## 10. Tags, Naming, and Cardinality

Classic StatsD does not have standard tags like extended flavors. Datadog and some dialects support tags; encoding differs by flavor. Even when the agent supports tags, cardinality still needs to be controlled.

Recommended:

- service=order-service
- environment=production
- channel=web
- result=success
- operation=create

Avoid:

- order_id
- request_id
- user_id
- email or session ID
- Raw URLs containing resource IDs

If the agent does not support tags or you are using the Etsy flavor, consider how to name metrics according to the system's conventions. Do not encode dynamic values into metric names because it creates an uncontrollable number of series and complicates queries.

## 11. When Should You Use StatsD?

StatsD is suitable when:

- The application needs to push metrics to a nearby agent.
- The monitoring system already has a StatsD or DogStatsD receiver.
- You want to reduce direct dependency on backend APIs.
- You accept aggregation semantics and data loss characteristics appropriate to the transport.
- You need quick integration with legacy systems or existing agents.

Consider another registry when:

- Direct pull/scrape from Prometheus is required.
- Standardized OTLP telemetry is needed to pass through an OpenTelemetry Collector.
- Delivery guarantees or durable storage are needed for individual events.
- Histograms/percentiles with exact and consistent semantics across multiple backends are needed, which the current StatsD agent does not adequately support.

StatsD is a metrics submission protocol, not a durable queue and not a storage system. Do not use it in place of event logs, audit trails, or transactional data.

## 12. Handling Errors Sending to the Agent

| Symptom | Causes to check |
| --- | --- |
| No metrics visible | Wrong host/port, agent not running, wrong flavor, or registry not publishing |
| UDP sends but agent does not receive | Network policy, firewall, packet drops, or agent bound to wrong interface |
| TCP connection refused | Agent has not enabled TCP listener or wrong port |
| Metrics have strange names | Naming convention or flavor mismatch |
| Tags disappear | Agent does not support the sent flavor/tag syntax |
| Some metrics are missing | Packet too long, packet drops, or parser limits |
| Counter increases incorrectly | Confusing delta with cumulative or unexpected agent aggregation |
| Timer/p95 does not appear | Agent has not enabled timing aggregation or dialect does not support that type |
| Backend updates slowly | Micrometer step or agent flush interval too long |

Investigation workflow:

1. Check whether the registry is created and publishing on each step.
2. Verify host/port from the exact container or host running the application.
3. Check whether the agent has the right UDP/TCP listener.
4. Check flavor and tag syntax.
5. Check packet length, logs, and internal metrics of the agent.
6. Check whether the agent forwards to the backend and whether the backend receives the series.
7. Compare Micrometer's publish timing with the agent's flush interval.

With UDP, failure to deliver packets does not necessarily throw an exception in the application. Therefore, monitor both the agent's internal metrics and a smoke-test metric with an easily recognizable name.

## 13. Testing the StatsD Registry

Unit tests with SimpleMeterRegistry verify instrumentation logic but do not test the StatsD protocol. To verify export, use a test StatsD receiver or test agent in CI.

A testing workflow:

1. Start a receiver with the expected flavor and protocol.
2. Start the application with micrometer-registry-statsd.
3. Register a Counter, Gauge, and Timer with easily recognizable names.
4. Invoke business operations to generate measurements.
5. Wait at least one Micrometer step.
6. Verify the receiver gets the expected metric lines, tags, and data types.
7. If testing the forwarding path, verify the agent flushes data to a test backend.

Example instrumentation code:

~~~java
Counter created = registry.counter(
    "orders.created",
    "channel", "web"
);

Timer duration = registry.timer(
    "orders.create.duration",
    "operation", "create"
);

created.increment();
duration.record(() -> orderService.create(command));
~~~

Receiver tests should validate syntax corresponding to the configured flavor. Do not use a single fixed assertion for all flavors because tag syntax and timing representation can differ.

## 14. Implementation Checklist

- [ ] micrometer-registry-statsd added with the correct BOM version.
- [ ] Direct receiving agent identified and host/port reachable.
- [ ] UDP/TCP protocol matches the agent's listener.
- [ ] Etsy/Datadog/Telegraf flavor matches the agent's parser.
- [ ] Micrometer step chosen according to data freshness requirements.
- [ ] Agent flush interval configured independently.
- [ ] Packet length suitable for the network and agent.
- [ ] Tags and metric names have controlled cardinality.
- [ ] Counter delta semantics and agent aggregation rules understood.
- [ ] Actual metrics tested through the receiver and forwarding path.
- [ ] Packet drops, queues, parser errors, and backend errors monitored.

The StatsD registry converts Micrometer metrics into data in a dialect understood by an agent and sends it over UDP or TCP. UDP is lightweight but best-effort; TCP provides more reliable transport yet still depends on the receiver and backend. The Micrometer step governs the application's send cadence, while the agent flush interval governs the forwarding cadence. When the right flavor, protocol, packet size, and aggregation rules are chosen, StatsD becomes an appropriate export path for systems that already have a compatible agent/aggregator.
