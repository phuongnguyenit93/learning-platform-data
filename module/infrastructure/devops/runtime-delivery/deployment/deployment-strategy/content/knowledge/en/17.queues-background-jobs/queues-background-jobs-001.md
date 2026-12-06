# Identifying Differences Between Deploying HTTP Services and Queue Consumers

> **Chapter: Queues and Background Jobs.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resource, and risk requirements; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud platforms. This lesson distinguishes two workload types during release: **HTTP request-serving services** and **consumers that pull messages from queues for background processing**. They may share the same Deployment strategy, but their work distribution, shutdown, completion acknowledgement, and rollback mechanisms differ.

## 1. Two workload types, two ways of receiving work

### HTTP services

An HTTP service typically receives requests from a load balancer, Ingress, API gateway, or direct client. The router selects an eligible instance, which processes the request and returns a response over the connection. During a rollout, the goals are:

- Stop sending new requests to instances about to terminate.
- Allow in-flight requests and connections to finish or close by a deadline.
- Add new instances to routing after startup and readiness pass.
- Keep error rate, latency, and capacity within SLOs.

### Queue consumers

A queue consumer actively connects to a broker, receives messages, processes them, and sends an acknowledgement (acknowledge/commit) so the broker knows the message has been processed according to system semantics. The broker or consumer group decides which worker is assigned which messages/partitions. During a rollout, the goals are:

- Stop taking new messages from consumers about to terminate.
- Finish, checkpoint, or allow messages to be safely redelivered.
- Ack/commit only after results have been durably persisted according to the contract.
- Prevent message loss, uncontrolled duplicate processing, or ordering violations.
- Keep queue lag and job completion time within thresholds.

Key difference: HTTP is typically coordinated by routing requests to backends; queue consumers receive work through broker delivery, acknowledgement, offset, and partition mechanisms. Changing a Service selector or Pod readiness does not automatically stop a consumer polling a queue.

## 2. Direct comparison of HTTP services and queue consumers

| Criterion | HTTP service | Queue consumer |
| --- | --- | --- |
| Work source | Client/gateway sends requests | Broker pushes messages or consumer polls |
| Distribution mechanism | Load balancer, Ingress, Service mesh, client routing | Queue, subscription, consumer group, partition |
| Scheduled unit | Request or connection depending on layer | Message, batch, partition, or lease |
| Readiness signal | Readiness for router backend selection | Application ready to connect and receive messages; broker does not natively understand Kubernetes readiness |
| Stop accepting new work | Remove endpoint/route, close listener, or stop accepting | Pause/stop polling, cancel subscription, or stop fetching |
| In-flight work | In-flight HTTP request/stream | In-flight message, batch, or partition task |
| Completion confirmation | Return response; client may retry on timeout | Ack, commit offset, or delete message from queue |
| Process crash mid-processing | Client may time out and resend | Broker typically redelivers or consumer rereads depending on ack/offset mechanism |
| Duplication risk | Request retries after timeout | Redelivery, rebalance, retry, and mistimed commit/ack |
| Ordering | Usually no global ordering across requests | May have ordering per queue/partition/key, depending on broker |
| Key metrics | RPS, 4xx/5xx, latency, active connections | Queue lag, oldest message age, in-flight, ack rate, retry, DLQ |
| Autoscaling | RPS, concurrency, CPU, latency | Queue depth/lag, oldest age, processing rate, partition count |
| Rollback | Shift route back to stable version | Requires compatibility with messages, committed data, and executed side effects |

## 3. Why Pod readiness alone is insufficient to control consumers

For an HTTP service, the readiness probe typically reflects whether a Pod should receive new requests via a Kubernetes Service. When readiness fails, the EndpointSlice is updated, and proxies stop selecting the Pod after propagation delay.

For a queue consumer, the broker typically maintains separate connections and subscriptions. If readiness turns false while the application keeps polling or the broker keeps pushing messages over an existing connection, the consumer still receives work. Kubernetes does not automatically issue a pause consumer command just because a readiness probe fails.

A worker can use readiness to report status to the Deployment controller or observability systems, but application logic must tie that status to the broker:

1. Transition the worker into drain mode.
2. Stop polling/fetching or issue a pause subscription/partition command.
3. Wait for or process in-flight messages.
4. Ack/commit according to proper semantics.
5. Close connections and exit the process.

Worker readiness should represent the ability to accept more work, while liveness represents whether the process is still healthy. When a worker is draining normally, liveness should usually still succeed; if liveness fails because the worker stops accepting messages, kubelet may restart the worker mid-processing.

## 4. Safe shutdown of an HTTP service

An HTTP service typically needs to coordinate:

1. Switch readiness to false to stop Pod selection for new requests.
2. Wait for EndpointSlice, Ingress, service mesh, or load balancer updates.
3. Stop accepting new connections/requests.
4. Complete in-flight requests within a deadline.
5. Send protocol-appropriate close signals: close keep-alive, HTTP/2 GOAWAY, graceful stop for gRPC, or close frames for WebSockets.
6. Close connection pools and resources; exit before the termination grace period expires.

Kubernetes example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

The manifest is an example; `/internal/drain` must be implemented and protected by the application. The handler flips readiness to false, stops accepting new requests, and waits for current requests up to a deadline. `preStop` consumes part of `terminationGracePeriodSeconds`, not extra time added on top. Hook timing, propagation, and graceful shutdown must be aligned with load balancer timeouts.

## 5. Safe shutdown of a queue consumer

A consumer needs a drain procedure tailored to broker and application semantics. General pattern:

```text
Receive SIGTERM / drain request
          |
          v
Set state to DRAINING
          |
          v
Stop polling / fetching / receiving new deliveries
          |
          v
Count and wait for in-flight messages
          |
          v
Processing complete and results durably persisted?
       /                  \
     Yes                  No / deadline expired
      |                              |
      v                              v
Ack / commit in proper         Do not ack or commit
order and semantics            incomplete work
      |                              |
      +---------------+--------------+
                      |
                      v
Close consumer, connections, and process
```

Key steps to note:

- Stop receiving new messages before waiting on in-flight work.
- Do not ack before data/results are durably committed.
- On deadline expiration, allow unfinished messages to be redelivered or reread.
- Use an idempotency key so redelivered messages do not create duplicate side effects.
- Record in-flight messages, drain duration, and reasons for forced shutdown.
- Prevent the process from being killed via SIGKILL before finishing or handing off state safely.

### 5.1. Ack after processing or ack before?

With brokers supporting manual acknowledgement, the safer pattern is usually to process and commit results first, then ack. If the process crashes after committing results but before acking, the message may be redelivered; idempotency ensures the second execution does not duplicate side effects.

If you ack before persisting results, the process can crash after acking but before committing, causing the broker to consider the message done while business state was never saved. This creates a risk of lost work.

There is no universal exactly-once guarantee from the broker alone. You must account for transactions, outbox/inbox, idempotency, deduplication, and target system semantics.

## 6. Differences by broker type

The same shutdown handler cannot be used across all brokers. You must understand how each broker dispatches work and confirms progress.

### 6.1. RabbitMQ and queue acknowledgement

With RabbitMQ, a consumer receives deliveries and sends acknowledgements after processing. During shutdown:

- Cancel the consumer subscription so the broker stops delivering new messages to that consumer.
- Process in-flight deliveries.
- Ack completed messages; nack/requeue or close the connection so unacked messages are requeued per configuration.
- Cleanly close channels/connections.
- Control prefetch to cap the number of in-flight messages per consumer.

If auto-ack is used, the broker may treat a delivered message as complete before the application finishes processing it; a process crash can lose messages. For critical work, understand the trade-offs and generally consider manual acknowledgement.

### 6.2. Apache Kafka and consumer groups

Kafka consumers read records by partition and manage offsets. During rollout:

- Instances in the same consumer group share partitions.
- When members leave/join, the group may rebalance and reassign partitions.
- The consumer must stop polling for new records, process in-flight records, and commit appropriate offsets before leaving the group.
- With asynchronous processing, never commit an offset past an unfinished record in that partition.
- Rebalances can cause records to be reprocessed if offsets are uncommitted; handlers must be idempotent.

Kafka does not ack individual messages the same way RabbitMQ does. Offset commits represent the position a consumer has confirmed as processed. For a given partition, if record offset 101 is not yet finished and the consumer commits offset 105, subsequent reads may skip the unfinished record. Completion order and safe offset commits must be managed explicitly.

