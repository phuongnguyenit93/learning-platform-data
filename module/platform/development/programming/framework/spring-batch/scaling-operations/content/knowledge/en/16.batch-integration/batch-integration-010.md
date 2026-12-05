# Integration testing Batch and Integration in Spring Batch

## Lesson objectives

A **remote chunking** flow might run cleanly with one worker on a developer's machine yet fail when deployed across multiple JVMs: replies arrive out of order, the manager times out even though the writer committed, requests get redelivered, consumers lose their broker connection, or another worker tries to re-run an active partition. These failures are rarely caught by an `ItemProcessor` unit test or by a single job run returning status `COMPLETED`.

**Batch and Integration testing** must verify both layers:

- **Spring Batch:** `Job`, `Step`, `JobRepository`, `StepExecution`, `ExecutionContext`, transactions, chunks, retries, and restarts.
- **Spring Integration/middleware:** message channels, gateways, adapters, serialization, routing, correlation, timeouts, ACK/redelivery, error channels, and replies.

This lesson belongs to the **Spring Batch Integration** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The ultimate goal is scaling high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures while preserving **data accuracy, thread safety, recoverability, performance, and operability**.

After finishing, you will be able to:

- Design a test matrix from component-level to multi-JVM end-to-end.
- Use `spring-batch-test`, `JobLauncherTestUtils`, and `StepScopeTestUtils` for their intended purposes.
- Test Spring Integration flows in-memory without confusing that with real broker testing.
- Set up RabbitMQ/Kafka tests with Testcontainers and distinguish delivery/ordering guarantees.
- Reproduce out-of-order replies, duplicates, timeouts, and worker crashes before/after commits.
- Verify `JobRepository`, checkpoints, partition identities, and idempotent writers after restarts.
- Write assertions **by business key** instead of only counting messages or checking job status.
- Avoid flaky async tests, build reproducible test data, and collect metrics for scaling.

## 1. “Integration success” must have a verifiable definition

A test that sends a message from manager to worker only proves **a communication path works**. It does not answer:

1. Did the worker read the exact data within its assigned range?
2. Did the DB commit once per business key?
3. Did replies match their exact requests when multiple workers finished out of order?
4. If a reply was lost, can the manager distinguish “unprocessed” from “processed but unconfirmed”?
5. When the job restarts, do checkpoints align with already-committed data?
6. When the broker redelivers, do side effects duplicate?
7. If one partition fails, are `JobExecution` status and the remaining partitions in a sound state?
8. When scaling workers from 2 to 8, does the DB suffer connection or lock contention?

Therefore, a passing test outcome must cover **output correctness, execution state, and recovery behavior**, alongside middleware communication.

### Three distinct observations

| Observed result | What does it prove? | What does it NOT prove? |
| --- | --- | --- |
| Broker received request | Message reached a transport hop per config | That a worker ran and committed |
| Manager received `COMPLETED` reply | Protocol received a matching execution outcome | That all non-transactional side effects ran once |
| `JobExecution` is `COMPLETED` | Framework marked the job finished | That the target has no missing, duplicated, miswritten keys, or missed late data |

**The definition of “PASS” should rest on business invariants**, for instance: the set of `transaction_id` values at the target equals the valid set at the source, normalized values are accurate, and no side effect executed more times than permitted.

## 2. Map of components that need testing

For remote chunking, the typical data path is:

~~~mermaid
flowchart LR
    SRC[("Business source")] --> MR["Manager Reader"]
    MR --> MC["Manager chunk"]
    MC --> OUT["Integration outbound"]
    OUT --> BQ[["Broker request"]]
    BQ --> IN["Worker inbound"]
    IN --> PW["Processor / Writer"]
    PW --> DST[("Business target")]
    PW --> RQ[["Broker reply"]]
    RQ --> AGG["Manager receives/correlates"]
    AGG --> JR[("JobRepository")]
~~~

In remote partitioning:

~~~mermaid
flowchart TB
    M["Manager Partitioner"] --> E["StepExecutions + ExecutionContexts"]
    E --> JR[("JobRepository")]
    E --> RQ[["Request channel"]]
    RQ --> W1["Worker JVM A reads range A"]
    RQ --> W2["Worker JVM B reads range B"]
    W1 --> SRC[("Source DB")]
    W2 --> SRC
    W1 --> DST[("Target DB")]
    W2 --> DST
    W1 --> JR
    W2 --> JR
    W1 -. "Result" .-> REP[["Reply/status"]]
    W2 -. "Result" .-> REP
    REP -.-> M
~~~

**Key difference:** remote chunking ships items/chunks already read by the manager; remote partitioning requires workers to read directly according to `StepExecution`. Tests must not share a “worker = partition” assumption across both models.

A test map must explicitly state **who owns reading, who owns write transactions, who updates metadata, and who awaits replies**.

## 3. A suitable test pyramid for Batch + Integration systems

Do not run every test on multi-JVM Docker setups: they are slow, hard to diagnose, and prone to flakiness. Instead, layer responsibilities:

| Layer | Purpose | Common tools | Limitations |
| --- | --- | --- | --- |
| **Unit tests** | Partition ranges, mappers, retry classifiers, idempotency rules | JUnit 5, AssertJ, fakes | Do not verify container, DB, or broker |
| **Step/component integration** | Reader/processor/writer, `StepScope`, transactions, checkpoints | `spring-batch-test`, test DB | Do not prove over-the-network request/reply |
| **In-memory IntegrationFlow** | Headers, routers, transformers, gateway logic, splitters/aggregators | `spring-integration-test`, channels | No real broker delivery or wire serialization |
| **Broker integration** | Converters, queues/topics, correlation, redelivery, DLQs | Testcontainers RabbitMQ/Kafka | May still run in a single JVM |
| **Distributed end-to-end** | Manager and workers in separate processes, shared `JobRepository`, crash/restart | Multiple JVMs/containers + DB/broker | Heavier; choose scenarios selectively |
| **Load/soak/fault tests** | SLAs, throughput, contention, memory/connection leaks, recovery | Representative environment, metrics | Do not replace correctness assertions |

**Principle:** cheap tests catch bugs fast; multi-JVM tests prove boundaries that in-memory tests cannot see. Never use one small test to declare the entire architecture production-ready.

## 4. Write contracts and invariants before writing test code

Example invoice normalization batch:

- Source has 50,000 records with unique `invoice_id`.
- Processor may filter cancelled invoices per defined rules.
- Writer upserts into `invoice_summary`.
- Batch runs for a pre-fixed `businessDate`.
- Chunks may be redelivered by the broker.
- Workers may die mid-chunk or after commit before replying.

Minimum invariants:

\[
\operatorname{Keys}(\mathrm{target})
=
\operatorname{Keys}(\mathrm{eligibleSource})
\]

For each key `k`:

\[
\mathrm{target}[k]
=
f(\mathrm{source}[k])
\]

and no duplicate records outside contract. If the writer calls an external API, define a separate bound on **valid side-effect invocations**.

### Simple acceptance matrix

| Scenario | Expected Job/Step status | Data invariant |
| --- | --- | --- |
| Happy path | `COMPLETED` | All keys present, accurate values |
| Validly filtered item | `COMPLETED` | Filtered item absent, accurate filter count |
| Non-skippable data error | `FAILED` | Only committed work exists; safe restart |
| Transient error with retry | `COMPLETED` if retry succeeds | No duplicate writes |
| Worker dies mid-transaction | Failed/uncertain status requiring recovery | No half-committed chunks outside transaction |
| Worker dies after commit before reply | Manager may time out or must reconcile | Side effects never doubled |
| Duplicate request/reply | Per protocol and recovery policy | Never completed/written twice |
| Bad/overlapping partition input | Test must detect/fail | Never silently double-writes |

Do not force every failure case to produce the same `BatchStatus`: status depends on failure point, handler setup, and orchestration timing. What must be proven is **an explainable state and accurate recovery**.

## 5. Data fixtures must be deterministic and include edge cases

A good fixture is not just three “happy” rows. Include:

- First and last IDs of every partition, right on `[from, to)` boundaries.
- Two items with the same timestamp but different IDs.
- An item filtered per business rules.
- Malformed data or business-rule violations.
- Two events sharing a business key with different source versions, if permitted.
- A business key in a chunk right near a failure boundary.
- An empty partition and one partition larger than the rest.
- Late-arriving data if watermarks/cutoffs exist.
- Unicode strings, nulls, and large numbers if readers/serializers must support them.

Derive expected outputs from **independent business rules** rather than copying processor logic; if test and production share the same buggy helper, tests can PASS despite wrong answers.

### Example SQL fixture

~~~sql
INSERT INTO invoice_source(invoice_id, business_date, amount_cents, status)
VALUES
  (1, DATE '2026-11-25', 1200, 'PAID'),
  (2, DATE '2026-11-25', 3500, 'CANCELLED'),
  (3, DATE '2026-11-25', 2700, 'PAID'),
  (100001, DATE '2026-11-25', 4900, 'PAID');
~~~

If the rule selects only `PAID`, expected keys are `{1,3,100001}`. Use a fixed snapshot and `businessDate` in tests instead of uncontrolled `LocalDate.now()`.

## 6. Unit test Partitioner before bringing in a broker

In remote partitioning, a range-splitting bug loses or duplicates data even when the broker works flawlessly.

Suppose `Partitioner` returns:

~~~text
partition-0: [1, 50001)
partition-1: [50001, 100001)
partition-2: [100001, 150001)
~~~

Checks:

1. Partition names are deterministic and unique.
2. Every `minInclusive < maxExclusive`.
3. End of the previous partition equals start of the next.
4. Union of intervals covers the exact fixed range.
5. Re-running with the same parameters returns identical partition names and ranges.
6. Does not depend on `Instant.now()` or mutating source data across restarts.
7. Handles empty partitions or partition counts exceeding item counts.

Independent assertion helper sample:

~~~java
static void assertContiguous(
        List<long[]> orderedRanges,
        long expectedFrom,
        long expectedToExclusive) {

    long cursor = expectedFrom;

    for (long[] range : orderedRanges) {
        if (range.length != 2
                || range[0] != cursor
                || range[0] >= range[1]) {
            throw new AssertionError("Gap, overlap or empty range");
        }
        cursor = range[1];
    }

    if (cursor != expectedToExclusive) {
        throw new AssertionError("Incomplete partition coverage");
    }
}
~~~

This is an illustrative Java helper; in real use, convert `Map<String, ExecutionContext>` into an ordered list of ranges and verify partition identities as well.

**Trap:** checking total `readCount` alone is insufficient. Two partitions can double-read 10 records while skipping 10 others and still match the total.

## 7. Testing @StepScope readers with StepScopeTestUtils

`@StepScope` beans pull inputs per `StepExecution`, such as `minIdInclusive` and `maxIdExclusive`. In a plain unit test without an active `StepExecution`, late binding will not work.

The `spring-batch-test` library provides `StepScopeTestUtils` to execute test code inside a deliberately configured step context.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamReader;
import org.springframework.batch.test.MetaDataInstanceFactory;
import org.springframework.batch.test.StepScopeTestUtils;

class RangeReaderScopeTest {

    private final ItemStreamReader<OrderRow> rangeReader;

    RangeReaderScopeTest(ItemStreamReader<OrderRow> rangeReader) {
        this.rangeReader = rangeReader;
    }

    @Test
    void readerUsesAssignedPartitionRange() throws Exception {
        StepExecution step =
                MetaDataInstanceFactory.createStepExecution();

        step.getExecutionContext().putLong(
                "minIdInclusive", 10L);
        step.getExecutionContext().putLong(
                "maxIdExclusive", 20L);

        long count = StepScopeTestUtils.doInStepScope(
                step, () -> {
                    ExecutionContext checkpoint =
                            new ExecutionContext();

                    rangeReader.open(checkpoint);
                    try {
                        long n = 0L;
                        OrderRow item;
                        while ((item = rangeReader.read()) != null) {
                            if (item.id() < 10L || item.id() >= 20L) {
                                throw new AssertionError(
                                        "Reader escaped its partition");
                            }
                            n++;
                        }
                        return n;
                    } finally {
                        rangeReader.close();
                    }
                });

        assertEquals(10L, count);
    }
}
~~~

**Illustrative limitations:** this snippet assumes the test runs inside a Spring test context containing a `@StepScope` reader with appropriate dependency injection, a source table holding the ten IDs `10..19`, an `OrderRow` record with `id()`, and a bean implementing `ItemStreamReader`. With JUnit + Spring Test, register a context (such as `@SpringJUnitConfig` or `@SpringBootTest`) and wire bean injection properly; the class above focuses strictly on the scope check.

### Why test scope separately?

- Catches misspelled `stepExecutionContext` keys.
- Catches readers accidentally using a fixed/singleton range.
- Catches broken boundary predicates (`>= from AND < to`).
- Exercises `ItemStream.open/update/close` contracts.
- Prepares for restart tests with checkpointed `ExecutionContext`.

**Important:** `@StepScope` instantiates per `StepExecution`, **not** per chunk thread. If a multi-threaded step is enabled inside the same `StepExecution`, a stateful reader can still be shared.

## 8. Testing Jobs and Steps with spring-batch-test

