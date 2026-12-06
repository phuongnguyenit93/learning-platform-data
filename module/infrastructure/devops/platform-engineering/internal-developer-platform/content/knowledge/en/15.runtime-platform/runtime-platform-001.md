# Providing a Runtime Contract for Services, Background Workers, and Scheduled Jobs

## 1. The Runtime Platform Is an Internal Product, Not Just a Cluster

In an **Internal Developer Platform (IDP)**, developers expect to be able to choose a golden path, create an application, request resources, and deploy without having to learn all of Kubernetes, CI/CD, IAM, networking, observability, and operational procedures on their own. The platform team should not simply hand over a cluster and ask teams to figure out every difference in how applications run by themselves.

A core capability of an IDP is the **runtime platform**: providing a clear **runtime contract** between the application and the platform. The contract defines what conditions an application must comply with in order to be operated and what capabilities the platform guarantees to provide within the published scope.

For example, the Checkout team has three components:

- `orders-api`: receives HTTP requests and returns results with low latency.
- `payment-events-worker`: consumes events from a queue and processes them asynchronously.
- `daily-reconciliation`: runs reconciliation once per day on a schedule.

All three need trusted images, a service identity, logs, secrets, quotas, alerts, and a deployment mechanism. However, their processing models, health, retries, scaling, and success criteria **differ significantly**. A "container with port 8080" contract is not expressive enough for a worker or a scheduled job.

**Key idea:** developers describe the **workload runtime intent**; the platform translates that intent into appropriate resources, enforces guardrails, and returns verifiable operational information. The contract must be clear about what is standardized, what the application owns, and when exceptions are required.

### After this lesson, you will be able to

1. Distinguish online services, background workers, and scheduled jobs by execution behavior.
2. Design a shared declarative contract alongside workload-specific fields for each workload type.
3. Accurately define startup, health, shutdown, retry, concurrency, idempotency, and deadlines.
4. Connect the runtime contract with the service catalog, project templates, self-service APIs, policies, and observability.
5. Design creation/deployment flows and verify actual state across environments.
6. Evaluate safety, cost, reliability, and developer experience through acceptance criteria.

## 2. Three Workload Types, Three Operational Semantics

| Attribute | Online service | Background worker | Scheduled job |
| --- | --- | --- | --- |
| Trigger | HTTP/gRPC request or direct connection | Message/event/task in a queue/stream | Schedule, time event, or manual trigger command |
| Behavior | Typically runs continuously, serving requests | Polls/subscribes, processes multiple tasks | Creates a single run with a start/end point |
| Input | Request with timeout, identity, schema | Message with ID, payload, and metadata | Scheduled timestamp, data window, run parameters |
| Success | Request processed correctly according to contract | Message processed and acked with proper semantics | Run completes before deadline with reconcilable output |
| Failure | Error response, timeout, crash | Retry, requeue, dead-letter, poison message | Bounded retry, job failed, next scheduled run |
| Health | Readiness/liveness, latency/error | Liveness, broker connectivity, backlog/lag, and progress | Most recent run status, duration, missed deadlines |
| Scaling | By CPU, traffic, or appropriate metrics | By queue depth, lag, throughput, downstream limits | By number of concurrent runs and quota |
| Stopping | Stop accepting requests, drain, shutdown | Stop receiving messages, complete or hand off in-flight work | Allow run to finish, cancel/timeout per policy |
| Specific concerns | Traffic routing, rollout, backpressure | Delivery semantics, idempotency, DLQ | Timezone/DST, overlapping schedules, missed runs |

All three are **application classes supported by the IDP**, not three fixed Kubernetes resource kinds. The platform may use Kubernetes Deployment/Job/CronJob, serverless, a queue consumer service, or a managed scheduler system. **The contract needs to remain stable for developers** while the underlying implementation mechanism can evolve in a controlled way.

### Do not confuse execution model with programming language

A Node.js program can run as an API, a worker, or a job. The workload type is determined by **execution behavior and conventions**, not by the framework or directory name. Even the same repository can contain multiple workloads with separate identities, resource profiles, and deployment lifecycles.

## 3. What Layers Does a Runtime Contract Consist Of?

A useful runtime contract is not just a YAML schema diagram. It consists of at least four layers:

1. **Declarative interface:** developers declare the workload type, artifact, ports, event sources, schedule, and resource limits via templates, manifests, or APIs.
2. **Behavioral obligations:** the application must start up, serve probes, handle stop signals, ack messages, exit with appropriate exit codes, or emit telemetry according to the workload type.
3. **Platform guarantees:** the platform provides identity, supported runtimes, quota-bounded resources, logging/monitoring, networking, rollouts, policies, and a way to inspect status.
4. **Operational boundaries:** who is responsible when errors occur, SLO scope, support, version compatibility, deprecation, and exceptions.

### Distinguishing intent, desired state, and observed reality

| Layer | Example for `orders-api` | Data source |
| --- | --- | --- |
| **Intent** | "Run HTTP API, port 8080, small profile, private ingress" | Manifest/runtime contract declared by the application team |
| **Desired state** | Replicas 2, image digest D2, controlled route | GitOps or the platform's control plane |
| **Observed state** | 2/2 ready, route receiving traffic, image D2 deployed | Kubernetes/provider, health, and telemetry |
| **Service outcome** | Requests succeed, latency is within SLO | Metrics, traces, and verification tests |

A schema-valid manifest **does not prove** the workload is running. A container in `Running` state also **does not prove** business requests are succeeding. When displaying "Ready" in the portal, the platform must publish which conditions were verified.

### The contract should have a shared core and specialized sections

The shared part includes `serviceRef`, `ownerRef`, approved image artifact, environment, identity, config/secret references, resource profile, telemetry, and rollout policy. The specialized part includes `http` for an online service, `queue` for a worker, or `schedule` for a job.

Do not force developers to enter hundreds of Kubernetes parameters in the project creation form. Most configuration should have **safe defaults** and a few controlled extension points; sensitive decisions must be enforced by the policy engine.

## 4. Designing a Declarative Contract by Workload Classification

