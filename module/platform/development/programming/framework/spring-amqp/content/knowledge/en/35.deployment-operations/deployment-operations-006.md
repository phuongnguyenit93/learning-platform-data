# Autoscaling Based on Queue Backlog and Processing Time

## 1. Why Do RabbitMQ Consumers Need Workload-Aware Autoscaling?

In a **Spring AMQP** system, producers publish messages with `RabbitTemplate` to an exchange, RabbitMQ routes them via bindings to a queue, and `@RabbitListener` receives and executes business logic. When traffic rises, a common way to preserve latency is adding **consumer pods**. However, autoscaling purely on CPU or purely on queued message counts often yields disappointing results.

Consider an order-processing service with these characteristics:

- Daytime arrival rate is 60 new orders/second; peak hours reach 180 orders/second.
- Each order validates inputs, updates PostgreSQL, and calls an auxiliary service, taking 200 ms on average.
- One Spring Boot pod runs 4 consumer threads, yet effective efficiency is only about 60% of theoretical capacity due to I/O and contention.
- The SLO requires queued orders to finish within a bounded delay; prolonged backlog growth breaches SLAs.
- Kubernetes must scale pods up and down without losing messages, duplicating side effects, or breaking per-aggregate ordering.

Therefore, replica scaling decisions should combine **pending demand** and **measured processing capacity**. Queue depth signals work volume; processing time estimates how much work each pod completes per second. From those two numbers, you can size target replicas, bound them by database capacity, and choose safe scale-in policies.

This lesson belongs to the **Deployment and Operations** chapter of the **SPRING_AMQP** module, connecting `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings with publisher confirms, consumer ACKs, retries, dead-lettering, transactions, and observability to run reliable asynchronous systems.

### After This Lesson, You Will Be Able To

1. Distinguish `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, and **business completion rate**.
2. Measure **processing time** in a Spring AMQP listener without confusing publisher confirm latency with business completion time.
3. Estimate consumer pod counts from backlog, arrival rate, processing time, and target drain time.
4. Use the **KEDA RabbitMQ scaler** to scale a Deployment by backlog or arrival rate, with proper authentication and safety caps.
5. Understand the limitations of KEDA `QueueLength` and `ExpectedQueueConsumptionTime` when SLOs depend on real DB commits.
6. Configure prefetch, concurrency, resource limits, shutdown, and ACKs so scale-in never drops work.
7. Diagnose scenarios where autoscaling fails to raise throughput due to DB, broker, hot keys, or ordering constraints.
8. Design load tests, dashboards, alerts, and autoscaling rollout/rollback procedures.

## 2. Autoscaling Architecture: Scaling Consumer Pods, Not the Broker

```mermaid
flowchart LR
    P["Order API / Outbox relay<br/>RabbitTemplate"]
    X["RabbitMQ exchange"]
    Q["orders.work queue"]
    C1["Pod 1<br/>@RabbitListener"]
    C2["Pod 2<br/>@RabbitListener"]
    CN["Pod N<br/>@RabbitListener"]
    DB[("Business DB")]
    RM["RabbitMQ metrics<br/>queue backlog / rates"]
    MM["Micrometer<br/>processing time / commits"]
    KD["KEDA RabbitMQ scaler"]
    HPA["Kubernetes HPA"]
    DEP["Deployment replicas"]
    P --> X --> Q
    Q --> C1 --> DB
    Q --> C2 --> DB
    Q --> CN --> DB
    Q -. metrics .-> RM --> KD --> HPA --> DEP
    DEP -. creates / removes .-> C1
    DEP -. creates / removes .-> C2
    DEP -. creates / removes .-> CN
    C1 -. telemetry .-> MM
    C2 -. telemetry .-> MM
    CN -. telemetry .-> MM
```

A **consumer Deployment** is a group of pods sharing a Spring AMQP connection factory and subscribing to a queue. RabbitMQ dispatches deliveries to consumers that have prefetch credits and permissions.

Distinguish three scaling dimensions:

| Dimension | What Changes? | When Appropriate | Limits |
|---|---|---|---|
| **Scale consumers within a pod** | Spring listener container `concurrency` | Pod CPU/memory headroom exists and DB tolerates it | Single pod remains one failure domain; adding threads doesn't always boost throughput |
| **Scale pods** | Kubernetes Deployment `replicas` via KEDA/HPA | Need distributed execution across nodes and parallelizable queue work | Extra connections/channels; DB/APIs can saturate |
| **Scale RabbitMQ cluster/broker** | Add nodes, balance queue leaders/replicas, upgrade storage | Bottleneck sits in broker, disk, or network | Adding consumer pods cannot fix missing quorum or broker IOPS |

**KEDA scales the Deployment; it does not provision RabbitMQ broker nodes.** When extra pods help consumers/DB keep up, queue backlogs shrink. When the true bottleneck is the database, a broker memory alarm, or a partner API, adding pods can simply increase error rates.

## 3. Reading RabbitMQ Metrics Accurately

### 3.1. Ready, Unacknowledged, and Total Messages

For an AMQP 0-9-1 queue:

- **`messages_ready`:** messages waiting for the broker to dispatch to a consumer.
- **`messages_unacknowledged`:** messages dispatched to consumers but not yet settled by a terminal ACK/NACK under current semantics.
- **`messages` (total):** typically the sum of both groups per the corresponding RabbitMQ metric.

Examples:

| State | Ready | Unacked | Total | Interpretation |
|---|---:|---:|---:|---|
| A | 1,800 | 100 | 1,900 | Large waiting backlog; extra capacity likely needed |
| B | 0 | 800 | 800 | Many deliveries dispatched, possibly waiting on DB/ACK |
| C | 0 | 0 | 0 | Queue currently empty; does not prove outbox/DLQ or downstream finished |
| D | 20 | 0 | 20 | Small waiting count; likely normal steady state |

**Do not inspect total `messages` alone:** State B could be a consumer holding a large prefetch while running slowly. Scaling on total when most messages are unacked may starve new pods of work until old deliveries are ACKed or requeued.

### 3.2. Publish, Delivery, and Processing Rates

| Metric | Meaning | Misinterpretation Risk |
|---|---|---|
| Queue `publish rate` | Messages routed into the queue over time | Fanout events reaching multiple queues are counted once per queue |
| `deliver/get rate` | Broker dispatching deliveries or `basic.get` | Includes redeliveries; **is not business commit count** |
| `ack rate` | Broker recording consumer ACKs | Consumers may ACK duplicates; does not always equal unique events |
| `redelivery rate` | Deliveries re-dispatched | Rises on crashes, retries, shutdowns, or connection drops |
| `business commit rate` | Transactions successfully applying new events | Must be instrumented in app/DB, never inferred from deliver rate |
| `dead-letter / retry rate` | Traffic diverted to error paths | Source queue dropping does not mean business work succeeded |

A successful `RabbitTemplate.convertAndSend(...)` call in Java **does not** prove a consumer finished processing. Even a publisher confirm ACK only proves a publish boundary, not a database commit.

### 3.3. Queue Backlog and Message "Age"

Queued message count is a **dimensionless quantity**. A queue holding 1,000 messages:

- At 1,000 messages/s, clears almost immediately.
- At 5 messages/s, represents several minutes of wait time.
- With oversized payloads or slow downstream APIs, identical counts carry vastly different costs.

Therefore, also track **oldest ready message age** or **event-to-commit latency** per your contract. Not every RabbitMQ queue/Prometheus exporter natively reports oldest-message age; apps can track event timestamps, traces, or a telemetry service while accounting for clock skew. Never infer message age from queue length without knowing service rate.

## 4. Estimating Replicas from Processing Capacity

### 4.1. Variables to Define

Let:

- `Q`: **ready** messages waiting at measurement time.
- `λ` (lambda): **newly arriving messages per second** expected during the window.
- `s`: **mean processing time** of one completed delivery at the consumer, in seconds/message.
- `c`: concurrent consumers running in **one pod**.
- `η` (eta): efficiency factor between 0 and 1 capturing I/O, DB locks, overhead, GC, and real-world limits.
- `T`: desired **drain duration** to clear existing backlog while new messages arrive, in seconds.
- `r`: **events/s capacity per pod**, measured from real runs rather than purely theoretical math.