With `spring-batch-test`, `@SpringBatchTest` provides utilities such as `JobLauncherTestUtils` and `JobRepositoryTestUtils` inside a Spring test context. This test layer verifies the **Spring Batch workflow** without necessarily requiring distributed middleware.

Illustrative example with Spring Batch 5.x, Spring Boot 3.x, and JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.test.JobLauncherTestUtils;
import org.springframework.batch.test.context.SpringBatchTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBatchTest
@SpringBootTest(classes = BatchTestApplication.class)
class InvoiceJobIntegrationTest {

    @Autowired
    private JobLauncherTestUtils jobLauncherTestUtils;

    @Autowired
    @Qualifier("invoiceJob")
    private Job invoiceJob;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setJob() {
        jobLauncherTestUtils.setJob(invoiceJob);
    }

    @Test
    void completedJobWritesExpectedBusinessKeys()
            throws Exception {

        JobParameters params = new JobParametersBuilder()
                .addString("businessDate", "2026-11-25")
                .addString(
                        "testRunId",
                        UUID.randomUUID().toString())
                .toJobParameters();

        JobExecution execution =
                jobLauncherTestUtils.launchJob(params);

        assertEquals(BatchStatus.COMPLETED,
                execution.getStatus());

        Long count = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM invoice_summary
                WHERE business_date = ?
                """,
                Long.class,
                "2026-11-25");

        assertEquals(3L, count);
    }
}
~~~

**Setup assumptions:** `BatchTestApplication` is the application's test configuration class; an `invoiceJob` bean, `DataSource`, `JobRepository`, and table schemas are initialized. The test must seed its fixture and guarantee isolated data; querying `COUNT` by `businessDate` is safe only when each test has an isolated DB/fixture or reliable cleanup. For parallel test execution, filter by a `testRunId`/tenant namespace or use dedicated database containers.

**Do not stop at `COUNT = 3`:** add assertions for the exact set of `invoice_id`s, normalized amounts, `filterCount`, `writeCount`, `rollbackCount`, and uniqueness constraints. `COMPLETED` status is only a necessary condition, not complete proof.

### When to use launchStep?

`JobLauncherTestUtils.launchStep(...)` is handy for testing an isolated step. However, in remote partitioning, testing a single worker step **does not** verify manager dispatch, request/reply, or multi-partition aggregation logic. Full job/topology tests are still required.

## 9. Testing `ExecutionContext`, checkpoints, and restarts

Spring Batch uses `ExecutionContext` to persist `ItemStream` restart state and `StepExecution` data. Accuracy must be verified at chunk commit boundaries.

A restart test should:

1. Create a `JobInstance` with **fixed `JobParameters`** and an input snapshot.
2. Run the job up to an **intentional failure point**.
3. Confirm the initial run status is `FAILED` or matches the failure mode.
4. Capture read/write counts, committed business keys, and saved checkpoints.
5. Remove the fault condition **without changing identifying `JobParameters`**.
6. Re-launch the job using the restart mechanism under test.
7. Reconcile final outputs against a fault-free baseline.
8. Verify no items were missed and no side effects applied twice.

~~~mermaid
flowchart LR
    A["JobExecution #1"] --> C1["Commit chunk 1"]
    C1 --> C2["Commit chunk 2"]
    C2 --> F["Fail before next chunk"]
    F --> R[("JobRepository checkpoint")]
    R --> B["JobExecution #2: restart"]
    B --> N["Resume from checkpoint"]
    N --> O["Reconcile final output"]
~~~

**Note:** the new `JobExecution` after restart has a new ID while the `JobInstance` still represents the same logical work. Never change `businessDate`, partition ranges, partition names, or the source snapshot while testing a restart of the same `JobInstance`.

### Never “fix” a test by changing `testRunId`

If the first `JobExecution` fails, putting a fresh `testRunId` in **identifying `JobParameters`** creates a brand-new `JobInstance` instead of restarting. The test may write all rows yet fail to prove the prior job's checkpoints actually work.

For each test, generate one unique run key **before the first run**, then **keep that exact key during restart**. Distinguish separate test cases from a restart of the same test.

## 10. Testing Spring IntegrationFlow in-memory

In-memory flows verify **routing, header propagation, transformers, and request/reply logic** without depending on a broker yet. One example uses `DirectChannel` for requests and `QueueChannel` for replies.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.annotation.EnableIntegration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.messaging.support.MessageBuilder;

@Configuration
@EnableIntegration
public class WorkerFlowTestConfig {

    public record WorkRequest(String workId, int value) {}
    public record WorkReply(String workId, int result) {}

    @Bean
    public MessageChannel testRequests() {
        return new DirectChannel();
    }

    @Bean
    public PollableChannel testReplies() {
        return new QueueChannel();
    }

    @Bean
    public IntegrationFlow testWorkerFlow() {
        return IntegrationFlow.from("testRequests")
                .handle((payload, headers) -> {
                    WorkRequest request = (WorkRequest) payload;

                    return MessageBuilder
                            .withPayload(new WorkReply(
                                    request.workId(),
                                    request.value() * 2))
                            .setHeader(
                                    "batchCorrelationKey",
                                    headers.get(
                                            "batchCorrelationKey"))
                            .build();
                })
                .channel("testReplies")
                .get();
    }
}
~~~

Test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(classes = WorkerFlowTestConfig.class)
class WorkerFlowTest {

    @Autowired
    @Qualifier("testRequests")
    MessageChannel requests;

    @Autowired
    @Qualifier("testReplies")
    PollableChannel replies;

    @Test
    void preservesCorrelationAndTransformsPayload() {
        Message<WorkerFlowTestConfig.WorkRequest> request =
                MessageBuilder.withPayload(
                    new WorkerFlowTestConfig.WorkRequest(
                            "work-42", 7))
                    .setHeader(
                            "batchCorrelationKey", "corr-42")
                    .build();

        assertTrue(requests.send(request));

        Message<?> reply = replies.receive(2_000);
        assertNotNull(reply);
        assertEquals(
                "corr-42",
                reply.getHeaders().get("batchCorrelationKey"));

        var result =
                (WorkerFlowTestConfig.WorkReply) reply.getPayload();
        assertEquals("work-42", result.workId());
        assertEquals(14, result.result());
    }
}
~~~

This is an **application test flow**, not a complete remote chunking flow. It proves you can send a request, transform it, and preserve headers across channels **within the same `ApplicationContext`**.

**Do not conclude** from this test that `correlationId`, `replyChannel`, message converters, or Spring Batch Integration payload types will automatically survive RabbitMQ/Kafka. Real transport testing is required.

## 11. Testing headers and correlation at message boundaries

When multiple workers run, reply B can arrive before reply A. Tests must intentionally create that scenario.

~~~text
Request A: correlation=req-A
Request B: correlation=req-B

Reply B arrives first
Reply A arrives later
~~~

Expectations:

- Reply B pairs with `req-B`, never `req-A`.
- Reply A pairs with `req-A`.
- Completed count never increments twice on duplicate replies.
- Late replies arriving after timeout are logged or handled per protocol.
- Application headers survive only when adapters/header mappers are configured.
- Correlation IDs are never reused across active `JobExecution`s within their designed scope.

### Distinguishing ID types

| Identifier | What it is used for | Does NOT replace |
| --- | --- | --- |
| `MessageHeaders.ID` | Message envelope | Business idempotency |
| Request correlation ID | Pairing request/reply | Business transaction ID |
| `sequenceNumber`/`sequenceSize` | Groups managed by splitter/aggregator | DB commit ordering |
| `JobExecution`/`StepExecution` ID | Spring Batch metadata | Deduplication across all restarts |
| Business event ID | Idempotency/reconciliation | Protocol reply channel |
| Trace ID | Observability linking | Execution authorization or business keys |

If a Spring Integration gateway already owns `correlationId`, never overwrite it with a shared group ID; use a separate custom header such as `batchLogicalCorrelationId` for logs. Never assume every Spring Message header serializes across a broker.

## 12. Testing splitters/aggregators, timeouts, and group state

If a flow uses `Splitter`/`Aggregator`, test it independently of Spring Batch request/reply:

1. Items in one group share the same correlation key.
2. Items from two different `JobExecution`s are **never** merged together.
3. Sequences `1/3`, `2/3`, `3/3` can arrive out of order and still assemble accurately.
4. Duplicating one item does not complete the group prematurely.
5. Missing one item triggers timeout/release strategy per policy.
6. JVM crashes mid-aggregation: an in-memory `MessageStore` can lose state.
7. Stale group state never mixes with messages from a new execution after restart.
8. Expiry/cleanup policies prevent unbounded memory growth.

~~~mermaid
flowchart TD
    A["Group X, seq 2/3"] --> G["Aggregator X"]
    B["Group Y, seq 1/2"] --> H["Aggregator Y"]
    C["Group X, seq 1/3"] --> G
    D["Group X, seq 3/3"] --> G
    G --> O["Release X with all three items"]
    H --> P["Wait for remaining items in Y"]
~~~

**Do not use `JobName` alone as a group key** if two runs can overlap. Likewise, an aggregator receiving all replies **does not prove** every business side effect succeeded; check status and target data.

## 13. Why is a real broker needed in integration tests?

`DirectChannel` and `QueueChannel` do not faithfully simulate:

- Over-the-wire serialization/deserialization.
- Exchanges, routing keys, queue bindings, or topic partitions.
- ACK/NACK, offset commits, and redeliveries.
- Consumer concurrency and prefetch.
- Gateway `reply-to` and correlation mappers.
- Message TTL, retention, delayed retries, and DLQs.
- Network disconnects, broker restarts, or cross-process delivery.
- Payload sizes, message size limits, and backpressure.

Therefore, maintain at least one **broker integration test** layer using your project's actual transport. If production uses RabbitMQ, an in-memory Kafka test does not cover RabbitMQ; if production uses Kafka, an AMQP mock does not prove offset and topic semantics.

## 14. Testcontainers example: RabbitMQ and PostgreSQL

The example below only illustrates provisioning a real broker and DB for a Spring Boot test. It does **not** include manager/worker flows; application beans and schema migrations still must be configured in the test context.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class BrokerDatabaseIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management"));

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("postgres:16-alpine"));

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.rabbitmq.host", rabbit::getHost);
        registry.add(
                "spring.rabbitmq.port", rabbit::getAmqpPort);

        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
    }

    @Test
    void infrastructureIsAvailable() {
        // Run the application's real test flow:
        // publish -> consume -> commit -> reply -> assert DB.
        // This test is only the infrastructure skeleton.
    }
}
~~~

### What must be added to turn this into a complete integration test

- Declare exchanges/queues/bindings or broker config matching production.
- Initialize Spring Batch metadata and business schemas.
- Wire inbound/outbound adapters, gateways, and message converters.
- Start manager/worker flows in appropriate contexts.
- Seed fixtures, trigger requests, and await results with a finite timeout.
- Assert business keys, execution statuses, and correlation.
- Test redelivery/DLQ/timeouts according to the transport used.

The example uses standard Testcontainers APIs with Spring Boot 3.x, matching Testcontainers, and Java 17. Image tags are **illustrative placeholders**—pin versions approved by your organization and compatible with production. Tests require a Docker runtime; if CI lacks Docker, use a distinct test layer and never claim broker tests ran.

## 15. When the transport is Kafka

For Kafka, the test environment must provision:

- Appropriate request and reply topics.
- Controlled topic partition counts and consumer groups.
- Real producer/consumer serializers and header mappers.
- Adapter-matching offset commit rules.
- Retry topics/DLTs if used in production.
- Reply-to-request correlation across multiple outstanding requests.
- Lag-drain assertions rather than hard-coded sleeps.

One test must prove **reprocessing a record** when the DB committed before offset commit does not duplicate side effects. Another test must prove **retry topics do not break business ordering** if per-aggregate sequencing applies.

Kafka guarantees log order within **each topic partition**, not across workers committing to a DB concurrently. Keys used for partition routing are **not automatically correlation or idempotency keys**.

Never share one transport-specific assertion suite across RabbitMQ and Kafka assuming ACKs and offsets behave identically. Separate shared **contract tests** (data correctness) from broker-specific **delivery tests**.

## 16. True end-to-end tests with two separate JVMs

A test running manager and worker in the same Spring `ApplicationContext` verifies bean wiring yet **cannot** catch process-boundary bugs.

A stronger test topology:

~~~mermaid
flowchart TB
    M["Manager container/JVM"] --> B[["Broker Testcontainer"]]
    B --> W1["Worker A container/JVM"]
    B --> W2["Worker B container/JVM"]
    M --> JR[("PostgreSQL JobRepository")]
    W1 --> JR
    W2 --> JR
    W1 --> DATA[("Source/target DB")]
    W2 --> DATA
    OBS["Test harness"] --> M
    OBS --> B
    OBS --> JR
    OBS --> DATA
~~~

**Tests must clearly assign each process's role**:

- Manager owns the job/step, adapters, and orchestration policies.
- Workers own handlers, readers/processors/writers, or worker `Step`s per model.
- Processes share the right metadata store when remote partitioning looks up `StepExecution`s.
- All share compatible serializers, message schemas, and library versions.
- Working network aliases/endpoints exist inside the Docker network.
- Logs and readiness checks confirm workers are genuinely ready to consume.

### A typical test flow

1. Start DB and broker containers.
2. Apply metadata and business schema migrations.
3. Start worker processes and await readiness with a timeout.
4. Start the manager process with deterministic `JobParameters`.
5. Poll for terminal status with a deadline.
6. Query the DB and reconcile all outputs.
7. Collect per-`StepExecution` statuses, chunk/reply metrics, and broker state.
8. Stop/clean up processes and test data.

**Container readiness differs from “container running.”** A running container does not guarantee listeners have subscribed, `StepLocator` is populated, or DB schemas are migrated. Wait on real readiness signals rather than fixed sleeps.

## 17. Fault-injection matrix across commit boundaries

Where you inject failures matters more than merely “killing a worker once.”

| Injection point | How to simulate | Outcome to prove |
| --- | --- | --- |
| Before publishing request | Block outbound path | No false success recorded |
| After broker receives, before producer confirm | Cut producer connection | Retries tolerate duplicate publishes |
| After worker receives, before DB transaction | Kill worker | Request recovers per ACK/offset policy |
| Mid-chunk before commit | Throw DB exception or kill worker | Rollback/partial state matches transaction |
| **After DB commit, before ACK/reply** | Kill/disconnect right after commit | **Side effects are never applied twice** |
| After reply publish, before manager receives | Block reply route | Timeouts/late replies reconcile cleanly |
| After manager receives, before recording completion | Crash manager | Restart/reconciliation misses nothing |
| During `JobRepository` update | Simulate metadata DB outage | Status is not mis-marked |
| While multiple partitions run | Kill one worker | Remaining partitions finish; recovery is clear |
| During retry | Restart broker | Durable ledgers/state remain intact |

To inject faults precisely, add **test-only failure hooks** at boundary points; never include data-corrupting hooks in production profiles. When exact hooks are impractical, verify the failure window using integration tests capturing logs and transactions.

**Warning:** in remote chunking and remote partitioning, how the manager concludes failure/recovery depends on Spring Batch Integration version, `PartitionHandler`, and adapters. Tests must verify the actual contract rather than assuming every version behaves identically.

## 18. ACKs, broker delivery, and DB commits must be tested separately

Once a consumer receives a message, at least three states must be observed:

1. **Broker delivery:** request was handed to a consumer.
2. **Business transaction:** worker committed or rolled back.
3. **Delivery acknowledgement/reply:** message ACKed/offset committed and outcome reached the manager.

Never assume all three belong to one atomic transaction.

### “Commit then lose ACK” test

~~~text
T0 Broker delivers R-42
T1 Worker starts transaction
T2 DB commit succeeds
T3 Worker JVM dies before ACK/reply
T4 Broker may redeliver R-42
T5 New worker receives R-42
T6 Ledger/idempotent writer detects already applied
T7 Zero duplicate business effects
~~~

Asserting merely that the worker received the message twice is not enough. Assert **the number of business operations actually applied**.

### “Early ACK then crash” test

If an adapter is configured to ACK before the handler finishes, a worker crash can prevent redelivery. This test exposes **at-most-once / lost work** risks under that config; document and fix the policy before scaling.

### Distinguishing publisher confirms

Publisher confirms prove the broker/producer reached a configured publish-confirm step—they do **not** prove a worker committed or the manager received a reply. Transport tests must assert the exact guarantee level rather than conflating confirmations.

## 19. Idempotency tests must live inside the business transaction

Distributed systems normally have to tolerate **at-least-once delivery** and make side effects safely repeatable. Correlation IDs or `messageId` cannot solve this alone.

For events with an immutable `event_id`, an illustrative ledger schema:

~~~sql
CREATE TABLE applied_event (
    event_id       UUID PRIMARY KEY,
    payload_sha256 CHAR(64) NOT NULL,
    applied_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE account_state (
    account_id     BIGINT PRIMARY KEY,
    balance_cents  BIGINT NOT NULL
);
~~~

A principled safe handling sequence:

1. Start DB transaction.
2. Claim the new event in the ledger via **unique constraint**.
3. If the event already exists, verify payload hash; valid duplicate applies nothing further.
4. If new, update `account_state` per transaction rules.
5. Commit ledger and state update in the same transaction, or roll back both.

**Never just `SELECT` then `INSERT`**: two workers can both observe no row. Use unique constraints, atomic SQL, or proper locking alongside explicit duplicate/conflict handling.

### Key assertions

- Same event delivered twice → balance changes only once.
- Same `eventId` with different payload → raises conflict, never silently ignored.
- Two workers receive the same event concurrently → only one transaction applies the side effect.
- Crash between ledger and update → no “marked but unapplied” state when sharing one transaction.
- Replay in a new `JobExecution` → remains accurate by business event ID.
- Versioned events → older versions never overwrite newer data when business rules forbid it.

**If the writer calls HTTP/APIs**, DB transactions do not automatically cover external APIs. Tests must simulate timeouts **after the API executed the action** and verify idempotency keys, outboxes, or reconciliation jobs.

## 20. Testing retries, backoff, and DLQs

Retries can happen in the producer, broker, handler, Spring Batch items, or job restarts. Do not turn on retries everywhere and check only total attempts.

| Scenario | Test setup | Expected outcome |
| --- | --- | --- |
| Transient DB timeout | Fail first attempt, succeed second | Bounded retry; output written once |
| Invalid payload | Deserialization/validation fails | Never retries forever; error/DLQ per policy |
| Broker disconnect | Drop connection during publish/consume | Confirmed recovery; safe duplicates |
| Lost request ACK | Redelivery | Idempotent writer |
| Late reply | Manager times out before reply arrives | Accurate correlation; never matched to new request |
| Dead-letter | Retry budget exhausted | Alerts, metadata, and runbook |
| DLQ replay | Controlled reprocessing | Never interferes with active executions |
| Widespread downstream outage | Many consumers fail together | Backoff/jitter/backpressure; no retry storm |

### Why test backoff behaviorally?

A setting like `maxAttempts=3` may include the initial attempt plus two retries. Tests should observe:

- Actual handler invocation count.
- Backoff intervals matching policy within reasonable tolerance.
- Which exceptions retry vs. fail immediately.
- Where messages go after exhaustion and what status the manager sees.
- Whether jobs can stop or consumers can pause.
- Whether combined broker + handler + Batch retries exceed budget.

**Avoid long `Thread.sleep()` calls to measure millisecond precision.** Use fake clocks/schedulers for retry unit tests where possible; integration tests should verify trends and bounds within sensible timeouts rather than exact thread schedules.

### DLQ does not mean completed

If a partition request lands in a DLQ, the manager must never silently mark the partition `COMPLETED`. A DLQ stores unprocessable work for investigation—not proof that side effects succeeded. Tests must verify `JobExecution` status, alerts, and replay procedures.

## 21. Testing thread safety when multiple messages hit the same worker JVM

One worker JVM can run multiple inbound consumer threads. Even when each message or `StepExecution` has its own ID, singleton beans can still be shared.

Components to inspect:

- `ItemReader` holding cursor or page state.
- `ItemProcessor` holding mutable buffers or caches.
- `ItemWriter` holding batch accumulators or request builders.
- Mappers/serializers, formatters, and third-party libraries.
- JDBC `Connection`/`ResultSet`/ORM sessions.
- Whether `@StepScope` matches `StepExecution` boundaries.
- Listeners/callbacks holding shared state.
- Rate limiters, circuit breakers, and pool capacities.

**Reminder:** `@StepScope` binds to **`StepExecution`**, not per thread across chunks of a multi-threaded step. In local/remote partitioning, a step-scoped reader isolates ranges per execution, while underlying singleton dependencies can still be shared across threads in one JVM.

### A concurrency verification test

Have 8 worker threads process 8 distinct partitions concurrently using a fixture with non-overlapping business keys. Use a barrier or `CountDownLatch` so workers start together. Assert:

- Each partition reads only its assigned range.
- No business key is written twice outside intentional replays.
- Readers never leak cursors or state between two `StepExecution`s.
- Writers/SDKs never mix outputs across items.
- Total connections and heap stay within budget.
- When one worker fails, other workers' shared state stays intact.

A passing load test does not prove absence of races; library thread-safety docs and object graphs must still be audited.

## 22. Testing ordering when business rules require it

Not every job needs commit ordering; many batches only require accurate final state per independent key. Yet for event-sourced projections, delta balances, or state machines, ordering by `aggregateId` can be mandatory.

Example:

~~~text
order-42 / seq=1 CREATED
order-42 / seq=2 PAID
order-42 / seq=3 SHIPPED
~~~

Place two chunks on two workers so the chunk with `seq=3` finishes before `seq=2`. Expectations:

- If business rules require every transition, `seq=3` **must not apply** while `seq=2` is missing.
- Sequence guards/gap handling or key affinity enforces per-order sequencing.
- Retries/requeues never drop older events.
- Duplicate `seq=2` never triggers the transition twice.
- Out-of-order replies still match their requests, though that is no substitute for business ordering.

**Broker FIFO does not guarantee DB commit order** when multiple consumers run concurrently. Tests must assert final DB state and applied sequences, not just message receipt order.

## 23. Asynchronous tests need reliable synchronization

Common pitfall:

~~~java
sendMessage();
Thread.sleep(2000);
assertDatabase();
~~~

On slow CI runners, 2 seconds may not suffice; if a handler failed while messages sit in a queue, tests become flaky. Never rely on fixed sleeps as primary completion checks.

### Use conditions + deadlines

Example with Awaitility:

~~~java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Integer count = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM invoice_summary
                WHERE business_date = ?
                """,
                Integer.class,
                "2026-11-25");

