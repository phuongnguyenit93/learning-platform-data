# Testing parallel flows in Spring Batch

When a Spring Batch job runs two independent processing branches using a **parallel flow**, both steps returning **COMPLETED** does not prove they actually ran in parallel. They may have executed sequentially due to `TaskExecutor` configuration, thread pool limits, or orchestration errors. A concurrency test must verify that **two branches can run simultaneously**, **the step after the join point only runs once all required branches have finished**, and **results remain consistent on failure or restart**.

This lesson belongs to the **Testing concurrency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal of the module is to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models; while measuring bottlenecks, ensuring thread safety, retry/restart, job operations, and choosing architectures based on real resources. In this lesson, the focus is on **testing parallel flows within a single JobExecution**; differences from multi-threaded steps and partitioning are highlighted so you do not apply the wrong test scope.

## 1. What is a parallel flow, and what needs to be tested?

In Spring Batch, a **flow** describes a control branch consisting of one or more steps. A job can use a **split** with a **TaskExecutor** to run multiple flows on different threads. When the split completes, the job continues to subsequent steps based on the aggregated status of the flows.

Example of an end-of-day reconciliation job:

- Branch A: compute inventory, consisting of step **inventoryStep**.
- Branch B: aggregate invoices, consisting of step **invoiceStep**.
- After both branches succeed: step **publishStep** creates the finalized snapshot.

~~~mermaid
flowchart TD
    S["Job starts"] --> X{"Split: TaskExecutor"}
    X --> A["Flow A: inventoryStep"]
    X --> B["Flow B: invoiceStep"]
    A --> J{"Join flow results"}
    B --> J
    J -->|Both succeed| P["publishStep"]
    J -->|A branch fails| F["Job fails / handle per transition"]
    P --> E["Job COMPLETED"]
~~~

The diagram illustrates the default design where the next step is only allowed to run if the split succeeds. If a developer configures a **transition for a failure status** or special branching conditions, the control flow can differ; tests must follow the exact business rules.

A good test suite must answer at least six questions:

1. Do the branches **overlap in execution time** while both are actively working?
2. Does each branch run with the **right StepExecution**, its own data, and its own step name?
3. Does the dependent step after the split wait for **all branches** to complete?
4. When one branch fails, what statuses do the remaining branch and the join step take?
5. On restart, does the job skip completed steps and re-run incomplete parts **according to Spring Batch rules**?
6. When concurrency increases, do output data, connection pools, and throughput still satisfy business invariants?

## 2. Distinguishing parallel flow from other scaling models

| Model | Unit executed concurrently | What to test | Common pitfalls |
| --- | --- | --- | --- |
| **Parallel flows** | Multiple flow branches, each containing its own steps | Both branches active together; join/transition; failure of one branch | Only checking total duration or COMPLETED status |
| **Multi-threaded step** | Multiple threads processing work within the same step | Reader/writer thread safety, complete item writes, order and commit | Shared state causing lost/duplicate items |
| **Local partitioning** | Multiple worker StepExecutions for data partitions | No overlapping partitions; partition balance; per-partition restart | Checking each partition finishes without checking full coverage |
| **Remote partitioning/chunking** | Work dispatched via middleware to remote workers | Dispatching, ACK/response, redelivery, idempotency | Treating a timeout as proof that business work did not commit |

**Parallel flow does not automatically make an ItemReader inside a step thread-safe.** Each step in the flows may run on a single thread, yet the flows can still contend over shared resources such as singleton services, caches, DB tables, connection pools, and external APIs.

## 3. Three testing levels to combine

### 3.1. Configuration testing

Verify that the job actually has a split, the `TaskExecutor` can run at least two tasks concurrently, the flows have distinct names, and **publishStep** is placed **after the split**. Do not just inspect the configured thread count: the thread pool may be constrained by other tasks or use a synchronous executor.

### 3.2. Concurrency-controlled integration testing

Use **`CountDownLatch`**, **`CyclicBarrier`**, or an equivalent mechanism to create a synchronization point across the two branches. The test must catch configurations that accidentally fall back to sequential execution while avoiding reliance on scheduling order.

### 3.3. Outcome and load testing

Test with a real database and transactions, then run workloads at multiple concurrency levels to identify CPU, I/O, DB lock, connection pool, and memory bottlenecks. A functional test proves **the ability to run in parallel**; it **does not automatically prove** production throughput or safety under heavy load.

## 4. Why Thread.sleep and timing checks are usually insufficient?

