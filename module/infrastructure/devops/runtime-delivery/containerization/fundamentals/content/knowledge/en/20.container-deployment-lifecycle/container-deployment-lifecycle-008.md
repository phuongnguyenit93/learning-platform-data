# Graceful Shutdown, Stop Timeouts, and Handling In-Flight Requests

In the chapter **Safe Application Deployment and Update Lifecycle**, stopping a container is an integral part of deployment, version replacement, and maintenance. If a process terminates the instant it receives a signal, in-flight requests can be severed, uncommitted transactions can fail, and already-received messages can be lost or processed twice. Graceful shutdown enables an application to stop accepting new work, finish in-flight work within a bounded window, close resources, and exit before the runtime forcibly kills the process.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on container stop signals, PID 1's role, stop timeouts, draining HTTP requests, handling background jobs, preserving state, and coordinating stop timing with Docker or orchestrators.

After this lesson, learners can:

- Describe the sequence Docker uses to stop a container and when SIGKILL is sent.
- Design handlers for SIGTERM or a configured stop signal.
- Ensure signals reach the application process directly via exec form or an init process.
- Stop accepting new requests and drain in-flight requests.
- Finish, checkpoint, or safely return in-progress jobs to queues.
- Choose a stop timeout matched to drain and cleanup durations.
- Configure STOPSIGNAL, stop_signal, and stop_grace_period.
- Test graceful shutdown under load, during deployments, and on restarts.

## 1. What is graceful shutdown?

Graceful shutdown is the controlled termination of an application. Upon receiving a stop request, the application transitions to stop accepting new work, safely finishes or aborts active tasks, releases resources, and exits within the allotted deadline.

A typical sequence:

1. Receive stop signal.
2. Mark the instance unready to receive new requests.
3. Stop accepting new connections or work.
4. Wait for in-flight requests, transactions, and jobs to finish within a time limit.
5. Cancel or checkpoint work that cannot finish in time.
6. Close connection pools, consumers, files, and other resources.
7. Flush required logs, metrics, and traces.
8. Exit with an appropriate status code.

~~~mermaid
flowchart TD
    STOP["Docker / orchestrator requests stop"] --> SIGNAL["Send stop signal, usually SIGTERM"]
    SIGNAL --> HANDLER["Application receives signal"]
    HANDLER --> UNREADY["Mark not ready"]
    UNREADY --> DRAIN["Stop accepting new requests/jobs"]
    DRAIN --> WAIT["Drain in-flight requests, transactions, and jobs"]
    WAIT --> DONE{"Finished before deadline?"}
    DONE -->|Yes| CLEANUP["Close connections, flush telemetry, cleanup"]
    CLEANUP --> EXIT["Normal exit"]
    DONE -->|No| DEADLINE["Stop timeout reached"]
    DEADLINE --> FORCE["Runtime sends SIGKILL"]
~~~

Graceful shutdown does not mean waiting indefinitely. The workflow always needs a deadline so the system can proceed with rollouts, restarts, or resource reclamation.

## 2. How does Docker stop a container?

With docker stop, Docker sends a stop signal to the container's main process. The default signal is usually SIGTERM unless overridden by the image or container configuration.

After sending the signal, Docker waits for the grace period. If the container has not exited when that period expires, Docker sends SIGKILL to terminate the process.

Example:

~~~bash
docker stop --time 30 api
~~~

This tells Docker to wait up to 30 seconds for container api to stop after the stop signal. When time expires, the runtime forcibly terminates the process with SIGKILL.

On Linux, the default docker stop timeout is typically 10 seconds if unspecified. Platforms and versions may have different defaults; configure it explicitly for workloads needing longer drain windows.

### Distinguishing stop, kill, and restart

| Command | Behavior |
|---|---|
| docker stop | Sends stop signal, waits for timeout, then may send SIGKILL |
| docker kill | Sends SIGKILL immediately by default; another signal can be specified |
| docker restart | Stops then starts the container again using provided or default timeout |
| docker compose stop | Stops service containers respecting stop signal and grace period |
| docker compose down | Stops and removes project containers/networks; volumes stay unless deletion flag is used |

Do not use docker kill as a normal stop procedure when applications need to drain requests or save state. Reserve it for forced termination or testing signal behavior.