        assertEquals(3, count);
    });
~~~

This snippet runs inside a test already configured with `JdbcTemplate` and an isolated fixture. `Awaitility` is an additional test dependency, not bundled by default in every Spring Batch project.

### What should completion conditions check?

- `JobExecution` reached the expected terminal status.
- All expected work IDs have resolved outcomes.
- Business keys/outputs reconciled.
- Broker holds zero in-flight requests for the test case.
- DLQ is empty **if** the test expects zero failures.
- Replies/late replies recorded per protocol.

**Waiting only until `count` hits 3 is not enough** if a stray worker could write a fourth row afterward. To prove a stable final result, combine terminal execution status with drained message boundaries rather than a transient condition.

### Barriers for deterministic fault timing

Use `CountDownLatch` or test hooks to pause Worker A right before commit, let Worker B finish, then release Worker A. This reproduces out-of-order replies deterministically instead of hoping the OS scheduler orders them for you.

## 24. Isolation between tests and JobRepository

Spring Batch persists metadata across runs. One test leaving a `COMPLETED` `JobInstance` can block subsequent runs with the same identifying `JobParameters` or trigger expected exceptions.

Enforce isolation rules:

- Give each test case distinct identifying `JobParameters`, **except** restart tests that must preserve them.
- Give each test its own schema/DB container or deliberate cleanup.
- If using `JobRepositoryTestUtils` to delete metadata, limit it to test-owned data with zero running executions.
- Never run arbitrary `DELETE FROM BATCH_*` cleanup on shared DBs.
- Never wipe business data while keeping `JobRepository` state and claim restarts work.
- When running tests in parallel, avoid sharing `businessDate`, queues, or consumer groups that collide.
- Use distinct queue/topic names, consumer groups, and run keys, or isolate test infrastructure.

