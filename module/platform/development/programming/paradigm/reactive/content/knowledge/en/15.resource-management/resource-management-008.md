# Long-Running Tasks After the Consumer Unsubscribes

In a reactive application, a subscriber may cancel a subscription before work finishes. A user closing a page, an HTTP client disconnecting, a timeout occurring, or a component stopping can all cause downstream to stop receiving results. However, a task that has already started may keep running: an external library may not support cancellation, a blocking call has not stopped, or work was handed off to an independent subscription.

This is a question of resource ownership and lifecycle. You must distinguish work that is meaningful only while the subscriber is waiting for a response from business work that must continue even after the caller has departed. Reactive Streams provides cancellation to request stopping a subscription; it does not guarantee reversing already-occurred side effects or automatically turning a request into a durable background job.

## 1. What Does Cancelling a Subscription Mean?

When a subscriber calls Subscription.cancel() or Reactor code calls Disposable.dispose(), it asks the publisher to stop emitting signals for that subscription. This is a control signal flowing from downstream to upstream.

Cancellation has several important characteristics:

- Publishers and operators must honor the cancellation request, stop emitting further signals, and release resources to the best of their ability.
- Cancellation is not onComplete or onError; the subscriber does not receive a new terminal signal solely to confirm cancellation.
- Cancelling a subscription does not undo data already written, transactions already committed, messages already sent, or completed side effects.
- Whether running work stops depends on whether the data source, scheduler, driver, and invoked library cooperate with cancellation.
- Cancellation may arrive while a callback or operation is actively executing. Do not assume all work stops at the exact instant cancel() is called.

For example, a Mono calling a network service may propagate cancellation to the HTTP client. If the client supports request cancellation, the connection or read operation can be aborted. However, if the remote server has already processed the request and committed changes, dropping the connection does not cause the server to roll back automatically.

Therefore, the first question when designing a long-running task is: who owns the work, and what condition ends its lifecycle?

## 2. Why Can Work Still Keep Running After a Subscriber Cancels?

Several common situations occur:

1. **Uncooperative blocking API:** a synchronous function is waiting on a library or OS call. Cancelling the subscription does not necessarily stop that call immediately.
2. **Side effects already dispatched:** a request has reached another service, message broker, or database. The subscriber merely stops waiting for the response; the remote operation may continue.
3. **Detached subscription:** the application calls subscribe() inside a service and returns a different publisher. The manually created subscription is no longer managed by the original HTTP subscriber.
4. **Work handed off:** a queue, worker, or application scheduler has accepted the job. The work now belongs to the lifecycle of the worker or job system.
5. **Resources with their own closing process:** cancellation requests cleanup, but closing a connection or releasing a resource may take asynchronous time.

Not every case of continuing execution is a bug. A large report may need to finish even after the browser closes, whereas an autocomplete query serving only the current response should usually stop once that response is no longer needed. Correct behavior depends on business semantics and work ownership.

## 3. Distinguishing Request-Scoped Tasks from Background Tasks

These two types of work have different lifecycles:

| Characteristic | Request-scoped task | Background task |
|---|---|---|
| Owner | The request's subscription | Application service, job worker, or queue system |
| When client disconnects | Usually should cancel if results are no longer needed | Typically continues per job policy |
| How results are reported | Open HTTP response or stream | Job ID, status, notification, or stored result |
| Lifecycle | Short, tied to request/deadline | May span multiple requests or restarts |
| Recovery after process crash | Not provided by default | Requires persisted state and resume/retry mechanisms |

A task that only needs to exist while the request is active should remain in the same publisher chain. When the subscriber cancels, cancellation propagates back through the operators to the source.

A task that must outlive the request needs a different owner. Typically this is a durably persisted job placed into a queue and processed by a worker. Do not rely on an in-memory subscription inside a controller to represent a long-lived business task.

## 4. Do Not Detach Background Subscriptions with Arbitrary subscribe() Calls

A common design mistake is calling subscribe() inside a service to launch work and immediately returning a Mono reporting success:

    // Pattern that easily loses lifecycle control.
    Mono<JobAccepted> submit(ReportCommand command) {
        reportService.generate(command)
            .subscribe(
                this::storeReport,
                error -> log.error("Report failed", error)
            );

        return Mono.just(new JobAccepted("accepted"));
    }