First approximation:

\[
r_{\mathrm{theory}} = \frac{c}{s},
\qquad
r_{\mathrm{effective}} = \eta \frac{c}{s}
\]

This effective capacity holds only while processing time, duplicate rates, workload mix, and downstream limits resemble measurement conditions. Handlers awaiting an API or DB can see efficiency shift sharply under load.

To drain backlog `Q` to 0 within `T` seconds:

\[
N_{\mathrm{target}}
\approx
\left\lceil
\frac{\lambda + Q/T}{r_{\mathrm{effective}}}
\right\rceil
\]

Here `N` is **total desired pods**, not additional pods to add. Bound it by `minReplicas`, `maxReplicas`, DB capacity, cluster quotas, and SLO policies.

### 4.2. Worked Calculation Example

Assume monitoring shows:

| Variable | Value |
|---|---:|
| Ready backlog `Q` | 1,800 messages |
| Arrival rate `λ` | 60 messages/s |
| Mean business processing `s` | 0.20 seconds/message |
| Consumers/pod `c` | 4 |
| Empirical efficiency `η` | 0.60 |
| Drain target `T` | 120 seconds |

Then:

\[
r_{\mathrm{effective}}
= 0.60 \times \frac{4}{0.20}
= 12\ \text{messages/s/pod}
\]

Required rate to absorb arrivals and drain backlog:

\[
\lambda + \frac{Q}{T}
= 60 + \frac{1800}{120}
= 75\ \text{messages/s}
\]

Pod count:

\[
N_{\mathrm{target}}
= \left\lceil \frac{75}{12} \right\rceil
= 7\ \text{pods}
\]

At **7 pods**, estimated capacity is `84/s`, exceeding the `60/s` arrival rate by `24/s`, draining the backlog in roughly `1800/24 = 75s` **once all 7 pods are ready**. Variance comes from scale-up time, workload mix, and nonlinear throughput. At **6 pods**, capacity is roughly `72/s`, leaving `12/s` surplus and roughly `150s` to drain—breaching the 120s target.

**Key point:** this formula gives a reference sizing estimate, not an autoscaler algorithm to deploy untested. Use **mean processing time** or measured capacity for throughput estimates; `p95/p99 processing time` informs SLOs and tail behavior rather than plugging directly into the throughput formula without explicitly stating conservatism.

### 4.3. Database-Imposed Ceiling

If the database sustains at most **100 commits/s**, then `N=10` might suggest `120/s` on paper, yet downstream still caps around `100/s`. Extra pods merely amplify DB pool waits, lock contention, and retries.

A practical DB-bounded ceiling is around:

\[
N_{\mathrm{DB}} \lesssim \left\lfloor
\frac{\mu_{\mathrm{DB\,safe}}}{r_{\mathrm{effective}}}
\right\rfloor
\]

For instance, `96/s` safe commit capacity divided by `12/s` per pod yields around `8` pods. This is not a rigid floor rule: overhead and variance exist, so validate empirically.

**Never set `maxReplicaCount` to whatever cluster CPU allows if the DB/API cannot sustain that load.**

### 4.4. Predicting Backlog When Capacity Is Insufficient

Under simplified conditions without significant errors/retries/drops:

\[
\frac{\Delta Q}{\Delta t}
\approx \lambda - N r_{\mathrm{effective}}
\]

When `λ > N × r`, backlog grows and **scale-to-zero or scale-down cannot help**. When `λ < N × r`, backlog tends to drain. This assumes steady rates; with multiple queues, TTLs, retries, DLXs, redeliveries, or high prefetch, track changes across both `ready` and `unacked`.

### 4.5. Little's Law Is Not an Autoscaler Controller

In a steady-state system:

\[
L = \lambda W
\]

`L` is average work in the system, `λ` is average throughput, and `W` is average residence time. It helps sanity-check metrics (such as event-to-commit latency vs. in-flight count), **not directly compute replicas** during sharp backlog surges. For tail latency or traffic bursts, measure percentiles and recovery times as well.

## 5. Pure Backlog Scaling: Easy to Deploy, Limited in Scope

A simple heuristic picks a target `ready` message count **per pod**. If one pod clears roughly 80 queued messages within an acceptable window, set the target to `80` messages/pod.

Examples:

| Ready messages | Target/pod | Heuristic replicas |
|---:|---:|---:|
| 0 | 80 | Depends on min/activation |
| 70 | 80 | 1 |
| 240 | 80 | 3 |
| 740 | 80 | 10 |
| 1,800 | 80 | 23, before `maxReplicaCount` cap |

This is an **intuitive approximation** of HPA/KEDA `AverageValue` scaling, **not** an exact formula matching live behavior when HPA tolerances, stabilization windows, activation thresholds, missing metrics, or pod readiness delays apply.

### 5.1. Where Does "80 Messages/Pod" Come From?

If each pod sustains `r=12/s` and you target `W=6s` of queued work per pod:

\[
\text{backlog target per pod} \approx r \times W
= 12 \times 6 = 72
\]

You might start testing `value: "70"` or `"80"`, then observe time-to-drain, tail latency, DB pools, and replica oscillation. Backlog-per-pod targets must never be copied blindly from sample docs.

If a queue mixes **message types with wildly varying processing costs**, a count-based scaler under-scales for heavy messages and over-scales for light ones. Split queues by workload or use **weighted work units**/custom metrics instead.

### 5.2. Why Counting Ready Alone Sometimes Under-Scales

Suppose the broker shows `ready=0`, `unacked=600`, because 600 deliveries sit stuck on very slow consumers. KEDA counting **ready only** will not scale up because zero messages remain waiting in the queue—nor is that necessarily wrong, because new pods **cannot steal** deliveries already held by other consumers. Proper remedies include:

- Lowering prefetch and per-pod in-flight limits.
- Investigating DB/API bottlenecks and consumer liveness.
- Adding handler timeouts and handling stuck deliveries per policy.
- Increasing downstream capacity if that is the true limit.

Using `total=ready+unacked` as a scale trigger can trigger **ineffective scale-outs** when old consumers already hold every message. Understand KEDA metric semantics for your protocol and configuration.

## 6. KEDA RabbitMQ Scaler: Practical Deployment

**KEDA (Kubernetes Event-driven Autoscaling)** provides a RabbitMQ scaler feeding external metrics into Kubernetes HPA to scale on queue signals. Examples below reference KEDA **2.21** and Kubernetes `autoscaling/v2`. Verify schemas when using other versions.

Current KEDA RabbitMQ scaler modes include:

| Mode | Signal | Use Case |
|---|---|---|
| `QueueLength` | Message count on the queue per protocol/config | Backlog-driven scaling |
| `MessageRate` | Queue publish rate | Proactive scaling on arrival rate; requires HTTP |
| `DeliverGetRate` | Broker deliver/get rate | Analyzing consumer rate, not business commits |
| `PublishedToDeliveredRatio` | Publish/deliver ratio | Spotting producers outpacing broker dispatch |
| `ExpectedQueueConsumptionTime` | **Estimated** time to drain queue from queue length and broker rates | Helpful hint for drain time, not a substitute for business completion SLAs |

**Never equate `ExpectedQueueConsumptionTime` with `@RabbitListener` p95 processing time.** This mode relies on broker delivery/get stats and knows nothing about DB transaction commits. Rate/backlog estimates are also sensitive to polling windows, metric gaps, and zero-consumer states.

### 6.1. Deploying the Worker Deployment