### Never run fault tests concurrently unchecked

If Test A kills a worker in a container shared by Test B, Test B will fail randomly. For fault injection, prefer **a dedicated topology per test** or serialize tests sharing infrastructure.

### Difference between reset and restart

- **Resetting test data:** wipes state for a fresh scenario; normally starts a new `JobInstance`.
- **Restart test:** preserves metadata and committed work from a failure to verify resuming **the exact same logical work**.

Never mix both in one test and misjudge checkpoints.

## 25. Observability supporting tests and debugging

When a test runs for 30 seconds and times out, a log saying “worker failed” is useless. Capture checkpoints:

| Milestone or metric | Question |
| --- | --- |
| `JobExecution` ID, `StepExecution` ID | Which Spring Batch work unit? |
| Partition name / window/range | Which input slice does the worker own? |
| Request correlation ID | Which request does this reply belong to? |
| Publish timestamp | Did the manager dispatch the work? |
| Broker queue age / lag | How long has the request waited? |
| Worker receive/start timestamp | Is an inbound consumer active? |
| Chunk transaction duration | Is the worker slow in the DB or CPU? |
| DB commit/rollback counts | Did transactions fail or commit? |
| Reply publish/receive timestamps | Is delay in replies or workers? |
| ACK/redelivery/offset status | Could the message be redelivered? |
| Retry attempts / DLQ | Was the error recovered or quarantined? |
| Connection wait / lock wait | Is contention rising as workers scale? |