## 3. Stop signals: SIGTERM, SIGINT, and STOPSIGNAL

SIGTERM is the standard signal requesting controlled process termination. Applications install handlers to catch it, stop accepting new work, and clean up.

Common signals:

| Signal | Common meaning |
|---|---|
| SIGTERM | Request controlled termination |
| SIGINT | Interrupt process, typically from terminal or interactive setups |
| SIGQUIT | Request exit; some apps use it for special actions like state dumps |
| SIGKILL | Forced termination; processes cannot catch or handle this signal |

A Docker image can declare a stop signal:

~~~dockerfile
STOPSIGNAL SIGTERM
ENTRYPOINT ["/app/server"]
~~~

STOPSIGNAL sets the default signal the runtime sends when stopping containers from that image. It can be overridden at container creation with --stop-signal:

~~~bash
docker run -d \
  --name api \
  --stop-signal SIGQUIT \
  my-api:1.0
~~~

Only pick SIGQUIT or another signal if the application is genuinely designed to treat that signal as a graceful shutdown trigger. Never assume all servers interpret SIGQUIT the same way.

The application must handle the exact signal configured. If an image specifies STOPSIGNAL SIGQUIT but the app has no matching handler, the container may exit abruptly or skip desired cleanup.

## 4. Role of PID 1 in a container

Inside a container, the main process normally holds PID 1 within the container's PID namespace. The runtime sends stop signals to this process.

PID 1 has important traits:

- It must receive and handle signals appropriately for its role.
- It must manage child processes and reap terminated children (zombie reaping).
- If PID 1 is a shell wrapper, the shell must forward signals to the application.
- If the app backgrounds and the shell exits, the container may exit even though the workload is unfinished.

### Using exec form in Dockerfiles

Exec form launches the application directly as the main process:

~~~dockerfile
ENTRYPOINT ["/app/server"]
~~~

With CMD:

~~~dockerfile
CMD ["/app/server", "--port", "8080"]
~~~

Shell form typically runs via a shell, for example:

~~~dockerfile
CMD /app/server --port 8080
~~~

In that case, the shell receives signals first. If the shell does not forward signals properly, the application may never receive SIGTERM.

### When a shell script entrypoint is needed

The script should use exec to replace the shell with the application process:

~~~sh
#!/bin/sh
set -e

prepare_runtime
load_runtime_configuration
exec /app/server
~~~

exec replaces the shell process with the application, allowing the app to receive signals directly as the main process.

If a script must manage multiple child processes, consider a dedicated init process rather than writing an incomplete custom supervisor.

## 5. Using an init process to manage child processes

A container may run an app that spawns multiple child processes. When children exit, PID 1 must reap their exit statuses to prevent zombie processes from accumulating.

Docker supports the --init flag:

~~~bash
docker run -d \
  --init \
  --name worker \
  my-worker:1.0
~~~

Docker runs a tiny init process as PID 1 to handle duties like signal forwarding and reaping child processes. Exact behavior depends on the bundled init implementation.

With Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    init: true
~~~

An init process helps when an app spawns multiple child processes or lacks child reaping. However, it does not replace graceful shutdown handlers inside the app itself. The app must still stop accepting new work and finish active work.

## 6. Graceful shutdown sequence for an HTTP service

For an API server, closing sockets immediately upon SIGTERM drops active requests. Split shutdown into phases:

1. Mark the instance unready (readiness false).
2. Wait for load balancers or service discovery to stop sending new requests.
3. Stop accepting new connections or reject new requests.
4. Allow in-flight requests to finish within the allowed time.
5. Close keep-alive connections and handle streaming/WebSockets per policy.
6. Close dependencies and flush telemetry.
7. Exit before the stop deadline.

### Readiness and healthchecks

Readiness indicates whether an instance should receive new traffic. Liveness generally indicates whether the process is still healthy. These two concepts should not be used interchangeably.

Docker healthchecks only update the container's health status. Standalone Docker Engine does not automatically pull an unhealthy container from a load balancer or restart it solely on healthcheck failure. A proxy, service discovery, orchestrator, or automation must integrate with that signal.

When shutdown starts, the app can:

- Flip its readiness endpoint to unready.
- Stop registering new endpoints in service discovery.
- Close its listener after a brief wait so routing updates propagate.
- Enforce an overall deadline across the entire drain process.

Do not wait too long for load balancer propagation if the stop timeout is insufficient. Drain timings must be designed alongside the routing layer.

## 7. Handling in-flight requests

An in-flight request may:

- Finish quickly in a few milliseconds.
- Wait on a database or external service.
- Upload or download large payloads.
- Maintain a streaming connection.
- Hold a transaction or lock.

Applications should enforce per-request deadlines. When shutdown begins, wait for remaining requests only within a bounded window.

Example policies:

| Request type | Handling |
|---|---|
| Short request | Let finish within drain window |
| Long request with deadline | Wait until deadline; cancel cleanly if exceeded |
| Active upload | Stop accepting new uploads; let current finish or fail per protocol |
| Streaming | Send end signal if protocol supports; close connection before hard deadline |
| WebSocket | Reject new connections and send close frames to active ones if possible |
| Request holding transaction | Complete commit/rollback before closing connection |

Do not keep accepting new requests merely because the listener stays open during shutdown. A request accepted moments before SIGKILL will likely lack time to finish.

### Illustrative Go net/http code

Go provides Shutdown to stop accepting new connections and wait for active requests to finish within a context deadline:

~~~go
ctx, stop := signal.NotifyContext(
    context.Background(),
    syscall.SIGTERM,
    syscall.SIGINT,
)
defer stop()

server := &http.Server{Addr: ":8080", Handler: handler}

go func() {
    if err := server.ListenAndServe(); err != nil &&
        err != http.ErrServerClosed {
        log.Printf("http server error: %v", err)
    }
}()

<-ctx.Done()

shutdownCtx, cancel := context.WithTimeout(
    context.Background(),
    25*time.Second,
)
defer cancel()

if err := server.Shutdown(shutdownCtx); err != nil {
    log.Printf("graceful shutdown deadline reached: %v", err)
    _ = server.Close()
}
~~~

This snippet requires proper imports and startup error handling in real applications. The 25-second timeout is illustrative; it must be shorter than the container stop timeout to leave time for final cleanup.

Shutting down the HTTP server does not automatically stop background goroutines, queue consumers, or tasks outside request handlers. Those components need dedicated shutdown mechanisms.

## 8. Handling transactions and data being written

If requests hold active database transactions, shutdown must not close the connection pool before transactions commit or roll back.

A safe sequence:

1. Stop accepting new transactions.
2. Let active transactions complete within deadline.
3. If deadline expires, trigger cancellation and rollback via database/client mechanisms.
4. Close the connection pool after transactions have finished or been canceled.
5. Flush required application state.

Never assume a process hit by SIGKILL will execute finally blocks, defers, or cleanup handlers. SIGKILL cannot be caught. Critical data must be persisted step-by-step using transactions and proper recovery mechanisms.

For file writes:

- Write to a temporary file then atomically rename when appropriate.
- Flush/fsync when data durability requires it.
- Do not hold critical state solely in memory until the end of a job.
- Use checkpoints so work can resume after a killed process.

## 9. Handling queue consumers and in-progress jobs

Message or job workers require a distinct sequence:

1. Stop polling or fetching new messages.
2. Maintain processing leases (visibility timeouts) for active jobs until completion.
3. Finish work and persist results durably.
4. Ack messages only after results commit per system semantics.
5. If unable to finish before deadline, checkpoint or allow retry/requeue.
6. Close consumer and broker connections.

Never ack a message before business results are durably saved if at-least-once delivery is required. If killed after acking but before committing, the message can vanish from the queue with no persisted result.

Under at-least-once delivery, retries can execute a job multiple times. Handlers should be idempotent or use idempotency keys/unique constraints to avoid duplicate side effects.

### Worker shutdown example

~~~text
on SIGTERM:
    stop_fetching_new_messages()
    set_worker_state("draining")
    wait_until(active_jobs == 0, deadline)

    if active_jobs remain:
        checkpoint_supported_jobs()
        cancel_or_release_remaining_leases()

    close_broker_consumer()
    flush_metrics_and_logs()
    exit
~~~

This pseudocode illustrates the flow. How leases are released, nacked, or requeued depends on the specific message broker and system semantics.

