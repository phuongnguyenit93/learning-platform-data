# Setting Evaluation Budgets and Concurrency Limits

## 1. Why Does Evaluation Need Budget and Concurrency Control?

An evaluation run can invoke the candidate application thousands of times, generate embeddings, query a `VectorStore`, call tools, and run LLM-as-a-judge. Running an entire dataset across multiple candidates simultaneously can cause costs to spike rapidly, trigger 429 responses from providers, bloat queues, and slow down critical user-facing requests.

Budgets and concurrency limits help teams control two questions:

- **How much can we spend on evaluation?** Limits on dollars, tokens, model calls, judge calls, worker time, and total run duration.
- **How much work can run concurrently?** Limits on active evaluation jobs, case attempts, model calls, and tool calls matching application/provider capacity.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, budgets must account for both candidate execution cost and evaluation cost. A RAG case can generate multiple model calls; a tool-calling case can trigger tool loops; evaluators can invoke judges multiple times. Simply multiplying case count by the average price of one model call underestimates the required budget.

Concurrency is also not just thread count. One evaluation job can fan out into multiple requests; each request calls embeddings, `ChatModel`, `VectorStore`, and tools. Limits must be enforced at the exact layer generating load and coordinated so they do not exceed provider quotas or system capacity.

### Learning Outcomes

After this lesson, learners can:

1. Estimate budgets across datasets, candidates, repetitions, judges, and retries.
2. Distinguish hard budgets, soft budgets, reservations, and actual spend.
3. Set limits by dollars, tokens, model calls, tool calls, and wall-clock time.
4. Design concurrency limits at run, tenant, provider, model, and operation levels.
5. Structure queues, backpressure, fairness, and cancellation.
6. Handle rate limits, timeouts, retries, and partial results.
7. Use distributed coordination when evaluation workers run across multiple instances.
8. Monitor budget utilization, queue wait, throughput, latency, and quality.
9. Design tests verifying that the system does not exceed budgets or provider quotas.

## 2. Distinguishing Jobs, Cases, Attempts, and Operations

To place limits accurately, first distinguish the levels of work:

| Level | Definition | Example |
|---|---|---|
| Evaluation run | One execution of a dataset under a benchmark configuration | Comparing prompts A and B on RAG dataset v4 |
| Candidate | The prompt/model/retriever/tool configuration under evaluation | `candidate-a`, `candidate-b` |
| Evaluation case | One data scenario and expected outcome | order status inquiry |
| Attempt | One try at running a case for a candidate | initial run, retry after timeout |
| Application request | Request sent to the candidate application | `POST /api/answers` |
| Model call | One call to `ChatModel` or `EmbeddingModel` | planning, answer, judge |
| Tool operation | One execution of a tool/API | order lookup |
| Infrastructure task | Worker/queue/storage work | load fixtures, persist results |

A run with 1,000 cases and 3 candidates does not mean only 3,000 model calls. Each attempt can involve multiple model calls, retrieval calls, tool calls, and evaluator calls. Retries drive operation counts even higher.

### Enforce Concurrency at the Right Level

Suppose there are 10 evaluation jobs, each running 20 cases in parallel, and each case makes 2 model calls and 1 judge call. Capping only the runner's thread pool at 10 can still generate hundreds of downstream requests.

Therefore, you need at least:

- Run-level limit: maximum active evaluation runs.
- Case-level limit: maximum active case attempts within a run.
- Provider/model limit: maximum concurrent model requests to a provider/model.
- Tool-level limit: maximum concurrent tool operations to a service.
- Global application limit: total load the candidate application can sustain.

These limits must coordinate. Holding a case permit does not grant unlimited model/tool calls.

## 3. Breaking Down the Evaluation Budget

An evaluation run can incur the following items:

| Group | Activities |
|---|---|
| Candidate generation | Candidate `ChatModel` calls, including tool loops and retries |
| Query embedding | Embedding questions or sub-questions |
| Retrieval | Vector DB queries/reads, metadata fetches, search |
| Reranking | Reranker model or compute |
| Tool execution | External APIs, databases, compute, and services |
| Evaluation | Judges, fact checkers, semantic evaluators, adjudication |
| Data processing | Dataset loading, parsing, transformation |
| Infrastructure | Worker CPU/RAM/GPU, queues, storage, network |
| Observability | Trace/log/metric ingest, retention, and queries |

The budget scope must be declared:

- Candidate budget: only candidate execution costs.
- Evaluator budget: quality measurement costs.
- Run budget: candidate + evaluator + selected overhead.
- Fully allocated budget: run cost + allocated shared infrastructure/observability.

Do not add evaluator cost to candidate A while omitting it from candidate B. If the evaluator runs after each candidate, track it separately and add it to the run total using consistent rules.

### Overall Formula

\[
B_{\mathrm{run}} =
B_{\mathrm{candidate}} +
B_{\mathrm{evaluation}} +
B_{\mathrm{shared}}
\]

Where:

\[
B_{\mathrm{candidate}} =
B_{\mathrm{generation}} +
B_{\mathrm{embedding}} +
B_{\mathrm{retrieval}} +
B_{\mathrm{tools}}
\]

