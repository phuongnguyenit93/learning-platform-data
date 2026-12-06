# Verifying Startup Conditions, Readiness Checks, and Graceful Shutdown

A service should receive traffic only after initializing all required components, validating its configuration, and becoming able to process work according to its published contract. When an instance must stop or be replaced, the service must stop accepting new work, finish or hand off in-flight work, and release resources within the allotted window. Startup and shutdown are therefore integral parts of operability, not mere implementation details.

Startup validation, readiness checks, and graceful shutdown let the platform know when an instance can serve, when to remove it from traffic, and how to terminate the process without losing data or generating unnecessary errors. In Operational Readiness, teams must prove these mechanisms work during normal deployments, slow or failing dependencies, scale-in, rollouts, and termination signals.

Within module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, these controls connect directly to system capacity, SLI/SLOs, alerting, runbooks, and incident response. A readiness probe that always returns success can send traffic to an uninitialized instance. A liveness probe checking every dependency can restart the entire fleet when a database has an incident. A process exiting immediately upon receiving a stop signal can drop in-flight requests. Each check therefore needs its own purpose, conditions, and failure behavior.

## Lifecycle of a Service Instance

An instance typically transitions through states: created, initializing, validating conditions, ready for work, serving, transitioning to stop, draining work, and terminated. State names vary across platforms, but the operational contract must answer three questions:

- When is the instance permitted to receive new requests or messages?
- When must the platform restart the instance because the process is no longer functioning properly?
- When must the instance stop accepting new work and finish in-flight work before exiting?

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Initializing
    Initializing --> Ready: Startup conditions met
    Initializing --> Failed: Unrecoverable configuration or init error
    Ready --> Serving: Receiving traffic
    Serving --> NotReady: Dependency or capacity not met
    NotReady --> Serving: Conditions recovered
    Serving --> Draining: Stop signal received
    NotReady --> Draining: Stop signal received
    Draining --> Stopped: Work completed or handed off
    Failed --> [*]
    Stopped --> [*]
