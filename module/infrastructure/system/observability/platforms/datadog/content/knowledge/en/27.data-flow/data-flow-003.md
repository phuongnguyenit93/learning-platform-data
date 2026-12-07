# Instrumenting Java Producers and Consumers by Supported Version

To bring a Java stream into Datadog Data Streams Monitoring (DSM), you must instrument the sending and receiving processes using a supported combination. Setting an environment variable on the broker alone is not enough. Having APM spans also does not prove DSM has linked the pathway or generated every type of lag metric.

This lesson uses Kafka as the primary hands-on path. The goal is to select an evidence-backed version combination, enable the Java agent in the right processes, preserve context across messages, and verify producer–topic–consumer in Datadog. Differences for RabbitMQ, SQS, and wrappers/frameworks follow the same compatibility evaluation approach.

## 1. Clearly Identify the Components Being Combined

A system often involves multiple "Agents" or "versions" serving different roles:

| Component | Role | Evidence to record |
|---|---|---|
| JVM/JDK | Runs the application | Vendor, Java version, OS/architecture |
| `dd-java-agent.jar` | Instruments bytecode and emits telemetry inside the JVM | Tracer version, artifact source, checksum |
| Datadog Agent | Receives and forwards telemetry from applications | Agent version, endpoint, and collection config |
| Message client | Actual send/receive API | Resolved artifact and version |
| Framework | Wraps client, manages listeners or threads | Version and dependency management |
| Broker/queue | Transports and stores messages | Technology, version, headers/format, and access permissions |

For example, `dd-trace-java` 1.x, Kafka client 3.x, and Datadog Agent 7.x are three independent numbering schemes. Do not compare their version numbers to infer which is "newer" or more compatible.

Three layers of evidence are needed:

1. The combination is listed in the official DSM support documentation.
2. Runtime artifacts and effective configuration match the chosen combination.
3. A controlled batch of messages produces the expected topology and metrics.

APM compatibility is a required check, but the DSM matrix determines data-flow observability capabilities. For instance, APM docs may list an integration as supported while DSM still has latency or lag limitations for the same technology family.

## 2. Read the Support Matrix by Required Capability

At the time of referencing the documentation, Java DSM requires Datadog Agent 7.34.0 or higher. Several entries from the Java table:

| Java technology/client | Minimum tracer in table | Recommended tracer baseline in table |
|---|---|---|
| Kafka `kafka-clients` | 1.9.0 | 1.43.0 or higher |
| RabbitMQ `amqp-client` | 1.9.0 | 1.42.2 or higher |
| SQS, AWS SDK v1/v2 | 1.27.0 | 1.42.2 or higher |
| Google Cloud Pub/Sub | 1.25.0 | 1.42.2 or higher |

