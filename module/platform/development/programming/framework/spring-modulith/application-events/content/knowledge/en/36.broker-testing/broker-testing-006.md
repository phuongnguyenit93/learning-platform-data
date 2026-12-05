# Retry Route Testing

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow Spring Modulith modules to communicate through business events, reducing direct dependencies and protecting module boundaries. When events are forwarded through Kafka or another broker, processing failures can send a message through multiple routes: the main topic, one or more retry topics, and finally a dead-letter topic (DLT). **Retry route testing** verifies that messages are routed accurately according to exception type, attempt count, backoff, and recovery policy.

A retry route test must prove both the message path and the business outcome. Checking that a listener throws an exception or that a retry counter increments is not enough; you must confirm the message appears on the expected topic, metadata is preserved properly, the consumer eventually processes or routes to the DLT per policy, and side effects are not duplicated.

## 1. What is a retry route?

A retry route is the path a message takes after a consumer fails to process it. Depending on the retry mechanism, the broker may keep the message on the original topic to retry or forward it to retry topics with different wait delays.

A typical non-blocking retry route:

~~~mermaid
flowchart LR
    A[orders] --> B{Listener processes}
    B -->|Success| C[Commit offset]
    B -->|Transient error| D[orders-retry-1s]
    D --> E[orders-retry-5s]
    E --> F[orders-retry-30s]
    F --> G{Retry succeeded?}
    G -->|Yes| C
    G -->|No| H[orders-dlt]
    B -->|Non-retryable error| H
~~~

The topic names in the diagram are illustrative. Actual names depend on the application's naming strategy and configuration.

The route should make clear:

- Which topic the event starts on and which consumer group receives it.
- Which exceptions are considered retryable.
- Which retry topic or route failures are forwarded to.
- The number of attempts and wait interval at each step.
- When a message is sent to the DLT.
- What metadata is preserved for investigation and replay.

## 2. Distinguishing blocking retry from retry topics

Spring Kafka supports several retry approaches. Two common styles have different routing behavior:

| Mechanism | How it works | Routing behavior |
| --- | --- | --- |
| Blocking retry with `DefaultErrorHandler` | Consumer retries the same record in the processing thread, typically with backoff. | The record remains on the original partition/topic; after retries are exhausted, it can be recovered or sent to a DLT. |
| Non-blocking retry with `@RetryableTopic` | Failed records are published to an appropriate retry topic with a delay; listeners consume from the retry topic. | The message traverses retry topics and then the DLT if still unsuccessful. |

Blocking retry can pause progress on the partition while waiting, affecting subsequent records on the same partition. Retry topics allow the consumer to continue processing other records on the main topic, though overall processing order may change because retried records are processed later.

Do not use a single generic test to assert both mechanisms. Blocking retry tests should verify invocation counts, backoff, and error handler recovery behavior. Retry topic tests should verify target topics, routing across retry stages, and the DLT.

## 3. Designing routes by exception type

Routes should reflect the meaning of each failure. For example:

| Failure type | Retry? | Expected route |
| --- | --- | --- |
| Temporary dependency timeout | Yes, if the operation is safe to repeat | Retry topic with increasing backoff |
| HTTP 429 / rate limit | Yes, per `Retry-After` or policy | Retry topic with an appropriate delay |
| Temporary database connection failure | Bounded | Retry topic or blocking retry |
| Schema-invalid payload | No | DLT/quarantine immediately or after appropriate validation |
| Business rule violation | Usually no | Business outcome event or DLT depending on contract |
| Unknown programming bug | Should not retry blindly | DLT and alert |
| Exhausted retry budget | Do not continue automatically | DLT or state requiring intervention |

A valid business failure such as insufficient stock is not necessarily a consumption failure. The handler should publish a business outcome event such as `InventoryUnavailable` if that is a normal business branch. The DLT is meant for messages that violate the contract or technical failures that have exhausted recovery policy.

When classifying exceptions, inspect both the cause chain and the dependency's contract. A `SocketTimeoutException` might occur before the request was sent or after the target system already executed the side effect. The latter case requires reconciliation before resending.

