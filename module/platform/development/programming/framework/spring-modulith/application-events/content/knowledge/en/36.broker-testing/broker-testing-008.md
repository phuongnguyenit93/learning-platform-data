# Post-Test Data Cleanup

Integration tests against a message broker often create many resources outside the test's database transaction: topics, queues, exchanges, consumer groups, offsets, messages, dead-letter queues, schemas, and supporting database records. If not cleaned up properly, data from an earlier run can affect later runs, making tests flaky or accumulating unnecessary resources in the test environment.

Post-test data cleanup is part of broker test design. Every test must know which resources it owns, when consumers have finished processing, how to delete safely, and how to guarantee one test does not delete another test's data. With Spring Modulith, you also need to account for application events processed after commit, the publication registry's own state, and asynchronous listeners that may still be running when the test method exits.

## 1. Why is post-test cleanup needed?

A test that sends `OrderPlaced` to Kafka can produce the following side effects:

- A record is written to the topic.
- A consumer group reads the record and commits offsets.
- A listener updates the database or a projection.
- A listener publishes follow-up events to another topic.
- Processing errors can move records to a retry topic or dead-letter topic (DLT).
- Schema Registry may store a new schema version.
- Event Publication Registry may record publication status for internal listeners.

A test's transaction rollback can only roll back changes belonging to that database transaction. It does not automatically delete records sent to the broker, delete committed offsets, or undo HTTP calls to external systems. Listeners running after commit may also use their own separate transactions independent of the test transaction.

If data is not isolated or cleaned up, common problems include:

- Later tests read old messages and get wrong results.
- Consumer groups retain offsets from prior runs, causing tests to skip records under verification.
- The DLT contains old failed messages, causing the current test to fail unexpectedly.
- Shared queues/exchanges/topics are deleted while other tests are still running.
- Consumers continue processing asynchronously after cleanup removed data, creating indeterminate states.
- Broker containers or test databases accumulate resources across many runs.

Reliable cleanup starts by defining resource ownership and completing asynchronous work before deleting anything.

## 2. Inventorying test-owned resources

Before writing `@AfterEach`, list the resources the test creates and how each should be removed. Not every test needs to wipe the entire broker or database.

| Resource | Example | Common cleanup approach |
| --- | --- | --- |
| Topic | `it-orders-<test-id>` | Delete test-created topic or tear down dedicated broker/container. |
| Queue | `it-order-events-<test-id>` | Purge messages or delete dedicated queue after consumers stop. |
| Exchange and binding | Test exchange and queue binding | Delete bindings/exchange if owned by the test. |
| Consumer group | `it-inventory-<test-id>` | Use dedicated group ID; delete group once no active members remain if needed. |
| Offset | Offsets per group and partition | Delete along with the test group or generate a fresh group for each run. |
| Retry/DLT | `it-orders-retry-<test-id>` | Clean up alongside source topic/queue, or retain while asserting the DLT. |
| Schema | Test subject and version | Use a dedicated subject; delete per registry policy if permitted. |
| Database test data | Orders, projections, inbox/outbox | Delete by schema/test ID or roll back the appropriate transaction. |
| Container | Kafka/RabbitMQ Testcontainer | Let lifecycle management stop and remove the container. |

A resource should only be cleaned up by the test or fixture that created and owns it. If a topic, queue, or schema is shared across multiple tests, use a shared lifecycle managed at the suite level; individual tests must not delete that resource unilaterally.

## 3. Preferring dedicated resources per test

The easiest isolation strategy is naming resources with a dedicated namespace per test or test class. For example:

```text
it-orders-<run-id>-<test-id>
it-inventory-<run-id>-<test-id>
it-orders-dlt-<run-id>-<test-id>
```

Consumer groups also need unique IDs. If multiple tests share the same group ID, offsets committed by an earlier test can cause the next test to start at a different position. A fresh group ID lets the broker manage read progress independently.

IDs can be generated from the test name combined with a UUID or CI run ID. Names must obey the broker's character and length constraints. Never use user data or secrets as resource names.

Benefits of dedicated namespaces:

- Tests can run in parallel without reading or deleting each other's messages.
- Cleanup only affects resources belonging to the current test.
- When a test fails, operators can easily locate leftover topics/queues by prefix.
- No need to purge a shared topic and hope other consumers are unaffected.

If the cost of creating dedicated topics/queues is too high, you can use a shared broker while partitioning data by key, group ID, schema subject, and strict cleanup conventions. That requires stronger test isolation discipline because one faulty cleanup operation can affect many tests.

## 4. Cleaning up Kafka data