These are published support baselines, not a list of latest releases or an instruction to pin an old version in production. When deploying, revisit the table for your technology, pick an organization-approved release, and check the matching runtime. [Setup DSM for Java](https://docs.datadoghq.com/data_streams/setup/language/java/).

For Kafka, note two exceptions called out in DSM documentation:

- `kafka-clients` 3.7.x does not support generating lag metrics via this path. Spring Boot 3.3.x and `spring-kafka` 3.2.x are cases that can pull in client 3.7.x; documentation points to client 3.8.0 or higher to resolve that limitation.
- Kafka Streams is only partially supported by DSM for Java and may lack latency measurements.

Do not interpret "missing lag metric" as "no messages" or "all instrumentation is broken." Likewise, Kafka Streams' APM support status does not upgrade its DSM support level. [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

When upgrading the client due to the 3.7.x limitation, check compatibility across the framework, serializers, broker, and shared libraries. Overriding a dependency outside the BOM can fix one metric while causing runtime errors if components drift out of sync.

### JVM Support Is a Separate Condition

Check the actual JVM against the Java tracer compatibility matrix, including OS/architecture and GA/Preview status. A supported Java combination does not imply every client on that JVM is also DSM-supported. Never infer container runtime versions from the Java version on a build machine. [Java compatibility requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

## 3. Check Resolved Dependencies, Not Just Declared Files

In Spring applications, declaring `spring-kafka` usually does not state the `kafka-clients` version directly. A BOM, dependency management block, or constraint can determine the final version. With Maven, a check step in a lab project can be:

```sh
mvn dependency:tree -Dincludes=org.apache.kafka:kafka-clients
```

Read the version selected after conflict resolution. With other build tools, use the equivalent dependency report and inspect the runtime classpath. Dependency manifests in source are not always the exact artifacts packaged in the deployed image.

A minimal compatibility record:

```text
JVM runtime:
Datadog Java tracer artifact/version/checksum:
Datadog Agent version and endpoint:
Framework/version/BOM:
Message client resolved version:
Broker/queue and message format:
Required DSM capabilities: topology / latency / throughput / lag:
Known limitations:
Verified application/image release:
```

If using shaded JARs, custom classloaders, or platform-provided clients, verify which class is actually loaded. Do not add a second JAR just to "bump the version" in reports without knowing which one the classloader picks.

The Java agent for auto-instrumentation is also distinct from compile-time API libraries. Adding `dd-trace-api` to dependencies alone is not equivalent to attaching `dd-java-agent.jar` to the JVM. Conversely, basic Kafka auto-instrumentation does not require inserting manual DSM API calls around every `send` or `poll`.

## 4. Load the Java Agent and Enable DSM on Both Sides

The lab uses attaching the agent at JVM startup for reproducibility. Assuming the tracer artifact is provided at `/opt/datadog/dd-java-agent.jar` and the application JAR at `/opt/app/app.jar`:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.data.streams.enabled=true \
  -Ddd.trace.remove.integration-service-names.enabled=true \
  -Ddd.service=orders-producer \
  -Ddd.env=lab \
  -Ddd.version=1.0 \
  -jar /opt/app/app.jar
```

The consumer uses the same launch pattern with `dd.service=orders-consumer`. Depending on deployment, service/env/version values may come from environment variables instead of the command line. `-javaagent` must point to a readable file inside the process's filesystem. [Instrument Java applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

The corresponding environment variables to enable DSM:

```text
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
DD_ENV=lab
DD_VERSION=1.0
```

Set distinct `DD_SERVICE` values for producer and consumer. Configuration applies to the sending/receiving services, per the Java DSM guide above. Never set service names using event IDs, pod IDs, or values that change on every run.

JVM system properties must appear before `-jar`; placed afterward, they become application arguments. When the same key is set via both a system property and an environment variable, the Java SDK prioritizes the system property. Inspect the real launch command and effective config rather than reading only the manifest. [Configure the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

In environments with automated tracer injection, identify which mechanism owns agent attachment before adding `-javaagent`. Avoid two uncoordinated injection sources. A release must identify which exact artifact instrumented the process, not merely that a file named `dd-java-agent.jar` exists in the image.

## 5. Separate the Message Path from the Telemetry Path

```mermaid
flowchart LR
    P[Producer JVM + Java tracer] -->|messages and context| K[Kafka topic]
    K -->|messages and context| C[Consumer JVM + Java tracer]
    P -.-> A[Datadog Agent]
    C -.-> A
    A -.-> D[Datadog DSM]
```

The path to Kafka uses Kafka bootstrap/advertised endpoints, TLS/SASL, and ACLs. The path to the Datadog Agent uses the environment's telemetry collection configuration. One path working does not prove the other works.

In containers, `localhost` refers to that container's network namespace. Only use it as the Agent endpoint if the Agent actually runs there or the deployment architecture ensures that reachability. Verify the configured Agent address/URL and connectivity from both producer and consumer.

The API key the Agent uses to send data to Datadog is not a Kafka credential. Never copy keys into message headers, payloads, or logs for debugging. Never dump full environment variables or client properties, as they may contain credentials.

## 6. Preserve Context Through Kafka Headers

DSM uses metadata traveling with each message to connect produce and consume checkpoints. For Kafka, this path uses headers; if `log.message.format.version` is still configured, DSM documentation requires `0.11.0.0` or higher. Also check whether intermediate adapters preserve headers when constructing new records. [Kafka DSM setup](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

For example, a bridge that reads a record and copies only `key` and `value` to another topic can sever context, even though business data arrives intact. Evaluate both message transformations and instrumentation of the bridge process.

Do not assume keeping a trace ID inside JSON is sufficient for DSM. Trace context, DSM context, and business correlation IDs serve different purposes. With supported Kafka auto-instrumentation, let the integration manage client-level context; do not manually fabricate internal tracer header values.

Before adding custom interceptors, serializers, or relays, document which components may modify or strip headers. Sensitive-data redaction must have explicit rules for observability metadata rather than wiping all headers and expecting pathways to stay connected.

## 7. Prepare a Reconcilable Lab

Use a configured lab Kafka cluster and a dedicated, initially empty topic, e.g., `dsm-java-lab`, with a dedicated consumer group `dsm-java-lab-worker`. This topic/group should contain only processes from this exercise. Do not reset offsets of a shared group to run a clean test.

The code example below uses Java 17 and `kafka-clients` 3.8.1. This version is pinned to illustrate the API; when applying to a real system, choose a client version approved for your stack. Pick a Java tracer satisfying the DSM matrix, compatible with your JVM, and pinned by release/checksum in the lab environment.

You can create a lab project directory with a minimal `pom.xml` to resolve the client and dependencies:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.lab</groupId>
  <artifactId>dsm-java-lab</artifactId>
  <version>1.0</version>
  <dependencies>
    <dependency>
      <groupId>org.apache.kafka</groupId>
      <artifactId>kafka-clients</artifactId>
      <version>3.8.1</version>
    </dependency>
  </dependencies>
</project>
```

In the lab project, populate a `lib` directory with resolved dependencies using your build tool. With Maven:

```sh
mvn dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=lib
```

Use an environment-provided lab Kafka config file. It needs the actual bootstrap servers along with appropriate TLS/SASL settings if the cluster requires them. A secret-free snippet looks like:

```properties
bootstrap.servers=<LAB_KAFKA_BOOTSTRAP_SERVERS>
```

Replace placeholders with lab values before running. Point `LAB_KAFKA_CONFIG` to a file protected by your environment's credential mechanism. Both processes need access to the same broker/topic scope; the consumer also needs permissions for the lab group.

Shared variables:

```text
LAB_KAFKA_CONFIG=<PATH_TO_LAB_KAFKA_PROPERTIES_FILE>
LAB_KAFKA_TOPIC=dsm-java-lab
DD_ENV=lab
DD_VERSION=1.0
DD_DATA_STREAMS_ENABLED=true
DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true
```

The producer uses `DD_SERVICE=dsm-java-producer`. The consumer uses `DD_SERVICE=dsm-java-consumer`, `LAB_KAFKA_GROUP=dsm-java-lab-worker`. Export variables in each process/terminal per your shell; the `text` blocks above are configuration lists, not scripts to execute verbatim.

## 8. Minimal Java Producer and Consumer

Save the class below as `DsmKafkaLab.java` in the lab project. It has two modes, each run in a separate JVM. Payloads contain only synthetic data; the lab creates no side effects outside Kafka.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class DsmKafkaLab {
    private static final int EXPECTED = 20;

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing config: " + name);
        }
        return value;
    }

    private static Properties clientConfig() throws Exception {
        Properties config = new Properties();
        try (InputStream in = Files.newInputStream(
                Path.of(required("LAB_KAFKA_CONFIG")))) {
            config.load(in);
        }
        if (!config.containsKey("bootstrap.servers")) {
            throw new IllegalArgumentException("Missing bootstrap.servers");
        }
        return config;
    }

    private static void produce() throws Exception {
        Properties config = clientConfig();
        config.setProperty("client.id", "dsm-java-lab-producer");
        config.setProperty("acks", "all");
        config.setProperty("key.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        config.setProperty("value.serializer",
                "org.apache.kafka.common.serialization.StringSerializer");
        String runId = UUID.randomUUID().toString();
        String topic = required("LAB_KAFKA_TOPIC");

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(config)) {
            for (int i = 0; i < EXPECTED; i++) {
                String eventId = UUID.randomUUID().toString();
                String value = "lab|" + runId + "|" + i + "|" + eventId;
                ProducerRecord<String, String> record = new ProducerRecord<>(
                        topic, Integer.toString(i), value);
                RecordMetadata delivered = producer.send(record)
                        .get(15, TimeUnit.SECONDS);
                System.out.printf(
                        "stage=broker_ack run=%s event=%s partition=%d offset=%d%n",
                        runId, eventId, delivered.partition(), delivered.offset());
            }
        }
        System.out.printf("stage=producer_done run=%s count=%d%n", runId, EXPECTED);
    }

    private static void consume() throws Exception {
        Properties config = clientConfig();
        config.setProperty("client.id", "dsm-java-lab-consumer");
        config.setProperty("group.id", required("LAB_KAFKA_GROUP"));
        config.setProperty("enable.auto.commit", "false");
        config.setProperty("auto.offset.reset", "earliest");
        config.setProperty("max.poll.records", "1");
        config.setProperty("key.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        config.setProperty("value.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        long delay = Long.parseLong(
                System.getenv().getOrDefault("LAB_DELAY_MS", "0"));
        delay = Math.max(0, Math.min(1000, delay));
        long deadline = System.nanoTime() + Duration.ofSeconds(90).toNanos();
        int completed = 0;

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(config)) {
            consumer.subscribe(List.of(required("LAB_KAFKA_TOPIC")));
            while (completed < EXPECTED && System.nanoTime() < deadline) {
                ConsumerRecords<String, String> records = consumer.poll(
                        Duration.ofSeconds(1));
                for (ConsumerRecord<String, String> record : records) {
                    String[] fields = record.value().split("\\|", -1);
                    if (fields.length != 4 || !fields[0].equals("lab")) {
                        throw new IllegalArgumentException("Unexpected lab record");
                    }
                    Thread.sleep(delay);
                    System.out.printf(
                            "stage=completed run=%s event=%s partition=%d offset=%d%n",
                            fields[1], fields[3], record.partition(), record.offset());
                    consumer.commitSync();
                    completed++;
                }
            }
        }
        if (completed != EXPECTED) {
            throw new IllegalStateException("Lab consumer incomplete: " + completed);
        }
        System.out.printf("stage=consumer_done count=%d%n", completed);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Use producer or consumer");
        }
        switch (args[0]) {
            case "producer": produce(); break;
            case "consumer": consume(); break;
            default: throw new IllegalArgumentException("Unknown mode");
        }
    }
}
```

Kafka producer `send` is asynchronous; the example waits on the `Future` to log confirmed delivery per `acks` and cluster conditions. If it times out, the outcome may be indeterminate when the wait expires; do not assume the record definitely did not reach the broker and blindly resend. Confirmed delivery also does not prove the consumer processed it. [KafkaProducer API](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html).

The consumer uses `max.poll.records=1`, processes sequentially, and then commits. With this pattern, `commitSync()` after each record avoids accidentally committing over unprocessed records in the same batch. If you scale to multiple records per poll or offload to a worker pool, you must redesign offset management. `KafkaConsumer` is not safe for arbitrary concurrent use from multiple threads. [KafkaConsumer API](https://kafka.apache.org/38/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

The `completed` log is merely a synthetic processing end marker in this example. It does not create an atomic transaction between a business side effect and an offset commit. Real applications require idempotency and retry handling tailored to their requirements.

### Compile and Run the Two Processes

Once `lib` holds all runtime dependencies, compile in the lab directory:

```sh
javac -cp "lib/*" -d out DsmKafkaLab.java
```

On Linux/macOS, start the consumer first with the provided consumer configuration:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -cp "out:lib/*" DsmKafkaLab consumer
```