A test like "two steps each sleep 2 seconds; pass if total duration is under 3 seconds" is error-prone:

- Slow CI, Spring context startup, and `JobRepository` overhead make total duration fluctuate.
- A fast machine can still run short tasks sequentially within the threshold.
- `Thread.sleep` does not prove **both branches were inside the processing region** at the same time.
- If errors are retried by the framework or the DB experiences locks, timing reflects many factors outside the parallel flow.

**Stronger verification approach:** each branch signals "entered the processing section" by counting down one latch. Both pause at a second latch. The test waits to see that **both branches have entered** within a timeout; if the executor only runs one branch at a time, the first branch is held, the second cannot signal entry, and the test fails deliberately. Then the test opens the gate so both branches can finish.

~~~text
Test thread                Flow A worker                Flow B worker
    |                            |                            |
    |---- launchJob async -----> |                            |
    |                            |--- entered.countDown()      |
    |                            |--- await(release)           |
    |                            |                   entered.countDown()
    |--- await(bothEntered) ---- |                   await(release)
    |--- assert join=false ----- |                            |
    |--- release.countDown() --->|                            |
    |                            +---- complete ---------------+
    |------------------------------- join runs after both ------|
    |--- get JobExecution, assert status/counters --------------|
~~~

Use timeouts strictly to **prevent tests from hanging indefinitely**, not as speed metrics to claim performance.

## 5. Spring Batch 5.x configuration example

Assuming **Java 17+, Spring Batch 5.x, and Spring Boot 3.x**, with a valid `JobRepository`, `DataSource`, and `PlatformTransactionManager`. The following snippets focus on the flow and tests and can be placed in a Spring Boot test project; imports are omitted for brevity.

### 5.1. Probe creating two synchronization points

The probe is for **testing only**. Both workers pass through one latch to confirm they started together, then wait at a shared gate until the test releases them. The **joinExecuted** flag records whether the step after the split has run.

~~~java
final class ParallelFlowProbe {
    final CountDownLatch bothEntered = new CountDownLatch(2);
    final CountDownLatch allowFinish = new CountDownLatch(1);
    final AtomicBoolean joinExecuted = new AtomicBoolean(false);
    final Set<String> workerThreads = ConcurrentHashMap.newKeySet();

    void enterBranch() throws InterruptedException {
        workerThreads.add(Thread.currentThread().getName());
        bothEntered.countDown();

        // Fail fast if a branch is never scheduled.
        if (!allowFinish.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Parallel branch did not receive release signal");
        }
    }
}
~~~

This is a single-run fixture. If multiple test methods share the same Spring context, provide a **fresh probe per test** or safely reset all latches before each run; avoid reusing a `CountDownLatch` that has already reached 0.

### 5.2. Creating two branches and the join step

~~~java
@Configuration(proxyBeanMethods = false)
class ParallelFlowConfig {

    @Bean
    ParallelFlowProbe parallelFlowProbe() {
        return new ParallelFlowProbe();
    }