Example dedicated worker with no public business HTTP endpoints, using Actuator health probes for Kubernetes startup/readiness and resource requests/limits so the autoscaler works within clear bounds:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-worker
  template:
    metadata:
      labels:
        app: orders-worker
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.internal/orders-worker:1.0.0
          ports:
            - name: management
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          env:
            - name: SPRING_RABBITMQ_ADDRESSES
              value: "rabbitmq.messaging.svc.cluster.local:5672"
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-app
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-app
                  key: password
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            failureThreshold: 3
```

This is a **learning manifest**, assuming the cluster already has the namespace, RabbitMQ, application Secret, and Actuator endpoints. For probes to work, Spring Boot Actuator and health probes must be enabled for your version; never assume `/actuator/health/readiness` automatically verifies RabbitMQ subscriptions or DB dependencies the way you expect.

**Note for non-HTTP workers:** `readinessProbe` updates Pod Ready status but **does not stop `@RabbitListener`** when readiness=false. If the app is not ready to process messages, manage listener lifecycles (`autoStartup`/`RabbitListenerEndpointRegistry`) and dependency readiness explicitly. Avoid turning brief DB/broker blips into liveness failures that cause mass restarts.

### 6.2. Spring AMQP Per-Pod Configuration

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 4
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Each pod runs **4 consumer threads** under `SimpleMessageListenerContainer`, so total consumers scale as KEDA adds pods. Prefetch 10 per consumer creates a window of roughly `4 × 10 = 40` unacked deliveries/pod (depending on QoS/container behavior).

- Fix `concurrency=max-concurrency` here to measure **per-pod capacity** cleanly. Enabling **dynamic in-pod concurrency** alongside pod autoscaling introduces two competing control loops, making `r/pod` hard to reason about.
- Spring's `AcknowledgeMode.AUTO` ACKs after the listener finishes successfully; it is **not** RabbitMQ auto-ack (`NONE`).
- High prefetch lets one pod hoard messages; scaling out new pods cannot pull `unacked` deliveries away from old pods until they ACK or requeue.
- For large payloads, slow handlers, or strict ordering, test lower prefetch values and measure impact.

### 6.3. Secret and TriggerAuthentication

Never embed passwords directly in `ScaledObject` or commit AMQP URIs with credentials to Git. Suppose Secret `orders-keda-rabbitmq` is provisioned in namespace `orders` via External Secrets/Sealed Secrets with three keys:

```yaml
# Required data shape; NEVER commit literal production secrets to Git.
# Namespace: orders
# Secret name: orders-keda-rabbitmq
# Keys:
#   host: http://rabbitmq-management.messaging.svc.cluster.local:15672/
#   username: <read-only monitoring user>
#   password: <secret manager value>
```

For KEDA's RabbitMQ HTTP scaler, `host` targets the HTTP Management API. The KEDA user needs only **read-only queue metric access on the target vhost**—never use a superuser or `guest`. Depending on RabbitMQ permissions/tags/auth backends, confirm Management API access to the observed queue.

```yaml
apiVersion: keda.sh/v1alpha1
kind: TriggerAuthentication
metadata:
  name: orders-rabbitmq-auth
  namespace: orders
spec:
  secretTargetRef:
    - parameter: host
      name: orders-keda-rabbitmq
      key: host
    - parameter: username
      name: orders-keda-rabbitmq
      key: username
    - parameter: password
      name: orders-keda-rabbitmq
      key: password
```

This is the **autoscaler's credential**, separate from the Secret used by the Spring application to publish/consume. Do not grant KEDA publish or consume permissions just to read metrics. Over TLS, use HTTPS with valid CA trust; never set `unsafeSsl: "true"` to skip certificate verification in production.

### 6.4. ScaledObject with QueueLength

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: orders-worker-autoscale
  namespace: orders
spec:
  scaleTargetRef:
    name: orders-worker
  minReplicaCount: 2
  maxReplicaCount: 12
  pollingInterval: 15
  cooldownPeriod: 300
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleUp:
          stabilizationWindowSeconds: 0
          policies:
            - type: Pods
              value: 4
              periodSeconds: 60
            - type: Percent
              value: 100
              periodSeconds: 60
          selectPolicy: Max
        scaleDown:
          stabilizationWindowSeconds: 300
          policies:
            - type: Pods
              value: 1
              periodSeconds: 60
  triggers:
    - type: rabbitmq
      metadata:
        protocol: http
        queueName: orders.work
        mode: QueueLength
        value: "80"
        activationValue: "5"
        excludeUnacknowledged: "true"
      authenticationRef:
        name: orders-rabbitmq-auth
```

**Explanation:**

- `minReplicaCount: 2` keeps at least two pods running, avoiding cold starts/scale-to-zero when low latency matters. KEDA supports `minReplicaCount: 0` if wake-up latency and reliable scale-up triggers are acceptable.
- `maxReplicaCount: 12` caps consumer pods; validate against DB, broker, API, and cluster quotas.
- `pollingInterval: 15` is KEDA's scaler check interval where applicable; once HPA manages replicas above 0, **HPA's own metrics polling cadence also applies**. Never treat 15s as a fixed message-to-Pod-Ready reaction time.
- `cooldownPeriod: 300` governs KEDA's transition back to minimum/zero replicas; it does not make every HPA scale-down decision wait 300s. `advanced.horizontalPodAutoscalerConfig.behavior` controls HPA scaling across active replica counts.
- `QueueLength` with `value: "80"` targets an average backlog of ~80 per pod via external metrics/HPA.
- `activationValue: "5"` sets the activation threshold; with `minReplicaCount=2`, it cannot push replicas below 2.
- `excludeUnacknowledged: "true"` in **HTTP mode** bases `QueueLength` on **ready** messages rather than total ready+unacked. Default HTTP `QueueLength` can include unacked; AMQP mode fetches metrics differently and does not support this parameter the same way.

**Important:** `excludeUnacknowledged` is purely a metric filter; it **does not tell the broker to requeue unacked deliveries** and cannot unstick hung consumers. Inspect live queue state and message distribution during scaling.

### 6.5. HPA Is Part of the Control Loop

KEDA creates and manages an HPA object for the `ScaledObject` (outside specialized advanced setups). **Never create a second standalone HPA targeting `orders-worker`** without explicit architecture; two autoscalers fighting over `replicas` will thrash pod counts.

For example, with `value=80` and `ready≈740`, KEDA/HPA may propose scaling toward **10 replicas**, though actual behavior depends on `maxReplicaCount`, HPA scaling policies, metric sampling, pending pods, startup duration, metric freshness, and resource quotas.

## 7. Combining Backlog with Arrival Rate

A `QueueLength` scaler reacts only **after backlog forms**. If the business needs faster reaction to traffic spikes, combine it with publish-rate signals.

KEDA's RabbitMQ scaler supports `MessageRate` over the **HTTP protocol**. Example replacing the `triggers` block in Section 6's `ScaledObject`:

```yaml
  triggers:
    - type: rabbitmq
      metadata:
        protocol: http
        queueName: orders.work
        mode: QueueLength
        value: "80"
        activationValue: "5"
        excludeUnacknowledged: "true"
      authenticationRef:
        name: orders-rabbitmq-auth
    - type: rabbitmq
      metadata:
        protocol: http
        queueName: orders.work
        mode: MessageRate
        value: "35"
      authenticationRef:
        name: orders-rabbitmq-auth
```

`MessageRate` value `35` is an **illustrative per-instance publish-rate target**, not a KEDA default. HPA computes desired replicas for each metric and typically picks the highest recommendation per multi-metric HPA rules—allowing two triggers to cover both **incoming spikes** and **accumulated backlog**.

**Important notes:**

- Two triggers on one Deployment can scale more aggressively than expected; measure DB and broker impact before enabling in production.
- `MessageRate` reflects **broker publish rate**, not DB commits/s. Retries/redeliveries or fanout can diverge from unique business event rates.
- Broker rate metrics exhibit smoothing and lag; spikes shorter than polling intervals may go partially unobserved.
- When the queue has zero ready backlog yet arrival rates approach capacity, a rate trigger helps scale proactively—though nothing guarantees instant reaction to ultra-short spikes.

This replaces **`triggers` on the original `ScaledObject`**, rather than adding a second `ScaledObject` targeting the same Deployment.

## 8. How Do You Factor Processing Time into Autoscaling?

Key fact: **KEDA `QueueLength` does not read `@RabbitListener` timers.** With the same backlog, events taking 50 ms vs. 2 seconds yield completely different drain times under a fixed count/pod target.

There are three progressive implementation tiers.

### 8.1. Tier 1 — Derive QueueLength Targets from Measured Processing Time

Use Micrometer data:

- Mean `processing_seconds`, plus p95/p99 by event type.
- True business commit rate (`events/s`) per pod.
- Error, retry, and duplicate rates.
- Active consumer counts, DB waits, prefetch, and memory.

