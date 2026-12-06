# Organizing Kafka Tests in CI and Cleaning Up Resources Reliably

Kafka tests in CI commonly fail for two root reasons: unisolated environments and resources not reclaimed properly according to lifecycle. Two jobs creating the same topic `orders-test`, two consumers sharing `group.id`, or a test leaving a running consumer behind can cause another test to read wrong records, receive no partitions, or fail to delete topics.

A reliable pipeline treats Kafka resources as owned entities with explicit lifetimes. Prefer ephemeral per-job brokers, namespace topics/groups/transactions by run and shard, wait for readiness with finite timeouts, close clients before cleanup, and delete only resources created by that exact job.

## 1. Goals of Kafka Testing in CI

CI answers different questions at each tier:

| Tier | Objective | Suitable Environment |
|---|---|---|
| Compile/unit | Verify business logic, mapping, validation, and error branches | No broker required |
| Kafka adapter integration | Verify producer/consumer, serializers, commits, and listeners | Single ephemeral broker |
| Contract/integration | Verify schemas, topic configs, retry/DLT, and consumer groups | Ephemeral broker plus needed dependencies |
| Cluster/system | Verify replication, ISR, failover, KRaft quorum, ACLs, and quotas | Multi-broker/controller cluster |
| Performance | Measure throughput, latency, and resources under load | Dedicated benchmark environment |

Do not run every test against a multi-broker cluster on every commit if most tests only check adapter logic. Conversely, never use a single broker to claim RF, ISR, or leader failover works properly.

A well-structured pipeline keeps unit tests fast, runs broker-backed integration tests in a dedicated stage, and reserves cluster/system tests for scheduled runs or matching high-risk changes.

## 2. Choosing a Kafka Environment Model for CI

There are three common models:

| Model | How It Works | Advantages | Limitations |
|---|---|---|---|
| Ephemeral broker per job | Each CI job starts its own Kafka container | Strong isolation; cleanup follows container lifecycle | Startup time and resource overhead |
| Ephemeral broker per test suite | One container serves a suite/class | Fewer startups while keeping short lifetimes | Requires per-case namespaces and state management |
| Shared broker across jobs | Multiple jobs connect to one CI cluster | Saves cluster resources | Requires strict name isolation, ACLs, quotas, and exact cleanup |

### Prefer Ephemeral Brokers

For most integration tests, a dedicated Kafka container per job or suite is easiest to control. Once tests finish, the container and its data directory are destroyed; topics, group offsets, and transaction state never leak into the next job.

A single-node ephemeral broker is suited for testing:

- Producer/consumer APIs and serialization.
- Basic consumer groups.
- Offset commits and retry topics at integration level.
- Transaction APIs against a real broker, when supported by image/config.
- Topic creation and topic-level configuration.

It is insufficient to prove replication factors greater than one, multi-broker ISR shrink/expand, leader failover, rack awareness, or controller quorum failures. Those require a multi-broker/controller cluster built specifically for system tests.

## 3. Organizing Pipeline Stages

~~~mermaid
flowchart TD
    A["Checkout + resolve dependencies"] --> B["Compile + static checks"]
    B --> C["Unit tests - no broker"]
    C --> D["Start ephemeral Kafka"]
    D --> E["Kafka adapter integration tests"]
    E --> F["Collect logs + test reports"]
    F --> G["Close clients + cleanup"]
    G --> H["Destroy container/network/volume"]
    H --> I["Publish CI result"]
~~~

Pipeline organization principles:

1. Run compilation and unit tests first so fast failures do not wait on a broker.
2. Start Kafka only when the integration stage begins.
3. Use a Kafka image pinned to an explicit version—never use the `latest` tag.
4. Check broker readiness before executing tests.
5. Create dedicated namespaces per run/shard/test case.
6. Collect logs before destroying containers.
7. Close producers, consumers, AdminClient, and executors before cleanup.
8. Destroy containers/networks/volumes even when tests fail or jobs are canceled.