If a different consumer group ID is used for the new version, the new group typically reads the entire stream with its own offsets, rather than receiving only a fraction of messages. This is a critical point when designing canary consumers.

### 6.3. Amazon SQS and visibility timeout

With SQS, a message is hidden during its visibility timeout after a consumer receives it. Once processed, the consumer deletes the message; if not deleted before the timeout expires, the message may reappear and be received by another consumer.

During shutdown:

- Stop receiving new messages.
- Wait for in-flight messages to finish within the deadline.
- Delete messages only after results are committed.
- For long processing times, extend the visibility timeout via heartbeats up to a reasonable limit.
- If shutting down before completion, do not delete the message; allow it to be redelivered.

A visibility timeout that is too short causes redeliveries while the worker is still processing. Too long delays recovery when a worker dies. Calibrate it against actual processing duration and renewal mechanisms.

## 7. Deploying HTTP services and consumers across different strategies

Recreate, Rolling Update, Blue-Green, and Canary can all be used for both workload types, though control mechanisms differ.

| Strategy | HTTP service | Queue consumer |
| --- | --- | --- |
| Recreate | Stop old instances then start new ones; may cause outage if no other replicas exist | Stop old consumers then start new ones; queue retains messages, but backlog grows while no workers run |
| Rolling Update | Replace Pods incrementally; readiness and connection draining protect requests | Old/new consumers may run concurrently; requires message compatibility, group rebalance handling, and in-flight care |
| Blue-Green | Two pools run concurrently; router shifts requests to Green | Two worker pools must not independently process the same stream if duplicates occur; must control group/queue, leases, or stop old pool first |
| Canary | Route a percentage of requests/users to new version | Cannot default to splitting 5% of messages by HTTP weight; must design routing by key/partition/queue or safe shadow consumers |

### 7.1. Recreate

**HTTP:** if there is only one replica, the gap between stopping the old version and the new version becoming Ready causes downtime. If other replicas sit behind a Service, the service stays up with reduced capacity.

**Consumer:** the queue holds messages while no consumers are running, so stopping workers generally does not lose messages if the broker is durably configured and producers publish properly. However, queue lag and oldest message age increase; business deadlines may slip. Upon restart, new workers must clear the backlog and may need controlled concurrency scaling.

### 7.2. Rolling Update

**HTTP:** Kubernetes can create new Pods before deleting old ones. Readiness determines whether new Pods enter endpoints; old Pods must drain requests before terminating.

**Consumer:** new Pods may join the consumer group while old Pods are still active. The broker may redistribute partitions or deliveries. Ensure old and new versions both understand the message schema during the overlap window; limit the number of new consumers to avoid continuous rebalances or database capacity exhaustion.

With Kafka, scaling/rolling members of the same group typically triggers a rebalance. With RabbitMQ, multiple consumers on the same queue compete for deliveries; prefetch and ack control how many messages each worker holds. A Deployment's `maxUnavailable: 0` cannot guarantee zero message loss or zero duplicates.

### 7.3. Blue-Green

**HTTP:** Blue serves requests, Green is tested, and the router shifts traffic. Rollback can point the router back to Blue if Blue remains compatible with current data.

**Consumer:** you must define how Green receives messages. If Blue and Green share the same queue or Kafka consumer group, they may share work during overlap. If Green uses a separate consumer group on the same Kafka topic, Green may reread the entire stream and re-execute side effects. If both bind queues in a fan-out topology, a single message may be duplicated into both queues.

For a controlled cutover, you can:

1. Stop Blue from accepting new messages.
2. Wait for in-flight work to finish and commit/ack.
3. Verify offset/queue state and data.
4. Start Green consumption.
5. Monitor lag, duplicates, schema errors, and business outcomes.

If Blue and Green must run concurrently, design explicit semantics: a shared logical consumer group splitting partitions, leases/fencing for exclusive jobs, or read-only shadow consumers producing no side effects.

### 7.4. Canary

**HTTP:** a gateway/service mesh can route a percentage of requests to Canary; Canary responses are returned for those requests.