Below is an example of an **internal schema defined by an organization**, not built-in YAML from Backstage, Kubernetes, or a specific product. It illustrates how to accept a unified contract with workload-specific fields.

### 4.1. Online service

~~~yaml
# runtime-service.yaml - IDP contract example
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workloadType: onlineService
  environment: dev
  artifact:
    image: registry.example.internal/checkout/orders-api
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: small
    replicas:
      min: 2
      max: 6
  identity:
    serviceAccountRef: orders-api-dev
  network:
    exposure: internal
    http:
      port: 8080
      readinessPath: /readyz
      livenessPath: /healthz
  observability:
    serviceName: orders-api
    profile: standard-http
~~~

Domain names, images, and digests are **illustrative placeholders**. A real system needs to resolve the digest from a verified artifact, check quotas, and map to an approved profile, rather than blindly trusting every field in the manifest. If the application runs in Kubernetes, probes must point to the exact port and behavior the application exposes.

### 4.2. Background worker

~~~yaml
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: payment-events-worker
  ownerRef: group:default/team-checkout
spec:
  workloadType: backgroundWorker
  environment: dev
  artifact:
    image: registry.example.internal/checkout/payment-worker
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: small
    scaling:
      metric: queueBacklog
      minReplicas: 1
      maxReplicas: 8
      targetMessagesPerReplica: 20
  queue:
    bindingRef: checkout-payment-events-dev
    deliveryAssumption: at-least-once
    processingTimeoutSeconds: 120
    maxAttempts: 5
    deadLetterBindingRef: checkout-payment-events-dlq-dev
  identity:
    serviceAccountRef: payment-worker-dev
  observability:
    serviceName: payment-events-worker
    profile: standard-worker
~~~

In this example, `bindingRef` only points to a binding provisioned and authorized via the provisioning API. The platform must define the actual broker semantics. The `deliveryAssumption` field describes the application's processing contract; **it cannot automatically turn a broker into an at-least-once guarantee** if deployment and configuration are unsuitable.

### 4.3. Scheduled job

~~~yaml
apiVersion: idp.example/v1
kind: RuntimeWorkload
metadata:
  name: daily-reconciliation
  ownerRef: group:default/team-finance
spec:
  workloadType: scheduledJob
  environment: dev
  artifact:
    image: registry.example.internal/finance/reconciliation
    digest: "sha256:<digest-da-kiem-chung>"
  execution:
    runtimeProfile: batch-small
    timeoutSeconds: 1800
    retryLimit: 2
  schedule:
    cron: "0 2 * * *"
    timeZone: Etc/UTC
    concurrency: Forbid
    missedStartPolicy: skip-after-deadline
    startDeadlineSeconds: 600
  observability:
    serviceName: daily-reconciliation
    profile: standard-batch
~~~

A field such as `missedStartPolicy` here is part of a **custom-defined IDP contract**. If the backend implements it using a Kubernetes CronJob, it must map to the capabilities supported by the controller and publish the actual limits; do not assume every provider supports the exact same policy.

### Schema validation differentiated by type

| `workloadType` | Required fields | Fields that should not be accepted |
| --- | --- | --- |
| `onlineService` | `network.http.port`, probe contract, and rollout strategy | `schedule.cron`, DLQ-only settings |
| `backgroundWorker` | `queue.bindingRef`, completion/ack semantics, retry policy | Default public HTTP ingress, cron |
| `scheduledJob` | `schedule.cron` or valid trigger mechanism, timeout, concurrency | Continuous request-serving ingress, queue consumer autoscale |
| All | Owner, artifact, identity, resource profile, environment, telemetry | Arbitrary permissions bypassing policy or out-of-schema values |

The API should **reject conflicting combinations** rather than silently ignoring fields. Schema versions and compatibility must be published, because limits may change when the IDP deploys to a different engine.

## 5. Online Service: Request-Serving Contract and Process Lifecycle

For HTTP/gRPC services, the platform typically guarantees a deployed endpoint that can be routed per policy and whose state can be observed. The application must have clear behavior regarding startup, health, timeouts, and graceful termination.

### 5.1. Startup, readiness, and liveness

- **Startup:** the process loads configuration, validates minimum requirements, initializes listeners, and completes startup work. A startup probe can protect a slow startup phase in engines that support it.
- **Readiness:** indicates whether the instance can **currently accept new requests**. When draining or not yet ready, it should report not ready so routes/load balancers stop sending new traffic per the platform mechanism.
- **Liveness:** indicates whether the process is in a state that requires a restart to recover. Do not turn liveness into a direct call to a flaky database that triggers mass restarts during a dependency outage.
- **Business health:** metrics and synthetic/contract tests verify that critical requests work, which is different from a probe returning HTTP 200.

In Kubernetes, for example, probes have different configurations and semantics. The IDP contract should describe **the path or check provided by the application** and **the intent** of each probe, rather than just requiring every service to have a YAML file.

### 5.2. Receiving and handling stop signals

A safe shutdown sequence typically includes:

1. The instance receives a prepare-to-stop signal (`SIGTERM` or equivalent event).
2. The application transitions readiness to not ready and stops accepting new requests.
3. In-flight requests complete or terminate according to the published deadline.
4. The application flushes telemetry and closes connections within the allowed time.
5. The process exits; if the deadline is exceeded, the runtime may force-kill it.

**Not every load balancer stops sending traffic immediately when readiness changes.** Lifecycle hooks, connection draining, idle timeouts, and grace periods must be coordinated appropriately for the provider; test with real traffic rather than relying on theory alone.

### 5.3. An example Deployment on Kubernetes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

This is an **illustrative snippet**, not a complete production manifest. You must replace the real digest; filesystem configuration, image user, CPU limits, Service/Ingress, NetworkPolicy, service account, security profile, and probe values must follow concrete policies. `runAsNonRoot` only works if the image is compatible; `allowPrivilegeEscalation: false` does not by itself solve every security requirement.

### 5.4. Edge cases

