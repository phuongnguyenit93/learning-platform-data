# Testing Fast Sources, Slow Branches, and Full Buffers

## 1. Why test rate mismatches?

In a dataflow pipeline, a source's emission rate rarely stays equal to the processing rate of every downstream stage. An API may return thousands of records rapidly while a database-writing branch handles only a few hundred records per second. An analytics branch may be CPU-heavy while a storage branch slows down only intermittently.

Without proper buffers and flow control, rate mismatches grow queues, inflate latency, exhaust memory, or overload downstream systems. If a buffer fills without an explicit overflow policy, data may be dropped, rejected, or stall the entire pipeline.

Dataflow testing must simulate these conditions. We must actively control producer and consumer speeds, slow down a branch, fill queues, and verify behavior matches the chosen contract.

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. We focus on testing fast producers, slow processing branches, and full buffers across synchronous, asynchronous, and distributed pipelines.

After this lesson, you will be able to:

1. Identify invariants that must hold when source rates exceed downstream throughput.
2. Design test topologies with fast branches, slow branches, and bounded queues.
3. Distinguish backpressure, blocking, rejection, dropping, and spill-to-disk.
4. Write deterministic concurrency tests using latches, barriers, and controlled executors.
5. Verify queue capacity, ordering, duplicates, loss, and branch isolation.
6. Test Reactive Streams demand and in-flight element bounds.
7. Design load tests, stress tests, soak tests, and failure injection.
8. Read metrics to locate bottlenecks and prove flow recovery after overload.

## 2. Pipeline model to test

Consider a fast source forking data into two branches. Branch A processes quickly; Branch B calls an external service and is slower. Each branch has a bounded queue.

```mermaid
flowchart LR
    S["Fast source"] --> F["Fork"]
    F --> QA["Queue A<br/>bounded"]
    F --> QB["Queue B<br/>bounded"]
    QA --> A["Fast branch"]
    QB --> B["Slow branch"]
    A --> OA["Output A"]
    B --> OB["Output B"]
```

A thorough test must verify at least four states:

- Source emits slower than processing capacity: queues do not grow persistently.
- Source emits faster than the consumer: queues grow yet remain bounded.
- Queue hits capacity: the selected policy executes.
- Consumer recovers: backlog drains and remaining valid records are processed.

Do not test solely by checking that the pipeline eventually outputs the right total count. A flow can output the right count in a tiny test while still dropping data when queues fill or building unbounded backlogs under sustained load.

## 3. Defining the contract before writing tests

Before simulating overload, decide what the system promises. No single overflow policy fits every workload.

Common invariants:

| Invariant | Testing question |
|---|---|
| Bounded memory | Are queues and in-flight tasks upper-bounded? |
| No loss | Is every accepted record processed or durably stored? |
| No duplicates | Do retries or replays create duplicate side effects? |
| Ordering | Is global, per-partition, or no ordering preserved? |
| Backpressure | Does the source slow down when downstream lacks capacity? |
| Branch isolation | Does a slow branch stall the fast branch? |
| Recovery | When the consumer resumes, is the backlog drained? |
| Failure visibility | Do rejected/dropped records have clear metrics or error routes? |

Express the contract as testable assertions. For instance: the queue holds at most 100 items; the producer must wait when the queue is full; confirmed accepted records cannot be dropped; or the analytics branch may drop records while the audit branch must never drop.

## 4. Arrival rate, processing rate, and time to fill a queue

Let:
- λ (lambda) be the record arrival rate, in records/second.
- μ (mu) be the consumer processing rate, in records/second.
- Q be the number of free slots in the queue.

If λ exceeds μ over a sustained period, the backlog grows roughly at rate λ − μ. With steady rates and an initially empty queue, the estimated time to fill the queue is:

T_full ≈ Q / (λ − μ)

This is a simplified estimate ignoring bursts, scheduling jitter, batch sizes, and processing time variance. It helps choose load-test durations and verify thresholds.

