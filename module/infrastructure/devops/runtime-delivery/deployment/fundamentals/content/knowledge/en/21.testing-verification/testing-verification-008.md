# Testing Shutdown, Replacement, and Rollback

A deployment does not end the moment the new version is created. Old instances must leave the system in a controlled manner, in-flight requests must finish or be handed off, traffic must stop flowing to terminating endpoints, and the new version must prove it can serve. If the rollout fails, the team must know how to halt progress, revert to the stable version, and verify that both the application and data remain consistent.

Testing shutdown, replacement, and rollback confirms this entire transition behaves as designed. It covers happy paths, failure scenarios, termination timing, and impacts on dependencies. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this is an essential verification step to prove the rollout strategy can sustain service and recover when the new version falls short.

## 1. Three Activities to Test

These three activities are related but serve distinct goals:

- **Shutdown:** stopping an instance or workload and releasing resources without dropping in-flight requests, jobs, or data.
- **Replacement:** creating new instances, verifying readiness, shifting traffic, and removing old instances in the right order.
- **Rollback:** restoring a known-stable version or configuration when a new release fails criteria, while addressing data changes and side effects already incurred.

Testing solely that new Pods reach Ready is insufficient. Old Pods may be killed abruptly; in-flight requests may reset; consumers may receive the same message twice; or rolling back the application may prove incompatible with the new schema.

A test plan must inspect controller state, user traffic, data, and external dependencies.

## 2. Defining Success Criteria Before Testing

Before running tests, the team must establish measurable outcomes. Criteria should include:

- Dropped requests do not exceed the accepted error budget during the replacement window.
- In-flight requests finish within time budgets or are safely retried.
- Endpoints of terminating instances are removed from routing before processes exit.
- New instances receive traffic only after passing readiness.
- Ready replica counts never fall below the rollout policy minimum.
- Jobs and messages are never lost; if redelivered, consumers handle them idempotently.
- Database connections close or return to pools cleanly.
- Rollback restores traffic to the stable version within target time.
- Data written during the transition remains readable by the restored version.
- Audits, logs, and metrics clearly identify which version handled each request.

Define concrete thresholds such as error rate, p95/p99 latency, drain duration, retry count, replication lag, and recovery time. Avoid vague criteria like "zero downtime" without explicit measurement methods and limits.

## 3. Graceful Shutdown vs. Abrupt Shutdown

**Graceful shutdown** gives the application time to stop accepting new work, finish in-flight work, close connections, and exit before a deadline. **Abrupt shutdown** kills the process immediately or before cleanup completes.

Graceful shutdown typically requires these steps:

1. Receive a termination signal or lifecycle notification.
2. Transition application state to draining.
3. Stop accepting new requests or polling new messages.
4. Wait for load balancers, Services, or gateways to stop sending traffic.
5. Complete in-flight requests, transactions, and jobs within the allowed deadline.
6. Close listeners, connection pools, and background resources.
7. Exit the process before the grace period expires.

Abrupt shutdowns still happen during node power loss, process crashes, OOM kills, or forced termination past deadlines. Applications must guarantee data commits or rolls back transactionally, messages can be safely redelivered, and requests do not trigger duplicate side effects.

You cannot rely on graceful shutdown as the sole safety guarantee. The system must tolerate processes vanishing at any instant.

## 4. Sequence for Draining Traffic and Exiting Processes

A common bug is sending SIGTERM and letting the process exit immediately while the load balancer is still forwarding requests. Some systems take time for endpoints to update and routing to converge.

Design an explicit sequence:

1. Mark the instance ineligible for new traffic.
2. Wait for endpoint or routing state to propagate.
3. Keep existing listeners or connections open long enough for active requests to finish.
4. Reject or redirect stray new requests arriving during transition.
5. Close listeners and exit the process.

In Kubernetes, when a Pod is deleted, endpoint updates can proceed concurrently with termination lifecycle hooks. Exact observed timing and ordering depend on EndpointSlice, kube-proxy, ingress/gateway, service mesh, and the application. Never assume every proxy stops sending traffic the instant a Pod enters `Terminating`.

Use readiness to pull Pods out of Services before shutdown finishes, or implement dedicated drain mechanisms. Test against the exact load balancer type and network path running in production.

## 5. SIGTERM, SIGKILL, and Grace Periods

On Linux, SIGTERM requests a process to terminate; applications can catch it and perform graceful shutdown. SIGKILL terminates the process immediately and cannot be caught or handled.

In Kubernetes, when a Pod terminates, kubelet executes the Pod's shutdown lifecycle per policy, sends the termination signal to container processes (typically SIGTERM), waits up to `terminationGracePeriodSeconds`, and then sends SIGKILL if processes have not exited. The grace period is the total budget for termination, not separate budgets per application step.