**Consumer:** brokers typically distribute by message, partition, or competing consumer rather than HTTP request percentages. With Kafka, a separate canary group normally reads the entire topic independently; it does not automatically receive 5% of records. With RabbitMQ, adding a consumer to the same queue does not guarantee exactly 5% of messages because prefetch, processing speed, and dispatch affect distribution.

Ways to design a canary consumer:

- Route a defined set of keys/tenants/partitions to the new consumer.
- Create a dedicated queue/topic for an experimental message cohort.
- Use deterministic sampling by message key and ensure only one version executes business side effects.
- Run a shadow consumer reading copies without committing side effects to production systems.

Ensure ordering by key so the same aggregate is not processed concurrently by two versions with incompatible contracts. If sampled messages are duplicated, shadow consumers must be read-only or use an isolated sink.

## 8. Message compatibility during rollout

Consumer rollouts often have a mixed-version window: old and new producers, and old and new consumers may run simultaneously. Build a compatibility matrix:

| Producer | Old consumer | New consumer | Condition |
| --- | --- | --- | --- |
| Producer v1 | Supported | Supported | New consumer can read v1 messages |
| Producer v2 additive | Supported if tolerant reader | Supported | Old consumer safely ignores new fields |
| Producer v2 semantic change | Not supported by default | Supported | Requires versioned events, adapters, or transformation |

Principles:

- Add optional fields first; never silently alter semantics.
- Keep consumers capable of reading old messages while queues/retries/DLQs still contain them.
- Version events when contracts change.
- Use a schema registry or contract tests if supported.
- Remove old parsers only after old messages exceed retention or have been verified migrated.
- Preserve idempotency and ordering semantics across versions.

### 8.1. Expand-contract for event schemas

1. **Expand:** new consumers understand both old and new schemas; producers do not emit newly required fields yet.
2. **Migrate:** deploy new consumers across groups/regions; validate v1/v2 messages.
3. **Switch producer:** start emitting the new schema per policy.
4. **Observe:** monitor parse errors, DLQ, lag, and consumer versions.
5. **Contract:** remove old parsers/fields only when no messages or consumers still depend on them.

Do not bundle breaking schema changes with the initial consumer rollout while old workers or queued old messages still exist.

## 9. Sample Kubernetes Deployment for a queue consumer

The example below illustrates a worker with graceful shutdown timing, separate readiness/liveness probes, and resource limits. The application must implement drain logic against the broker client itself.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-consumer
  namespace: production
spec:
  replicas: 4
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: invoice-consumer
  template:
    metadata:
      labels:
        app: invoice-consumer
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.com/team/invoice-consumer:2.8.0
          env:
            - name: QUEUE_NAME
              value: invoices
            - name: CONSUMER_GROUP
              value: invoice-workers
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "90"
          startupProbe:
            exec:
              command:
                - /app/healthcheck
                - startup
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            exec:
              command:
                - /app/healthcheck
                - ready-to-consume
            periodSeconds: 5
            failureThreshold: 1
          livenessProbe:
            exec:
              command:
                - /app/healthcheck
                - alive
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

Healthcheck commands are illustrative. `ready-to-consume` should return false before the broker client initializes or while draining, though false readiness does not automatically pause broker deliveries. The application must pause/cancel subscriptions in its shutdown handler. If using `preStop`, the hook must invoke a controlled drain endpoint/command; do not use a bare sleep to replace consumer logic.

### 9.1. Graceful shutdown pseudocode

```typescript
let draining = false;

async function onSigterm() {
  if (draining) return;
  draining = true;

  // Stop taking new messages before waiting for in-flight work.
  await consumer.pauseOrCancelSubscription();

  const completed = await waitForInFlight({
    timeoutMs: 90_000
  });

  if (!completed) {
    // Do not acknowledge unfinished work.
    await consumer.leaveUnfinishedForRedelivery();
  }

  await consumer.commitCompletedWorkSafely();
  await consumer.close();
  process.exit(0);
}
```

This pseudocode illustrates ordering, not a universal API across all brokers. Kafka requires managing offsets continuously per partition and completed record; RabbitMQ requires ack/nack per delivery; SQS requires deleting messages or letting visibility timeouts expire. `leaveUnfinishedForRedelivery` must be implemented per broker rather than treated as a standard call.