For example, a source emits 1,000 records/second, the consumer handles 700 records/second, and the queue has 6,000 free slots. The backlog grows by about 300 records/second; the queue can fill in roughly 20 seconds if rates hold steady.

Buffers absorb short-term bursts. Buffers do not solve a source that is persistently faster than its consumer. Under sustained overload, the system must throttle, scale capacity appropriately, reject, drop by policy, or spill to a durable buffer.

## 5. Overflow policies to test

When a queue is full, the system can apply one of the following behaviors:

| Policy | Behavior when full | Required assertions |
|---|---|---|
| Block/backpressure | Producer waits until a slot opens | Producer has not completed submit; resumes after consumer takes an item |
| Reject | Refuses new items | Submit returns false or throws/emits an error per contract |
| Drop newest | Drops newly arriving item | Older items stay intact; drop counter increments |
| Drop oldest | Drops oldest item to admit new item | Evicted item matches policy |
| Spill-to-disk | Writes backlog to storage | Memory budget is respected; spilled data can be read back |
| Fail pipeline | Transitions stage to error state | Failure is detected and clearly reported |

Tests must verify both data and operational signals. For example, a drop policy must check dropped count and reason; a reject policy must verify callers observe the rejection; spill-to-disk must verify records recover after restart.

Never test solely by asserting the queue stays below capacity. An implementation could keep its queue small by silently discarding data.

## 6. Deterministic concurrency testing

Async tests easily flake if tied to wall-clock timings. Avoid tests like "submit a batch of records, sleep 500 ms, then inspect the queue." Host speed, scheduling, and CI load alter outcomes.

Prefer synchronization tools:
- `CountDownLatch`: wait for a specific event, e.g., consumer has taken the first item.
- `CyclicBarrier`: synchronize multiple workers at a point.
- `Phaser`: coordinate multiple test phases.
- `Semaphore`: deliberately hold or release a worker.
- Controlled executor: the test decides which task runs next.
- `CompletableFuture`: represent completion of a test step.
- Fake clock/virtual time: control timers, retry delays, and timeouts without real-time waiting.

Each latch should have a clear meaning like "consumer entered handler" or "three items processed." Set timeouts on `await` so tests fail clearly if the system hangs.

### 6.1. Distinguishing guard timeouts from timing sleeps

`await` with a deadline prevents tests from hanging forever. It does not demand the consumer finish within an exact duration; the test fails only if the condition never occurs within the safety bound.

`Thread.sleep` does not prove the consumer reached the desired state. After sleeping, the test knows only that time elapsed.

### 6.2. Cleaning up executors

Tests must release latches inside `finally` and shut down executors even when assertions fail. Otherwise, lingering workers can hang the suite or interfere with subsequent tests.

## 7. Fast-source and slow-branch test matrix

Test multiple combinations rather than a single overload scenario.

| Source | Branch A | Branch B | Goal |
|---|---|---|---|
| Slow | Fast | Fast | Baseline, queue nearly empty |
| Fast | Fast | Fast | Throughput without bottlenecks |
| Fast | Fast | Slow | Branch B's buffer grows |
| Fast | Slow | Slow | Full-pipeline overload test |
| Burst then pause | Slow | Slow | Burst absorption test |
| Fast | One branch fails | One branch normal | Branch failure policy test |
| Fast | Consumer stops then resumes | Slow consumer | Recovery and backlog drain test |

Each test should record:
- Input count and emission rate.
- Queue capacity.
- Consumer speed or holding mechanism.
- Overflow policy.
- Counts of accepted, processed, rejected, dropped, and still-pending records.
- Time for backlog to return to normal.

## 8. Unit testing a bounded queue with a held consumer