Never let the integration stage depend on a long-lived CI broker with unknown state, version, or leftover data.

## 4. Starting Kafka with Testcontainers

Testcontainers can start Kafka containers from JUnit. Supported APIs/packages and images vary across Testcontainers versions; use the module and examples matching the version pinned in your build. The example below illustrates lifecycle management with the modern Kafka module:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class OrderKafkaIntegrationTest {
    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:PINNED_VERSION")
        );

    @Test
    void publishesAndConsumesOrder() {
        String bootstrapServers = kafka.getBootstrapServers();
        // Create producer/consumer using the container's bootstrapServers.
        // Run end-to-end assertions and then close clients.
    }
}
~~~

`@Container static` typically starts one container shared across tests in that class. If inter-class isolation is needed, use an instance container per class or a suite fixture with dedicated namespaces. Never share one static broker across an entire test run unless tests explicitly isolate topics and groups.

Some Testcontainers versions use different package/class names or module artifacts. Keep Testcontainers and its Kafka module on the same version, pin the Kafka image, and verify image compatibility with that version's `KafkaContainer` class.

### Dependency Configuration

Declare test dependencies with aligned versions:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.testcontainers:junit-jupiter:<testcontainers-version>")
    testImplementation("org.testcontainers:kafka:<testcontainers-version>")
}
~~~

Kafka integration artifact/module names may differ across Testcontainers major versions. Use a BOM or version catalog so the Kafka module and JUnit extension never drift in version.

### Disable Container Reuse in Shared CI

Container reuse speeds up repeated local developer runs, yet persists state between runs. In CI, prefer fresh per-job containers with reuse disabled so topics, group offsets, or transactional IDs from prior jobs never affect later jobs.

If forced to use a long-lived broker, treat it as a shared service: enforce namespaces, credentials, quotas, scheduled cleanup jobs, and explicit ownership controls.

## 5. Dedicated Namespaces per Job and Shard

Topic, consumer group, and transactional ID names must be unique across concurrently executing jobs.

A namespace can combine the CI run/build ID, job name or matrix shard, test suite/case ID, and a short random suffix to avoid collisions if runners recycle IDs.

Example:

~~~text
run: build-8421
shard: integration-2
suite: order-flow

topic: ci-build-8421-integration-2-order-flow-orders
group: ci-build-8421-integration-2-order-flow-consumer
transactional.id: ci-build-8421-integration-2-order-flow-producer
~~~

Kafka topic names have length limits and allowed character sets. Naming helpers should sanitize characters, bound length, and avoid names consisting solely of dots or underscores. Do not dump full long UUIDs or unsanitized branch names into every resource name.

Java example:

~~~java
public final class CiResourceNames {
    private final String prefix;

    public CiResourceNames(String runId, String shard, String suite) {
        this.prefix = sanitize("ci-" + runId + "-" + shard + "-" + suite);
    }

    public String topic(String logicalName) {
        return fit(prefix + "-" + sanitize(logicalName));
    }

    public String groupId(String logicalName) {
        return fit(prefix + "-group-" + sanitize(logicalName));
    }

    public String transactionalId(String logicalName) {
        return fit(prefix + "-tx-" + sanitize(logicalName));
    }

    private static String sanitize(String value) {
        return value.toLowerCase(Locale.ROOT)
            .replaceAll("[^a-z0-9._-]", "-")
            .replaceAll("-+", "-");
    }

    private static String fit(String value) {
        return value.length() <= 180
            ? value
            : value.substring(0, 180);
    }
}
~~~

This helper illustrates the principle. Real implementations should handle blank strings, separator-only names, suffix collisions, and naming limits enforced by your Kafka version.

### Distinguishing ID Types