- Services holding long-lived WebSockets/streams need suitable shutdown and routing; a short grace period can sever connections.
- APIs performing write operations need idempotency or valid transactions when clients retry after a timeout.
- Services with slow startup dependencies need to avoid continuous restart loops.
- Public ingress requires authentication, TLS, rate limiting, WAF, or network guardrails based on data classification—never make an application public just because it has an HTTP port.

## 6. Background Worker: Asynchronous Task Processing Contract

Workers typically **do not receive HTTP traffic like online services**. They pull tasks from a queue/stream, execute side effects, and acknowledge completion to the broker. The runtime contract must specify how duplicate messages, transient errors, unrecoverable errors, and shutdowns are handled.

### 6.1. Delivery semantics and application responsibility

Most asynchronous consumption flows must prepare for **message redelivery**. For example, a worker writes a result to the database and crashes before acknowledging the message; the broker may redeliver that message. If the handler increments a balance or sends an email again without checking idempotency, business logic is duplicated.

Design with the assumption of **at-least-once or the actual semantics published by the broker**, acknowledge messages after committing side effects, and use idempotency keys for business operations. Never promise end-to-end "exactly once" simply because the broker supports transactions or idempotent producers: effectiveness against databases, downstream APIs, and emails still has to be proven.

~~~mermaid
sequenceDiagram
    participant Q as Queue/Broker
    participant W as Worker
    participant DB as Business Store
    Q->>W: Message (messageId, businessKey)
    W->>DB: Check idempotency / process in transaction
    DB-->>W: Committed or already processed
    W->>Q: Ack after commit confirmation
    Note over W,Q: Crash before Ack can lead to redelivery
~~~

### 6.2. Retry and dead-letter policy

| Scenario | Expected behavior |
| --- | --- |
| Transient network error | Retry with backoff/jitter within the allowed attempt count |
| Overloaded dependency | Reduce concurrency/apply backpressure; do not flood retries |
| Permanently invalid message schema | Quarantine or route to DLQ with a controlled reason code |
| Side effect committed, Ack failed | Redelivery creates no duplicate business effect |
| Worker crashes mid-task | Broker lease/visibility timeout or recovery semantics reprocess |
| Message exceeds processing limit | Timeout, retry, or route to investigation per policy |
| Queue empty for long periods | Worker is not marked unhealthy simply because no messages arrive |

A DLQ is not a trash bin to ignore. It needs an owner, alerts, retention, role-scoped inspection, and a **controlled replay** process. Replay must not create duplicate side effects or bypass security rules.

### 6.3. Idempotent processing pseudocode

~~~typescript
// Illustrative example; queue and store interfaces depend on implementation.
async function processMessage(message: PaymentMessage) {
  const key = message.businessEventId;

  // Business state persistence must enforce uniqueness/transaction protection.
  const result = await businessStore.applyOnce(key, async (tx) => {
    return tx.recordPaymentEvent(message.payload);
  });

  if (!result.committed && !result.alreadyApplied) {
    throw new Error("Uncertain business transaction outcome");
  }
}

async function onDelivery(delivery: QueueDelivery) {
  try {
    await processMessage(delivery.message);
    await delivery.ack();
  } catch (error) {
    await delivery.retryOrDeadLetter(error); // Bounded policy at broker/worker
  }
}
~~~

This is **pseudocode**, not a specific API for Kafka, RabbitMQ, SQS, or any particular library. `applyOnce` must genuinely enforce uniqueness/transactions where side effects occur; how `ack`, visibility timeouts, and DLQ routing work varies by broker. For side effects spanning multiple systems, consider transactional outbox, workflow state, and reconciliation instead of an imaginary single transaction spanning everything.

### 6.4. Worker shutdown and scaling

When scaling down or deploying a new version, a worker should:

1. Stop fetching new messages and pause the consumer/polling as appropriate for the broker.
2. Allow in-flight tasks to complete within the grace period or cancel at a safe checkpoint.
3. Ack/nack/requeue per contract; renew leases if processing takes long and the broker supports it.
4. Flush logs/telemetry, close connections, and exit.
5. On restart, process redelivered messages idempotently.

Autoscaling based on queue depth can reduce backlog, but concurrency must not increase unboundedly if the database/downstream can only handle a small load. Some brokers also require partition assignment, rebalancing, or consumer group limits. The platform needs to support extension points tailored to the queue source and application team policies.

## 7. Scheduled Job: Time, Completion, and Safe Re-runs Contract

A **scheduled job** differs from an online service because each run has a start/end point, a success/failure status, and an expected schedule. Unlike a worker, it does not necessarily wait on messages; a scheduler triggers a job instance on a published schedule.

### 7.1. A schedule contract must be clearer than a cron expression

At a minimum, specify:

- **Schedule expression** and **time zone** as interpreted by the actual provider.
- **Start deadline:** if the scheduler is disrupted, how late can a run still meaningfully start?
- **Concurrency policy:** allow overlapping runs, skip the new run, or replace the old run.
- **Run timeout/deadline:** what is the maximum duration the job may run?
- **Retry limit/backoff:** how transient errors are retried; do retries create duplicate side effects?
- **Idempotency/run key:** a logical period such as a reconciliation date might be triggered twice.
- **History/retention:** how long are logs, results, output artifacts, and job objects retained?
- **Manual trigger/backfill:** who can re-run past dates and what limits apply to blast radius?

Phrases like "every day at 02:00" are not enough to distinguish UTC dates, local time, and Daylight Saving Time (**DST**) transitions. When strict consistency around data buckets is needed, choose an explicit time zone and period key, with rules for repeated or skipped hours.

### 7.2. Kubernetes CronJob example

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconciliation
spec:
  schedule: "0 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.internal/finance/reconcile@sha256:REPLACE_WITH_REAL_DIGEST
              resources:
                requests:
                  cpu: 100m
                  memory: 128Mi
                limits:
                  memory: 512Mi
              securityContext:
                runAsNonRoot: true
                allowPrivilegeEscalation: false
~~~

