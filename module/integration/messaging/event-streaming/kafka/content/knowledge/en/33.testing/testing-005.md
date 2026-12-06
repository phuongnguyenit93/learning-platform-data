# Creating Dedicated Topics, Group IDs, and Data for Each Test Case

A Kafka test can pass in isolation yet fail when run in parallel with other tests. Often the root cause is not in the processing logic itself, but in shared state: two tests writing to the same topic, sharing a `group.id` and reading or committing each other's offsets, or reading leftover records from an earlier run.

For independent and repeatable tests, each test case needs clear data boundaries. Typically, you should create a **dedicated topic per test run or test case**, use a **dedicated consumer group ID**, and attach a **run ID/event ID** to every record. `client.id` and `transactional.id` must also be managed separately when tests measure metrics or execute transactions.

## 1. Three Layers of Isolation in Kafka Tests

Three types of identifiers solve three distinct problems:

| Component | What It Isolates | If Shared Across Tests |
|---|---|---|
| Topic name | Record log, partitions, retention, and topic configuration | Tests may read each other's data, clash on partitions/configs, or delete another test's data |
| `group.id` | Consumer group membership and committed offsets | Tests may split partitions, receive unexpected records, or resume from old offsets |
| `runId` / `eventId` in data | Identifying which test a record belongs to and detecting duplicates/missing events | Auditors cannot distinguish stale data, other tests' data, and redeliveries |

In addition:

- `client.id` identifies the client in logs/metrics and quotas; it does not create a new consumer group.
- `transactional.id` identifies a producer's transaction identity; it does not replace topic or `group.id` isolation.
- `key` determines partition routing per the partitioner; using unique or fixed keys depends on the test's objective.

Therefore, changing `client.id` does not isolate offsets. Changing `group.id` does not isolate records inside a topic. For truly independent tests, select the right identifier layer for each type of state.

## 2. Choosing Topic Scope: Suite, Run, or Test Case

There are three common strategies:

| Strategy | Usage | Advantages | Trade-offs |
|---|---|---|---|
| Suite-wide shared topic | One fixed topic for multiple tests; each filters records by run/event ID | Fewer topics, fast setup | Must filter data accurately; cleanup and parallel execution are complex |
| Dedicated topic per test run | One topic per suite run; test cases distinguish themselves via `testCaseId` | Isolation across runs, fewer topics | Tests in the same run must still partition/filter data |
| Dedicated topic per test case | Each test creates a new topic | Strong isolation, simple owner-based cleanup | Frequent topic creation/deletion, higher metadata churn and setup time |

For parallel integration tests, a dedicated topic per test case is usually easiest to reason about. For large suites or shared brokers, a dedicated topic per run with `testCaseId` filtering works well, provided tests do not accidentally read another case's data.

In tests using an ephemeral broker, creating a topic per test case is generally suitable because the entire broker is destroyed afterward. In a shared Kafka environment, balance topic count, retention duration, quotas, and metadata limits.

## 3. Naming Conventions for Test Topics

Test topics should have a dedicated prefix to distinguish them from business topics and make cleanup easy to scope. A practical convention is:

```text
it.<service>.<suite>.<run-id>.<case-id>
```

Examples:

```text
it.orders.producer.20261120a.send-success
it.orders.consumer.20261120a.offset-reset
it.orders.retry.20261120a.retry-after-timeout
```

If tests run in parallel across multiple workers, add a UUID or worker ID to prevent collisions:

```text
it.orders.consumer.run-a17f.worker-03.case-9c21
```

Naming rules:

- Use a fixed prefix such as `it.` or `test.` so cleanup can scope accurately.
- Names must be unique across processes, CI jobs, and concurrent runs.
- Sanitize input characters; do not pass arbitrary class/method names directly into topic names.
- Keep names short so they do not exceed Kafka's topic-name length limit.
- Never use real business topic names in tests if tests might delete or alter the config of those topics.
- Do not include sensitive information, tokens, or user data in topic names.

### Generating Unique Names in Java