| ID | Meaning | Unique Per |
|---|---|---|
| `topic` | Record storage log | Test run/shard/case |
| `group.id` | Consumer group identity | Independent consumer group |
| `transactional.id` | Transactional producer identity and fencing scope | Isolated producer instance |
| `client.id` | Client identification in logs/metrics | Client instance or role |
| `eventId` | Business event identifier | Fixture/test case |

Changing `client.id` does not isolate consumer groups. Changing `group.id` does not isolate transactional producers. Provision each ID type for its exact purpose.

## 6. Isolating Test Data

Dedicated topics are the first isolation layer; event fixtures must also be isolated. Two tests sharing a topic can still read each other's records if they share keys, groups, or overly broad assertions.

Best practices:

- Attach `runId`, `testCaseId`, and `eventId` to payloads/headers.
- Namespace keys so they never collide with other fixtures.
- Give each test case its own consumer group ID.
- Create topics with partition counts and configs matching test goals.
- Use short retention or cleanup policies appropriate for ephemeral environments.
- Assert only on events belonging to the current test.
- Avoid sharing a common business topic on a shared CI cluster without an ownership registry.

Header example:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>(topic, "order-" + testCaseId, payload);
record.headers().add(
    "ci-run-id",
    runId.getBytes(StandardCharsets.UTF_8)
);
record.headers().add(
    "test-case-id",
    testCaseId.getBytes(StandardCharsets.UTF_8)
);
~~~

Never rely on current timestamps as unique identifiers. Multiple tests can start within the same millisecond; combine CI IDs with UUIDs or monotonic sequences instead.

## 7. Explicit Topic Creation and Readiness Checks

Never rely on auto topic creation when tests require deterministic partition counts or configs. Create topics via `AdminClient` and wait for completion:

~~~java
NewTopic topic = new NewTopic(topicName, 1, (short) 1);
admin.createTopics(List.of(topic))
    .all()
    .get(10, TimeUnit.SECONDS);
~~~

After creation, call `describeTopics()` to verify partition counts and replica assignments before running producers/consumers. For topics requiring specific settings, check `describeConfigs()` rather than assuming broker defaults match.

### Readiness Means More Than an Open Port

A container may open its port before the broker is ready to serve every request. Use a timeout-bounded readiness probe:

1. Wait for container health/listening via Testcontainers' wait mechanism.
2. Create an `AdminClient` using the dynamically assigned bootstrap servers.
3. Call `describeCluster()` and confirm brokers/nodes are present.
4. Create a small test topic or describe the created topic.
5. Start tests only after metadata requests succeed.

Every wait step must have a deadline and an error message detailing the endpoint, broker logs, and awaited operation. Never use infinite loops or fixed `Thread.sleep()` calls to guess when a broker is ready.

## 8. Managing Client Lifecycles

Resource cleanup must follow dependency order. Active producers/consumers can hold open sockets, group memberships, or open transactions; never delete topics before closing clients.

Typical teardown order:

1. Stop accepting new work and halt poll loops.
2. Wait for in-flight handlers/workers to finish within a finite timeout.
3. Commit/abort transactions per test outcome.
4. Close consumers so they leave the group.
5. Flush and close producers.
6. Close `AdminClient`.
7. Shut down test-created executors/schedulers.
8. Delete test-owned topics/groups if using a shared broker.
9. Destroy containers/networks/volumes if using an ephemeral broker.

Example using try-with-resources:

~~~java
try (Admin admin = Admin.create(adminConfig);
     KafkaProducer<String, String> producer =
         new KafkaProducer<>(producerConfig);
     KafkaConsumer<String, String> consumer =
         new KafkaConsumer<>(consumerConfig)) {

    // Create topic, run test, and verify records.
}
~~~

In practice, producers and consumers often need explicit closing order to guarantee the consumer loop stopped and the producer flushed cleanly. Use fixtures or try/finally when order matters; never assume arbitrary multi-resource close ordering suits the application.

### Use Timeouts When Closing