```

In practice, readiness can flip multiple times during an instance's lifetime. A serving instance may temporarily become ineligible for additional traffic due to overload or loss of an essential dependency. Once conditions recover, it can return to ready if policy and application state allow. Draining is an intentional terminal state; an instance should not spontaneously resume accepting new work once draining begins.

## Verifying Conditions Before Startup

Before opening serving ports, the application must verify minimum prerequisites for safe initialization. The aim is catching configuration or environment errors that would make the instance behave incorrectly, while avoiding infinite waits on an unrecoverable dependency.

### Configuration and Secrets

Verify that required settings are present, well-formed, and belong to the current environment. Examples: endpoint addresses, ports, database names, connection pool limits, timeouts, topic/queue names, feature flags, certificates, and secret references. Never write secret values into logs on validation errors; log only the config key name or error code operators need for lookup.

Distinguish mandatory configuration from optional configuration. If an essential setting such as an encryption key or database endpoint is missing, the application should halt startup with a clear message rather than running in an unsafe state. If an optional feature lacks config, the application can disable that feature and report a designed degraded state.

### Identity and Access Permissions

Verify that the workload identity or service account is issued, tokens/certificates are valid, and minimum required permissions work. Do not demand administrative rights just to get past startup checks. When permissions are insufficient, logs must name the denied resource and action without exposing tokens, keys, or sensitive data.

### Networking and Local Resources

Check bind ports, DNS resolvers, routes, file descriptor limits, temporary storage, directory permissions, mounts, system clock, and required local resources. For workloads relying on mounted files or sockets, verify mounts exist and are accessible. Do not test every external endpoint with ping sweeps; verify the exact protocols and behaviors the application actually uses.

### Dependencies and Initialization Order

Classify dependencies by criticality. For instance, an API may require a database to process transactions yet still start if a reporting system is unavailable. A worker may need a broker to consume messages, whereas a process serving only a health endpoint need not wait for all downstream systems.

For essential dependencies, select a clear strategy:

- **Fail fast:** halt startup when configuration or unrecoverable conditions are invalid, such as an incompatible schema or missing mandatory key.
- **Bounded retry:** retry connections when a dependency may be temporarily unavailable; use timeouts, backoff, and jitter so multiple instances do not retry in a thundering herd.
- **Start in restricted mode:** allow the process to initialize while keeping readiness false until essential capabilities work.
- **Degraded mode:** keep serving features independent of the failing component if the product contract permits and users receive consistent handling.

Do not assume every dependency must be up before a process starts. Application-level retry logic is generally more resilient than fixed boot ordering across machines or containers. However, retries must be bounded and observable so operators can distinguish "waiting on dependency" from "startup failed."

### Schema and Data Migrations

Verify schema version and compatibility before serving traffic. Avoid having every replica run migrations concurrently, which can cause locks or conflicts. For coordinated changes, use a dedicated migration job or controlled deployment step, record outcomes, and ensure old/new app versions remain compatible during rollout.

If the schema is incompatible, the application must report a clear error and refuse traffic that could corrupt data. Never automatically roll back destructive data migrations simply because a process failed to start. Migration and recovery procedures must be designed and tested separately.

## Distinguishing Startup, Readiness, and Liveness Probes

Orchestration platforms commonly use three probes to answer three different questions. Even if a platform names them differently, maintain distinct semantics.

| Check | Question | On failure | What to avoid |
|---|---|---|---|
| Startup probe | Has the application finished initial startup? | Platform may conclude startup failed and restart per policy | Setting threshold too short, causing slow-starting apps to restart endlessly |
| Readiness probe | Can this instance accept new requests or messages right now? | Platform removes instance from traffic endpoints or stops dispatching new work | Returning success while initializing, draining, or unable to serve |
| Liveness probe | Is the process alive and making progress? | Platform restarts the container/process per policy | Deeply checking all dependencies, turning a shared outage into a restart storm |

### Startup Probe: Protecting Initialization

Startup probes suit applications with long boot times that must warm caches, compile code, recover local state, or perform controlled initialization. In Kubernetes, when `startupProbe` is configured, kubelet holds off running liveness and readiness probes until the startup probe succeeds. This lets liveness use steady thresholds for normal operation without killing the app during legitimate startup.

The startup probe should succeed once initialization steps needed to begin readiness evaluation are complete. Do not use it as a comprehensive check of every dependency across the lifecycle. If initialization fails due to unrecoverable misconfiguration, the app should exit with a clear log rather than waiting out a long timeout.

### Readiness Probe: Controlling Traffic Admission

Readiness governs whether an instance participates in serving. Before becoming ready, an instance should not receive business requests or new messages from managed dispatchers. Readiness can reflect internal state—for example, server bound port, routes registered, minimal cache loaded, pools ready—and essential dependencies usable.

Readiness can turn false while the process remains healthy. For example, the instance is draining, hits concurrency limits, is recovering state, or temporarily loses an essential database. The platform must then stop sending new work to reduce errors and allow recovery.

Do not tie readiness mechanically to every external system. If a non-essential dependency fails while the API still serves core features, marking every instance unready removes all replicas from the load balancer. Conversely, if a dependency is mandatory for all valid requests, readiness must reflect its unavailability. Base the decision on the functional contract and user impact.

### Liveness Probe: Deciding When to Restart

Liveness detects processes that are hung or unable to make progress while still running. Checks should be lightweight, fast, and focused on local application health—for example, whether the event loop responds, critical deadlocks are absent, or an internal watchdog keeps ticking.

Do not fail liveness merely because an external database, broker, or API is temporarily unreachable. If all replicas depend on a struggling database and every replica's liveness checks that database, the platform may continuously restart every replica. This spikes initialization load, opens more connections, and prolongs the incident. Readiness is usually far better suited to reflect temporary inability to serve due to dependencies.

If the app truly wedges due to a dependency or deadlocked thread pool and cannot recover, liveness can detect it via an internal progress indicator. Validate criteria carefully to avoid turning an external glitch into a restart loop.

## Designing Health Check Endpoints

For HTTP services, separate endpoints such as `/health/startup`, `/health/ready`, and `/health/live` can be exposed. Endpoint names matter less than the contract and how the platform acts on results.

A good health endpoint should:

- Respond quickly, enforce clear timeouts, and put negligible load on dependencies.
- Never return sensitive data, secret configs, stack traces, or unnecessary internal details.
- Distinguish startup failure, unreadiness, and a wedged process.
- Behave deterministically when telemetry or dependencies fail to respond.
- Perform no data writes or side effects on each probe invocation.
- Be testable along the exact network path and identity used by the platform.

Health checks should not merely test whether a TCP port is open. A process can bind a port before registering routes, loading configs, or becoming ready to process work. Conversely, overly deep health checks generate self-inflicted load and worsen overload. Keep checks small and tailored to the question being answered.

Example response contract:

| Endpoint | HTTP succeeds when | Fails when |
|---|---|---|
| `/health/startup` | Mandatory initialization steps are complete | Still initializing or initialization failed |
| `/health/ready` | Instance is eligible to receive new requests | Uninitialized, draining, or essential serving conditions unmet |
| `/health/live` | Process makes progress and can continue running | Process is hung or in an unrecoverable internal state |

Do not expose deep diagnostic endpoints to the public internet unnecessarily. Keep health endpoints on internal networks or constrain them with network policies. However, securing endpoints must never prevent kubelet or approved monitoring from calling them as configured.

## Configuring Probes in Kubernetes

The example below illustrates configuring all three probes on an HTTP container. Thresholds are illustrative; measure startup duration, endpoint latency, and app behavior before choosing production values.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example-api:release
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

In this example, the startup probe allows roughly three minutes of checks before failing per the configured period and failure threshold. Once the startup probe succeeds, readiness and liveness begin running. Readiness is more sensitive to pull an instance from traffic after a couple of failures; liveness has wider thresholds to avoid restarting on a single slow response. Tune values based on real measurements rather than copying templates blindly across services.

For gRPC, TCP, or exec probes, pick the appropriate check type. TCP only confirms a socket accepts connections, not that the app is ready for business traffic. Exec probes can inspect local state, provided the command is lightweight, bounded by timeout, and relies only on tools present in the image. gRPC health protocols must match consistently between application and kubelet.

## Graceful Shutdown and Draining Work

Graceful shutdown is the orderly termination sequence upon receiving a terminate request, scale-in, rollout, maintenance, or node shutdown. The goal is stopping new work, finishing or handing off in-flight work, flushing required state, releasing resources, and exiting before the platform deadline.

A typical sequence:

1. Receive stop signal or drain command.
2. Flip readiness to false to stop receiving new work.
3. Stop accepting new requests, stop fetching messages, or pause consumers.
4. Wait for traffic to drain from the instance and finish in-flight requests within allowed limits.
5. Commit or roll back transactions per business rules; ack messages only after successful processing.
6. Flush logs, metrics, traces, and state checkpoints.
7. Close connection pools, clients, listeners, threads, and release locks/leases.
8. Exit the process before the grace period expires.

Step ordering varies by architecture. For instance, workers should stop polling new messages before waiting on active jobs. APIs must stop accepting new requests while keeping servers and dependency pools open to finish in-flight requests. Closing database pools too early causes active requests to fail mid-flight.

### Draining In-Flight Requests

Upon entering draining, the app must stop accepting new requests at the server or middleware layer. Already-accepted requests continue within defined timeouts and deadlines. Never wait indefinitely because a client stalls sending data or a dependency hangs.

Clearly define:

- Maximum time allowed for in-flight requests.
- Handling for streaming, WebSocket, long polling, and long-lived connections.
- How clients are signaled to retry if a request was not processed.
- Idempotency rules so client retries do not create duplicate transactions.
- When listeners and connection pools are closed.

For requests that cannot finish before the deadline, return an error or close connections per the defined contract. When operations can be retried, use idempotency keys or deduplication to prevent duplicate side effects.

### Draining Workers and Message Consumers

Workers must stop fetching new messages before exiting. For messages currently in flight, ack only after results are durably committed. If the deadline hits before completion, do not ack; let the broker redeliver via visibility timeout or lease expiry. Handlers must tolerate redelivery and prevent duplicate writes.

If a worker processes batches, define whether to finish the batch, checkpoint progress, or return unprocessed items. For partitions or consumer groups, shutdown must release leases so peers can take over partitions. Check whether rebalancing spikes latency or leaves processing gaps.

### Releasing Locks, Leases, and Resources

If an instance holds a leader lease, distributed lock, or shard ownership, release it safely per protocol or allow the lease to expire by design. Never delete locks blindly without knowing whether another process has taken over. Release routines should be idempotent so repeated shutdown triggers cause no errors.

Close connections, thread pools, file handles, sockets, and clients in an order that avoids new errors. Flush telemetry before stopping exporters, with a timeout so shutdown cannot hang if the observability backend is down.

## Stop Signals and Grace Periods

In Linux/container environments, processes normally receive `SIGTERM` before being forcibly killed with `SIGKILL` once the grace period expires. Applications must register signal handlers or shutdown hooks to enter draining and finish work. Handlers should not perform long work directly inside low-level signal handlers; delegate to the runtime's shutdown mechanism.

In Kubernetes, when a Pod terminates, the platform begins removing endpoints from service routing and runs `preStop` hooks if defined; concurrently, the container receives the termination signal. `preStop` execution time counts toward `terminationGracePeriodSeconds`. When the grace period ends, remaining processes can be forcibly killed. Thus, draining, finishing requests, closing resources, and hooks must all fit inside this budget.

Do not rely on an arbitrary `sleep` hoping every proxy has updated endpoints. If propagation time is needed, measure ingress, service mesh, and load balancer behavior and size the wait empirically. The app itself must still reject new work once draining begins because routing components never update instantaneously everywhere.

Example Kubernetes lifecycle configuration:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: http
```