This YAML snippet illustrates **common Kubernetes fields when supported by the cluster version**; verify the actual controller/version, image digest, identity, network, and quotas. With `concurrencyPolicy: Forbid`, a scheduled run may be **skipped** while the previous run is still active; this differs from queuing every run until it executes. `Replace` may interrupt the previous run; `Allow` may run overlapping jobs. None of these policies automatically provides exactly-once business processing.

### 7.3. Designing idempotency by business period

When reconciling revenue for 2026-12-01, the job should use a business key such as `reconciliation:2026-12-01` and a single status record for the logical run. When the scheduler triggers twice or an operator backfills, the workflow checks whether the run is already completed, in progress, or eligible for replay. Distinguish:

- **Scheduled time:** when the run was supposed to start.
- **Actual start time:** when execution actually began.
- **Business period:** the data window to process, which may differ from both timestamps above.

Using `now()` to derive the business date on every retry can cause the same run to process two different dates across midnight. Pass or record an **immutable period key** when creating the run, with an explicit time zone.

### 7.4. "Run succeeded" is not just exit code 0

A job can exit 0 even if it processed only partial data or failed to emit output per contract. The application team must define business invariants, expected record counts, checksums or watermarks, and completion reporting. The platform should record `runId`, start/end, exit status, retry count, deadline, and observable business outcomes, but it cannot infer reconciliation correctness without a contract from the owner.

## 8. A Shared Lifecycle Model with Different Final Criteria

The platform can provide a unified state model for portal display; however, it must distinguish **provisioning status**, **rollout status**, and **task execution status**.

~~~mermaid
flowchart TD
    A[Runtime request] --> B[Validate owner, quota, policy]
    B --> C[Resolve image, config, identity]
    C --> D[Reconcile desired resource]
    D --> E{Kind?}
    E -->|onlineService| F[Rollout + readiness + routing]
    E -->|backgroundWorker| G[Consumer running + broker connectivity]
    E -->|scheduledJob| H[Schedule registered + test run if requested]
    F --> I[Observe service traffic SLI]
    G --> J[Observe lag, retries, DLQ]
    H --> K[Observe each run, lateness, completion]
~~~

The platform should publish states such as `ACCEPTED`, `VALIDATED`, `PROVISIONING`, `CONFIGURED`, `ACTIVE`, `DEGRADED`, `FAILED` with **per-workload definitions**. For example:

- An online service may only be considered `ACTIVE` when endpoints/routes and replicas pass readiness per contract.
- A worker may be `ACTIVE` when the consumer has started with the right binding, but that does not prove business messages succeed; separate SLIs are needed.
- A scheduled job may be `SCHEDULED` when the schedule is registered while the first run has not arrived yet; do not attach a fake "RUN_SUCCESS".

A scheduled job **having no running pod between schedules** is normal, unlike an API Deployment losing all its replicas. Therefore, alerting and status rules must not be applied uniformly in a mechanical way.

## 9. Resources, Placement, Isolation, and Autoscaling by Workload

Providing a runtime responsibly means the platform must manage quotas, placement, and reasonable isolation levels; developers simply select an approved **resource profile** rather than requesting arbitrary cloud capabilities.

| Aspect | Online service | Worker | Scheduled job |
| --- | --- | --- | --- |
| Requests/limits | Based on load and latency | Based on cost/task and throughput | Based on peak memory, run duration |
| Scale | Replicas/HPA based on CPU/traffic/custom metrics | Queue depth/lag, max concurrency, downstream capacity | Parallelism, concurrency policy, and job quota |
| Availability | Multiple replicas, zone/pod spread when SLO requires | Consumer group and recovery capability | Bounded retries, fallback/backfill schedule |
| Capacity guardrail | Traffic limit and max scale | Broker/downstream protection | Concurrent run cap, per-run deadline |
| Placement | Region, topology, network | Close to broker/data, network policy | Dedicated batch pool or lower priority per policy |
| Cost | Idle capacity and autoscale | Polling/scale-to-zero matching semantics | Duration × resources per run |

### Resource profiles are a contract, not "one size fits all"

For example, `small` can map to default CPU/memory requests and limits, but there must be **valid bounds per workload**, overcommit warnings, and an exception request mechanism. A `batch-small` with a long deadline differs from a low-latency `small` API; cost/priority must be decided by policy.

In Kubernetes, **requests** primarily affect scheduling and resource sharing; **limits** cap usage according to actual CPU/memory mechanisms. Never claim that setting a CPU limit always improves performance; a limit that is too low can cause throttling and increase latency.

### Scale-to-zero does not apply equally

Workers can scale to zero if the queue scaler and broker integration guarantee no lost notifications, though cold starts/latency still occur. Online services may support scale-to-zero in some runtimes, but SLOs and availability must be evaluated. Scheduled jobs inherently run only when triggered; do not enforce a blanket "min replicas = 1" that forces jobs to stay running outside their schedule.

## 10. Service Identity, Configuration, Secrets, and Networking Are a Shared Contract

An IDP should not let templates hardcode cloud credentials or create static secrets in repositories. **Workload identity** and **secret references** must be governed through policy, provisioning, and providers.

### Minimum conventions

- Each workload has its own per-environment workload identity, never sharing a common admin token.
- Access is restricted strictly to queues, databases, buckets, APIs, and secrets matching the owner/scope.
- Short-lived credentials or federation/workload identity when supported by the environment; never embed private keys into images.
- Config and secrets are separated. Config can be declared in the repo; secret values stay in a secret manager or protected mechanism.
- Network egress/ingress has safe defaults. Workers and jobs do not need public ingress just because they run in containers.
- Data classification drives region, log retention, volume encryption, and observability permissions.

Example of referencing a secret in a Kubernetes Deployment:

~~~yaml
env:
  - name: PAYMENT_API_ENDPOINT
    value: "https://payment.internal.example"
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payment-worker-credentials
        key: token
~~~

This is an example of **reading a secret from a Kubernetes Secret**, which does not mean it is always the best security option: Kubernetes Secrets still require encryption at rest, RBAC, creation/edit permissions, rotation, and appropriate distribution policies. Where workload identity supports calling APIs without static tokens, prefer avoiding long-lived tokens.

### Do not treat template configuration as policy enforcement