## 4. Configuring retry topics with Spring Kafka

For non-blocking retries, Spring Kafka provides the `@RetryableTopic` annotation to establish retry routes and a DLT. Example:

~~~java
@Component
class OrderConsumer {

    @RetryableTopic(
        attempts = "4",
        backoff = @Backoff(
            delay = 1_000,
            multiplier = 2.0,
            maxDelay = 10_000
        ),
        include = {TransientInventoryException.class},
        exclude = {InvalidOrderEventException.class},
        dltTopicSuffix = ".dlt"
    )
    @KafkaListener(
        topics = "orders",
        groupId = "inventory-service"
    )
    void consume(OrderConfirmed event) {
        inventoryService.reserve(event);
    }

    @DltHandler
    void onDlt(OrderConfirmed event) {
        dltService.recordForInvestigation(event);
    }
}
~~~

This example illustrates retry topic configuration; annotation attributes and DLT declarations must be checked against your application's Spring Kafka version. For `attempts`, verify how your version counts total deliveries—whether it includes or excludes the initial attempt—before writing assertions.

In tests, do not merely verify that the annotation is present. Prove that an `include` exception enters the retry route, an `exclude` exception is not retried per policy, and a record that exhausts all attempts lands in the DLT.

## 5. Blocking retry with `DefaultErrorHandler`

For blocking retries, `DefaultErrorHandler` can combine `BackOff` and `DeadLetterPublishingRecoverer`. Conceptual example:

~~~java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        DeadLetterPublishingRecoverer recoverer) {

    BackOff backOff = new FixedBackOff(1_000L, 2L);
    DefaultErrorHandler handler =
        new DefaultErrorHandler(recoverer, backOff);

    handler.addRetryableExceptions(
        TransientInventoryException.class
    );
    handler.addNotRetryableExceptions(
        InvalidOrderEventException.class
    );

    return handler;
}
~~~

In this example, retryable exceptions are retried according to `BackOff`; non-retryable errors go straight to the recoverer. Retry counts and how total invocations are calculated must be verified against the API/version in use. Do not use retry-topic assertions to test this configuration because records do not traverse retry topics.

## 6. Testing retry route topology

Before sending messages, define the expected topology:

- Main topic.
- Retry topics and their order.
- DLT.
- Appropriate partition count and replication.
- Consumer groups processing each route.
- Listeners or recoverers responsible for each topic.

Topic names may be generated via a suffixing strategy or custom configuration. Tests should read names from configuration or declare fixed test-environment topology instead of guessing suffixes.

With retry topics, partition counts should be compatible with key routing and load requirements. If a retry topic has a different partition count than the main topic, records may not preserve the expected partition mapping. Test actual keys and partitions if business logic depends on per-key ordering.

## 7. Choosing a broker for tests

There are two common options:

| Environment | Best suited for |
| --- | --- |
| Embedded Kafka from `spring-kafka-test` | Testing routes, headers, retry stages, DLT, and consumer groups in a fast suite. |
| Kafka via Testcontainers | Testing closer to production for broker image, listener config, security, replication, and broker behavior. |

Embedded Kafka lets tests run without an external broker and works well for verifying routing logic. Testcontainers is better when you need to verify real broker configuration such as SASL/TLS, ACLs, or Kafka-version-specific behavior.

Do not replace the broker completely with mocks when the test goal is verifying that records are actually published to a retry topic or DLT. Mocks can verify that a listener calls a recoverer, but they cannot verify serialization, topic existence, partitions, headers, or broker acknowledgement.

## 8. Structuring integration tests with Embedded Kafka

A test can start an embedded broker and Spring context:

~~~java
@SpringBootTest
@EmbeddedKafka(
    partitions = 1,
    topics = {"orders"}
)
@DirtiesContext
class OrderRetryRouteTest {

    @Autowired
    KafkaTemplate<String, OrderConfirmed> kafkaTemplate;

