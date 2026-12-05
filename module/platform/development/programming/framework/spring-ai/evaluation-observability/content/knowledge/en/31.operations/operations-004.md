# Isolating Evaluation Resources from Primary Serving Resources

## 1. Why Must Evaluation Resources Be Isolated?

A Spring AI application often both serves end users and evaluates answer quality. The primary serving flow typically consists of query embedding, VectorStore retrieval, calling `ChatModel`, and returning a response. The evaluation flow may additionally invoke `RelevancyEvaluator`, `FactCheckingEvaluator`, or a judge `ChatModel` to check answers against retrieved context.

If both flows share the same thread pool, connection pool, model deployment, quota, or CPU budget, a large evaluation run can starve real user requests. Users experience higher latency or timeouts even though the primary serving model is healthy. In another scenario, evaluators send long contexts that consume tokens and quota on the judge model; generation requests get rate-limited because both share the same provider account.

The lesson **“Isolating Evaluation Resources from Primary Serving Resources”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and RAG/tool-calling testing; while measuring metrics, traces, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.

This lesson aims to design resource boundaries for evaluators/judges, control concurrency and quotas, prevent evaluation workloads from degrading the primary service, and preserve trace correlation and quality analysis.

## 2. Two Workloads with Different Characteristics

| Characteristic | Primary Serving | Evaluation |
| --- | --- | --- |
| Result consumer | End users or API callers | Quality dashboards, release gates, operations team |
| Goal | Answer accurately and quickly within SLO | Measure quality and detect regressions |
| Latency | Usually tight deadlines | Can run in background or batches |
| Load | Follows live traffic, often bursty | Follows schedules, sample rates, or batch datasets |
| Priority | Higher in production | Can be deferred or shed under overload |
| Model | Generation `ChatModel` | Judge `ChatModel` |
| Quota | User-serving budget | Separate judge budget |
| Retry | Follows user request semantics | Bounded to avoid duplicate scoring and extra cost |
| Error impact | Can directly impact users | Typically recorded as `UNKNOWN`/`ERROR`, never coerced to `PASS` |

Not all evaluations can run in the background. In CI, an evaluator may act as a release gate and must complete before accepting changes. In production, most monitoring evaluations can run asynchronously after returning the answer. Choose the model suited to the purpose.

## 3. Overall Architecture: Serving Lane and Evaluation Lane

A typical design separates the two resource lanes:

```mermaid
flowchart TD
    U["User request"] --> S["Serving API"]
    S --> R["RAG / retrieval"]
    R --> G["Generation ChatModel"]
    G --> A["Return answer"]
    G --> E["Evaluation event"]
    E --> Q["Evaluation queue"]
    Q --> W["Evaluation workers"]
    W --> J["Dedicated judge ChatModel"]
    J --> V["Evaluation result store"]
    S --> OS["Serving telemetry"]
    W --> OE["Evaluation telemetry"]
    OS --> M["Observability backend"]
    OE --> M
```

The serving lane retains priority access to the resources needed to meet its SLO. The evaluation lane receives only the minimal record required for scoring, runs on separate workers/concurrency, calls a judge model with its own quota, and persists verdicts independently.

Both lanes can still correlate via trace ID or evaluation job ID without sharing worker pools or model deployments.

## 4. Three Levels of Isolation

Not every system needs two separate clusters. Choose the isolation level based on risk and load:

| Level | Approach | What Is Isolated | Limitations |
| --- | --- | --- | --- |
| **Logical isolation** | Separate beans, model profiles, budgets/tags | Configuration and observability | Still shares CPU, heap, GC, network |
| **Process isolation** | Separate evaluation service/JVM, executors, and containers | Threads, heap, CPU/memory limits, lifecycle | May still share nodes, network, or provider quota |
| **Infrastructure isolation** | Separate node pools, clusters, accounts/projects, or deployments | Stronger isolation of compute, quota, network, and blast radius | Higher cost and operational complexity |

### Logical Isolation