Consumers expose `close(Duration)` to cap time waiting for group leave/cleanup. If the application runs a dedicated polling thread, stop that thread before calling `close`. Producers also support `close(Duration)` to bound flushing pending sends. Log close timeouts instead of hanging the pipeline indefinitely.

## 9. Topic Cleanup with AdminClient

On shared CI brokers, delete only topics created by the current test. Track resource names at creation time rather than scanning the cluster and deleting every topic ending in `-test`.

~~~java
Set<String> ownedTopics = new HashSet<>();

String topicName = names.topic("orders");
admin.createTopics(List.of(new NewTopic(topicName, 1, (short) 1)))
    .all()
    .get(10, TimeUnit.SECONDS);
ownedTopics.add(topicName);

// After producers/consumers have closed:
admin.deleteTopics(ownedTopics)
    .all()
    .get(30, TimeUnit.SECONDS);
~~~

Topic deletion is asynchronous in the cluster. Future completion reflects the request response, though full metadata propagation/deletion in some environments can take longer. If a subsequent test must verify the topic is gone, poll `listTopics()`/`describeTopics()` with a deadline instead of a fixed sleep.

When a broker runs in a job-scoped container, you usually do not need to delete individual topics before stopping the container; destroying the container and data volume cleans all state faster with fewer races. Still close clients before stopping the container so logs and teardown errors remain clear.

### Never Delete Internal Topics

Keep system topics out of cleanup lists:

- `__consumer_offsets`
- `__transaction_state`
- Kafka Connect internal topics.
- Changelog/repartition topics managed by Kafka Streams if the test does not own that lifecycle.

Delete internal topics only in specialized tests running an isolated cluster with an explicit teardown design. In normal tests, let the broker/container discard them.

## 10. Consumer Group and Offset Cleanup

Consumer groups can persist after consumers close because metadata and offsets reside on the broker. On a shared broker where groups must be deleted, confirm all members have left first.

~~~java
consumer.close(Duration.ofSeconds(5));

admin.deleteConsumerGroups(List.of(groupId))
    .all()
    .get(20, TimeUnit.SECONDS);
~~~

If the group still has active members, the broker may reject deletion. If group deletion is incomplete or the coordinator is transitioning, inspect specific errors and retry within a deadline. Never retry deletion infinitely.

For ephemeral brokers, destroying the broker is the most reliable group-state cleanup. For shared brokers, delete only group IDs tracked in the test run's ownership registry. Never delete groups by broad prefixes that might match parallel jobs.

Consumer group offset cleanup and topic deletion are distinct operations. Deleting a topic does not manage groups; deleting a group does not delete topics. Track both resource types when a test creates both.

## 11. Transactional ID and Producer State Cleanup

Transactional IDs do not have a delete API like topics. Producers must call `close()` and complete transactions along commit/abort paths. When a new producer instance initializes with the same transactional ID, Kafka can fence the older producer; while tests may verify fencing explicitly, it must never happen accidentally from two jobs sharing an ID.

In CI:

- Generate dedicated transactional IDs per test run/shard/producer role.
- Never reuse transactional IDs across parallel tests.
- Close producers in teardown.
- Never treat fencing as a routine cleanup mechanism.
- In dedicated fencing tests, control both producer instances explicitly and assert the old producer gets fenced.

With ephemeral brokers, transaction metadata vanishes with the broker. With shared brokers, avoid attempting to delete `__transaction_state` or manipulate internal state to reset producers.

## 12. Ownership-Based Resource Management Fixture

A fixture should know exactly which resources it created. You can build a registry:

~~~java
public final class KafkaTestResources implements AutoCloseable {
    private final Admin admin;
    private final Set<String> topics = new LinkedHashSet<>();
    private final Set<String> groups = new LinkedHashSet<>();
    private final List<AutoCloseable> clients = new ArrayList<>();

    public KafkaTestResources(Admin admin) {
        this.admin = admin;
    }