With Kafka, test data typically lives in topics and read progress is tracked per consumer group. Deleting messages record by record is not usually the right cleanup method. For integration tests, creating a dedicated topic per test and deleting it after consumers stop is usually simpler and gives clearer ownership.

A Kafka cleanup sequence can look like:

1. Wait until listeners have finished processing the records under verification.
2. Stop or close test-owned consumer/listener containers.
3. Close producers or clients no longer in use.
4. Delete the dedicated consumer group if the broker permits it and no active members remain.
5. Delete test-created topics, retry topics, and DLTs.
6. Wait for admin operations to complete and broker metadata to stabilize before another test reuses resource names.

Example deleting a topic using Kafka `AdminClient`:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;

void deleteTestTopic(AdminClient admin, String topicName) throws Exception {
    admin.deleteTopics(List.of(topicName))
            .all()
            .get(10, TimeUnit.SECONDS);
}
```

This is an illustrative example. In real tests, `AdminClient` must be closed cleanly per lifecycle and the topic must be owned by the test. Wait times should fit the broker and CI environment; finite timeouts ensure tests report clear errors when the broker fails to complete the operation.

When deleting a consumer group, make sure no active consumer members remain. If the listener container has not stopped yet, the broker may reject group deletion or recreate the group when a consumer reconnects. Stop the container first, then delete the group if needed. When each test uses a fresh group ID, you rarely need to reuse old offsets.

### Delete the topic or just reset offsets?

The two operations mean different things:

- Deleting a topic removes the resource holding the topic's records and metadata per broker mechanics.
- Resetting offsets moves where a consumer group reads next; it does not delete records.

Do not reset offsets of a shared group to "clean up a test." That can alter the read progress of application consumers or other tests. If you need to test replay, create a dedicated group and position offsets according to the test scenario.

## 5. Cleaning up RabbitMQ queues, exchanges, and bindings

With RabbitMQ, tests typically create exchanges, queues, and bindings. Messages sit in queues; consumer ACKs remove messages from queues according to broker semantics. If a test needs to verify a message stays in a queue or inspect dead-letter routing, do not purge before assertions complete.

A common cleanup order:

1. Stop consumers and wait for in-flight deliveries to finish or be returned per test policy.
2. Delete test-created bindings.
3. Delete test queues, including dedicated retry/DLQs if present.
4. Delete dedicated test exchanges once no dependent bindings remain.
5. Close test-owned connections/channels.

If you only need to clear messages while keeping the queue, you can purge the test queue after assertions. Purging deletes waiting messages in the queue; it does not replace stopping active consumers and cannot recall messages a consumer has already received.

Do not purge queues shared with the application or other tests. For auto-generated queue names, record the actual name so cleanup deletes the right queue. Exclusive or auto-delete queues may be removed automatically by the broker when the owning connection/channel closes; understand ownership before adding manual delete calls.

## 6. Cleaning up retry topics and dead-letter queues

Retry topics and DLTs often hold messages valuable for diagnostics. Do not delete them before tests verify content, headers, retry counts, or failure causes.

For a test verifying dead-letter routing:

1. Send a failing message with a unique identifier.
2. Wait for the consumer to process it and route the message to the DLT.
3. Read the DLT and verify payload/headers/error metadata.
4. Stop the relevant consumers.
5. Clean up the test's dedicated retry topics/queues and DLT.

If a test fails before assertions, test resources still need cleanup inside `finally` or lifecycle callbacks. However, when keeping evidence for debugging is needed, you can support a retain-on-failure mode in controlled local/CI environments. Put a TTL or garbage-collection job on retained resources.

Do not use production DLTs to experiment with cleanup. Tests must use dedicated brokers/containers or test namespaces.

## 7. Cleaning up databases and the Event Publication Registry

Broker cleanup does not erase database records. A listener may have written projections, inbox records, audit rows, or business data. If tests share a database across multiple tests, clean up records created by the test properly.

Common options:

- Transaction rollback for synchronous data inside the test's own transaction.
- Deleting by test ID or unique business key.
- Using a separate schema/database per test class or suite.
- Using a dedicated Testcontainers database and letting container lifecycle discard all data after the suite.

With Spring Modulith, `@ApplicationModuleListener` listeners run after commit and in their own transactions. A listener's transaction is not necessarily part of the test transaction. Therefore, rolling back the test transaction does not guarantee removal of data committed by the listener. Wait for listeners to finish and then clean up listener-created data by test ID.

The Event Publication Registry tracks publications to transactional listeners. Do not delete directly from internal registry tables via SQL to clean up tests or mark publications complete. If a test needs to verify the registry, use public APIs or configure a separate database/schema so the database lifecycle clears everything. Do not turn cleanup into manual framework-state tampering.

If tests use a relational registry, publication data may live in the same database while its lifecycle is managed by the framework. Distinguish the test's business tables from the registry's infrastructure tables and clean up only through supported mechanisms.

## 8. Cleaning up schemas and subjects in Schema Registry

If broker tests use Avro, Protobuf, or JSON Schema with Schema Registry, tests may register subjects and versions. Shared subjects can interfere with other tests' compatibility checks or leave junk schemas behind.

Principles:

- Use dedicated test subjects if the registry supports topic-scoped subject naming or custom subject names.
- Never register test schemas under production subjects.
- Only delete subjects owned by the test and via proper registry permissions/APIs.
- Understand soft delete, hard delete, and compatibility policies before deleting versions.
- Never delete a shared schema while another test or application still references it.

Some registries require two-step subject deletion or enforce policies restricting hard deletes. Therefore, cleanup should use the registry's official admin API rather than manipulating its internal database directly.

If you do not need to test schema deletion behavior, use a dedicated subject namespace and let the test registry/container be destroyed after the suite. This reduces the risk of accidentally deleting shared schemas.

## 9. Using Testcontainers to manage broker lifecycle

Testcontainers lets you run brokers inside containers for integration tests and stop containers with the test suite lifecycle. When each suite gets its own broker, wiping all broker data is often simpler than deleting individual topics after every test.

Example initializing a Kafka container:

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

class BrokerIntegrationTests {

    static KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:latest"));

    @BeforeAll
    static void startBroker() {
        kafka.start();
    }

    @AfterAll
    static void stopBroker() {
        kafka.stop();
    }
}
```

