# Combining Technical Checks with Business Functionality Verification

A Pod in the `Running` state does not guarantee the application is serving properly. The process might be alive yet not accepting requests; an HTTP endpoint might return `200` while order creation fails; a request might pass through the gateway and reach the API yet fail to persist properly to the database.

To evaluate workload health thoroughly, technical checks must be combined with business functionality verification. Kubernetes probes tell kubelet when a container has started, can accept traffic, or needs a restart. Functional checks and synthetic monitoring verify that an actual user journey still works correctly—for instance, a user can log in, create a test order, and read back the order status.

Three check layers answer three different questions:

1. **Is the process still functioning properly from a technical standpoint?** This is the focus of liveness and startup probes.
2. **Can the workload currently accept and handle traffic?** This is the focus of readiness probes.
3. **Does the business journey users rely on actually complete and produce the right result?** This is the focus of functional checks, synthetic tests, and end-to-end monitoring.

Do not lump every check into a single health endpoint. If a slow business check or temporarily failing dependent service is used as liveness, kubelet may restart batches of functioning containers, widening the incident.

## 1. Layers of Health Checking

### 1.1. Process health

Process health verifies that the main process is still running and able to continue operating. For example, the API server's event loop still responds, worker threads are not deadlocked, and the process has not entered an unrecoverable internal state.

In Kubernetes, liveness probes are commonly used to detect cases where a process still exists but no longer functions properly. When liveness fails enough times per configuration, kubelet terminates the container and restarts it according to `restartPolicy`.

Liveness should check internal state that the application can recover from via a restart. It should generally not depend on databases, message brokers, or external APIs. If a database stops working, restarting all API Pods will not restore the database and may put extra load on the system when Pods start simultaneously.

### 1.2. Startup health

Startup health determines whether the application has completed its initialization phase. An application may need time to read config, load models, run warm-up, recover data, or finish bootstrap steps.

Startup probes let Kubernetes wait for an application to start within a bounded period. While the startup probe has not yet succeeded, kubelet does not run liveness and readiness probes in the usual manner. If the startup probe fails beyond threshold, kubelet terminates the container; the container is restarted according to restart policy.

Startup probes are useful when startup duration is variable or long. They prevent liveness probes from starting too early and falsely concluding the application is hung while it is still legitimately initializing.

### 1.3. Readiness health

Readiness health determines whether the workload can receive traffic yet. An application may be running yet unready because it has not finished loading config, cannot connect to required dependencies, has not finished recovery, or is draining before stopping.

When a readiness probe fails, the container is not necessarily restarted. The Pod is marked unready; the corresponding endpoint is normally not used for new traffic via the Service. Once readiness succeeds again, the Pod can be returned to the serving endpoint pool.

Readiness must reflect the workload's actual serving capability. If an API cannot handle any requests while its database connection pool is uninitialized, readiness can verify that condition. If a secondary feature unrelated to core requests fails, marking the entire API NotReady is not always necessary.

### 1.4. Functional health

Functional health verifies business outcomes users care about. For example:

- A test user can log in and receive a valid session.
- The API creates a test order and returns an order ID.
- Order status is persisted to the authoritative data store and read back accurately.
- A worker picks up a test message, processes it properly, and records the result.
- A simulated payment service completes an authorize/capture flow in a test environment.

These checks often span multiple components: DNS, gateway, Service, API, database, queue, and worker. They can be executed by a synthetic monitor, CronJob, continuous testing system, or external monitoring service.

Not every functional check belongs in a readiness probe. A full business transaction can be slow, resource-intensive, or create data. Separate periodic external checks from probes running frequently on every container, unless there is a clear reason to include a small, essential business condition in readiness.

## 2. Distinguishing Startup, Readiness, and Liveness Probes

| Probe | Question | On failure | Automatically restarts container? |
| --- | --- | --- | --- |
| `startupProbe` | Has the application finished starting up? | Kubelet treats startup as failed when exceeding threshold | Yes, kubelet terminates container and handles per restart policy |
| `readinessProbe` | Can the application receive traffic? | Pod/container is not considered Ready; endpoint may be removed from new traffic | No |
| `livenessProbe` | Is the application still operating properly? | Kubelet terminates container after configured failure count | Yes |