    @Test
    void routesTransientFailureThroughRetryTopic() {
        // Send an event with a test-specific key.
        // Wait for the retry consumer to receive the event and succeed.
        // Verify attempt count and that the side effect occurred only once.
    }
}
~~~

This is an illustrative skeleton. You must configure bootstrap servers, serializer/deserializer, group ID, and retry topic topology matching your Spring Kafka version. If retry topics are auto-created, wait for topology readiness before sending events; if topics are declared explicitly, ensure every required topic has enough partitions.

In some versions, `@EmbeddedKafka` exposes the broker address through a specific property; Spring Boot must be configured to use that address. Do not assume an embedded broker automatically wires into the application's bootstrap servers without configuration.

## 9. Sending messages and waiting deterministically for routing

Tests should send a record with a dedicated key and `eventId`, wait for the broker to confirm the send, and only then start assertions:

~~~java
SendResult<String, OrderConfirmed> result =
    kafkaTemplate.send(
        "orders",
        "order-test-42",
        new OrderConfirmed(
            "event-test-42",
            "order-test-42"
        )
    ).get(5, TimeUnit.SECONDS);

assertThat(result.getRecordMetadata().topic())
    .isEqualTo("orders");
~~~

In the illustrative snippet, replace the record constructor with your actual event contract. Send completion only confirms the producer received the send result per broker configuration; it does not prove the listener finished processing or the message went through the retry route.

To wait for outcomes, use Awaitility or synchronization primitives in tests:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(orderProjection.findByOrderId("order-test-42"))
            .hasValueSatisfying(order ->
                assertThat(order.status()).isEqualTo("RESERVED")
            )
    );
~~~

Do not use fixed `Thread.sleep` calls to assume retries have finished. Scheduling, rebalancing, and broker speed vary between local machines and CI.

## 10. Testing routes that fail transiently and then succeed

The most important scenario is a listener failing a few times due to a transient error and then succeeding:

1. Send an event to the main topic.
2. A test fixture causes the first attempt(s) to throw `TransientInventoryException`.
3. Verify the record is forwarded to the retry topic according to backoff.
4. The subsequent attempt succeeds.
5. Verify the final projection or side effect exists.
6. Verify the event was not sent to the DLT.

You can use a thread-safe test collaborator to control failure counts:

~~~java
class RetryFailurePlan {

    private final AtomicInteger remainingFailures =
        new AtomicInteger(2);

    void failFirstAttempts() {
        if (remainingFailures.getAndUpdate(value ->
                Math.max(0, value - 1)) > 0) {
            throw new TransientInventoryException();
        }
    }
}
~~~

In integration tests, the collaborator must be injected into the real listener. Do not mock the Kafka consumer or retry infrastructure. Only replace the failing business dependency so the test can control the outcome.

Assert the invocation count, which retry topics received the record, and the final business result. If multiple retry stages are configured, verify the record traversed the expected stages per policy rather than only checking that the listener was called multiple times.

## 11. Testing non-retryable failures

For non-retryable errors, the message must follow the configured path, typically going straight to the DLT or quarantine:

- Send an event with serialization-valid payload that violates the event contract or triggers `InvalidOrderEventException`.
- Verify the listener skips retry stages meant for transient failures.
- Verify the record appears on the DLT per policy.
- Verify metadata records the original topic, exception, and failure timestamp.
- Verify the business handler creates no partial side effects.

Do not merely check that the DLT contains a record. Verify that the record is the exact event just sent by checking `eventId`/key, not a leftover record from another test.

If the failure is a normal business outcome, tests should verify the business outcome event was published and the DLT received no record. This distinguishes business handling from technical failures.

## 12. Testing exhausted retry budgets and the DLT

When all attempts fail, the record must reach the DLT once the retry budget is exhausted:

~~~mermaid
sequenceDiagram
    participant M as Main topic
    participant C as Listener
    participant R1 as Retry topic 1
    participant R2 as Retry topic 2
    participant D as DLT

    M->>C: Event E
    C-->>R1: Transient failure
    R1->>C: Retry attempt
    C-->>R2: Still failing
    R2->>C: Final retry
    C-->>D: Retry budget exhausted
