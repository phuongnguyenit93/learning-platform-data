# Monitoring Scheduled Tasks, Message Processing, or Supported Library Integrations

## Objectives

Micrometer does not require an application to hand-craft every metric. Many Java components and frameworks ship with binders or integrations that feed operational telemetry directly into `MeterRegistry`. For example, an executor can expose active worker counts and queue depth; Spring can create an `Observation` for every invocation of a `@Scheduled` method; messaging libraries can record publish or message-handling durations.

These integrations work only when the resource type, library, and version in use are supported. Distinguish three scopes:

- **Pool metrics:** executor or scheduler state such as active threads, queue size, pool size, and completed task counts.
- **Task/message metrics:** execution duration of a job or processing time of a message, along with success or failure outcome.
- **Library metrics:** statistics exposed by a client or library, such as Kafka clients, RabbitMQ connection factories, Hibernate, or Spring Integration.

After this lesson, you can choose the right binder, enable observation of scheduled tasks, read message-processing metrics, recognize Spring Boot auto-configuration conditions, and verify telemetry without double-registering meters.

## Built-in Integration Mechanisms

Micrometer and Spring Boot offer several ways to feed telemetry into a registry:

| Mechanism | Role | Examples |
|---|---|---|
| `MeterBinder` | Registers a group of meters from an existing object | `ExecutorServiceMetrics`, JVM binders |
| Executor wrapper | Wraps an executor to also time individual tasks | `ExecutorServiceMetrics.monitor(...)` |
| `Observation` | Records an operation with start, end, and metadata | `@Scheduled` tasks, message publish/process |
| Library listener/integration | Listens to library lifecycle or activity | Kafka producer/consumer, RabbitMQ, Hibernate |
| Spring Boot auto-configuration | Automatically wires supported integrations into `MeterRegistry` | `ThreadPoolTaskScheduler`, `JmsTemplate`, `DataSource` |

Just because a library supports metrics does not mean all of its behavior is measured. Check exactly which meters are produced, enabling conditions, default tags, and the time span each meter covers.

## Monitoring Executors and Schedulers

### What does ExecutorServiceMetrics track?

Micrometer provides `ExecutorServiceMetrics` in the `binder.jvm` package to monitor supported executors, primarily `ThreadPoolExecutor` and `ForkJoinPool`.

For `ThreadPoolExecutor`, common meters include:

| Meter | Type | Meaning |
|---|---|---|
| `executor` | Timer | Task execution duration when using the executor wrapper |
| `executor.idle` | Timer | Time a task waited in the queue before running |
| `executor.completed` | FunctionCounter | Total completed tasks, approximate value |
| `executor.active` | Gauge | Threads currently executing tasks |
| `executor.queued` | Gauge | Tasks currently waiting in the queue |
| `executor.queue.remaining` | Gauge | Remaining queue capacity given current bounds |
| `executor.pool.size` | Gauge | Current number of threads in the pool |
| `executor.pool.core` | Gauge | Configured core pool size |
| `executor.pool.max` | Gauge | Maximum allowed thread count |

These values help detect pool saturation. For instance, `active` approaching `pool.max` while `queued` climbs steadily can indicate submission rate outpacing processing capacity.

For `ForkJoinPool`, the meter set differs and includes details such as steals, running, parallelism, or delayed counts depending on the pool type and Java version. Do not assume all executor types emit the same set of meters.

### Direct binder vs. monitor wrapper

There are two common usage patterns:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;

ExecutorServiceMetrics binder = new ExecutorServiceMetrics(
        executorService,
        "image-processing",
        Tags.of("role", "background")
);
binder.bindTo(registry);
~~~

This registers the executor's state meters. It does not automatically time individual tasks submitted to the executor.

If you also want `Timer` metrics for execution duration and queue wait time, use `monitor(...)`. This method returns a wrapped executor; submit all tasks through that returned wrapper:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;

import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ScheduledExecutorService scheduler = ExecutorServiceMetrics.monitor(
        registry,
        new ScheduledThreadPoolExecutor(2),
        "maintenance",
        Tag.of("task.group", "scheduled")
);