Even if a template generates `runAsNonRoot`, a team can edit the manifest afterward. The platform must use CI policy, admission/IAM/network/provider rules as appropriate to **block non-compliant changes at the enforcement point**. Likewise, an API request with a syntactically valid `ownerRef` does not prove the caller is authorized to create resources for that team.

## 11. Artifacts, Deployment, and the Boundary Between Build and Run

A runtime contract is only meaningful if you know **which artifact is actually running**. A project template can generate a `Dockerfile` and workflow, but the platform runtime should receive built/scanned/approved artifacts identified immutably.

### Recommended release chain

1. The application team modifies source, runs tests, and builds the image/package.
2. CI checks dependencies, secrets, policies, and provenance/SBOM per rules.
3. The artifact is pushed to the registry and identified by **digest/immutable revision**.
4. CD or GitOps writes the desired state for the target environment along with approved config/identity.
5. The runtime reconciles the artifact to infrastructure, verifying rollout, health/lag/job registration depending on type.
6. The portal displays source version, artifact digest, desired/observed state, and links to logs/dashboards.
7. During canary/rollback, shifting revisions must follow per-environment permissions and policies.

### Avoid "rebuilding" inside runtime provisioning

A `create workload` flow should not arbitrarily install packages from the internet and build source with cluster-admin privileges. Separating untrusted build environments from protected deployment environments provides provenance, reproducibility, and scoped credentials. If the IDP offers source-to-image, the build process still needs sandboxing and a clear output contract, never arbitrarily mixed with production privilege grants.

### Rollback capabilities by workload type

- API: image rollback is possible on failure, but API/data compatibility and in-flight requests must be checked.
- Worker: old and new versions may process the same queue concurrently during rollout; message schemas and consumption compatibility are required.
- Scheduled job: rolling back the image only affects future runs if not yet triggered; in-progress runs and written outputs require separate recovery mechanisms.

**Code rollback does not automatically roll back data or side effects.** Database migrations, message acks, and batch outputs must be handled by the application/owning team's procedures.

## 12. Connecting the Runtime Contract with Project Templates and Self-Service APIs

At the experience layer, developers do not need to know every resource detail, but they need to see meaningful choices and results.

### A runtime workload creation flow

~~~mermaid
sequenceDiagram
    participant D as Developer Portal
    participant A as Self-service API
    participant P as Policy + Identity
    participant T as Template/Runtime Registry
    participant C as Control Plane
    participant R as Runtime Provider
    participant S as Service Catalog
    D->>A: Create workload (kind, owner, profile)
    A->>P: Validate caller + scope + quota
    A->>T: Resolve supported contract/template version
    T-->>A: Version + approved capabilities
    A->>C: Operation ID + desired workload
    C->>R: Reconcile resources with scoped identity
    R-->>C: Provider resource IDs + observed status
    C->>S: Register/update component & links
    C-->>A: Operation state + actual outputs
    A-->>D: Repo/deployment/catalog/dashboard URLs
~~~

### Illustrative API payload

~~~json
{
  "templateId": "node-http-service",
  "service": {
    "name": "orders-api",
    "ownerRef": "group:default/team-checkout"
  },
  "runtime": {
    "kind": "onlineService",
    "environment": "dev",
    "profile": "small",
    "exposure": "internal"
  },
  "idempotencyKey": "request-8127"
}
~~~

This is an **illustrative internal schema**. The backend must verify actual caller identity instead of trusting `ownerRef` from the request, confirm the resource profile/visibility is allowed, and return an `operationId` with status. When a step like catalog registration fails after the Deployment already exists, the API must surface **partial failure** and support safe retries rather than recreating all resources.

### Output contract for developers

| Output | Why it is needed |
| --- | --- |
| `serviceRef` / catalog entity | Find owner, docs, dependencies, and lifecycle |
| `workloadId` / provider resource ID | Support operations, reconciliation, audit |
| `environment` and `revision` | Know which workload revision is deployed |
| Endpoint/queue binding/schedule ref | Matches the workload type; never guess URLs |
| CI/CD run link | View build, policy, and rollout |
| Logs, metrics, traces, dashboard | Investigate and measure behavior |
| Current operation status | Know whether provisioning, pending, ready, or failed |
| Runbook and support route | Know who is responsible when incidents occur |

Output data must be read back from the provider/catalog; **do not construct URLs by string concatenation and declare them ready**.

## 13. The Service Catalog as a Runtime Lifecycle Dashboard

The service catalog is not just a list of repositories. It should help developers and operations teams understand **which workloads a service owns**, who owns them, environment statuses, dependencies, and incident escalation paths.

### Suggested entity model

A business component can link to multiple runtime workloads. For example:

~~~text
Component: checkout-platform
Owner: team-checkout
Repository: example-org/checkout-platform

Workloads:
  - orders-api
    kind: onlineService
    envs: dev, staging, production
    ingress: internal
    status: healthy
  - payment-events-worker
    kind: backgroundWorker
    envs: dev, production
    queue: checkout-payment-events
    status: running, lag monitored
  - daily-reconciliation
    kind: scheduledJob
    envs: dev, production
    schedule: 02:00 UTC
    status: scheduled, last run outcome available
~~~

This is a **conceptual representation**, not an assertion that any specific catalog product supports these fields out of the box. Custom entity kinds, relations, or schema-validated annotations may be needed. Catalog metadata should link to the provider source of truth to avoid a repo claiming "healthy" from last week while the runtime is failing.

### Links that should be present

- Ownership and runtime support profile.
- API route or queue/job binding, with appropriate view permissions.
- Deployment revision, current image digest, workload configuration version.
- Logs/traces/metrics, alerts, SLOs, and incident runbooks.
- Dependencies and data classification/region.
- Template/contract version in use and deprecation notices.

Sensitive values such as secrets, tokens, raw payloads, or personal data must not be placed in the catalog. Being "registered" in the catalog also does not replace verifying **actual running state**.

## 14. Contract-Based Observability: Shared Telemetry, Specialized Signals

