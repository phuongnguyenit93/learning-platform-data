# Testing Scope in Spring Batch Partitions

> **Chapter:** Step scope
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed patterns. This lesson guides you through testing bean/state isolation per worker `StepExecution`, while verifying concurrency, checkpointing, retry/restart, and data correctness.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **singleton**, `@JobScope`, `@StepScope`, and how Spring Batch manages the lifecycle of a target bean inside a worker partition.
2. Use `StepScopeTestUtils.doInStepScope(...)` with mock `StepExecution` instances to verify **late binding** from `stepExecutionContext` and state isolation.
3. Write integration tests running multiple partitions concurrently, verifying each worker processes only data within its assigned scope.
4. Inject a failure in one worker, restart the same `JobInstance`, and verify `COMPLETED` partitions are not improperly re-executed against policy.
5. Distinguish in-JVM scope tests from testing **thread safety**, idempotency, and transactions across the whole system.

## 1. Why Must Scope Be Tested When Partitioning?

The manager of a partitioned step can spawn multiple worker `StepExecution` instances sharing **the same `Step` definition**. Each worker carries its own context, for example:

| Worker | Partition key | `ExecutionContext` | Data to process |
| --- | --- | --- | --- |
| A | `tenant-A` | `tenantId=A`, `minId=1`, `maxIdExclusive=1001` | Tenant A orders, ID `[1,1001)` |
| B | `tenant-B` | `tenantId=B`, `minId=1001`, `maxIdExclusive=2001` | Tenant B orders, ID `[1001,2001)` |

If the reader/processor is a singleton holding a mutable `currentTenant` field, worker B can overwrite the value worker A is using. Such **cross-talk** bugs rarely appear in sequential runs yet surface once worker count grows.

~~~mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner: name + ExecutionContext"]
    P --> H["PartitionHandler"]
    H --> A["Worker StepExecution A"]
    H --> B["Worker StepExecution B"]
    A --> PA["@StepScope Target A<br/>tenant=A; state A"]
    B --> PB["@StepScope Target B<br/>tenant=B; state B"]
    PA --> DA["Only A's data"]
    PB --> DB["Only B's data"]
~~~

A meaningful test must prove **both halves**: (1) target beans for two `StepExecution`s do not mix state, **and** (2) readers/writers actually process the right data. Checking only job status `COMPLETED` or item counts is insufficient.

### Error Types to Distinguish

| Error | Symptom | Does a scope test catch it automatically? |
| --- | --- | --- |
| Shared mutable singleton | A's tenant/cursor gets modified by B | Potentially, when checking instance/state or forcing interleaving |
| Overlapping partition ranges | Same ID read by two workers | **No**; requires testing the partitioner, SQL predicates, and inputs |
| Stateful reader multi-threaded inside **one** worker | Cursor/checkpoint race condition | **Not automatically**; `@StepScope` does not create targets per thread |
| Worker retry causes duplicate writes | DB reflects two side effects for one event | Requires testing transactions and destination idempotency |
| Reused `ThreadLocal`/MDC | Logs or routing carry the previous worker's tenant | Requires testing thread reuse and cleanup |
| Remote workers sharing an output file | Different JVM workers overwrite the file | Requires testing shared resources/namespacing at destination |

## 2. Understanding the Lifecycle Before Writing Tests

`@StepScope` creates **a target bean per active `StepExecution`**, mediated by a scoped proxy in the Spring container. The proxy is a single bean injected once, while **the target behind the proxy** swaps depending on the active step execution.

~~~text
One proxy bean: ordersReader (injected into the worker Step definition)
    |
    +-- StepExecution A active --> target reader A
    |
    +-- StepExecution B active --> target reader B
~~~

Consequently:

- **Two identical proxy references do not prove two workers share a target.** Inspect target state/identity when active inside each scope.
- **Two distinct `StepExecution`s must bind separate data.** `@Value("#{stepExecutionContext['tenantId']}")` evaluates when the target is created inside step scope, not at application startup.
- **One `StepExecution` can use multiple chunk threads.** Those threads still belong to **the same step execution**, and thus can share the same step-scoped target; thread safety must be verified separately.
- **`@JobScope` does not replace `@StepScope`.** Job-scoped beans live per `JobExecution`, do not create separate instances per partition, and carry caveats in multi-threaded/partitioned steps.
- **`StepExecutionId` differs from the partition key.** When a partition restarts, a new execution ID can appear even though the partition name and range remain unchanged.

