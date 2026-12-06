# Testing Keys, Ordering, Offsets, and Replayability

In Kafka, testing an event stream requires verifying more than a successful producer send and consumer receipt. In an order flow, for example, events for the same order must travel through the same partition to preserve ordering; consumers must commit offsets only after processing succeeds; and when reprocessing is needed, the system must re-read retained data without causing duplicate side effects.

This lesson belongs to the **Testing** chapter of the **KAFKA** module. It focuses on verifying keys, message ordering, consumer offsets, and replayability in an event-streaming system built with Apache Kafka, Java, and Spring Kafka.

After this lesson, you will be able to:

- Verify that keys route consistently to the right partition and understand the limits of ordering guarantees.
- Write integration tests confirming offset order within the same partition.
- Distinguish the current read position from the committed offset.
- Test post-processing commits and replay via `seek` or a fresh consumer group.
- Design reliable tests across multiple partitions, retries, consumer groups, and retained data.

## 1. Guarantees That Need Testing

Kafka stores messages inside partitions. Each message can carry a key, value, partition, offset, timestamp, and headers. The key is commonly used to choose a partition; the offset identifies the message's position within a partition.

| Component | What to Verify | Limitations to Remember |
|---|---|---|
| Key | Messages with the same key route consistently | Outcome depends on the partitioner, key serialization, and partition count |
| Partition | Messages land in the expected partition | Do not assume two different keys always land in two different partitions |
| Ordering | Messages in the same partition are read in offset order | Kafka provides no global ordering across multiple partitions |
| Offset | Consumer commits the right position after processing | Offset is a position in a partition, not a business sequence number |
| Replay | Consumer can re-read from a chosen position | Only data still within retention and visible under the isolation level can be replayed |

### Keys and Partitions

With a producer using the default partitioner and keyed messages, Kafka uses the serialized key bytes to select a partition. Hence, identical keys generally go to the same partition as long as partition count and partitioner configuration stay unchanged. This allows consumers to process events for a single entity in order within that partition.

Never write a test asserting that two different keys must land in two different partitions. Two distinct keys can easily hash to the same partition. The more useful contract is: multiple messages sharing the same key must route to the same partition under the same configuration.

Routing results can also change when:

- The application changes key serializers, altering the serialized key bytes.
- The application uses a custom partitioner.
- The topic's partition count changes.
- The producer specifies an explicit partition instead of relying on the partitioner.

Null keys have no key bytes to hash like regular keys; empty keys are still distinct values that get serialized and hashed. For null keys, the partitioner may distribute messages differently, such as via sticky partitioning. If business rules require per-entity ordering, producers must send a stable, meaningful key.

A change in partition count must be treated as a routing-contract change. Increasing partitions can map the same key to a new partition. Old and new events for that entity may then reside in two different partitions and be processed concurrently. If strict per-entity ordering across the transition is required, control partition changes and test the migration strategy before applying it.

### Ordering

Kafka guarantees record order within a single partition in the order records are appended to the log. Consumers read that partition in ascending offset order. Kafka does not guarantee global ordering across partitions, even if messages have close timestamps.

Therefore, ordering tests should target the right business scope:

- In an order flow, verify events sharing the same **orderId** share a partition and have ascending offsets.
- In multi-partition flows, do not compare absolute ordering across independent keys.
- With multiple concurrent producers, do not assume application-side send order equals broker append order without coordination.
- With listeners processing asynchronously, verify the completion order of business side effects too. Consumer receipt order does not automatically guarantee execution order inside a thread pool.

If a producer must preserve order during retries, configure idempotence properly and check settings governing in-flight requests per connection. In modern Kafka clients, idempotence carries compatibility constraints on **max.in.flight.requests.per.connection**; declare configs explicitly rather than relying on defaults that vary across versions.

### Offsets and Commits

An offset is meaningful only within a single partition. For example, offset 25 on partition 0 has no ordering relationship with offset 25 on partition 1.

Distinguish two concepts:

- **Position** is the next offset the consumer will read. Position can advance immediately after **poll()** returns records, before the application finishes processing them.
- **Committed offset** is the position the consumer group saved so it can resume on the next run. After processing offset 25, a consumer typically commits offset 26—the next offset to read.

