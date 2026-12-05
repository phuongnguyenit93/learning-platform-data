# Running Batch Evaluation with Bounded Concurrency

A Spring AI evaluation case typically consists of **generating an answer**, **collecting RAG/tool evidence**, **running evaluators**, and **saving results**. With 10 cases, a team can run them sequentially one by one. However, when the dataset grows to 1,000–10,000 cases, sequential execution takes too long; while firing 1,000 concurrent calls by launching every request at once can trigger `429 Too Many Requests` errors, timeouts, unbounded queue memory growth, unpredictable costs, and missing cases in the results.

The solution is **batch evaluation with bounded concurrency**: allowing a controlled number of jobs *in progress* simultaneously, while controlling the number of unfinished jobs, external service call rates, retry behavior, and complete result recording. This is not merely a Java speedup trick; it determines the **reliability, reproducibility, and fairness of evaluation results**.

In the **Evaluation Workflow** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module, this lesson focuses on organizing batch dataset runs with bounded concurrency, scoring relevance/fact checking/RAG/tool calling, and linking results with metrics, traces, tokens, cost, and latency by prompt/model/pipeline version.

## 1. Learning Objectives

After completing this lesson, you can:

- Distinguish `batch size`, `parallelism`, `in-flight limit`, queue length, `rate limit`, and token quota.
- Explain why a thread pool with a fixed number of workers is **not enough** to protect the application if its task queue is unbounded.
- Run a batch of evaluation cases in Java with an **upper bound on unfinished attempts**, capturing complete outcomes even when some attempts fail.
- Configure timeouts, retries, backoff, and separate limits for models, evaluators, VectorStore, and tool backends.
- Distinguish execution errors, scoring errors, quality FAILs, unevaluated cases, and canceled cases.
- Collect metrics/traces on throughput, concurrency levels, p95 latency, 429 errors, tokens, and cost.
- Select a concurrency level through controlled experimentation rather than simply increasing thread counts.
- Keep test cases isolated so parallel execution does not leak memory, tool state, or data between cases.
- Compare baseline/candidate runs under equivalent configuration, quota, dataset, and scoring rules.

## 2. Core Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Batch** | A processing run over a defined set of cases | `runId=batch-2026-05-v1` containing 500 cases |
| **Batch size** | Number of cases grouped in a run or input chunk | 500 cases in one run |
| **Concurrency** | Number of tasks actively executing or waiting on I/O at a given moment | Max 8 in-flight cases |
| **Parallelism** | Number of work units actually executing simultaneously on compute resources | Multiple CPU threads processing at once |
| **In-flight window** | Number of tasks submitted whose results have not yet been collected | `inFlight ≤ 8` |
| **Queue capacity** | Number of waiting tasks held in a queue | Do not enqueue all 500 cases upfront |
| **Rate limit** | Limit on requests per unit of time | Provider allows 60 RPM |
| **Token quota** | Limit on tokens within a time window | Provider allows 120,000 TPM |
| **Retry** | Retrying after a recoverable error | Retry 429 after `Retry-After` |
| **Backpressure** | Producer slows down submission when downstream cannot keep up | Only submit a new case after a previous one completes |

**Concurrency is not a rate limit.** A max of 4 concurrent calls can still exceed 60 requests/minute if each call finishes in 100 ms. Conversely, keeping 20 workers does not help if the provider only accepts very few requests/minute.

**A single case is also not necessarily a single model call.** Within one attempt, RAG may call embeddings, ChatModel may request a tool and then call the model a second time, and the evaluator may call an additional judge model. Therefore, limiting *running cases* and limiting *calls to a provider* are two separate control layers.

### 2.1. Unbounded vs. Bounded Example

~~~mermaid
flowchart TD
    A["Dataset of 1,000 cases"] --> B{"Scheduling strategy?"}
    B -- "Submit all at once" --> C["1,000 Futures / tasks submitted"]
    C --> D["Long queue or burst of calls"]
    D --> E["429s, timeouts, cascading retries"]
    B -- "8-case window" --> F["Max 8 unfinished attempts"]
    F --> G["Wait for 1 attempt to complete"]
    G --> H["Save result + submit 1 more case"]
    H --> F
~~~

In the bounded branch, the dataset can be large, yet the number of tasks **submitted to the executor and not yet completed** never exceeds a threshold. When result processing slows down, task submission also slows down: that is runner-level backpressure.

## 3. Why Does Batch Evaluation Need Bounded Concurrency?

### 3.1. Protecting Quotas and Stability

Model services, embeddings, vector databases, and tool backends all have resource limits. With too many concurrent requests:

- Providers may return 429 or throttle, triggering heavy retries.
- Connection pools, sockets, memory, buffers, and CPU become over-utilized.
- Tool backends may overload or overwrite test state.
- Queue wait times distort normal model behavior; latency measurements become skewed.
- Error patterns cluster on cases running during load spikes, making quality regressions hard to interpret.

### 3.2. Avoiding Unbounded Queues

Example:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(8);

for (EvaluationCase testCase : allCases) {
    pool.submit(() -> evaluate(testCase));
}
~~~

The snippet above **only fixes the number of worker threads**. In the JDK, `newFixedThreadPool` uses a task queue capable of accepting huge numbers of items; calling `submit` for millions of cases can still retain millions of pending tasks/Futures. That poses memory risks and makes stopping/recovery difficult.

**True bounding** must control the *number of submitted tasks not yet collected*, or use a bounded-capacity queue with an appropriate rejection/backpressure mechanism.

### 3.3. Ensuring Result Integrity

In a batch, case #20 may finish before case #2. If code writes verdicts to the "current row" without attaching `caseId`/`attemptId`, results get misattributed.

A proper runner must ensure:

1. Every attempt has a unique identifier.
2. Results and errors are attached directly to the attempt.
3. Durable writes do not overwrite each other across threads.
4. Technically failed cases never disappear from the denominator.
5. Re-runs have clear retry/idempotency policies, especially for tools with side effects.