This code creates two independent control flows. The subscription created by subscribe() is not automatically cancelled when submit()'s subscriber disconnects. It also provides no durability if the process stops, no reliable job state, and makes coordinating retries or shutdown difficult.

If the work must belong to the request, return the publisher and let the framework manage the subscription:

    Mono<Report> generateForRequest(ReportCommand command) {
        return reportService.generate(command);
    }

If the work must continue after the request, hand it off to a component that owns jobs. That handoff must be durably recorded before replying to the caller.

## 5. Durable-State Background Job Model

An API starting a long-running task typically does not keep the HTTP response open until the work completes. Instead, the API records the request, creates a job ID, and returns an accepted status. A worker processes the job independently of the request subscription.

A typical flow:

    HTTP client
        |
        | POST /reports
        v
    API: validate + persist job
        |
        | commit job + outbox message
        v
    Queue / broker
        |
        v
    Background worker
        |
        +---- update progress/status
        |
        v
    Result store

The API can return 202 Accepted with the job ID. The client uses another request to poll status or retrieve results. If the client disconnects after the job has been committed, the job still belongs to the background system.

Common statuses:

| Status | Meaning |
|---|---|
| ACCEPTED | Valid request has been recorded |
| QUEUED | Job is waiting for a worker |
| RUNNING | Worker is processing |
| SUCCEEDED | Work completed |
| FAILED | Work failed |
| CANCEL_REQUESTED | User or administrator requested stopping the job |
| CANCELLED | Worker stopped the job and recorded cancelled status |

Do not mark a job CANCELLED merely because the HTTP client closed its connection. Client disconnect and a job cancellation command are two distinct events.

### 5.1. Recording the Job Before Confirming

The example below illustrates creating a job and appending an outbox message:

    Mono<JobAccepted> submit(ReportCommand command) {
        return jobRepository.insert(Job.accepted(command))
            .flatMap(job ->
                outboxRepository.append(
                    JobRequested.forJob(job.id())
                ).thenReturn(new JobAccepted(job.id()))
            );
    }

In production, saving the job and the outbox message must occur within the same transaction to avoid two failure modes: the job is saved with no message to wake a worker, or the message is sent while the job has not committed. With Spring reactive transactions, use the transaction manager and TransactionalOperator appropriate for reactive data access.

If the HTTP request is cancelled before the transaction commits, the caller may not know whether the job was accepted. Use an idempotency key so the client can safely retry and look up the same job rather than creating duplicate jobs.

## 6. The Worker Owns the Task Lifecycle

When a worker picks up a job, the worker's subscription represents the execution lifecycle. This lifecycle does not depend on the HTTP subscription that created the job.

Example processing structure:

    Mono<Void> execute(ReportJob job) {
        return jobRepository.markRunning(job.id())
            .then(
                reportService.generate(job)
                    .flatMap(result ->
                        resultRepository.save(job.id(), result)
                    )
            )
            .then(jobRepository.markSucceeded(job.id()))
            .onErrorResume(error ->
                jobRepository.markFailed(job.id(), error)
            );
    }

This is an illustrative skeleton. A production worker also needs a lease or lock to prevent two workers from running the same job, checkpoints to resume after failures, bounded retries, and handling for mid-execution process termination.

If the worker subscription is cancelled due to shutdown or loss of lease ownership, the chain may terminate via cancellation rather than entering onErrorResume. The job must not be marked succeeded. The system should persist progress at safe checkpoints and allow leases to expire so another worker can take over.

## 7. Cancelling Jobs by Business Request

A user may want to cancel a launched job. This is a separate business command, such as DELETE /jobs/{id} or POST /jobs/{id}/cancel. The API updates the status to CANCEL_REQUESTED; the worker observes that status and stops at a safe point.

Do not use client disconnection to represent this command. A browser may lose network connectivity while the user still wants the report to finish. Conversely, a user may explicitly cancel a job even when no HTTP request is open.

For work divided into small units, the worker can check a cancellation token between units:

    Flux<Page> pages = reportSource.pages(job);

    Mono<Void> processPages(
        ReportJob job,
        CancellationToken cancellation
    ) {
        return pages.concatMap(page ->
            Mono.defer(() -> {
                if (cancellation.isCancellationRequested()) {
                    return Mono.error(new JobCancelledException());
                }
                return processPage(job, page);
            })
        ).then();
    }