    @Bean
    ThreadPoolTaskExecutor parallelFlowExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("batch-flow-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step inventoryStep(JobRepository jobRepository,
                       PlatformTransactionManager transactionManager,
                       ParallelFlowProbe probe) {
        return new StepBuilder("inventoryStep", jobRepository)
                .tasklet((contribution, context) -> {
                    probe.enterBranch();
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    Step invoiceStep(JobRepository jobRepository,
                     PlatformTransactionManager transactionManager,
                     ParallelFlowProbe probe) {
        return new StepBuilder("invoiceStep", jobRepository)
                .tasklet((contribution, context) -> {
                    probe.enterBranch();
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    Step publishStep(JobRepository jobRepository,
                     PlatformTransactionManager transactionManager,
                     ParallelFlowProbe probe) {
        return new StepBuilder("publishStep", jobRepository)
                .tasklet((contribution, context) -> {
                    probe.joinExecuted.set(true);
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    Flow inventoryFlow(@Qualifier("inventoryStep") Step inventoryStep) {
        return new FlowBuilder<SimpleFlow>("inventoryFlow")
                .start(inventoryStep)
                .build();
    }

    @Bean
    Flow invoiceFlow(@Qualifier("invoiceStep") Step invoiceStep) {
        return new FlowBuilder<SimpleFlow>("invoiceFlow")
                .start(invoiceStep)
                .build();
    }

    @Bean
    Flow parallelFlow(
            @Qualifier("parallelFlowExecutor") TaskExecutor taskExecutor,
            @Qualifier("inventoryFlow") Flow inventoryFlow,
            @Qualifier("invoiceFlow") Flow invoiceFlow) {
        return new FlowBuilder<SimpleFlow>("parallelFlow")
                .split(taskExecutor)
                .add(inventoryFlow, invoiceFlow)
                .build();
    }

    @Bean
    Job parallelJob(JobRepository jobRepository,
                    @Qualifier("parallelFlow") Flow parallelFlow,
                    @Qualifier("publishStep") Step publishStep) {
        return new JobBuilder("parallelJob", jobRepository)
                .start(parallelFlow)
                .next(publishStep)
                .end()
                .build();
    }
}
~~~

**Key points in the configuration:**

- **inventoryFlow** and **invoiceFlow** are the two branches of the split, with independent steps.
- **parallelFlowExecutor** allows up to two workers to run in parallel in this example; if only one thread is actually available, the latch test below will detect it.
- **publishStep** is only reached when the aggregated status of the split allows a successful transition.
- The tasklet in the example holds a transaction while waiting on the latch. This is only appropriate for testing orchestration in a test environment, **not how transactions should be designed in a real job**.
- Job, Flow, and Step names should be stable so that metadata in `JobRepository` remains meaningful on restart.

## 6. Integration test: proving two flows run concurrently

Use **JUnit 5**, **`@SpringBatchTest`**, and **`@SpringBootTest`**. The example assumes the test application loads `ParallelFlowConfig` above via component scan or configuration import and provides Spring Batch infrastructure. Disable auto-running jobs on context startup so no other execution consumes the latch.

~~~java
@SpringBatchTest
@SpringBootTest(properties = "spring.batch.job.enabled=false")
class ParallelFlowIT {

    @Autowired
    JobLauncherTestUtils jobLauncherTestUtils;

    @Autowired
    ParallelFlowProbe probe;

    @Autowired
    @Qualifier("parallelJob")
    Job parallelJob;

    @BeforeEach
    void setTargetJob() {
        jobLauncherTestUtils.setJob(parallelJob);
    }

    @Test
    void bothBranchesOverlapAndJoinRunsAfterBothFinish() throws Exception {
        ExecutorService launcherThread = Executors.newSingleThreadExecutor();

        JobParameters parameters = new JobParametersBuilder()
                .addString("test.run.id", UUID.randomUUID().toString())
                .toJobParameters();

        try {
            Future<JobExecution> pending = launcherThread.submit(
                    () -> jobLauncherTestUtils.launchJob(parameters));

            try {
                // Both branches must enter the processing region at the same time.
                assertTrue(probe.bothEntered.await(10, TimeUnit.SECONDS),
                        "Both branches must be active before either finishes");

                // While both are still blocked, the join step must not run yet.
                assertFalse(probe.joinExecuted.get(),
                        "publishStep started before split completed");

                assertEquals(2, probe.workerThreads.size(),
                        "Expected two distinct worker threads");
            } finally {
                // Always release workers even if an assertion fails.
                probe.allowFinish.countDown();
            }

            JobExecution result = pending.get(30, TimeUnit.SECONDS);
            assertEquals(BatchStatus.COMPLETED, result.getStatus());
            assertTrue(probe.joinExecuted.get());

            Map<String, BatchStatus> stepStatuses =
                    result.getStepExecutions().stream()
                            .collect(Collectors.toMap(
                                    StepExecution::getStepName,
                                    StepExecution::getStatus));

            assertEquals(
                    Set.of("inventoryStep", "invoiceStep", "publishStep"),
                    stepStatuses.keySet());
            assertTrue(stepStatuses.values().stream()
                    .allMatch(BatchStatus.COMPLETED::equals));
        } finally {
            probe.allowFinish.countDown();
            launcherThread.shutdownNow();
        }
    }
}
~~~

Depending on the project, import the required classes from **`org.springframework.batch`**, **`org.springframework.boot.test.context`**, **`org.springframework.batch.test`**, **`org.junit.jupiter.api`**, and **`java.util.concurrent`**. If the application has multiple job configurations or the Spring context does not auto-scan `ParallelFlowConfig`, declare **`@Import(ParallelFlowConfig.class)`** or specify a test configuration. Do not put this fixture into production jobs.

### What does the test actually prove?

1. **`bothEntered.await(...)`** returns true while both branches are still held at the **`allowFinish`** gate: both branches must be able to execute **overlapping in time**.
2. **`workerThreads.size() == 2`**: the processing points in the example execute on two distinct threads.
3. **`joinExecuted == false`** before opening the gate: `publishStep` did not run prematurely.
4. **`JobExecution COMPLETED`** and all three `StepExecution`s **`COMPLETED`** after opening the gate: the flow completes the success path.

This is evidence of **concurrent execution and dependency ordering**. The test does not yet prove real data reading/writing, DB timeouts/rollbacks, or throughput when scaling to millions of items.

### Why must launchJob run on another thread?

In many test environments, calling **`JobLauncherTestUtils.launchJob(...)`** blocks until `JobExecution` finishes. If the test invokes it directly on the same thread before waiting on the latch, the test thread cannot control releasing the gate. Running the job via a separate **`ExecutorService`** lets the test thread observe both branches concurrently and release them; the executor for the **split** remains the `ThreadPoolTaskExecutor` in the job configuration.

If the test fails due to insufficient threads, the latch inside the tasklet times out and reports a meaningful error. Make sure the timeout is wide enough for CI and always release the latch in **`finally`** to avoid keeping workers blocked when an assertion fails.

## 7. Testing join conditions and error handling

### 7.1. If one branch fails

An independent test scenario should configure **invoiceStep** to throw an exception intentionally while **inventoryStep** completes normally. With the default transition in the example:

- The job ends in **`FAILED`** status.
- The step in the failing branch has **`FAILED`** status.
- The step that succeeded in the other branch may be **`COMPLETED`**; rolling back the failing branch **does not automatically roll back** committed transactions from the other branch.
- **publishStep** does not run when the split fails and there is no transition allowing continuation.
- Do not infer the status of the whole job by inspecting only one branch's status.

~~~java
// Illustration of a failing branch dedicated to a separate test case:
.tasklet((contribution, context) -> {
    throw new IllegalStateException("Simulated invoice failure");
}, transactionManager)
~~~

Do not inject this failure code into the same latch fixture used for the success test. If both latches are active and one branch throws before the synchronization point, the other branch may wait until timeout, causing the test to verify the wrong behavior.

### 7.2. If a branch is STOPPED

When requesting a job stop, verify **cooperative stop** behavior: whether the tasklet or reader yields control, whether chunk transactions reach a checkpoint, and whether `StepExecution` metadata is updated properly. Sending a stop request is not proof that the worker has stopped immediately; do not write an ultra-short timing assertion and treat it as a framework contract.

### 7.3. If one branch finishes earlier than the other

Use two separate latches to hold branch B at a checkpoint, let A finish, and then verify **`publishStep` has not run yet**. Only after releasing B can the join step execute. This variant complements the test in section 6 because it explicitly tests **waiting for the slowest branch**, which is a common driver of total job duration.

## 8. Testing data correctness when two flows share resources

Parallel flows allow branches to run simultaneously but **do not automatically protect** business data. Two branches can read/write the same table, share a singleton service, or contend for the connection pool.

Example: **inventoryStep** updates inventory counts, **invoiceStep** writes invoices. A valid invariant could be: after the job is `COMPLETED`, total stock deducted equals total quantity sold on accepted invoices. Tests must verify this invariant on a **real database**, not just verify that both steps have `COMPLETED` status.

| Risk | How to construct the test scenario | Evidence to collect |
| --- | --- | --- |
| Lost update | Two branches modify the same record, with a barrier before the write | Final balance is accurate; locking/versioning protects updates |
| Double insert | Two branches insert the same business key | Unique constraint/idempotency works |
| Dirty/non-repeatable read | One branch reads data while the other updates it | Results match the chosen isolation level |
| Shared mutable singleton | Two branches share a mutable cache/list/counter | No lost updates; immutable state or proper synchronization |
| Missing ThreadLocal/MDC | Both branches log with the same correlation ID | Context is explicitly propagated or derived per `StepExecution` |
| DB pool exhaustion | Pool smaller than connections actually required | No deadlock/starvation; wait times within bounds |

If the production system uses PostgreSQL, MySQL, or Oracle, run tests involving **transactions, isolation, and locks** against that exact database type (for example, Testcontainers). An in-memory database like H2 can verify flow wiring, but it does not replace evidence of production DB locking and transactional behavior.

### Idempotency verification example

~~~sql
CREATE TABLE batch_result (
    job_key       VARCHAR(80) NOT NULL,
    business_key  VARCHAR(80) NOT NULL,
    result_value  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (job_key, business_key)
);
~~~

Two branches or a restart may attempt to write the same business key. A unique constraint prevents **two rows with the same key**, but it does not prove the value is correct; add assertions on **`result_value`**, external non-DB events, and how many times the business operation was applied. For additive operations, overwriting the same record is not inherently idempotent: re-running the same addition can double the total amount.

## 9. Testing retry, restart, and already-completed steps

Spring Batch uses **`JobRepository`** to persist `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` metadata. For an incomplete **`JobInstance`**, a normal restart creates a new `JobExecution` and resumes steps according to the persisted state. The testing goal is to detect unintended re-runs, missed data, or corrupted metadata states.

A deterministic scenario:

1. Run the job the first time. Branch A completes and commits results, while branch B fails intentionally after a checkpoint; the publish step does not run.
2. Verify the first `JobExecution` is **`FAILED`**, branch A's `StepExecution` is **`COMPLETED`**, branch B's is **`FAILED`**, and A's data is present.
3. Fix the fault in branch B and relaunch the **same JobInstance** with the **same identifying JobParameters** using the appropriate restart mechanism.
4. Verify B completes; A does not re-run if the step can be skipped by default and **`allowStartIfComplete`** is not enabled; publish runs only after the split succeeds.
5. Reconcile results, ensuring data committed in the first run is not duplicated.

**Distinguish two operations:**

- **Restarting the same JobInstance:** reuses the appropriate identifying parameters and executes incomplete work based on persisted state.
- **Starting a new job with new identifying parameters:** creates a different `JobInstance`; steps may run from scratch, so never use this to simulate a restart.

If step configuration uses **`startLimit`**, **`allowStartIfComplete`**, custom transitions, or **`STOPPED`/`UNKNOWN`** states, adjust expectations accordingly. Explicitly document before-and-after states in the test.

**Note:** concurrency tests using `CountDownLatch` in section 6 primarily verify orchestration. Restart tests should use real steps with checkpoints, idempotent writers, and failure injection **at commit/chunk boundaries**, rather than holding transactions open at a latch and extrapolating that as production restart behavior.

## 10. Designing fault injection without creating fake tests

To reproduce hard-to-hit concurrency bugs, place explicit hook points in services/DAOs/test hooks. Tests control the failure point and expected outcome instead of waiting for a race condition to occur by chance.

| Scenario | Useful fault injection point | Expected behavior to test |
| --- | --- | --- |
| Branch B exception | Before B finishes, after A has produced valid side effects | Job `FAILED`, publish does not run, A is not treated as rolled back |
| Slow branch B | Hold B at a latch, release A first | Publish still waits for B |
| Both branches update same DB row | Barrier before update or adjusted isolation | No lost updates outside business contract |
| DB pool lacks connections | Lower pool limit in test environment | Clear failure or bounded timeout wait, no infinite hang |
| Worker interrupted | Interrupt at an interruptible operation | Step/Job reflects status and performs proper cleanup |
| Restart after partial commit | Inject failure on chunk N of branch B | Resumes at right checkpoint; no duplicate results |

Do not hold long waits inside real transactions and then use those results to describe production behavior. Holding locks can induce deadlocks that would not occur normally. Use latches at appropriate boundaries, mock controlled dependencies, or use bounded test resources.

## 11. Inspecting StepExecution and observability metrics

**JobExecution/StepExecution** provide strong evidence of batch status, but do not directly measure concurrent execution. Combine metadata with timestamps and thread recordings for each branch.

| Attribute / metric | Used to verify |
| --- | --- |
| JobExecution status, exitStatus | Overall job status and transition direction |
| StepExecution status, exitStatus | Which branch completed, failed, or was stopped |
| StepExecution startTime, endTime | Execution window per step (coarse; accuracy depends on clock) |
| readCount, writeCount, filterCount, skipCount | Data that passed through each step |
| commitCount, rollbackCount | Commit/rollback behavior and retry cost |
| Thread name, tracing span, correlation ID | How branches were scheduled, which request errors belong to |
| Connection pool active/idle/wait | DB contention as concurrency increases |
| CPU, GC, DB query latency, lock wait | True performance bottlenecks |

**Timestamp-based overlap check** should only be supplemental:

~~~text
overlap if:
  max(startA, startB) < min(endA, endB)
~~~

In practice, metadata timestamps vary in resolution, persistence delay, and initialization overhead. A latch-based test confirms overlap much more reliably. If collecting data across multiple machines, synchronize clocks or trace via monotonic durations on each node.

## 12. Load testing to choose the right parallelism level

After configuration and correctness tests PASS, measure performance using a realistic workload. An experiment table might start like this:

| Experiment | Configuration | Observations |
| --- | --- | --- |
| Baseline | Two jobs running sequentially | Total time, CPU/DB baseline |
| Split with 2 threads | Flow A/B in parallel | Job duration and slowest branch |
| Split with small DB pool | Two flows but constrained DB pool | Connection wait, timeout count |
| Split under system load | With other concurrent workloads | Impact on throughput and p95 latency |
| Failure/restart | One flow fails while the other has committed | Recovery time and final data |

When two independent flows run in parallel, ideal job duration is roughly **the slowest branch's duration + overhead**. You cannot assume a 2x speedup: if they contend for DB locks, connection pools, or I/O bandwidth, a parallel flow can be **slower** than sequential execution.

For example, if flow A takes 9 minutes and flow B takes 6 minutes, ideal sequential total is 15 minutes, whereas a split without resource contention can approach 9 minutes plus overhead. This is an **illustrative estimate**, not a measurement from the current environment. Test with real data, DB, and infrastructure before deciding to scale.

## 13. Common testing pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Test is green but real job still runs sequentially | Only asserting COMPLETED; TaskExecutor runs synchronously or single-threaded pool | Add latch-based overlap test, inspect split executor |
| Test hangs indefinitely | One branch never reaches barrier; missing timeout/finally | Use bounded `await` and always-release in `finally` |
| Test passes alone but fails in full suite | Shared probe/latch/JobParameters or leftover DB state from prior test | Fresh fixtures, isolated data, unique identifying parameters |
| Test is flaky depending on CI speed | Relying on `Thread.sleep` or tight duration thresholds | Synchronize with latches and separate performance tests |
| Job COMPLETED but results are wrong | Shared mutable state, transaction isolation, business logic race | Assert data invariants on a production-equivalent DB |
| Join runs when one branch fails | Transition config allows continuation or step placed outside split incorrectly | Inspect job graph and actual statuses/transitions |
| Restart creates duplicate records | New JobInstance or non-idempotent writer | Use proper JobParameters, unique constraints, verify side effects |
| Adding threads makes job slower | DB pool/lock/CPU/GC bottleneck | Reduce concurrency, optimize SQL, profile each component |

## 14. Self-verification exercise

Create a job with **inventoryFlow** and **invoiceFlow** running through a split, followed by **publishStep**. Before considering the configuration sound, execute these steps in order:

1. **Positive test:** use the probe from section 5 and the integration test from section 6. Both branches must enter simultaneously, join must not run while they wait, and all three steps must be `COMPLETED` after releasing the latch.
2. **Negative test for the executor:** change the split executor to a single worker in a dedicated test environment. The overlap test must **fail within the timeout**, proving it can detect sequential execution. Restore the proper configuration afterward.
3. **Slow-branch test:** let A finish first while holding B at a latch. Verify `publishStep` has still not run, then let B finish.
4. **Failing-branch test:** have B throw an exception. Verify the Job is `FAILED`, A may have committed, publish did not run, and metadata records the correct failure reason.
5. **Restart test:** fix the fault and restart the same `JobInstance`. Verify completed parts do not re-run unexpectedly and data is not duplicated.
6. **Database test:** have both branches access a shared business resource under controlled conditions. Verify data invariants, unique constraints, and transactions on a production-equivalent database.
7. **Performance test:** run a sufficiently large dataset, comparing sequential vs. parallel on the same dataset, measuring CPU, DB pool, locks, latency, and total job duration.

### Completion criteria

- **Concurrency:** proof that both flows are active together, independent of sleep timings.
- **Ordering:** dependent steps run strictly after all required branches have finished.
- **Failure:** accurate job/step statuses without corrupting committed data in other branches.
- **Restart:** `JobRepository` and checkpoints bring the job to a valid outcome without unintended duplicate processing.
- **Thread safety:** all shared resources satisfy business invariants under parallel execution.
- **Operations:** metrics indicating a parallelism level suited to actual CPU, I/O, DB, and resources.

**Remember:** Testing Spring Batch parallel flows must prove **true overlap, join ordering, correctness, and recoverability**. `CountDownLatch` reliably confirms concurrent execution capability; `JobRepository` reveals batch state; database testing and load testing determine whether parallelism is actually safe and effective for large data workloads.