Compute `r_effective` and pick target `B_target ≈ r_effective × W_target`. For example, if a pod sustains 12/s and you want 6 seconds of queued work per pod, target ~72 messages/pod.

This approach **does not dynamically adjust the target minute-by-minute** as processing times shift, yet it is simple, verifiable, and sufficient when payload/workload profiles stay reasonably steady.

### 8.2. Tier 2 — Use `ExpectedQueueConsumptionTime` Where Appropriate

KEDA 2.21 offers `ExpectedQueueConsumptionTime`, combining queue length, publish rate, and deliver/get rate to **estimate time to drain the queue**. For broker-rate modes (`DeliverGetRate`, `PublishedToDeliveredRatio`, `ExpectedQueueConsumptionTime`), KEDA docs recommend `metricType: Value` where appropriate to evaluate an absolute metric rather than per-replica averages.

**Limitations to understand:**

- `DeliverGetRate` measures **broker dispatch speed**, not business transaction commit speed.
- With high prefetch, the broker rapidly moves messages into `unacked` while slow consumers lag; delivery-based ETAs look overly optimistic.
- `ExpectedQueueConsumptionTime` is sensitive to `pollingInterval`; KEDA 2.21 notes needing **1-second polling** for direct predictive modeling, so evaluate Management API load carefully.
- Never treat KEDA's ETA as an end-to-end SLO without correlating it against application event-to-DB-commit latency.