    public void ownTopic(String topic) {
        topics.add(topic);
    }

    public void ownGroup(String groupId) {
        groups.add(groupId);
    }

    public void ownClient(AutoCloseable client) {
        clients.add(client);
    }

    @Override
    public void close() throws Exception {
        Exception failure = null;
        for (int i = clients.size() - 1; i >= 0; i--) {
            try {
                clients.get(i).close();
            } catch (Exception e) {
                if (failure == null) failure = e;
                else failure.addSuppressed(e);
            }
        }
        try {
            if (!groups.isEmpty()) {
                admin.deleteConsumerGroups(groups).all().get(20, TimeUnit.SECONDS);
            }
        } catch (Exception e) {
            if (failure == null) failure = e;
            else failure.addSuppressed(e);
        }
        try {
            if (!topics.isEmpty()) {
                admin.deleteTopics(topics).all().get(30, TimeUnit.SECONDS);
            }
        } catch (Exception e) {
            if (failure == null) failure = e;
            else failure.addSuppressed(e);
        }
        try {
            admin.close();
        } catch (Exception e) {
            if (failure == null) failure = e;
            else failure.addSuppressed(e);
        }
        if (failure != null) throw failure;
    }
}
~~~

This skeleton illustrates ownership rather than being a universal fixture for every project. In a real implementation:

- In this skeleton, the fixture takes ownership of the passed `AdminClient` and closes it after cleanup; if a parent fixture retains ownership, remove the `admin.close()` block or separate `AdminClient` to avoid double-closing.
- Never register `AdminClient` via `ownClient()` in this skeleton because the fixture needs it open until groups and topics are deleted.
- Consumers must close before deleting groups.
- If closing one client fails, still attempt to clean up remaining independent resources; do not abort all cleanup because of one client error.
- If group deletion fails, still attempt topic deletion and closing `AdminClient`; collect extra errors so teardown reports all causes.
- Cleanup errors must never mask the original test exception. Use suppressed exceptions or attach cleanup failures to the test report.
- With ephemeral brokers, skip deleting individual groups/topics if the container will be destroyed; keep the fixture purely to close clients.

Another option is a JUnit Jupiter `Extension` managing resources per class/method lifecycle. Either way, ownership must be clear and teardown must run in `finally` or framework callbacks.

## 13. Cleaning Up Resources on Test Failure or CI Cancellation

`AfterEach`/`AfterAll` and `AutoCloseable` handle most assertion/runtime failures, yet do not guarantee JVM teardown runs when a process is killed, a runner loses power, or CI force-cancels a container.

Therefore, implement two cleanup layers:

**In-process test cleanup**

- Use try-with-resources or JUnit extensions.
- Enforce finite timeouts on polls, closes, deletes, and executor shutdowns.
- Record resource ownership immediately after successful creation.
- Use Testcontainers teardown hooks to destroy containers.

**CI runner-level cleanup**

- Tag every container/network/volume with labels or names identifying the run ID.
- Runner teardown destroys only resources belonging to the finished job.
- Self-hosted runners run a scheduled janitor to reap expired resources by label/owner.
- The janitor never deletes resources with an active lease/heartbeat.
- Archive logs and test reports before deleting containers.

Never run `docker system prune -a` or wipe all containers/volumes on a shared self-hosted runner. That can destroy other jobs' environments or shared services. Clean only resources carrying owner labels whose leases have expired.

## 14. Parallel CI and Matrix Builds

CI often runs multiple concurrent jobs across Kafka versions, modules, or test shards. Isolation must account for the whole matrix, not just one job. If adding Java versions to the matrix, pull `java-version` in the setup step from the matrix itself.

GitHub Actions example:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    shard: ["unit", "kafka-integration"]