## 4. Scope of Limits: Multiple Layers, Not Just One Thread Pool

An evaluation pipeline can include these steps:

~~~mermaid
flowchart LR
    C["Case scheduler<br/>max in-flight"] --> R["RAG / VectorStore"]
    R --> M["ChatModel<br/>provider quota"]
    M --> T["Tool backend<br/>concurrency / permissions"]
    T --> J["LLM judge<br/>provider quota"]
    J --> W["Result writer"]
    C -.-> O["Run metrics / tracing"]
    R -.-> O
    M -.-> O
    T -.-> O
    J -.-> O
~~~

Not every case passes through every step. But at each boundary, identify **which resource is the bottleneck**.

| Boundary | What Needs Protection | Typical Control |
| --- | --- | --- |
| Entire batch | Number of active attempts | Bounded in-flight window |
| ChatModel provider | Concurrent calls, RPM/TPM | Semaphore + rate limiter/token budget |
| Embedding provider | Embedding quota, input size | Separate limit; avoid redundant embeddings |
| VectorStore | Connection pool, query timeout, latency | Pool/timeouts and query limits |
| Tool backend | Connections, permissions, transactions | Concurrency cap, sandbox, idempotency |
| LLM judge | Evaluator tokens and quota | Separate scoring batch or shared cap |
| Result store | I/O throughput, transaction size | Controlled writes, checkpoints |

### 4.1. When the Evaluator Uses the Same Provider as the Main Model

Suppose 8 cases run concurrently, each calling a ChatModel to generate an answer and then a judge model to score it. If ChatModel and judge share the same provider account quota, firing 8 + 8 uncoordinated calls can cause a load spike.

There are two reasonable ways to organize this:

- **A single sequential per-case pipeline**, with a shared limit wrapping *all provider calls*.
- **Two separate stages**: generate and store evidence first, then score in a separate batch; both share a common quota mechanism if they can overlap.

Limiting concurrency at the *runner* does not automatically replace a provider limiter, especially when one attempt generates multiple model/tool calls.

### 4.2. Local Limits Do Not Bound Multiple Processes

`Semaphore(4)` inside one JVM only limits threads using that specific semaphore. If 5 runners run across 5 machines, the total can still reach 20 concurrent calls. When multiple instances or parallel jobs exist, you must coordinate system-wide quotas or partition budgets per runner.

Never mistake a thread-local/process-local limit for an account-wide provider guarantee.

## 5. Choosing an Initial Concurrency Level

There is no single `maxConcurrency` suitable for every model. It depends on per-case duration, calls per case, provider quotas, resources, and cost.

### 5.1. Thinking in Terms of Latency and Throughput

In steady state, under the assumptions of Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- \(L\): average number of jobs in the system under consideration;
- \(\lambda\): completion throughput (cases/second);
- \(W\): average time a job spends in the system (seconds).

If a case takes 2 seconds on average and 4 cases are executing, ideal throughput is roughly \(4/2=2\) cases/second, **assuming no other bottlenecks**. This is an estimation model, not a speed guarantee.

If concurrency increases from 4 to 16 while the provider is capped at 60 requests/minute, actual throughput may not increase, while 429s and latency rise.

### 5.2. Controlling Both RPM and TPM

Suppose each case has:

- 1 model call to generate the answer;
- 1 model call to score;
- roughly 2,000 total tokens (input + output) across both calls.

**Hypothetical** account quota: 60 requests/minute and 60,000 tokens/minute.

Throughput limit due to request count:

\[
\frac{60\ \text{requests/min}}{2\ \text{requests/case}}
=30\ \text{cases/min}.
\]

Limit due to tokens:

\[
\frac{60{,}000\ \text{tokens/min}}{2{,}000\ \text{tokens/case}}
=30\ \text{cases/min}.
\]

Whether the runner has 8 or 80 workers, sustained throughput under these **two hypothetical quotas** cannot exceed roughly 30 cases/minute if all calls count toward the same cap. In practice, leave headroom, account for token variance, and follow specific provider quota windows.

A pragmatic formula to find a starting threshold:

\[
\text{targetThroughput}
\leq \min(
\text{latency/concurrency capacity},
\text{RPM capacity},
\text{TPM capacity},
\text{downstream capacity}
).
\]

### 5.3. Tuning Procedure

1. Start small, e.g., `maxInFlight=1` or `2`.
2. Run on a representative sample of cases, keeping prompt/model/dataset and load configuration fixed.
3. Try `2 → 4 → 8`; monitor throughput, p50/p95 latency, 429s, timeouts, tokens, and cost.
4. Stop increasing if throughput no longer scales proportionally, 429s appear, latency spikes, or evaluation becomes unstable.
5. Lock in the appropriate threshold and record it in the run manifest so benchmarks remain comparable.

Do not rely solely on CPU core counts: networked model calls are typically I/O- and provider-quota-bound, whereas local tokenization, rule evaluation, or parsing may use more CPU.

## 6. Data to Freeze Before Running a Batch

A batch should not just have a "run everything" parameter. You need to know what is being measured and with which configuration.

### 6.1. Dataset Record

~~~json
{
  "datasetVersion": "support-eval-v2",
  "caseId": "REFUND-001",
  "question": "How long is the Pro plan eligible for a refund?",
  "referenceFacts": ["14 days from the purchase date"],
  "referenceDocumentIds": ["policy-v3#pro"],
  "expectedRetrievalIds": ["policy-v3#pro"],
  "tags": ["rag", "policy", "vi"],
  "rubricVersion": "support-rubric-v2"
}
~~~

The "14 days" policy in this lesson is **hypothetical data for practice purposes**.

### 6.2. Run Manifest