### Visibility timeouts and leases

If a job runs longer than its visibility timeout, the broker may redeliver the message to another worker while the original worker is still running. During shutdown:

- Renew leases while jobs remain active if the broker supports it.
- Stop accepting new jobs before leases expire.
- Enforce idempotency in case jobs are redelivered.
- Never hold leases indefinitely after process death.
- Persist job state so other workers can resume cleanly.

## 10. Stop timeout as a time budget

The stop timeout is the maximum duration the runtime waits for a container to exit on its own after sending the stop signal. It must cover both drain and cleanup phases.

Example budget breakdown:

| Phase | Example duration |
|---|---:|
| Readiness/service discovery propagation | 3 seconds |
| Stop accepting new requests/jobs | 2 seconds |
| Drain in-flight requests and jobs | 20 seconds |
| Close database, broker, and connections | 5 seconds |
| Flush telemetry and final cleanup | 3 seconds |
| Safety buffer | 5 seconds |
| **Recommended total stop timeout** | **38 seconds** |

This is a budgeting example, not a universal default. Real timings must reflect high-percentile latencies, job durations, propagation delays, and dependency behavior.

Key rules:

- The application drain deadline must be shorter than the stop timeout.
- Reserve time for cleanup after requests/jobs stop.
- Do not set infinite stop timeouts that mask hung applications.
- Keep orchestrator, Docker, and automation stop timeouts aligned.
- Leave margin on internal deadlines so processes exit before hard kill.

For example, if Docker waits 45 seconds, the app might allow up to 35 seconds for draining and 5 seconds for cleanup, leaving a 5-second buffer.

## 11. Configuring stop timeout via Docker CLI

When running a container, set the default stop wait time using --stop-timeout:

~~~bash
docker run -d \
  --name api \
  --stop-timeout 45 \
  my-api:1.0
~~~

When stopping, you can pass a timeout on the command:

~~~bash
docker stop --time 45 api
~~~

To specify a custom stop signal:

~~~bash
docker run -d \
  --name api \
  --stop-signal SIGTERM \
  --stop-timeout 45 \
  my-api:1.0
~~~

These flags do not automatically implement graceful shutdown inside the app. The app still needs signal handlers and drain logic.

## 12. Configuring stop timeout in Docker Compose

Compose supports stop_grace_period per service:

~~~yaml
services:
  api:
    image: my-api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s

  worker:
    image: my-worker:1.0
    stop_signal: SIGTERM
    stop_grace_period: 90s
~~~

Here, the API gets 45 seconds to drain; the worker gets 90 seconds because background jobs may run longer. Validate values against actual workloads and deployment platform limits.

Stop a project with an explicit timeout:

~~~bash
docker compose stop --timeout 45
~~~

Or stop and remove containers/networks:

~~~bash
docker compose down --timeout 45
~~~

Do not add volume-deletion flags unless intentional. Graceful shutdown does not require deleting volume data.

## 13. Coordinating with Kubernetes and orchestrators

In orchestrated environments, termination often involves steps beyond sending a signal:

- The workload is marked terminating.
- Endpoint/service routing updates to stop sending new traffic.
- Lifecycle hooks like preStop may run.
- The runtime sends the stop signal to containers.
- The system waits for the termination grace period.
- Once time expires, remaining processes are forcibly killed.

In Kubernetes, terminationGracePeriodSeconds sets the Pod termination time budget. The preStop hook, if configured, runs within this grace period and consumes part of the budget. Afterward, the container receives its termination signal per runtime/image behavior.

Example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      image: example/api:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/app/pre-stop"]
~~~

This Kubernetes example shows how orchestrators add lifecycle hooks. The lesson remains focused on container runtimes; real configurations must follow the orchestration platform in use.

Never assume endpoint removal finishes instantaneously when termination begins. Test routing propagation, readiness, and preStop timing on the actual platform.

### Avoid mis-adding timeouts

If preStop takes 15 seconds and the app needs 30 seconds to drain, terminationGracePeriodSeconds must exceed the sum of both plus a cleanup buffer. Do not set a 30-second grace period expecting both a 15-second preStop and a 30-second drain to have enough time.

## 14. Graceful shutdown during rolling deployments

When replacing application versions, systems typically launch new instances and stop old ones in batches. The goal is maintaining capacity without dropping requests.