```java
import java.util.UUID;

public final class TestNames {
    private TestNames() {}

    public static String newRunId() {
        return UUID.randomUUID().toString().replace("-", "");
    }

    public static String topic(String runId, String suite, String testCase) {
        String safeSuite = sanitize(suite);
        String safeCase = sanitize(testCase);
        return "it.orders." + safeSuite + "." + safeCase + "." + runId;
    }

    public static String groupId(String runId, String testCase) {
        return "it.orders." + sanitize(testCase) + ".group." + runId;
    }

    private static String sanitize(String value) {
        String safe = value.toLowerCase().replaceAll("[^a-z0-9._-]", "-");
        return safe.isBlank() ? "test" : safe;
    }
}
```

In large systems, generate one `runId` at the start of the test run and pass it to all helpers. This ties logs, topics, groups, and events back to one run. Each test case still keeps its own `caseId`; add UUIDs for resources that may be created concurrently or retried.

## 4. Creating Topics Explicitly with AdminClient

Do not rely on the broker auto-creating topics when a consumer or producer accesses a nonexistent name. Auto topic creation may create topics with default partition counts or replication factors unsuitable for the test, making tests dependent on broker configuration.

Use `AdminClient` to create topics with explicit settings:

```java
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewTopic;

import java.util.Map;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

public final class TestTopicAdmin {
    private final AdminClient admin;

    public TestTopicAdmin(String bootstrapServers) {
        Properties properties = new Properties();
        properties.put("bootstrap.servers", bootstrapServers);
        this.admin = AdminClient.create(properties);
    }

    public void create(String topic, int partitions, short replicationFactor)
            throws Exception {
        NewTopic definition = new NewTopic(topic, partitions, replicationFactor)
                .configs(Map.of(
                        "cleanup.policy", "delete",
                        "retention.ms", "3600000"));

        admin.createTopics(java.util.List.of(definition))
                .all()
                .get(30, TimeUnit.SECONDS);
    }

    public void close() {
        admin.close();
    }
}
```

This example intentionally lets `TopicExistsException` fail the test. If a topic already exists, the test might be reusing resources from an old run or generating insufficiently unique names. Do not catch and swallow all exceptions because that hides collisions and topic-creation permission errors.

### Choosing Partition Count and Replication Factor

| Environment | Partitions | Replication Factor | Goal |
|---|---:|---:|---|
| Single broker in local/CI tests | 1–3 | 1 | Testing logic, serialization, consumers, and offsets |
| Multi-broker test cluster | Per test case | 2 or 3 if enough brokers | Testing replication, ISR, and failover |
| Key-ordering tests | At least 1; can be multiple partitions | Per cluster | Verifying key routing and per-partition ordering |
| Consumer concurrency tests | Enough partitions for the consumers tested | Per cluster | Verifying assignment and parallelism |

The replication factor cannot exceed the number of available brokers for replica placement. A single broker cannot create an RF=3 topic. For durability tests requiring `acks=all` and `min.insync.replicas`, run on a cluster with enough brokers; do not fake production results by lowering RF in a single-broker test.

If you need to test total order across all records in a topic, use a single partition. If you want to test per-key ordering across multiple partitions, generate stable keys and verify that records with the same key land in the same partition. Kafka only guarantees ordering within each partition.

## 5. Verifying Topics After Creation

`createTopics().all().get()` confirms that the topic creation request completed per the Admin API response, but tests should still verify the expected layout if topics are created by a shared fixture.

```java
var descriptions = admin.describeTopics(java.util.List.of(topic))
        .allTopicNames()
        .get(30, TimeUnit.SECONDS);

var description = descriptions.get(topic);
if (description == null || description.partitions().size() != expectedPartitions) {
    throw new AssertionError("Unexpected topic partition layout: " + topic);
}
```

For tests verifying topic configuration, use `describeConfigs()` and check critical settings such as `cleanup.policy`, `retention.ms`, `min.insync.replicas`, and `max.message.bytes`. Do not assume defaults are identical across environments.

Topic creation and metadata propagation are asynchronous operations. Avoid long fixed `Thread.sleep()` waits for topics; use the Admin API or polling with a deadline and fail clearly on timeout.