~~~yaml
runId: eval-batch-2026-05-18-candidate
datasetVersion: support-eval-v2
promptVersion: support-prompt-v4
modelVersion: model-candidate
corpusVersion: policy-v3
indexVersion: vector-index-v3
pipelineVersion: rag-v2
judgeVersion: judge-v1
rubricVersion: support-rubric-v2
scheduler:
  maxInFlightCases: 4
  maxProviderConcurrentCalls: 3
  targetProviderRequestsPerMinute: 48
  maxAttemptsPerCase: 3
  perModelCallTimeoutSeconds: 25
environment: staging
~~~

This is a **custom-designed format**, not a default Spring AI configuration. Concurrency/quota values are examples and must be calibrated to real limits.

### 6.3. Rules for Identifying Cases and Attempts

- `runId` identifies an evaluation batch sharing one configuration set.
- `caseId` identifies the test case and expectations.
- `attemptId` identifies **one specific execution** of the case.
- `retryNo` identifies a retry of a call or attempt depending on the contract.
- `traceId` links to the trace if the request has tracing enabled.
- `rubricVersion` and `judgeVersion` distinguish changes in the scoring method.

The same `caseId` can appear in multiple runs. Do not assign results by completion order; completion order is not guaranteed to match dataset order.

## 7. Bounded In-Flight Algorithm: Sliding Window

A straightforward approach suited for a single-JVM runner is **submitting at most N tasks**. Whenever one task completes, retrieve the result, save it or emit an event, and submit exactly one new task. This is a sliding window.

~~~text
pending cases: [1,2,3,4,5,6,7,8,9,...]
maxInFlight = 3

submit 1,2,3
inFlight = 3

case 2 completes → record result 2 → submit case 4
inFlight = 3

case 1 completes → record result 1 → submit case 5
inFlight = 3

...
after all submitted:
drain remaining tasks
mark batch completed only when every case has a terminal outcome
~~~

**Benefits:**

- Caps the number of tasks submitted whose results have not yet been collected.
- Avoids creating a Future queue the size of the entire dataset.
- Prevents completed results from being blocked by a slow preceding case (*head-of-line blocking*).
- Easy to write each outcome upon completion and track progress.

**Limitation:** a task that hangs indefinitely still holds a slot. You must configure timeouts on I/O/provider/tool calls and maintain an appropriate cancellation/recovery policy.

## 8. Java: Implementing the Runner with `ExecutorCompletionService`

The Java 17+ example below intentionally separates **scheduling**, **application work**, and **result writing**. The runner does not depend on a specific Spring AI provider; it can invoke a `CaseProcessor` wired to Spring AI services.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.*;
import java.util.function.Consumer;

public final class BoundedEvaluationRunner {

    public record EvalCase(
            String caseId,
            String question,
            String group) {}

    public enum ExecutionStatus {
        COMPLETED, FAILED, INTERRUPTED
    }

    public record CaseOutcome(
            int inputIndex,
            String caseId,
            String group,
            ExecutionStatus status,
            String answer,
            String errorType,
            long durationNanos) {}

    @FunctionalInterface
    public interface CaseProcessor {
        String process(EvalCase testCase) throws Exception;
    }

    public static void run(
            List<EvalCase> cases,
            int maxInFlight,
            CaseProcessor processor,
            Consumer<CaseOutcome> resultSink)
            throws InterruptedException, ExecutionException {

        Objects.requireNonNull(cases);
        Objects.requireNonNull(processor);
        Objects.requireNonNull(resultSink);

        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be >= 1");
        }

        ExecutorService workers = Executors.newFixedThreadPool(maxInFlight);
        CompletionService<CaseOutcome> completions =
                new ExecutorCompletionService<>(workers);
        boolean finished = false;

        try {
            int nextIndex = 0;
            int inFlight = 0;

            // Load initial window; do not submit the entire dataset.
            while (nextIndex < cases.size() && inFlight < maxInFlight) {
                int index = nextIndex++;
                completions.submit(() -> execute(index, cases.get(index), processor));
                inFlight++;
            }

            while (inFlight > 0) {
                // Take whichever task finishes first.
                Future<CaseOutcome> completed = completions.take();
                CaseOutcome result = completed.get();

                // Single-threaded write on the coordinator thread, never overwriting by case order.
                resultSink.accept(result);
                inFlight--;

                if (nextIndex < cases.size()) {
                    int index = nextIndex++;
                    completions.submit(
                            () -> execute(index, cases.get(index), processor));
                    inFlight++;
                }
            }

            finished = true;
        } finally {
            if (finished) {
                workers.shutdown();
            } else {
                // If runner is interrupted, sink fails, or an unhandled error occurs,
                // ask running tasks to stop; I/O must support timeouts.
                workers.shutdownNow();
            }
        }
    }

    private static CaseOutcome execute(
            int index,
            EvalCase testCase,
            CaseProcessor processor) {

        long started = System.nanoTime();

        try {
            String answer = processor.process(testCase);
            return new CaseOutcome(
                    index,
                    testCase.caseId(),
                    testCase.group(),
                    ExecutionStatus.COMPLETED,
                    answer,
                    null,
                    System.nanoTime() - started);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return new CaseOutcome(
                    index,
                    testCase.caseId(),
                    testCase.group(),
                    ExecutionStatus.INTERRUPTED,
                    null,
                    ex.getClass().getSimpleName(),
                    System.nanoTime() - started);
        } catch (Exception ex) {
            return new CaseOutcome(
                    index,
                    testCase.caseId(),
                    testCase.group(),
                    ExecutionStatus.FAILED,
                    null,
                    ex.getClass().getSimpleName(),
                    System.nanoTime() - started);
        }
    }

    private BoundedEvaluationRunner() {}
}
~~~

### 8.1. Using the Runner with Spring AI

Assume the project already has a `ChatClient` configured with a model, advisors, and required business checks:

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.springframework.ai.chat.client.ChatClient;