Then in a producer terminal/process with the producer's service identity:

```sh
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -cp "out:lib/*" DsmKafkaLab producer
```

On Windows, use the actual tracer path and classpath `"out;lib/*"`; a single-line command avoids shell line-continuation differences. Do not reuse the producer's environment variables for the consumer if that gives both sides the same service name.

Auto-instrumentation comes from the loaded Java agent. The example makes no manual DSM API calls around the Kafka client. Record the artifact version, startup diagnostics, producer acknowledgment count, and completed event IDs to cross-check in Datadog.

## 9. Verify in Order from Runtime to Pathway

### Confirm the Agent Loaded in the Right JVMs

Read startup diagnostics from both processes and the product-supported runtime configuration output. Record the tracer version and effective DSM configuration. If detailed logs are needed for a bounded investigation, `DD_TRACE_DEBUG=true` can be used and then turned off once evidence is gathered. Never attach full environments or credentials to tickets. [Java SDK diagnostics settings](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

A command line in deployment documentation is not enough if an entrypoint script ignores it. In particular, check whether the variable holding JVM options is actually passed by the launcher. Having the agent file on disk does not prove the JVM loaded it.

### Confirm Messages Actually Traverse Both Ends

With an empty lab topic and a controlled group:

- The producer must emit 20 `broker_ack` lines and one `producer_done` with the same run ID.
- The consumer must emit 20 `completed` lines matching the event IDs, followed by `consumer_done`.
- On errors or missing records, preserve partition/offset, run ID, and process state for investigation.

Do not simply count any 20 lines if the topic already held old data. `auto.offset.reset=earliest` does not automatically rewind a group that already has valid committed offsets back to the start of the topic. When repeating the lab, follow a clear topic/group/offset plan and do not mix events across runs.

### Confirm Topology and Scope in Datadog

Open DSM with environment `lab` and a window covering the run. Look up components by their actual values:

```text
dsm-java-producer -> dsm-java-lab -> dsm-java-consumer
```

Verify that the topic/cluster is not confused with an identically named topic in another environment. Data appearance also depends on aggregation and telemetry submission intervals; do not declare failure from a single UI refresh right as the application exits.

| Check item | Acceptable evidence |
|---|---|
| Producer and consumer have correct identities | Two distinct matching services in environment `lab` |
| Context links both ends | Pathway shows the right topic and instrumented services |
| Message batch is observed | Activity/throughput within test window, correlated with logs |
| Latency has valid meaning | Matching start/end milestones and pathway type |
| Lag can be generated | Compatible client/tracer plus actual metric/dimensions |

An individual trace being sampled out or logs not yet ingested do not by themselves invalidate DSM. Conversely, having a Kafka trace does not substitute for pathway evidence. Use each signal to verify what it actually represents.

## 10. Create Controlled Delay to Test Interpretation

After the baseline, keeping the group/topic with known offsets, start a new consumer with `LAB_DELAY_MS=300` and have the producer emit another batch of 20 records. Reconcile the exact run ID and wait for completion.

The delay happens after a record is retrieved via `poll`. It does not lengthen the consume timestamp of that same record. Subsequent records, however, may wait longer before the next poll, increasing latency to consume or lag within the relevant window.

A small test may be too short for every aggregated chart to show a clean shape. When that happens, note the sample/window limitation and use logs as processing-time evidence; do not attribute unobserved numbers to DSM.

A measurement contract can state:

```text
Origin milestone: producer creates Kafka send checkpoint
Target milestone: consumer message receive checkpoint
Additional business milestone: completed log after synthetic processing
Throughput: send/receive operations, not assumed to be unique jobs
Lag: matched to group/partition and the definition of the metric viewed
```

Do not rename latency-to-consume as transaction completion time if the system still makes HTTP calls, writes to a database, or emits downstream events. Retries and redelivered messages can also make operation counts differ from unique business events.

## 11. Frameworks, Concurrency, and Manual Instrumentation

### Spring Kafka

Check three items separately: Spring Boot/BOM version, `spring-kafka`, and resolved `kafka-clients`. Attach the tracer to the process actually running `KafkaTemplate` or the listener container. Do not instrument only an upstream HTTP service and expect a separately deployed worker to be instrumented.

Listeners may be invoked in batches, offload work to an executor, or call a downstream producer. These variants require extra context-verification runs compared with the sequential baseline. Do not copy the lab class's commit configuration into a listener container without checking the framework's acknowledgment mechanism.

### Thread Pools and Fan-Out

When a consumer processes multiple records concurrently, you must maintain the association between record and task. If emitting a subsequent event runs after the original record's context has left scope, the pathway may break or be attributed to the wrong branch.

Start from a sequential path and add concurrency step by step. Check event IDs in logs, groups/partitions, and context propagation. Never conclude the map is accurate just because total throughput scales with replicas.

### When Manual DSM API Calls Are Needed

For message clients or queues without suitable auto-instrumentation, manual instrumentation records a produce checkpoint, carries context with the message, and extracts it at a consume checkpoint. The documented Java API lives in package `datadog.trace.api.experimental`; verify the exact API present in your pinned artifact and its runtime behavior. [DSM manual instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

The sketch below is a flow design, not verbatim compilable code:

```text
producer:
  create carrier attached to the actual message
  record produce checkpoint for target queue/topic
  send body and carrier together with the message

consumer:
  read carrier from received message
  record consume checkpoint for the right queue/topic
  process event within designed scope/context
  propagate context forward if emitting a subsequent event
```

Do not add extra checkpoints for Kafka operations already recorded by automatic instrumentation just to make the map look fuller. Before using manual APIs, pinpoint the exact missing segment, instrumentation ownership, and counting units to prevent double counting.

## 12. Diagnosing Issues Without Changing Multiple Variables at Once

| Symptom | Check first | Next evidence-based step |
|---|---|---|
| JVM fails to start after adding agent | File path, read permissions, artifact, JVM compatibility | Read startup error and restore last known working command |
| Only one service appears | Are tracer and DSM enabled in both JVMs? | Inspect startup config and message logs on the missing side |
| Activity on both sides, disconnected pathway | Headers and intermediate adapters | Trace one lab event through each transformation step |
| APM present, DSM missing | Flags, runtime artifact, client support, and scope | Check matrix and rerun a controlled lab batch |
| Topology present, no lag | `kafka-clients` version, metric path, and filters | Distinguish 3.7.x limitation from an inactive consumer |
| No consumer records arriving | Broker access, group/topic, assignment, offsets | Resolve delivery/consume before tuning checkpoints |
| Fails only on new image deploy | Actual artifact, entrypoint, and effective options | Diff the release records of both images |
| Abnormal latency after adding executor | Per-task context, batching, and scope | Revert to sequential baseline to isolate what changed |

Keep a positive control: the same lab cluster, the same small workload, and a combination already proven to work. When comparing, change only one factor such as tracer or client. Changing JVM, BOM, broker config, and service names all at once makes it very hard to tell which change produced the result.

Debug logs should be time-bounded and narrow in scope because high volume makes reading evidence harder. Keep non-sensitive configuration alongside version records; strip credentials and business data from investigation bundles.

## 13. Upgrading Versions and Rolling Out with Clear Stop Points

Every tracer or client upgrade should have a change record:

1. What missing capability or bug is being addressed?
2. Which release was chosen and what compatibility limits apply?
3. Does the post-build dependency/runtime inventory match expectations?
4. Do producer and consumer still send, process, and commit per application behavior?
5. Is there sufficient evidence of required topology, latency, throughput, and lag?
6. Are there significant changes in service naming, overhead, or telemetry volume?

Start in lab/staging, then move to an observable rollout scope. Preserve artifacts and configs of the previous release so you can roll back. When rolling back a consumer/client, review both data behavior and group settings; an instrumentation rollback is not a reason to reset offsets or replay unassessed messages.

When enabling DSM on one process while others remain uninstrumented, document transitional coverage clearly. Avoid reading a partially instrumented pipeline as a complete diagram of the entire system.

Keep `service`, `env`, and `version` consistent with application identity. Managed topic/group catalogs aid filtering and authorization; run IDs and event IDs belong in reconciliation logs. Do not embed per-message varying values in service names or metric tags, which fragments maps and explodes data cardinality.

## 14. Instrumentation Completion Criteria

A completed lab should document both results and limitations:

```text
JVM / Java tracer / Datadog Agent:
Resolved client and framework:
Release/image and tracer checksum:
Effective DSM config on producer:
Effective DSM config on consumer:
Lab cluster/topic/group:
Run ID, confirmed deliveries, and completed count:
Observed topology/pathway and time window:
Verified latency milestones and lag metrics:
Missing features or version limitations:
Delay test and actual results:
Overhead/telemetry volume to monitor:
Temporary debug settings reverted:
```

Cleanly stop both lab processes after gathering sufficient evidence. Clean up only the topics/groups and configs owned by the lab according to environment procedures. Keep version records alongside results so the next upgrade has a baseline for comparison.

You have successfully instrumented the producer and consumer when you know the exact supported combination running, context connects the message path, and metrics are read with the right scope. Delivery, completion, and business state evidence still require independent verification; keeping this distinction lets you use Datadog to isolate failing or slow hops without equating a visible pathway with all work succeeding.