## 6. Using a Dedicated Group ID per Consumer Test

Kafka stores committed offsets by consumer group and topic-partition. If two tests share the same `group.id`, they can become members of the same group, split partitions, and overwrite each other's committed offsets.

Example failure scenario:

```text
Test A: group.id = order-test
Test B: group.id = order-test

Topic: orders-test, partitions = 2

Consumer A and B may join the same group order-test,
receive different partitions, and no longer read the full record set.
```

For tests that need to read all records independently, each test must use a distinct group ID:

```text
it.orders.consumer.case-a.group.7d...
it.orders.consumer.case-b.group.2f...
```

### Test Consumer Configuration

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
props.put(ConsumerConfig.GROUP_ID_CONFIG, uniqueGroupId);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
```

`auto.offset.reset=earliest` applies only when a group has no valid committed offset for a partition. If a `group.id` is reused, the consumer may resume from the old committed offset; changing `auto.offset.reset` does not delete already-committed offsets. Thus, a unique group ID is the simplest way for every test to start from a fresh offset state.

For transaction tests, add:

```java
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

Use `read_committed` only when the test is verifying transaction visibility. For default tests, the isolation choice should match the semantics under test; do not inadvertently hide aborted records or diverge from production consumer behavior.

## 7. Distinguishing Group ID, Client ID, and Transactional ID

| ID | Example | Scope of Impact | Must Be Unique per Test? |
|---|---|---|---|
| `group.id` | `it.orders.group.<run>` | Consumer group membership and committed offsets | Yes, when tests need independent offsets |
| `client.id` | `it-orders-consumer-<run>` | Logs, metrics, quotas, and client identification | Recommended for traceability |
| `transactional.id` | `it-orders-producer-<run>` | Producer transaction identity and fencing | Yes, when multiple transactional producers run concurrently |
| Topic name | `it.orders.<run>.<case>` | Record log, partitions, and topic configs | Yes, when independent logs are needed |
| Event ID | `run-123:case-a:0001` | Identifies a single event in data | Yes, for auditing and deduplication |

Do not reuse a fixed `transactional.id` across concurrent producer tests: initializing a producer with the same transactional ID will fence the earlier producer. If a test intentionally verifies fencing, share the ID deliberately and isolate it from other tests.

## 8. Attaching Run ID and Event ID to Each Record

Even with dedicated topics, records should carry metadata for debugging and auditing:

```json
{
  "runId": "run-7d12c9",
  "testCaseId": "consumer-replay",
  "eventId": "run-7d12c9:consumer-replay:000042",
  "key": "order-1001",
  "sequence": 42,
  "createdAtEpochMs": 1795178165000,
  "payload": {
    "status": "PAID"
  }
}
```

Include:

- `runId`: correlates logs, topics, groups, and reports of a single run.
- `testCaseId`: distinguishes test cases when a topic is shared across a suite.
- `eventId`: unique identifier to detect duplicates, missing events, and redeliveries.
- `key`: entity used for partition routing.
- `sequence`: verifies ordering within a key if business rules require it.
- `createdAt`: measures event age or end-to-end latency when clocks are synchronized.

Do not generate random keys if the test verifies per-key ordering. Use a fixed key across the entire sequence for that entity; if testing partition distribution, construct a key set with a known distribution.

You can place `runId` and `testCaseId` in Kafka headers instead of the payload if you do not want to modify the business schema. However, auditors and consumer tests must follow the exact same convention; do not let each test invent different header names.

## 9. Producer Tests Sending Reconcilable Data

Producer fixtures should send records and wait for acknowledgement before consumer assertions begin. That prevents tests from confusing an unfinished producer send with consumer record loss.