// Example inside a method allowed to throw Exception:
List<BoundedEvaluationRunner.EvalCase> cases = List.of(
        new BoundedEvaluationRunner.EvalCase(
                "REFUND-001", "How long is the Pro plan refund window?", "rag"),
        new BoundedEvaluationRunner.EvalCase(
                "REFUND-002", "What happens after the deadline?", "no-evidence"));

ChatClient chatClient = configuredChatClient;
List<BoundedEvaluationRunner.CaseOutcome> results =
        new CopyOnWriteArrayList<>();

BoundedEvaluationRunner.run(
        cases,
        3,
        testCase -> chatClient.prompt()
                .user(testCase.question())
                .call()
                .content(),
        results::add);
~~~

`configuredChatClient` is **an object already created/configured by the application**, not a built-in Spring AI variable. In a real system, `CaseProcessor` should invoke the exact RAG/tool pipeline used in production and capture evidence; calling a ChatClient without its RAG advisor will not test real retrieval.

`CopyOnWriteArrayList` in the example is only for inspecting results in memory. For large batches, use a sink that writes with checkpoints to a database/JSONL or result system; avoid holding millions of answers and contexts in RAM. Since `resultSink.accept` runs on the coordinator thread, a regular sequential writer can work well as long as it handles I/O errors and file lifecycle properly.

### 8.2. Why Does This Approach Truly Bound Tasks?

A new task is only submitted **after** the runner retrieves and records a completed `CaseOutcome`. Even if workers process very fast, at most `maxInFlight` uncollected tasks exist in the executor at any instant.

However, distinguish carefully:

- **Bounded submitted attempts:** guaranteed by this code.
- **Bounded provider calls:** not yet guaranteed if a single attempt makes multiple parallel calls or if other runners exist.
- **Bounded execution time:** not yet guaranteed if the provider/tool lacks timeouts.
- **Bounded memory of results:** depends on `resultSink`; collecting all results into a list still grows RAM with dataset size.

### 8.3. Why Retrieve Results with `CompletionService`?

If you use a list of `Future`s and call `future.get()` in input order, case #1 taking 30 seconds can stall the coordinator even when cases #2–#8 have already finished. `ExecutorCompletionService.take()` returns whichever Future **completed first**, allowing slots to be replenished promptly.

Results arrive in completion order, so `inputIndex` and `caseId` help re-sort for reporting. Never assign IDs based on "this is the fifth result read".

### 8.4. Limitations of the Example and What Needs to Be Added

This is a **sample scheduler**, not a complete production system:

- Tasks returning business errors or normal exceptions are recorded as `FAILED`; severe `Error`s may cause `Future.get()` to throw `ExecutionException` and halt the batch. You must define how infrastructure errors are handled.
- If `resultSink` throws an exception, the run aborts; mark it `ABORTED/PARTIAL`, preserve checkpoints, and never report it as a completed batch.
- If a thread is interrupted, `shutdownNow()` only sends an interrupt signal; blocking I/O that ignores interruption may keep running. Timeouts are needed at the client/SDK/tool level.
- The code does not automatically enforce RPM/TPM, perform retries, or provide distributed coordination.
- A `COMPLETED` result means **a technical response was generated**. It is **not synonymous with quality PASS**; downstream evaluators must still run.

## 9. Testing Concurrency Limits with JUnit

A test can use a fake processor to count how many tasks actually run simultaneously. No real provider calls are needed to test the scheduling algorithm.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class BoundedEvaluationRunnerTest {

    @Test
    void neverExceedsConfiguredInFlightLimit() throws Exception {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        List<BoundedEvaluationRunner.CaseOutcome> outcomes =
                new ArrayList<>();

        List<BoundedEvaluationRunner.EvalCase> cases =
                java.util.stream.IntStream.range(0, 30)
                        .mapToObj(i -> new BoundedEvaluationRunner.EvalCase(
                                "CASE-" + i, "Question " + i, "demo"))
                        .toList();

        BoundedEvaluationRunner.run(
                cases,
                4,
                testCase -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);

                    try {
                        Thread.sleep(15);
                        return "answer for " + testCase.caseId();
                    } finally {
                        active.decrementAndGet();
                    }
                },
                outcomes::add);

        assertEquals(30, outcomes.size());
        assertTrue(peak.get() <= 4);
        assertTrue(outcomes.stream()
                .allMatch(r -> r.status()
                        == BoundedEvaluationRunner.ExecutionStatus.COMPLETED));
    }
}
~~~

The test proves observed concurrency never exceeded 4 in the simulated task. It does not prove maximum throughput, does not test provider quotas, and does not verify relevance/factual correctness scoring.

### 9.1. Other Tests You Should Write

- Empty dataset → runner finishes with 0 results without hanging.
- `maxInFlight=0` → rejects configuration.
- One case throws an exception → records that case's outcome and continues the rest.
- Results finish out of input order → IDs and indices remain accurate.
- Sink throws an error → run is not marked successful, partial state is recorded.
- Runner is interrupted → stopping policy applies and unfinished cases are marked.
- Client repeatedly returns 429 → retries are bounded and stay within budget.
- Two runs execute concurrently → shared provider quota is not exceeded if required by design.

## 10. Separate Limits for ChatModel and Evaluator Calls

The **case window** limits active attempts. However, a single attempt can invoke the model across multiple turns. When you must limit requests to the same provider, add a semaphore around **every provider call site**.

~~~java
import java.util.concurrent.Semaphore;
import org.springframework.ai.chat.client.ChatClient;

public final class ProviderCallGate {

    private final Semaphore permits = new Semaphore(3, true);
    private final ChatClient chatClient;