The platform should provide OpenTelemetry or an equivalent standardized signals/logs mechanism, but **must not apply the exact same set of SLIs to every workload**.

| Workload | Key signals | Example alert criteria |
| --- | --- | --- |
| API | Request rate, error rate, latency distribution, saturation, readiness | Error budget burn, latency exceeding target |
| Worker | Queue depth, oldest message age, processing duration, success/retry/DLQ, consumer lag | Sustained lag growth, DLQ entries, throughput drop |
| Scheduled job | Scheduled vs actual start, run duration, completed/failed, missed runs, last successful logical period | Period not completed by deadline |
| Shared | CPU/memory, restarts, OOM, image revision, config version, deployment errors | Resource pressure, crash loop, failed rollout |

**Avoid drawing conclusions from a single metric.** Queue depth 0 can be normal when there are no tasks. A job having no pods between schedules is also normal. An API returning readiness 200 does not prove business request error rates are within SLO.

### Example organization-defined metric names

~~~text
http_server_request_duration_seconds{service_name="orders-api",route="/orders"}
worker_messages_processed_total{service_name="payment-events-worker",outcome="success"}
worker_oldest_unprocessed_age_seconds{service_name="payment-events-worker"}
scheduled_job_last_success_timestamp_seconds{job_name="daily-reconciliation"}
scheduled_job_run_duration_seconds{job_name="daily-reconciliation",result="success"}
~~~

Names and labels are illustrative only; in actual implementation, align with the **semantic conventions/metric naming** of your telemetry stack. Do not put unbounded `userId`, request ID, order ID, or message ID into metric labels because cardinality can explode; use access-controlled tracing/logging to correlate details.

### Tracing across workload types

An HTTP request can emit an event for a worker, which then writes results reconciled by a scheduled job. Where middleware/SDKs support it, propagate trace context according to standard trace context propagation across the broker, without letting missing trace context break business logic. **Correlation ID** and business key must be distinguished: traces serve observability, while idempotency keys serve correctness.

## 15. SLOs and Responsibility When a Workload Fails

The runtime contract needs to define **platform-committed SLOs** and **service-owner-committed SLOs**. API business success cannot be guaranteed solely because Kubernetes is healthy; nor can a queue provider outage be blamed on business logic when the broker fails.

### Responsibility layering

| Surface | Platform Team primary responsibility | Application/Service Owner primary responsibility |
| --- | --- | --- |
| Runtime availability | Cluster/runner/service discovery per published SLO | App handlers, dependencies, and behavior |
| Deployment path | Control plane, GitOps/CD integration, artifact policy | Application version and rollout decisions |
| Resources/quotas | Profiles, scheduling, capacity planning, and policy | Selecting appropriate profile, app tuning |
| HTTP behavior | Routing/load balancer infrastructure | Endpoints, readiness semantics, request correctness |
| Queue/broker integration | Broker capability, bindings, and metric exposure | Handler idempotency, retry semantics, DLQ triage |
| Scheduler | Trigger mechanism, schedules, and job status | Per-run correctness, business deadlines |
| Telemetry | Collector/backend, defaults, and base dashboards | Business instrumentation, SLOs, runbooks |
| Security | Identity, admission, secret distribution, network guards | Data handling, code, libraries, and required permissions |

A responsibility can be shared in small organizations, but the contract still needs **who investigates first**, **who fixes the source of failure**, and **when to escalate**. On-call schedules must be based on real teams/configurations, not auto-generated from service names.

### Examples of verifiable SLOs

- Online service: within the published window, the proportion of valid requests succeeding per business definition and latency stays below threshold.
- Worker: a target proportion of valid tasks is processed within enqueue-to-completion time; DLQs stay within threshold and have active triage.
- Scheduled job: each business period completes before its deadline; alerts trigger on missed runs or lagging last successful periods.
- Platform: the provisioning API accepts/completes operations within committed times when providers are available; the deployment controller reflects desired state within operational bounds.

Do not invent "99.9%" or "under 200 ms" as universal default IDP commitments. Target values must be agreed upon between the platform product and service teams based on real demand, capacity, and cost.

## 16. Guardrails and Runtime Policies by Workload Type

The **golden path** must reduce risk without removing autonomy. Policies should be clear, justified, and enforced at authoritative points.

| Policy | Online service | Worker | Scheduled job |
| --- | --- | --- | --- |
| Workload identity and least privilege | Required | Required for broker/downstream | Required when job accesses data |
| Approved image/provenance | Yes | Yes | Yes |
| Resource profile/quota | Requests, replicas, autoscale max | Worker count/concurrency, queue quota | Run parallelism, timeout, compute budget |
| Network ingress | Internal/public selection per approval | Private/none by default | Private/none by default |
| Data classification | TLS/access/log redaction | Message payload/retention/DLQ | Output/period data/retention |
| Restart/retry guard | Prevent crash-loops and infinite retries | Bounded retries, poison handling | Bounded attempts, deadlines |
| Telemetry/ownership | Route/error/latency and owner | Backlog/DLQ and owner | Last run/deadline and owner |

**Policy-as-code in CI** catches misconfigured files early, but authorization/quota/admission must also be enforced at the self-service API, CD/provider, and runtime where operations cause side effects. A manifest generated from a standard template can be edited later, so do not treat "initial file was valid" as permanent proof of compliance.

### Handling exceptions

A specialized online service with long-lived WebSockets may need a longer grace period; an ML worker may need GPUs; a reconciliation job may have a 6-hour deadline. The IDP should provide **extension points and an approval path**: recording reason, owner, scope, expiration, and extra verification checks. If every request requires a manual ticket, the platform is not yet delivering true self-service value.

## 17. Upgrading the Runtime Contract Without Breaking Running Services

When the platform releases `idp.example/v2`, do not assume `v1` manifests will automatically migrate and all workloads will stay compatible. **Versioning, a compatibility matrix, and a migration path** are required.