A safe rolling replacement:

1. Start new instance.
2. Wait for new instance to be healthy and ready.
3. Begin pulling old instance from traffic.
4. Send stop signal to old instance.
5. Drain in-flight requests and jobs.
6. Verify old instance exited.
7. Proceed to the next replica.

Stopping old instances before new ones are ready risks capacity shortfalls or outages.

For queue workers, ensure remaining consumers can absorb load while a worker drains. Reduce concurrency or pause job dispatch to draining workers where possible.

## 15. Designing deadlines for requests and jobs

The stop timeout is the outer deadline. Each request/job needs an inner deadline smaller than that outer bound.

Example:

| Deadline | Illustrative value |
|---|---:|
| Docker stop timeout | 45 seconds |
| Application shutdown deadline | 38 seconds |
| Request drain deadline | 25 seconds |
| Database cleanup | 5 seconds |
| Telemetry flush | 3 seconds |
| Buffer | 7 seconds |

Propagate deadlines to dependencies whenever possible. If a handler waits indefinitely on a database, the server cannot guarantee timely shutdown.

### Controlled request cancellation

As the deadline approaches:

- Cancel request contexts or cancellation tokens.
- Stop new retries.
- Roll back uncommitted transactions.
- Close streams or return appropriate errors if protocol permits.
- Log canceled requests with sanitized request IDs.

Never let one long request hold the entire container until SIGKILL hits. Enforce request timeouts and execution caps even during normal operation.

## 16. Resources and tasks to close before exiting

Cleanup lists vary by application, but typically include:

- HTTP listeners and connections.
- Database connection pools.
- Message broker consumers and producers.
- File handles and temporary files.
- Background workers and schedulers.
- Distributed locks or leases.
- Telemetry exporters, log buffers, and trace processors.
- Caches or state needing flushing.
- Dependency sockets.

Closing order matters. Do not close the database pool while active requests still need to commit transactions. Do not stop telemetry exporters before final logs are written.

A common order:

1. Stop accepting new work.
2. Wait for active requests/jobs.
3. Complete transactions and persist state.
4. Stop background workers.
5. Close dependency clients and connection pools.
6. Flush telemetry.
7. Exit process.

## 17. Handling deadline expiration

Not all work can finish before stop timeout. Applications must define behavior for remaining work:

- Short requests: cancel and return error or let clients retry.
- Transactions: roll back if uncommitted.
- Checkpointable jobs: save checkpoint so another worker can resume.
- Unacked messages: allow broker redelivery per semantics.
- Non-retryable jobs: record manual-intervention status or route to dead-letter queue per policy.
- Files being written: use temp files and atomic publish where suitable.

Never mark a job complete before results are durably persisted. Never delete messages or release locks before processing state is consistent.

If the app cannot finish in time, it should exit at its internal deadline and let recovery mechanisms resume. The runtime may eventually send SIGKILL; design assuming cleanup handlers might not run.

## 18. Measuring shutdown duration

To tune timeouts, measure:

- Time from receiving SIGTERM to readiness becoming false.
- Time until load balancers stop sending traffic.
- Time for in-flight requests to finish.
- Time for active jobs to finish or checkpoint.
- Time to close dependencies.
- Time to flush logs/metrics/traces.
- Rate of shutdowns hitting the deadline.

Record histograms or metrics:

| Metric | Purpose |
|---|---|
| shutdown_duration_seconds | Total time from signal to exit |
| shutdown_inflight_requests | Active requests when shutdown started |
| shutdown_inflight_jobs | Running jobs at shutdown start |
| shutdown_forced_cancellations_total | Requests/jobs canceled by deadline |
| shutdown_timeout_total | Shutdowns failing to finish before stop timeout |
| shutdown_cleanup_errors_total | Errors closing dependencies or flushing |

Metrics must exclude payloads, tokens, or personal data. Use low-cardinality labels like service and outcome—never attach request IDs as labels.

## 19. Testing graceful shutdown

Do not just verify the container exits. Verify in-flight requests and jobs are handled properly.

### Testing active HTTP requests