    public ProviderCallGate(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String complete(String question) throws InterruptedException {
        permits.acquire();
        try {
            return chatClient.prompt()
                    .user(question)
                    .call()
                    .content();
        } finally {
            permits.release();
        }
    }
}
~~~

This limits **three calls concurrently inside `complete` on the same instance**. If Spring AI makes nested calls or another model bypasses `ProviderCallGate`, those calls are not controlled by this semaphore.

In particular, if `ChatClient` here is configured with tool calls and automatically initiates follow-up model turns, place the semaphore boundary at **each provider/model invocation level** when quotas apply per request. Holding a permit across the entire `chatClient.call()` chain only limits *active conversations*, without automatically counting individual provider requests inside each conversation.

### 10.1. Avoiding Deadlocks When Using Multiple Semaphores

If one job holds permit A and waits for permit B, while another holds B and waits for A, deadlock can occur. Establish a consistent permit acquisition order, or avoid holding a permit for an unused resource while waiting on another resource.

For instance, do not hold a "model provider" permit throughout tool backend execution if all pipelines share that permit and doing so needlessly throttles throughput. Gate granularity should match the **actual resource protected by the quota**.

### 10.2. Do Virtual Threads Replace Concurrency Limits?

No. Java virtual threads are great for many I/O-bound tasks, but **they do not limit the number of calls to a provider**. Using `Executors.newVirtualThreadPerTaskExecutor()` to spawn a thread per case without an in-flight cap can still blow through quotas.

Underlying threads are an execution mechanism; **bounded scheduling, rate limiting, and backpressure** are load policies needed whether using platform threads or virtual threads.

## 11. Rate Limiting and Retries: Two Complementary Safeguards

A semaphore controls **concurrent** calls; a rate limiter controls **new calls over time**. Providers may enforce both rules plus a TPM quota.

### 11.1. Rate Limit Policy

If a provider allows up to 60 RPM, a runner might set a safe target of 45–50 RPM depending on the workload. The rate limiter must be shared across all call sites using the same quota; if workers independently sleep 1 second before sending requests, they can still fire simultaneously and create bursts.

A `token bucket` or windowed permit issuer can pace outgoing requests. For TPM, estimate tokens before a request and reconcile actual usage afterward; if estimates underpredict actuals, handle the discrepancy and keep a safety buffer.

**Do not confuse `input tokens` with `total tokens` in quotas.** TPM calculation rules, output token reservation, and caching may differ by provider; verify against actual quota contracts.

### 11.2. Classifying Errors Before Retrying

| Scenario | Auto-Retry? | Notes |
| --- | --- | --- |
| 429 / rate limit | Usually yes, respecting `Retry-After` and budget | Do not resend immediately |
| 503 / transient error | Possible, bounded retries | Exponential backoff + jitter |
| Read timeout | Possible if operation is safe, idempotent | Recognize the prior call may have executed |
| 400 / validation | Usually no | Fix data or code |
| 401/403 | Usually no | Check permissions/credentials |
| Rubric/evaluator error | Can retry scoring; keep evidence | Do not mark the answer as FAIL |
| State-mutating tool | Never retry blindly | Requires idempotency key/postconditions |

### 11.3. Bounded Backoff

Pseudocode:

~~~text
attempt = 1
while attempt <= maxAttempts:
    reserve provider rate/token budget
    acquire provider concurrency permit
    try:
        call provider with per-call timeout
        return success
    catch retryable transient error:
        if attempt == maxAttempts:
            return terminal failure
        sleep with capped exponential backoff + jitter
        honor Retry-After when provided
        attempt += 1
    catch non-retryable error:
        return terminal failure
    finally:
        release concurrency permit
~~~

Important: **release the concurrency permit before sleeping for backoff**, if the permit only guards active provider calls. Holding the permit during sleep unnecessarily stalls other work.

### 11.4. Retries Must Not Distort Evaluation Results

If case A succeeds immediately while case B succeeds after three retries, both may get an answer-quality PASS, yet their operational evidence differs. Record:

- `attemptCount`, retry reasons, total backoff wait time.
- Total latency seen by the test runner alongside individual provider call durations.
- Tokens/cost of all calls, including calls billed before failing when known.
- The final technical error if retries are exhausted.

Do not strip retries from results to make latency look "cleaner". Do not automatically classify all 429 errors as answer quality FAILs; they are execution/quota failures and must be reported separately.

## 12. Timeouts, Cancellation, and Checkpointing for Large Batches

Bounded concurrency does not stop a task from waiting forever. If `ChatClient` or a tool backend never responds, `CompletionService.take()` can block waiting for the final result.

### 12.1. Setting Timeouts at the Right Layers

- **Provider HTTP/client timeout:** connect/read or overall call timeouts via SDK configuration.
- **Tool backend timeout:** never wait indefinitely on a dependent service.
- **Attempt deadline:** end-to-end time limit for a single case.
- **Batch deadline:** prevents an entire run from dragging endlessly under prolonged quota/error issues.
- **Evaluator timeout:** prevents the judge step from holding slots forever once response generation finishes.

Calling `Future.get(timeout, unit)` on a Future **already returned by `CompletionService` after completion** does not solve hanging tasks. Deadlines must be applied to the running call itself or enforced by a coordinator capable of tracking and canceling incomplete tasks.

### 12.2. Cancellation Does Not Mean I/O Stopped

`future.cancel(true)` or `shutdownNow()` mainly sends an interrupt signal. Some blocking I/O libraries do not stop immediately. Check how your SDK/client supports cancellation and timeouts; do not assume resources are freed just because a Future is marked canceled.

Especially for tools with side effects, a client-side timeout **does not prove the backend operation did not happen**. On retry, use an idempotency key or inspect transaction state in the source system.

### 12.3. Checkpointing and Recovery

A batch of thousands of cases can be interrupted mid-run by machine restarts or storage errors. Save results after each case or in small chunks while persisting run state:

~~~yaml
runId: eval-batch-candidate-v2
status: PARTIAL
totalCases: 1000
finishedCases: 617
technicalCompleted: 590
technicalFailed: 27
unstartedOrIncomplete: 383
lastCheckpointAt: "2026-05-18T10:30:00Z"
~~~

Illustrative data. Recover by reading `caseId`/`attemptId` entries that already have durable results and scheduling only incomplete cases. Do not create duplicate verdicts and never treat lost cases as PASS.

**Operational recommendation:** distinguish re-executed attempts from prior attempts; store `retryOfAttemptId` or an equivalent version if needed. When running tools with side effects, use sandboxes or appropriate idempotency tokens.

## 13. Separating Answer Generation and Scoring When Needed

A sequential per-case pipeline like:

~~~text
case → retrieve → answer → evaluate → persist
~~~

is simple to build, but can hold slots for a long time because judge models are slow. For large datasets, split it into **two batches**:

~~~mermaid
flowchart LR
    D["Versioned dataset"] --> G["Generation batch<br/>N1 bounded"]
    G --> E["Durable execution evidence"]
    E --> J["Scoring batch<br/>N2 bounded"]
    J --> R["Verdicts + feedback"]
    R --> A["Aggregate + compare"]
    E --> T["Traces / usage / costs"]
    T --> A
~~~

**Benefits:**

- Re-run judges/rubrics without calling the generation model again, provided evidence is sufficient.
- Set different concurrency limits for generation and evaluation.
- Separate answer-generation cost from evaluation cost.
- Isolate evaluator errors so generated answers are not lost.

**Trade-off:** requires a durable evidence store and accurate `attemptId` joining. If generation and scoring share a provider quota and run concurrently, enforce a coordinated rate policy.

### 13.1. Minimal Two-Stage Record

~~~json
{
  "runId": "candidate-v2",
  "caseId": "REFUND-001",
  "attemptId": "candidate-v2-REFUND-001-1",
  "generation": {
    "status": "COMPLETED",
    "answerRef": "secure-answer-reference",
    "effectiveContextRefs": ["policy-v3#pro"],
    "traceId": "real-trace-id-if-present",
    "inputTokens": 1200,
    "outputTokens": 130
  },
  "evaluation": {
    "status": "PENDING",
    "rubricVersion": "support-rubric-v2",
    "judgeVersion": "judge-v1"
  }
}
~~~

After the judge completes, append a separate evaluation result **without overwriting** generation evidence. If effective context is missing, groundedness can remain `NOT_EVALUATED`.

### 13.2. Quality Definitions Must Not Change Under Concurrency

Running 8 cases simultaneously does not alter the definition of relevance, groundedness, or factual correctness. However, it can create indirect effects: shared memory, stateful tool fixtures, quota-induced timeouts, or higher provider latency. Therefore, enforce **per-case isolation** and report load conditions for fair comparisons.

## 14. State Independence: RAG, Tool Calling, and Memory in Batches

### 14.1. Memory and Conversation IDs

When using `ChatMemory`/Memory Advisors, each independent case must have its own conversation ID or properly reset memory state. If two workers share a conversation ID, case A's content can leak into case B's prompt, invalidating scores and risking data leakage.

For multi-turn conversation tests, turns **within the same case** must typically run in exact order, while independent cases can run in parallel.

### 14.2. VectorStore and Data Snapshots

When running batches to compare prompts/models, keep the corpus/index version fixed or explicitly note any data changes. If one worker updates the index while another evaluates, results become timing-dependent and hard to reproduce. Use snapshots or a stable test environment when exact comparisons are required.

### 14.3. Tool Backends and Fixture Data

If 8 cases share one test order and one case mutates its state, subsequent cases may receive unexpected results. You should:

- Use test doubles/sandboxes for state-mutating tools.
- Provision isolated fixture data per case or per run.
- Enforce backend authorization checks, schemas, idempotency, and postconditions.
- Avoid blind retries on non-idempotent operations.

### 14.4. Model Context and Shared Variables

Avoid shared mutable global variables like `currentCaseId`, `lastRetrievedDocuments`, or `lastAnswer` across concurrent workers. These can be overwritten mid-execution, causing an evaluator to score answer A against documents B.

Each task should receive an immutable input object, return an isolated `CaseOutcome`/evidence record, and reference `attemptId`. Use concurrency-safe clients according to the library's contract; stateful conversation objects or mutable builders must never be shared carelessly across tasks.

## 15. Collecting Metrics, Traces, and Evaluating Throughput

To know whether a batch uses a sensible concurrency setting, measure **both the runner** and **Spring AI components**.

### 15.1. Recommended Metrics

| Metric / Signal | Question Answered | Notes |
| --- | --- | --- |
| `casesSubmitted` / `casesFinished` | How far has the batch progressed? | Per run; never treat submitted as completed |
| `inFlightCases` | Is the cap holding? | Use a runner-level gauge |
| `runningProviderCalls` | How many calls are active at the provider? | Requires instrumentation at provider boundary |
| `caseDuration` p50/p95/p99 | How fast/slow are evaluation cases? | Measure end-to-end and per stage |
| `throughputCasesPerSecond` | How many cases/second complete? | Attach a clear measurement window |
| `429Count` / retryCount | Are quotas being exceeded? | Separate provider errors from tool errors |
| `technicalFailureRate` | How many cases failed technically? | Do not merge with quality FAILs |
| `judgeFailureRate` | Is the scorer running reliably? | NOT_EVALUATED is different from FAIL |
| `input/outputTokens` | Are prompt and output tokens growing? | Sum across all model calls |
| `estimatedCost` | What is the cost per batch/case? | Unit pricing by model and date |
| `qualityPassRate` | Are evaluated cases passing? | Always report sample size/denominator |

### 15.2. Measuring an Attempt with Micrometer

You can use `MeterRegistry` to record runner-specific metrics (without replacing Spring AI observations):

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class EvaluationMetrics {

    private final MeterRegistry registry;

    public EvaluationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(BoundedEvaluationRunner.CaseOutcome outcome) {
        Timer.builder("app.ai.evaluation.case.duration")
                .description("One evaluation execution attempt")
                .tag("stage", "generation")
                .tag("status", outcome.status().name())
                .register(registry)
                .record(outcome.durationNanos(), TimeUnit.NANOSECONDS);
    }
}
~~~

Never put `caseId`, raw questions, user IDs, or trace IDs into **metric tags**, as this causes high cardinality and privacy risks. Specific IDs belong in an access-controlled record/evidence store, linked to traces when available.

To get p95 from a timer in Prometheus, configure matching histograms/distributions; percentiles cannot be derived solely from sum and count.

### 15.3. Tracing with Custom Executors

Spring AI/Spring Boot can emit observations for `ChatClient`, `ChatModel`, `VectorStore`, and tool calls depending on version, but **trace context does not automatically propagate across every custom executor**. To link an attempt's spans with a parent trace from the evaluation runner, configure context propagation appropriate to your tracing system.

If sampling drops a trace, the record must note that no trace is available; never fabricate a "placeholder trace ID" and treat it as lookupable.

### 15.4. Measuring Runner and Evaluator Costs Separately

Model cost can be estimated from usage:

\[
\mathrm{modelCost}
=
\frac{\mathrm{inputTokens}\times \mathrm{priceInputPerMillion}}{10^6}
+
\frac{\mathrm{outputTokens}\times \mathrm{priceOutputPerMillion}}{10^6}.
\]

For example, with **hypothetical** pricing of 2 USD per million input tokens and 8 USD per million output tokens, 2,000 input and 500 output tokens give:

\[
\frac{2000\times2 + 500\times8}{10^6}
=0.008\ \mathrm{USD}.
\]

This figure excludes embeddings, reranking, tools/backends, infrastructure, caching, or evaluators. If an attempt makes multiple model calls, sum the cost of each call. If the judge also consumes tokens, report **generation cost** and **evaluation cost** separately so user-serving application costs are not confused with test-suite execution costs.

## 16. When Does Adding Concurrency Degrade Measured Quality?

Running many cases concurrently does not make a model semantically worse. However, excessive load can alter **execution conditions**, making comparisons unfair:

- 429s/timeouts leave many cases without answers to score.
- Retries and rate-limit backoffs cause abnormally high latency.
- Shared memory or tool fixtures corrupt answers.
- Index updates mid-evaluation cause cases to see different documents.
- Overloaded scorers raise `NOT_EVALUATED` rates or yield inconsistent feedback.
- Measured cost inflates from retries, making the candidate appear more expensive simply due to load differences.

Therefore, always **report concurrency and quota conditions**, not just the quality pass rate.

### 16.1. Separating Quality Regression from Overload

| Observation | What Can Be Concluded | What Still Needs Checking |
| --- | --- | --- |
| Relevance drops, no 429 errors | Lower quality on evaluated sample | Did rubric, model, sources, or load change? |
| Technical failures rise with concurrency | Batch struggles under higher load | Provider quotas, timeouts, connections |
| Quality on completed cases unchanged, completion rate drops | Immediate issue is primarily execution | End-to-end success and user-facing alerts |
| Groundedness drops with identical data, no load errors | Potential semantic regression | Effective context, prompt, judge |
| Only parallel cases with tool side effects fail | Possible state conflict | Isolation, idempotency, and backend fixtures |

**Never silently exclude technical failures from the report.** Out of 100 cases, if only 70 produce answers and 68 of those PASS, report both 70% technical completion and 68/70 ≈ 97.1% quality pass *on evaluated cases*, rather than claiming "97.1% of 100 cases succeeded".

## 17. Practice: Tuning a 200-Case Batch

**Scenario:** a Spring AI chatbot using RAG for hypothetical service policies and a `getOrderStatus` tool. You have a 200-case dataset covering sourced, missing-source, conflicting-source, and tool-calling groups. The goal is to find sufficient concurrency speed without losing evidence, blowing quotas, or hiding errors.

### 17.1. Preparation

1. Record `datasetVersion`, `promptVersion`, `modelVersion`, `corpus/indexVersion`, `judgeVersion`, and rubric.
2. Create tool fixtures or sandboxes; independent cases must not mutate shared backend state.
3. Set per-model-call timeouts and max retry attempts.
4. Set provider quotas and hypothetical safety headroom; if quotas are unknown, never start with sudden high load.
5. Configure the bounded in-flight runner and a sink that writes each outcome immediately upon completion.

### 17.2. Running Concurrency Levels

Test configurations `1, 2, 4, 8` (and higher only if quotas allow). The table below contains **hypothetical numbers** for analysis practice, not an actual Spring AI benchmark:

| maxInFlight | Cases/s | p95 Case Latency | 429 | Technical Completion | Quality PASS on Evaluated Cases |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0.40 | 2.8 s | 0 | 200/200 | 190/200 |
| 2 | 0.78 | 3.0 s | 0 | 200/200 | 190/200 |
| 4 | 1.42 | 3.7 s | 1 | 199/200 | 189/199 |
| 8 | 1.50 | 8.2 s | 34 | 185/200 | 176/185 |

**Analysis:** from 4 to 8, throughput barely improves while p95, 429s, and incomplete rates jump sharply. To compare content quality across versions, setting 8 introduces too much operational distortion. Levels 2 or 4 may be more reasonable depending on throughput goals and error tolerance.

Quality rate applies strictly **to evaluated cases**; never pad incomplete cases by assuming they would pass.

### 17.3. Capturing Evidence for a 429 Error

Select an `attemptId` that retried and record:

~~~yaml
runId: eval-batch-max8
caseId: REFUND-019
attemptId: eval-batch-max8-REFUND-019-1
generationStatus: FAILED
provider:
  transientErrors:
    - type: RATE_LIMIT
      retryAfterMillis: 1000
  callsAttempted: 3
  terminalReason: RETRY_BUDGET_EXHAUSTED
evaluationStatus: NOT_EVALUATED
latencyMs: 9000
traceRef: "actual-trace-reference-if-available"
~~~

This is an illustrative record. Do not turn `evaluationStatus: NOT_EVALUATED` into a factual correctness FAIL, because there is no answer to score. However, at the end-to-end level, the case failed to serve the request and counts as a technical failure.

### 17.4. Checking Baseline/Candidate Fairness

If prompt A is evaluated at concurrency 2 and prompt B at concurrency 8, differences in 429 errors and latency may stem from **run conditions** rather than the prompt itself. When comparing quality and performance:

- Strive to use identical concurrency/quota limits and datasets.
- Record run timestamps, system load, model/provider, and versions.
- Re-run a subset of cases to check variance.
- Analyze both per-case outcomes and operational metrics, not just aggregate scores.

### 17.5. Extension Exercise

Design two batches with separate limits: generation `N=4` and scoring `N=2`. If both call the same provider, add a shared quota mechanism. Simulate judge timeouts on several cases; verify that generated answers remain saved and scoring verdicts become `NOT_EVALUATED` rather than being discarded.

**Completion criteria:** all 200 cases in the dataset have terminal outcomes, runner in-flight limits are never exceeded, throughput/error/latency/token/cost reports are generated, and at least one FAIL case can be traced back to its corresponding evidence/trace.

## 18. Common Mistakes

**Mistake 1 — Creating a Future for every case because there is a fixed thread pool.** Fixed worker count does not mean the queue is bounded. Use a sliding window or a bounded-capacity queue with backpressure.

**Mistake 2 — Treating concurrency as RPM/TPM.** Concurrency caps simultaneous calls; very fast requests can still exceed RPM. Token quotas require a separate budgeting layer.

**Mistake 3 — Assuming a runner semaphore protects both the judge and provider.** A single case can spawn multiple calls; multiple processes can also share the same quota. Identify the exact boundary for limits.

**Mistake 4 — Sleeping for backoff while holding a provider permit.** This lowers throughput and lengthens queues. Release the permit once a call finishes before sleeping for backoff, if the design permits.

**Mistake 5 — Retrying every error.** 400s, 403s, and non-idempotent side-effect actions require different handling than 429/503.

**Mistake 6 — Treating `Future.get(timeout)` after `CompletionService.take()` as an execution timeout.** The task is already done when `take()` returns the Future; timeouts must apply to active calls and overall attempt deadlines.

**Mistake 7 — Sharing ChatMemory or tool fixtures across independent cases.** This leaks data between cases, breaks reproducibility, and creates privacy risks.

**Mistake 8 — Writing results in completion order without `caseId`.** Two cases finishing out of order will be mismatched.

**Mistake 9 — Letting one failed case silently drop results for the whole batch.** Persist terminal outcomes and mark batch state `PARTIAL/ABORTED` if the runner/sink fails.

**Mistake 10 — Treating `COMPLETED` as quality PASS.** Technical completion only means a response was produced; evaluators and rubrics determine quality.

**Mistake 11 — Reporting only average latency.** p95/p99, 429s, retries, and throughput reveal queue saturation much better than a single mean.

**Mistake 12 — Comparing a candidate under different load than baseline and blaming the model.** Control test conditions or explicitly state inference limits.

**Mistake 13 — Logging verbatim questions, prompts, completions, and tool args as metric labels.** This causes high cardinality and data leaks. Use bounded labels, evidence refs, and proper access control.

## 19. Batch Evaluation Operations Checklist

- [ ] Dataset, rubric, and reference sources are versioned.
- [ ] Run manifest includes prompt/model/pipeline, quotas, and `maxInFlight`.
- [ ] Scheduler never submits unbounded tasks to a queue.
- [ ] Provider/model calls have appropriate concurrency limits and rate/token budgets.
- [ ] Timeouts are set for models, VectorStore, tools, judges, and overall case deadlines.
- [ ] Retries are bounded with backoff+jitter, honor `Retry-After`, and avoid blind retries on risky tools.
- [ ] Each attempt has `caseId`, `attemptId`, and a terminal execution status.
- [ ] `COMPLETED`, `FAILED`, and `INTERRUPTED` are separated from quality PASS/FAIL.
- [ ] Cases are isolated in memory, tool fixtures, and test data.
- [ ] Actual answers, context, and tool events are stored or securely referenced.
- [ ] Sink uses checkpoints; PARTIAL runs are never reported as COMPLETED.
- [ ] Judge failures and missing evidence are recorded as `NOT_EVALUATED`.
- [ ] Metrics track throughput, concurrency, 429s, latency percentiles, retries, and usage/cost.
- [ ] Trace IDs are recorded only when real traces exist with proper context propagation.
- [ ] Version comparisons keep load conditions comparable and report denominators.
- [ ] Evidenced failure cases are promoted to regression cases after verification.

## 20. Summary

**Running batch evaluations with bounded concurrency** scales Spring AI test suites from a handful of cases to thousands while controlling resources and maintaining traceability. At the core is **bounded in-flight scheduling**, paired with provider call limits, RPM/TPM controls, timeouts, budgeted retries, state isolation, and durable result persistence.

A **fast** batch is not necessarily **reliable**: 429s, timeouts, dropped cases, leaked context, or overloaded scorers can all skew quality reports. Conversely, a well-organized batch reveals separate metrics for **technical completion rate**, **relevance/fact-checking/RAG/tool scores on evaluated cases**, **latency**, **tokens**, and **cost**. When every verdict links to `caseId`, `attemptId`, configuration, and corresponding trace/evidence, teams can compare prompt, model, and pipeline versions with confidence.

### References

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Java 21 — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html)
- [Java 21 — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