A container can be `Running` with liveness passing while readiness fails. This means the process is alive but should not currently receive traffic. This is a valid state during warm-up, temporary unavailability of required dependencies, or draining.

### 2.1. Relationship between probes

When a startup probe is configured, kubelet waits for the startup probe to succeed before starting liveness and readiness probes. Thus, time allowed for startup can be approximated by:

\[
T_{startup} \approx periodSeconds \times failureThreshold
\]

This is an estimate for designing thresholds; actual timing also depends on `initialDelaySeconds`, `timeoutSeconds`, scheduling, and handler response times. For example, `periodSeconds: 5` and `failureThreshold: 30` yield a nominal maximum wait of roughly 150 seconds before startup is considered failed.

When no startup probe is configured, readiness and liveness start according to `initialDelaySeconds` and their own settings. For slow-starting apps, a startup probe is usually easier to control than setting a very large `initialDelaySeconds` on liveness.

### 2.2. A passing probe does not prove the whole system is healthy

An HTTP liveness endpoint returning `200` only proves that handler returned a success code. It does not by itself prove:

- Public DNS resolves properly.
- Ingress/Gateway routes properly to the Service.
- The database can commit new transactions.
- Queues have consumers processing messages.
- Users can complete an entire business journey.

These conditions must be checked at the appropriate layer—via readiness if they are essential prerequisites for receiving traffic, or via functional monitoring when verifying the entire flow.

## 3. Probe Handler Types

Kubernetes supports several basic check types:

| Handler | Check mechanism | Succeeds when |
| --- | --- | --- |
| `httpGet` | Sends an HTTP request to address and path inside container | HTTP status code is between `200` and `399` |
| `tcpSocket` | Attempts to open a TCP connection to port | TCP connection is established |
| `exec` | Runs command inside container | Process exits with exit code `0` |
| `grpc` | Calls gRPC health checking protocol | Server returns `SERVING` status |

HTTP fits web applications with dedicated health endpoints. TCP only confirms the port accepts connections; it does not prove the application processes requests properly. Exec can verify a local condition, though each run spawns an extra process and consumes resources. gRPC fits applications implementing the standard gRPC health checking protocol.

HTTP probe example:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

TCP probe example:

```yaml
livenessProbe:
  tcpSocket:
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Exec probe example:

```yaml
readinessProbe:
  exec:
    command:
      - /app/bin/check-ready
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 2
```

gRPC probe example:

```yaml
livenessProbe:
  grpc:
    port: 50051
    service: liveness
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

With the built-in gRPC probe, the application must implement the matching health checking protocol. gRPC probe configuration has specific limits regarding authentication and TLS; if the health endpoint requires custom protection mechanisms, verify Kubernetes version capabilities and choose an appropriate implementation.

## 4. Designing Health Endpoints for Their Intended Purpose

An HTTP application can provide three separate endpoints:

| Example endpoint | Purpose | What should be checked |
| --- | --- | --- |
| `/startupz` | Has initialization finished? | Config parsed, schema/version compatible, needed caches/models ready |
| `/readyz` | Can it accept requests? | Listener ready, essential connection pools working, drain state not active |
| `/livez` | Is the process still operating properly? | Internal event loop/workers not deadlocked; process state self-recoverable |

Endpoint names are purely application conventions; Kubernetes does not mandate these paths. What matters is that each endpoint has a clear contract and avoids heavy operations.

### 4.1. Liveness should check local state

Liveness should be fast, stable, and focused on errors a restart can fix. For example, an application can detect a stuck event loop or an essential worker no longer making progress.

Do not check every database, queue, payment provider, and external API in liveness. If a dependency suffers an outage, all Pods can fail liveness together, get restarted, and send extra connections or retry requests right back into the failing system.

### 4.2. Readiness can consider essential dependencies

Readiness can check dependencies if without them the workload cannot handle requests properly. For example, an API only accepts order creation requests when the primary database is connected and its schema is at a compatible version.

However, classify dependencies:

- **Mandatory for every request:** may affect readiness.
- **Needed only for a secondary feature:** let the API keep serving other features if possible.
- **Dependencies supporting retry or degraded mode:** consider keeping the Pod Ready and returning controlled errors for the affected feature.
- **Unstable external services:** avoid having probes call external services too frequently or simultaneously from all Pods.