```java
Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.CLIENT_ID_CONFIG, uniqueClientId);

try (KafkaProducer<String, String> producer = new KafkaProducer<>(producerProps)) {
    for (int sequence = 1; sequence <= 3; sequence++) {
        String eventId = runId + ":" + testCaseId + ":" + sequence;
        String value = "{\"runId\":\"" + runId + "\","
                + "\"testCaseId\":\"" + testCaseId + "\","
                + "\"eventId\":\"" + eventId + "\","
                + "\"sequence\":" + sequence + "}";

        producer.send(new ProducerRecord<>(topic, "order-1001", value)).get();
    }
    producer.flush();
}
```

In production code, use a JSON serializer or object mapper instead of concatenating JSON strings. The example above merely illustrates attaching IDs and awaiting send results. If a test measures async throughput, send asynchronously with bounded in-flight requests and wait for all callbacks/futures before auditing.

## 10. Consumer Tests Reading Only Their Own Data

With a dedicated topic and group ID, a consumer can read from the beginning using `auto.offset.reset=earliest`. Set a deadline instead of an infinite loop:

```java
Map<String, Integer> receivedCounts = new HashMap<>();
Set<String> expectedEventIds = Set.of("run-1:case-a:1", "run-1:case-a:2", "run-1:case-a:3");
int expectedCount = expectedEventIds.size();
long deadline = System.nanoTime() + Duration.ofSeconds(10).toNanos();

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(consumerProps)) {
    consumer.subscribe(List.of(topic));

    while (receivedCounts.values().stream().mapToInt(Integer::intValue).sum() < expectedCount
            && System.nanoTime() < deadline) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(200));

        for (ConsumerRecord<String, String> record : records) {
            receivedCounts.merge(extractEventId(record.value()), 1, Integer::sum);
        }
    }
}

int receivedTotal = receivedCounts.values().stream()
        .mapToInt(Integer::intValue)
        .sum();
boolean hasDuplicate = receivedCounts.values().stream().anyMatch(count -> count > 1);

if (receivedTotal != expectedCount
        || !receivedCounts.keySet().equals(expectedEventIds)
        || hasDuplicate) {
    throw new AssertionError("Expected " + expectedCount + " unique events, received "
            + receivedTotal + " records and " + receivedCounts.size() + " unique IDs");
}
```

This is a condensed example; `expectedEventIds` must be generated from the test's own fixture, and `extractEventId()` must parse payloads according to the test schema. Comparing ID sets detects both missing and unexpected IDs; counters detect duplicates. When verifying offset commits, read back committed offsets via the Admin API or restart a consumer with the same group in a dedicated test.

A new consumer group takes time to join and receive partition assignments. The initial `poll()` may only execute join/rebalance without returning records; a deadline-bounded loop handles this. Do not use a fixed `Thread.sleep()` to guess when assignment has finished.

## 11. Dedicated Data per Test Type

| Test Type | Topic | Group ID | Data/Key Strategy |
|---|---|---|---|
| Producer send/serialization | Dedicated topic for the test | Not needed unless consuming | Unique event IDs, test-defined keys |
| Consumer deserialization | Dedicated topic | Dedicated group | Payloads covering schemas/edge cases |
| Offset reset/replay | Dedicated topic | Fresh group per scenario | Send first, then create consumer group and verify `earliest`/`latest` |
| Consumer group rebalance | Dedicated topic, enough partitions | One group shared intentionally among members in that scenario | Members belong to one scenario; never shared with other tests |
| Per-key ordering | Dedicated topic | Dedicated group | Same key, monotonically increasing sequence |
| Transaction visibility | Dedicated topic | Dedicated group with `read_committed` | Includes both committed and aborted transactions in the test |
| Retry/DLT | Dedicated main, retry, and DLT topics | Dedicated group | End-to-end event ID to trace retries/duplicates |
| Replication/failover | Topic on multi-broker test cluster | Dedicated group if consuming | Record IDs and offsets before/after failure |

One important exception: rebalance tests require multiple consumer members to join **the same group** to verify partition assignment. In that scenario, those members intentionally share `group.id`; isolation is achieved by giving the entire scenario its own dedicated group and topic, rather than giving each member a separate group.

## 12. Isolating Data When Running Tests in Parallel

When JUnit/Gradle/Maven executes tests in parallel or CI spawns multiple jobs, resource names must contain a unique identifier at the run/job/worker/test level.