Suitable when traffic is low and evaluators are lightweight. At minimum, separate the generation model bean from the judge model bean, configure a dedicated executor/queue, cap concurrency, and track costs by role.

### Process Isolation

Suitable when evaluators run in batches or can generate large bursts. Splitting evaluation workers into a separate deployment allows bounding heap, CPU, restarts, and autoscaling without directly affecting the serving API.

### Infrastructure Isolation

Suitable when SLOs are strict, shared provider quotas are prone to contention, evaluation data is sensitive, or evaluation workloads are heavy. You can use separate provider projects/deployments, node pools, databases/schemas, or network policies.

**Separating beans does not mean separating CPUs.** If both models run inside the same JVM or call the same provider deployment, resources can still contend at lower layers.

## 5. Separating Generation `ChatModel` and Judge `ChatModel`

Spring AI allows an application to define multiple `ChatModel` beans. Evaluators accept a `ChatClient.Builder`, so they can be wired with a dedicated judge model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.ai.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.FactCheckingEvaluator;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JudgeEvaluatorConfiguration {

    @Bean("relevancyEvaluator")
    Evaluator relevancyEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        return new RelevancyEvaluator(ChatClient.builder(judgeModel));
    }

    @Bean("factCheckingEvaluator")
    Evaluator factCheckingEvaluator(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        return new FactCheckingEvaluator(ChatClient.builder(judgeModel));
    }
}
```

This snippet only configures evaluators from a judge model bean. How `ChatModel` beans are instantiated depends on your provider starter and Spring AI version. Configure separate model profiles to ensure the judge does not accidentally point to the generation deployment.

When injecting models into services, use explicit qualifiers:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AnswerService {

    private final ChatModel generationModel;

    public AnswerService(
            @Qualifier("generationChatModel") ChatModel generationModel) {
        this.generationModel = generationModel;
    }
}

@Service
public class QualityEvaluationService {

    private final ChatModel judgeModel;

    public QualityEvaluationService(
            @Qualifier("judgeChatModel") ChatModel judgeModel) {
        this.judgeModel = judgeModel;
    }
}
```

Bean names are application conventions. If auto-configuration creates a default bean, check configuration conditions and avoid having multiple beans of the same type without clear qualifiers or `@Primary`.

## 6. Separating Model Deployments, Endpoints, and Quotas When Needed

Two separate beans hitting the same deployment can still contend on quotas, concurrency, or rate limits. Where your provider supports it, consider:

- separate models/deployments for generation and judge;
- separate provider projects or accounts;
- separate API keys/credentials by role;
- separate rate limits or quotas;
- separate endpoints/regions if latency or data residency requires it;
- separate billing tags/cost centers.

Not every provider isolates quotas by key or project in the same way. Verify actual quotas: requests per minute, tokens per minute, concurrent requests, daily spend, and model-specific limits.

If provider-side quota cannot be separated, the application still needs a semaphore/rate limiter for the judge to reserve remaining quota for serving. A shared quota must be explicitly partitioned—for example, reserved capacity for generation and capped capacity for evaluation.

## 7. Separating Executors and Queues Within the Same JVM