\[
B_{\mathrm{evaluation}} =
B_{\mathrm{judge}} +
B_{\mathrm{factcheck}} +
B_{\mathrm{evaluation\ compute}}
\]

This is a budget model. For actual accounting, use usage events and a versioned price catalog; do not replace the cost ledger with an estimation formula.

## 4. Estimating Operation Counts Before Execution

Assume:

- `N` is the number of evaluation cases.
- `K` is the number of candidates.
- `R` is the number of repetitions per case/candidate.
- `A` is the maximum attempts per logical attempt (including policy retries).
- `M` is the average model calls per attempt.
- `J` is the average judge calls per case/candidate.

Upper-bound estimates:

\[
N_{\mathrm{candidate\ attempts}} = N \times K \times R \times A
\]

\[
N_{\mathrm{model\ calls}} \approx
N \times K \times R \times A \times M
\]

\[
N_{\mathrm{judge\ calls}} \approx N \times K \times R \times J
\]

This is only a planning estimate. Some judges may rerun per attempt; if so, multiply judge calls by `A`. Tool loops and retrieval fan-out also need separate estimates.

### Example

A benchmark has:

- 500 cases.
- 2 candidates.
- 1 repetition.
- Average of 2 model calls per candidate attempt.
- 1 judge call per case/candidate.
- Maximum 2 attempts if retried.

Simple upper bounds:

- Candidate attempts: 500 × 2 × 2 = 2,000.
- Candidate model calls: 2,000 × 2 = 4,000.
- Judge calls: 500 × 2 = 1,000 if the judge runs only on the final result.

If the judge reruns for every attempt, the judge call upper bound becomes 2,000. Document this assumption in the experiment manifest.

## 5. Estimating Costs from a Pilot Run

Do not apply a single average across every case type. Select a representative pilot:

- Simple answers without RAG/tools.
- RAG with few and many chunks.
- Single-round and multi-round tool workflows.
- Long-context cases.
- Cases with retries/failures.
- High-risk cases requiring multiple evaluator checks.

For each cohort, measure:

- Cost per candidate attempt.
- Input/output/cached tokens.
- Model calls per attempt.
- Embedding/retrieval/tool usage.
- Judge calls and judge tokens.
- p50/p90/p95 cost and latency.
- Failure/retry rate.

### Cohort-Based Estimation

\[
B_{\mathrm{pilot}} =
\sum_{c=1}^{n}
N_c \times \widehat{C}_c
\]

Where `N_c` is the expected case count in cohort `c`, and `Ĉ_c` is the estimated per-case cost from the pilot. You can use p90/p95 cost instead of the average for hard budgets to reserve headroom for unusually expensive cases.

### Buffers Do Not Replace Hard Caps

Add a buffer for usage variance, retries, and provider pricing uncertainty. For example, provisioning a 20% buffer does not mean the system is allowed to exceed the approved budget. Hard caps must still be enforced before dispatching additional operations.

## 6. Setting Multiple Budget Types

A run should have independent limits:

| Budget | Limit | Purpose |
|---|---|---|
| Monetary budget | USD or other currency | Stay within approved spend |
| Input token budget | Total input tokens | Control context and prompts |
| Output token budget | Total output tokens | Prevent runaway generation |
| Model call budget | Number of model calls | Bound planner/tool loops/retries |
| Tool call budget | Number of tool operations | Prevent tool loops and API costs |
| Embedding budget | Tokens/items/requests | Control query and document embeddings |
| Case budget | Number of cases/attempts | Bound run scale |
| Time budget | Deadline/wall-clock | Prevent runs from hanging indefinitely |
| Concurrency budget | Number of active operations | Protect capacity |

Do not rely on a monetary budget in place of other limits. A tool call may be cheap yet trigger side effects; a model call may be cheap yet consume provider quota; a task may cost little yet run far too long.

### Hard Limits and Soft Thresholds

- Soft threshold: alert, throttle down, or require confirmation per policy.
- Hard limit: deny new reservations once budget is exhausted.
- Emergency stop: halt the run on cost spikes, runaway loops, or provider incidents.

Soft thresholds do not automatically grant permission to cross hard limits. Each budget type must define concrete actions when thresholds are hit.

## 7. Reserving Before Execution and Settling Actual Cost Afterward

If you only check actual cost after each request, multiple concurrent workers can simultaneously see sufficient remaining budget and dispatch operations that overshoot the balance.

Use a reservation mechanism:

1. Estimate maximum cost/usage for the batch or case.
2. Atomically reserve that budget slice before dispatching.
3. Worker executes the operation within the reservation.
4. Record actual usage/cost when results return.
5. Release the unused portion of the reservation.
6. If actual exceeds reservation, record the variance and check hard caps before the next operation.

### Available Budget Formula

\[
B_{\mathrm{available}} =
B_{\mathrm{limit}} -
B_{\mathrm{actual}} -
B_{\mathrm{reserved}}
\]

Grant new reservations only when available budget satisfies policy.

### Do Not Double-Count Reservations

A reservation is a hold, not an actual cost. When settling:

- Deduct the corresponding reservation.
- Add actual cost to the ledger.
- Release the unused difference.
- If usage is missing, keep `pending`/`estimated` status and reconcile later.

Never include reservations in invoice totals.

## 8. Budgets at Run, Tenant, and System-Wide Scopes

Budgets often have nested scopes:

| Scope | Example limit |
|---|---|
| Organization/global | Total daily/monthly evaluation spend |
| Tenant/project | Budget for one customer or team |
| Evaluation run | Max cost/tokens/cases/time |
| Candidate | Max model calls or cost for one candidate |
| Case | Max cost/calls/tool rounds for one case |
| Operation | Max tokens per model call or max units per tool |

An operation can run only if every applicable scope has remaining budget. For example, if a run still has 10 USD left while the tenant has exhausted its monthly quota, the operation must not dispatch.

### Budget Deduction Rules

For a single operation, check and reserve in a deterministic order inside one atomic transaction/coordinator:

1. Global.
2. Tenant/project.
3. Run.
4. Candidate.
5. Case.
6. Operation-specific.

The exact order may vary, but checking and reserving across scopes must be atomic or have explicit rollback. Never reserve global budget successfully and then leave it un-released when tenant reservation fails.

## 9. Capping Model Calls and Tool Rounds

Models can request sequential tools or repeat the same tool. Cap:

- Max model calls per case attempt.
- Max tool rounds per request.
- Max calls per tool name.
- Max total tool calls per case.
- Max total tokens per case.
- Max elapsed time per case.

Example policy:

~~~yaml
evaluationLimits:
  case:
    maxModelCalls: 5
    maxToolCalls: 4
    maxToolRounds: 3
    maxInputTokens: 16000
    maxOutputTokens: 2000
    maxDurationSeconds: 45
  run:
    maxCases: 1000
    maxAttemptsPerCase: 2
    maxJudgeCallsPerCase: 2
    maxDurationMinutes: 90
~~~

This is an illustrative application configuration, not standard Spring AI properties. Values should reflect task risk, provider limits, and real budgets.

### When a Limit Is Reached

- Stop issuing new model/tool operations.
- Persist `budget_exceeded` or `limit_reached` status.
- Retain partial results if useful data was already produced.
- Do not automatically retry to bypass a hard limit.
- Record the last operation and stop reason.

If a limit is hit inside a tool loop, do not send a follow-up model call just to ask the model whether it wants to stop. The runner must enforce the policy directly at the application boundary.

## 10. Concurrency Is Multiple Coordinated Limits

Concurrency is the number of operations active at the same moment. Do not conflate:

- Number of worker threads.
- Number of running evaluation cases.
- Number of in-flight HTTP requests.
- Number of in-flight model calls.
- Number of concurrent requests accepted by the provider.

One thread can launch multiple asynchronous requests. One case can run parallel retrieval and tool calls. Therefore, thread pool size alone is insufficient to protect downstream services.

### Limit Layers

| Layer | Example |
|---|---|
| Global run scheduler | Max 3 active evaluation runs |
| Worker pool | Max 12 case workers |
| Candidate application | Max 8 concurrent requests |
| Provider account | Max 6 in-flight model calls |
| Model deployment | Max 4 calls to model X |
| Embedding provider | Max 2 embedding batches |
| Tool service | Max 3 inventory lookups |
| Database | Connection pool and query concurrency |

Limits should reflect real capacity and contractual quotas. If a provider does not publish a concurrency quota, start conservatively, watch 429s/latency, and step up through load testing.

## 11. Distinguishing Concurrency Limits from Rate Limits

Two mechanisms solve two different kinds of overload:

- **Concurrency limit** caps the number of requests executing simultaneously.
- **Rate limit** caps the number of requests/tokens sent within a time window.

A provider might allow 10 concurrent requests yet only 60 requests per minute and 100,000 tokens per minute. Setting concurrency to 10 alone can still breach RPM/TPM if responses return quickly.

### Common Quotas

| Quota | Unit |
|---|---|
| RPM | Requests per minute |
| RPS | Requests per second |
| TPM | Tokens per minute |
| Input TPM | Input tokens per minute |
| Output TPM | Output tokens per minute |
| Concurrent requests | In-flight requests |
| Daily/monthly quota | Periodic requests, tokens, or spend |

If a provider deducts token quota using estimated maximum output tokens at request time, the rate limiter must reserve according to the configured maximum or a safe policy. After receiving the response, reconcile the reservation against actual usage.

## 12. Token-Aware Rate Limiting

A rate limiter that only counts requests may fail to protect TPM. A request with a 15,000-token prompt differs vastly from a 200-token request.

One approach:

1. Estimate input tokens before sending.
2. Reserve input tokens plus an output token allowance per quota policy.
3. Check both RPM and TPM.
4. Dispatch only when both quotas suffice.
5. After the response, settle with actual usage.
6. Release the unused output allowance.

If no exact tokenizer is available for the provider/model, use a conservative estimate and document it. Never treat character count as exact token count.

### Token Bucket

Token buckets accumulate capacity up to a burst limit:

- The bucket has a maximum capacity.
- Tokens refill over time.
- Each request consumes a corresponding number of tokens.
- If insufficient tokens remain, the request waits or is rejected.

You can maintain one bucket for RPM and one bucket for TPM. Both buckets must be checked before dispatching.

### Leaky Bucket and Fixed Window

A leaky bucket dispatches requests at a steadier pace, ideal for smoothing bursts. Fixed windows are easy to implement but can create boundary bursts across adjacent windows. Sliding windows or token buckets usually enforce strict provider quotas more reliably.

## 13. Queues, Backpressure, and Admission Control

Do not dispatch all cases at once. Use a bounded queue and accept more work only when capacity permits.

~~~mermaid
flowchart TD
    A["Evaluation run request"] --> B["Budget admission"]
    B -->|Budget denied| X["Reject / wait for approval"]
    B -->|Accepted| Q["Bounded job queue"]
    Q --> W["Worker pool"]
    W --> C["Case concurrency gate"]
    C --> P["Provider/model rate and concurrency gates"]
    P --> R["Run candidate + evaluator"]
    R --> S["Persist usage, cost and result"]
    S --> T["Release permits and settle budget"]
    T --> Q
    R -->|429 / overload| D["Backoff / reschedule"]
    D --> Q
~~~

### Bounded Queues

A queue should have:

- Max pending jobs/cases.
- Max queue wait time.
- Admission policy when full.
- Priority or fairness across tenants/runs.
- Cancellation and expiry.
- Dead-letter/review path for unretryable failed jobs.

Unbounded queues turn brief overloads into prolonged backlogs, consuming storage and leaving users waiting indefinitely.

### Backpressure

When downstream slows down or a provider returns 429:

- Lower dispatch rates.
- Pause accepting new batches.
- Hold pending jobs in the bounded queue.
- Return `queued`/`paused` status to callers.
- Avoid spawning extra parallel retries for the same operation.

Backpressure should propagate from the provider gate back to the scheduler so the entire system slows down, rather than individual workers independently retrying and amplifying load.

## 14. Choosing Concurrency from Capacity and Latency

A simple estimate uses Little's Law:

\[
L = \lambda W
\]

Where:

- `L` is the average number of in-flight requests.
- `λ` is throughput (requests/second).
- `W` is average processing time (seconds).

For example, targeting 2 requests/second with an average processing time of 3 seconds:

\[
L = 2 \times 3 = 6
\]

On average, roughly 6 in-flight requests are needed to sustain that throughput, excluding bursts, tail latency, retries, and provider limits.

This is an average relationship, not a maximum safe concurrency. Load test and monitor queueing, p95/p99, error rates, memory, and provider throttling.

### Ramping Concurrency Gradually

1. Start at low concurrency.
2. Run a representative workload.
3. Increase in small steps.
4. Monitor throughput, p95/p99, 429/5xx, queue wait, and resource saturation.
5. Stop increasing once throughput stops improving or latency/errors rise sharply.
6. Choose an operating point that leaves headroom for production traffic.

Do not pick a concurrency setting solely because it achieved peak benchmark throughput. Operating near saturation leaves little resilience against bursts or provider incidents.

## 15. Fair Concurrency Allocation Across Runs and Tenants

One large evaluation run can monopolize the worker pool and provider quota, starving smaller runs or other tenants.

Common policies:

- FIFO: simple, though long jobs can block short jobs.
- Weighted fair queue: splits capacity according to tenant/team weights.
- Per-tenant cap: prevents one tenant from consuming all concurrency.
- Priority queue: prioritizes production regressions or release gates.
- Deficit round robin: allocates execution turns fairly by cost/work units.

### Preventing Starvation

If low-priority jobs are continually pushed back, they may never run. Use aging—increasing priority as wait time grows—or reserve a slice of capacity for background jobs.

Priority must never bypass hard budgets, authorization, or provider quotas. A release-critical run can receive queue priority, yet it still must reserve budget and acquire valid permits.

## 16. Separate Limits for Models, Embeddings, Tools, and Judges

Different downstreams have different capacities:

| Operation | Why a dedicated gate is needed |
|---|---|
| `ChatModel` | RPM/TPM, concurrent requests, context/output limits |
| `EmbeddingModel` | Batch size, input TPM, request quotas |
| `VectorStore` | Query concurrency, connection pools, read/write capacity |
| Reranker | Pair counts, token limits, model-specific quotas |
| Tool/API | Service-specific rate limits, side effects, timeouts |
| Judge model | Separate quota, separate cost budget, potentially a different model |
| Dataset store | Read throughput and connection pool |
| Result store | Write throughput, transaction contention |

If the candidate and judge share the same provider account, they compete for quota. You can dedicate separate quota to the judge or prioritize candidate execution depending on benchmark goals. Document the policy, as it affects measured latency and throughput.

### Avoid Deadlocks Across Semaphores

If one request holds a permit for provider A while waiting for provider B, while another request holds B and waits for A, the system can deadlock. Avoid holding multiple permits over long spans; acquire in a fixed global order or hold permits strictly around the immediate operation.
## 17. Handling 429s, Retries, and Retry-After