~~~

Tests must verify:

- Total processing attempts match the configured semantics.
- No unexpected retry stages occur.
- The DLT receives exactly one record for that `eventId`.
- No record with the same `eventId` remains pending in retry topics.
- The DLT handler records investigation state or emits alerts as designed.
- Publications/offsets on each route are committed according to listener container semantics.

If the DLT handler itself fails, define a policy for DLT errors: retry, retain the record, pause the consumer, or escalate to operations. Do not assume the DLT is a place where messages are automatically safe and cannot fail.

## 13. Verifying headers and metadata on each route

When a message traverses retry topics, broker records typically carry metadata for retry tracking and investigation. Depending on Spring Kafka version, headers can expose:

- Original topic.
- Original partition and offset.
- Original send timestamp.
- Most recent exception class and message.
- Delivery attempt or retry destination information.
- Key and producer business headers.

Tests should inspect metadata through the API/header contract of the version in use. Do not hardcode internal header names if the library provides public constants or abstractions. If cross-version compatibility is needed, write a test adapter that reads metadata using the dependency-locked API.

Useful assertions:

| Attribute | What to verify |
| --- | --- |
| Event ID | Preserved across retries and DLT. |
| Key | Not lost or altered unexpectedly. |
| Original topic | Traceable back to the initial topic. |
| Retry attempt | Increments properly per delivery. |
| Exception metadata | Records the last or configured exception type accurately. |
| Correlation ID | Preserved to link traces and logs. |
| Timestamp | Distinguishes original publish time from retry time. |

Avoid putting overly large stack traces or sensitive payloads into headers. Headers have practical size limits and get copied across multiple topics.

## 14. Testing keys, partitions, and ordering

Kafka only guarantees ordering within a single partition. When a retry route moves a record to another topic, ordering between the retrying record and newer records on the main topic can change. This is a core property of non-blocking retries.

Example:

1. Event `OrderUpdated` version 4 fails and moves to a retry topic.
2. Event `OrderUpdated` version 5 continues processing on the main topic.
3. Version 5 may finish before version 4.

If a projection overwrites blindly in arrival order, data can regress to version 4 when the retry succeeds. Consumers must check `aggregateVersion` or sequence numbers and ignore stale events.

Tests should send multiple events with the same key, intentionally make the first event retry, and verify:

- Keys are preserved across routes.
- Partition mapping matches configured topology.
- The test does not assume completion order between the main topic and retry topics.
- Projections do not regress in version.
- Events for the same aggregate are handled according to business policy.

If strict ordering is mandatory for business logic, consider blocking retries or serialized processing by aggregate key; non-blocking retry topics may not satisfy global ordering.

## 15. Testing custom routes by exception or destination

A system may route to different DLTs depending on exception type, tenant, or business domain. For example, data errors might go to `orders-invalid.dlt` while dependency errors go to `orders-transient.dlt`.

When a custom destination resolver exists, tests should cover:

- Each exception category maps to the right destination.
- Unknown exceptions have a clear fallback route.
- Topic names are not constructed from untrusted payloads without validation.
- The DLT destination exists and has enough partitions.
- Consumer/producer ACLs permit publishing to the target topic.
- Original metadata is preserved across custom routes.

Do not unit test the resolver alone. Include at least one integration test verifying records are actually published to the destination chosen by the resolver.

## 16. Testing idempotency on retry routes

Retries mean an event may be processed multiple times. One attempt may commit side effects and then fail before the offset or publication is confirmed. Therefore, handlers must be idempotent.

Common techniques:

- Keep `eventId` stable across main, retry, and DLT topics.
- Store processed `eventId` values in an inbox within the same transaction as side effects.
- Use unique constraints on business keys/`eventId`.
- Pass a stable idempotency key when calling external systems.
- Check aggregate version so stale events are not applied.

Tests should verify that an event delivered multiple times still produces only one reservation, one payment capture, or one projection record per business semantics. Do not merely count listener invocations; assert durable side effects.

## 17. Testing DLT and replay