A crucial step is preventing evaluators from sharing an executor with primary serving tasks. Spring can declare a dedicated `ThreadPoolTaskExecutor`:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class EvaluationExecutorConfiguration {

    @Bean("evaluationExecutor")
    public ThreadPoolTaskExecutor evaluationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("evaluation-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

The queue has bounded capacity. When the queue is full and workers have reached max pool size, the executor rejects tasks. The application should catch the rejection and mark the evaluation status as `SKIPPED_CAPACITY` or re-enqueue per policy.

Never blindly use `CallerRunsPolicy` for an evaluation executor. That policy runs rejected tasks directly on the submitting thread; if submission happens on a request thread, judge calls return to the critical path and defeat isolation.

### Async Services Must Reside in a Separate Bean

Enable async in application configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncExecutionConfiguration {
}
```

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class EvaluationJobService {

    private final Evaluator evaluator;

    public EvaluationJobService(
            @Qualifier("relevancyEvaluator") Evaluator evaluator) {
        this.evaluator = evaluator;
    }

    @Async("evaluationExecutor")
    public CompletableFuture<EvaluationResponse> evaluate(
            EvaluationRequest request) {
        EvaluationResponse result = evaluator.evaluate(request);
        return CompletableFuture.completedFuture(result);
    }
}
```

Enable async with `@EnableAsync` in application configuration. The async method must be invoked through a Spring proxy from another bean; internal calls within the same object (self-invocation) bypass the proxy and will not run on the expected executor.

When the executor rejects a task, the caller can record a skipped status per policy. Illustrative example:

```java
import org.springframework.core.task.TaskRejectedException;

try {
    evaluationJobService.evaluate(request);
}
catch (TaskRejectedException ex) {
    evaluationStatusStore.markSkipped(jobId, "SKIPPED_CAPACITY");
}
```

`evaluationStatusStore` and `markSkipped` are hypothetical application APIs. If the async method is invoked through another abstraction or wrapped by a retry decorator, verify where rejections are thrown and ensure job status updates are idempotent.

At the submission site, handle executor task rejection. Do not block on the `Future` inside the controller when the goal is returning the generation result first. With an in-memory queue, tasks can be lost on process restart; if durability is required, use a message broker or transactional outbox.

## 8. Limiting Concurrency with a Bulkhead

An executor bounds worker count, yet there may still be multiple code paths invoking evaluators. A bulkhead bounds concurrent judge calls at the boundary.

Example using `Semaphore`:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class JudgeBulkhead {

    private final Semaphore permits;

    public JudgeBulkhead(int maxConcurrentCalls) {
        if (maxConcurrentCalls < 1) {
            throw new IllegalArgumentException(
                    "maxConcurrentCalls must be greater than 0");
        }
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public <T> T execute(
            java.util.concurrent.Callable<T> operation,
            long waitMillis) throws Exception {

        boolean acquired = permits.tryAcquire(
                waitMillis, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new IllegalStateException("JUDGE_CAPACITY_EXHAUSTED");
        }

        try {
            return operation.call();
        }
        finally {
            permits.release();
        }
    }
}
```

`Semaphore` provides a simple single-JVM bulkhead. Across multiple replicas, each replica holds its own permits; total concurrency can reach replicas × permits. To bound across an entire provider account, use a distributed quota/rate limiter or enforce limits at the gateway/provider.

Never hold a permit while waiting in a long queue. Acquire the permit right before calling the judge and always release it in `finally`.

## 9. Separating Connection Pools and Network Budgets

Separate thread pools are insufficient if generation and judge share a tightly capped HTTP connection pool. An evaluation batch can exhaust all connections, forcing generation requests to wait for a connection.

When the provider client supports separate transport configuration, consider:

- separate connection pools for generation and judge;
- separate max connections and pending acquire timeouts;
- appropriate connect/read/response timeouts;
- keep-alive and connection eviction;
- proxy/egress quotas and bandwidth;
- TLS/session overhead when splitting too many clients.

Property names and HTTP client construction depend on the provider starter and transport (`RestClient`, `WebClient`, Reactor Netty, or custom SDK). Never assume all Spring AI providers share the same connection pool or properties.

If connection pools cannot be separated, keep judge concurrency below what could exhaust the pool and configure short acquire timeouts so evaluation tasks fail fast or defer rather than stalling serving.

## 10. Separating CPU, Heap, and Garbage Collection

Inside the same JVM, separate executors do not create separate heaps. Large judge responses, long contexts, or batch datasets can drive up allocation rate, GC pauses, and heap pressure for the serving API as well.

Mitigations:

- cap the context size passed to the judge;
- cap the number of concurrent evaluation jobs;
- avoid holding entire datasets or response payloads in memory;
- stream or read in batches if supported by APIs;
- avoid retaining request object graphs after the response has been sent;
- set memory limits on evaluation processes if deployed separately;
- monitor heap usage, allocation rate, GC pauses, and direct memory.

When evaluators run in the same JVM and cause memory pressure, serving latency can still climb despite separate thread pools. This is a key limitation of logical isolation.

## 11. Separating Data and VectorStore Queries

Evaluators typically need the question, answer, and retrieved context. Re-querying the `VectorStore` during evaluation can increase read QPS, cause cache misses, or contend for connections with serving.

There are two approaches:

1. **Evaluate captured context:** store the retrieved documents/context returned during serving along with necessary metadata, then judge against that snapshot. This evaluates the exact context used to generate the answer.
2. **Offline replay:** re-run retrieval against datasets and an isolated index snapshot. This is suitable for measuring changes to the retrieval pipeline, but requires versioning the index and retriever configuration.

Do not run a fresh retrieval query and claim it was the context behind an older answer. If the goal is fact-checking a previously generated answer, use the exact context supplied to the model or explicitly mark the evaluation as a replay.

For large datasets, consider read replicas, index snapshots, or a dedicated evaluation namespace. Avoid letting batch evaluations create unexpected query spikes on the production `VectorStore`.

## 12. Synchronous or Asynchronous?

| Execution Mode | Best Fit | Impact |
| --- | --- | --- |
| Synchronous in request | High-risk flows needing a verdict before returning | Increases latency and depends on judge availability |
| Async in-process | Post-response monitoring at moderate traffic | In-memory queue; tasks lost on restart |
| Durable queue/broker | Production evaluation, batching, and retries | Adds operational overhead, supports replay |
| Offline CI/batch | Regression testing, golden datasets, model comparison | Zero impact on live requests |
| Scheduled sampling | Tracking traffic quality over time | Introduces detection delay |

A common production pattern is returning the answer first and emitting an evaluation event afterward. The event should carry request ID, model/prompt version, context snapshot reference, answer reference, dataset/cohort metadata, and trace correlation. You do not need to copy all sensitive payloads into the message if they can be fetched securely from a store.

If an evaluator gates whether an action is permitted or blocked, it is no longer post-hoc telemetry; treat it as a business dependency and design SLOs and failure policies accordingly.

## 13. Evaluation Queues and Overload Policies

An evaluation queue must be bounded and have wait-time limits. A task sitting in a queue too long may no longer be useful if model/prompt versions changed or context snapshots expired.

Statuses to distinguish:

- `QUEUED`: job accepted;
- `RUNNING`: worker evaluating;
- `COMPLETED`: verdict produced;
- `FAILED`: judge/provider error;
- `SKIPPED_CAPACITY`: queue or concurrency full;
- `EXPIRED`: deadline exceeded;
- `CANCELLED`: job cancelled;
- `RETRY_SCHEDULED`: awaiting retry per policy.

When the queue fills, options include rejecting jobs, lowering sample rates, dropping low-priority jobs, or writing to a durable queue for later processing. Never block generation requests waiting for space in an evaluation queue.

### Priority and Fairness

You can partition evaluation queues by class:

| Class | Examples | Policy |
| --- | --- | --- |
| Critical | High-risk cases, regression release gates | Reserved capacity, explicit deadlines |
| Standard | Production traffic sampling | Bounded concurrency and rate |
| Batch | Backfills, benchmarks, large dataset replays | Run off-peak, pausable |
| Debug | Investigation requests | Short TTL, small quota |

A single FIFO queue allows large batch jobs to delay critical evaluations. When using priority queues, prevent starvation of lower classes via quotas or weighted scheduling.

## 14. Rate Limits and Quotas: Limiting Both Requests and Tokens

A judge model can face multiple limits:

- requests per minute (RPM);
- tokens per minute (TPM);
- concurrent requests;
- daily spend;
- context length;
- model-specific quotas.

Executor concurrency only limits in-flight requests; it does not enforce RPM/TPM. If the judge responds quickly, workers can fire many consecutive requests and breach rate limits.

Use a rate limiter per provider/model/account. On HTTP 429, honor `Retry-After` and back off; never have every worker retry simultaneously.

Estimating judge token budget:

```text
judge_calls_per_day =
    eligible_requests_per_day
    × evaluation_sample_rate
    × evaluators_per_request

judge_tokens_per_day =
    judge_calls_per_day
    × average_input_tokens_per_call
    + judge_calls_per_day
    × average_output_tokens_per_call
```

Example with 200,000 requests/day, 1% sample rate, two evaluators per sampled request, and an average of 2,000 input tokens and 200 output tokens per judge call:

```text
Judge calls/day = 200,000 × 0.01 × 2 = 4,000

Input tokens/day = 4,000 × 2,000 = 8,000,000
Output tokens/day = 4,000 × 200 = 800,000
Total judge tokens/day = 8,800,000
```

This is a hypothetical example. Actual tokens depend on context length, evaluator prompts, retries, and model tokenizers. Reconcile estimates against provider-reported usage.

## 15. Separate Deadlines and Timeouts for Evaluation

Do not reuse serving timeouts for the judge. An API request might have a 2-second deadline, while post-hoc evaluation can tolerate 30 seconds or several minutes.

Separate:

- queue wait timeout;
- semaphore acquire timeout;
- HTTP connection acquire timeout;
- connect timeout;
- model response timeout;
- whole evaluation deadline;
- retry budget.

Total elapsed time must respect the overall deadline. If queue waiting has already consumed most of the budget, do not start a judge call guaranteed to miss the deadline.

When the deadline expires, record `EXPIRED` or `TIMEOUT`. Never mark as `PASS`, and do not tie up workers indefinitely waiting on a provider.

## 16. Resource Configuration by Environment

A starting matrix:

| Environment | Serving | Evaluation | Isolation Approach |
| --- | --- | --- | --- |
| Local/dev | Single model profile | Small/local judge or mock | Separate beans, small executor |
| CI | No live user traffic | Run full golden dataset | Dedicated process/job, fixed concurrency |
| Staging | Near-production profile | High sampling to validate releases | Separate deployment or executor |
| Production | Priority SLO and quota | Bounded sampling, off-peak batching | Separate worker deployment, quota, and queue |

Example application-defined configuration:

```yaml
app:
  serving:
    model-profile: generation-prod
    max-concurrency: 40
    request-timeout: 3s
  evaluation:
    enabled: true
    model-profile: judge-prod
    max-concurrency: 4
    queue-capacity: 500
    sample-rate: 0.01
    deadline: 45s
    max-retries: 1
```

The `app.serving.*` and `app.evaluation.*` keys are application-designed properties, not built-in Spring AI properties. Bind them via `@ConfigurationProperties` and validate values at startup.

Example numbers are not direct recommendations. Size capacity based on measured throughput, processing duration, quotas, and memory budgets.

## 17. Measuring Isolation with Metrics and Traces

Track both workloads separately:

| Metric | Serving | Evaluation |
| --- | --- | --- |
| Request/call rate | Generation calls/s | Judge calls/s |
| Latency | API/model p50/p95/p99 | Queue wait + judge duration |
| Concurrency | In-flight generation | In-flight evaluation |
| Queue | Serving queue if any | Evaluation queue depth |
| Rejection | Request overload/reject | `SKIPPED_CAPACITY` |
| Token usage | Generation input/output | Judge input/output |
| Cost | Serving cost | Evaluation cost |
| Error | Provider/model errors | Judge/evaluator errors |
| Resource | CPU/heap/connection usage | Worker CPU/heap/connection usage |

Suggested application-defined metric names:

- `app.ai.serving.calls`;
- `app.ai.evaluation.calls`;
- `app.ai.evaluation.queue.size`;
- `app.ai.evaluation.queue.rejected`;
- `app.ai.evaluation.queue.wait`;
- `app.ai.evaluation.duration`;
- `app.ai.evaluation.tokens`;
- `app.ai.evaluation.cost`.

Do not use user IDs, request IDs, prompts, answers, or document IDs as metric tags. Use a finite set of labels such as `workload=serving/evaluation`, `provider`, `model_profile`, `operation`, and `outcome`.

### Trace Correlation

Link evaluation jobs to the original trace/request via a correlation ID or span link. When evaluation runs asynchronously after the request completes, do not assume it is always a child span of an already-closed HTTP request. You can start a separate trace and connect it with a span link or correlation attribute per your tracing model.

Trace sampling may mean not every job has a trace; metric counters must still reflect total selected, completed, failed, and skipped evaluations.

## 18. When to Separate Processes or Deployments

Signs logical isolation in one JVM is no longer enough:

- GC pauses or heap pressure spike during batch evaluation runs;
- judge worker CPU pushes serving p95/p99 upward;
- judge calls exhaust the HTTP connection pool;
- judge batches trigger provider 429s against generation quota;
- evaluation needs to autoscale on backlog without scaling the serving API;
- evaluators need independent rollouts or restarts;
- evaluators require different libraries/models or network policies;
- evaluation data has different access permissions than serving data.

When splitting deployments:

- serving API and evaluation workers get separate CPU/memory requests and limits;
- evaluation workers scale on queue depth and oldest-job age;
- model deployments/accounts get separate quotas if provider-supported;
- databases/vector stores use read replicas or snapshots when needed;
- network policies restrict workers to only the needed judge endpoints and evaluation stores;
- message brokers persist jobs durably with dead-letter queues;
- autoscaling defines min/max bounds so workers do not burst past provider quotas.

Never autoscale solely on queue depth without a system-wide max concurrency cap. If 20 replicas scale up workers simultaneously, total judge requests can breach quotas.

## 19. Evaluation Costs Need an Independent Budget

Evaluator costs often hide inside total token usage when dashboards group solely by provider/model. Split cost centers by workload:

- generation;
- relevancy judge;
- fact-checking judge;
- offline benchmarks;
- retries;
- embedding/index replay if evaluation regenerates vectors.

Track cost per evaluated request, cost per passed/failed verdict, and cost per quality improvement. Do not optimize sample rates down to the point where regressions can no longer be detected.

You can set daily/monthly evaluation budgets. When approaching the limit, throttle batch/traffic sampling per policy while preserving critical evaluations and the golden regression suite. Record jobs deferred or skipped due to budget so they are not mistaken for verified quality.

## 20. Testing Resource Isolation

Do not just test that evaluators return `PASS`/`FAIL`. Verify evaluators do not steal primary serving capacity:

1. Run the serving workload at baseline and record p95/p99, error rate, CPU, and heap.
2. Run the evaluation workload independently and measure its resource usage.
3. Step up evaluation concurrency incrementally.
4. Confirm serving latency stays within SLO or pinpoint the contention threshold.
5. Inject judge provider slowness/429s/timeouts and verify serving continues answering.
6. Fill the evaluation queue and confirm jobs are rejected/skipped per policy.
7. Confirm generation and judge models use their respective beans/deployments.
8. Verify aggregate rate limits when running multiple worker replicas.
9. Restart an evaluation worker and confirm durable jobs retry/replay properly.
10. Reconcile cost ledgers by workload and retries.
11. Verify trace correlation does not create high-cardinality metrics.
12. Verify no sensitive prompts/context appear in logs/metrics outside policy.

### Pass Criteria

- Judge timeouts do not fail serving requests when evaluation is post-hoc.
- Evaluation queue and concurrency are bounded.
- Under overload, evaluation jobs are skipped/deferred with explicit statuses.
- Generation quota retains its reserved headroom per policy.
- Serving p95/p99 does not breach SLO due to evaluators.
- Worker restarts do not lose mandatory jobs when a durable queue is chosen.
- Metrics distinguish serving from evaluation.
- Costs can be attributed separately to generation and judge.

## 21. Playbook When Evaluators Affect Serving

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Serving p95 rises during evaluation batches | CPU/GC/connection contention | Lower concurrency or isolate into separate process |
| Generation hits 429 | Judge shares provider quota | Separate quotas, reserve serving capacity |
| Request threads wait on judge | Synchronous evaluation or `CallerRunsPolicy` | Move to async, fix rejection policy |
| Evaluation queue grows steadily | Arrival rate exceeds judge throughput | Lower sample rate, add workers within quota |
| Judge workers exhaust connections | Shared HTTP pool | Separate pools or cap judge concurrency |
| Heap climbs after batches | Context/outputs retained in memory | Smaller batches, payload limits, separate process |
| Jobs lost on restart | In-memory queue only | Use durable broker/outbox |
| Judge cost spikes unexpectedly | Retries, long contexts, higher sample rate | Enforce token budgets and retry caps |
| Critical evaluations starved | Batch jobs monopolize FIFO queue | Priority/fair scheduling |
| Metrics do not separate generation/judge | Missing workload/role tags | Add `workload`/`model_profile` labels |

Procedure:

1. Identify whether serving or evaluation is consuming the contended resource.
2. Inspect executors, queues, connection pools, CPU/heap, and provider quotas.
3. Reduce evaluation concurrency/sample rate before resizing serving capacity.
4. Separate model deployments or processes if contention persists.
5. Reset budgets, deadlines, queue TTLs, and retry limits.
6. Inspect traces/metrics by workload role.
7. Re-run mixed load tests to verify SLO compliance.

## 22. Hands-On Exercises

1. **Isolation levels:** distinguish logical, process, and infrastructure isolation. When is each sufficient?
2. **Model beans:** configure `generationChatModel` and `judgeChatModel` with qualifiers. Why do two beans not guarantee separated quotas?
3. **Executor:** configure a `ThreadPoolTaskExecutor` with a bounded queue and suitable rejection policy for evaluation.
4. **CallerRuns:** explain why `CallerRunsPolicy` can bring judge calls back onto the request thread.
5. **Bulkhead:** with 4 permits and 3 replicas, what is the theoretical max judge concurrency if each replica has its own `Semaphore`?
6. **Quota:** a provider limits 60 RPM and 100,000 TPM. Design a rate limiter for the judge when generation needs reserved capacity.
7. **Queue:** evaluation arrivals are 5 jobs/s, and workers process an average of 2 jobs/s. What happens to the backlog after 10 minutes?
8. **Async:** why does self-invocation fail to trigger the `@Async` proxy? Show how to structure the services.
9. **Durability:** when is an in-memory queue sufficient, and when do you need a broker/outbox?
10. **VectorStore:** why is captured context better than re-running retrieval when evaluating older answers?
11. **Memory:** how can GC still affect serving despite a separate executor?
12. **Cost:** 300,000 requests/day, 0.5% sample rate, two evaluators/request, 1,500 input and 150 output tokens per judge call. Calculate daily judge calls and token budget.
13. **Fairness:** design priority handling for critical, standard, and batch evaluations without starvation.
14. **Load test:** propose a test proving judge provider timeouts do not impact serving p99.
15. **Dashboard:** design metrics distinguishing generation, relevancy judge, and fact-checking judge.

## References

- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring AI 2.1.0 – Chat Models](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatModel`, `ChatClient`, and model configuration.
- [Spring Boot – Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html): executors, task scheduling, and thread pool configuration.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `@Async`, and async proxy semantics.
- [Resilience4j – Bulkhead](https://resilience4j.readme.io/docs/bulkhead): limiting concurrent calls and semaphore/thread-pool bulkheads.
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics and registries.
- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace context, sampling, and exporters.

> **Implementation Note:** The bean names, `app.serving.*` / `app.evaluation.*` properties, queues, concurrency settings, quotas, and deployment profiles in this lesson are illustrative application designs. Spring AI provides the `Evaluator` and `ChatModel` abstractions; separating deployments, connection pools, rate limits, and durable queues depends on your specific provider, Spring Boot version, transport, and infrastructure. These examples have not been executed in a live project or tested against real provider quotas. Measure under mixed workloads and validate with load tests before production rollout.