CancellationToken and JobCancelledException are application abstractions in this example. The token can be updated from the job status in the database, internal signals, or control messages. For long jobs, avoid querying the database for every tiny step at high frequency; cache status briefly or send a signal to the worker holding the job.

When the worker receives a cancellation request, it should stop accepting new work units, finish or release the current unit per policy, close resources, and record CANCELLED. If an operation is calling an external service that supports cancellation, propagate the cancellation request to that client. If it cannot stop immediately, record CANCEL_REQUESTED until the worker confirms it has stopped.

## 8. A Job's Resources Must Live with the Job

A long-running job may open cursors, files, connections, or sessions. Resources must be created within the worker's lifecycle and released when the job completes, errors, or is cancelled.

For asynchronous resources, Reactor provides usingWhen:

    Mono<Report> generate(ReportJob job) {
        return Mono.usingWhen(
            reportClient.openSession(job),
            session -> session.generateReport(job),
            session -> session.close(),
            (session, error) -> session.close(),
            session -> session.close()
        );
    }

The three cleanup functions handle complete, error, and cancel respectively. If close() returns Mono<Void>, usingWhen awaits asynchronous cleanup according to the operator's semantics. Thus, the session belongs to the worker's subscription and is closed when that subscription lifecycle ends.

Do not open resources before creating the publisher and forget to close them if the subscriber never subscribes or cancels early. Creating resources inside the supplier of usingWhen ties allocation timing to the actual subscription.

If a job must continue after the HTTP subscriber cancels, the job's resources must not be owned by the HTTP subscription. Resources must be allocated inside the publisher managed by the worker.

## 9. Blocking Tasks and Limits of Interruption

Shifting a blocking task to Schedulers.boundedElastic() avoids blocking the event loop:

    Mono<Report> generateBlocking(ReportJob job) {
        return Mono.fromCallable(
                () -> legacyReportClient.generate(job)
            )
            .subscribeOn(Schedulers.boundedElastic());
    }

Switching schedulers only changes where execution runs. It does not turn a blocking library into a fully cancellable API. When the subscription is disposed, a task that has not started may not run; an already-running task may receive an interrupt depending on the scheduler and library, but stopping is not guaranteed.

When writing custom loops or long algorithms, add cancellation checkpoints:

    for (Page page : pages) {
        if (Thread.currentThread().isInterrupted()
                || cancellation.isCancellationRequested()) {
            throw new JobCancelledException();
        }

        process(page);
    }

When catching InterruptedException, restore the interrupt flag via Thread.currentThread().interrupt() before exiting or propagating an appropriate error. Never swallow interruption and continue working as normal.

With third-party libraries, look for APIs to cancel queries, close streams, or abort requests. If the library offers no support, design timeouts, leases, and checkpoint resumption to bound the impact of tasks that cannot stop immediately.

## 10. Do Not Use doFinally to Launch Fire-and-Forget Async Cleanup

doFinally takes a synchronous callback when the subscription completes, errors, or cancels. It is suitable for recording metrics, logging, or quick counter updates:

    jobPublisher.doFinally(signal ->
        metrics.recordTermination(jobId, signal)
    );

This callback does not return a cleanup publisher for Reactor to await. The following snippet does not guarantee that state persistence finishes:

    // Does not guarantee state saving completes.
    jobPublisher.doFinally(signal ->
        jobRepository.markStopped(jobId).subscribe()
    );

This is once again a detached subscription not managed by the original chain. If you need an asynchronous operation bound to terminal signals, use a resource-management operator like usingWhen, or structure the pipeline so completion status is persisted before the terminal signal. For external cancellation, use a dedicated job-management mechanism because once downstream cancels, the chain can no longer emit cleanup outcomes.

## 11. Application Shutdown and Running Jobs

When an application stops, background subscriptions are also affected by the lifecycle. A durable job must not rely on the current process staying alive forever.

A typical shutdown procedure includes:

1. Stop accepting new jobs or stop pulling new messages from the queue.
2. Give running jobs a grace period to finish safe units of work.
3. Save checkpoints or progress state.
4. Close resources and confirm jobs that completed or stopped.
5. Let leases expire or transition unfinished jobs to a state another worker can pick up.

