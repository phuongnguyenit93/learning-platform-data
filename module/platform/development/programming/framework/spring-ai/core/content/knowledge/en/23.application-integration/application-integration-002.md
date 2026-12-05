# Building CLI Tasks, Scheduled Jobs, or Background Processing

Not every AI call is suitable to run directly inside an HTTP request. Some tasks must process thousands of records, run on a schedule, generate periodic reports, or continue after the user has left the page. Spring Boot can integrate Spring AI into these kinds of workloads using `CommandLineRunner`/`ApplicationRunner` for CLI tasks, `@Scheduled` for scheduled jobs, and a worker/job pipeline for background processing.

The key principle is separating AI business logic from how the task is triggered. The service calling `ChatClient` or `ChatModel` should be reusable across CLI, scheduler, queue consumer, or API. The trigger layer handles accepting parameters, creating jobs, tracking state, and throttling load; the processing layer prepares prompts, calls the model, validates outputs, and persists results.

## 1. Choosing the Right Execution Mode

The three common triggers serve different goals:

| Mode | Trigger Mechanism | Suitable Use Cases |
|---|---|---|
| CLI/command runner | When the Spring Boot process starts or receives command-line arguments | Data imports, prompt evaluations, one-off report generation, operational tasks |
| Scheduled task | On a cron expression, fixed delay, or fixed rate | Daily data summaries, periodic queue triage, report aggregation |
| Background worker/job | When a job is recorded or a message is placed on a queue | Long-running tasks needing retries, status tracking, parallel processing, or resumption after restart |

Do not use `@Scheduled` as a substitute for a job queue when you need per-request tracking, independent retries, or multi-instance processing. Likewise, do not build a complex queue for a one-off CLI script operating on a handful of records.

```mermaid
flowchart TD
    A[Trigger] --> B{Task type?}
    B -->|One-off / operational| C[CLI Runner]
    B -->|Scheduled| D[Scheduler]
    B -->|Long-running / stateful| E[Job API or Queue]
    C --> F[Application Service]
    D --> F
    E --> G[Background Worker]
    G --> F
    F --> H[Spring AI ChatClient / ChatModel]
    H --> I[Validate output]
    I --> J[Persist result and status]
```

## 2. Separating the AI Service from the Trigger

The business service should accept validated data, build the prompt, call the model, and convert the output into an application result. The service should not decide for itself whether it was called from a CLI or a scheduler.

```java
@Service
class DocumentSummaryService {
    private final ChatClient chatClient;

    DocumentSummaryService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String summarize(String documentText) {
        if (documentText == null || documentText.isBlank()) {
            throw new IllegalArgumentException("Document content must not be blank");
        }

        return chatClient.prompt()
                .system("Summarize the document in English, preserving key facts.")
                .user(documentText)
                .call()
                .content();
    }
}
```

This example omits token limits, document access-control checks, provider error handling, and quality validation. In a real application, `summarize()` should accept a verified ID or DTO instead of trusting arbitrary text that may exceed context limits.

Separating the service in this way lets the same logic be invoked from `CommandLineRunner`, `@Scheduled`, a REST API, or a worker. Each trigger only coordinates the work and does not duplicate prompt/model invocation.

## 3. Running CLI Tasks with CommandLineRunner

`CommandLineRunner` is invoked by Spring Boot after the application context initializes. It fits tasks that accept string arguments from the command line.

```java
@Component
@Profile("ai-cli")
class SummaryCommand implements CommandLineRunner {
    private final DocumentSummaryService summaryService;

    SummaryCommand(DocumentSummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @Override
    public void run(String... args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Document path is required");
        }

        String documentText = loadDocument(args[0]);
        String summary = summaryService.summarize(documentText);
        saveSummary(summary);
    }

    private String loadDocument(String path) {
        // Read from an allowed source and check size.
        throw new UnsupportedOperationException("Implement per application");
    }

    private void saveSummary(String summary) {
        // Persist results per application policy.
    }
}
```

`loadDocument()` and `saveSummary()` are illustrative stubs to be implemented according to your system. Never accept an arbitrary path and read any file on disk; restrict allowed directories, permissions, sizes, and file types. For CLI tasks in a production codebase, use a dedicated profile so the runner does not accidentally execute every time the web application starts.

Run the profile and pass arguments according to your project's deployment method, for example:

```bash
java -jar app.jar --spring.profiles.active=ai-cli /data/input.txt
```

An application can also use `ApplicationRunner` if it needs `ApplicationArguments`, which distinguishes `--name=value` options from non-option arguments. Choose the runner based on how arguments need to be parsed; both execute during startup.