In this example, `/internal/drain` should switch the application into draining state and return quickly once state is recorded. The app proceeds with shutdown upon receiving the termination signal. Hook runtime counts against the grace period, so hooks must never hang indefinitely. Restrict access to internal endpoints appropriately.

For VMs or systemd, use `ExecStop`, `TimeoutStopSec`, and the service's signal handling. For other platforms, check exact lifecycle ordering, timeouts, and deadline expiration behavior. Never assume every runtime sends signals or invokes hooks in the same order.

## Budgeting Shutdown Time

Shutdown duration must reflect actual work to drain. One planning model is:

\[
T_{shutdown}=T_{drain}+T_{finish}+T_{flush}+T_{close}+T_{margin}
\]

Where:

- `T_drain`: time to stop new work and let routing converge.
- `T_finish`: maximum time for in-flight requests, transactions, or messages.
- `T_flush`: time to flush logs, metrics, traces, and checkpoints.
- `T_close`: time to close connections, clients, and resources.
- `T_margin`: buffer for scheduler, network, and timing variance.

This is a planning model, not a guarantee. Measure high-percentile shutdown durations under representative load. If jobs exceed the grace period, design checkpoints, task splitting, leases, or handoff mechanisms. Simply raising the grace period cannot fix a task capable of hanging forever.