1. Create a test endpoint that takes several seconds to process.
2. Send a request and wait for processing to begin.
3. Run docker stop with a generous timeout.
4. Observe the server stop accepting new requests.
5. Verify the active request completes or cancels per policy.
6. Verify the process exits before the deadline.
7. Check logs for abandoned transactions or cleanup errors.

### Testing background jobs

1. Enqueue a long-running test job.
2. Wait for the worker to pick it up.
3. Send SIGTERM or docker stop.
4. Verify the worker stops fetching new jobs.
5. Verify the current job finishes or checkpoints/requeues per semantics.
6. Start a new worker and verify the job is not lost.
7. Verify idempotency if the job is redelivered.

### Testing timeout expiration

Run a request/job intentionally longer than the grace period in a test environment. Verify:

- The runtime sends SIGKILL after timeout.
- The app does not falsely record incomplete work as successful.
- The job can be retried or recovered.
- Persistent data is not corrupted.

This is a vital test because graceful shutdown must remain safe even when not all work can complete.

## 20. Docker Compose example for API and worker

Illustrative configuration:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped

  worker:
    image: example/worker:1.4.2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 90s
    restart: unless-stopped
~~~

The API has 45 seconds to stop receiving traffic, drain requests, and clean up. The worker has 90 seconds to stop pulling messages and finish its active job. Both values are examples and must be measured per workload.

Inside the apps:

- API readiness switches false immediately upon shutdown start.
- API stops accepting new requests and drains active ones.
- Worker stops polling, completes active jobs, and acks after commit.
- Both close connection pools and flush telemetry.

Compose only configures runtime behavior. Drain logic must reside inside the application or an appropriately designed init/supervisor.

## 21. Diagnosing non-graceful shutdowns

Common symptoms:

| Symptom | Possible cause | Check |
|---|---|---|
| Container exits almost immediately on stop | App ignores signal or default signal kills process | Stop signal, handlers, and logs |
| Container always waits for timeout then gets killed | Requests/jobs fail to drain or cleanup hangs | Shutdown duration, inflight work, dependencies |
| Exit code 137 after deploy | Timeout expired and runtime sent SIGKILL, or another SIGKILL source | OOMKilled, stop events, kernel logs, deploy timeline |
| Active requests get reset | Listener closed immediately or process killed before drain | Request lifecycle and proxy behavior |
| Duplicate message processing | Worker died before ack or job non-idempotent | Queue visibility, ack timing, and job state |
| Zombie processes increase | PID 1 fails to reap children | Process tree and init configuration |
| Final logs lost | Buffers not flushed before exit | Logger flush/close and telemetry timeouts |

### Inspecting the container

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
docker logs --since 10m --timestamps CONTAINER
docker events --since 10m --filter container=CONTAINER
~~~

Correlate timestamps across signals, shutdown-start logs, request/job draining, cleanup, and container exit. If only an exit code appears with no logs, check logging drivers and buffer flushing.

## 22. Common design mistakes

**Using shell form without forwarding signals.** Apps miss SIGTERM or receive it too late. Use exec form or exec in wrappers.

**Setting timeouts too short.** Valid requests get cut off prematurely. Measure drain durations and add timeout margins.

**Setting overly long timeouts to mask hung apps.** Slows rollouts and stalls node reclamation. Use finite internal deadlines and suitable outer timeouts.

**Closing listeners without draining requests.** Active connections get dropped abruptly. Track in-flight requests and wait within deadlines.

**Failing to stop queue polling.** Workers keep grabbing jobs during shutdown, creating more unfinished work.

**Acking messages before committing results.** If killed after ack, jobs can vanish. Commit durably before acking per broker semantics.

**Cleaning up everything concurrently.** Closing database pools before requests finish breaks transactions. Order shutdown by dependency.

**Assuming SIGKILL runs cleanup handlers.** SIGKILL cannot be caught. Persist critical state continuously during processing.

**Treating healthchecks as automatic readiness.** Docker health status alone does not pull endpoints from load balancers. Integrate routing or orchestrators.

**Not testing timeout expiration.** Systems can lose jobs or data when the graceful path fails. Always test forced termination.

## 23. Guided exercise: stopping an API with active requests

Suppose a payment API handles requests lasting 10 to 20 seconds. During deployment, old containers must stop without dropping transactions.

### Step 1: Set deadlines