An experimental `ScaledObject` (do not run alongside Section 6's manifest on the same Deployment):

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: orders-worker-eta-experiment
  namespace: orders
spec:
  scaleTargetRef:
    name: orders-worker
  minReplicaCount: 2
  maxReplicaCount: 12
  pollingInterval: 1
  triggers:
    - type: rabbitmq
      metricType: Value
      metadata:
        protocol: http
        queueName: orders.work
        mode: ExpectedQueueConsumptionTime
        value: "120"
      authenticationRef:
        name: orders-rabbitmq-auth
```

**This is an experiment, not a default recommendation.** Verify how metrics and HPA `Value` behave on your KEDA version, Management API cost, and SLO fit; if unsuitable, prefer `QueueLength` paired with custom business metrics.

### 8.3. Tier 3 — Custom Metric Driven by Actual Processing Time

When SLAs are strict and workloads fluctuate heavily, measure:

1. Live `Q_ready` on the queue.
2. `λ_in`: smoothed queue arrival rate over an appropriate window.
3. `μ_pod`: calibrated unique business completions/pod or effective processing time.
4. `T_budget`: remaining backlog drain budget, subtracting startup delay if needed.

A controller/custom scaler can compute:

```text
effectivePodRate = clamp(
    measuredUniqueCommitsPerPod,
    measuredRateLowerBound,
    configuredSafeMaximum
)

desired = ceil((arrivalRate + readyBacklog / drainBudgetSeconds)
               / effectivePodRate)

desired = clamp(desired, minReplicas,
                min(maxReplicas, downstreamCapacityReplicaLimit))
```

**This is algorithmic pseudocode**, not a native KEDA RabbitMQ scaler manifest. In production, expose the result as an **external metric** for HPA/KEDA or build a controller with rate limits, hysteresis, and fail-safes. Never overwrite `Deployment.spec.replicas` from a cron script fighting KEDA/HPA.

### 8.4. Using the KEDA Prometheus Scaler

KEDA includes a Prometheus scaler and HPA can consume PromQL-backed external metrics. An expression like `backlog × meanProcessingSeconds / effectiveConcurrency` estimates **pending work-seconds**, though watch out for:

- Heterogeneous jobs, sparse samples, or zero consumers skewing the mean.
- Counter resets, scrape gaps, missing targets, and stale metrics.
- When `replicas=0`, no processing timer exists; fall back to a baseline/last-known service time or keep `minReplicaCount > 0`.
- The metric represents **duration/estimated demand**, not automatically matching HPA `AverageValue` semantics—explicitly specify `metricType`, normalization, and thresholds.

A more robust pattern is **publishing a normalized custom metric** (e.g., backlog work-units or contract-bounded desired replicas) instead of deploying complex untested PromQL straight to production.

## 9. Measuring Processing Time in Spring AMQP

### 9.1. Why Measure Through Business Completion?

Invoking `@RabbitListener` does not prove a message succeeded. Measure the full capacity-consuming work: parsing/validation, DB transactions, API calls, and idempotency checks.

Example:

```java
public record OrderCommand(
        String eventId,
        String orderId,
        String action) {
}
```

Business service applying **each event ID once at the side-effect level**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;

    public OrderCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnceAndCommit(OrderCommand command) {
        int inserted = jdbc.update("""
            INSERT INTO applied_order_commands(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, command.eventId());

        if (inserted == 0) {
            return false; // Duplicate delivery: do not apply side effect twice.
        }

        jdbc.update("""
            INSERT INTO order_projection(order_id, last_action)
            VALUES (?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET last_action = EXCLUDED.last_action
            """, command.orderId(), command.action());

        return true;
    }
}
```

Minimal PostgreSQL schema for the example:

```sql
CREATE TABLE applied_order_commands (
    event_id VARCHAR(120) PRIMARY KEY
);

CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    last_action VARCHAR(120) NOT NULL
);
```

These tables and service are **illustrative**—they do not address aggregate versioning, authorization, payment side effects, or event ordering. The DB transaction keeps the idempotency marker and business update atomic. When version-based ordering is required, add checkpoints/versions and optimistic/serializable concurrency controls.

### 9.2. Listener with Micrometer Timer

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderWorker {
    private final ObjectMapper mapper;
    private final OrderCommandService service;
    private final MeterRegistry metrics;

    public MeasuredOrderWorker(
            ObjectMapper mapper,
            OrderCommandService service,
            MeterRegistry metrics) {
        this.mapper = mapper;
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(id = "ordersWorker",
            queues = "orders.work")
    public void onOrder(Message message) throws Exception {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "failure";

        try {
            OrderCommand command = mapper.readValue(
                    message.getBody(), OrderCommand.class);

            boolean applied = service.applyOnceAndCommit(command);

            outcome = applied ? "applied" : "duplicate";
            metrics.counter("app.consumer.business.events",
                    "outcome", outcome).increment();
        } finally {
            sample.stop(Timer.builder("app.consumer.processing")
                    .tag("queue", "orders.work")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(metrics));
        }
    }
}
```

Key characteristics:

- The Timer records success, duplicate, and failure paths; `outcome` is a **low-cardinality** tag.
- The `applied` counter increments only after `applyOnceAndCommit` returns normally (Spring's transaction proxy has committed).
- On parsing/DB errors, the callback throws and the Spring container applies retry/reject policies; it **never ACKs** when the listener fails.
- Neither `eventId` nor `orderId` is placed in metric tags, preventing unbounded series explosion.
- This Timer measures **time from entering the listener until the service returns**, excluding queue wait, network delivery transit, or broker-side ACK recording.

To measure exact throughput when a process crashes **after DB commit but before counter increment**, reconcile against the DB or event inbox. Application metrics are operational signals, not the ultimate source of truth.

### 9.3. Measuring Queue Wait and End-to-End Latency

Producers can attach `createdAtEpochMs` to events so consumers compute:

```text
event-to-receive = consumerReceiveEpochMs - eventCreatedEpochMs
event-to-commit  = consumerCommitEpochMs  - eventCreatedEpochMs
```

This is an **estimate across two JVMs** requiring NTP sync and clock-skew awareness; producer timestamps are untrustworthy from external senders.

Also, `event creation` can precede `RabbitTemplate` by seconds when using an outbox relay; define clearly whether e2e latency includes outbox dwell time. For pure queue age, capture broker-queue ingress timestamps verifiably instead of treating business creation timestamps as queue entry times.

### 9.4. Mean or p95?

- **Mean processing time** and **unique commits/s** guide average throughput sizing.
- **p95/p99 processing time** exposes tail distributions and early DB/API slowdowns.
- **p95/p99 event-to-commit** maps directly to SLAs.
- If 5% of events are heavy, a single blended mean mis-sizes queues dominated by heavy items. Route by event class or track **weighted work units**.

Never take `p99=2s` and assume every message takes 2s, nor take `mean=0.2s` while ignoring that 1% of messages stall for 30s.

## 10. Prefetch, Concurrency, and In-Flight Limits

Spring AMQP offers two primary capacity knobs on listeners:

- **Concurrency:** number of running consumers; in `SimpleMessageListenerContainer`, configured via `concurrentConsumers`, `maxConcurrentConsumers`, or `concurrency`.
- **Prefetch:** cap on unacked deliveries pushed to each consumer per consumer/channel QoS and RabbitMQ settings.

Suppose `N=7` pods, `c=4` consumers/pod, and prefetch `p=10`:

\[
\text{approx max in-flight} = N c p = 7 \times 4 \times 10 = 280
\]

This is an **approximate window cap**, not 280 concurrent threads. If the DB only supports 28 concurrent transactions cluster-wide, buffering 280 messages in `unacked` will not raise throughput.

### 10.1. Excessive Prefetch Makes Scale-Out Sluggish

Scenario:

```text
1 pod, 4 consumers, prefetch=250
Broker ready=0, unacked=1000
Pod CPU low, DB slow
KEDA ready-only: 0 -> does not request extra replicas
```

Adding 5 pods will not make the broker reclaim those 1,000 unacked deliveries for redistribution. They belong to the old consumers until ACKed, requeued, or channels close. Size prefetch to real processing speed and identify the DB bottleneck.

### 10.2. Choosing Initial Settings for Autoscaling

| Message Profile | Starting Point to Test | Why |
|---|---|---|
| Small messages, fast work | Prefetch 10–100, concurrency per CPU | Cuts round trips, boosts throughput |
| Large payloads | Lower prefetch | Limits RAM used by buffered in-flight payloads |
| Slow DB/API calls | Prefetch 1–10 and bounded concurrency | Prevents hoarding hundreds of deliveries while downstream saturates |
| Strict ordering | Often 1 consumer/partition, prefetch 1 for predictability | Multiple consumers can reorder completions |
| Critical quorum queues | Test with real durability/replication | Broker cost differs from classic queues |

This table suggests a **test sweep**, not universal optima. With `AcknowledgeMode.NONE` (RabbitMQ auto-ack), prefetch loses its ACK-gating meaning and reliability drops sharply; never choose `NONE` just for throughput when reliability matters.

### 10.3. Avoid Two Competing Autoscaling Loops

If KEDA scales pods on `QueueLength` while Spring `SimpleMessageListenerContainer` simultaneously scales `maxConcurrentConsumers` from 1 to 16 on activity, per-pod capacity shifts unpredictably over time:

- KEDA scaling based on stale per-pod capacity over- or under-provisions.
- DB connections and RabbitMQ channels can spike abruptly.
- Explaining "how many messages/s one pod handles" becomes nearly impossible.

Start with **fixed per-pod concurrency** to calibrate. Only combine both loops later with tight bounds, solid metrics, and load-test validation.

## 11. Safe Scale-In: Shutdown and In-Flight Deliveries

When KEDA/HPA shrinks replicas, Kubernetes sends termination signals to selected pods. A pod may simultaneously hold:

- Messages mid-transaction inside handlers.
- Prefetched messages awaiting callback invocation.
- Messages just committed to DB whose ACKs have not yet reached RabbitMQ.
- Async publishers/outbox relays sharing the same process.

**Scale-in does not mean "automatically wait for everything to finish."** Configure termination grace periods, lifecycles, and idempotency properly.

### 11.1. A Proper Shutdown Timeline

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant P as Spring Boot Pod
    participant C as @RabbitListener container
    participant Q as RabbitMQ
    participant DB as Business DB
    K->>P: SIGTERM / begin termination grace
    P->>C: Stop container / cancel consumer
    C->>C: Stop taking new work
    C->>DB: Finish current transaction(s)
    DB-->>C: Commit
    C-->>Q: ACK completed deliveries
    Note over C,Q: Prefetched but unprocessed may be requeued
    P-->>K: Process exits gracefully
```

**Verification point:** if the JVM exits before ACKs reach the broker, unacked deliveries get redelivered to another pod. This makes **idempotency mandatory** during scale-in, even with generous shutdown timeouts.

### 11.2. Factory Configuration to Bound Shutdown Duration

For Spring AMQP `SimpleMessageListenerContainer`, an example dedicated worker factory:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersWorkerListenerConfig {

    @Bean("ordersWorkerListenerFactory")
    SimpleRabbitListenerContainerFactory ordersWorkerListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // shutdownTimeout belongs on the listener container, not directly
        // as a setter on SimpleRabbitListenerContainerFactory.
        factory.setContainerCustomizer(container ->
                container.setShutdownTimeout(90_000L));
        factory.setForceStop(true);

        return factory;
    }
}
```

When using this factory, reference it explicitly on the listener:

```java
@RabbitListener(
        id = "ordersWorker",
        queues = "orders.work",
        containerFactory = "ordersWorkerListenerFactory")
public void onOrder(Message raw) throws Exception {
    // Parse, validate, commit business state before callback returns.
}
```

In this **custom-factory setup**, `spring.rabbitmq.listener.simple.*` properties from Section 6 do not auto-apply unless you use Boot's `SimpleRabbitListenerContainerFactoryConfigurer`; never assume they merge automatically. Pick one explicit configuration style to prevent drift.

- `setShutdownTimeout(90_000L)`: waits up to ~90s for container stop per container semantics. Set Kubernetes `terminationGracePeriodSeconds=120` to leave margin for stop and remaining shutdown hooks.
- `setForceStop(true)`: after the active message finishes, the container exits faster; **prefetched-but-unprocessed messages can be requeued** for surviving pods. Helpful when scaling pods; test on your exact Spring AMQP version.
- Never use shutdown timeout as a **business handler timeout**. If an API call hangs forever, Kubernetes still kills the JVM after grace; enforce timeouts/cancellation on HTTP and DB clients.

**Note:** `setForceStop(true)` does not guarantee every message executes once or that ACKs always reach the broker. It alters consumer/prefetch stopping, not idempotency.

### 11.3. `preStop`, Readiness, and Consumer Lifecycle

`readinessProbe` only tells Kubernetes whether a pod is Ready for Service traffic; it **never removes a RabbitMQ consumer**. Workers must stop listening through the listener container on shutdown or draining.

Some teams use a `preStop` lifecycle hook to transition the app to draining and wait for a step to finish. Keep in mind:

- `preStop` runs **inside the same termination grace period**.
- A `sleep 30` only delays exit—it does not guarantee transactions finished.
- If the app keeps consuming during a `preStop` sleep, it pulls new work instead of draining.
- Rely on tested Spring container lifecycles and shutdown timeouts rather than sleep alone.

### 11.4. Manual ACK and Async Handlers

With `AcknowledgeMode.MANUAL`, the app must ACK/NACK on the matching delivery/channel. If a handler hands off to `CompletableFuture` and returns early, verify your Spring AMQP version's async consumption and ACK contracts; never carry a `deliveryTag` across connections.

Under both AUTO and MANUAL:

- Never ACK before DB commit on critical business flows.
- Never equate callback invocation with completed work.
- During crashes between DB commit and ACK, new consumers must absorb duplicates safely.
- Use stable message/business event IDs with unique constraints/inboxes.
- Bound retries and monitor DLQs/error stores during recovery.

## 12. Autoscaling and Message Ordering Requirements

Not every queue can scale freely across many consumers.

### 12.1. One Queue, Multiple Consumers Does Not Preserve Global Processing Order

RabbitMQ may dispatch messages in queue order, yet two concurrent consumers can finish message #2 before message #1 due to varying DB/API latencies.

Example:

```text
order O-7 v1 -> Consumer A (calls 3s API)
order O-7 v2 -> Consumer B (commits in 50 ms)
```

If both update a projection without version checks, the final state corrupts. Raising KEDA replicas raises **concurrent execution** probability, requiring explicit contract-level ordering protection.

### 12.2. Safe Alternatives

| Requirement | Design Approach | Scaling Limit |
|---|---|---|
| Independent messages | Multiple competing consumers | Scales until DB/broker bottlenecks |
| Per-order / per-customer ordering | Route consistent key to shard queues; one active consumer/shard or version checks | Scales up to **the number of independent shards/keys** |
| Strict global ordering | Single active consumer for ordered stream | Adding pods does not accelerate that stream |
| Quorum queue with Single Active Consumer | One active consumer, standby replicas ready | KEDA adding pods does not speed up a single-active-consumer queue |
| Hot customer/aggregate | Isolate hot keys, versioning, planned rebalancing | One key cannot parallelize infinitely while staying ordered |

If a queue uses `x-single-active-consumer=true` with **one active consumer**, scaling from 2 to 20 pods only opens idle standby connections without boosting throughput. Cap autoscalers to **real parallelism** and topology, not raw backlog alone.

## 13. When Should You Not Scale Out More Pods?

### 13.1. Downstream DB/API Has Hit Its Ceiling

Symptoms:

- RabbitMQ `ready` climbs.
- HPA/KEDA scales up replicas.
- Business `commits/s` stays flat.
- DB connection pool waits, query latency, lock contention, or HTTP 429s climb.
- Redeliveries/DLQ climb.

Instead of raising `maxReplicaCount`, do this:

1. Lower concurrency/prefetch or cap max replicas to protect the DB.
2. Inspect indexes, transaction duration, API rate limits, and connection pools.
3. Split queues across workloads with different processing latencies.
4. Add downstream circuit breakers/backoff.
5. Scale replicas only after confirming per-pod throughput grows within resource budgets.

### 13.2. Oversized Messages or Heap Near Limits

Many pods with high prefetch multiply buffered payload memory. With 256 KiB messages, 40 in-flight/pod takes at least 10 MiB **for raw body bytes alone**, excluding converters, Strings, DTOs, traces/logs, and TCP buffers—real usage is much larger.

Size prefetch and container memory requests/limits from **p95/p99 payload sizes**, not averages.

### 13.3. Quorum Queue Missing Quorum or Broker Alarms

KEDA can add consumer pods, yet the broker cannot serve a queue lacking quorum majority, hitting memory/disk alarms, or suffering network partitions. Follow a broker recovery runbook rather than scaling the app. Watch:

- Quorum leader/member availability.
- RabbitMQ connections, channels, memory/disk alarms.
- Queue publish/deliver/ACK rates.
- Spring connection factory and listener error logs.

### 13.4. Retries/Poison Messages Creating Phantom Backlogs

A deterministic failing message requeued endlessly can dominate deliveries. Autoscalers see high queue depth or message rates and scale pods up, while unique business commits stay low. Enforce **bounded retries**, backoff, dead-lettering/quarantine, and alerts on poison keys rather than throwing consumers at it.

## 14. Monitoring HPA, KEDA, and Spring AMQP

### 14.1. Minimum Dashboard

| Layer | Metrics to Display |
|---|---|
| RabbitMQ queue | Ready, unacked, total, publish rate, deliver/get rate, ACK rate, redelivers |
| RabbitMQ broker | CPU, memory/disk alarms, quorum state, channels/connections |
| Spring listener | Handler processing time mean/p95/p99, attempts, applied/duplicate/failed |
| Business DB | Commit rate, transaction latency, pool waits, deadlocks, lock contention |
| Autoscaler | Current/desired replicas, scaling events, trigger metric, KEDA ScaledObject conditions |
| Kubernetes | Pod Pending/Ready/Terminating, startup seconds, restarts, CPU throttling, OOMKilled |
| SLO | Oldest pending age, event-to-commit p95/p99, backlog drain time, retries/DLQ |

Per-queue metrics must **scope by virtual host**, especially when queues share names across vhosts or brokers.

### 14.2. Prometheus and Micrometer

RabbitMQ supports the `rabbitmq_prometheus` plugin. Spring Boot Actuator/Micrometer exports app counters and timers. For the Section 9 app, Prometheus metric names typically look like:

```text
app_consumer_processing_seconds_count
app_consumer_processing_seconds_sum
app_consumer_business_events_total{outcome="applied"}
```

Exact names/labels depend on `MeterRegistry`, naming conventions, and config—**inspect the live `/actuator/prometheus` endpoint** before authoring PromQL dashboards.

Illustrative PromQL for throughput:

```promql
sum(rate(app_consumer_business_events_total{
  outcome="applied"
}[2m]))
```

Mean processing time from timer series:

```promql
sum(rate(app_consumer_processing_seconds_sum[2m]))
/
clamp_min(sum(rate(app_consumer_processing_seconds_count[2m])), 0.001)
```

Filter these expressions by `service`, `queue`, `namespace`, and `outcome` as needed; never mix another workload's timings into your scaling target. To measure per-pod business capacity, group by `pod` and inspect percentiles/averages across pods rather than dividing Deployment totals without normalization.

### 14.3. Queue Metrics in Prometheus

RabbitMQ Prometheus exposes metrics at varying detail—from node-wide aggregates to per-object/per-queue—depending on endpoint, version, and settings. Illustrative query:

```promql
rabbitmq_queue_messages_ready{
  queue="orders.work",
  vhost="/"
}
```

Confirm **the metric actually exists on the scraped endpoint with matching labels**. Some setups scrape only aggregated metrics; per-queue tracking may require enabling per-object endpoints/configs. Never treat an empty-vector PromQL result as "queue has 0 messages."

### 14.4. Alerts Beyond Replica Counts

Practical alert set:

- `ready` rises steadily for 5–10 minutes while `business applied/s` stays low.
- `event-to-commit p99` breaches SLO across consecutive windows.
- `oldest pending age` or estimated backlog drain time exceeds thresholds.
- `desiredReplicas=maxReplicaCount` sustained while backlog does not drop.
- HPA/KEDA fails to fetch external metrics or `ScaledObject` is not Active/Ready as expected.
- Prolonged Pod Pending/NotReady states or startup exceeding scale budgets.
- High `unacked` or anomalous jumps in redeliveries/retries/DLQ.
- Database pool saturation or RabbitMQ quorum/disk alarms.

**Never equate "replicas scaled up" with "scaling succeeded."** Verify business SLOs and real throughput gains.

## 15. Securing the Autoscaler and Control Plane

KEDA needs read access to queue metrics, never permission to cause business side effects.

- Use **`TriggerAuthentication`** referencing a Secret managed by a secret manager; restrict Secret reads with RBAC.
- Separate metric-reading credentials from consumer credentials; grant RabbitMQ Management API only required read scopes.
- Enforce TLS and certificate validation; never disable TLS verification for convenience.
- Use `NetworkPolicy` to restrict pod and KEDA operator access to RabbitMQ/Management API; never expose port 15672 to the Internet.
- Never put host URIs containing passwords in logs, ConfigMaps, or shell history.
- Scope KEDA operator permissions to HPA/`ScaledObject` in target namespaces and restrict who can raise `maxReplicaCount`.
- Audit edits to `ScaledObject`, listener concurrency, and DB pools—they govern **business execution capacity**.
- Test RabbitMQ Management API outages: when scaler metrics vanish, HPA may hold current replicas or follow version-specific failure rules; document runbooks and fallbacks for your KEDA/HPA versions.

**Never conflate an app's RabbitMQ publish permission with autoscaling control.** These are two separate trust boundaries.

## 16. Tuning `minReplicas`, `maxReplicas`, Cooldown, and Scale-Up Rate

| Parameter | Base On | Failure Mode When Wrong |
|---|---|---|
| `minReplicaCount` | Latency SLO, warm-pool need, availability | Setting 0 adds cold starts and slows initial response |
| `maxReplicaCount` | DB/API quotas, RabbitMQ connection budget, cost | Too high causes connection storms and DB saturation |
| `pollingInterval` | Metric latency, API load, burst duration | Too short overloads metrics; too long misses bursts |
| `cooldownPeriod` | KEDA scale-back-to-min/zero delay | Confusing with HPA scale-down stabilization |
| HPA `scaleUp.policies` | Pod startup time and needed ramp speed | Too aggressive triggers DB connection storms; too slow builds backlog |
| HPA `scaleDown.policies` | Handler duration, drain time, duplicate risk | Too fast terminates many pods simultaneously |
| HPA stabilization | Dampening replica oscillation from noisy metrics | Causes thrashing or sluggish scale-down |
| `QueueLength` `value` | Pod effective throughput × target work time | Too high adds lag; too low over-provisions |
| Consumer `concurrency` | Thread count, per-pod DB/API budget | Raises in-flight without raising commits |
| Consumer `prefetch` | Payload size, handler time, ordering | High prefetch traps unacked messages, blunting scale-out |

### 16.1. Scale-to-Zero: When Does It Fit?

Scale-to-zero suits low-volume workloads tolerant of warm-up delays, provided:

- Queues remain durable and available with zero consumers.
- KEDA retains valid metrics and credentials to observe new backlog.
- Pods boot, connect, declare topology, and start listeners within deadlines.
- Zero consumer state lives exclusively in RAM.
- Retries/delayed messages are not stranded by activation thresholds or wrong queue metrics.
- Cold-start p99, image pulls, and cluster-autoscaler node provisioning fit budgets.

For transactional systems needing sub-few-second responses, **`minReplicaCount >= 1–2`** is usually far more practical. Load-test cold starts before choosing.

## 17. Safe Rollout and Config Change Process

Lowering `value=80` to `value=10` can multiply `desiredReplicas` overnight. Treat it as a controlled capacity change.

### 17.1. Pre-Deployment Checklist

1. Verify queue, vhost, and RabbitMQ Management endpoint/credentials for KEDA.
2. Verify ready/unacked and publish/ACK metrics on dashboards.
3. Measure `r_effective`, mean/p95 processing time, DB/API capacity, and pod startup time.
4. Set `minReplicaCount`/`maxReplicaCount` and scale rates within resource budgets.
5. Lock in and document consumer concurrency, prefetch, ACK, retry, DLQ, and shutdown timeouts.
6. Verify transaction idempotency, redelivery handling, and outbox if used.
7. Test `terminationGracePeriodSeconds` and `forceStop` on your exact Spring AMQP version.
8. Confirm no **second HPA** targets the same Deployment.
9. Test in staging with representative workloads and a clear rollback command.
10. Verify alerts for unavailable KEDA metrics, maxed-out HPA, backlog age, and DB saturation.

### 17.2. Rollout Progression

```text
Baseline
  -> KEDA with min=max=current replicas (observe first)
  -> Enable narrow autoscale range (e.g., 2-4)
  -> Burst load test and measure time-to-drain
  -> Expand range to 2-8 if DB tolerates it
  -> Open to full capacity plan and SLO cap
  -> Observe across multiple peak/off-peak cycles before signing off
```

When using `min=max` to observe, check exact HPA/KEDA behavior on your version; the key principle is **constraining initial replica swings** while validating metrics and conditions, not blindly copying a sample manifest.

### 17.3. Rollback

If scaling causes errors or DB overload:

- **Do not delete `ScaledObject` recklessly** while pods/backlog remain active; plan cleanly how replica control transfers.
- Lower `maxReplicaCount` or apply temporary limits per a state-checked runbook.
- Keep one clear owner of HPA/Deployment replicas—avoid `kubectl scale` racing the autoscaler.
- Watch unacked/requeued counts as pods terminate and verify idempotency.
- Record old settings, timestamps, replica counts, and SLO impact.

Never treat rolling back a manifest as "done" while backlog sits in the queue or DLQ/consumer state remains unreconciled.

## 18. Load Testing and Failure Injection

An autoscaler is not validated merely by creating a `ScaledObject` and watching pods increase on a backlog. Test **scale-up, steady state, scale-down, and fault recovery**.

### 18.1. Test Matrix

| Scenario | Producer / Queue | Consumer / Downstream | Expectation |
|---|---|---|---|
| Idle | Ready≈0 | Healthy DB | Holds min replicas per policy |
| Steady load | Arrival ≈ commits | Healthy DB | Stable replicas, tiny backlog |
| Traffic burst | Arrival triples | DB headroom available | Timely scale-out, backlog drains within budget |
| Slow DB | Arrival steady | Processing time 5× slower | Detects bottleneck; refuses unbounded scale |
| Excessive prefetch | Low ready, high unacked | A few slow handlers | Alerts, lower prefetch; never infer idle from ready-only |
| Poison message | Continuous retries | Permanently invalid payload | Bounded retries → DLQ; avoids futile scaling |
| Scale-in mid-work | Backlog shrinking | Pod SIGTERM | ACK after commit, unacked may redeliver, zero double effects |
| Broker node failover | Quorum queue keeps majority | Connection recovers | Consumers reconnect, backlog recovers |
| KEDA Management API down | Queue has load | Scaler fails metrics | Alerts fire; known version failure mode/fallback |
| Cold start | min=0, 1 event queued | Image pull/startup | Measure event-to-commit p99 and wake-up time |
| Strict-order queue | Large ready count | Single Active Consumer | Scaling pods will not lift throughput endlessly |
| DB pool cap | Arrival rises | DB hits ceiling | `maxReplicas` caps cleanly, limiting retries/errors |

### 18.2. Open-Loop Load Generator

When testing autoscaling, producers must emit on schedule **without slowing down just because consumers lag**. A closed-loop "send and wait for completion" test throttles itself under slowness, making autoscalers look better than reality (**coordinated omission**).

Record per run:

- Intended arrival rate and actual publish rate.
- Message IDs/timestamps, body size distribution, routing topology.
- Ready/unacked counts, unique commits/s, processing mean/p95/p99.
- Current/desired replicas and Pod Ready startup times.
- Event-to-commit p95/p99, oldest pending age, drain time.
- Redeliveries, duplicates, retries, DLQ depth, and resource alarms.

### 18.3. Meaningful Observation Timeline

```text
T+0s    Burst starts at 180 msg/s; current capacity 2 pods × 12/s
T+15s   KEDA observes rising QueueLength (depending on polling)
T+20s   HPA desired replicas increases
T+35s   New pod pulling image / starting Spring
T+50s   New pod Ready and RabbitMQ consumer registered
T+70s   Business commit rate visibly climbs
T+180s  Burst ends; backlog still draining
T+480s  HPA/KEDA may scale down per stabilization/cooldown
```

This timeline is **strictly hypothetical**, not an SLA or guaranteed Kubernetes/KEDA timing. A Ready pod might not yet have active consumer subscriptions, so measure when **consumers actually start committing work**.

## 19. Troubleshooting Common Issues

| Symptom | Hypothesis | Diagnostic Action |
|---|---|---|
| Queue grows, replicas stay flat | Wrong queue/vhost, auth error, inactive trigger, HPA metric error | `ScaledObject` conditions, HPA events, KEDA logs |
| HPA desired rises, pods stay unready | Missing node/quota, image pull, readiness or crash | Kubernetes events, resources, startup logs |
| Pods increase, commits/s stay flat | DB/API/quorum/lock bottleneck or Single Active Consumer | DB pools, RabbitMQ consumer capacity, topology |
| Ready=0 yet unacked is huge | High prefetch, stuck handlers, incomplete ACKs | `messages_unacknowledged`, handler timings, prefetch |
| Scale-in triggers redelivery spikes | Pods killed with in-flight work | Grace period, `shutdownTimeout`, `forceStop`, idempotency |
| Low CPU while ready queue climbs | Workers blocked on API/DB I/O | Processing breakdown, thread dumps, DB pools |
| High CPU while queue stays flat | JSON/deserialization, GC, retry loops | JVM/GC, poison messages, DLQ |
| Replicas thrash up and down | Overly sensitive thresholds, missing stabilization | HPA behavior, cooldown, `activationValue` |
| KEDA cannot reach Management API | Host, vhost, Secret, TLS, `NetworkPolicy`, or permissions | KEDA logs, port 15672 reachability |
| Scale-to-zero fails to wake | KEDA missing queue, expired secret, wrong queue | Trigger, `ScaledObject` conditions, metrics |
| High p99 event-to-commit with low ready | Outbox lag, unacked, slow downstream | E2E tracing, handler p99, outbox queue |
| Duplicate processing after rollout | Crash after commit before ACK or retry | Event IDs, DB unique constraints, ACK path |
| Quorum queue unavailable | Missing members/leader or broker alarm | RabbitMQ quorum/replica/health |
| One hot key drives high lag | Skewed partition/shard key | Per-shard backlog, routing, key distribution |

**Never judge an autoscaler by replica count alone.** Success means meeting backlog age and **business processing SLOs** without sacrificing data integrity.

## 20. Hands-On Labs

### Lab 1 — Measuring Backlog Accurately

Create a dedicated `orders.work` queue in a test environment. Produce messages to create these states:

- `ready=200, unacked=0`;
- `ready=0, unacked=200` using high prefetch and a slow handler;
- `ready=50, unacked=30`.

Record the difference in KEDA HTTP `QueueLength` with `excludeUnacknowledged` toggled on/off. **Outcome:** explain why two states totaling 200 demand completely different actions.

### Lab 2 — Computing Pod Count from Mean Processing

Use `Q=1,800`, `λ=60/s`, `s=0.20s`, `c=4`, `η=0.60`, `T=120s`. Compute `r_effective`, target pod count, and drain times for `N=6` and `N=7`.

**Outcome:** capacity-based sizing and explaining why `p95` cannot directly replace the mean in throughput formulas.

### Lab 3 — Instrumenting the Spring Listener

Add a `Timer` and counters to `@RabbitListener` tracking applied/duplicate/failure. Inject a transient DB fault and observe redelivery. **Outcome:** deliveries/s diverges from unique business commits/s; metrics keep low-cardinality tags.

### Lab 4 — Basic KEDA Deployment

Create the Secret, `TriggerAuthentication`, and `ScaledObject` in a test namespace using `QueueLength`, `value=80`, min=2, max=12. Record current/desired replicas and queue depth over time during a burst.

**Outcome:** observe KEDA → HPA → Deployment → consumers, without confusing KEDA with RabbitMQ cluster scaling.

### Lab 5 — Comparing QueueLength and MessageRate

Keep the same workload and run `QueueLength`-only vs. dual `QueueLength+MessageRate` triggers. Measure scale-out onset time, peak pods, DB pools, and lag.

**Outcome:** understand early-scaling vs. over-provisioning trade-offs, without mistaking two triggers for two HPAs.

### Lab 6 — Observing Prefetch Impact

Test prefetch 1, 10, and 100 with `concurrency=4` and a 500ms handler delay. Compare `ready`, `unacked`, throughput, and pod scale-out effectiveness.

**Outcome:** observe how messages trapped in existing consumers blunt scale-out when prefetch is high.

### Lab 7 — Scale-In Mid-Processing

Use a 5–10s handler, `forceStop=true`, matching `shutdownTimeout`, and 120s termination grace. Trigger scale-in while draining in a lab. **Outcome:** zero lost events and zero duplicate side effects after redelivery.

### Lab 8 — DB as the Bottleneck

Cap the DB connection pool or transaction throughput. Raise arrival rates and watch replicas, commits/s, p99, and errors. **Outcome:** prove why raising `maxReplicaCount` cannot cure DB saturation.

### Lab 9 — Single Active Consumer

Create a queue with Single Active Consumer and multiple pods. Observe active consumers, throughput, and backlog. **Outcome:** explain why standby pods do not increase parallelism on a strictly ordered queue.

### Lab 10 — Comparing KEDA ETA Against Real E2E Latency

In a lab tolerant of KEDA HTTP Management API load, test `ExpectedQueueConsumptionTime` while recording broker publish/deliver rates, queue depth, and event-to-DB-commit p95/p99.

**Outcome:** evaluate how broker-delivery ETAs correlate—or diverge—from business completion, especially under DB slowness.

### Lab 11 — KEDA Metrics Unavailable

Block Management API access or simulate a bad secret in the lab. Watch `ScaledObject` conditions, HPA events, and live replicas. **Outcome:** write a missing-metrics runbook and verify alerting.

### Lab 12 — Tuning Thresholds Against Thrashing

Oscillate traffic around activation/backlog thresholds. Measure scaling frequency, Pod Pending time, and DB connection churn while tuning `activationValue`, cooldown, and HPA stabilization.

**Outcome:** pick policies that avoid thrashing while honoring SLOs.

### Lab 13 — Planning Max Replicas Against Downstream Limits

Assume `12/s` per pod and `96 commits/s` safe DB capacity. Build a table for 2, 4, 6, 8, 10, and 12 pods computing theoretical throughput and identifying where scaling stops helping.

**Outcome:** justify `maxReplicaCount` rigorously rather than guessing from cluster CPU.

### Lab 14 — Comprehensive E2E Test

Run a mixed workload, traffic burst, 1% retry rate, and a crash between DB commit and ACK. Capture dashboards, drain duration, and event-to-commit p99. **Outcome:** demonstrate with concrete evidence whether the autoscaler met SLOs and preserved idempotency.

## 21. Self-Check Questions

1. How does `messages_ready` differ from `messages_unacknowledged`?
2. Why might `deliver/get rate` differ from unique business transaction commits?
3. What scaling decision will a ready-only autoscaler make when `ready=0` and `unacked=1,000`? Is that decision always wrong?
4. Why measure mean processing time and unique commits/s before picking a KEDA `value`?
5. State the formula estimating `r_effective` from concurrency, mean service time, and efficiency.
6. State the formula computing target pods to drain backlog within `T` while arrivals continue at `λ`.
7. If the DB caps at 100 commits/s, why won't 20 pods rated at 12/s each make the system faster?
8. Does KEDA RabbitMQ `QueueLength` automatically read the Micrometer `app.consumer.processing` timer?
9. Which protocol does KEDA's `excludeUnacknowledged` apply to, and what does it do?
10. Does `MessageRate` prove unique business completion rate?
11. Is `ExpectedQueueConsumptionTime` equivalent to p99 DB commit time?
12. How does `cooldownPeriod` differ from HPA's scale-down stabilization window?
13. Why should you never attach two independent HPAs to the same Deployment?
14. Does a Ready pod guarantee Spring `@RabbitListener` successfully subscribed to the queue?
15. How do concurrency and prefetch interact with replica counts to shape total in-flight messages?
16. Why must scale-in be tested with messages committed to DB but not yet ACKed to the broker?
17. What does `forceStop=true` change during listener container shutdown?
18. On a Single Active Consumer queue, does adding pods scale throughput linearly?
19. Why can scale-to-zero violate latency SLOs even when messages sit safely in a durable queue?
20. Which metrics prove the bottleneck is the DB rather than consumer replicas?
21. Why do infinite retries steer KEDA in the wrong scaling direction?
22. When KEDA cannot reach the RabbitMQ Management API, what should you monitor and do?

## Key Takeaways

- **RabbitMQ consumer autoscaling must reflect processing capacity**, not just CPU or raw queue depth: weigh `ready`, `unacked`, arrival rate, mean processing time, unique commit rate, and time SLOs.
- Reference sizing: `r ≈ η × concurrency / meanProcessingSeconds` and `desiredPods ≈ ceil((arrivalRate + readyBacklog / drainTimeBudget) / r)`. **Cap** the result by DB, broker, quotas, and business parallelism.
- **KEDA RabbitMQ scaler** provides `QueueLength` and `MessageRate`; combine `TriggerAuthentication`, `ScaledObject`, HPA behavior, and security controls to drive Kubernetes Deployments—not to scale the broker itself.
- **`ExpectedQueueConsumptionTime` estimates from broker delivery metrics**, not event-to-DB-commit latency. To scale on real processing times, instrument Micrometer and use calibrated thresholds or custom metrics/controllers.
- **Scale-in must be safe**: listeners stop accepting work, active deliveries finish or redeliver, ACKs follow commits, idempotency guards against duplicates, and `terminationGracePeriodSeconds`, `shutdownTimeout`, and `forceStop` align.
- **Never scale blindly** when downstream saturates, Single Active Consumer caps parallelism, or retries/DLQs create phantom backlogs. Validate decisions with backlog drain times, p95/p99 SLOs, and business completion rates.

## References

- [KEDA 2.21 — RabbitMQ Queue Scaler](https://keda.sh/docs/2.21/scalers/rabbitmq-queue/)
- [KEDA — ScaledObject Specification](https://keda.sh/docs/2.21/reference/scaledobject-spec/)
- [KEDA — Authentication](https://keda.sh/docs/2.21/concepts/authentication/)
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