## 4. Designing CLIs with Clear Results and Exit Codes

A CLI task should have a clear operational contract:

- Validate arguments before calling the model.
- Print concise progress without printing API keys or full sensitive data.
- Return a non-zero exit code when the task fails.
- Write results to a file/database in a stable format when needed.
- Enforce limits on execution time, record count, and cost.
- Support safe re-runs or clearly state when a new job must be created.

Spring Boot supports `ExitCodeGenerator` and application exit mechanisms to report status to scripts/CI. Avoid scattering `System.exit()` calls inside services; let the orchestration layer aggregate status and return the exit code at the process boundary.

For multi-record batch CLIs, record counts of successes, failures, skips, and retries. If a single record fails, decide explicitly whether to abort the entire batch or continue with the remaining records. Never swallow exceptions and exit with code 0.

## 5. Running Scheduled Tasks with @Scheduled

Spring Scheduling invokes methods on a schedule. Enable scheduling with `@EnableScheduling` and declare methods with `@Scheduled`:

```java
@Configuration
@EnableScheduling
class SchedulingConfiguration {}

@Component
class DailySummaryJob {
    private final DailySummaryService summaryService;

    DailySummaryJob(DailySummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @Scheduled(cron = "0 0 2 * * *", zone = "Asia/Ho_Chi_Minh")
    void generateDailySummary() {
        summaryService.generateForPreviousDay();
    }
}
```

This example runs daily at 02:00 in the Vietnam time zone. `@Scheduled` only triggers the method; logic to fetch data, call AI, and persist reports should live in a separate service. If the method performs multiple model calls, consider splitting each piece into a job to control retries and progress.

### 5.1. Cron, fixedDelay, and fixedRate

| Configuration | Meaning | When Appropriate |
|---|---|---|
| `cron` | Runs according to a cron expression | Work tied to a specific time/day |
| `fixedDelay` | Waits a fixed interval after the previous run finishes before starting the next | When you do not want a new run starting too soon after the last one |
| `fixedRate` | Schedules by interval between run start times | Short tasks with a steady cadence and an appropriately configured scheduler |

Example:

```java
@Scheduled(fixedDelayString = "${jobs.ai-summary.delay:60000}")
void processPendingSummaries() {
    summaryService.processPendingBatch();
}
```

Configuring the schedule via properties lets you adjust cadence without changing code. Understand scheduler threads and actual runtime: if a task blocks for a long time, it can tie up the scheduler thread. Do not assume `fixedRate` spawns unbounded threads or automatically parallelizes work.

### 5.2. Time Zones and System Clock Changes

For business-schedule cron jobs, specify `zone` explicitly to avoid relying on the host/container default time zone. If running across multiple regions or on user-specific schedules, store the time zone in business configuration and test day-boundary transitions. Observe scheduled runs after deployments, config changes, and restarts.

## 6. Preventing Duplicate Execution Across Multiple Instances

`@Scheduled` in a multi-instance deployment can run on every instance. If three pods enable the scheduler, the same schedule may trigger three times. You need a coordination strategy:

- Use a distributed lock so only one instance executes a given run.
- Use an external scheduler or orchestration platform as the single trigger source.
- Insert a job record with a unique key for the run period, then let workers claim the job atomically.
- Design idempotency so multiple triggers do not produce duplicate side effects.

Do not use `synchronized` or in-heap locks to prevent duplication across processes/containers. Local locks only apply within a single JVM.

For daily reports, you can key a job by `(jobType, businessDate, tenantId)` with a unique constraint in the database. If the scheduler fires again on the same day, the application detects the existing job instead of creating a duplicate run.

## 7. When Do You Need a Background Job/Worker?

Use a job/worker when a task:

- May take many seconds/minutes or process a large number of records.
- Requires independent retries per request.
- Needs to expose statuses such as `PENDING`, `RUNNING`, `COMPLETED`, or `FAILED`.
- Requires bounded parallel processing.
- Must continue after the web request finishes or the application restarts.
- Needs execution history, auditing, or per-step results persisted.

Basic architecture:

1. An API/CLI/scheduler creates a job record in `PENDING` state.
2. A worker fetches an unprocessed job and claims it atomically.
3. The worker loads source data and checks permissions.
4. The worker calls the Spring AI service.
5. The worker validates the result and saves the output.
6. The worker updates status, timestamps, attempt count, and sanitized error code.
7. Clients or operations systems query job status.