## 10. Ack, offset, retry, and idempotency

### 10.1. At-most-once, at-least-once, and effectively-once

| Semantics | Characteristics | Risks |
| --- | --- | --- |
| At-most-once | Messages may not be reprocessed after confirmation | Risk of losing work if confirmed too early |
| At-least-once | Unconfirmed messages may be redelivered | Risk of duplicate processing |
| Exactly-once/effectively-once | Guarantee scope depends on broker, transactions, and target systems | Cannot be inferred solely from consumer config; external side effects still require idempotency |

In many business systems, at-least-once combined with idempotent handlers is the practical choice. Handlers persist an idempotency key or event ID alongside business results in an appropriate transaction.

### 10.2. Inbox/deduplication example

```sql
BEGIN;

INSERT INTO processed_messages (message_id, processed_at)
VALUES ('evt-1001', CURRENT_TIMESTAMP)
ON CONFLICT (message_id) DO NOTHING;

-- Execute business updates only if the new message_id was recorded.
-- Persist the dedup marker and business results in the same transaction.

COMMIT;
```

This pattern is illustrative; inspect the insert result to determine whether the message was previously processed. If a side effect involves calling a payment/email API outside the database, a SQL transaction cannot roll back that external call. Use an outbox, partner idempotency keys, and reconciliation.

### 10.3. Retries and dead-letter queues

A failing message must not be retried infinitely at high speed:

- Use retries with backoff and jitter.
- Distinguish transient errors from unprocessable data errors.
- Cap retry attempts or total retry duration.
- Route messages exceeding limits to a DLQ/quarantine.
- Log the reason, message ID, schema version, and consumer version.
- Maintain a safe data-fix/replay procedure.

During rollout, a spike in DLQ entries may indicate the new consumer cannot parse old messages. Do not purge the DLQ to clean up dashboards; preserve evidence and fix the root cause.

## 11. Impact of Rolling Updates on consumer capacity

For an HTTP service, `maxSurge: 1` temporarily creates an extra Pod to preserve capacity. For a consumer, adding a Pod increases the number of consumers competing for messages, causing:

- Consumer group rebalances (Kafka).
- Shifted delivery distribution and in-flight message counts.
- Higher database connections and downstream concurrency.
- Altered completion ordering if the same key is processed concurrently in an unsafe way.
- Sudden load spikes when backlogs are large.

Conversely, `maxUnavailable: 0` does not mean consumer capacity is always preserved. A new Pod may be Ready without having been assigned partitions yet; old Pods may lose partitions during rebalances; new workers may have cold caches or uninitialized connection pools.

Before rollout, calculate:

- Total consumers and maximum concurrency.
- Partition/queue counts and key distribution.
- Database connection pool sizes per Pod.
- Downstream rate limits.
- Queue lag and drain duration.
- Backlog processing capacity after the rollout finishes.

### 11.1. Partitions limit Kafka parallelism

In Kafka, the number of active consumers in a group cannot exceed the number of partitions and still give each consumer a partition; excess consumers sit idle. Increasing replicas does not always increase throughput. To increase parallelism, evaluate partition counts, key distribution, and ordering guarantees before making changes.

Adding partitions can alter how keys map in certain partitioner configurations, so assess ordering and stateful processing before expanding.

### 11.2. Backlog-based autoscaling

Queue consumers can scale on queue depth, lag, or oldest message age. KEDA can apply the corresponding broker scaler. However:

- Do not scale beyond partition counts or downstream limits.
- Configure cooldown periods to prevent replica flapping.
- Avoid scaling down while many messages are in flight.
- During rollouts, coordinate autoscalers with Deployment controllers to avoid continuous rebalances.
- Cap concurrency and connections per Pod.

## 12. Blue-Green and Canary for consumers: common pitfalls

### 12.1. Two independent consumer groups do not split load

With Kafka, if Blue and Green use two distinct group IDs on the same topic, each group may independently read the entire stream. If both write to the same database or call the same APIs, side effects may be duplicated.

With RabbitMQ, two queues bound to the same exchange can receive two copies of every message; two consumers on the same queue typically compete for deliveries. These are distinct semantics that must be differentiated.

### 12.2. Canary does not default to 5% of messages

