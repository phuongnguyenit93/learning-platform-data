# Graceful Shutdown While Provisioning Operations Are Running

A service broker may be processing multiple provision, update, bind, or deprovision requests when a new application version needs to be deployed, scaled down, or stopped due to an infrastructure incident. If the process is terminated abruptly, in-flight requests can lose responses, workers can abandon mid-flight provider calls, and database state may fail to reflect real resources.

Graceful shutdown lets the broker stop accepting new work, finish or hand off in-flight work, close connections in proper order, and allow new instances to keep serving. With SPRING_CLOUD_SERVICE_BROKER, distinguish two concerns: draining open HTTP requests and draining accepted asynchronous operations. An HTTP request can finish in seconds, whereas creating a database at a provider can take minutes. Stopping the web server gracefully does not automatically preserve worker operations.

## 1. Why Graceful Shutdown Is Needed

A broker typically runs multiple replicas behind a load balancer or in Kubernetes/Cloud Foundry. When deploying a new version, the platform may replace one replica while others keep serving. The stopping replica must leave the traffic pool and hand off work it currently owns.

If the process is killed immediately:

- The platform may receive a timeout even though the provider created the resource successfully.
- The broker may have sent a command to the provider without persisting the provider resource ID or job ID.
- A worker may still hold a lease, leaving the operation stuck until the lease expires.
- Messages can be lost if queue acknowledgement happens before the result is durably persisted.
- The database connection pool closes while transactions or callbacks are still using it.
- Another replica may receive a retry and create duplicate resources if the operation is not idempotent.
- The platform may continue routing calls to a shutting-down replica if readiness/routing has not converged yet.

Graceful shutdown cannot turn a non-rollbackable provider call into an atomic transaction. The goal is to keep operation state durable, avoid accepting new work while exiting, and ensure unfinished work can be resumed by another replica.

## 2. Distinguishing HTTP Requests and Background Operations

This is the most important boundary when designing shutdown for a broker.

| Work Type | Typical Duration | How to Preserve on Shutdown |
|---|---|---|
| GET catalog | Short | Finish in-flight requests or close connections |
| Synchronous provision request | Can be long | Drain within bounds; if unable to finish, rely on recovery/idempotency |
| Provision request returning 202 | Short over HTTP; long operation in background | Persist operation durably before responding; another worker can take over |
| Poll provider job | Short per call | Persist provider job ID, status, and next_poll_at |
| Async update/deprovision | Can take several minutes | Persist state, lease, and checkpoints; another replica continues |
| Queue consumer | Continuous | Stop consuming new messages; finish or return unfinished messages to the queue |

When the broker returns HTTP 202 Accepted, the platform has received the operation ID and will poll last_operation later. The HTTP request finishing does not mean the operation is done. The operation must be persisted in the database or durable store before returning 202.

Do not hold an HTTP request open for the entire provider creation time if the OSB request accepted asynchronous processing. Separate operation intake from worker execution.

## 3. Overall Shutdown Sequence

A safe shutdown workflow can follow these steps:

1. Receive a stop signal or drain command from the deployment platform.
2. Mark the replica as DRAINING.
3. Transition readiness to unready so the load balancer stops routing new traffic.
4. Reject new mutation requests cleanly if they still arrive while routing converges.
5. Let already-accepted HTTP requests complete within the allowed deadline.
6. Stop schedulers/pollers and stop claiming new operations.
7. Wait for running workers to reach a safe checkpoint or save progress and release leases.
8. Return unprocessed messages to the queue or let visibility timeouts/leases expire per design.
9. Close provider, queue, and database connections in dependency order.
10. Exit the process before the termination grace period expires.

~~~mermaid
flowchart TD
    A[Receive SIGTERM or drain command] --> B[Mark replica DRAINING]
    B --> C[Readiness = DOWN]
    C --> D[Stop accepting new mutations]
    D --> E[Drain in-flight HTTP requests]
    E --> F[Stop claiming new operations and messages]
    F --> G[Finish or checkpoint running workers]
    G --> H[Release leases / requeue unprocessed messages]
    H --> I[Close provider, queue, and database clients]
    I --> J[Process exits before deadline]
~~~

Exact ordering depends on the architecture. For example, if workers need the database to checkpoint, do not close the connection pool before workers finish handing off.

## 4. DRAINING State and Admission Control