Example log:

~~~text
jobExecutionId=9301
stepExecutionId=9350
partitionName=partition-4
logicalWorkId=chunk-0071
correlationId=run-9301-step-9350-chunk-71
workerInstance=batch-worker-02
requestReceivedAt=2026-11-26T02:12:03Z
chunkCommitted=true
replyPublished=false
redeliveryCount=1
recoveryAction=RECONCILE
~~~

Illustrative data. Never log tokens, sensitive payloads, or PII. Keep dynamic IDs in **structured logs/traces**; avoid exposing them as high-cardinality metric labels.

## 26. Measuring throughput without ignoring correctness

A distributed benchmark must separate **attempted work** from **validly committed business data**.

\[
R_{\mathrm{useful}}
=\frac{N_{\mathrm{valid\ committed\ items}}}
{T_{\mathrm{end-to-end}}}
\]

If 20% of messages are retried, `messages_processed_total` rises without any real gain in business throughput.

### Numbers to compare together

- Total `JobExecution` duration, not just single worker step durations.
- `readCount`, `writeCount`, `filterCount`, `skipCount`.
- Business key reconciliation and content checksums.
- p50/p95/p99 chunk duration, queue age, and request-to-reply latency.
- In-flight chunks, retries, rollbacks, duplicates, and DLQ counts.
- CPU, heap/GC, connection pool waits, DB I/O, and lock waits.
- Worker JVM counts, consumer threads, partition counts, and chunk sizes.
- Restart duration and crash-recovery time.