steps:
  - name: Checkout
    uses: actions/checkout@v4
  - name: Set up Java
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"
  - name: Run unit tests
    if: matrix.shard == 'unit'
    run: ./gradlew test
  - name: Run Kafka integration tests
    if: matrix.shard == 'kafka-integration'
    run: ./gradlew kafkaIntegrationTest
    env:
      CI_RUN_ID: ${{ github.run_id }}
      CI_RUN_ATTEMPT: ${{ github.run_attempt }}
      CI_JOB_ID: ${{ github.job }}
      CI_SHARD: ${{ matrix.shard }}
~~~

This GitHub Actions example pins Java 21; adjust action versions and Gradle tasks per repository. Run ID, attempt, job, and shard come from workflow context so namespaces are never hardcoded. If you add Java versions to the matrix, pass the matrix value into the setup step.

Rules for parallel tests:

- Each job gets its own Kafka container, or its own namespace on a shared broker.
- Each parallel test case gets its own topic, group, and event IDs.
- Never share static mutable fixtures across parallel test classes.
- Never assume test ordering or that a prior test cleaned up successfully.
- Never share one transactional ID across threads/jobs.
- Never let Job A's cleanup delete Job B's resources.

### When to Share One Container Within the Same JVM?

One Kafka container can be shared across a test suite to save startup time if tests create dedicated topics/groups, have no order dependencies, close clients after every case, never mutate broker-wide configs, and limit concurrency appropriately.

If a test alters broker configs, simulates broker failures, or shares internal state, give that test its own dedicated container or cluster.

## 15. Waiting on Asynchronous Conditions with Deadlines

Producer sends, consumer polls, group assignments, topic creation, and topic deletion all have asynchronous parts. Tests must await meaningful conditions with timeouts and log diagnostics on expiration.

~~~java
long deadline = System.nanoTime() + Duration.ofSeconds(10).toNanos();
ConsumerRecord<String, String> received = null;

while (System.nanoTime() < deadline && received == null) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(200));
    for (ConsumerRecord<String, String> record : records) {
        if (expectedEventId.equals(record.key())) {
            received = record;
            break;
        }
    }
}

assertNotNull(received, "Timed out waiting for expected event");
~~~

This illustrates deadline-bounded polling; in larger suites, use Awaitility or shared helpers to avoid boilerplate. Timeouts should be generous enough for CI yet short enough not to hide bugs. On timeout, report topic, group ID, expected event ID, and consumer assignment/position if retrievable.

Never use `Thread.sleep(5000)` to wait for brokers, groups, or records. Sleeping does not prove conditions occurred; it only slows suites down while remaining flaky under heavy CI load.

## 16. Retries and Failure Classification in Pipelines

Not every test failure should be retried. Classify failures:

| Failure Type | Example | Action |
|---|---|---|
| Assertion/product defect | Wrong payload, lost event, wrong offset | Fail immediately; never retry to mask bugs |
| Test isolation defect | Topic/group collision, data from another test | Fix naming/ownership |
| Readiness/infrastructure | Slow Docker daemon, image pull timeout | Can apply bounded setup retry |
| Resource exhaustion | Runner out of memory/disk or container OOM | Fail and save diagnostics; adjust capacity |
| Kafka behavior regression | Broken rebalance, transaction, or replication | Fail; retain logs and reproduce |
| Flaky timing | Timeout from improper wait condition | Fix synchronization; retry only to gather temporary evidence |

If test retries are enabled, report first-run failures and retry counts. Never turn a test that passes only on retry into silent green status without tracking flake rates.

## 17. Collecting Diagnostics Before Cleanup

When a test fails, capture diagnostics before containers/networks are destroyed:

- JUnit XML/test reports and stack traces.
- Kafka broker logs and container exit codes.
- Testcontainers startup logs and image/version.
- Broker metadata: cluster ID, broker list, topics/partitions/leaders/ISR.
- Consumer group state, assignments, and lag if queryable.
- Connector/task logs if testing Connect.
- Streams task/restore logs if testing Kafka Streams.
- Thread dumps if tests hang.
- Runner Docker resource usage and free disk space.