This example illustrates lifecycle; image, Testcontainers class, and container declaration must match your project's dependency versions. In projects using `@Container` with the JUnit 5 extension or Spring-managed container beans, let the extension/context manage start/stop. Do not both let the extension manage lifecycle and call `stop` manually if that makes lifecycle unpredictable.

Sharing a container at the class/suite level saves startup time, but tests still need dedicated topics, queues, and group IDs if they run in parallel. Stopping the container must happen only after all tests using the broker have finished.

Avoid container reuse across CI runs without an explicit cleanup and namespacing strategy. Reuse can preserve messages, offsets, and schemas from prior runs, making results non-independent.

## 10. Cleanup with the JUnit lifecycle

JUnit provides `@AfterEach` and `@AfterAll` for test-scoped or class-scoped cleanup. Place cleanup at the proper ownership level:

- `@AfterEach`: resources dedicated to a single test method.
- `@AfterAll`: resources shared across an entire test class.
- Testcontainers/JUnit extension: containers managed according to configured lifecycle.
- Suite-level fixture: broker or schema registry shared across multiple classes.

Example structure:

```java
class OrderBrokerTests {

    private String topicName;
    private String groupId;

    @BeforeEach
    void createTestResources() {
        topicName = TestResourceNames.topicForCurrentTest();
        groupId = TestResourceNames.groupForCurrentTest();
        // Create dedicated topic and configure consumer group.
    }

    @AfterEach
    void cleanTestResources() throws Exception {
        // Stop the listener/consumer first.
        // Close test-owned producer/admin clients.
        // Delete the test group and topic once no consumers remain active.
    }
}
```

This is an illustrative skeleton, not a complete implementation for every broker. Cleanup must still run when assertions fail. JUnit still invokes lifecycle callbacks when a test method throws an assertion error, though cleanup itself can also fail; log cleanup failures without masking the original test failure reason.

If cleanup involves multiple steps, use `try/finally` or an explicitly ordered helper so one failing step does not skip remaining independent steps. Do not catch and silently ignore exceptions; log any uncleaned resources so the suite or a garbage-collection job can handle them.

## 11. Waiting for consumers to finish before cleanup

This is the golden rule for asynchronous events: do not clean up topics, queues, or databases while listeners may still be processing the test's messages.

Proper lifecycle sequence:

1. Send the event/message.
2. Wait for the expected processing condition using an assertion or timeout-bounded probe.
3. Verify outcomes in the database, output topic, or DLT.
4. Stop test-owned listener containers/consumers.
5. Clean up database and broker data.

Do not use fixed `Thread.sleep` calls to guess that a consumer has finished. Use Awaitility, latches, futures, or framework wait primitives to wait for specific conditions with finite timeouts.

Example with Awaitility:

```java
import static org.awaitility.Awaitility.await;

import java.time.Duration;

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(orderProjection.findById(orderId)).isPresent());
```

This snippet waits for a projection to be updated. The condition must fit the test; if a projection could exist from stale data, check the current test's exact event ID or version. Only after confirming completion should you stop consumers and clean up.