## Lifecycle Examples for APIs and Workers

### Transaction-Receiving API

On startup, the API validates configuration, loads certificates, opens connection pools, and registers routes. The startup probe passes once internal initialization finishes. Readiness passes only when the API can execute essential transaction paths. Liveness checks the event loop or internal watchdog.

When the database is temporarily unavailable, readiness can turn false if all transactions require the database. Liveness stays healthy as long as the process runs and can recover once the database returns. If the API supports cache-only reads without the database, decide whether that degraded mode qualifies for traffic and handle errors per contract.

Upon `SIGTERM`, the API enters draining, sets readiness false, stops accepting new requests, and waits for active ones. After the timeout ceiling, unfinished requests terminate per timeout policy; the app flushes telemetry, closes pools, and exits. Clients can safely retry using idempotency keys.

### Message-Consuming Worker

The worker loads config, authenticates with the broker, initializes handlers, and validates required dependencies. Readiness passes only when the consumer can accept partitions or messages per broker semantics. Liveness monitors internal progress, such as a worker heartbeat or watchdog, rather than probing whether the broker responds on every tick.

On shutdown, the worker stops polling or fetching new messages, waits within limits for active messages, commits results, and then acks. If it cannot finish before the deadline, it skips acking so the broker redelivers. Handlers use idempotency or deduplication to handle redelivery safely. Finally, the worker leaves the consumer group, flushes telemetry, and closes connections.