### Change one variable at a time

When scaling from four to eight workers, keep the dataset, DB sizing, chunk size, and retry policy fixed before drawing conclusions. Changing indexes, worker counts, and broker prefetch simultaneously makes it impossible to know which change helped.

**A benchmark counts as PASS only when outputs are accurate.** A fast configuration that drops or duplicates items is never good performance.

## 27. Real-world scenario: 18 million transactions and eight workers

A system must process **18,000,000 transactions** in **35 minutes**. The manager reads by business date, builds 500-item chunks, and ships them via RabbitMQ to workers for normalization and writing to the target DB.

Ideal minimum throughput:

\[
R_{\mathrm{required}}
=\frac{18,000,000}{35\times60}
\approx 8,571\ \mathrm{items/s}
\]

Ideal chunk count with no filtering and full 500-item chunks:

\[
N_{\mathrm{chunks}}
=\frac{18,000,000}{500}=36,000
\]

Computed numbers are idealized: real runs add startup, message waits, retries, transactions, and finalization overhead.

### Layered test design

**Level 1 — Unit/Step tests**

- Reader returns exact transactions for the date.
- Processor normalizes accurately and filters per policy.
- Writer uses appropriate business keys/unique constraints.
- Step persists checkpoints and restarts cleanly after pre-commit failures.

**Level 2 — In-memory IntegrationFlow**

- Manager-side transformer/gateway routing is valid.
- Correlation headers are not overwritten.
- Worker handlers receive expected payload/metadata types.
- Replies A and B can arrive out of order and still match properly.

**Level 3 — RabbitMQ + PostgreSQL Testcontainers**

- Requests traverse real queues and reach workers.
- Payloads convert accurately and replies return.
- ACK/redelivery obeys adapter policies.
- DLQ/error handling triggers on schema errors or exhausted retries.
- Zero duplicate side effects on duplicate messages.

**Level 4 — Two or more JVMs**

- Manager and workers run in separate processes.
- Worker A dies mid-chunk; Worker B continues independent work.
- Manager times out when a reply is lost without mis-rewriting committed data.
- Job restart preserves the input snapshot/cutoff.

### Hypothetical benchmark results

| Configuration | Useful throughput | Approximate N/R time | Data result |
| --- | ---: | ---: | --- |
| Sequential step | 3,500 items/s | 85.7 min | PASS |
| 2 workers | 6,500 items/s | 46.2 min | PASS |
| 4 workers | 9,200 items/s | 32.6 min | PASS |
| 8 workers | 11,600 items/s | 25.9 min | PASS |
| 12 workers | 11,800 items/s | 25.4 min | PASS, but DB waits rise |
| 8 workers, duplicates without idempotency | 12,000 items/s reported | Untrustworthy | **FAIL** |

These are **hypothetical figures** for learning evaluation, not official Spring Batch benchmarks. `N/R` is only an estimate and must be compared against full end-to-end `JobExecution` duration.

### The most critical failure window

In the test, Worker 3 commits the chunk containing `transaction_id=9421`, then gets killed before its reply reaches the manager. Broker or manager recovery logic may re-evaluate the request. The test must verify:

- Record `transaction_id=9421` is not written twice.
- Normalized values are not corrupted.
- Manager never mistakes the next chunk's reply for the delayed chunk.
- `JobRepository`/manager state remains explainable.
- Upon restart, every valid transaction ID is processed completely.

Without this test, a system can hit target throughput yet fail to prove **reliability under real crashes**.

## 28. CI/CD test matrix scenarios

A test suite can be organized by cost:

| CI tier | When it runs | Scope | Criteria |
| --- | --- | --- | --- |
| **Fast tests** | Every commit | Partitioners, processors, idempotency rules, header mapping | Under tight timeout, deterministic |
| **Batch integration** | Every pull request | `JobLauncherTestUtils`, test DB, reader/writer, `StepScope` | Status + data assertions |
| **Messaging integration** | Every PR or integration pipeline | Broker Testcontainers + adapters + workers | Serialization, request/reply, retries |
| **Distributed fault suite** | Pre-release or targeted pipeline | 2+ JVMs, DB/broker, kill/restart | Zero lost or duplicated data |
| **Performance/soak** | Scheduled / before architectural changes | Representative data, monitoring | SLA and resource budgets |
| **Disaster recovery drill** | Operational schedule | Broker/DB/JVM outages, replays | Executable runbook |

Do not cram everything into one massive `@SpringBootTest`. Focused failing tests are easier to diagnose and far less flaky.

### What should test reports retain?

- Application commit/version and Spring Batch/Integration dependencies.
- Broker/DB container config and message converters.
- Dataset ID, seed, business cutoff, and record counts.
- `JobParameters`, `JobExecution`/`StepExecution` IDs.
- Worker JVM counts, consumer concurrency, chunk size/partition counts.
- Fault injection points and timestamps.
- Invariant/expected outputs, actual counts, missing/duplicate keys.
- Correlation logs for failing requests/replies.
- Run duration, queue lag, DB wait times, and recovery status.

You do not need to archive raw sensitive payloads; record IDs and checksums suffice for debugging.