If readiness checks a dependency, use short timeouts, cache results sensibly, and limit check frequency. Avoid creating a new health check query to the database on every probe if that causes noticeable load.

### 4.3. Startup should reflect initialization state

Startup can include loading configuration, checking schema compatibility, restoring caches, or syncing initial data. Do not turn startup into an unbounded end-to-end check. If a dependency is not yet ready, the application needs retry/backoff and reasonable time limits.

## 5. Configuring Probes and Thresholds

Commonly used configuration fields:

| Field | Meaning |
| --- | --- |
| `initialDelaySeconds` | Wait time before starting the probe; a startup probe usually controls startup more clearly |
| `periodSeconds` | Interval between checks |
| `timeoutSeconds` | Maximum time to wait for a single check |
| `failureThreshold` | Consecutive failures before the probe is considered failed |
| `successThreshold` | Consecutive successes to transition from failed to succeeded; must be `1` for liveness/startup |
| `terminationGracePeriodSeconds` | Wait time for container termination on liveness or startup failure, if configured on the probe and supported by the version; otherwise uses the Pod's grace period |

Overly sensitive thresholds can cause false positives: the application only slows down briefly yet gets marked failed or restarted. Overly loose thresholds can allow real errors to persist before detection.

When selecting parameters, consider:

- Normal and peak response times.
- Cold start and warm-up durations.
- Latency of handlers and dependencies checked by readiness.
- Application self-recovery capability.
- Replica count and impact if multiple Pods fail probes together.
- Graceful shutdown duration and work that needs to finish.

Complete configuration example for an API:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: example/order-api:1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

The example uses a startup probe allowing up to roughly 150 seconds per the nominal period and failure threshold. Liveness only begins after startup succeeds. Readiness checks ability to receive traffic; liveness checks the process's ability to keep operating. Endpoints must be implemented by the application according to the described contracts.

## 6. Business Functionality Verification

### 6.1. From technical endpoints to user journeys

A `/readyz` endpoint might confirm the API connected to the database, yet still miss bugs in business logic. For instance, the API returns `200` for an order creation request while writing the wrong status, miscalculating totals, or failing to emit a worker message for the next step.

Functional checks should verify outcomes users or downstream systems need. For an order flow, a check might include:

1. Authenticate using a synthetic account dedicated to monitoring.
2. Create a test order with a unique idempotency key.
3. Verify the API returns a valid order ID and status.
4. Read the order back from the API or authoritative data store.
5. Confirm the worker processed the subsequent event if required by the flow.
6. Delete or flag test data per retention policy.

This check covers multiple components and tells whether the business journey works. It generally should not run inside each Pod's readiness probe; it typically fits better as a synthetic monitor or scheduled job.

### 6.2. Checking business invariants

Beyond verifying a successful request, verify the invariants the system must uphold. For example:

- Order total equals the sum of line items and fees per rounding rules.
- One idempotency key never creates multiple orders or multiple charges.
- A captured transaction does not revert to pending state without a compensating event.
- Balances do not go negative if business rules forbid negative balances.
- Processed messages are not executed repeatedly causing duplicate side effects.
- Read-back data reflects committed transactions.

These checks often require test data or dedicated audit queries. Do not turn a scan over all production data into a probe running every few seconds.

### 6.3. Synthetic monitoring and canary checks

Synthetic monitoring runs simulated journeys from a client perspective, either from outside the cluster or from a dedicated network vantage point. It tests DNS, TLS, gateway, authentication, API, and business outcomes on a schedule.

Canary checks can send a small fraction of test traffic to a new version, then compare latency, error rates, and business outcomes against the stable version. Canaries must use safe, distinguishable data that does not trigger real side effects.

Functional checks should be designed to:

- Use a synthetic tenant/account with restricted permissions.
- Use payment sandboxes or mock services instead of real financial transactions.
- Attach correlation IDs for tracing across logs and traces.
- Enforce idempotency so retries do not create duplicate data.
- Clean up or retain test data under a clear policy.
- Cap frequency, timeouts, and retry counts.
- Avoid logging credentials, tokens, or personal data.

## 7. Multi-Layer Checking Model