HTTP 429 typically signals an exceeded rate limit or quota. Some providers return `Retry-After` or reset headers. The scheduler should use those signals to delay dispatch rather than letting every worker retry simultaneously.

Workflow:

1. Classify the error: 429/rate limit, 5xx/transient, timeout, validation, or authorization.
2. If `Retry-After` is present, respect the provider's requested wait window.
3. Otherwise, apply exponential backoff with jitter.
4. Enforce maximum attempts and an overall deadline.
5. Hold the budget reservation during retries per policy; do not create duplicate reservations for the same operation.
6. Record each attempt and provider request ID separately.
7. Once retry budget is exhausted, mark the case `failed`/`retry_exhausted`.

### Exponential Backoff and Jitter

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + J_n
\]

Where `d_0` is initial delay, `d_max` is the cap, and `J_n` is random jitter within policy bounds. Jitter prevents workers from retrying in synchronized waves.

Do not retry:

- Unchanged validation/schema errors.
- 401/403 or authorization failures.
- Hard budget exceeded.
- Tool write operations lacking idempotency protection.
- Explicit permanent errors reported by the provider.

### Retries Can Exceed Budgets

A timed-out request may already have been billed by the provider. Before retrying, account for the possibility that the prior attempt incurred usage. When usage is unclear, mark it `pending`/`unknown` and apply conservative retry rules. Never assume timeouts cost zero.

## 18. Safe Run Cancellation and Stopping

An evaluation run may be cancelled by a user, budget guard, provider incident, or deadline. Cancellation must propagate through the scheduler, queue, workers, and active operations.

When cancelling:

1. Mark the run `cancel_requested`.
2. Stop dispatching new cases.
3. Cancel pending jobs.
4. Signal active workers to stop at a safe boundary.
5. Cancel in-flight HTTP/model/tool requests if the client supports it.
6. Do not start new model follow-ups or tool calls.
7. Persist partial results and known usage.
8. Settle/release reservations based on actual usage.
9. Close the run as `cancelled` or `partially_completed`.

### Do Not Assume Cancellation Stops Provider Billing

Client-side cancellation may only close the socket; the provider may continue processing. Record the cancellation timestamp and provider request ID, then reconcile usage/billing if needed.

### Safe Boundaries

Read-only operations can stop as soon as cancellation is received. Operations with side effects must verify execution state and idempotency before retrying or reporting failure. Never issue duplicate write commands simply because a worker missed the response.

## 19. Job State Machine and Idempotency

Jobs can experience worker restarts, lease timeouts, or duplicate message deliveries. A state machine helps ensure a case never has its result or cost recorded twice.

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Reserved
    Reserved --> Running
    Running --> Succeeded
    Running --> Failed
    Running --> RetryWaiting
    RetryWaiting --> Reserved
    Queued --> Cancelled
    Reserved --> Cancelled
    Running --> CancelRequested
    CancelRequested --> Cancelled
    Succeeded --> Settled
    Failed --> Settled
    Cancelled --> Settled
~~~

Transitions require guards:

- `Queued` → `Reserved` only when budget and concurrency permits are granted.
- `Reserved` → `Running` only when a worker acquires a valid lease.
- `Running` → `RetryWaiting` only for transient errors with remaining retry budget.
- `Running` → `CancelRequested` when the run is stopped.
- Terminal state → `Settled` after usage/cost are recorded or marked pending.

### Idempotency Keys

Generate a deterministic key for each logical case attempt—for example, combining run ID, candidate ID, case ID, and attempt number. Each external provider call gets its own call ID. Persist results under a unique key so redelivery cannot create duplicate evaluation results.

If a provider call was sent before a worker crashed prior to writing the response, the operation status should be `unknown`/`pending reconciliation`. Never blindly re-send if a tool has side effects or the provider may already have billed.

## 20. Multiple Worker Instances Require Distributed Coordination

An in-JVM `Semaphore` limits concurrency for only one process. With four worker instances each permitting 5 model calls, total calls can reach 20.

To enforce cluster-wide quotas, you need a shared coordinator:

- Database row/transaction with atomic counters.
- Redis semaphore/token bucket with atomic scripts.
- Distributed rate limiter.
- Centrally managed queue consumer concurrency.
- Provider gateway enforcing centralized quotas.

### Distributed Permits Need Leases

A worker can crash while holding a permit. If permits never expire, capacity locks up permanently.

A lease should include:

- Permit ID and owner worker ID.
- `acquiredAt` and `expiresAt`.
- TTL/heartbeat policy.
- Idempotent release.
- Recovery when a worker dies.
- Fencing token or generation so a stale worker cannot keep operating after the lease is reassigned.

Do not rely solely on timeouts to reclaim permits if operations have side effects. Fencing/idempotency is required to prevent two workers from executing the same logical job concurrently.

### Distinguish Local and Global Caps

You can keep a local semaphore to reduce contention alongside a global distributed permit to protect the provider account. A local cap never replaces a global cap.

## 21. Java Example: Capping Operations with a Semaphore

The example below illustrates a local concurrency gate around an operation. In multi-instance production deployments, a distributed limiter is needed if the quota spans the entire provider account.