| Test Level | Purpose | Suitable Tools |
| --- | --- | --- |
| Plain Java unit test | Verify transformation logic, predicates, and keys | JUnit 5; no Spring context needed |
| Scope-focused Spring test | Verify late binding, per-execution instance/state | `StepScopeTestUtils`, mock `StepExecution` |
| Partition integration test | Run manager + workers and inspect data/metadata | `@SpringBatchTest`, `JobLauncherTestUtils`, or `JobOperator` |
| Concurrency/stress test | Uncover races when multiple workers run together | Multi-slot `TaskExecutor`, latches/barriers, repeated runs |
| Restart/failure test | Verify checkpoints, statuses, and proper skip of completed slices | Real `JobRepository`, controlled failures, restart same `JobInstance` |

Progress from small, easy-to-diagnose scope tests to full integration tests. Small tests prove **bean lifecycle**; integration tests prove **job correctness**.

## 3. Setting Up the Spring Batch Test Suite

For a Gradle project using Spring Batch 5.x and JUnit 5, include the test support libraries (versions typically managed by Spring Boot dependency management):

~~~groovy
dependencies {
    implementation 'org.springframework.batch:spring-batch-core'

    testImplementation 'org.springframework.batch:spring-batch-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

This is a dependency example for a **Spring Boot + Gradle** project; Batch applications do not strictly require Boot. With Maven or plain Spring, use equivalent dependencies and appropriate context/JUnit wiring. Real test suites may need H2/Testcontainers and a database driver to back `JobRepository` and readers/writers.

Key utilities to know:

- `StepScopeTestUtils.doInStepScope(stepExecution, callable)`: activates a `StepExecution` for the duration of the callback, then cleans up scope bindings.
- `StepScopeTestExecutionListener`: supplies a `StepExecution` to test methods via the Spring Test lifecycle.
- `@SpringBatchTest`: registers Batch test utilities/listeners, commonly exposing `JobLauncherTestUtils` and scope test listeners.
- `JobLauncherTestUtils.launchJob(...)` or `launchStep(...)`: executes a job/step configured in the application context; ensure the right job/step bean is selected.
- `JobExplorer`: queries persisted metadata without modifying Batch tables directly.

**For tests focused solely on scoped beans**, you can spin up a minimal Spring Test context and register `StepScope` without launching a real job. For restart tests, use a real repository and transactions because simple in-memory mocks rarely simulate `JobInstance` history accurately.

## 4. Test A: Two `StepExecution`s Receive Two Different Targets

This is the core test. We construct two `StepExecution` instances with different IDs, pass distinct `tenantId` values, and invoke **the same scoped proxy** inside both scopes.

### 4.1. Test Bean With Per-Step State

~~~java
import java.util.UUID;

public class PartitionProbe {
    private final String tenantId;
    private final String targetId = UUID.randomUUID().toString();
    private int calls;

    public PartitionProbe(String tenantId) {
        this.tenantId = tenantId;
    }

    public String tenantId() {
        return tenantId;
    }

    public String targetId() {
        return targetId;
    }

    public int increment() {
        return ++calls;
    }
}
~~~

`targetId` serves purely as an instance marker inside **tests**; never use this UUID as a partition name or idempotency key in production jobs. The `calls` field is intentionally mutable to verify it is **not shared across two workers**.

### 4.2. JUnit 5 With `StepScopeTestUtils`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.scope.StepScope;
import org.springframework.batch.test.StepScopeTestUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(PartitionScopeTest.Config.class)
class PartitionScopeTest {

    @Autowired
    private PartitionProbe probe; // Scoped proxy, not a fixed target.

    @Test
    void targetAndStateAreIsolatedPerWorker() throws Exception {
        JobExecution jobExecution = new JobExecution(42L);

        StepExecution a = new StepExecution(
                "ordersWorkerStep:tenant-A", jobExecution, 101L);
        a.getExecutionContext().putString("tenantId", "A");

        StepExecution b = new StepExecution(
                "ordersWorkerStep:tenant-B", jobExecution, 102L);
        b.getExecutionContext().putString("tenantId", "B");

        String targetA = StepScopeTestUtils.doInStepScope(a, () -> {
            assertEquals("A", probe.tenantId());
            assertEquals(1, probe.increment());
            assertEquals(2, probe.increment());
            return probe.targetId();
        });

        String targetB = StepScopeTestUtils.doInStepScope(b, () -> {
            assertEquals("B", probe.tenantId());
            assertEquals(1, probe.increment()); // Fresh state, not 3.
            return probe.targetId();
        });

        assertNotEquals(targetA, targetB);
    }

    @Configuration
    static class Config {

        // Register StepScope for a minimal Spring Test context.
        @Bean
        static StepScope stepScope() {
            return new StepScope();
        }

        @Bean
        @StepScope
        PartitionProbe partitionProbe(
                @Value("#{stepExecutionContext['tenantId']}")
                String tenantId) {
            return new PartitionProbe(tenantId);
        }
    }
}
~~~

**Interpreting the assertions:**

1. Both callbacks invoke `probe`, which is **a proxy injected once**.
2. While `StepExecution A` is active, its target has `tenantId=A` and increments the counter from 0 to 2.
3. While `StepExecution B` is active, a different target has `tenantId=B` and its counter starts at 0.
4. Two distinct `targetId` values prove the target is not a singleton in this test context.

`StepScopeTestUtils` ensures step context activation and cleanup around each callback. Never invoke methods on a scoped proxy **outside an active step scope** and mistake "Scope 'step' is not active" for a partitioning bug; that is the expected behavior when no execution context exists.

**Limitation of this test:** Both scopes are activated **sequentially**. The test verifies binding and lifetime, yet does not force concurrent execution and therefore **does not prove the absence of races** in other singletons or helpers.

## 5. Test B: Using `StepScopeTestExecutionListener`

If a test method needs only **one** worker context, you can use `StepScopeTestExecutionListener`, enabled via `@SpringBatchTest` or registered via Spring Test. The test class provides a `getStepExecution()` method for the listener to supply context:

~~~java
// Illustrative skeleton: uses the same Spring Test context with a @StepScope bean.
public StepExecution getStepExecution() {
    JobExecution job = new JobExecution(99L);
    StepExecution worker = new StepExecution(
            "ordersWorkerStep:tenant-A", job, 199L);
    worker.getExecutionContext().putString("tenantId", "A");
    return worker;
}

@Test
void readerReceivesParameterViaLateBinding() {
    assertEquals("A", probe.tenantId());
}
~~~

This snippet **is not a standalone test class**: it belongs inside a class configured with the listener and corresponding `probe`. When comparing two different `StepExecution`s inside a single test, explicitly calling `StepScopeTestUtils.doInStepScope(...)` as in Section 4 is clearer. Never rely on thread names to fake step contexts.

## 6. Test C: Integration Test With Real Manager and Workers

A scope-focused test can pass while manager partitioning still **reads overlapping data**. For instance, a separate reader is created per worker, yet the SQL forgets `minId`/`maxId`: both readers run `SELECT * FROM orders`.

For integration tests, mirror production configuration closely:

~~~mermaid
flowchart TB
    T["JUnit / JobLauncherTestUtils"] --> J["Job"]
    J --> M["Partition manager"]
    M --> S["Partitioner: tenant-A, tenant-B"]
    S --> H["TaskExecutorPartitionHandler<br/>at least 2 worker slots"]
    H --> A["StepExecution A<br/>@StepScope reader A"]
    H --> B["StepExecution B<br/>@StepScope reader B"]
    A --> DB[("Test database")]
    B --> DB
    DB --> V["Assertions: ranges, output,<br/>partition status, duplicates"]
~~~

A typical integration test skeleton:

~~~java
@SpringBatchTest
@SpringJUnitConfig(classes = PartitionedOrdersJobConfig.class)
class PartitionedOrdersJobIntegrationTest {

    @Autowired
    private JobLauncherTestUtils jobLauncherTestUtils;

    @Autowired
    private JobExplorer jobExplorer;

    @Test
    void workersDoNotCrossReadEachOthersData() throws Exception {
        // Prepare test data for A/B with known business keys and row counts.
        // PartitionedOrdersJobConfig must define Job, reader/writer,
        // JobRepository, and transaction manager for the test.
        JobParameters parameters = new JobParametersBuilder()
                .addString("testRunId", "partition-isolation-001")
                .toJobParameters();

        JobExecution execution =
                jobLauncherTestUtils.launchJob(parameters);

        assertEquals(BatchStatus.COMPLETED, execution.getStatus());

        // The most important assertions check DESTINATION data:
        // - all A events written with tenant A, B events with tenant B;
        // - each business key appears strictly per business rules;
        // - source and target ID sets match, with zero gaps or overlaps.
        // Inspect JobExplorer/StepExecution for additional error/progress info.
    }
}
~~~

This is an **integration skeleton to complete with SQL fixtures and real configuration beans**, not a standalone runnable Java file. With Spring Batch 5.x, verify `JobLauncherTestUtils` selects the intended `Job` when multiple jobs exist in the application context. Avoid reusing the same identifying `JobParameters` across independent tests without cleaning the database, since Batch can reject re-running an already completed `JobInstance`.

### What Should You Assert?

| Assertion Scope | Example |
| --- | --- |
| Worker identity | Every `StepExecution` carries the exact partition name and context |
| Zero overlap | `input(A) ∩ input(B) = ∅` by business key |
| Full coverage | `input(A) ∪ input(B)` equals the expected input set |
| Zero cross-talk | A's output contains no tenant/file/routing key belonging to B |
| Counters | `readCount`, `writeCount`, filter/skip match business expectations |
| Destination outcome | Unique business keys, checksums/totals, accurate insert/update/no-op row counts |
| Status | Manager and workers reach `COMPLETED` in passing tests |

Checking total `writeCount` **does not prove** all records were freshly inserted: a writer may use `ON CONFLICT DO NOTHING` or trigger multiple side effects per item. Assertions on business outcomes matter more than assertions on metrics.

## 7. Test D: Forcing Concurrency to Expose Cross-Talk

Running an integration test with a single-threaded executor can mask races. When hunting for state bleed, configure **at least two worker slots** and force workers to rendezvous at a synchronization point before processing.

Example helper **for test use only**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class WorkerOverlapGate {
    private final CountDownLatch arrived = new CountDownLatch(2);

    public void awaitBoth() throws InterruptedException {
        arrived.countDown();
        if (!arrived.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Fewer than two workers reached the synchronization point");
        }
    }
}
~~~

Call `gate.awaitBoth()` at a chosen test point inside **each worker's initial execution**, after the partition context has bound and before the logic under test runs. Make the gate a **test-only shared helper**, designed to block exactly once per worker: calling it for *every item* or running two partitions on a single-slot executor will hang or time out without proving scope is broken.

**Never put latches or barriers inside production processors** to work around races. The gate exists to force interleaving in tests and make failures reproducibly deterministic. Use finite timeouts, shut down pools/clean connections after tests, and report worker IDs on timeout.

Another tactic is repeating the test across multiple concurrency levels (1, 2, 4, 8 slots), interleaved IDs, and small chunk sizes. When repeating tests, never leave prior `JobInstance`/database state behind as input for the next run unless explicitly testing restarts.

### Negative Test: Proving Why Mutable Singletons Are Unsafe

Suppose a singleton processor has a `currentTenant` field and workers call `beforeStep` to set A/B:

~~~java
class UnsafeProcessor {
    private volatile String currentTenant;

    void begin(String tenant) {
        currentTenant = tenant;
    }

    String process() {
        return currentTenant;
    }
}
~~~

Even `volatile` **does not create a dedicated instance** per execution. If worker A calls `begin("A")`, worker B calls `begin("B")`, and then A calls `process()`, A can receive `B`. After converting the processor to stateless or step-scoped, the concurrent test must prove the error is gone. Never treat per-method `synchronized` as a bulletproof fix: another worker can still mutate the value between two separate method calls.

## 8. Test E: Restarts and Checkpoints per Partition

When scaling, **state isolation must hold across restarts**. A new `@StepScope` target must never inherit another partition's state or a slice whose meaning changed.

### Scenario to Verify

Suppose a job has four partitions:

| Partition | Run #1 | Expected on Restart #2 |
| --- | --- | --- |
| `range-0000` | `COMPLETED` | Not re-executed under default policy |
| `range-0001` | `FAILED` after committing several chunks | Re-runs/resumes from appropriate checkpoint |
| `range-0002` | `COMPLETED` | Not re-executed |
| `range-0003` | `STOPPED` | Eligible to resume per restart policy |

**How to structure the test:**

1. Prepare fixed test data and an immutable partition-key-to-range/file plan.
2. Make the test processor/writer **fail intentionally exactly once** in partition `range-0001` after committing a few chunks; verify the failure causes the initial job run to fail.
3. Verify `JobRepository` recorded the `COMPLETED` `StepExecution`s and the `FAILED` execution along with its `ExecutionContext`.
4. Clear the injected test failure, then restart **the exact same `JobInstance`** via `JobOperator.restart(failedExecutionId)` or equivalent.
5. Verify `COMPLETED` partitions do not spawn improper new worker executions, while incomplete partitions resume with the exact right context/identity.
6. Reconcile destination data: zero missing business keys, zero duplicate side effects, and accurate row counts.

~~~mermaid
sequenceDiagram
    participant J as JobExecution #1
    participant R as JobRepository
    participant O as JobOperator
    participant N as JobExecution #2
    J->>R: Worker A COMPLETED; B FAILED; C COMPLETED
    O->>R: restart(failedExecutionId)
    R-->>N: Same JobInstance, new JobExecution
    N->>R: Splitter inspects worker/context history
    Note over N: Selects B (and eligible incomplete parts)
    N->>R: Persists new execution/checkpoint/status
~~~

**Key distinction:** Changing identifying `JobParameters` normally creates a **new `JobInstance`**, losing the prior worker history. Changing `gridSize` so an old partition key maps to a different range can invalidate old checkpoints. Restart tests must keep both identifying parameters and the partitioning plan fixed.

### Accurate Checkpointing Does Not Mean Exactly-Once Effects

With an `ItemStream` reader saving state and a writer sharing a compatible transaction, a mid-chunk failure rolls back uncommitted work and resumes from the prior checkpoint. Yet if the writer sends HTTP calls, messages, or emails—or uses a separate transaction manager—side effects may have already landed at the destination without metadata recording them.

Therefore, restart tests must inspect **duplicates/no-ops and idempotency keys**, not just compare `readCount`/`writeCount`. When source data mutates while the job runs, test snapshots, watermarks, or manifests to avoid input drift between runs.

## 9. Local, Remote, and the Limits of Scope Tests

### Local Partitioning

`TaskExecutorPartitionHandler` runs workers on threads inside the same JVM. This is the easiest environment for reproducing cross-talk caused by **shared singleton/static mutable fields**. A sequential scope test proves per-step beans; a concurrency test proves no shared singleton helper has races.

### Remote Partitioning

With `MessageChannelPartitionHandler`, workers can run across multiple JVMs. Singletons in **two different JVMs** do not share a heap, yet each worker JVM may process **multiple partitions**, still requiring `@StepScope`. Additionally, shared DBs, caches, object storage, and APIs can still experience cross-worker contention.

| Scope | What a step-scope test proves | What else must be tested |
| --- | --- | --- |
| Within one Spring context | Per-`StepExecution` target and late binding | Mutable singletons/static helpers, thread reuse |
| One worker with multiple chunk threads | Still one target per `StepExecution` | Reader thread safety, checkpoint races |
| Multiple JVMs | Scope activates properly on each JVM | Shared resources and cross-JVM idempotency |
| Lost reply message | Not directly tied to scope | Broker retry/ack, worker claiming, metadata reconciliation |
| Restart with new execution | Context binds to new target | Plan identity, checkpoints, destination deduplication |

### Do Not Use `JobScope` to Isolate Workers

`@JobScope` creates targets per `JobExecution`; multiple workers in the same job do not get separate targets. Moreover, Spring Batch cautions against job-scoped beans in multi-threaded/partitioned steps because context propagation to auxiliary threads is not guaranteed. For per-partition parameters, favor `@StepScope` and `stepExecutionContext`.

## 10. Debugging When Tests Fail

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Scope 'step' is not active` | Calling proxy outside a step execution, or context not bound to thread | Use `StepScopeTestUtils`/proper listener; do not invoke reader outside active context |
| `@Value` for `tenantId` resolves to `null` | Wrong key name in context or wrong scope declaration | Check `stepExecutionContext['tenantId']` and each worker's context |
| Both workers receive tenant B | Shared singleton/static mutable state or helper | Move state to step scope, pass immutable parameters |
| Timeout at latch | Only one worker slot or fewer than two partitions reached gate | Increase executor slots in test; use finite timeouts and place gate properly |
| Reader test passes yet real job writes duplicates | Overlapping SQL ranges, missing writer deduplication | Test partitioner and reconcile source/target business keys |
| Restart resumes at wrong position | Reader `saveState` off, checkpoint key changed, or input plan changed | Verify `ItemStream` and context in repository |
| Worker using multiple chunk threads fails | `@StepScope` is not thread scope | Check reader thread safety or adjust concurrency design |
| Tests pass individually yet fail in full suite | Shared `JobInstance`/test data/DB state | Isolate fixtures, clean DB and vary run parameters across non-restart tests |
| Remote test sees two requests for one partition | Delivery retry or stale worker still running | Inspect broker acks, metadata/claims, and idempotency |

When logging in tests, record `JobExecutionId`, `StepExecutionId`, partition key, safe tenant ID, and the **test probe**'s target ID. Never use thread names alone to identify workers, because executors reuse threads across partitions.

### Querying Metadata After Integration Tests

~~~sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

This query targets the default metadata schema; adjust the table prefix per configuration. It returns both manager and worker executions. During a restart, inspecting only the latest `JobExecutionId` does not show the full history of the `JobInstance`; query earlier `JobExecution`s as well to see which partitions completed before the failure.

## 11. Minimum Pre-Production Test Checklist

| Test | Pass Criteria |
| --- | --- |
| Two different worker contexts | Different `@StepScope` targets, right `tenantId`, zero state bleed |
| `@Value` late binding | Each worker receives its exact partition key/range from `stepExecutionContext` |
| `ItemStream` reader | `open/update/close` lifecycle and checkpoints work through the properly typed proxy |
| Mutable singleton helper | Concurrent test exposes cross-talk; refactored to remove shared state |
| Thread pool reuse | Tenant/MDC/`ThreadLocal` from an earlier worker never leaks to the next |
| Disjoint inputs | Every business key maps to exactly one partition per predicate/manifest |
| Scaling 1 → 2 → 4 workers | Zero cross-tenant/duplicate outputs; throughput measured, not guessed |
| One worker fails, others complete | Metadata/statuses accurate, committed chunks reconciled |
| Restart same `JobInstance` | Key → range stays identical; only required work re-executes |
| Writer with out-of-transaction side effects | Replay/timeout produces no uncontrolled duplicate side effects |
| Remote workers | Context accurate on each JVM; shared caches/files/APIs properly namespaced and synchronized |

### Self-Check Exercise

A job has four partitions, using a `@StepScope` reader and a singleton processor containing `private String currentTenant`. A test using `StepScopeTestUtils` confirms A and B readers get distinct targets and the right ranges. Yet when running four workers concurrently, A's output occasionally carries tenant B.

1. Why did the scope-focused reader test pass while the job still failed?
2. If you make the processor `@StepScope`, is that enough to conclude the whole job is thread-safe?
3. If worker B fails after 10 committed chunks and restarts, what additional assertions are needed?
4. If a remote worker successfully sends a request but the reply is lost, does scope prevent duplicate side effects?

**Solution direction:** The reader is isolated, yet the singleton processor still holds shared mutable state. You must audit every stateful component, helper, shared output, and concurrency **inside each worker**. Restart tests must verify partition identity, checkpoints, business-key outputs, and writer idempotency. Scope does not replace transactions, deduplication, or cross-JVM acknowledgment mechanisms.

## 12. References

- [Spring Batch Reference — Testing](https://docs.spring.io/spring-batch/reference/testing.html): `spring-batch-test`, `@SpringBatchTest`, and step scope test utilities.
- [Spring Batch API — StepScopeTestUtils](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/test/StepScopeTestUtils.html): executing code under a specified `StepExecution`.
- [Spring Batch Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope`, `@Value`, and contexts.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote models.
- [Spring Batch API — StepExecution](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/StepExecution.html): worker state, status, and counters.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, checkpoints, and restarts.

> **Remember:** `@StepScope` tests must prove **isolated state/targets per `StepExecution`**, and then verify **accurate inputs/outputs during concurrent runs** and **valid checkpoints/idempotency on restart**. A single passing scope unit test does not by itself prove a distributed job is safe.