Verify:

- Does the main process receive the signal?
- Does PID 1 inside the container forward signals to the application process?
- Does the application enforce an internal shutdown deadline?
- Does drain duration fit within `terminationGracePeriodSeconds`?
- Do sidecars require ordered shutdown?
- What happens if the process fails to exit before the deadline?

If a shell wrapper runs as PID 1 without forwarding signals properly or using `exec` to replace the process, the application may never receive SIGTERM as expected. Check container entrypoints and startup wrappers.

## 6. Readiness, Liveness, and Startup Probes During Replacement

Probes serve different purposes:

- **Startup probe:** gives the application time to boot; liveness and readiness are not evaluated until the startup probe succeeds.
- **Readiness probe:** determines whether an instance can accept traffic.
- **Liveness probe:** determines whether a process must be restarted because it is no longer functioning properly.

When draining starts, the application can intentionally fail readiness so it gets removed from endpoints. Do not fail liveness merely because the application is shutting down normally; doing so can trigger unnecessary restarts or noise during termination.

Test probes under:

- Slower-than-normal startup.
- Temporarily unavailable dependencies.
- Instance draining while finishing active requests.
- Unreachable readiness endpoints.
- Hung processes needing a liveness restart.
- Probe timeouts or overload under node pressure.

Passing readiness does not guarantee every business flow is healthy. After replacement, run smoke tests or synthetic checks on critical paths.

## 7. Kubernetes Lifecycle Hooks and preStop

Kubernetes supports lifecycle hooks such as `preStop` to run actions before a container terminates. Hooks can notify the application to start draining or pause briefly while endpoint updates propagate.

Illustrative example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 4
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
          ports:
            - containerPort: 8080
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 3
            failureThreshold: 1
~~~

`VERIFIED_DIGEST` is an illustrative placeholder to be replaced with a verified digest. The `/internal/drain` endpoint is an API provided by the application; Kubernetes does not create it automatically. The hook must complete within the remaining grace period, since hook execution consumes part of the termination budget. Ensure drain endpoints are protected and cannot be invoked arbitrarily from outside.

Avoid adding a long sleep delay as a default workaround. A fixed delay may help routing converge in some architectures, yet it keeps resources occupied longer and does not prove endpoints actually stopped receiving traffic. Prefer explicit verifiable state signals from the application or probes.

## 8. Connection Draining for HTTP, gRPC, and WebSockets

Protocols and connection types have distinct lifecycles:

- **HTTP/1.1:** active requests must finish; keep-alive connections may keep sending requests unless the server closes or caps them.
- **HTTP/2 and gRPC:** a single connection carries multiple streams; the server must stop accepting new streams and let active streams finish before a deadline.
- **WebSockets:** long-lived connections; notify clients to reconnect or close with appropriate codes and reasons.
- **Server-Sent Events:** long-running streams; clients need reconnect logic and resume offsets if supported.

Tests should generate short requests, long requests, keep-alive connections, gRPC streams, and WebSockets during draining. Verify new requests skip drained instances, active requests complete or receive retryable errors, and clients reconnect to healthy instances.

With sticky sessions, verify how sessions transfer or re-establish. Never assume a load balancer can migrate an open TCP connection to another instance.

## 9. Shutting Down Workers and Message Queue Consumers

Workers must stop pulling new messages before exiting. For consumers with acknowledgements, the usual flow is:

1. Stop polling or receiving new messages.
2. Finish processing in-flight messages within the time limit.
3. Commit offsets or send acknowledgements only after business effects are committed.
4. Close the consumer and connections.

If a worker stops before acking, the broker can redeliver the message. This is safe when consumers implement idempotency or deduplication. If acked before committing business effects, messages can be lost from the queue even though work never finished.

Long-running jobs may require checkpoints, leases, or visibility timeout extensions. As shutdown approaches the deadline, workers should finish what they can, save checkpoints, or allow safe message redelivery.

Tests must verify zero message loss, no duplicate side effects, and queue lag remaining within thresholds after replacement.

## 10. Database Connections and Open Transactions

During shutdown, applications must close connection pools and handle open transactions. Uncommitted transactions must roll back; committed transactions must not be retried solely because the client missed the response.

Scenarios to test:

- Request interrupted before starting a transaction.
- Request interrupted mid-transaction.
- Database commits yet the response never reaches the client.
- Pool holds both idle and actively used connections.
- Database failover coincides with a rollout.
- Old and new versions share a schema during migrations.

Applications need sensible transaction timeouts and must ensure connections return to pools or close when requests end. When commit outcome is ambiguous, business logic should use operation IDs or idempotency keys so clients can query outcomes without creating duplicate transactions.