## Testing Startup Conditions and Graceful Shutdown

Lifecycle behavior cannot be verified by reading manifests or seeing Pod status `Running`. Run controlled success and failure tests, archiving timings and observed behavior.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Missing mandatory config | Omit an essential config variable in test environment | Startup fails clearly; logs name config key without exposing secrets |
| Slow-starting dependency | Delay database or broker within test bounds | Retries with backoff; readiness stays false until ready; no restart storm |
| Unavailable dependency | Reject connections to essential dependency | App reports unready or fails fast per design; appropriate alert fires |
| Prolonged initialization | Populate representative startup data/cache size | Startup probe gives enough time; liveness does not restart prematurely |
| Hung process | Induce deadlock or stop watchdog in test environment | Liveness detects after threshold; instance restarts per policy |
| Overloaded instance | Drive concurrency or queue depth past threshold | Readiness or admission control sheds load; liveness does not restart solely for temporary overload |
| Rollout/scale-in | Replace Pods or stop VMs while requests run | Instances drain, stop taking new work, in-flight requests complete or retry safely |
| Worker processing messages | Send terminate signal while handler runs | Messages commit/ack in order or redeliver safely; zero lost messages |
| Shutdown exceeding deadline | Make a handler run longer than grace period | Enforces timeout and deterministic exit; no infinite hang; no false success ack |
| Repeated stop signals | Send multiple shutdown signals or invoke hook twice | Process is idempotent, avoiding double-close crashes |

Fault-injection tests require bounded scope, observers, and stop conditions. Never inject faults in production without approved plans. Use staging, test clusters, or safe canaries to validate platform-dependent behaviors.

## Observing and Alerting on Lifecycle

Startup and shutdown states need signals so on-call knows whether instances are waiting, failing, or draining. Useful metrics include:

- Time from process start to startup complete and ready.
- Counts of startup failures, liveness restarts, and readiness transitions.
- Unready instance count by service, zone, or version.
- Drain and shutdown durations, including high percentiles.
- In-flight requests or messages when shutdown starts.
- Requests timed out, connection resets, or retries during rollouts.
- Message redeliveries, consumer rebalances, and failed checkpoints.
- Shutdowns exceeding grace period or terminated forcibly.

Lifecycle logs should include timestamp, instance identity, release version, previous/new state, transition reason, and duration. Avoid logging every successful probe at high frequency to prevent noise. Alerts should target impactful signals, such as many instances staying unready, abnormal restart spikes, rollout error spikes, grace-period breaches, or surging message redeliveries.

When probes fail, runbooks must answer: where to check startup logs, which dependencies are involved, what config changed recently, how to spot restart loops, how to roll back, and how to keep the service safe. For incomplete shutdowns, check long requests/handlers, deadlocks, telemetry flushes, slow hooks, and whether the grace period suffices.

## Integrating into Operational Readiness Reviews

In ORR, teams must provide evidence covering startup, readiness, liveness, and graceful shutdown. Reviewers should ask:

1. Are essential configs and dependencies verified before serving traffic?
2. Does the startup probe reflect completed initialization with reasonable timing?
3. Does readiness remove unready or draining instances from traffic?
4. Does liveness detect hung processes without restarting the entire fleet on shared dependency failures?
5. Are health endpoints lightweight, timeout-bounded, and free of sensitive data leaks?
6. Does the app handle slow or unavailable dependencies per its defined strategy?
7. During scale-in or rollouts, do APIs and workers stop taking new work and finish or hand off in-flight work?
8. Is the grace period based on measurements, including hook runtime and margin?
9. Have forced termination, redelivery, and retry scenarios been tested safely?
10. Are dashboards, alerts, runbooks, and owners defined for lifecycle failures?

Evidence may include deployed manifests, probe configs, slow-dependency test results, startup logs, drain timings, rollout reports, worker redelivery records, and shutdown drill outcomes. Record app version, environment, load, and test conditions so reviewers know where results apply.

If an app lacks reliable readiness, cannot drain work, or risks data loss upon termination, that is a readiness gap requiring remediation before release based on service criticality. Any exception needs an approver, mitigations, rollout scope, and stop conditions.

## Lifecycle Verification Checklist

- [ ] Mandatory configs, secret references, identities, and permissions are safely verified on startup.
- [ ] Dependencies are classified essential/optional; retries use timeouts, backoff, and bounds.
- [ ] Startup probe reflects completed initialization without restarting legitimately slow startups.
- [ ] Readiness succeeds only when able to take new work and turns false when draining.
- [ ] Liveness checks local progress without depending on every external system.
- [ ] Health endpoints respond quickly, have no side effects, and leak no sensitive data.
- [ ] Schema/migrations run as a separate process and remain compatible during rollouts.
- [ ] APIs stop accepting new requests and drain active requests within time limits.
- [ ] Workers stop polling and handle ack/commit and redelivery safely.
- [ ] Locks, leases, connections, threads, and telemetry release under control.
- [ ] Grace period covers hooks, drain, finish, flush, close, and buffer margin.
- [ ] Slow startup, dependency failures, hung processes, rollouts, scale-in, and shutdown timeouts are tested.
- [ ] Metrics, alerts, runbooks, owners, and test evidence are linked to the release candidate.

Non-applicable items need justification; passed items must link to evidence. Do not declare readiness merely because containers show `Running` or health endpoints return HTTP 200; verify the exact contract the platform enforces.

## Common Mistakes

- **Using one endpoint for all probes:** startup, readiness, and liveness answer different questions. Separate contracts or at least logic so the platform takes the right action.
- **Readiness always returning success:** uninitialized or draining instances still receive traffic. Tie status to real serving ability.
- **Liveness checking databases and every dependency:** shared outages trigger restart storms. Use readiness for serving conditions and liveness for process progress.
- **Probes executing heavy queries:** health checks generate load, weaken struggling dependencies, and cause cascading timeouts. Keep checks light, bounded by timeout, and cached when appropriate.
- **Startup waiting indefinitely on dependencies:** instances never become ready and logs obscure failures. Use bounded retries, backoff, and clear waiting states.
- **Running migrations concurrently on every replica:** causes race conditions, locks, or incompatible schema shifts. Orchestrate migrations as a dedicated deployment step.
- **Exiting immediately on SIGTERM:** drops in-flight requests or messages. Transition to draining and finish or hand off work within the deadline.
- **Acking messages before committing results:** stopped workers lose work. Ack only after durable commits and design handlers for redelivery.
- **Guessing grace periods:** processes get hit by SIGKILL before flushing or finishing. Measure shutdown times and add margin.
- **Relying solely on preStop or sleep:** routing updates at varying speeds and hooks consume grace time. Applications must self-transition to draining and refuse new work.
- **Skipping shutdown tests under load:** bugs appear only during rollouts or scale-in. Run controlled termination tests while requests and messages are in flight.

Controlled startup, semantically accurate probes, and graceful shutdown let the platform orchestrate instances without routing traffic to unready components or dropping work during replacements. When these behaviors are measured, tested, and documented as evidence, teams can make release and handover decisions grounded in the service's actual capabilities.