If an application commits before completing side effects, a restart can skip unprocessed messages. If it finishes processing without committing, messages can be redelivered after a restart. This is a common reason why at-least-once systems need idempotent processing.

Nor is an offset a count of processed messages. Compacted topics, records from aborted transactions, or `read_committed` isolation can cause consumers to observe gaps in offsets. Tests should compare positions and monotonicity rather than inferring message counts purely by subtracting offsets on all topic types.

## 2. Designing the Test Suite

Split tests along boundaries so failures are easy to diagnose:

| Test Type | Scope | Example Assertions |
|---|---|---|
| Unit test | Custom partitioner, key serializer, event creation logic | Keys serialize consistently; partitioner returns valid partitions |
| Producer integration test | Producer and real or embedded broker | Returned metadata has expected key, partition, and offset |
| Consumer integration test | Consumer group and broker | Same-key records are read in offset order; group commits the right position |
| Listener test | Spring Kafka container and handler | Acknowledges only on success; failures retry per config |
| Replay test | `seek` or group offsets | Old records are re-read; reprocessing does not duplicate side effects |

For contracts involving partitions, offsets, and commits, use integration tests with a broker. Unit tests can check partitioner or serializer logic, yet cannot prove the broker persisted records and the consumer group saved offsets as expected.

To keep tests stable:

1. Use dedicated test topics or create uniquely named topics per run.
2. Use a dedicated group ID per test. Do not let tests depend on leftover offsets from earlier runs.
3. Disable auto-commit when tests must control exact commit timing.
4. Wait on conditions using deadlines and **poll()** instead of fixed **Thread.sleep()** durations.
5. Assert a specific partition index only when the partition itself is part of the contract (e.g., a custom partitioner tested separately).
6. Clean up consumers, producers, containers, and test topics per the fixture lifecycle.

## 3. Integration Test with Spring Kafka and Kafka Consumer

The example below checks three things on an empty three-partition test topic: two messages with the same key go to the same partition, the second message's offset is greater than the first's, and the consumer can commit and then seek back to the earlier offset to replay.

Assume the test fixture started a broker, created a dedicated test topic, and configured **KafkaTemplate<String, String>** with String serializers. **bootstrapServers** is the fixture's broker address. Either Testcontainers or Embedded Kafka can be used; broker setup depends on your project's library versions.

    import static org.junit.jupiter.api.Assertions.assertEquals;
    import static org.junit.jupiter.api.Assertions.assertNotNull;
    import static org.junit.jupiter.api.Assertions.assertTrue;

    import java.time.Duration;
    import java.util.ArrayList;
    import java.util.List;
    import java.util.Map;
    import java.util.Properties;
    import java.util.Set;
    import java.util.UUID;
    import java.util.concurrent.TimeUnit;

    import org.apache.kafka.clients.consumer.ConsumerConfig;
    import org.apache.kafka.clients.consumer.KafkaConsumer;
    import org.apache.kafka.clients.consumer.OffsetAndMetadata;
    import org.apache.kafka.clients.consumer.ConsumerRecord;
    import org.apache.kafka.common.TopicPartition;
    import org.apache.kafka.common.serialization.StringDeserializer;
    import org.springframework.kafka.core.KafkaTemplate;
    import org.springframework.kafka.support.SendResult;

    void shouldKeepKeyOrderCommitAndReplay(
            KafkaTemplate<String, String> producer,
            String bootstrapServers,
            String topic) throws Exception {

        String key = "order-42";

        SendResult<String, String> sentFirst =
                producer.send(topic, key, "{\"seq\":1}")
                        .get(10, TimeUnit.SECONDS);
        SendResult<String, String> sentSecond =
                producer.send(topic, key, "{\"seq\":2}")
                        .get(10, TimeUnit.SECONDS);

        var firstMetadata = sentFirst.getRecordMetadata();
        var secondMetadata = sentSecond.getRecordMetadata();

        assertEquals(firstMetadata.partition(), secondMetadata.partition());
        assertTrue(firstMetadata.offset() < secondMetadata.offset());

        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "test-" + UUID.randomUUID());
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");

        try (KafkaConsumer<String, String> consumer =
                     new KafkaConsumer<>(properties)) {
            consumer.subscribe(List.of(topic));

            List<ConsumerRecord<String, String>> received = new ArrayList<>();
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(10);

            while (received.size() < 2 && System.nanoTime() < deadline) {
                for (ConsumerRecord<String, String> record
                        : consumer.poll(Duration.ofMillis(200))) {
                    if (key.equals(record.key())) {
                        received.add(record);
                    }
                }
            }

            assertEquals(2, received.size(),
                    "Consumer must receive both messages for the tested key");

            ConsumerRecord<String, String> firstRead = received.get(0);
            ConsumerRecord<String, String> secondRead = received.get(1);

            assertEquals(firstMetadata.partition(), firstRead.partition());
            assertEquals(firstRead.partition(), secondRead.partition());
            assertEquals(firstMetadata.offset(), firstRead.offset());
            assertTrue(firstRead.offset() < secondRead.offset());

            TopicPartition partition =
                    new TopicPartition(topic, firstRead.partition());
            long nextOffset = secondRead.offset() + 1;

            consumer.commitSync(Map.of(
                    partition, new OffsetAndMetadata(nextOffset)));

            OffsetAndMetadata committed =
                    consumer.committed(Set.of(partition)).get(partition);
            assertNotNull(committed);
            assertEquals(nextOffset, committed.offset());

            consumer.seek(partition, firstRead.offset());

            boolean firstRecordWasReplayed = false;
            long replayDeadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);

            while (!firstRecordWasReplayed
                    && System.nanoTime() < replayDeadline) {
                for (ConsumerRecord<String, String> record
                        : consumer.poll(Duration.ofMillis(200))) {
                    if (record.partition() == partition.partition()
                            && record.offset() == firstRead.offset()) {
                        firstRecordWasReplayed = true;
                        break;
                    }
                }
            }

            assertTrue(firstRecordWasReplayed,
                    "Consumer must be able to replay the message after seek");
        }
    }