scheduler.scheduleWithFixedDelay(
        this::removeExpiredRecords,
        0,
        1,
        TimeUnit.MINUTES
);
~~~

This wrapper tracks pool state and task execution duration. Meters registered for the wrapped executor are removed when the wrapper is shut down. Therefore, shut down the returned object:

~~~java
scheduler.shutdown();
if (!scheduler.awaitTermination(30, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
~~~

Do not keep submitting tasks to the underlying unwrapped executor after wrapping it. Doing so bypasses instrumentation and leaves telemetry incomplete.

Do not register both the binder and the wrapper for the same executor using the same name/tags unintentionally. Double binding can create meter identity conflicts or make numbers hard to interpret.

### Spring Boot auto-instrumentation for task executors and schedulers

When Spring Boot Actuator and Micrometer are present, Spring Boot automatically instruments `ThreadPoolTaskExecutor` and `ThreadPoolTaskScheduler` beans if the underlying `ThreadPoolExecutor` is accessible. Metrics are tagged with `name` matching the bean name.

Example of an application-declared scheduler:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class TaskSchedulingConfiguration {

    @Bean
    ThreadPoolTaskScheduler maintenanceScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(3);
        scheduler.setThreadNamePrefix("maintenance-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        return scheduler;
    }
}
~~~

When auto-configuration conditions are satisfied, Spring Boot detects and instruments this bean under the name `maintenanceScheduler`. You do not need to add a second `ExecutorServiceMetrics` binder for the same scheduler.

If the application uses `SimpleAsyncTaskExecutor` or a scheduler not backed by `ThreadPoolExecutor`, pool size and queue meters may be absent. Verify the actual executor implementation rather than inferring from the presence of `@Async` or `@Scheduled`.

### Pool metrics do not replace task metrics

`ExecutorServiceMetrics` reveals how the pool is behaving. It does not by itself answer:

- Did a specific business job succeed or fail?
- Did a scheduled job start at its expected wall-clock time?
- How many runs were skipped or how late was the schedule?
- How long did a message wait in the broker before a consumer picked it up?

To measure individual run duration and outcome, use Spring Framework's `Observation` or dedicated business instrumentation. To measure backlog, inspect queue depth or consumer lag exposed by the broker or client where available.

## Monitoring Individual @Scheduled Runs with Observation

Spring Framework supports `Observation` for each execution of a `@Scheduled` method starting in Spring Framework 6.1. The observation defaults to the name `tasks.scheduled.execution` and can generate both `Timer` metrics and traces when observation support is configured.

To enable recording, attach `ObservationRegistry` to `ScheduledTaskRegistrar`:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.SchedulingConfigurer;
import org.springframework.scheduling.config.ScheduledTaskRegistrar;

@Configuration(proxyBeanMethods = false)
@EnableScheduling
public class SchedulingObservationConfiguration implements SchedulingConfigurer {
    private final ObservationRegistry observationRegistry;

    public SchedulingObservationConfiguration(
            ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    @Override
    public void configureTasks(ScheduledTaskRegistrar taskRegistrar) {
        taskRegistrar.setObservationRegistry(observationRegistry);
    }
}
~~~

A scheduled job can be written as follows:

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReconciliationJob {

    @Scheduled(fixedDelay = 60_000)
    public void reconcile() {
        // Read state and reconcile pending records.
    }
}
~~~

Each invocation of `reconcile()` produces an observation. Default low-cardinality keys include:

| Key | Meaning |
|---|---|
| `code.function` | Name of the scheduled method |
| `code.namespace` | Fully qualified name of the enclosing class |
| `error` | Exception class name or `none` |
| `outcome` | `SUCCESS`, `ERROR`, or `UNKNOWN` |

These tags distinguish jobs and outcomes without creating a new series per run. Do not add execution timestamps, request IDs, or per-run input data as metric tags.

### Observation measures execution time, not schedule lag

`tasks.scheduled.execution` measures how long each invocation runs. It does not automatically report how late the task started relative to its cron schedule, whether runs were skipped, or whether gaps between completions are abnormal.

If you need schedule lag, compare actual start time against expected scheduled time or emit a dedicated business metric. If you need to verify timely completion, track the timestamp of the last successful run or an SLO around execution cadence.

## Monitoring Message Processing

### JMS publish and process

Spring Boot can instrument `JmsTemplate` beans and `@JmsListener` methods in the application context. Two common observations are:

- `jms.message.publish`: time spent sending a message to the broker.
- `jms.message.process`: time spent by the application processing a received message.

Spring Framework provides Jakarta JMS instrumentation when the corresponding Micrometer Jakarta dependency is present and `ObservationRegistry` is configured on JMS components. In Spring Boot, auto-configuration wires supported integrations for `JmsTemplate` and listeners.

These two measurements answer send duration and processing duration. They do not measure how long a message sat in the broker waiting for delivery to a consumer. To monitor backlog or message age, rely on broker metrics or enqueue-timestamp metadata.

### Kafka listener and KafkaTemplate

Spring for Apache Kafka provides `Timer` metrics for listeners and `KafkaTemplate` sends when Micrometer is on the classpath and a `MeterRegistry` exists in the application context. Common timer names:

| Meter | Meaning | Typical Tags |
|---|---|---|
| `spring.kafka.listener` | Processing time of a single listener invocation | `name`, `result`, `exception` |
| `spring.kafka.template` | Send duration via `KafkaTemplate` | `name`, `result`, `exception` |

With concurrent listener containers, the listener `name` tag may receive a suffix per consumer thread/child container. This lets you inspect timing distributions per consumer worker.

Spring Kafka also provides `MicrometerConsumerListener` and `MicrometerProducerListener` to manage `KafkaClientMetrics` when producers/consumers are created or closed. Spring Boot auto-registers these listeners on auto-configured factories. For manually constructed factories, verify that the listeners are attached.

Since Spring Kafka 3.0, you can enable Observation on `KafkaTemplate` and listener containers. When `observationEnabled` is true, legacy integration-managed Timers are replaced by Observation-managed metrics. Do not enable both simply to emit two parallel sets of Timers for the same operation.

If a listener handles batches, default behavior may emit a single observation for the entire batch. If you need per-record observations, check the `recordObservationsInBatch` setting in your Spring Kafka version. Do not interpret a batch observation count as an individual message count.

### RabbitMQ and Spring Integration

Spring Boot auto-instruments available RabbitMQ connection factories under the metric prefix `rabbitmq`. These reflect connection factory and client telemetry; they do not by default measure business processing time per message.

Spring Integration provides Micrometer support when a `MeterRegistry` bean is present. Metrics are exported under the `spring.integration` prefix. Specific channels, handlers, or components may expose meters depending on configuration and integration type.

When you need handler or business processing latency after message receipt, check Observation support for your integration. If a component does not emit observations automatically, instrument the handler boundary with an `Observation` or `Timer`.

## Libraries with Built-in Metrics

Spring Boot and Micrometer include many integrations beyond executors and messaging:

| Component | Condition or How to Enable | Metric Group |
|---|---|---|
| JVM | Spring Boot auto-configuration or JVM binders | Memory, buffer pools, GC, threads, class loading |
| DataSource | `DataSource` with a supported metadata provider | Active, idle, min/max connections; Hikari has its own prefix |
| Hibernate | `hibernate-micrometer` present and `hibernate.generate_statistics` enabled | Hibernate statistics per `EntityManagerFactory` |
| Spring Data Repository | Spring Boot auto-configuration | Invocation duration and status |
| MongoDB | Auto-configured `MongoClient` | Command timers and connection pool gauges |
| Kafka | Spring Kafka factory listeners or auto-configuration | Producer/consumer client metrics and listener/template timers |
| RabbitMQ | Auto-configured RabbitMQ connection factory | Connection/client metrics |
| Spring Integration | `MeterRegistry` bean present | Integration component metrics |

Example enabling Hibernate statistics:

~~~yaml
spring:
  jpa:
    properties:
      "[hibernate.generate_statistics]": true
~~~

You also need `org.hibernate.orm:hibernate-micrometer` on the runtime classpath. Enabling the property without the integration dependency is not enough to produce Hibernate metrics.

Not every library ships with a binder. If no official integration exists, check whether the library exposes listeners, callbacks, or statistics APIs. When needed, write a small binder reading the source state or wrap operation boundaries in an `Observation`. Never use reflection or unstable internal APIs just to scrape metrics.

## How to Verify Registered Metrics

### Using the Actuator metrics endpoint

Spring Boot provides the `/actuator/metrics` diagnostic endpoint. This endpoint is not necessarily exposed over HTTP by default; configure exposure appropriately:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
~~~

List meter names:

~~~http
GET /actuator/metrics
~~~

Inspect a meter and filter by tag:

~~~http
GET /actuator/metrics/executor.active?tag=name:maintenanceScheduler
GET /actuator/metrics/tasks.scheduled.execution
GET /actuator/metrics/jms.message.process
~~~

Names at the Actuator endpoint are Micrometer meter names before the registry translates them to backend naming conventions. For example, Prometheus converts dots to underscores. Always check actual names at the export endpoint or backend.

### Interpreting pool, task, and message metrics together

An operational dashboard should place these metric groups side by side:

| Observation | Interpretation |
|---|---|
| `executor.active` near `pool.max`, `executor.queued` climbing | Pool may lack processing capacity |
| `executor.idle` rising | Tasks wait longer in queue before running |
| `tasks.scheduled.execution` rising | The scheduled job itself is running slower |
| `outcome=ERROR` rising | Scheduled jobs are failing frequently |
| `spring.kafka.listener` duration rising | Consumer listener processing has slowed down |
| Kafka consumer lag growing | Messages are accumulating faster than they are consumed |
| `jms.message.process` duration rising | In-app message processing duration is increasing |
| RabbitMQ queue depth rising | Broker is holding more unconsumed messages |

A message-processing `Timer` can rise even while queue depth stays low; conversely, listeners can run fast while too few consumer workers cause lag to grow. Combine application-side metrics with broker metrics.

## Testing Executor Binders

`SimpleMeterRegistry` is well suited for verifying meters registered by `ExecutorServiceMetrics`:

~~~java
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class ExecutorMetricsTest {
    @Test
    void monitorRecordsTaskExecutionAndRemovesMetersOnShutdown() throws Exception {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ScheduledExecutorService executor = ExecutorServiceMetrics.monitor(
                registry,
                new ScheduledThreadPoolExecutor(1),
                "test-scheduler",
                Tag.of("role", "test")
        );

        try {
            executor.submit(() -> { }).get(5, TimeUnit.SECONDS);

            Timer execution = registry.get("executor")
                    .tag("name", "test-scheduler")
                    .timer();
            assertThat(execution.count()).isEqualTo(1);
        } finally {
            executor.shutdown();
            assertThat(registry.find("executor")
                    .tag("name", "test-scheduler")
                    .timer()).isNull();
            executor.awaitTermination(5, TimeUnit.SECONDS);
            registry.close();
        }
    }
}
~~~

This test verifies that the wrapper times a single execution. In integration tests, verify that meters are removed upon executor shutdown and that no tasks bypass the wrapper by submitting directly to the underlying executor.

### Testing message integrations

`SimpleMeterRegistry` cannot replace testing against a real broker. For JMS or Kafka, write integration tests that verify:

1. Publishing a test message.
2. Listener receiving and processing the message.
3. The corresponding `Timer` or `Observation` increments its count.
4. Error paths are reflected in `outcome`/`result`.
5. Tags maintain low cardinality.
6. Closing producers, consumers, or listener containers does not leak dynamic meters beyond their intended lifecycle.

If using batch listeners, confirm whether counts reflect batches or individual records per configuration. Do not assume both modes share identical semantics.

## Controlling Tags and Cardinality

Built-in integrations generally provide sensible default tags such as executor bean name, listener name, result, or exception class. When adding custom tags, keep value sets finite.

Do not use the following as metric tags:

- Unique message IDs or correlation IDs.
- User IDs, emails, or customer IDs.
- Message contents or payloads.
- Raw exception messages.
- Full URLs containing query strings or personal data.

When tracing an individual message, use trace/log correlation. Metrics should stick to bounded dimensions like destination, listener, operation, result, or error category.

## Common Mistakes

**Confusing pool metrics with business metrics.** `executor.active` and `executor.queued` describe the pool; they do not confirm a job finished on schedule.

**Assuming every `@Scheduled` method automatically emits observations.** Requires Spring Framework support and attaching `ObservationRegistry` to `ScheduledTaskRegistrar`.

**Using the binder and expecting task Timers.** `ExecutorServiceMetrics.bindTo()` registers pool gauges/counters; use `monitor()` to wrap the executor and time tasks.

**Treating message processing time as queue wait time.** Listener Timers measure in-application processing time, not time spent sitting in the broker.

**Enabling Observation and legacy Timers simultaneously.** Some integrations replace legacy Timers with Observation metrics when `observationEnabled` is set. Verify semantics before summing or comparing counts.

**Manually registering meters already handled by auto-configuration.** Spring Boot may already instrument your executor, Kafka factory, or `DataSource`. Inspect the registry before adding manual binders.

**Expecting every library to have a binder.** Built-in metrics depend on library type, dependencies, versions, and bean wiring. Unsupported integrations require manual instrumentation.

**Putting message IDs into tags.** Every message generates a new time series, rapidly exploding cardinality.

## Deployment Checklist

1. Determine whether you need pool health, task execution, message processing, or client/library metrics.
2. Check whether the executor type or library falls within supported scope.
3. Prefer Spring Boot auto-configuration when beans are already supported.
4. Use `ExecutorServiceMetrics.bindTo()` for pool metrics or `monitor()` when task timers are needed.
5. For `@Scheduled`, attach `ObservationRegistry` to `ScheduledTaskRegistrar` and verify Spring Framework version.
6. For JMS/Kafka, verify integration dependencies, `observationEnabled`, and listener/template factories.
7. Distinguish processing duration, queue wait, queue depth, and consumer lag.
8. Never bind manually a second time if auto-configuration already creates the same meters.
9. Keep tags low-cardinality and free of per-message identifiers.
10. Inspect `/actuator/metrics` and the backend export endpoint.
11. Write unit tests for binders and integration tests with brokers when needed.
12. Verify executor, listener, and client lifecycles so meters do not outlive their underlying resources.

## Conclusion

Built-in metrics provide visibility into executors, schedulers, messaging integrations, and libraries without instrumenting every operation manually. `ExecutorServiceMetrics` exposes pool state and can wrap executors to time tasks; Spring Observation times individual `@Scheduled` runs; JMS and Kafka integrations track publish/process flows; and Spring Boot auto-wires binders and client metrics when dependencies and supported bean types are present. Always check auto-configuration conditions, distinguish processing duration from backlog, keep tags low-cardinality, and test the lifecycle of instrumented components.

## References

- [Micrometer - JVM and Executor Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): JVM binders, `ExecutorServiceMetrics`, `monitor`, and executor meters.
- [Spring Boot - Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): task execution, JMS, DataSource, Hibernate, RabbitMQ, Kafka, Spring Integration, and auto-configured metrics.
- [Spring Framework - Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `Observation`, `@Scheduled` tasks, and JMS publish/process.
- [Spring for Apache Kafka - Monitoring](https://docs.spring.io/spring-kafka/reference/kafka/micrometer.html): listener/template timers, native Kafka client metrics, and Observation.
- [Spring Framework 6.1 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.1-Release-Notes): release introducing Observation instrumentation for `@Scheduled`.