## 29. Common mistakes when testing Batch + Integration

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Asserting only `BatchStatus.COMPLETED` | Business data can still be wrong | Reconcile keys/values/side effects |
| Using only in-memory channels | Misses ACKs, serialization, redelivery | Add real broker integration tests |
| Running manager and worker in one JVM and calling it a remote test | Misses process/network boundary bugs | Test with at least two JVMs for distributed designs |
| Using `Thread.sleep(2000)` to wait for results | Flaky tests or bloated CI times | Poll conditions + deadlines |
| Testing restart with new identifying `JobParameters` | Does not restart the same `JobInstance` | Keep params identical across retry/restart |
| Sharing a test database without cleanup | Cross-test data pollution | Isolate fixtures or databases |
| Wiping `JobRepository` before a restart test | Destroys the checkpoints being verified | Keep metadata from the failed run |
| Counting `writeCount` alone | Duplicates and gaps can cancel out | Inspect the exact set of business keys |
| Skipping commit-then-crash tests | Misses critical duplicate window | Kill after commit before ACK/reply |
| Treating broker ACK as DB commit | Misunderstands delivery semantics | Observe both boundaries independently |
| Using correlation ID as idempotency key | Retries across executions can double-write | Use durable business keys |
| Unbudgeted multi-layer retries | Retry storms and backlogs | Classify errors and cap attempts |
| Testing worker step without manager | Unverified dispatch and aggregation | Test manager–broker–worker topology |
| Skipping reader scope tests | Concurrent runs can read duplicates | Test `StepScope`/partition bounds |
| Skipping DB metrics | Mistaking more workers for more capacity | Measure I/O and lock/connection waits |
| Sharing worker containers across fault tests | Cross-test interference and flakiness | Isolate topologies or serialize |
| Ignoring late replies | Mis-matching later requests | Enforce correlation and timeout policies |
| Treating DLQ as completion | Lost business work | Assert job state and replay runbooks |

## 30. Checklist before accepting an integration test suite

- [ ] Accurately modeled remote chunking or remote partitioning topology.
- [ ] Locked business invariants, input snapshots, and expected outputs.
- [ ] Unit tests for `Partitioner` and non-overlapping data boundaries.
- [ ] `StepScope` tests confirming readers receive exact `ExecutionContext`.
- [ ] Batch tests running Jobs/Steps via `JobLauncherTestUtils` or equivalent APIs.
- [ ] Restart tests keep identifying `JobParameters` unchanged.
- [ ] In-memory `IntegrationFlow` tests for routers/headers/transformers.
- [ ] Real broker tests for serialization, ACKs/offsets, retries, and reply routing.
- [ ] At least one distributed test with manager and workers in separate JVMs.
- [ ] Tests for out-of-order replies matching their exact requests.
- [ ] Tests for duplicate requests and duplicate replies.
- [ ] Tests killing workers before commit, and after commit before ACK/reply.
- [ ] Idempotency/unique constraints/ledgers or equivalent guards for side effects.
- [ ] Tests for DLQs/poison messages and retry budget limits.
- [ ] Tests for timeouts/late replies and reconciliation.
- [ ] Thread-safety checks across readers/processors/writers and singleton SDKs.
- [ ] No fixed `Thread.sleep` used as primary success criteria.
- [ ] Data isolation, schema migrations, and cleanup between tests.
- [ ] Metrics for read/write/rollback, queue lag, request-to-reply, and DB waits.
- [ ] Benchmarks PASS only when data stays accurate after fault injection and restarts.
- [ ] Failure reports retain IDs/correlation needed to reproduce.
- [ ] CI test scope fits time and infrastructure budgets.

## 31. Self-check questions

**1. Why is an `ItemProcessor` unit test insufficient to confirm remote chunking works?**

Because it does not test broker serialization, request/reply, transactions, ACK/redelivery, manager timeouts, or behavior when multiple workers finish out of order. You also need flow, broker, and multi-JVM tests.

**2. A `JobExecution` finishes `COMPLETED`, yet the target holds 99,999 records instead of 100,000. What should the test conclude?**

FAIL. Framework status does not substitute for business data. Find the missing business key and trace the cause across readers, partitions, filters/skips, transactions, or retries.

**3. Why must you test killing a worker after DB commit but before replying?**

Because it represents an uncertain-state window: the manager never received confirmation while the side effect already happened. Redelivery or restart will re-apply it if the writer is not idempotent.

**4. What does `StepScopeTestUtils` help verify?**

It creates a `StepExecution` context for test code, verifying late binding from `stepExecutionContext`, reader state, and `ItemStream` behavior. It does not prove transport over a broker.

**5. Why does supplying new `JobParameters` on the second run fail to prove restart?**

Changing identifying parameters makes Spring Batch create a different `JobInstance`. A restart must resume the exact same logical work, preserving metadata and already-committed data from the failed run.

**6. Does passing an in-memory `IntegrationFlow` test prove Kafka/RabbitMQ header mappers are right?**

No. Message converters, property mapping, and wire byte encoding are only verified by real transport/integration tests.

**7. When testing reply B arriving before A, what is the single most important assertion?**

B matches request B and A matches request A, duplicate responses are never counted twice, and business commit order is never inferred from reply arrival.

**8. Why is `COUNT(*) = N` insufficient?**

Missing keys and duplicate keys can cancel each other out. Verify the unique set of keys, per-key values, and uniqueness constraints.

**9. Why does a worker JVM with 8 consumers still require thread safety even when remote partitioning uses multiple processes?**

Because consumers inside the same JVM can concurrently access unsafe singleton readers/processors/writers/SDKs. Separate JVMs do not share heaps, yet one JVM still runs multiple threads.

**10. Can a DLQ be treated as successfully completing a partition?**

Not by default. A DLQ quarantines failing messages; the manager/job must retain failed/incomplete status per contract with a replay/reconciliation runbook.

**11. Why use condition + timeout polling instead of fixed sleeps in async tests?**

Because scheduler and CI latency varies. Polling on expected state reduces flakiness and gives clear diagnostics on timeout.

**12. Scaling from 4 to 8 workers boosts throughput by 10% while DB lock waits quadruple. Should you declare scaling successful?**

Not yet. Check SLAs, useful throughput, correctness under retries/restarts, acceptable resource headroom, and stability. Four workers may be the lower-risk choice.

**13. How do remote partitioning and remote chunking differ in test cases?**

Remote partitioning must verify per-partition `StepExecution`/`ExecutionContext` and workers reading their ranges; remote chunking verifies manager reading/chunking, broker requests/replies, and worker processing/writing. Never apply the same worker `StepExecution` assumptions to both.

**14. An event already committed, and the same `eventId` arrives again with a different payload. What must the test do?**

Raise a business conflict rather than silently treating it as a valid duplicate. Ledgers or version checks must distinguish identical ID/payload from conflicting content under the same ID.

---

**Takeaway:** **Integration testing Batch and Integration means testing correctness across JVM, broker, transaction, and checkpoint boundaries**. Start with deterministic fixtures and invariants, use `spring-batch-test` for execution and `StepScope`, use in-memory flows for routing, then use real brokers and multiple JVMs to verify delivery, correlation, timeouts, retries, crashes, and restarts. Results are trustworthy only when **`JobRepository` holds consistent state, business data reconciles, side effects repeat safely, and throughput meets SLA**.