Example:

```text
it.orders.run-7d12.worker-1.producer-send
it.orders.run-7d12.worker-1.consumer-read
it.orders.run-9a31.worker-2.consumer-read
```

Principles:

- Generate `runId` once per JVM or CI job.
- Generate `caseId` per test method/scenario.
- If tests run concurrently in the same JVM, include a UUID or worker index in created resources.
- Never share `KafkaConsumer` or `KafkaProducer` across tests unless lifecycles are synchronized.
- Each test cleans up only the resources it owns.
- If using a suite-wide topic, every record must carry `testCaseId` and consumers must filter strictly; do not rely solely on timestamps.

## 13. Safe Cleanup of Topics and Consumer Groups

Topics and consumer groups are broker-side resources and do not vanish when the test process exits. Explicit cleanup or an ephemeral broker is required.

### Ownership-Based Cleanup

A test may only delete topics it created itself within the dedicated test namespace. Never delete by broad patterns like `orders.*` or `.*test.*` on a shared cluster.

Example:

```java
admin.deleteTopics(List.of(ownedTopic))
        .all()
        .get(30, TimeUnit.SECONDS);
```

`deleteTopics()` completes per the Admin API response; physical segment deletion may proceed asynchronously. The broker must allow topic deletion (`delete.topic.enable=true`). Do not immediately reuse a just-deleted topic name; generate a fresh name for the next test to avoid metadata/cleanup race conditions.

### Deleting Consumer Groups

Only delete a group after all consumer members have closed and the group is no longer active:

```java
admin.deleteConsumerGroups(List.of(ownedGroupId))
        .all()
        .get(30, TimeUnit.SECONDS);
```

If the group still has active members, the broker may return a non-empty-group error or incomplete deletion. Close consumers in `finally`/try-with-resources before group cleanup. If a test does not need immediate group deletion, unique group IDs and `__consumer_offsets` retention may suffice; avoid introducing unnecessary cleanup races.

### Cleanup Order

1. Stop producers and wait for callbacks/futures to finish.
2. Close consumers so they leave the group.
3. Wait for test assertions/audits to finish.
4. Delete consumer groups if the test owns them and immediate cleanup is needed.
5. Delete topics if the test owns them and the broker allows deletion.
6. Close AdminClient and remaining resources.

If a test fails, save the run ID, topic name, group ID, and event IDs in the report before cleanup so it remains investigable. You may keep resources briefly on CI failures, but have a dedicated TTL/cleanup job so the test cluster does not fill up.

## 14. Using Ephemeral Kafka Brokers with Testcontainers

For integration tests, an ephemeral broker prevents tests from depending on topics, group offsets, or data from a shared developer/CI cluster. Each test suite or test class can start a Kafka container, create dedicated topics/groups, and destroy the container afterward.

Example JUnit/Testcontainers structure (API imports and image tags depend on the Testcontainers version pinned by the project):

```java
@Testcontainers
class OrderConsumerIT {

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @Test
    void consumesOnlyEventsFromThisCase() throws Exception {
        String runId = UUID.randomUUID().toString();
        String topic = "it.orders." + runId.replace("-", "");
        String groupId = "it.orders.group." + runId;

        // Create topic, producer, and consumer using kafka.getBootstrapServers().
        // Clean up or let the container be destroyed after the test class.
    }
}
```

A dedicated container provides stronger broker-state isolation, though starting a container per test method can be slow. You can share one container per test class/suite while still creating dedicated topic/group IDs per test case. For multi-broker, replication, or failover tests, spin up a multi-broker topology rather than a single container.

Even with an embedded broker or shared broker, the same principles of dedicated topics, groups, and data apply. An ephemeral broker does not replace proper test parallelism and resource lifecycle management.