| Change | Risk | Plan |
| --- | --- | --- |
| Rename `execution.runtimeProfile` | Old repos fail to parse | API version/schema migration, time-boxed alias |
| Change readiness defaults | Pods fail to receive traffic | Test against golden repos and roll out by cohort |
| Upgrade base image/toolchain | Runtime incompatibility | Build/test consumer apps, image scanning |
| Change broker delivery policy | Duplicate messages or stalled progress | Contract tests, replay/idempotency review |
| Change scheduler time zone | Business period may shift | Scheduled migration, DST and period key checks |
| Change quota/autoscale defaults | Cost/latency and downstream overload | Impact preview, notify owners |
| Upgrade shared IaC/Helm module | Resource diffs and replacement risk | Plan, approval, canary, rollback/roll-forward |

**Contract version, template version, deployment version, and image digest are distinct entities.** Upgrading a template only affects future project creations unless a separate update mechanism exists; upgrading a central runtime API can immediately break existing consumers if backward compatibility is not preserved.

For breaking changes, support a v1/v2 coexistence period, controlled adapters, or migration PRs/codemods, with a published support window and telemetry measuring how many consumers remain on the old contract.

## 18. Testing the Contract Before Publishing a Golden Path

A runtime contract must be tested **like a product**, not just checked to see if the schema parses. The platform team needs to test both template outputs and real runtime operations in a sandbox.

### Acceptance matrix

| Check | API | Worker | Scheduled job |
| --- | --- | --- | --- |
| Schema and input validation | Valid port/probes | Valid binding/concurrency | Valid cron/timezone/deadline |
| Build from template | Compiles and passes tests | Compiles and passes tests | Compiles and passes tests |
| Sandbox deployment | Real endpoint/route | Consumer connects to test broker | Schedule/job registers properly |
| Health/lifecycle | Readiness and graceful shutdown | Drain, ack/nack/requeue | Exit code, timeout, job status |
| Failure semantics | Downstream timeout does not crash-loop | Redelivery, DLQ, retry | Missed run, overlap, backfill |
| Autoscaling/quota | HPA/route test | Backlog/lag scaling, downstream cap | Parallelism and deadline |
| Security/policy | Image, identity, ingress | Queue secret, egress, DLQ access | Data and retention |
| Observability | Request rate/error/latency | Throughput, lag, retries, DLQ | Last success, duration, deadline |
| Handoff/catalog | Correct endpoint and owner | Correct queue binding/ref and owner | Correct schedule/last run and owner |
| Reconciliation | Provider timeout, rollback | Consumer crash, reconnect | Scheduler downtime/duplicate trigger |

### BDD: online service

~~~text
Given: orders-api is created from an approved template
And:   image passed policy and owner has dev deployment permission
When:  the runtime deploys a new revision
Then:  the route sends traffic only to ready instances
And:   the application handles test requests per contract
When:  an instance receives a stop signal
Then:  it stops accepting new requests and completes in-flight work within the grace period
And:   dashboard/observed revision reflects actual state
~~~

### BDD: background worker

~~~text
Given: payment-events-worker receives message E with business key K
When:  the handler commits side effects and crashes before Ack
Then:  the broker may redeliver E according to active semantics
And:   the handler creates no duplicate business side effects for key K
When:  a message fails permanently and exceeds retry policy
Then:  the message is quarantined/DLQ'd with operational signals
~~~

### BDD: scheduled job

~~~text
Given: daily-reconciliation runs daily at 02:00 UTC
And:   the previous day's run is still processing
When:  the scheduler reaches the next schedule with concurrency=Forbid
Then:  no two runs overlap per controller policy
And:   skipped/delayed runs are recorded to evaluate business deadlines
When:  a run is re-triggered for the same business period
Then:  the application does not duplicate side effects for the already processed period
~~~

Do not run fault injection in production just to "test resilience". Use scoped sandbox brokers/namespaces/schedules with automated conditional cleanup and retain sanitized test evidence.

## 19. Comprehensive Scenario: One Product, Three Runtime Workloads

Suppose the Checkout team wants to operate order placement and payment flows on the same IDP:

| Workload | Primary contract | Handoff criteria |
| --- | --- | --- |
| `orders-api` | HTTP 8080, internal route, ready/liveness, min 2 replicas, small profile | Route and 2 healthy instances; contract smoke test passes |
| `payment-events-worker` | Queue binding, at-least-once handling, retry/DLQ, backlog scaling | Consumer connects to broker, permissions valid, redelivery test passes |
| `daily-reconciliation` | 02:00 UTC schedule, Forbid overlap, deadline, logical period key | Schedule registered, test run valid, alerts configured for late/failed runs |

### Creation and deployment flow

**Step 1 — Developer selects a golden path.** The portal allows choosing online, worker, or scheduled job. Fields appear according to the workload type; owner and quota are checked against real identity.

**Step 2 — Template generates repository.** The project template creates the source skeleton, tests, CI caller, documentation, catalog metadata, and runtime manifest. Shared components are referenced by version rather than copying all platform logic.

**Step 3 — CI builds artifact and checks policy.** From a clean checkout, the project lints/tests/builds cleanly; dependencies and images are scanned per policy, and the artifact is published by digest.

**Step 4 — Self-service API receives deployment request.** The backend validates caller, owner, environment, resource profile, queue binding/schedule, quota, and manifest version. An operation ID is issued for asynchronous tracking.

**Step 5 — Runtime control plane reconciles.** For APIs it creates Deployment/Service/route; for workers it creates consumers and bindings; for jobs it registers the schedule. Underlying engines may differ while preserving a consistent output contract.

**Step 6 — Workload-specific verification.** The API verifies readiness/traffic; the worker verifies consumer/ack tests; the job verifies schedule/run history. The IDP does not attach a single generic "Pod Running" flag across all three workloads.

**Step 7 — Catalog registration and observability.** The catalog provides owner, artifact, resources, dashboards, and runbooks. API alerts rely on errors/latency; worker alerts rely on lag/DLQ; job alerts rely on missed deadlines/last success.

**Step 8 — Post-handoff operations.** The Application Team owns business behavior, idempotency, and output quality; the Platform Team owns runtime capability, identity, policy, scaling mechanisms, and support. Both collaborate via SLOs, versioning, incident response, and migrations.