The queue can be database polling, a message broker, or a job scheduler system. Choose based on throughput, durability, ordering, and operational needs; do not add a broker if a database-backed worker handles the load.

## 8. Job State Model

A state machine prevents ambiguous states:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Worker claims
    RUNNING --> COMPLETED: Output valid and saved
    RUNNING --> RETRY_WAIT: Transient error with retries left
    RETRY_WAIT --> PENDING: Retry time reached
    RUNNING --> FAILED: Non-retryable error or retries exhausted
    RUNNING --> REVIEW_REQUIRED: Human confirmation required
    PENDING --> CANCELLED: Cancelled before running
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Not every application needs every state. However, you must distinguish transient errors, terminal failures, cancellations, and items needing review. Never mark `COMPLETED` before the output has been validated and persisted successfully.

Common job fields:

| Field | Purpose |
|---|---|
| `jobId` | Identifies the request |
| `jobType` | Type of AI task |
| `status` | Current state |
| `payloadRef` | Reference to securely stored input data |
| `attemptCount` | Number of processing attempts |
| `nextAttemptAt` | Timestamp for the next retry |
| `leaseUntil`/`lockedBy` | Tracks which worker holds the job |
| `resultRef` | Reference to persisted result |
| `errorCode` | Standardized error code containing no secrets |
| `createdAt`/`updatedAt` | Creation and update timestamps |

Do not store full sensitive prompts/outputs inside the job table if a reference to a controlled data record is sufficient.

## 9. Claiming Jobs and Preventing Duplicate Processing

Multiple workers may read the same `PENDING` job concurrently. Claiming must be atomic, such as a conditional update inside a transaction or an appropriate database/queue locking mechanism.

```sql
UPDATE ai_job
SET status = 'RUNNING', locked_by = :workerId, lease_until = :leaseUntil,
    attempt_count = attempt_count + 1
WHERE job_id = :jobId AND status = 'PENDING';
```

The worker proceeds only if the updated row count equals 1. Adapt this illustrative SQL to your database, isolation level, and actual claim strategy. You can use `SELECT ... FOR UPDATE SKIP LOCKED` if your database supports it and the model fits.

If a worker crashes after claiming a job, the lease can expire so the job can be reclaimed. Before reprocessing, check current state and side-effect idempotency. Never assume a message queue or database job automatically guarantees exactly-once processing.

## 10. Idempotency for AI Calls and Persisting Results

Model calls can incur costs and yield different outputs across invocations. When a worker retries or a client sends duplicate requests, the application must determine whether it is the same task or a new request.

Common techniques:

- Client provides an idempotency key; the backend stores the key alongside the created job.
- Unique constraint on job type and target entity/business period.
- Persist state before and after model calls to avoid redundant invocations.
- Write results keyed by `jobId` and version so redelivered jobs do not create duplicate records.
- Separate business side effects from the content-generation step.

Idempotency cannot make model output deterministic. It ensures a request is recognized and tracked under a single identity. If you need exact reproducibility of a result, store the generated output and model/prompt metadata rather than calling the model again.

## 11. Calling Spring AI from a Worker

A worker should invoke the same AI service used by the CLI or scheduler. For example:

```java
@Component
class SummaryJobWorker {
    private final SummaryJobRepository jobs;
    private final DocumentSummaryService summaryService;

    SummaryJobWorker(
            SummaryJobRepository jobs,
            DocumentSummaryService summaryService) {
        this.jobs = jobs;
        this.summaryService = summaryService;
    }

    void process(SummaryJob job) {
        try {
            jobs.markRunning(job.id());

            String document = jobs.loadDocumentText(job.id());
            String summary = summaryService.summarize(document);

            validateSummary(summary);
            jobs.complete(job.id(), summary);
        } catch (TransientProviderException ex) {
            jobs.scheduleRetry(job.id(), safeErrorCode(ex));
        } catch (Exception ex) {
            jobs.fail(job.id(), safeErrorCode(ex));
        }
    }

    private void validateSummary(String summary) {
        if (summary == null || summary.isBlank()) {
            throw new IllegalStateException("Model returned an empty summary");
        }
    }

    private String safeErrorCode(Exception ex) {
        return "AI_JOB_PROCESSING_ERROR";
    }
}
```

`SummaryJobRepository`, `TransientProviderException`, and repository methods are illustrative application-defined components. In production, classify exceptions by provider, ensure `markRunning` succeeds only when the worker has claimed the job, and do not catch every exception and treat it as transient.

### 11.1. Do Not Hold a Database Transaction Open During Model Calls