## 15. Common Isolation Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Test reads records from a previous run | Shared topic or group with stale committed offsets | Create fresh topic/group; attach run ID to records |
| Two tests each receive only part of the records | Shared `group.id` subscribed to the same topic | Use separate groups; share a group only in intentional rebalance tests |
| Consumer misses already-sent records | `auto.offset.reset=latest`, group already has offsets, or consumer started after data | Use a fresh group and proper reset policy; inspect actual offsets |
| Test passes alone but fails in parallel | Topic/group/client/transactional ID collision | Add run/worker/case ID to resources |
| Topic already exists when test starts | Non-unique name or incomplete prior cleanup | Fail clearly, generate fresh suffix, check ownership |
| Test times out waiting for consumer | Consumer unassigned, producer unacked, or topic unready | Poll with deadline, await send future, inspect partition metadata |
| Rebalance test does not trigger rebalance | Each consumer uses a different group ID | All members in the scenario share one scenario-specific group ID |
| Wrong topic deleted | Overbroad prefix cleanup or colliding namespace | Delete only exact topics owned by the test |
| Transaction test gets producer-fenced | Multiple producers share the same `transactional.id` | Use unique transactional IDs except in intentional fencing tests |
| Test affected by default topic configs | Relies on auto-create or broker defaults | Create topics explicitly and verify configuration |

## 16. Standardizing a Shared Test Suite Fixture

A fixture can standardize these steps:

1. Generate `runId` and `testCaseId`.
2. Generate topic names, group IDs, and client IDs per convention.
3. Use AdminClient to create topics with partition/RF/configs matching the test broker.
4. Describe topics and confirm partition count/configs.
5. Create producers/consumers with dedicated IDs; disable auto-commit when tests control offsets.
6. Produce test data with `runId`, `eventId`, `testCaseId`, and sequence.
7. Wait for producer acknowledgements before running data-dependent assertions.
8. Poll consumers with a deadline; verify event IDs, counts, keys, partitions, and sequences.
9. Read committed offsets if the scenario tests commits/replay.
10. Close clients and clean up only resources owned by the fixture.

A fixture must never automatically delete every topic with a test prefix on the cluster. It should manage only the list of resources created within that exact run. If a fixture is shared across test classes, ownership and lifecycle must be explicit so one class does not delete a topic another class is still using.

## 17. Pre-Run Checklist for Kafka Integration Tests

- [ ] Every test run has a unique `runId`.
- [ ] Topics use a test namespace and never collide with business topics.
- [ ] Decide between per-run or per-test-case topics.
- [ ] Topics are created explicitly with environment-appropriate partitions/RF/configs.
- [ ] Tests verify topic metadata after creation.
- [ ] Dedicated consumer group IDs are used for each scenario needing independent offsets.
- [ ] Consumer members share a group ID only when testing group coordination/rebalances.
- [ ] `auto.offset.reset` is chosen deliberately; never confuse it with resetting committed offsets.
- [ ] `client.id` aids tracing; `transactional.id` does not collide under parallel runs.
- [ ] Records carry run ID, test case ID, and event ID for auditing.
- [ ] Keys/sequences reflect the partitioning/ordering goal of the test.
- [ ] Producer sends are acknowledged before data-dependent assertions.
- [ ] Consumer polling uses a deadline and explicitly checks assignments/record counts.
- [ ] Cleanup deletes only topics/groups owned by the test.
- [ ] Ephemeral or shared brokers are chosen appropriately for the test type.
- [ ] On failure, reports retain topic/group/run IDs for investigation.

## References

- [Apache Kafka Admin API](https://kafka.apache.org/documentation/#adminapi)
- [Apache Kafka Consumer Configs — `group.id`, `auto.offset.reset`, `enable.auto.commit`](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka Topic Configs](https://kafka.apache.org/documentation/#topicconfigs)
- [Testcontainers for Apache Kafka](https://java.testcontainers.org/modules/kafka/)

Independent Kafka testing requires isolating topic logs, consumer group offsets, and record data. Separate topic names prevent tests from writing/reading across each other; separate `group.id`s prevent shared committed offsets and membership; `runId`/`eventId` trace data and reveal duplicates. When resources are created explicitly, verified after setup, and cleaned up by ownership, tests can run concurrently and repeatably with minimal dependence on leftover broker state.