## 11. PodDisruptionBudget and Serving Capacity During Replacement

PodDisruptionBudget (PDB) limits voluntary disruptions via Kubernetes-supported eviction operations. It is commonly used to protect available Pod counts during node drains or maintenance.

PDB does not replace a Deployment's rolling update strategy. Deployments use `maxSurge` and `maxUnavailable` to govern rollouts; PDB does not directly throttle every Pod replaced by a workload controller.

Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: order-api
~~~

This example requires at least three available Pods during voluntary disruptions covered by the PDB. If the workload only has three replicas and one Pod is already unavailable, evictions can block. That protects availability, though it can also stall node maintenance if capacity is lacking for replacement Pods.

PDB tests must check normal conditions as well as cases where one replica has already failed, cluster capacity is tight, or multiple nodes drain simultaneously. Avoid setting `minAvailable` equal to total replicas without considering maintenance and recovery headroom.

## 12. Testing Replacement Step by Step

A replacement scenario can be broken into milestones:

1. Record old-version baseline: version, replicas, latency, error rate, and dependencies.
2. Start rollout with chosen batch size.
3. Verify new Pods schedule, start, and pass readiness.
4. Verify new endpoints enter routing.
5. Verify old instances drain and stop receiving new requests.
6. Verify in-flight requests and jobs finish or retry safely.
7. Continue replacing remaining batches.
8. Verify all replicas run the right digest.
9. Run smoke tests and inspect business metrics.
10. Verify no unexpected old endpoints or processes remain.

At each milestone, record timestamps and release IDs. This measures startup time, drain duration, routing convergence time, and the overlap window where both versions serve traffic.

## 13. Testing Rollback and Trigger Criteria

Rollbacks must be triggered by pre-defined conditions, such as:

- Error rate exceeds threshold within the observation window.
- p95/p99 latency climbs significantly over baseline.
- Business success rate drops.
- New replicas fail to become Available within the deadline.
- Repeated crash loops, OOMKilled, or readiness failures.
- Dependencies become overloaded by the new version.
- Data or business outcomes fail validation.

Do not roll back over a single outlier sample if it reflects known noise; nor continue rolling out once critical metrics breach thresholds. Define minimum sample counts, observation windows, and authorized decision-makers for judgment calls.

A rollback workflow typically includes:

1. Halt rollout expansion or disable release flags.
2. Identify the latest known-stable artifact and revision.
3. Verify schema, messages, caches, and data are compatible with the old version.
4. Redeploy the stable artifact or configuration.
5. Wait for readiness and routing convergence.
6. Run smoke tests and inspect business metrics.
7. Confirm traffic has left the faulty version.
8. Record root cause, timestamps, and recovery outcomes.

Rolling back an image does not automatically undo database migrations, sent messages, emails, payments, or external side effects. Those changes require forward fixes, compensation, or dedicated data recovery procedures.

## 14. Testing Rollback When Schemas Have Changed

Before release, prove the old version can run against the post-migration schema throughout the rollback window. The expand–migrate–contract pattern preserves compatibility:

- Expand by adding columns or tables without breaking old code.
- Deploy new code capable of reading both old and new data.
- Migrate or backfill in batches.
- Shift traffic and verify.
- Contract old structures only after the release stabilizes and the rollback window closes.

A valuable test deploys the new version, writes representative data using new logic, rolls back the application to the old version, and verifies that data remains readable or is handled via designed fallbacks.

If the old version cannot read new data, block automated rollback and switch to the appropriate runbook. Never rush schema downgrades, which risk losing data written after the migration.

## 15. Fault Injection and Disruption Scenarios

Testing only happy paths misses bugs occurring at boundaries between steps. Proactively inject faults in test environments to verify resilience:

- Send SIGTERM while a long request is running.
- Force-kill a process while a consumer is handling a message.
- Fail readiness during rollout.
- Cause image pull failures or unschedulable Pods.
- Inject network delay between the application and database.
- Disconnect the runner right after issuing a deploy command.
- Cancel the pipeline when only a fraction of new replicas are running.
- Trigger a rollback while active requests or jobs are running.
- Simulate a node losing connectivity during replacement.

Fault injection requires bounded scope, active monitoring, and explicit abort conditions. Start in staging with representative data and topology; only test in production under an approved controlled plan within acceptable risk.

## 16. Testing Fault Tolerance When Nodes or Zones Fail

Replacement frequently overlaps with infrastructure changes. If a node holding old Pods is lost, controllers may need to recreate Pods while a rollout is already underway.

Scenarios to test:

- Losing a node in a zone hosting replicas.
- Node rejoining after Pods were replaced elsewhere.
- Pods evicted due to memory or disk pressure.
- Cluster Autoscaler adding nodes mid-rollout.
- Persistent volumes bound to a single zone.
- Topology spread or anti-affinity preventing new Pods from scheduling.