Switching readiness to DOWN alone may not be enough. Load balancers and service discovery take time to propagate; during that window, the replica may still receive new requests. The broker should keep an internal lifecycle flag indicating the replica has begun draining.

A simple state model:

| State | Readiness | New Requests | Worker Claiming |
|---|---|---|---|
| STARTING | DOWN | Not accepting | No |
| READY | UP | Accepting per policy | Yes |
| DRAINING | DOWN | Reject new mutations or allow selected requests only | Do not claim new work |
| STOPPED | DOWN | Not accepting | No |

During DRAINING, decide explicitly which endpoints remain active. You can continue serving health/liveness, metrics, and safe read-only GETs. State-mutating actions like provision, update, bind, unbind, and deprovision should be routed to another replica or return an appropriate transient error if they arrive after drain begins.

If a request is rejected because the replica is draining, return a transient status such as 503 Service Unavailable without triggering side effects. Never return 202 unless the operation has been durably persisted. The platform can retry the request against another replica; handlers and persistence must therefore remain idempotent.

## 5. Graceful Shutdown in Spring Boot

Spring Boot supports graceful shutdown for embedded web servers. When enabled, the server stops accepting new requests at the connector level and gives active requests time to finish up to the lifecycle phase timeout.

Example configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
~~~

The 45-second value is only an example. Choose the timeout based on real drain duration and the platform's termination grace period. If using an older Spring Boot version or a different server/container, verify support and behavior for your exact runtime.

Web server graceful shutdown only manages open HTTP requests. It does not automatically know which provision operations were recorded, which workers hold leases, or which queue messages must be returned. The worker lifecycle must be designed explicitly.

## 6. Readiness and Liveness in Spring Boot Actuator

Readiness answers: should this replica receive new business traffic? Liveness answers: is the process still alive and not stuck to the point of needing a restart?

When draining begins:

- Readiness must transition DOWN so the replica is removed from traffic.
- Liveness usually remains UP during draining; if liveness immediately transitions DOWN, the orchestrator may restart/kill the process before draining finishes.
- Once shutdown completes, the process exits normally.

Spring Boot Actuator can expose readiness/liveness health groups when probe support is enabled. Example:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

The application can wire the DRAINING state into a readiness indicator or health contributor. Ensure health endpoints are exposed and probe paths match the platform. Do not tie readiness to a temporarily failing provider API if doing so pulls every replica out of traffic even when the broker can still serve other requests.

## 7. Managing Workers with an Explicit Lifecycle

Workers handling async operations should have a lifecycle independent of the HTTP server. When shutdown begins, workers must:

- Stop accepting new operations.
- Stop polling or claiming new queue messages.
- Allow running operations to reach a safe checkpoint.
- Persist current state and next action.
- Release time-bounded leases or locks.
- Never acknowledge messages before results are durably persisted.
- Close provider clients once no active requests remain.