~~~java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class ProviderGate {

    private final Semaphore permits;

    public ProviderGate(int maxConcurrentCalls) {
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public <T> T execute(
            Duration waitTimeout,
            CheckedSupplier<T> operation) throws Exception {

        boolean acquired = permits.tryAcquire(
                waitTimeout.toMillis(), TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new IllegalStateException("provider concurrency limit reached");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CheckedSupplier<T> {
        T get() throws Exception;
    }
}
~~~

The gate holds the permit only while the operation is actively running. Do not hold a permit while a worker sleeps during backoff or waits on a user. For async clients, the permit must be released when the future completes, fails, or is cancelled—not immediately when the method returns an incomplete future.

## 22. Example Scheduler and Worker Pool Configuration

A runner can use a bounded executor to limit case workers per instance:

~~~java
import java.util.concurrent.Executor;
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EvaluationWorkerConfiguration {

    @Bean
    Executor evaluationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("evaluation-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
~~~

This example illustrates a local worker pool, not a complete provider quota configuration. A finite queue capacity and rejection policy inform the scheduler when the system is full. Callers must handle rejections as `queued`/`rejected` according to admission policy; never silently drop jobs or use an unbounded queue.

Spring Boot/Spring Framework versions may affect the API and lifecycle. In real applications, consider configuring executors via properties and graceful shutdown. Do not spin up a new thread pool per evaluation run.
## 23. Atomic Multi-Scope Reservations

A request may require simultaneous reservations across global, tenant, run, and provider scopes. If each worker reads the balance and updates it separately, race conditions can push total reservations above the limit.

Incorrect example:

1. Worker A reads available budget = 1 USD.
2. Worker B also reads available budget = 1 USD.
3. A reserves 0.80 USD.
4. B reserves 0.80 USD based on the stale balance.
5. Total reserved becomes 1.60 USD even though the limit is 1 USD.

### How to Implement Safely

- Use transactions with row locks or atomic conditional updates.
- Or use a distributed atomic script/transaction in the coordinator.
- Reserve all scopes in one logical operation.
- If any scope fails, roll back/release the scopes already reserved.
- Record a unique reservation ID for idempotent release/settlement.

Pseudocode:

~~~text
reserve(request):
  begin atomic transaction
  lock global budget
  lock tenant budget
  lock run budget
  lock provider quota

  if any scope lacks available capacity:
    rollback
    return DENIED

  create reservation with unique reservationId
  increment reserved amount in all scopes
  commit
  return reservationId

settle(reservationId, actualUsage):
  begin atomic transaction
  load reservation and verify not already settled
  decrement reserved amounts
  increment actual usage/cost
  release unused capacity
  mark reservation settled
  commit
~~~

This is pseudocode, not a concrete database implementation. Choose isolation/locking suited to your database and throughput. Handle transaction retries, deadlocks, and coordinator outages.

## 24. Budget Policy and Evaluation Run Manifest

Budget policies should be versioned so you can explain why a run was rejected, halted, or run at a specific concurrency.

~~~yaml
evaluationBudget:
  policyVersion: evaluation-budget-v3
  currency: USD
  run:
    maxEstimatedCost: 25.00
    maxActualCost: 25.00
    maxCases: 1000
    maxAttemptsPerCase: 2
    maxWallClockMinutes: 90
  usage:
    maxModelCalls: 5000
    maxJudgeCalls: 2000
    maxToolCalls: 1500
    maxInputTokens: 12000000
    maxOutputTokens: 2000000
  concurrency:
    maxRuns: 3
    maxCaseWorkersPerRun: 8
    maxProviderCalls: 6
    maxEmbeddingCalls: 2
    maxToolCallsInFlight: 3
  thresholds:
    warnAtPercent: 75
    pauseAtPercent: 90
    stopAtPercent: 100
~~~

This is an illustrative internal configuration, not standard Spring AI properties. `maxEstimatedCost` is an admission estimate; `maxActualCost` is a hard spend ceiling. When reservations run dry, the scheduler must pause/stop before issuing new operations.

### Snapshot the Policy in the Run Manifest

When a run is created, snapshot:

- Budget policy version.
- Price catalog version.
- Dataset/rubric/evaluator versions.
- Candidate configuration versions.
- Concurrency/rate limit settings.
- Retry, timeout, and cancellation policies.
- Estimated budget and reservation ID.

Do not store only current values in a config server; historical runs need to know which policies applied at execution time.

## 25. Monitoring Budget Utilization and Concurrency

An operational dashboard should display dollars, usage, queues, and capacity:

| Group | Metrics |
|---|---|
| Budget | Limit, reserved, actual, available |
| Usage | Model calls, input/output tokens, tool calls, embedding units |
| Concurrency | In-flight case attempts, model calls, tool calls |
| Queue | Pending jobs, oldest job age, queue wait p50/p95 |
| Throughput | Cases/minute, model calls/second, tokens/second |
| Reliability | 429s, 5xx, timeouts, retries, cancellations |
| Cost | Estimated, actual/settled, cost per case, cost per success |
| Quality | Cases completed, hard-gate failures, score distributions |

### Suggested Metric Names

These are application-designed metric names:

- `ai_evaluation_budget_limit_usd`
- `ai_evaluation_budget_reserved_usd`
- `ai_evaluation_budget_actual_usd`
- `ai_evaluation_budget_available_usd`
- `ai_evaluation_jobs_queued`
- `ai_evaluation_jobs_running`
- `ai_evaluation_case_attempts_in_flight`
- `ai_provider_requests_in_flight`
- `ai_provider_rate_limit_events_total`
- `ai_evaluation_queue_wait_seconds`
- `ai_evaluation_cases_completed_total`
- `ai_evaluation_budget_stop_total`

Gauges suit current in-flight/available values; counters suit event counts; histograms suit queue wait/duration. Never put `requestId`, `caseId`, `runId`, or `userId` into high-cardinality labels.

### Alerts

- Budget utilization exceeds soft threshold.
- Available budget is low while many jobs remain queued.
- Provider 429s rise continuously.
- Queue wait p95 crosses threshold.
- High in-flight count without throughput gains.
- Expired reservations never released.
- Run makes no progress for an extended period.
- Actual cost grows faster than estimated.

## 26. Fairness and Protecting Production Traffic

Evaluation workloads are usually background traffic. Never let them starve quotas or thread pools needed by production requests.

Measures:

- Use dedicated executors/queues for evaluation.
- Dedicate separate provider quotas or cap the evaluation share.
- Enforce per-tenant/per-run caps.
- Cap total outbound calls from evaluation workers.
- Prioritize production traffic at shared gateways when sharing a provider account.
- Pause evaluations when production latency/errors cross thresholds.
- Schedule large batch evaluations off-peak when appropriate.

### Infrastructure-Level Isolation

If the candidate application shares databases, vector stores, or tool services with production, runner-level concurrency caps are not enough. Consider:

- Dedicated test tenants/indexes.
- Read-only fixtures or mock tools.
- Separate connection pools.
- Dedicated worker deployments.
- Separate quotas and namespaces.
- Synthetic data instead of real data when production data is unnecessary.

Never let test tools with side effects place orders, send emails, or mutate customer state. Use controlled mocks/sandboxes for evaluation.

## 27. Runbook When Budgets or Concurrency Hit Limits

### When Budget Reaches the Soft Threshold

1. Display remaining budget and forecast.
2. Check cost/case by cohort.
3. Slow dispatch rates if the forecast projects breaching the hard cap.
4. Prioritize cases needed to satisfy release gates.
5. Log the alert and owner.

### When Budget Reaches the Hard Limit

1. Stop issuing new reservations.
2. Stop dispatching new model/tool calls.
3. Let in-flight operations finish or cancel per policy.
4. Persist partial results and usage.
5. Release unused reservations.
6. Mark the run `budget_exceeded`.
7. Resume only after new budget approval or scope adjustment.

### When the Provider Repeatedly Returns 429

1. Inspect `Retry-After`/reset headers.
2. Lower concurrency/rates at the provider gate.
3. Pause new batches.
4. Apply jittered backoff for retryable operations.
5. Check RPM/TPM and usage reservations.
6. Verify production traffic is unaffected.
7. Ramp back up slowly once quota recovers.

### When Queue Grows Without Throughput Gains

- Check provider throttling/latency.
- Check worker saturation and database connection pools.
- Check for leaked semaphore permits.
- Check for stuck jobs/expired leases.
- Check for retry storms or dependency outages.
- Lower admission rate and drain backlog by priority/fairness.

## 28. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Capping only the thread pool | Async fan-out still floods downstream | Gate every provider/tool operation |
| Capping only concurrency | RPM/TPM can still be breached | Pair with rate limiters |
| Checking actual cost only after the run | Multiple workers can overshoot budget together | Atomic reservations |
| Counting reservations as actuals | Double-counts cost | Separate reserved from settled |
| Keeping semaphores local per JVM | Cluster-wide concurrency exceeds quota | Distributed coordinator |
| Retrying every error | Inflates costs and triggers retry storms | Classify errors, max attempts, backoff/jitter |
| Treating timeouts as free | Underestimates provider spend | Pending usage and reconciliation |
| Unbounded queues | Prolonged backlogs, rising memory/storage | Bounded queues and admission control |
| One run monopolizing all workers | Other tenants starve | Fair scheduling/per-tenant caps |
| Cancelling client and assuming provider stopped | Provider may still bill | Reconcile request IDs and usage |
| Releasing permit when async method returns future | Permit fails to reflect in-flight operations | Release on future completion/cancellation |
| Counting cases instead of operations | Hides model/tool fan-out | Track both case and operation levels |

## 29. Practice Exercise: Running an Evaluation Under Budget and Quota

Preparation:

- A 200-case dataset covering simple, RAG, tool, and long-context scenarios.
- Two candidates sharing the same evaluation rubric.
- Candidates with `ChatModel`, `EmbeddingModel`, `VectorStore`, and a read-only tool fixture.
- A cost ledger recording every model/tool/embedding operation.
- A provider test double capable of returning 429s, timeouts, and delays.
- An evaluation runner with a bounded queue and configurable concurrency.

Steps:

1. Pilot 20 cases and measure cost/usage per cohort.
2. Estimate upper bounds for model calls, judge calls, tokens, and tool calls.
3. Configure run monetary budget, token budget, call budget, and deadline.
4. Configure run-level and case-level concurrency.
5. Configure provider/model RPM, TPM, and in-flight limits.
6. Run the benchmark at low concurrency, then step up gradually.
7. Record throughput, queue wait, p95 latency, and 429 rate.
8. Inject 429s with `Retry-After` and verify scheduler backoff.
9. Inject timeouts and verify pending usage reconciliation.
10. Trigger the soft budget threshold and verify alerts/slowdowns.
11. Hit the hard budget cap and verify no new operations dispatch.
12. Cancel a run and verify pending jobs are cancelled while partial results persist.
13. Run two worker instances and verify global concurrency never exceeds the cap.
14. Re-import the same job/event a second time and verify idempotency.
15. Verify reservations settle/release properly without double counting.

### Results to Record

| Metric | Before limits | After limits |
|---|---:|---:|
| Max in-flight provider calls | Actual measured | Never exceeds cap |
| Requests/minute | Actual measured | Never exceeds quota |
| Tokens/minute | Actual measured | Never exceeds quota |
| Budget overshoot | Actual measured | 0 new operations after hard stop |
| Queue wait p95 | Actual measured | Within chosen threshold |
| 429/retry rate | Actual measured | Backoff works, no retry storms |
| Result duplicates | Actual measured | 0 duplicate logical results |

Do not enter hypothetical numbers into practice results. Record the test configuration, measurements, and limitations of the test double.

### Self-Check Questions

**Question 1:** There are 8 worker threads. Can we conclude at most 8 model calls are in-flight?

No. Each worker can fan out asynchronously into multiple model calls. A provider operation gate is required.

**Question 2:** Concurrency is 4, yet the provider still returns 429s. Why?

RPM/TPM may exceed quota, fixed-window bursts may occur, or other traffic may share the account quota. Rate limiters and shared quota coordination are needed.

**Question 3:** Two workers simultaneously read available budget and reserve. How do we prevent overspending?

Use atomic transactions/conditional updates or a distributed coordinator; reservations must carry IDs and settle idempotently.

**Question 4:** The client times out before receiving usage metadata. Should we release the entire cost reservation as if actual cost were 0?

No. Record usage as `pending`/`unknown` and reconcile the provider request ID before concluding.

**Question 5:** Does a local semaphore protect the provider account when running 5 replicas?

No. It limits only each individual JVM; a global distributed limiter/gateway is needed.

## 30. Pre-Run Checklist for Large Evaluations

- [ ] Dataset, candidate, rubric, and evaluator versions are locked.
- [ ] Budget scope is defined: candidate, evaluator, run, or fully allocated.
- [ ] Cases, candidates, repetitions, attempts, and model/tool/judge calls are estimated.
- [ ] Cohorts were piloted and a p90/p95 cost forecast exists.
- [ ] Monetary, token, model-call, tool-call, case, and time hard limits are configured.
- [ ] Soft thresholds, hard stops, and emergency stops are configured.
- [ ] Reservations are granted atomically across all relevant scopes.
- [ ] Reserved, actual, and released amounts are stored separately.
- [ ] Run/case/provider/model/tool concurrency gates are in place.
- [ ] RPM/TPM/token-aware rate limiters are active.
- [ ] Bounded queues, admission control, and backpressure are implemented.
- [ ] Fairness/per-tenant caps and production traffic protections are active.
- [ ] Retries classify errors, honor `Retry-After`, and apply jitter/max attempts.
- [ ] Cancellation halts new dispatches and persists partial results.
- [ ] Job state machine and idempotency prevent duplicate execution/results.
- [ ] Global concurrency is coordinated across multiple worker instances.
- [ ] Async permits release only when operations complete or are cancelled.
- [ ] Dashboards show budget, reservations, queues, in-flight calls, throughput, and 429s.
- [ ] Runbooks exist for budget caps, provider throttling, and stuck jobs.
- [ ] Tests cover overspend races, quotas, retry storms, cancellation, and worker crashes.
- [ ] Pending cost/usage is reconciled after timeouts or disconnects.

### Official Documentation for Implementation

- Spring Framework Task Execution and Scheduling: https://docs.spring.io/spring-framework/reference/integration/scheduling.html
- Spring Boot Task Execution and Scheduling: https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html
- Resilience4j RateLimiter: https://resilience4j.readme.io/docs/ratelimiter
- Resilience4j Bulkhead: https://resilience4j.readme.io/docs/bulkhead
- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/

**Conclusion:** running evaluations safely requires forecasting usage upfront, atomically reserving budgets, enforcing concurrency and rate limits per operation, and settling against actual usage. Bounded queues, backpressure, fairness, controlled retries, and distributed permits protect both provider quotas and production capacity. Monitor budgets, queues, in-flight calls, quality, and latency together so runs finish within approved limits while still producing trustworthy evaluation results.