AI calls can take many seconds and depend on the network. Avoid wrapping the entire model call in a long-running database transaction. A better pattern:

1. Short transaction to claim the job and record `RUNNING` status.
2. Read needed data and call the provider outside any long transaction.
3. Validate the result.
4. Short transaction to persist the output and transition to `COMPLETED`.

If consistency between jobs and a message queue is required, consider the transactional outbox pattern or appropriate publish/claim guarantees. Do not assume a database transaction can roll back an already-executed provider call.

## 12. Limiting Concurrency, Batch Size, and Rate Limits

Running many tasks in parallel increases throughput but also raises request counts, token usage, costs, and rate-limit risk. Control:

- Number of concurrently active workers.
- Concurrent requests per provider/model.
- Batch size and data size per prompt.
- Estimated input/output tokens.
- Timeouts and lease durations.
- Quotas per tenant or task type.
- Retry counts and backoff durations.

Do not scale concurrency solely by CPU core count; AI calls are typically constrained by network latency, provider quotas, and response times. Monitor throughput, latency, queue depth, and rate-limit rates to tune limits.

For large batches, split data into small units that can be retried independently. Do not pack thousands of documents into a single prompt if it risks exceeding context limits or makes it hard to tell which record failed.

## 13. Bounded Retries and Error Classification

Not every error should be retried:

| Error Category | Usually Appropriate Action |
|---|---|
| Timeout, connection drop, certain 5xx errors | Retry with backoff and a cap |
| Rate limit | Honor `Retry-After` if present, reduce concurrency |
| Invalid credentials or insufficient permissions | Stop and fix configuration |
| Invalid input or exceeded context limit | Do not retry as-is; fix or split the data |
| Moderation/policy refusal | Do not fall back to bypass policy |
| Unparseable structured output | May retry within limits using a repair prompt if policy allows |
| Output fails business rules | Route to review or handle by rule; do not loop indefinitely |

Backoff typically combines increasing delays with jitter so multiple workers do not retry simultaneously. Set `maxAttempts`, an overall deadline, and terminal states `FAILED`/`REVIEW_REQUIRED`. Log standardized error codes without storing exception messages that contain URLs, prompts, or credentials.

## 14. Scheduling AI Batches and Large-Scale Processing

For large datasets, a scheduler can simply find eligible records and enqueue jobs in batches. Workers process individual jobs or small batches. This keeps the scheduler fast and avoids tying up a scheduled thread for the entire duration of model calls.

Example:

```java
@Component
class PendingDocumentScheduler {
    private final SummaryJobService jobService;

    PendingDocumentScheduler(SummaryJobService jobService) {
        this.jobService = jobService;
    }

    @Scheduled(cron = "0 */15 * * * *", zone = "Asia/Ho_Chi_Minh")
    void enqueuePendingDocuments() {
        jobService.enqueueNextBatch(100);
    }
}
```

The scheduler creates at most 100 jobs every 15 minutes in the selected time zone. `enqueueNextBatch` should use cursors/limits, idempotency, and filtering so it does not recreate jobs for already-processed records. Do not make 100 model calls directly inside the scheduled method if they could run long and stall the scheduler.

For multi-step pipelines, Spring Batch or a workflow platform may fit better than a custom scheduler. Choose tools based on checkpointing, restartability, partitioning, transactions, and real operational needs.

## 15. Managing Context and Prompts in Background Tasks

Background tasks often process data outside any live request. Prompts must be built from verified source data and managed template versions.

Keep in mind:

- Load only the data slices needed for the task.
- Split documents to fit the model's context limit.
- Preserve source references/record IDs to correlate outputs.
- Attach prompt version, model ID, and option profile to job metadata.
- Validate structured output before writing data.
- Prevent processed document content from overriding system instructions.
- Define how to handle empty, oversized, or sensitive documents.

For background conversations, load history using a backend-verified conversation ID. For independent batch items, do not share `ChatMemory` across records unless there is an explicit conversational requirement.

## 16. Observing and Operating CLIs, Schedulers, and Workers

Useful metrics and logs:

- Counts of created, completed, failed, retried, and review-required jobs.
- Queue depth, age of the oldest job, and wait time before processing.
- Model call duration, time to first token when streaming, and total job duration.
- Provider/model ID, prompt version, and option profile.
- Token usage/cost when the provider returns metadata.
- Rate limit, timeout, circuit breaker, and fallback counts.
- Worker ID, lease expirations, and reclaimed job counts.