## 12. Running tests in parallel without deleting the wrong data

Parallel tests expose ownership bugs. Two tests sharing a topic or queue can read each other's messages; one test deleting a queue while another is using it causes hard-to-reproduce failures.

To support parallel execution:

- Namespace topics, queues, exchanges, and DLTs by test ID.
- Use a dedicated consumer group ID per test.
- Use unique business IDs/event IDs per test.
- Do not run a static cleanup job deleting overly broad prefixes while other tests are still running.
- Separate database schemas or tag rows with a test ID for precise cleanup.
- Only stop suite-level brokers/containers after all dependent tests finish.

If dedicated resources cannot be created, disable parallel execution for the group of tests sharing resources. That is a much cleaner decision than letting tests contend and adding delays to mask failures.

## 13. Cleanup when tests fail or processes terminate

`@AfterEach` cannot be guaranteed to run in every situation—such as a killed JVM, CI node power loss, or abrupt container runtime shutdown. Long-lived shared broker test environments therefore need an orphan-resource cleanup mechanism.

A safe approach:

- Attach clear test prefixes and run ID metadata.
- Set TTL/retention on test resources if the broker supports it.
- Create a cleanup job that only deletes expired resources in test namespaces.
- Log resource creation so ownership can be traced.
- Use ephemeral brokers/containers for CI whenever possible.
- Provide a retain-on-failure mode for local debugging, disabled by default in shared environments.

Garbage-collection jobs must check resource age, run ID, and suite status before deleting. Never use rules like "delete every topic starting with `it-`" on a shared broker while other suites may still be running.

## 14. Distinguishing data cleanup from environment reset

Per-test cleanup and full broker resets operate at two different scopes:

| Scope | Example | Appropriate timing |
| --- | --- | --- |
| Per-test cleanup | Delete test-owned topic/queue/group. | After each test method. |
| Per-class cleanup | Delete resources shared within one test class. | After all test methods in the class complete. |
| Per-suite cleanup | Stop broker/schema registry containers. | After the entire suite using that infrastructure finishes. |
| Environment reset | Delete test namespace or recreate test broker. | Before/after an isolated pipeline or dedicated test environment. |

Do not reset a shared broker after each test while other tests are running. Likewise, do not keep all resources until the end of the suite if they consume significant space and can be safely deleted after each test.

## 15. Common mistakes

- Thinking transaction rollback will delete messages already sent to the broker.
- Sharing topics or consumer groups across multiple tests without isolating offsets.
- Purging queues before assertions check messages or the DLT.
- Deleting a topic while consumers are still running.
- Deleting a group while members remain active.
- Using `@AfterEach` to stop a container shared by the entire suite.
- Deleting shared schema subjects or modifying Schema Registry's internal database directly.
- Deleting directly from Event Publication Registry tables via SQL.
- Using `Thread.sleep` to wait for consumers before cleanup.
- Running cleanup jobs with overly broad prefix deletion on shared brokers.
- Ignoring cleanup errors so orphaned resources pile up across runs.
- Assuming `@DirtiesContext` automatically deletes broker topics, queues, or records.

`@DirtiesContext` evicts the Spring test context from cache and closes it according to Spring's lifecycle. It does not automatically delete resources created in an external broker outside the context unless a managed bean/container specifically performs corresponding lifecycle cleanup.

## 16. Post-test data cleanup checklist

- [ ] Listed broker/database/schema resources created by tests and identified owners.
- [ ] Topics, queues, exchanges, group IDs, and DLTs are namespaced when parallel execution is needed.
- [ ] Waited for consumers/listeners to finish processing before cleanup.
- [ ] Verified messages, offsets, DLT, or projections before deleting assertion data.
- [ ] Stopped consumer/listener containers before deleting groups or queues.
- [ ] Closed test-created producers, `AdminClient`, channels, and connections properly per lifecycle.
- [ ] Only deleted topics/queues/groups owned by the test.
- [ ] Cleaned up Schema Registry subjects via official APIs respecting ownership.
- [ ] Cleaned up listener-committed database data separately rather than relying on test transaction rollback.
- [ ] Did not directly modify or delete internal Event Publication Registry tables.
- [ ] Cleanup runs even when tests fail and clearly reports uncleaned resources.
- [ ] Mechanism exists to handle orphaned resources if a process stops abruptly.
- [ ] Shared brokers/containers are stopped only at suite scope after all tests complete.

Post-test cleanup ensures every test run starts from a predictable state without interfering with other tests. When resources are isolated by ownership, consumers are awaited before cleanup, and brokers/databases are cleaned up in proper lifecycle order, Spring Modulith broker integration tests become more stable and easier to investigate when they fail.