If the shutdown deadline expires before jobs finish, the process may be forcefully terminated. Therefore, checkpoints and idempotency matter more than relying on shutdown hooks to wait indefinitely.

For in-memory-only tasks, process termination loses work. If business requirements demand surviving restarts, persist jobs and progress durably along with retry and recovery policies.

## 12. Idempotency and Checkpoints When Jobs Can Re-Run

A worker can stop after a side effect has occurred but before recording success status. When the lease expires, another worker may re-run the job. If operations are not idempotent, a re-run can generate duplicate reports, send duplicate emails, or record a payment twice.

Common techniques:

- Attach the job ID or an idempotency key to every side effect requiring deduplication.
- Persist a checkpoint after each completed unit of work.
- Write results and checkpoints in the same transaction when possible.
- Use outbox/inbox patterns to coordinate data updates with message emission.
- Configure bounded retries, backoff, and retryable error classification.
- Record RUNNING status, lease owner, and lease expiration timestamp explicitly.

Checkpoints do not have to store all intermediate data. They only need enough information for a worker to determine which units completed and where to resume. If a step cannot be safely repeated, design an explicit confirmation or business compensation protocol.

## 13. Testing Cancellation and Job Lifecycles

Test two behaviors separately: request-subscription cancellation and business job cancellation commands.

### 13.1. Testing Cleanup When a Subscription Is Cancelled

    AtomicBoolean closed = new AtomicBoolean();

    Mono<String> source = Mono.using(
        () -> new AutoCloseableResource(closed),
        resource -> Mono.<String>never(),
        AutoCloseableResource::close
    );

    StepVerifier.create(source)
        .thenCancel()
        .verify();

    assert closed.get();

The example assumes AutoCloseableResource has a constructor taking a flag and a close() method setting the flag to true. In JUnit tests, use your testing framework's assertion to verify the resource is closed when the subscription is cancelled.

### 13.2. Testing Job Cancellation Commands

For background jobs, tests should:

1. Create a job and verify QUEUED or RUNNING status.
2. Send a cancel command to transition status to CANCEL_REQUESTED.
3. Signal the cancellation token.
4. Verify the worker stops at a safe checkpoint.
5. Verify resources are closed and the final status is CANCELLED.
6. Verify no new work units are accepted once cancellation takes effect.

Also test the case where the HTTP client disconnects after the job is committed: the job continues being processed by the worker and can be queried via its job ID. For requests cancelled before commit, test idempotency/retries so the caller can determine whether the job was accepted.

## 14. Choosing an Approach Based on Requirements

| Situation | Appropriate structure |
|---|---|
| Results needed only while the HTTP response is open | Keep work inside the request's publisher and let cancellation propagate to the source |
| Task must continue after the client leaves | Create a durable job, return a job ID, and hand off to a worker |
| Users may explicitly cancel the task | Use a separate job-cancel command and a cancellation token for the worker |
| Task uses a blocking library | Run on an appropriate scheduler, check interruption support, and add checkpoints |
| Task holds cursors, sessions, or files | Bind resources to the worker's subscription and clean up on complete/error/cancel |
| Task must survive restarts | Persist state, leases, checkpoints, and design retry/idempotency |

No single cancellation mechanism solves every kind of work. Reactive Streams cancellation manages signal emission within a subscription. Job lifecycles manage a business unit of work. The two mechanisms should be connected intentionally rather than conflated.

## 15. Long-Running Task Design Checklist

Before implementing, answer:

1. Does the work belong to the current request, or must it continue after the caller leaves?
2. Who owns the executing subscription, and who is responsible for cancelling it?
3. Should a client disconnect cancel the work or only stop sending the response?
4. Do users have an explicit job-cancel command, and how does the worker receive it?
5. Do the source, driver, and external libraries support cancellation or interruption?
6. How are resources allocated and cleaned up on complete, error, and cancel?
7. If the process stops mid-execution, can the job recover from a checkpoint?
8. Are side effects idempotent or protected against duplicates?
9. Are there metrics for job age, runtime, retry count, and cancellations?
10. Do tests distinguish request cancellation from job cancellation?

By clearly separating request ownership from job ownership, a subscriber can stop waiting without losing accepted business work. Conversely, tasks serving only a response can still stop and release resources when no consumer remains. This is the foundation for safely managing long-running tasks in reactive Java applications.