### When incidents occur, investigation paths differ

- **API returning continuous 5xx:** check the new revision, route/readiness, downstream dependencies, traces, error rate, and consider rolling back the app.
- **Worker lag increasing:** distinguish producer traffic, worker throughput, broker outage, poison messages, and downstream limits. Blindly increasing replicas can overload the database.
- **Job did not run today:** check the scheduler, time zone, concurrency/missed-start policy, quota, run history, and business period; do not treat "no pod running right now" as proof of failure.

## 20. Common Anti-Patterns

| Anti-pattern | Why it causes problems | Alternative design |
| --- | --- | --- |
| Every workload is an HTTP Deployment | Workers/jobs forced to have ingress; cron lacks run history | Workload-classified contract |
| Only checking container `Running` | Does not prove readiness, message processing, or batch success | Per-type SLIs/acceptance |
| Sharing a single cloud admin token | Expands blast radius and leak risk | Workload identity and least privilege |
| Infinite message retries | Poison messages, downstream load, and cost | Bounded backoff, DLQ, and runbooks |
| Worker acks before business commit | Processing can be lost on crash | Ack aligned with business transaction semantics |
| CronJob is always "exactly once" | Controllers/brokers do not guarantee exactly-once side effects | Idempotency by logical period and reconciliation |
| Liveness always depends on the database | Downstream outages trigger restart storms | Internal liveness, readiness/degraded, and separate metrics |
| Scaling workers purely on CPU | Queue lag can grow even when CPU is low | Lag/backlog and downstream capacity |
| Default public ingress | Exposes unnecessary attack surface | Private network + explicit exposure approval |
| Updating template updates running runtimes | Snapshots and pinned dependencies do not auto-update | Version inventory and separate migration/releases |
| Same dashboard/alerts for everything | False alarms or missed business failures | Per-workload telemetry profiles |
| No contract ownership | Incidents between platform and app go unowned | Handoff, runbooks, SLOs, and escalation |

## 21. Measuring Developer Experience and Runtime Platform Effectiveness

The platform team should measure value across the **developer journey**: from selecting a template, scaffolding, building, deploying, to operating. Do not just count namespaces or Deployments.

| Metric | How to measure | Question to answer |
| --- | --- | --- |
| Time to first running workload | From valid request to workload-specific acceptance state | Does the golden path speed up getting into operation? |
| First deployment success rate | % of initial deployments passing acceptance | Do the template and runtime contract align? |
| Provisioning failure rate | Failures by template version, kind, and step | Is the issue in schema, policy, provider, or artifact? |
| Time to first observable signal | From deploy to first log/metric/trace or job result | Can developers self-investigate? |
| Runtime policy denial rate | Denials by reason, kind, environment | Are forms/defaults confusing? |
| Rollback/recovery time | Time to detect and recover from a deployment incident | Are runbooks and platform control planes effective? |
| Worker lag/DLQ visibility | % of workers with appropriate metrics/alerts | Are async failures visible? |
| Scheduled job deadline coverage | % of jobs with tracked successful periods/deadlines | Are scheduled jobs reliable? |
| Runtime resource efficiency | CPU/memory utilization, cost by workload profile | Do profiles fit reality? |
| Developer satisfaction | Feedback on templates, deploys, logs, quotas, exceptions | Is the platform adopted as a product? |

Segment appropriately by kind, template/runtime contract version, environment, and owner class; do not put sensitive data or high-cardinality IDs into metric labels. Combine quantitative data with interviews to uncover why teams route around the golden path.

### How to interpret results

If service deployments succeed 98% of the time but workers suffer high DLQ rates, optimizing Deployment creation speed misses the real problem. Examine message schemas, idempotency, retries, and observability/triage capabilities. If scheduled jobs regularly miss deadlines even though pods do not crash, evaluate quotas, concurrency, execution duration, missed schedules, or business period rules.

Good runtime metrics must reflect **outcomes users need**, not just that infrastructure resources exist.

## 22. Runtime Contract Design Checklist in an IDP

### Contract and architecture

- [ ] Clear classification of online service, background worker, and scheduled job.
- [ ] Versioned schema covering shared fields, workload-specific fields, and supported combinations.
- [ ] Contract covering inputs, outputs, failures, states, and owner responsibilities.
- [ ] Templates, reusable components, artifacts, and runtime contracts versioned independently.
- [ ] Safe defaults and a verifiable exception request path.

### Operations by workload

- [ ] Online services have sensible startup/readiness/liveness, graceful shutdown, and routing policies.
- [ ] Workers have delivery assumptions, idempotency, ack timing, bounded retries, DLQ, and draining.
- [ ] Scheduled jobs have cron/timezone, concurrency, missed-start, deadline, logical period, and backfill.
- [ ] Each type has appropriate resource profiles, quotas, scaling policies, and downstream protection.
- [ ] Image digests, secret references, identity, networking, data, and policies are enforced at execution points.

### Integration and acceptance

- [ ] Self-service API authenticates caller/owner, checks quotas, and enforces operation idempotency.
- [ ] Control plane reads back provider resource IDs/observed state; does not infer READY from manifest files.
- [ ] Service catalog reflects real owners, environments, revisions, links, and support routes.
- [ ] Workload-appropriate monitoring: latency/errors, queue lag/DLQ, and scheduled job deadlines.
- [ ] End-to-end sandbox, failure injection, consumer tests, rollout/canary, and rollback policies exist.
- [ ] DX metrics tracked: first running workload, initial failures, time to telemetry, and support.
- [ ] Migration/deprecation guides exist when contracts or runtime engines change.

**Conclusion:** providing a runtime contract for services, background tasks, and scheduled jobs is how an Internal Developer Platform turns complex infrastructure capabilities into a **self-service interface with clear commitments**. Online services require guarantees around request serving and shutdown; workers require safe, idempotent message processing; scheduled jobs require clear schedule rules and per-run outcome guarantees. When this contract is tied to templates, self-service APIs, protective policies, the catalog, and telemetry, developers can focus on business logic while the platform maintains verifiable operational standards.