This is an illustrative integration test. In a real project, place the method inside a test class whose fixture manages the broker and topic. The topic must be fresh or empty so initial offset comparisons are unaffected by data from other tests. If using an older Kafka client lacking the **committed(Set<TopicPartition>)** overload, use the overload matching your project's managed client version.

This test verifies broker routing and ordering, then tests consumer commits and replay. It does not prove the listener's business logic is idempotent; that requires a separate test checking business state or records after the same event is processed multiple times.

## 4. Testing Listeners and Acknowledgment Timing

With Spring Kafka, commit timing depends on the listener container's acknowledgment mode. With manual acknowledgment, the handler should acknowledge after business processing succeeds:

    @KafkaListener(
            topics = "orders",
            groupId = "order-projection",
            containerFactory = "manualAckFactory")
    public void onOrder(
            ConsumerRecord<String, OrderEvent> record,
            Acknowledgment acknowledgment) {

        projection.apply(record.value());
        acknowledgment.acknowledge();
    }

In this example, **manualAckFactory** must be configured with **AckMode.MANUAL** or **AckMode.MANUAL_IMMEDIATE** per application intent. The two modes differ in how acknowledgments are batched and committed; tests must reflect the active configuration.

A useful integration test scenario:

1. Send an event with a known key and event ID.
2. Let the listener process successfully, then verify the committed offset matches the acknowledgment mode.
3. Send the next event and make the handler throw an error before acknowledging.
4. Verify the offset does not advance past the failed event, per the configured error handler and retry policy.
5. Restart the container or let retries proceed, then verify the event is redelivered and processed properly.

Do not only check how many times the listener was called. Verify business outcomes—such as row counts in the projection table, order status, or a recorded idempotency event. If the same event is replayed, the final outcome must satisfy the business contract.

When a listener delegates work to an executor or processes concurrently, test completion order. A consumer may read sequentially from a partition while tasks submitted to a thread pool still finish out of order. If business rules require sequential processing per key, keep serialization at the processing layer and test that exact mechanism.

Retry topics also affect observed order. When a failing event moves to a retry topic while subsequent events continue processing from the main topic, completion order for the same key can invert. If business rules require later events to wait for earlier ones, design retries and partition pausing appropriately, and test both failure and recovery cases.

## 5. Testing Replay

There are two common ways to test replay:

**Seek in the current consumer.** After partitions are assigned, call **seek(topicPartition, offset)** to move the consumer's position. This works well for testing re-reading a slice of the log in integration tests. **seekToBeginning()** likewise changes only the current consumer's position; group offsets update only when committed.

**Use a new consumer group or reset group offsets.** A new group without committed offsets uses **auto.offset.reset** when it begins reading. Set **earliest** to read from the beginning of retained data. For a group that already has committed offsets, changing **auto.offset.reset** to **earliest** does not rewind the group to the start of the log. To reset an existing group, explicitly alter group offsets; when using an offset-reset tool or AdminClient, ensure the group has no active consumers as required by the operation.

When testing replay, distinguish:

- **Remaining data:** retention may have deleted old records. Compacted topics may drop older values for the same key, making them unsuitable if tests must replay full event history.
- **Visible data:** consumers using `read_committed` isolation skip records from aborted transactions.
- **Selected offset:** replaying from offset 40 does not mean offset 40 is necessarily the 40th business record.
- **Side effects:** replay is normal Kafka behavior. Consumers need idempotency—such as storing processed event IDs, database unique constraints, or versioned state updates.

A good replay test does not stop at verifying the consumer re-read the record. It replays the same event and verifies the system does not create extra payments, duplicate database rows, or regress business state to an older version.

## 6. Scenarios to Include in the Test Suite

| Scenario | Expected Outcome |
|---|---|
| Two consecutive events with same key | Same partition; offsets increase in broker append order |
| Two events with different keys | Never force them to land on two different partitions |
| Topic with multiple partitions | Verify ordering only within each partition or per key |
| Consumer has not finished processing | Offset is not committed past unprocessed work per ack mode |
| Consumer finishes processing then stops | Group resumes from the committed offset |
| Consumer stops before commit | Event may be redelivered; handler processes idempotently |
| New consumer with **earliest** | Reads from the beginning of retained data when group has no offsets |
| Group already has offsets | **auto.offset.reset** does not overwrite valid existing offsets |
| Replay an event | Business side effects are not duplicated |
| Listener runs concurrently | Completion order meets per-key business requirements |
| Producer retry | No unintended duplicates and ordering is preserved per producer config |
| Aborted transaction | `read_committed` consumer does not see records from that transaction |

## 7. Common Testing Mistakes

- **Sharing a group ID across tests:** later tests resume from earlier tests' offsets and may miss expected data. Generate unique group IDs.
- **Enabling auto-commit in offset tests:** periodic background commits make results timing-dependent. Disable auto-commit when verifying commit timing.
- **Waiting with fixed sleeps:** broker startup and rebalance times vary across machines. Poll with a deadline and fail with clear error messages on timeout.
- **Asserting global order:** independent partitions have no global ordering. Compare offsets only within the same partition.
- **Assuming contiguous offsets:** compaction and transactions can leave gaps in the offsets a consumer observes.
- **Testing only message receipt:** a successful producer send does not prove proper consumer commits or replay-safe business logic.
- **Not isolating topics:** stale records corrupt reads from **earliest**. Use dedicated test topics or proper fixture cleanup.
- **Ignoring partition count changes:** increasing partitions can change key routing. Include this in topic-upgrade tests if per-key ordering is required.

## 8. Pre-Completion Checklist

- [ ] Keys are generated deterministically and serialized per contract.
- [ ] Events with the same key route to the same partition under the tested configuration.
- [ ] Ordering tests compare records only within the same partition.
- [ ] Tests cover producer retries and idempotence config if used by the system.
- [ ] Auto-commit is disabled in tests verifying commit timing.
- [ ] Committed offsets point to the next position after successfully processed work.
- [ ] Tests cover failures prior to acknowledgment and event redelivery.
- [ ] Tests cover `seek` or fresh consumer groups for data replay.
- [ ] Tests verify idempotent handlers when events are processed multiple times.
- [ ] Topics, group IDs, and test data are isolated across runs.
- [ ] Asynchronous tests use deadlines instead of fixed sleeps.

Once these tests pass, the team has clear evidence of routing contracts, per-partition ordering, offset management, and replay recovery. Run these alongside producer, consumer, and listener integration tests in the CI pipeline to catch config or behavior changes early when upgrading Kafka and Spring Kafka.