The DLT holds records that cannot continue automatic retries. An operational workflow may fix data or restore dependencies and then replay records back to the main topic or a dedicated recovery topic.

Replay tests must verify:

1. DLT records retain `eventId`, key, and original metadata.
2. Replay follows an explicit, audited policy.
3. Events are routed back to the right topic/route.
4. Handlers are idempotent so replay does not duplicate already-committed side effects.
5. If the failure persists, the record follows the retry route or DLT again per policy.
6. Replay is bounded and tracks investigation state rather than looping endlessly.

Do not automatically replay the entire DLT after every deployment. Some records may represent invalid data or business rules that new code cannot fix.

## 18. Isolating broker tests and data

Retry route tests easily suffer from leftover state when using fixed topic and group IDs. Do the following:

- Use dedicated topics or a unique prefix per test run.
- Use dedicated consumer group IDs for tests.
- Generate unique `eventId`/keys.
- Read matching records by `eventId` rather than grabbing the first record on the topic.
- Initialize offsets appropriately, usually `earliest` for fresh topics.
- Wait for consumer groups and retry topology readiness before sending.
- Stop test consumers and clean up topics/containers after listeners finish.

If using Embedded Kafka with context caching, ensure broker lifecycle matches the Spring `ApplicationContext`. If using Testcontainers, do not let a test class stop a container while another cached context still holds connections.

Do not delete or reset shared topics while other tests run in parallel. If parallel execution is needed, isolate topics/groups per worker or use separate brokers/containers.

## 19. Embedded Kafka vs. Testcontainers: which to choose?

| Criterion | Embedded Kafka | Kafka Testcontainers |
| --- | --- | --- |
| Suite speed | Usually faster and directly integrated with Spring tests. | Slower due to container startup. |
| Basic retry routing | Suitable for testing retry topics and DLT. | Suitable. |
| Production-like broker config | Limited by embedded test broker. | Can use production-like images/versions. |
| SASL/TLS/ACLs | Limited to test broker capabilities. | Better suited when real config verification is needed. |
| Replication and multi-broker | Not the default option. | Can stand up multi-broker topologies if needed. |
| CI | Requires Java and test dependencies. | Requires Docker/container runtime. |

You can use Embedded Kafka for frequent route tests and a focused set of Testcontainers integration tests for security, broker versions, or replication. You do not need a large cluster for every test when the goal is only verifying exception routing.

## 20. Keeping retry route tests non-flaky

Retry routes depend on schedulers, brokers, and consumer threads. Tests become flaky if assertions rely on hardcoded timings or shared topics.

Principles:

- Use short backoffs in the test profile while preserving stage ordering.
- Use Awaitility with a finite overall timeout.
- Wait for records by specific `eventId` and topic.
- Do not assume exact delivery timestamps; only assert a record did not arrive before a minimum threshold when the test specifically verifies delay.
- Use `AtomicInteger` or thread-safe fixtures for failure plans.
- Do not use `Thread.sleep` for test synchronization.
- Set timeouts wide enough for CI without hanging indefinitely.
- After assertions succeed, wait for related listeners to finish before cleanup.

If verifying backoff, check observed elapsed intervals within a tolerance margin rather than demanding millisecond precision. CI clocks and broker load can cause delivery timing jitter.

## 21. Testing retry routes with transactions

If consumers use Kafka transactions or listeners update a database within transactions, test both routing and commit semantics:

- On success, offsets and side effects commit according to configuration.
- When the handler rolls back, the record is retried or routed per error handler.
- When publishing to a retry topic fails, the original record is not lost under configured semantics.
- When publishing to the DLT fails, recovery does not silently mark the message as processed.
- When the listener committed side effects but offset commit failed, redelivery does not create duplicate side effects.

Do not assume a database transaction and Kafka automatically form a single distributed transaction. If using Kafka transactions, the transaction manager and container must be configured appropriately; if writing to a database and publishing to Kafka, use an outbox or equivalent coordination mechanism.

## 22. Testing failures of the retry route itself