Do not simply add one new consumer and call it a 5% Canary. Message distribution depends on the broker, partitions, prefetch, processing speed, and assignments. To control percentages:

- Split by defined keys, tenants, or partitions.
- Route new messages for the test cohort to a dedicated queue/topic.
- Use deterministic sampling at the producer or router and ensure only one consumer executes side effects.
- Use shadow copies for comparison without committing business changes.

Verify message ordering and whether related messages for the same aggregate pass through the same version.

### 12.3. Shadow consumers

A shadow consumer can read message copies to verify parsers, schemas, latency, and logic. However:

- Do not ack/commit on the production stream in a way that drops messages for the primary consumer.
- Do not write to production business databases or trigger external side effects.
- Use separate groups/subscriptions and sinks per broker semantics.
- Label shadow telemetry to exclude it from business metrics.
- Bound load so it does not impact primary consumers.

With Kafka, a separate shadow group can read the stream independently; with RabbitMQ, a dedicated queue receiving copies is needed so both primary and shadow receive the same messages. This design must account for retention, throughput, and data permissions.

## 13. How HTTP service and consumer rollbacks differ

| Scenario | HTTP service | Queue consumer |
| --- | --- | --- |
| New version fails before taking traffic | Do not route to new version; keep Stable | Prevent new consumer from taking messages or stop subscription |
| New version fails mid-processing | Route new requests back to Stable; drain old requests | Stop accepting new messages; complete or let unfinished messages redeliver |
| Side effects already executed | Inspect retried requests and committed transactions | Inspect acked/committed messages, executed side effects, and duplicates |
| Binary rollback | Revert route/image to old version | Run old consumer only if it can read existing messages and new data |
| Queue/backlog | No direct request queue backlog unless async downstream exists | Backlog may grow during downtime; plan SLA and catch-up capacity |
| New schema | Blue must read data written by Green | Old consumer must understand messages and records created by new consumer |

### 13.1. Consumer rollback procedure

1. Halt promotion and stop faulty consumers from accepting new messages.
2. Verify broker semantics: ack, offset, visibility timeout, partitions, and redelivery.
3. Wait for in-flight work to finish; unfinished items must be redelivered or left in a resumable state.
4. Audit acked/committed messages and executed side effects.
5. Confirm old consumers can read current schemas, state, and queued messages.
6. Start old consumers within the planned logical subscription/group.
7. Monitor lag, redelivery, DLQ, duplicates, and business invariants.
8. Reconcile partially processed transactions; never just swap the image and close the incident.

If the new version has already emitted messages the old consumer cannot understand, you may need a forward-fix, adapter, or message conversion. A simple binary rollback is not enough.

## 14. Workload-specific observability

### 14.1. HTTP service

- Request rate by version/region.
- 4xx/5xx, timeouts, resets, and retries.
- p50/p95/p99 latency.
- Active connections and in-flight requests.
- Pod readiness/restarts, CPU/memory/throttling.
- Load balancer target health and route weights.

### 14.2. Queue consumer

- Queue depth and oldest message age.
- Consumer lag/offset lag by group and partition.
- Messages received, processed, and acked/committed.
- In-flight counts and processing duration.
- Retry counts, redeliveries, nacks, and DLQ counts.
- Rebalance counts/duration and partition assignments.
- Visibility timeout expiries or unacked deliveries.
- Duplicate/idempotency hits and business processing failures.
- Consumer version, group ID, queue/topic, and schema version.

Metrics must carry release/version and consumer group labels. Do not aggregate groups or partitions into a single number that hides a stuck partition.

### 14.3. Consumer promotion gates

Before scaling up replicas or letting a new version handle all messages, verify:

- Parse/contract tests pass for old and new messages.
- Processing success rate has not degraded.
- Oldest message age and lag stay within thresholds.
- DLQ/retries show no abnormal spikes.
- Idempotency and ordering remain intact.
- Databases/downstreams have sufficient capacity.
- Shutdown/rebalance tests show zero message loss.
- Rollback to old consumers has been tested against current data.

## 15. Practice exercise: rolling out an invoice consumer

### Context