Example logging metadata during teardown:

~~~java
try {
    DescribeClusterResult cluster = admin.describeCluster();
    log.info("Kafka cluster id: {}", cluster.clusterId().get(5, TimeUnit.SECONDS));
    log.info("Kafka nodes: {}", cluster.nodes().get(5, TimeUnit.SECONDS));
} catch (Exception diagnosticError) {
    log.warn("Could not collect Kafka diagnostics", diagnosticError);
}
~~~

Diagnostics must never hang cleanup indefinitely. Use short timeouts and catch collection errors separately. Redact credentials, JAAS configs, tokens, sensitive payloads, and internal addresses before uploading artifacts.

## 18. Using a Shared CI Broker Safely

If an organization operates a shared CI Kafka cluster:

1. Provision a dedicated CI principal scoped only to the test namespace.
2. Enforce quotas so a runaway job cannot starve the broker.
3. Include run ID and shard ID in topics, groups, and transactional IDs.
4. Write a resource reservation to an ownership registry before creating the resource; once created, update status and expiry so resources remain traceable if a job is killed mid-run.
5. Permit cleanup only for resources recorded in the registry.
6. Set short retention on test topics where applicable.
7. Run a janitor that deletes expired resources after verifying no active owner remains.
8. Monitor topic, partition, group, disk, and controller metadata counts.
9. Never target a production cluster for tests.

Shared brokers save startup overhead yet incur isolation operational cost. If exact ownership and cleanup cannot be guaranteed, per-job ephemeral brokers are safer.

## 19. Runner Resource Limits

Kafka consumes memory, file descriptors, disk, and CPU. A pipeline can fail intermittently when multiple jobs start brokers concurrently on undersized runners.

Monitor concurrent Kafka containers, memory limits/OOMs, disk space/volume write speeds, CPU throttling/startup durations, segments/file descriptors, Docker network/port allocation, and image pull times.

Never compensate for overloaded runners by raising timeouts infinitely. Cap integration stage concurrency, cache images sensibly, and allocate adequately sized runners for broker-backed tests.

## 20. Gradle Configuration Example for Test Groups

Unit and integration tests can be split into separate tasks:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("kafka-integration", "kafka-cluster")
    }
}

tasks.register<Test>("kafkaIntegrationTest") {
    useJUnitPlatform {
        includeTags("kafka-integration")
    }
    shouldRunAfter(tasks.test)
    maxParallelForks = 1
}

tasks.register<Test>("kafkaClusterTest") {
    useJUnitPlatform {
        includeTags("kafka-cluster")
    }
    shouldRunAfter(tasks.named("kafkaIntegrationTest"))
    maxParallelForks = 1
}
~~~

This example separates tests by tag and caps forks for broker-backed tests. Parallelism can be increased once each fork has its own container or namespace and the runner has sufficient resources. Never assume a single static Kafka container can be shared safely across multiple JVM forks.

## 21. Overall Cleanup Workflow

~~~mermaid
flowchart TD
    A["Test setup"] --> B["Register owned resources"]
    B --> C["Run test"]
    C --> D{"Test passed?"}
    D -->|Yes| E["Stop pollers and workers"]
    D -->|No| F["Collect bounded diagnostics"]
    F --> E
    E --> G["Close consumers and producers"]
    G --> H["Close AdminClient"]
    H --> I{"Ephemeral broker?"}
    I -->|Yes| J["Destroy container and data volume"]
    I -->|No| K["Delete owned groups and topics"]
    K --> L["Verify cleanup with deadline"]
    J --> M["Publish reports"]
    L --> M
~~~

With shared brokers, clean up groups/topics after closing clients and verifying ownership. With ephemeral brokers, destroying the container and volume is the primary state cleanup; deleting individual internal topics is unnecessary.