Retry infrastructure can fail too. Test these scenarios:

| Failure | What to verify |
| --- | --- |
| Retry topic missing | Provisioning or auto-creation failure is clearly detected. |
| Lacking permission to publish to retry topic | Error is logged/alerted; record is not treated as successfully processed. |
| Temporary broker disconnect | Producer retries or container recovers per policy. |
| DLT publish failure | Record is retained/recovered per error handler; not silently dropped. |
| Deserializer failure on retry topic | DLT/quarantine captures enough metadata for investigation. |
| Retry consumer not running | Retry topic backlog/lag is observed and alerted. |
| Rebalance mid-retry | Record may be redelivered without duplicating side effects. |
| DLT handler failure | Dedicated retry or intervention policy exists for the DLT. |

Testing these infrastructure faults typically requires broker integration tests plus controlled producer/consumer tests. Do not try to inject every fault into every basic route test; pick representative scenarios so the suite stays stable.

## 23. Observing retry routes in tests and production

To debug routes, log/record these fields:

- `eventId` and `correlationId`.
- Current topic and original topic.
- Consumer group and partition/offset.
- Retry attempt and delivery timestamp.
- Exception category and exception type.
- Next destination or DLT.
- Side-effect outcome and idempotency decision.

Metrics should track record counts per retry topic, consumer lag, DLT entries, retry success rate, and age of the oldest record. A retry topic with a continuously growing backlog can indicate overly long backoff, under-provisioned consumers, or an unrecovered dependency.

Do not log full sensitive payloads or secrets. During investigations, use `eventId` to look up metadata and records in systems with proper access control.

## 24. Common mistakes when testing retry routes

| Test mistake | Consequence | How to fix |
| --- | --- | --- |
| Only verifying listener invocations | Does not prove records reached the right topic. | Read records from retry topics/DLT with a test consumer. |
| Using fixed sleeps | Flaky tests when broker/CI slows down. | Wait for conditions with finite timeouts. |
| Sharing fixed topics/groups across parallel tests | Reading wrong records or offset contention. | Namespace topics/groups per test run. |
| Conflating blocking and non-blocking retry | Assertions target the wrong routing mechanism. | Write separate tests for each error handler style. |
| Checking only that DLT has a record | Could be a stale record or another event. | Assert `eventId`, key, and metadata. |
| Skipping exception classification tests | Business errors retry endlessly. | Test retryable and non-retryable exceptions separately. |
| Assuming global order across retry topics | Tests fail or projections regress state. | Verify version/key handling and ordering contracts. |
| Skipping side-effect assertions | Retries may create duplicates. | Assert inbox/unique constraints and durable outcomes. |
| Ignoring retry/DLT publish failures | Messages can be lost or falsely confirmed. | Test producer/recoverer failure recovery. |

## 25. Retry route testing checklist

- Clarify whether you are testing blocking retries or non-blocking retry topics.
- Declare main topic, retry topic, and DLT topologies explicitly.
- Test retryable exceptions, non-retryable exceptions, and exhausted retry budgets.
- Verify routes using real broker records, not only mock invocations.
- Verify attempts, backoff, and version-specific total delivery count semantics.
- Verify `eventId`, key, original topic, exception metadata, and correlation ID.
- Verify partition mapping and ordering when business logic depends on keys.
- Use Embedded Kafka or Testcontainers suited to the test goal.
- Use dedicated topics, groups, and event IDs to isolate tests.
- Wait for routing using bounded conditions; avoid fixed sleeps.
- Verify DLT and idempotent replay procedures.
- Test retry/DLT publish failures and monitor consumer lag.
- Verify transactions/offset commits neither drop records nor duplicate side effects.
- Monitor retry backlog, DLT volume, and record age in production.

Retry route testing must prove that messages follow the right path based on exception and retry policy, retain necessary metadata, and end in a safe business state. When tests use a real or embedded broker, wait on bounded conditions, isolate topics/groups, and verify both the DLT and durable side effects, systems catch routing bugs, infinite retries, message loss, and duplicate processing early before deploying the event pipeline.