Choose a 45-second stop timeout. Allocate up to 5 seconds for routing propagation, 25 seconds for request draining, 8 seconds for cleanup, and a 7-second buffer.

### Step 2: Configure Compose

~~~yaml
services:
  api:
    image: example/payment-api:2.1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
~~~

### Step 3: Implement the signal handler

Upon SIGTERM:

- Set readiness false.
- Stop accepting new requests.
- Wait for in-flight requests up to the internal deadline.
- Commit or roll back transactions based on business outcome.
- Close the database pool.
- Flush logs and metrics.
- Exit before 45 seconds elapse.

### Step 4: Run a test request

Send a simulated 15-second request, wait for processing to begin, then run:

~~~bash
docker compose stop --timeout 45 api
~~~

### Step 5: Verify results

Confirm:

- The active request completed with a valid result.
- No transactions were left inconsistent.
- Readiness switched false before stopping traffic intake.
- The container exited before the stop timeout.
- The exit code shows no unexpected forced kill.
- Logs captured all shutdown phases.

### Step 6: Test a request exceeding deadline

Send a test request lasting longer than the deadline. Confirm the app cancels the request per policy, rolls back uncommitted transactions, and still exits within the stop timeout.

Do not use real payment data in labs. Use test environments and simulated transactions.

## 24. Guided exercise: stopping a worker with an active job

Suppose a worker handles messages taking up to 60 seconds. The worker gets a 90-second stop grace period.

### Step 1: Configure the service

~~~yaml
services:
  worker:
    image: example/order-worker:2.1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 90s
    restart: unless-stopped
~~~

### Step 2: Build the shutdown handler

- Stop polling new messages immediately on signal.
- Continue active job processing within limits.
- Renew leases if needed and supported by the broker.
- Persist results durably before acking.
- If deadline nears, checkpoint or release/requeue the job per semantics.
- Close consumers and connections.

### Step 3: Test

Enqueue a 60-second simulated job and issue docker stop after the worker picks it up. Confirm the job finishes and is acked only after commit.

### Step 4: Test worker kill

Use docker kill in the lab to simulate forced termination. Confirm the message is redelivered or recovered from checkpoint and re-execution causes no duplicate side effects.

## 25. Knowledge check

Explain or execute the following scenarios:

1. Which signal does docker stop send by default, and what happens when the timeout expires?
2. Distinguish docker stop from docker kill.
3. Why can Dockerfile shell form prevent an application from receiving SIGTERM?
4. When should you use init: true or docker run --init?
5. Why should readiness turn false before draining requests?
6. Does an unhealthy Docker healthcheck automatically remove a container from a load balancer?
7. A request holds a database transaction when SIGTERM arrives. When should the connection pool close?
8. Why should a worker stop polling before finishing its active job?
9. Under at-least-once delivery, how do you prevent job retries from causing duplicate side effects?
10. How do you budget a stop timeout covering routing propagation, request draining, and cleanup?
11. Why does a Kubernetes preStop hook consume part of the termination grace period?
12. Does exit code 137 after docker stop prove an OOM occurred?
13. What must you test when requests/jobs exceed the graceful shutdown deadline?
14. Why should you never rely solely on cleanup handlers to preserve data when a process might receive SIGKILL?

## 26. Key takeaways

- Graceful shutdown means stopping new work intake, draining active work, cleaning up, and exiting within a finite deadline.
- docker stop sends a stop signal (typically SIGTERM) and waits for a timeout before sending SIGKILL.
- STOPSIGNAL and --stop-signal set the stop signal; applications must implement matching handlers.
- PID 1 must receive signals properly; use exec form or exec in entrypoints to hand control to the app.
- Init processes assist with signal forwarding and child reaping, but do not replace drain logic.
- APIs need readiness false, stopped connection acceptance, and bounded in-flight request waits.
- Workers need stopped polling, job completion/checkpointing, and acking only after durable persistence.
- Stop timeouts must exceed total routing, drain, and cleanup durations plus a buffer.
- Compose uses stop_grace_period and stop_signal; orchestrators may add lifecycle hooks and separate grace periods.
- SIGKILL cannot be caught or handled; critical state must be persisted during processing.
- Test both graceful paths and forced termination to guarantee requests, transactions, and jobs recover safely.