```mermaid
flowchart TD
    A[Process inside container] --> B[Startup probe: initialization complete?]
    B -->|Succeeded| C[Liveness probe: process still active?]
    B -->|Failed past threshold| X[Kubelet terminates and restarts container]
    C -->|Failed past threshold| X
    C -->|Succeeded| D[Readiness probe: can receive traffic?]
    D -->|Unready| E[Exclude Pod from serving endpoints]
    D -->|Ready| F[Service / Gateway sends traffic]
    F --> G[Functional synthetic check]
    G --> H[Verify business journey and data]
    H --> I[Metrics, logs, traces, and alerts]
```

Probes are workload lifecycle control signals; functional monitoring is a service quality observability signal. Both signal types complement each other, yet must stay focused on their goals so a single business error does not restart all Pods.

## 8. Combining with Metrics, Logs, and Traces

A failed check tells you there is an issue, but is often not enough to find root cause. Link probe results with telemetry:

| Signal | Question answered | Examples |
| --- | --- | --- |
| Probe results and Kubernetes events | What did kubelet do to the container/Pod? | Readiness failed, liveness failed, container restarted |
| Metrics | What is the severity and trend of impact? | Request rate, error rate, p95/p99 latency, CPU, memory, queue depth |
| Logs | What error did the component record? | Connection timeout, invalid config, transaction rollback |
| Traces | At which step was the request slow or failing? | Gateway → API → database → message broker |
| Synthetic results | Did users complete the journey? | Login succeeded, but checkout failed at order confirmation |

Attach consistent timestamps, service names, versions, environments, and correlation IDs for correlation. Probe logs can be noisy; avoid logging every successful check. Log details on state transitions or failures.

### 8.1. SLOs and alerts

SLOs describe service reliability targets, such as request success rates and latency below a threshold over a time window. Probes are local signals helping kubelet manage Pods; SLOs should be based on overall request experience or business journeys.

Alerts should reflect meaningful impact. For example, a brief readiness failure on one Pod can be absorbed by controllers and other replicas; if all replicas go NotReady or synthetic checkout fails repeatedly, severity is higher. Avoid alerting on every isolated probe failure without evaluating duration, rate, and blast radius.

## 9. Anti-Patterns in Health Check Design

- **Using one endpoint for both liveness and readiness without distinguishing contracts.** Can cause restarts when stopping traffic was sufficient, or leave Pods Ready when unable to serve.
- **Liveness calling databases or external APIs.** A dependency outage can restart every Pod simultaneously.
- **Readiness running full business transactions too frequently.** Generates unnecessary load and side effects.
- **Treating TCP probes as proof the application is healthy.** An open port does not prove valid request handling or accurate data.
- **Health endpoints always returning `200` even when the app is broken.** Probes lose control value and mask incidents.
- **Probes depending on endpoints routed through the very gateway being checked.** Gateway failures can fail internal probes and trigger misplaced restarts.
- **Using overly short thresholds.** Traffic spikes or brief GC pauses can trigger false positives and restart loops.
- **Not checking end-to-end business logic.** Probes stay green while users still cannot complete work.
- **Functional checks creating real data or real payments.** Monitoring causes side effects, costs, or data risks.
- **Missing correlation IDs and telemetry.** Knowing a journey failed without identifying which component caused it.

## 10. Health Check Design Workflow

1. **Define workload contract:** what must the app do before starting, while accepting traffic, and when unable to self-recover?
2. **Design startup endpoint:** return success only after essential bootstrap completes.
3. **Design liveness endpoint:** check internal state fixable by restart; do not depend on external services.
4. **Design readiness endpoint:** reflect request-handling capability and truly mandatory dependencies.
5. **Select handler and thresholds:** HTTP/TCP/exec/gRPC; set period, timeout, and failure threshold from real data.
6. **Design functional journeys:** pick critical business journeys and define outcomes to verify.
7. **Isolate test data:** use synthetic identities, idempotency, sandboxes, and cleanup.
8. **Connect telemetry:** emit metrics, logs, traces, and correlation IDs for root cause analysis.
9. **Test failures under control:** test dependency disconnection, slow startup, Pod drain, and business errors in a lab environment.
10. **Review after deployment:** measure false positives, restart counts, readiness duration, error budgets, and synthetic check cost.

## 11. Diagnosing Common Scenarios