The system has `invoice-api` serving HTTP and `invoice-consumer` processing `InvoiceRequested` messages. Consumer v2.8 changes tax calculation logic and adds a `tax_region` field. The queue retains messages for 7 days; certain failed messages can be replayed from the DLQ after 30 days. The consumer runs 4 replicas on Kubernetes.

The team plans a Rolling Update with:

- `maxSurge: 1`
- `maxUnavailable: 0`
- `terminationGracePeriodSeconds: 120`
- p99 message processing time of 45 seconds.
- Some batch messages taking up to 80 seconds.

### Tasks

1. Explain why readiness false does not automatically stop the consumer from polling messages.
2. Design the SIGTERM sequence: stop intake, drain, ack/commit, and close.
3. Determine the timeout/grace period needed given the 80-second batch messages.
4. Check whether consumer v2.7 can read messages containing `tax_region` and records written by v2.8.
5. Explain how Kafka consumer group rebalances differ from RabbitMQ competing consumers.
6. Propose a way for a canary consumer to receive a controlled subset of messages.
7. Define metrics and abort/rollback conditions.

### Solution hints

Readiness only affects Kubernetes endpoints and rollout status; the application itself must pause/cancel subscriptions or stop polling. On SIGTERM, the worker enters DRAINING, stops fetching new messages, waits up to a deadline, acks/commits only completed messages, and leaves incomplete messages for redelivery/rereading. The grace period must exceed the maximum allowed drain time plus cleanup and safety margin; a 45-second p99 is insufficient if valid batches run for 80 seconds.

Before rollout, consumer v2.7 must be tested against new messages and data written by v2.8. If it cannot parse `tax_region` or new semantics, rolling back to the old consumer may fail; use expand-contract, compatibility mapping, or a forward-fix. With Kafka, sharing a group ID splits partitions and triggers rebalances when members change; a different group ID can reread the entire stream. With RabbitMQ, consumers on the same queue compete for deliveries, while a separate queue receives copies and can create dual processing streams. Canary consumers must partition messages by key/tenant/partition or run as read-only shadows; never assume adding a Pod equals 5% of messages.

Abort if processing failures, DLQ, lag, duplicates, or data invariants breach hard thresholds. During rollback, audit offsets/acks and side effects before starting the old consumer.

## 16. Pre-deployment checklist for HTTP services

- [ ] Readiness reflects capacity to accept new requests.
- [ ] Application handles SIGTERM and graceful shutdown.
- [ ] Request/connection draining is verified through Ingress/LB/service mesh.
- [ ] HTTP keep-alive, HTTP/2, gRPC, and WebSockets have proper close policies.
- [ ] maxSurge/maxUnavailable match capacity.
- [ ] Error rate, latency, active connections, and target health have dashboards.
- [ ] Old version can read new data within the rollback window.

## 17. Pre-deployment checklist for queue consumers

- [ ] Broker and ack/offset/visibility timeout semantics are identified.
- [ ] Drain mode stops polling/fetching/consumer subscriptions.
- [ ] In-flight messages finish or are safely left for redelivery.
- [ ] Ack/commit occurs only after durable persistence.
- [ ] Idempotency/deduplication protects side effects upon redelivery.
- [ ] Kafka offset commits never advance past unfinished records.
- [ ] Rebalance, prefetch, partitions, and concurrency have been tested.
- [ ] Old and new consumers maintain message/schema compatibility during overlap.
- [ ] Canary/Blue-Green setups do not accidentally create duplicate-processing consumer groups or queues.
- [ ] Queue lag, oldest age, retries, redeliveries, DLQ, and duplicates are monitored.
- [ ] Grace period covers the longest permitted message/batch.
- [ ] Rollback checks acked/committed messages and data created by the new version.

## Key takeaways

HTTP services receive requests from routers; queue consumers pull messages from brokers. Therefore, HTTP deployments focus on readiness, routing, and connection draining; consumer deployments focus on stopping intake, in-flight messages, acks/offsets, redelivery, idempotency, and rebalances.

Rolling Updates can leave multiple consumer versions running simultaneously; this is safe only when message schemas and data remain compatible. A consumer canary is not automatically a message percentage like weighted HTTP routing. Blue-Green workers require explicit consumer group/queue ownership to prevent duplicate processing. Before rolling back, know which messages were committed, which side effects occurred, and whether the old version can handle current state.