The JUnit 5 example below uses an `ArrayBlockingQueue` with capacity two. The consumer takes the first item and waits on a latch. The test enqueues two more items and confirms the fourth item is rejected because the queue is full.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class SlowConsumerBufferTest {

    @Test
    void rejectsNewItemWhenSlowConsumerFillsQueue() throws Exception {
        var queue = new ArrayBlockingQueue<Integer>(2);
        var consumerStarted = new CountDownLatch(1);
        var releaseConsumer = new CountDownLatch(1);
        var threeItemsProcessed = new CountDownLatch(3);
        var processed = new CopyOnWriteArrayList<Integer>();
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<?> consumer = executor.submit(() -> {
            try {
                while (true) {
                    int item = queue.take();
                    if (item == -1) {
                        return;
                    }

                    if (item == 1) {
                        consumerStarted.countDown();
                        releaseConsumer.await();
                    }

                    processed.add(item);
                    threeItemsProcessed.countDown();
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        try {
            assertTrue(queue.offer(1));
            assertTrue(consumerStarted.await(2, TimeUnit.SECONDS));

            // Consumer holds item 1; the two remaining queue slots are filled.
            assertTrue(queue.offer(2));
            assertTrue(queue.offer(3));

            // Queue is full; the test policy rejects new items.
            assertFalse(queue.offer(4));
            assertEquals(2, queue.size());

            releaseConsumer.countDown();
            assertTrue(threeItemsProcessed.await(2, TimeUnit.SECONDS));

            // Sentinel is sent only after the three business items are processed.
            assertTrue(queue.offer(-1));
            consumer.get(2, TimeUnit.SECONDS);

            assertEquals(List.of(1, 2, 3), processed);
        } finally {
            releaseConsumer.countDown();
            executor.shutdownNow();
        }
    }
}
```

This test verifies three things: the consumer actually held the first item, the queue never exceeded capacity two, and `offer` returned `false` when no slot remained. Once the consumer is released, all three accepted items are processed.

In real systems, the queue may be an internal framework queue or broker. Keep the same synchronization idea, but inspect via supported APIs/metrics instead of accessing internal structures.

## 9. Verifying fast branches are not blocked by slow branches

When forking a record to multiple branches, define semantics for when one branch cannot accept a record.

Two common models exist:

**Coupled backpressure:** a record is considered dispatched only when all mandatory branches have capacity. If Branch B fills, the source pauses or the entire dispatch waits. Branch A may also slow down. This model fits when no mandatory branch may lose records.

**Independent branch buffering:** each branch has its own queue and policy. Branch A continues processing while Branch B is slow. When B fills, the flow may drop, reject, spill, or pause Branch B alone. This model must define whether a record accepted by A yet rejected by B counts as partial delivery.

Tests must verify the chosen semantics:

- If coupled: hold B slow, fill B's queue, verify the source stops acknowledging further records; once B is released, the source resumes.
- If independent and B has a drop policy: verify A receives all records, B drops the expected count, and the drop metric increments.
- If independent yet lossless: verify B spills backlog to durable storage or a retry queue; records must never be dropped silently.
- If fan-out requires atomic acceptance: test rollback/compensation when only one branch accepts the record.

Never assume two independent queues automatically form an atomic transaction. If dispatch to A succeeds while B fails, a protocol or state machine is required to handle partial delivery.

## 10. Testing blocking backpressure

Under a blocking policy, the producer must pause submission when the queue is full and resume once the consumer frees capacity.

Points to verify:

1. Fill the queue using a held consumer.
2. Start a second producer and mark when it begins submitting.
3. Verify the producer has not finished while the queue remains full.
4. Release the consumer.
5. Verify the producer resumes and the new item enters the queue.
6. Verify no items are lost or duplicated.
7. Verify the producer does not block forever on pipeline shutdown or consumer failure.

In real tests, use one latch to mark "producer reached just before `put`" and another to signal completion. Never use a fixed `sleep` to judge blocking state. You can use a controlled executor or test hook to confirm the producer entered the wait.

Test cancellation and shutdown separately: if the consumer stops while a producer is waiting for a slot, the system must wake the producer and return an appropriate stop/error outcome.

## 11. Testing reject, drop, and spill policies

Each overflow policy has a distinct contract and therefore distinct assertions.

### 11.1. Reject

- Submitting when the queue is full must return a rejection or throw the defined exception.
- Callers must know the item was not accepted.
- Retries occur only under a bounded policy.
- Rejection counters increment accurately.
- Items must never be reported accepted when not stored.

### 11.2. Drop newest or drop oldest

- Verify the exact records evicted.
- Check drop counters and reasons.
- Check the ordering of surviving records.
- Verify mandatory-branch records are never dropped if the contract forbids data loss.
- Check alerts when drop rates exceed thresholds.

### 11.3. Spill-to-disk or durable queue

- Drive the queue past its memory threshold.
- Verify payloads move to the expected storage region.
- Read records back and compare ID/hash/content.
- Restart the process or node per test plan.
- Verify the backlog recovers and finishes processing.
- Test disk quotas, retention, and behavior when the disk is full.

Spill-to-disk expands buffers only while storage has capacity and a clear policy. A full disk is still an overload scenario that must be tested.

## 12. Testing Reactive Streams demand and backpressure

Reactive Streams and `java.util.concurrent.Flow` enforce a demand protocol. The subscriber calls `request(n)` to signal it can accept at most `n` more items.

A contract test should verify:
- The publisher emits no `onNext` before receiving demand.
- After `request(n)`, the subscriber receives at most `n` items until requesting more.
- Multiple requests accumulate per protocol.
- `cancel()` stops further emissions per contract.
- `onError` or `onComplete` emits a terminal signal at most once.
- No `onNext` occurs after a terminal signal.
- Adapters between callbacks, queues, and publishers never lose demand.

Example using Reactor and `StepVerifier`:

```java
Flux<Integer> source = Flux.range(1, 5);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

The test starts with zero demand, requests two items, requests one more, and finally cancels. This verifies demand-driven emission without real-time waiting.

For libraries implementing Reactive Streams, use the Reactive Streams TCK to verify `Publisher`/`Subscriber` protocol compliance. `StepVerifier` fits testing behavior of a specific Reactor pipeline; the TCK checks the general protocol contract.

## 13. Testing ordering and data integrity

When a slow branch finishes later than a fast branch, outputs may complete out of input order. Tests must distinguish:
- Order received from source.
- Order enqueued.
- Order consumer begins processing.
- Order processing finishes.
- Order committed at sink.

Use sequence numbers or business keys to reconcile. For ordering requirements, verify order at the exact boundary promised by the contract. Do not infer commit order simply because a queue is FIFO if multiple consumers run concurrently.

Check loss and duplication using ID sets:
- Input IDs.
- Accepted IDs.
- Processed IDs.
- Rejected IDs.
- Dropped IDs.
- Pending IDs.

Under a lossless policy, every accepted ID must end in exactly one defined terminal state: processed, durably pending, or dead-lettered. One ID must never produce two business outputs if the contract specifies an exactly-once effect. With retries, sink idempotency is typically required rather than assuming transport never redelivers.

## 14. Testing failures in the slow branch

A slow branch can turn into a failing branch. Test scenarios:
- Consumer throws an exception while processing a record.
- Downstream service times out.
- Connection pool runs out of slots.
- Rate limits return transient errors.
- Queue rejects due to being full.
- Consumer restarts while holding a backlog.
- Retries exceed the allowed limit.

Verify failure routing preserves record identity and cause. Transient errors can be retried boundedly; data errors must be rejected/dead-lettered; prolonged system outages may require a circuit breaker or pausing the source.

Never allow infinite retries to grow a retry queue unboundedly. Tests should check retry budgets, backoff, jitter, and dead-letter counters.

## 15. Testing recovery after a full buffer

A key test is proving the system not only halts/protects itself under overload, but also recovers cleanly.

Scenario:

1. Start a slow consumer or hold the consumer with a latch.
2. Emit data until the queue fills.
3. Verify the overflow policy triggers.
4. Record queue depth and accepted/rejected/dropped counts.
5. Release or restart the consumer.
6. Wait for the backlog to drain using a condition with a deadline.
7. Verify accepted records are processed per contract.
8. Verify queue depth returns to normal.
9. Verify the source resumes emitting and latency recovers.
10. Verify no retry storms or duplicates occur after recovery.

Tests must also cover the state "consumer resumed, yet throughput remains below arrival rate." In that case, the queue continues to grow; restarting the consumer alone does not mean the bottleneck is resolved.

## 16. Load tests, stress tests, and soak tests

These three test types answer different questions.

| Test type | Goal | How to run |
|---|---|---|
| Load test | Verify performance at expected load | Ramp up to target throughput |
| Stress test | Find limits and behavior beyond capacity | Raise source rate until queue/CPU/IO saturates |
| Soak test | Detect degradation over time | Sustain load long enough to spot memory, queue, and resource leaks |

### 16.1. Load test

Build workloads close to production distributions: payload sizes, key skew, error rates, and processing times. Measure end-to-end throughput, p95/p99 latency, and queue age—not merely source emission rate.

### 16.2. Stress test

Step up the source rate incrementally. Identify where queues trigger backpressure, where rejections start climbing, CPU/heap/disk behavior, and downstream responses. Tests must include stop conditions to avoid taking down shared environments.

### 16.3. Soak test

Hold load over an extended duration to detect:
- Slow, continuous queue growth.
- Heap failing to return to baseline.
- Connection or thread leaks.
- Growing retry backlogs.
- Uncleaned disk spills.
- Latency steadily creeping upward over time.

## 17. Failure injection and distributed testing

In distributed systems, full queues often coincide with network faults, node restarts, or sink outages.

Faults to simulate:
- Brief network partitions between stages.
- Elevated downstream latency.
- Restarting a worker with a non-empty queue backlog.
- Making the broker/database reject requests.
- Slowing down one partition relative to others.
- Exhausting disk space or throttling storage.
- Disconnecting coordinator/workers in the test environment.
- Re-sending the same event to verify idempotency.

After each fault, verify:
- Are source offsets/acknowledgements right?
- Which records committed and which remain pending?
- Does recovery introduce duplicates or gaps?
- Do queues drain after dependencies recover?
- Does one failing partition stall the entire graph?
- Do metrics and alerts pinpoint the affected node/branch?

Run failure injection in isolated environments with load caps and clear recovery plans. Never experiment carelessly with production traffic.

## 18. Metrics and thresholds to assert

Useful metrics for overload tests:

| Metric | Meaning | Sample assertion |
|---|---|---|
| Queue depth | Items currently waiting | Never exceeds configured capacity |
| Queue bytes | Size of backlog | Remains within byte budget |
| Oldest item age | Age of longest-waiting item | Below SLA after recovery |
| In-flight count | Items currently processing | Never exceeds concurrency limit |
| Producer blocked time | Time spent waiting by producer | Increases when backpressure engages |
| Rejected count | Rejected items | Matches overflow count |
| Dropped count | Dropped items | Equals 0 if contract forbids drops |
| Retry count | Number of retries | Never exceeds retry budget |
| Completion rate | Rate of finished items | Recovers to target level |
| End-to-end latency | Source-to-sink delay | Within SLO at expected load |

Do not set thresholds on a single metric alone. Low queue depth alongside high queue age can still signal a bug; high throughput paired with rising duplicates is not success.

## 19. Diagnosing failing tests

| Symptom | Possible cause | What to check |
|---|---|---|
| Queue never fills | Consumer is not actually held or producer is too slow | Check latches and submission rate |
| Test passes/fails intermittently | Race condition or reliance on `sleep` | Replace with latches/barriers and deadlines |
| Producer blocks forever | Consumer never released or shutdown fails to wake producer | Check `finally`, interrupts, and cancellation |
| Queue exceeds expected limit | Hidden extra queues or buffers | Count all in-flight tasks and executor backlogs |
| Fast branch also stalls | Coupled backpressure or congested shared executor | Check fork policy and thread pools |
| Records lost on overflow | Rejections/drops mishandled by caller | Check accepted contract and error routes |
| Duplicates after recovery | Non-idempotent retries or wrong ack timing | Check sink keys and commit boundaries |
| Queue drains too slowly | Consumer throughput below arrival rate | Measure service time and downstream limits |
| Memory grows despite bounded queue | Backlogs of futures/tasks/results elsewhere | Profile heap, executor queues, and completed results |

When a test fails, save the input seed, source rate, queue capacity, executor configuration, and event timeline. This makes bugs reproducible.

## 20. Test-plan design workflow

### Step 1 — Draw the topology

Mark sources, forks, branches, queues, consumers, and sinks. Label which queues are bounded and which could grow unboundedly.

### Step 2 — Write each branch's contract

Identify mandatory vs. best-effort branches, overflow policies, ordering, and retries.

### Step 3 — Choose test control points

Place latches or test hooks at the source, before queues, inside consumers, and before sinks to hold each stage in deterministic states.

### Step 4 — Test the baseline

Run the source slower than consumers to confirm the flow behaves normally under healthy conditions.

### Step 5 — Induce controlled overload

Increase source rate or hold consumers until queues fill. Verify backpressure/rejection/drop per contract.

### Step 6 — Test branch isolation

Slow down one branch at a time and observe the other branches. Confirm coupling or isolation matches the design.

### Step 7 — Test recovery

Release consumers, drain the backlog, and reconcile IDs, ordering, retries, and duplicates.

### Step 8 — Expand to load/stress/soak

Use near-production workloads and payloads; measure throughput, latency, memory, and queue age.

### Step 9 — Failure injection

Simulate timeouts, restarts, network partitions, and sink failures in a test environment.

### Step 10 — Save evidence

Archive test results, metric snapshots, event timelines, configurations, and seeds so regression tests remain reproducible.

## 21. Pipeline acceptance checklist

1. **Topology:** are sources, branches, queues, and sinks clearly documented?
2. **Capacity:** does every buffer enforce object and byte bounds?
3. **Rate mismatch:** was the test run with the source faster than consumers?
4. **Slow branch:** was each branch slowed down individually?
5. **Full buffer:** was the exact overflow policy verified?
6. **Backpressure:** does the source pause/block/throttle per contract?
7. **Branch policy:** was coupled vs. independent behavior verified?
8. **Loss:** does every accepted record reach a defined terminal state?
9. **Duplicates:** are retries/replays idempotent?
10. **Ordering:** is ordering checked at the right boundaries?
11. **Concurrency:** do in-flight tasks stay within limits?
12. **Cancellation:** do producers/consumers stop safely on shutdown?
13. **Recovery:** do queues drain after downstream recovers?
14. **Demand:** do Reactive Streams never emit beyond `request(n)`?
15. **Metrics:** are queue depth, bytes, age, blocked, rejected, and dropped observed?
16. **Load:** do throughput and latency meet targets at expected load?
17. **Stress:** does the system behave deterministically past capacity?
18. **Soak:** is there zero unbounded backlog or memory leak growth?
19. **Failure injection:** were timeouts, restarts, and network faults tested?
20. **Reproducibility:** are tests free from `sleep` and accidental schedules?

Testing fast sources, slow branches, and full buffers must prove the pipeline's contract when producers and consumers fall out of balance. Bounded queues need explicit overflow policies; multi-branch forks must define whether backpressure is coupled or isolated; concurrency tests must synchronize with latches/barriers rather than relying on sleep. Outcomes must be evaluated across loss, duplicates, ordering, queue depth, queue age, in-flight count, and recovery behavior. Only when these invariants are verified across unit, integration, load, and failure-injection levels can we trust the dataflow under rising load and branch bottlenecks.