| Symptom | Interpretation | What to check |
| --- | --- | --- |
| Pod Running but NotReady | Container runs, but readiness has not succeeded | Readiness endpoint, required dependencies, startup, events, and EndpointSlices |
| Container restarts continuously | Liveness/startup failed, process exited on its own, or OOM | `lastState`, exit code, reason, `--previous` logs, probe events, and resource limits |
| Startup probe failed | Application did not initialize in time or startup endpoint misconfigured | Cold start duration, config, migrations, timeouts, and failure threshold |
| Readiness green yet checkout fails | Probe does not cover the business journey or check is too shallow | Synthetic journey, API responses, database commits, queue/worker, and business invariants |
| All Pods NotReady together on database error | Readiness depends on database; traffic stopped across all replicas | Dependency classification, degraded mode, caches, failover, and per-feature capability |
| All Pods restart on external service error | Liveness is checking an external dependency | Move dependency check to appropriate readiness/monitoring; keep liveness local |
| Gateway returns 503 despite Pod Running | No Ready endpoints or route/backend error | Service selector, EndpointSlice, readiness, Ingress/Gateway routes, and gateway logs |
| Synthetic test fails while probes are green | Issue in external path or business logic | DNS, TLS, gateway, authentication, transactions, and end-to-end traces |

Helpful commands:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -c <container-name> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl get endpointslice -n <namespace> -l kubernetes.io/service-name=<service-name>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
```

When inspecting Deployment YAML, check `startupProbe`, `readinessProbe`, `livenessProbe`, resource requests/limits, `terminationGracePeriodSeconds`, and replica count. Do not share outputs containing Secrets or credentials.

## 12. Hands-On Labs

### Lab 1: Distinguishing the three probes

Deploy a lab API with three endpoints: `/startupz`, `/readyz`, and `/livez`. Configure a startup probe with a generous threshold, a readiness probe checking serving status, and a liveness probe checking process status.

Create scenarios: slow startup, readiness failure while the process keeps running, and liveness failure. Observe Pod Ready, EndpointSlices, restart counts, and events.

Answer: Which scenario removes the Pod from traffic? Which scenario restarts the container? How does the startup probe change when the other two probes begin?

### Lab 2: Checking mandatory dependencies

Given a lab API depending on a database, shut down the database in a test namespace and observe readiness/liveness. Design it so the API stops accepting requests needing the database without restarting continuously merely because the database is temporarily down.

Answer: Why can readiness check the database in this case while liveness generally should not?

### Lab 3: Functional check for an order journey

Create a synthetic account and test ordering flow. Write a periodic check that creates an order with an idempotency key, reads back status, and verifies worker message processing. Ensure data does not trigger real payments or deliveries and has a cleanup procedure.

Answer: Which technical endpoints can remain green while this journey fails? What data and traces need to be collected?

### Lab 4: Correlating telemetry

Attach a correlation ID to a synthetic request, then correlate results across gateway logs, API logs, database metrics, and traces. Locate the step introducing latency or business errors.

## 13. Workload Health Assessment Checklist

- [ ] Does the startup probe accurately reflect when bootstrap finishes?
- [ ] Does liveness only check internal failures fixable by a restart?
- [ ] Does readiness reflect ability to receive traffic and essential dependencies?
- [ ] Are probe handlers fast, stable, and low side-effect?
- [ ] Are timeouts, periods, and failure thresholds based on real metrics?
- [ ] Does readiness failure exclude endpoints from new traffic as expected?
- [ ] Does the application support degraded mode when a secondary dependency fails?
- [ ] Are there functional checks for critical business journeys?
- [ ] Do synthetic tests use test identities/data and idempotency?
- [ ] Do functional checks verify read/write persistence and background tasks?
- [ ] Are metrics, logs, traces, and correlation IDs sufficient for diagnosis?
- [ ] Are alerts based on impact and SLOs rather than a single isolated probe failure?
- [ ] Have slow startup, dependency outages, draining, and restarts been tested in a lab environment?

Learners have mastered this topic when they can design startup/readiness/liveness probes for their intended purposes, explain how each probe affects traffic and container lifecycles, and build functional checks verifying business journeys across multiple components. This combination separates a merely running Pod from a service genuinely capable of serving users properly.