## 22. Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Test reads another test's records | Shared topic/group or non-unique fixture | Check run ID, group ID, keys, and event IDs |
| Consumer receives no records | Unassigned, wrong offset reset, stale group, or wrong topic | Check assignment, position, group, and topic metadata |
| Topic still exists after test | Async delete, unclosed client, or skipped cleanup | Check ownership registry, broker logs, and deletion state |
| Unable to delete group | Consumer member still active | Stop poll loop/client, describe group, retry with bound |
| Transactional producer gets fenced | Colliding transactional ID across tests/jobs | Check namespaces and producers sharing the ID |
| Slow container startup | Image pull or runner CPU/memory/disk contention | Inspect startup logs, Docker stats, and cap concurrency |
| CI hangs during teardown | Unbounded close/delete or lingering threads | Thread dumps, step timeouts, and executor shutdown |
| Test fails only in parallel | Static mutable state, shared topic/group, or port conflict | Run shard alone and inspect resource naming |
| Test passes on retry | Race condition or unstable infrastructure | Preserve first-run report, track flake rate, fix readiness/sync |
| Runner retains stale containers/volumes | Job killed before teardown | Janitor matching owner labels and lease expiry |

## 23. Production Checklist for CI

- [ ] Unit tests do not start Kafka unnecessarily.
- [ ] Integration tests use per-job/suite ephemeral brokers or isolated namespaces on shared brokers.
- [ ] Kafka image and Testcontainers dependencies are pinned to explicit versions.
- [ ] Readiness checks real broker requests with a deadline.
- [ ] Topics/groups/transactional IDs are namespaced by run/shard/test.
- [ ] Fixtures write reservations to an ownership registry before creating resources and update state afterward.
- [ ] Test data carries unique event IDs and correlation IDs.
- [ ] Consumer loops/workers stop before closing consumers.
- [ ] Producers flush/close and transactions commit/abort per test outcome.
- [ ] `AdminClient` and executors are closed.
- [ ] Shared brokers delete only job-owned topics/groups.
- [ ] General cleanup never deletes Kafka/Connect/Streams internal topics.
- [ ] Topic/group deletions are awaited with timeouts when verification is needed.
- [ ] Ephemeral containers/networks/volumes are destroyed upon job completion or cancellation.
- [ ] Self-hosted runner janitors clean only lease-expired resources with matching owner labels.
- [ ] Parallel matrices never share mutable fixtures or transactional IDs.
- [ ] Retries never hide assertion failures or Kafka regressions.
- [ ] Logs, JUnit reports, and broker diagnostics are saved before cleanup.
- [ ] Secrets and sensitive payloads are redacted from artifacts.
- [ ] Multi-broker tests are used for replication, ISR, and failover.
- [ ] Runners have adequate memory, disk, CPU, and concurrency budgets.

## 24. Hands-On Exercises

1. Write a JUnit integration test that starts a Kafka container, creates a run-ID-scoped topic, sends and consumes an event, and closes all clients.
2. Run two test shards in parallel and prove topic/group names never collide.
3. Intentionally fail an assertion; verify broker logs and JUnit reports are still preserved before the container is destroyed.
4. Create a consumer group on a test shared broker, close the consumer, and delete the group via `AdminClient` with a timeout.
5. Intentionally leave a consumer open; observe the group deletion failure and fix teardown.
6. Cancel a CI job mid-flight on a self-hosted runner; verify the janitor cleans only containers/volumes with matching owner labels and expired leases.
7. Run the integration suite at varying concurrency limits and record startup duration, peak memory, and flake rate.

A reliable Kafka pipeline tracks who owns every resource, how long it lives, and at which step it gets reclaimed. Ephemeral brokers simplify state cleanup; dedicated namespaces protect parallel tests; timeout-bounded teardowns with diagnostics handle both application and infrastructure failures. Clean up only test-owned resources, and use a dedicated multi-broker cluster whenever replication or failover must be proven.