Spring SmartLifecycle can coordinate starting and stopping components by phase. Illustrative example:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public class OperationWorkerLifecycle implements SmartLifecycle {

    private final AtomicBoolean running = new AtomicBoolean(false);
    private final OperationWorker worker;

    public OperationWorkerLifecycle(OperationWorker worker) {
        this.worker = worker;
    }

    @Override
    public void start() {
        if (running.compareAndSet(false, true)) {
            worker.startClaiming();
        }
    }

    @Override
    public void stop(Runnable callback) {
        running.set(false);
        worker.stopClaimingAndDrain()
                .doFinally(signal -> callback.run())
                .subscribe();
    }

    @Override
    public void stop() {
        running.set(false);
        worker.stopClaiming();
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
~~~

This is a skeleton illustrating lifecycle callbacks, not a complete production worker. Real implementations need drain timeouts, error handling, limits on active operations, and guarantees that the callback is invoked only after the worker hands off or finishes. Never call subscribe arbitrarily unless the worker explicitly manages subscriptions and cancellation.

## 8. Stop Accepting New Work Before Waiting on Old Work

A common mistake is waiting for an executor to finish while a scheduler keeps submitting new jobs into it. Shutdown may then never finish.

Separate two actions:

1. Stop intake: stop schedulers, queue listeners, or pollers creating new work.
2. Drain active work: wait for already-claimed operations to complete or checkpoint.

Pseudocode example:

~~~java
public Mono<Void> stopClaimingAndDrain() {
    acceptingNewJobs.set(false);
    scheduler.pause();
    queueConsumer.pause();

    return activeOperations.awaitCheckpointOrCompletion(drainTimeout)
            .then(leaseManager.releaseOwnedLeases())
            .then(queueConsumer.stop());
}
~~~

If workers handle multiple job types, you can stop claiming in order: mutation jobs first and reconciliation jobs after, or vice versa depending on policy. Do not abandon critical repair/reconciliation jobs while they are handling a resource in an indeterminate state.

## 9. Operation State Must Be Persisted Before Calling the Provider

An async operation needs a durable record before the broker returns 202. Example:

~~~text
operation_id
service_instance_id
operation_type
state = ACCEPTED
request_fingerprint
provider_job_id = null
attempt_count = 0
next_attempt_at
lease_owner = null
lease_until = null
created_at
updated_at
~~~

When a worker claims the operation, it updates the lease and execution state. When the provider returns a job ID, the broker persists the job ID immediately. When the provider finishes, the broker verifies the resource and transitions state to terminal.

If the process stops, another replica reads this record and resumes. Never store operation state solely in memory, local queues, or Reactor Context, as that data is lost when the process exits.

## 10. Checkpoints and Operation Handoff

A checkpoint is a point where a worker has persisted enough information for another worker to resume without guessing whether the previous step succeeded.

Example provision workflow:

| Step | Data to Persist Before Handoff Is Possible |
|---|---|
| Request accepted | broker operation ID, fingerprint, instance ID, normalized parameters |
| Provider command sent | idempotency key, provider account/region, request reference if available |
| Provider accepted job | provider job ID and provider status |
| Provider created resource | provider resource ID, metadata, and version |
| Resource ready | observed state, endpoint/reference to return to platform |
| Completed | terminal state, safe description, completed_at |

If shutdown happens between two checkpoints, the new worker must determine which step completed. For example, if the provider created the database but the broker did not persist the response, the worker must query the provider using the idempotency key or broker tag before sending a create command again.

Checkpoints do not need to store entire provider responses. Persist only the business data needed to continue and audit, while filtering out secrets.

## 11. Leases, Locks, and Preventing Two Workers from Processing Together

In a multi-replica environment, a running operation may be leased by worker A. When A shuts down, worker B should claim it only after A releases the lease or the lease expires.

A lease can include:

- operation ID.
- worker/replica ID.
- lease expiry time.
- optimistic version.
- heartbeat/last renewed time.

Rules:

- Leases are time-bounded; never use permanent locks.
- Workers renew leases while still active and holding ownership.
- Workers update operations only if the lease owner and version still match.
- On shutdown, workers release leases after checkpointing.
- If a process is killed with kill -9, the lease expires naturally so another worker can take over.
- New workers must check provider state before repeating side effects.

Do not release a lease immediately upon receiving SIGTERM if the worker is still calling the provider and has not saved the outcome. Doing so can cause a new replica to execute the same operation concurrently.

## 12. Queue Consumers and Message Acknowledgement

If the broker uses RabbitMQ, Kafka, or another queue, define clearly when messages are acknowledged or offsets are committed.

General principles:

- Acknowledge only after operation state or checkpoints are durably persisted.
- On shutdown, pause intake before waiting on in-flight messages.
- Unstarted messages can be returned to the queue or left with uncommitted offsets.
- In-flight messages must finish checkpointing or be redelivered after timeout.
- Consumers must be idempotent because redelivery is normal behavior.
- Dead-letter queues must retain failed messages that exceed retry policy.

With Kafka, committing offsets and writing database results hit two separate systems unless special transactions/integrations are used. Design an inbox/deduplication mechanism to reprocess messages safely. With RabbitMQ, manual acknowledgements and requeuing assist handoff, though redelivery still requires idempotent handlers.

Do not use an in-memory queue as the sole store for operations. When a pod is deleted, all unpersisted tasks are lost.

## 13. Handling In-Flight Synchronous Requests on Shutdown

A synchronous provision request may be waiting on a provider when SIGTERM arrives. Three options exist:

1. Wait for the request to finish within the shutdown timeout.
2. If the request can transition to async under an agreed contract, persist the operation and return the appropriate response before draining; you cannot unilaterally alter semantics after a request started if the platform does not support it.
3. If it cannot finish before the deadline, close connections cleanly and rely on idempotency/reconciliation when the platform retries.

Never return success just to wrap up a request quickly if the provider has not finished. Nor should you keep the process alive indefinitely for a hung provider call.

Set provider HTTP client timeouts shorter than the remaining drain window, use proper cancellation, and save an indeterminate state if it is unknown whether the provider executed side effects.

## 14. Timeouts and Shutdown Ordering

Total shutdown time must be partitioned into a budget:

| Phase | Example Budget |
|---|---|
| Mark DRAINING and update readiness | 3 seconds |
| Wait for routing/load balancer to drain replica | 5 seconds |
| Drain HTTP requests | 15 seconds |
| Worker checkpointing and lease release | 20 seconds |
| Close queue/provider/database clients | 5 seconds |
| Buffer | 7 seconds |
| Example total | 55 seconds |

Numbers are illustrative. Actual durations must align with provider timeouts, open request counts, and the platform's termination grace period. When individual phases have their own timeouts, their sum must stay below the process termination limit.

Closing the database pool too early prevents workers from checkpointing. Closing provider clients before running requests finish can leave indeterminate state. Define an explicit dependency graph and component stop order rather than relying on arbitrary shutdown ordering.

## 15. Kubernetes Configuration for Graceful Termination

Kubernetes sends SIGTERM to the container process when a Pod terminates, then waits up to terminationGracePeriodSeconds before force-killing it. A preStop hook, if configured, runs within that grace period and finishes before SIGTERM is sent. Thus, hook duration also consumes the shutdown budget.

Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: broker
          image: example/service-broker:1.4.0
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              httpGet:
                path: /internal/lifecycle/drain
                port: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
~~~

This is an illustrative configuration. The drain endpoint must be protected so only kubelet or an administrative network can invoke it. When using an HTTP preStop hook, the application should immediately mark DRAINING upon receiving the request and return once that state is active; do not wait for long-running provider operations inside the hook.

terminationGracePeriodSeconds must exceed the sum of preStop and shutdown phases. If the grace period expires, kubelet can send SIGKILL and the process loses its chance to run cleanup.

## 16. Readiness Propagation and Pod Termination

When a Pod begins terminating, Kubernetes updates EndpointSlices and proxies/load balancers gradually stop routing new traffic to that endpoint. Updates are not guaranteed to be instantaneous across every component.

Therefore:

- Mark readiness DOWN before starting a long drain.
- Use preStop if helpful to trigger draining early.
- In-application admission control is still needed to cover the window before routing converges.
- Do not turn off liveness immediately when draining begins.
- Configure maxUnavailable and maxSurge appropriately in rolling updates so enough replicas remain serving.
- Do not tie readiness to worker backlog equaling 0 if the backlog cannot drain completely during a rollout; distinguish readiness for new requests from having background operations remaining.

## 17. Deploying on Cloud Foundry

On Cloud Foundry, applications run inside Diego-managed containers. During deploys, restarts, or scale-downs, the platform replaces or stops instances per the foundation's lifecycle. Exact stop timeouts and route draining behavior depend on foundation configuration and version.

The broker should:

- Enable Spring Boot embedded server graceful shutdown.
- Maintain readiness/admission state if integrated with compatible health checks or routers.
- Never rely on local disk or memory to hold operations.
- Persist provider job IDs and operation state in a shared database.
- Use queues/leases so new replicas take over jobs.
- Verify the actual foundation's stop timeout and route-draining behavior.
- Execute rolling updates with sufficient capacity so remaining replicas keep serving requests.

Do not assume Cloud Foundry automatically waits for every provider operation to finish before stopping an app. An accepted operation must be resumable from the state store even after the old process has exited.

## 18. Preventing Concurrent Deployments from Losing Operations

During a rolling deployment, old and new replicas may run concurrently. Both must read and write compatible schemas and operation formats throughout the transition window.

Requirements:

- Backward-compatible schema migrations during the rollout window.
- Versioned or backward-compatible message payloads.
- New workers able to read operations created by the old version.
- Old workers not overwriting new fields or states they do not understand.
- Feature flags not changing semantics incompatibly across running replicas.
- Leases/optimistic locking protecting concurrent updates.
- No destructive migrations while old replicas are still active.

When changing the operation state machine, use expand-migrate-contract: add new fields, deploy code reading both formats, backfill, switch producers/consumers, and only drop old fields in a subsequent release.

## 19. Idempotency and Crash Recovery

Graceful shutdown lowers the probability of lost work, but it cannot eliminate crashes, node failures, or SIGKILL. Every critical operation therefore still requires idempotency.

A provision request should have a stable fingerprint computed from instance ID, service ID, plan ID, and canonicalized parameters. On retry:

- If the operation already succeeded, return the persisted result per the OSB contract.
- If the operation is still running, return the same operation ID.
- If the provider accepted the job before the broker saved the job ID, look it up by idempotency key or broker tag before resending.
- If state is indeterminate, move to RECONCILING rather than immediately creating a new resource.

Never generate a new idempotency key on every worker restart. Keys must be bound to the business operation, not to a process or attempt.

## 20. Shutdown During Deprovision or Unbind

Provision is not the only flow that needs protection. Deprovision and unbind also carry critical side effects:

- Unbind may be revoking a database user or token.
- Deprovision may be deleting a database, network, or backup policy.
- If the process stops mid-way, the broker needs to know which resources were deleted and which steps remain.

Workers must checkpoint step by step or use a provider operation ID to resume polling. Never mark a binding REVOKED or an instance DEPROVISIONED before the provider confirms or reconciliation proves the outcome.

If shutdown happens after the provider deleted the resource but before the broker committed, the new worker must query resource/job state. DELETE handling must be idempotent so a subsequent run does not fail fatally when the resource is already gone.

## 21. Example Admission Gate in Spring

A simple gate can block new mutations while the application is draining:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class BrokerAdmissionGate {

    private final AtomicBoolean draining = new AtomicBoolean(false);

    public void beginDrain() {
        draining.set(true);
    }

    public void requireAcceptingMutations() {
        if (draining.get()) {
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Broker instance is draining");
        }
    }

    public boolean isDraining() {
        return draining.get();
    }
}
~~~

The gate should be called at the mutation request boundary before triggering side effects. On a reactive stack, never block the event loop. If there are multiple endpoint groups, block only mutations; health, metrics, and protected operational endpoints can stay available during drain.

In a multi-replica environment, this gate applies only to a single process. It does not replace idempotency, database locks, or cluster-wide admission control.

## 22. Example Checking That Operation Workers Have Drained

Workers can track claimed operations and wait for them to reach a checkpoint:

~~~java
public interface ActiveOperationRegistry {
    int activeCount();

    Mono<Void> awaitSafeCheckpoint(Duration timeout);
}

public Mono<Void> drainWorker() {
    stopClaimingNewOperations();
    pausePollers();

    return activeOperationRegistry.awaitSafeCheckpoint(Duration.ofSeconds(20))
            .onErrorResume(TimeoutException.class, error ->
                    checkpointAndReleaseLeases());
}
~~~

This is pseudocode. On timeout, release a lease only after persisting a checkpoint and ensuring the old worker cannot continue causing side effects. If safety cannot be confirmed, let the lease expire naturally and allow a new worker to claim only after expiration. Never forcefully clear a lease while a provider request might still finish in the old process.

## 23. Handling Timeouts When Shutdown Lacks Enough Time

A provider call can outlast the termination grace period. You cannot guarantee a process waits forever. Design timeouts and recovery:

- Set bounded provider HTTP timeouts.
- Use provider async jobs when supported by the API.
- Persist the operation and provider reference before long waits.
- Use cancellation when supported by the client, without assuming cancelling an HTTP request cancels side effects at the provider.
- On timeout, persist state UNKNOWN or RECONCILING.
- Release the lease only after saving the indeterminate state and ensuring the old worker can no longer update.
- Have a new replica query the provider to determine the outcome.
- Raise an alert if an operation cannot be reconciled.

Once the provider has accepted a command, closing the socket does not mean the command was cancelled. The broker must treat the outcome as unknown until the provider confirms.

## 24. Observing Graceful Shutdown

Logs and metrics should show which stage a replica is in:

- Timestamp when SIGTERM or drain request was received.
- Timestamp when readiness transitioned DOWN.
- Number of open HTTP requests.
- Number of active worker operations.
- Number of unprocessed messages and queue lag.
- Number of leases owned by the replica.
- Number of operations checkpointed, lease-released, or hitting drain timeout.
- Time taken to close provider/database clients.
- Exit code and actual shutdown duration.

Suggested metrics:

| Metric | Meaning |
|---|---|
| broker_shutdown_total | Shutdown count by outcome |
| broker_shutdown_duration_seconds | Time spent draining and closing the process |
| broker_inflight_http_requests | Currently open requests |
| broker_active_operations | Operations currently being processed by workers |
| broker_owned_leases | Leases currently held by the replica |
| broker_operation_recovery_total | Operations taken over by a new replica |
| broker_shutdown_forced_total | Count of forced kills or drain timeouts |

Do not put tenant IDs, instance IDs, or secrets into metric labels for cardinality and security reasons. Use correlation IDs in controlled logs to trace individual operations.

## 25. Testing Graceful Shutdown

Tests should prove a replica can stop without losing operations:

| Scenario | Expected Outcome |
|---|---|
| Shutdown with no active requests | Readiness DOWN, process exits cleanly |
| Shutdown while GET catalog is open | Request completes within timeout |
| Shutdown when a new mutation arrives after DRAINING | Request triggers no side effects and shifts to another replica/retry |
| Shutdown while async provision is running | Operation record persists and a new replica resumes |
| Shutdown while a provider call is waiting | Outcome is checkpointed or transitions to RECONCILING |
| Shutdown while worker holds a lease | Lease is safely released or expires |
| Shutdown with unstarted queue messages | Messages remain available for reprocessing |
| Shutdown while processing a message | No lost messages; redelivery produces no duplicate side effects |
| SIGKILL before drain completes | Lease expiry and idempotency recover the operation |
| Multi-replica rolling deployment | New replicas read operations created by old replicas |
| Shutdown during unbind/deprovision | Provider state is reconciled; no false completion reported |
| Termination grace period expires | Metrics/alerts fire and a recovery path exists for unfinished operations |

Use integration tests with Testcontainers for databases/queues, provider stubs capable of delaying responses, and process lifecycle tests. To test real SIGTERM delivery, run the application inside a test container, send a stop signal, and verify that the database/queue still holds complete operation state.

## 26. Deployment Checklist

- [ ] Enable graceful shutdown on the embedded server and set an appropriate timeout.
- [ ] Readiness transitions DOWN when drain starts; liveness is not turned off prematurely.
- [ ] An admission gate rejects new mutations on a draining replica.
- [ ] Async operations are persisted before returning 202.
- [ ] Workers stop claiming new jobs before draining active jobs.
- [ ] Checkpoints, lease expiration, and optimistic locking are in place.
- [ ] Queue consumers pause intake and acknowledge only after persisting results.
- [ ] Provider client timeouts are shorter than the remaining shutdown budget.
- [ ] Never assume closing an HTTP connection cancels provider side effects.
- [ ] Database/secret/queue clients close only after workers finish handing off.
- [ ] Kubernetes terminationGracePeriodSeconds exceeds preStop plus shutdown phases.
- [ ] Cloud Foundry stop/routing behavior is verified on the actual foundation.
- [ ] Schemas and messages stay compatible across rolling deployments.
- [ ] Metrics exist for in-flight requests, active operations, leases, and forced shutdowns.
- [ ] Tested restarts, SIGTERM, SIGKILL, provider timeouts, and redelivery.

## 27. Implementation Sequence for a Service Broker

When building graceful shutdown for SPRING_CLOUD_SERVICE_BROKER, you can follow this order:

1. Separate the HTTP request lifecycle from the operation worker lifecycle.
2. Ensure async provision/update/deprovision records are durably persisted before returning 202.
3. Add the DRAINING state, readiness indicator, and admission gate.
4. Enable Spring Boot graceful shutdown and configure timeouts per your real budget.
5. Design worker stop-intake, checkpointing, lease release, and queue acknowledgement.
6. Ensure provider calls have timeouts, idempotency keys, and indeterminate-outcome recovery.
7. Configure Kubernetes preStop/termination grace periods or verify Cloud Foundry stop behavior.
8. Verify schema/message compatibility across rolling deployments.
9. Add metrics/logs and alerts for drain timeouts, forced kills, and operation recovery.
10. Rehearse shutdown while provision, update, unbind, and deprovision are running.

Graceful shutdown is only safe when the broker can step out of traffic without dropping business state. Spring Boot drains HTTP requests; readiness and admission control block new work; operation stores, worker leases, checkpoints, and idempotency let another replica resume accepted work. Combining these mechanisms ensures deployments and scale-downs do not turn an active provisioning action into an orphaned resource or a stuck operation.