Verify remaining replicas meet minimum capacity, traffic does not concentrate in one failure domain, and controllers do not create competing change sets. If the system lacks capacity to survive simultaneous node failure and rollout surge, adjust the rollout plan or capacity before releasing.

## 17. Data and Side Effects During Rollback

During the transition window, both old and new versions may write data. Rolling back the application does not erase that data. Check:

- Can records created by the new version be read properly by the old version?
- Can newly emitted events be understood by old consumers?
- Are new cache keys or sessions supported by the old version?
- Could jobs dispatched to external systems be reprocessed?
- Do sent emails, webhooks, or payments require compensation?
- Does any data require reconciliation or backfill after rollback?

Use operation IDs, idempotency keys, and audit events to trace side effects. For irreversible actions, runbooks must describe reconciliation and compensating actions rather than assuming rollback restores prior state.

## 18. Measuring Recovery Time and User Impact

A rollback procedure is only useful if its duration and outcomes are measured. Milestones to record:

- Time the bad signal was detected.
- Time rollout or release flags were halted.
- Time rollback began.
- Time the stable version reached Ready.
- Time routing returned to the stable version.
- Time smoke tests and business checks passed.

From these milestones, compute time to detect, time to decide, time to execute rollback, and time to service recovery. Also track failed requests, retried requests, message backlogs, and data needing reconciliation.

Never measure solely how long the `rollout undo` command takes to finish. Users recover only once endpoints serve cleanly, traffic has shifted, and business flows meet criteria.

## 19. Example: Testing Replacement and Rollback for Order API

Order API runs six replicas of version `2.3.0`. The team prepares to deploy `2.4.0` via rolling update with up to two surge Pods and zero planned drop in Available Pods.

**Preparation:** the team records baseline error rate, p95 latency, order creation success rate, database connections, and queue lag. Smoke tests carry a test run ID to avoid duplicate orders on re-runs.

**Replacement:** two `2.4.0` Pods are created. The team verifies image digest, startup, readiness, and endpoints. Once new Pods become Available, the controller scales down old Pods. Application logs confirm old processes receive the shutdown signal, stop accepting new requests, finish active requests, and close connection pools.

**Fault injection:** another test fires an active order-creation request while a Pod terminates. The team verifies the request completes or the client receives a result queryable via idempotency key with zero duplicate orders. A consumer killed mid-message receives redelivery and processes idempotently.

**Rollback:** the team intentionally breaches the error rate threshold in staging. The pipeline halts rollout, redeploys digest `2.3.0`, and waits for readiness and routing convergence. Smoke tests verify order creation, order lookup, and worker event processing. The team verifies data written by `2.4.0` remains readable under the current schema.

**Outcome:** the release is marked recovered only after traffic returns to `2.3.0`, error rate and latency return within bounds, zero `2.4.0` Pods take traffic, and queue backlog stabilizes.

## 20. Shutdown, Replacement, and Rollback Testing Checklist

Before release, the team can review:

- [ ] Measurable criteria exist for failed requests, latency, ready replicas, and recovery time.
- [ ] Processes receive and handle SIGTERM cleanly; PID 1 forwards signals.
- [ ] Readiness removes instances from traffic before processes exit.
- [ ] Connection draining is tested for HTTP keep-alive, gRPC streams, and WebSockets if used.
- [ ] In-flight requests and transactions complete or retry safely.
- [ ] Workers stop polling new messages, ack after commit, and handle redelivery idempotently.
- [ ] `terminationGracePeriodSeconds` suffices for hooks and shutdown per real budgets.
- [ ] `preStop` hooks call safe endpoints with bounded durations instead of arbitrary sleeps.
- [ ] PDB, `maxSurge`, and `maxUnavailable` fit capacity and failure scenarios.
- [ ] New Pods receive traffic only after readiness; all replicas run the right digest.
- [ ] Fault injection covers process crashes, network delays, Pending Pods, and runner interruptions.
- [ ] Rollback has defined triggers, owners, deadlines, and stable artifacts.
- [ ] Old versions remain compatible with current schemas, messages, caches, and data.
- [ ] Irreversible side effects have idempotency, reconciliation, or compensation.
- [ ] Smoke tests and business metrics pass after replacement and rollback.
- [ ] Audits, logs, and metrics record release IDs, versions, and timelines.

Shutdown testing confirms instances leave without dropping work; replacement testing confirms new versions take traffic only when ready; rollback testing proves the system can revert to a stable state while keeping data consistent. Testing both happy paths and disruptions, measuring drain and recovery durations, and checking dependencies and side effects provides concrete operational evidence for the release process.