Do not place prompts, sensitive outputs, API keys, or personal data in metric labels. Use controlled `jobId`/correlation IDs in logs and avoid high-cardinality metric labels. Set up alerts for queue backlogs, overdue jobs, and rising error rates.

For CLIs, log the exit code and final summary. For schedulers, log start/end times, business date, and number of jobs created. For workers, log state transitions and attempt counts so individual jobs can be investigated.

## 17. Security and Access Control

Background tasks often run under a service account, which does not mean they should be allowed to read all data. You should:

- Verify tenant and data permissions before creating/claiming a job.
- Record the actor or request source for auditing.
- Restrict the directories/files a CLI is permitted to read.
- Load credentials from a secret manager/environment variables.
- Prevent users from supplying arbitrary model IDs, provider URLs, or unbounded options.
- Moderate inputs/outputs according to task policy.
- Validate tool arguments and authorization before side effects.
- Enforce retention and access controls on prompts, outputs, logs, and artifacts.

If a job was created by a user, the worker should preserve the owner/tenant context and verify permissions at execution time. The creator's permissions may have been revoked after the job was enqueued; handle that per business policy instead of blindly using broad service-account privileges.

## 18. Testing CLIs, Schedulers, and Workers

Split tests by layer so not every test needs a live provider call:

1. **AI service unit test:** mock/fake `ChatClient` or `ChatModel`, verifying prompts and output validation.
2. **CLI runner test:** verify missing/invalid arguments, profiles, exit codes, and batch error aggregation.
3. **Scheduler test:** invoke the enqueue service directly and check period conditions; do not wait on real cron triggers in unit tests.
4. **Job state test:** verify valid transitions, atomic claiming, leases, and idempotency.
5. **Worker test:** test success, transient errors, terminal failures, retries, and result persistence.
6. **Concurrency test:** verify multiple workers do not process the same job simultaneously outside policy.
7. **Persistence test:** verify restart/recovery and consistent job state.
8. **Integration test:** call a real provider under controlled conditions, bounded quota, and synthetic data.

Do not assert model replies with exact string matching when output is non-deterministic. For structured outputs, validate schemas, fields, value ranges, and rubrics. Keep unit tests deterministic with fake responses; evaluate real model behavior in separate integration/evaluation tests.

## 19. Hands-On Exercise: Building a Daily Background AI Report

Build a daily customer feedback aggregation feature:

1. Create `FeedbackSummaryService` using `ChatClient` to summarize a batch of feedback.
2. Create a job table containing `jobId`, `businessDate`, `status`, `attemptCount`, `resultRef`, and error code.
3. Use `@Scheduled` to create jobs for the previous day in the business time zone.
4. Add a unique key on job type, date, and tenant to prevent duplicate creation.
5. Have workers claim jobs using atomic updates/leases.
6. Split feedback into context-sized batches and call the AI service.
7. Validate the summary and persist results to storage/database.
8. Retry transient errors within limits; route unprocessable errors to `FAILED` or `REVIEW_REQUIRED`.
9. Add an endpoint to query job status and results subject to user permissions.
10. Write tests for the scheduler, job state, worker, retries, concurrency, and provider integration.
11. Monitor queue depth, processing duration, token usage, and daily cost.

The exercise is complete when the schedule creates no duplicate jobs, workers can resume after restarts, errors are classified, outputs are validated, and status can be queried/audited.

## 20. Self-Assessment Checklist

- [ ] I choose appropriately between CLI, scheduled tasks, and background workers.
- [ ] I separate the AI service from the task trigger layer.
- [ ] I know how to use `CommandLineRunner` or `ApplicationRunner` for CLI tasks.
- [ ] I configure `@EnableScheduling`, cron, fixedDelay/fixedRate, and time zones properly.
- [ ] I understand that schedulers can run across multiple instances and need deduplication.
- [ ] I design job states, atomic claiming, leases, and idempotency.
- [ ] I do not hold long database transactions open while calling the provider.
- [ ] I bound batch size, concurrency, context size, timeouts, and quotas.
- [ ] I retry within limits by error category and never retry policy refusals.
- [ ] I manage prompt/model versions and validate outputs before saving.
- [ ] I collect logs/metrics for jobs, providers, latency, usage, and status.
- [ ] I enforce data permissions, secret hygiene, and retention in background tasks.
- [ ] I have dedicated unit tests for runners, schedulers, workers, and job states.

After completing this checklist, you can integrate Spring AI into CLI tasks, scheduled jobs, or background workers, manage state and retries safely, bound resources, and run observable AI pipelines beyond the lifecycle of an initial request.
