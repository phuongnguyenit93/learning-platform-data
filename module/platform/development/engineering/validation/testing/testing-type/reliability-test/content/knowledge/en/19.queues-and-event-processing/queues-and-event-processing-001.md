# Broker Outage, Disconnection, and Reconnection

A broker is an intermediary that receives, stores, or distributes messages between producers and consumers. When the broker stops or the network path to the broker is interrupted, the application may lose connectivity even though the application process itself remains healthy. Producers may hold messages awaiting confirmation, consumers may lose their sessions or partition ownership, and unacknowledged messages may be redelivered once connectivity recovers.

Reliability testing must verify the entire failure lifecycle: detecting that the broker is no longer serving, stopping or throttling new work, keeping message state safe, attempting controlled reconnection, restoring topology and subscriptions, resuming processing, and reconciling data. A successfully re-established socket is not enough to conclude that the system has recovered. The application is truly ready only when it has authenticated, obtained the required metadata, restored queues/topics/partitions, and can send or receive messages according to contract.

## 1. Types of Broker Outages to Distinguish

“Broker down” can refer to several different situations. Each situation produces its own detection behavior, recovery time, and data risks:

| Incident Type | Client-Side Signals | Primary Risks |
| --- | --- | --- |
| Broker process stops | Connection reset/refused, heartbeat timeout | Connection loss, in-flight requests have uncertain outcomes |
| Broker restarts | Connection closes then endpoint becomes active again | Simultaneous client reconnects, old sessions/channels no longer exist |
| Network partition | TCP timeout, missed heartbeats, hung connections | Client does not know whether broker received or committed messages |
| DNS/service discovery failure | Failed resolution or stale endpoint returned | Repeated reconnects to an invalid address |
| Listener/port unavailable | Connect refused or handshake failure | Process may be alive while broker is not accepting traffic |
| TLS/certificate failure | Handshake failure | Retries cannot fix configuration or certificate errors |
| Authentication/authorization failure | TCP connection succeeds but is rejected | Cannot publish/consume even though socket is open |
| Broker overload | Connection limit, throttling, request timeout | Backlog, retry storm, and resource exhaustion |
| Leader/controller change | Stale metadata or routes no longer valid | Producers/consumers must refresh topology |
| Loss of a cluster node | Client fails over to another node or rebalances | May lose capacity, partitions, or quorum |

Do not lump every error into a single “disconnected” state. A network timeout may be transient; an expired certificate or wrong credential usually requires a configuration fix. If the application retries every error at the same cadence, it can generate useless load and obscure the real cause.

## 2. Connection State Model

A broker client typically has more states than just connected/disconnected. Conceptual model:

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: retry allowed
    CONNECTING --> AUTHENTICATING: TCP/TLS established
    CONNECTING --> BACKOFF: connect failure
    AUTHENTICATING --> RESTORING: credentials accepted
    AUTHENTICATING --> BLOCKED: permanent auth/config error
    RESTORING --> READY: metadata and subscriptions restored
    RESTORING --> BACKOFF: restore failure
    READY --> DISCONNECTED: broker/network failure
    READY --> DRAINING: application shutdown
    BACKOFF --> CONNECTING: delay elapsed
    BACKOFF --> BLOCKED: retry budget exhausted
    BLOCKED --> CONNECTING: operator/config change
    DRAINING --> DISCONNECTED: client closed
```

Meaningful states:

- **DISCONNECTED:** client has no usable connection.
- **CONNECTING:** resolving endpoint, opening socket, and performing TLS if configured.
- **AUTHENTICATING:** broker accepted connection while client authenticates.
- **RESTORING:** client is fetching metadata, opening channels/sessions, declaring topology, or registering subscriptions.
- **READY:** publish/consume can proceed according to contract.
- **BACKOFF:** waiting before the next reconnect attempt.
- **BLOCKED:** configuration error or retry budget prevents the client from continuing automatically.
- **DRAINING:** application proactively stops accepting work and closes the client.

Do not transition to READY merely because the TCP handshake succeeded. With some brokers, the client also needs cluster metadata, partition leaders, queue declarations, consumer group assignment, or subscription confirmation. Only after these steps should readiness be reported to business flows.

## 3. Detecting Disconnection

Clients can detect a broker outage through:

- Socket closed or reset.
- Connect attempt refused.
- Publish/fetch request exceeding timeout.
- Heartbeat or keepalive receiving no response.
- Consumer session expiration.
- Broker returning unavailable, leader change, or throttling errors.
- DNS or service discovery failing to locate an endpoint.

Different mechanisms have different detection latencies. Socket resets are usually noticed quickly; network partitions may only be detected after a heartbeat/session timeout. Overly long timeouts increase time spent in an uncertain state; overly short timeouts can trigger false positives during network slowness.

Tests should measure from when the fault actually takes effect to when the client leaves READY. Do not use the moment the operator presses the fault trigger as the sole reference if the fault controller applies changes with a delay. Record all of the following:

- Timestamp fault was requested.
- Timestamp fault took effect on the network/broker.
- Timestamp client detected the error.
- Timestamp of the first reconnect attempt.
- Timestamp client returned to READY.
- Timestamp the first message was successfully published/consumed.

The final milestone is often more important than socket reopening. It demonstrates that the business flow is actually working.

## 4. Distinguishing Broker Recovery from Application Recovery

The broker may already be healthy while the application still has not reconnected because:

- Client is waiting in a long backoff.
- DNS cache still holds the old endpoint.
- Connection pool fails to evict broken connections.
- Credentials or certificates are no longer valid.
- Metadata cache has not been refreshed.
- Old channels/sessions are reused incorrectly.
- Queues/topics have not been declared or subscriptions have not been re-registered.
- Consumer group is rebalancing.
- Producer buffer is full or transactions have not been recovered.
- Circuit breaker or retry budget is still blocking requests.

Therefore, measure two separate durations:

1. **Broker recovery time:** from fault start until the broker can accept traffic per health/cluster criteria.
2. **Application recovery time:** from fault start until producers/consumers complete a verifiable operation.

If the broker becomes healthy in 5 seconds but consumers only resume processing messages after 45 seconds, end-to-end recovery time is 45 seconds. Reporting only broker health produces an overly optimistic assessment.

## 5. Safe Reconnection Sequence

A reconnection procedure typically needs to:

1. Mark the old connection/session as unusable.
2. Stop sending new requests over the failed connection.
3. Record in-flight publishes/acks with uncertain outcomes.
4. Wait for backoff according to retry policy.
5. Resolve endpoints or fetch fresh broker metadata.
6. Open TCP/TLS connection and authenticate.
7. Recreate channels/sessions or refresh topology.
8. Restore queue/topic declarations, subscriptions, consumer groups, or partition assignments according to broker semantics.
9. Re-establish prefetch, flow control, heartbeat, and required transaction state.
10. Transition the client to READY after verifying an actual publish/consume operation.

Not every client automatically restores all state. Read and test the behavior of the library in use. Some clients automatically recover connections but require the application to recreate channels or consumers. Some clients refresh metadata automatically but do not recover open transactions.

### Reconnect Sequence

```mermaid
sequenceDiagram
    participant App as Application
    participant Client as Broker client
    participant Broker as Broker/cluster
    participant Store as Source of truth
    App->>Client: Publish/consume
    Client--xBroker: Connection lost
    Client->>App: Connection state = unavailable
    App->>App: Pause or buffer within limits
    Client->>Client: Backoff with jitter
    Client->>Broker: Resolve, connect and authenticate
    Broker-->>Client: Connection accepted
    Client->>Broker: Restore metadata/session/subscription
    Broker-->>Client: Ready assignment
    Client->>App: Recovery confirmed
    App->>Client: Resume traffic
    Client->>Broker: Publish/consume probe
    Broker-->>Client: Acknowledgement/message
    App->>Store: Reconcile uncertain operations
```

The application should have a clear coordination point for readiness state. If multiple callbacks concurrently initialize consumers or register subscriptions, reconnects can create duplicate consumers or register listeners multiple times.

## 6. Backoff, Jitter, and Avoiding Reconnect Storms

When a broker stops and comes back online, hundreds or thousands of clients may reconnect simultaneously. If all retry immediately, a newly started broker can become overloaded before stabilizing.

Common policies:

- Exponential backoff: increase wait intervals with failure count.
- Maximum delay: cap the maximum wait time.
- Jitter: spread reconnect times across clients.
- Retry budget: limit the count or rate of reconnects within a window.
- Connection ramp-up: limit the traffic recovery rate once the broker is ready.

A bounded backoff formula:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

Jitter should be chosen deliberately. If all clients use the same seed or fixed period, retries can still synchronize. In multi-client tests, observe the distribution of reconnect times and peak connection rate rather than looking only at averages.

Backoff should not be applied identically to all errors. Transient DNS failures or broker unavailable errors can be retried; invalid certificates, permission denied, or misconfigurations require alerting and intervention. Infinite retries on non-self-healing errors only generate logs and load.

## 7. Producer: In-Flight Messages and Uncertain Outcomes

Producers can fail at several points:

- Before the request leaves the process.
- After sending, before the broker receives it.
- Broker receives it but has not persisted it durably.
- Broker writes the message but the acknowledgement is lost.
- Broker has confirmed, but the client fails to process the response.

In the latter cases, the producer may not know whether the message was stored. Retrying can create duplicates unless the broker deduplicates by producer identity/sequence or the application uses an idempotency key.

Producer tests should check:

- Whether unsent messages are held in a buffer or return an error per policy.
- Whether the buffer has byte/message limits and defined behavior when full.
- Whether messages with deadlines/TTLs are not sent after expiration if required by contract.
- That an ack timeout is not misinterpreted as certainty that the broker did not store the message.
- That retries preserve the message ID or idempotency key.
- That messages are acknowledged only after the defined durability guarantee.
- That upon broker recovery, messages are sent in order if ordering is required.
- That the producer does not enter an infinite reconnect or publish loop.

Do not buffer unboundedly in memory when the broker is down. Buffers must have limits, backpressure, and explicit overflow policies: reject, spill-to-disk, pause caller, or persist in a durable outbox.

## 8. Consumer: Sessions, In-Flight Messages, and Redelivery

Consumers often hold received but unacked/uncommitted messages when a connection drops. The broker may redeliver these messages to the same consumer after reconnect or to another consumer. This is normal under at-least-once delivery.

Tests should verify:

- Unacknowledged messages are not lost.
- Messages processed before the ack reached the broker may be redelivered.
- Consumers handle duplicates safely via idempotency/deduplication.
- Offsets or acks do not advance past unprocessed messages when semantics require ordering.
- Consumers do not process messages before subscriptions/partition assignments are ready.
- Prefetch/in-flight limits are reapplied after reconnect.
- New consumers do not concurrently process the same message in a way that violates invariants.

For consumer groups, disconnection can lead to session timeout and rebalance. When a partition is assigned to another consumer, the old consumer must stop processing the partition it lost ownership of. If the old consumer still commits offsets after ownership changes, data can be skipped or offset state can become inconsistent.

## 9. Acknowledgement, Offsets, and Delivery Semantics

Different brokers use different acknowledgement models:

- Queue brokers typically use ack/nack/requeue or visibility timeouts.
- Log brokers like Kafka typically use per-partition offset commits.
- Some systems provide transactions to coordinate publish, consume, and offsets.

Do not mechanically apply one broker's rules to another. The test suite must document the actual semantics of the system.

Commonly referenced delivery levels:

- **At-most-once:** messages may be lost, but redelivery is avoided by policy.
- **At-least-once:** unacknowledged messages may be redelivered; consumers must handle duplicates.
- **Exactly-once semantics:** meaningful only within the supported mechanism and transaction scope; does not automatically guarantee external database or API side effects occur exactly once.

To verify data correctness, count both message IDs and business effects. Message delivery count may exceed one under at-least-once, yet the final business outcome must remain valid per the idempotency contract.

## 10. Durability, RPO, and Confirmed Data

The RPO of a queue/event flow should be based on what was confirmed and the durability level the system commits to. A producer receiving an acknowledgement does not necessarily mean the message was durably replicated across all failure domains; that depends on broker configuration, replication factor, quorum, and ack policy.

When designing tests, specify:

- When the producer considers a message acknowledged.
- Whether ack means written to memory, local disk, or quorum/replicas per configuration.
- Replication factor, minimum in-sync replicas, or quorum policy.
- Queue/topic durability mode.
- Retention, TTL, and cleanup policies.
- Under which failover conditions data can be lost.

RPO should be measured by comparing the set of messages acknowledged before the fault against the set readable/reconcilable after recovery. Assign a unique ID to each message and record producer acknowledgements to form the reference set.

Do not use the count of messages in consumer output as the sole proof of RPO. Consumers may not have finished reading the backlog even though data remains in the broker. Conversely, a producer may receive an ack yet the message disappears after failover if durability configuration fails to meet requirements.

## 11. Ordering and Partition Ownership After Reconnect

Ordering can be affected when producers retry, multiple producers send concurrently, consumers rebalance, or partition leaders change.

Questions to test:

- Is ordering guaranteed within a queue, partition, key, or across the whole topic?
- Can retries cause a newer message to overtake an older message?
- Does producer sequence/idempotence preserve ordering across reconnects?
- Do consumers commit offsets after parallel processing past an earlier incomplete message?
- When a partition is handed over, does the old consumer stop committing and processing?
- Does rebalance increase duplicates or extend processing pauses?

If ordering is only required per key, tests should generate multiple keys and verify ordering within each key. Do not conclude the entire topic lost ordering simply because two partitions were processed concurrently in different orders.

## 12. Consumer Lag, Queue Depth, and Backpressure

During a broker outage, producers may be blocked or messages may accumulate upstream. Once the broker recovers, the backlog must be processed without overloading downstream dependencies.

Monitor:

- Queue depth or log end offset.
- Consumer lag by partition/group.
- Oldest message age.
- Producer buffer size and messages awaiting ack.
- Publish/consume rate.
- Redelivery, retry, and dead-letter rates.
- Consumer processing latency and downstream dependency latency.

Do not inspect only final queue depth. Measure drain rate and time for the backlog to return to normal bounds. If consumers recover but the downstream database cannot sustain the drain rate, the system can turn a broker outage into a database outage.

Backpressure should throttle message intake or new publishes when capacity is insufficient. After reconnect, ramp-up may need to increase concurrency gradually rather than releasing the entire backlog at once.

## 13. Connection, Channel, and Resource Lifecycle

Many broker clients distinguish between physical connections and logical channels/sessions. One connection may multiplex multiple channels. When a connection dies, old channels typically become invalid and must be recreated.

Tests should verify:

- Old connections are marked invalid and released.
- Old channels/sessions are not reused.
- Reconnects do not cause unbounded growth in connections/channels.
- Listeners/callbacks are not registered repeatedly across reconnects.
- Heartbeat, prefetch, QoS, and flow control are restored.
- Connection pools do not hand broken connections to callers.
- Close/reconnect races do not result in two active clients running simultaneously.

A soak test can repeat multiple broker stop/start cycles to detect leaks. Track connection count, channel count, threads, file descriptors, timers, and listener counts across cycles. Counts should return to expected bounds after stabilization.

## 14. Application Readiness and Health Checks

An application may continue returning success from health endpoints while the broker connection is lost. That can be appropriate if the service still serves broker-independent features, but wrong if business endpoints require immediate publish/consume.

Distinguish:

- **Liveness:** the process is alive and does not need a restart merely because the broker is temporarily down.
- **Readiness:** the instance has sufficient dependencies to accept the defined traffic class.
- **Dependency health:** status of broker connection, publish/consume capability, and metadata.
- **Business readiness:** critical business operations can complete according to contract.

It is not always necessary to mark the entire application unready when the broker is down if the service can serve read-only traffic or write to an outbox. However, degraded capabilities must be surfaced and requests that create data without a safe persistence path must be prevented.

After reconnect, enable readiness for broker-dependent capabilities only once subscriptions, metadata, and a publish/consume probe are working. Avoid health checks that actively publish real business messages or trigger side effects; use dedicated, reconcilable probes.

## 15. Notable Differences Between Queue Brokers and Log Brokers

General reconnection principles are similar, but recovery details depend on the broker:

| Topic | Queue Broker (e.g., RabbitMQ) | Log Broker (e.g., Kafka) |
| --- | --- | --- |
| Consumer state | Queue subscription, channel, ack, and prefetch | Consumer group, partition assignment, and offset |
| Reconnect | Recreate connection/channel and consumer subscription | Refresh metadata, coordinator, and partition leaders |
| Redelivery | Unacked messages may be requeued/redelivered | Consumers can re-read from committed offsets |
| Ordering | Depends on queue, consumer concurrency, and priority | Ordering within a partition |
| Producer durability | Publisher confirms and queue/message durability | Producer acks, replication, and in-sync replica policy |
| Recovery coordination | Queue/consumer declarations and broker topology | Group rebalance, metadata refresh, and leader election |

Mechanism names and configuration details vary by version. Tests must reference the documentation and configuration of the deployed broker; this table only identifies questions to ask, not a standard configuration for all systems.

## 16. Designing Fault Injection for Broker Outages

Inject faults in a controlled manner within an authorized environment. Isolate one fault type at a time to identify root causes:

1. Stop a broker process.
2. Restart the broker and measure time until listener readiness.
3. Block traffic between client and broker while keeping the broker running.
4. Inject bounded packet loss/latency.
5. Make DNS/service discovery return stale endpoints or temporarily fail resolution.
6. Kill a cluster node or trigger leader/partition reassignment.
7. Induce connection saturation or broker throttling within safe bounds.
8. Rotate/invalidate credentials/certificates in a separate test to verify configuration errors are classified properly.

For each fault, record the target, intensity, start/end timestamps, how fault effectiveness is verified, and how it is removed. Do not stop multiple nodes or block all network paths simultaneously if the objective is merely to test a single client's reconnect.

Stop conditions should include: queue/disk exceeding thresholds, consumer lag exceeding limits, impact on shared services, data corruption, or fault failing to clear on schedule. Operators must have a way to abort the fault and restore the broker.

## 17. End-to-End Testing Procedure from Outage to Recovery

### Preparation

1. Identify broker, version, topology, and durability configuration.
2. Record producer/consumer client versions, connection settings, and retry policies.
3. Generate messages with unique IDs and store initial counts.
4. Enable metrics/logs/traces for connections, publishes, acks, consumer lag, and recovery.
5. Define RTO, RPO, delivery semantics, ordering, and integrity criteria.
6. Verify fault abort paths and safety limits.

### Execution

1. Run producers and consumers under steady load.
2. Verify baseline: publish rate, ack rate, consume rate, queue depth, and lag.
3. Record the set of producer-acknowledged messages.
4. Trigger a fault profile and verify the broker/network is actually impacted.
5. Observe client disconnect detection, pausing of publish/consume, and backoff application.
6. Restore the broker or network.
7. Measure durations from fault to broker healthy, client READY, and first message processed.
8. Verify metadata, channels/sessions, subscriptions, and partition assignments are restored.
9. Observe backlog drain, redeliveries, duplicates, and downstream load.
10. Reconcile acknowledged messages, processed messages, and business effects.
11. Save logs, traces, metrics, fault timeline, and configuration.
12. Run teardown/reset and confirm no residual faults or leaked resources remain.

Repeat enough cycles to test stable reconnection. A single successful reconnect will not uncover listener leaks, connection leaks, or bugs that only appear after a second restart.

## 18. Scenario Matrix and Expected Outcomes

| Scenario | Injection Method | Expected Outcome |
| --- | --- | --- |
| Broker process stops | Stop one node in test environment | Client detects disconnect; does not use broken connection |
| Broker restart | Restart node and wait for listener | Client reconnects and restores session/topology |
| Network partition | Block client-broker path | In-flight outcomes classified; no false assumptions on sent/unsent |
| Temporary DNS failure | Make resolver fail endpoint lookup briefly | Bounded backoff; re-resolves new endpoint |
| Stale endpoint | Discovery returns replaced node address | Client refreshes metadata or endpoint |
| Invalid authentication | Use invalid test credentials | No infinite retries; clear blocked/config error state |
| Leader change | Trigger failover/reassignment | Client refreshes metadata and resumes on correct partition |
| Lost producer ack | Drop response after broker stores message | Idempotency/dedup prevents duplicate business effects |
| Consumer disconnect before ack | Drop connection while message is in-flight | Message is redelivered and processed safely |
| Rebalance | Restart consumer or change membership | Old consumer stops lost partitions; offsets remain accurate |
| Broker overload | Increase load within test limits | Throttling/backpressure activates; no retry storm |
| Slow broker recovery | Extend unavailable duration | Retry budget and deadlines are respected |
| Multi-client reconnect | Disconnect then restore a group of clients | Jitter spreads out connection ramp-up |
| Repeated outages | Stop/start across multiple cycles | No connection/channel/thread/listener leaks |

Each row should link to a Run ID, fault ID, pass/fail criteria, and a reconcilable message set.

## 19. Measuring RTO and RPO of Queue/Event Flows

**RTO** should be measured until the business flow can resume, not merely until the broker port opens. Milestones may include:

- Broker listener healthy.
- Cluster metadata/quorum stable.
- Producer publishes a verification message and receives an ack per durability contract.
- Consumer receives and processes a verification message.
- Backlog drains to target threshold.

Choose the RTO milestone based on business requirements and state it explicitly. If the requirement is “consumers resume processing”, the broker healthy milestone is insufficient.

**RPO** is verified using the pre-fault acknowledged message set and the post-recovery surviving message set:

- Record message ID, producer timestamp, and acknowledgement state.
- Distinguish sent-but-unacked messages from acked messages.
- Read back from the broker or source of truth after failover.
- Reconcile lost, duplicate, and out-of-order messages per semantics.
- Verify committed business effects and corresponding message offsets/acks.

Do not count every message buffered in the producer as broker-guaranteed data. Nor should every duplicate be treated as data loss; at-least-once may legitimately redeliver. Reports should separate lost, duplicated, redelivered, and not-yet-consumed.

## 20. Observability and Evidence

Metrics should identify which phase the client is in:

- Connection state and disconnect/reconnect counts.
- Connect/auth/metadata restore duration.
- Reconnect attempts, backoff duration, and retry budget exhaustion.
- Active connection/channel/session count.
- Producer send rate, ack rate, pending buffer, and delivery timeouts.
- Consumer processing rate, in-flight count, and ack/commit rate.
- Queue depth, oldest message age, consumer lag, and redeliveries.
- Rebalance count/duration, partition assignment, and leader changes.
- Duplicate business keys, pending reconciliations, and data loss count.
- Broker disk, memory, file descriptors, replication lag, and quorum health.

Logs/traces should include broker cluster, node, client ID, connection generation, operation ID, message ID, partition/queue, offset/delivery tag, and fault ID where applicable. Do not log sensitive message payloads or credentials.

The timeline must correlate the fault controller, broker events, client callbacks, producer acknowledgements, consumer processing, and source-of-truth reconciliation. Use timezone-aware timestamps with synchronized clocks; intra-process durations should use a monotonic clock.

## 21. Pass/Fail Criteria

A scenario can PASS when:

- The client detects the outage within defined bounds.
- No further sends occur over lost connections or invalid old sessions.
- Reconnects use backoff/jitter and stay within the retry budget.
- Authentication, metadata, topology, and subscriptions are restored before reporting READY.
- Producers/consumers resume within the defined RTO.
- Acknowledged messages are preserved per the durability contract.
- Unacknowledged messages are redelivered or handled per defined semantics.
- Duplicates do not produce out-of-contract business effects.
- Ordering, offsets/acks, and partition ownership are maintained properly.
- Backlog drains without overloading downstream dependencies.
- No connection/channel/thread/listener leaks appear after multiple cycles.

FAIL if acknowledged messages are lost beyond RPO, consumers commit past unprocessed messages, duplicates cause duplicate business effects, a reconnect storm overloads the broker, or the client reports READY before it can publish/consume. INCONCLUSIVE if telemetry or the reference message set is insufficient for reconciliation.

## 22. Common Mistakes

- **Treating TCP connected as application READY.**
- **Measuring only broker restart time instead of application recovery time.**
- **Retrying immediately from all clients, creating a reconnect storm.**
- **Failing to distinguish transient errors from credential/certificate/config errors.**
- **Reusing old channels/sessions after connection loss.**
- **Registering consumers/listeners multiple times across reconnects.**
- **Failing to track in-flight publishes and lost acks.**
- **Treating timeouts as proof that the broker did not store the message.**
- **Committing offsets or acking before business effects are durable.**
- **Failing to handle redelivery and duplicates.**
- **Failing to verify partition ownership after rebalance.**
- **Buffering infinitely in producer memory.**
- **Draining backlog too fast and overloading downstream dependencies.**
- **Checking only queue depth while ignoring message age and consumer lag.**
- **Not repeating outages to uncover resource leaks.**
- **Evaluating RPO using unacknowledged messages or without distinguishing durability levels.**

## 23. Broker Outage and Reconnect Acceptance Checklist

- [ ] Outage types and failure domains are clearly defined.
- [ ] Timeouts, heartbeat/session detection, and false-positive behavior are tested.
- [ ] Client state distinguishes disconnected, connecting, restoring, ready, and blocked.
- [ ] READY is reported only after metadata/topology/subscriptions recover.
- [ ] Reconnects use backoff, jitter, retry budget, and error classification.
- [ ] Producer buffers have bounds, backpressure, and overflow policies.
- [ ] In-flight publishes and uncertain acknowledgements are reconciled.
- [ ] Consumers handle ack/offset, redelivery, rebalance, and duplicates per semantics.
- [ ] Idempotency protects business effects across reconnects.
- [ ] Durability and the acknowledged message set are verified.
- [ ] Ordering and partition/queue ownership are checked.
- [ ] Queue depth, consumer lag, and backlog drain remain within limits.
- [ ] Readiness reflects business capability after reconnect.
- [ ] RTO is measured to actual publish/consume; RPO is reconciled by message ID.
- [ ] Metrics, logs, traces, and fault timeline are sufficient for traceability.
- [ ] Multiple outage cycles cause no resource leaks or reconnect storms.
- [ ] Safe stop conditions, fault removal, and environment recovery are in place.

Broker outage testing is complete only when both connectivity and message flow recovery are proven. Measure separately when the broker becomes healthy, when the client reaches READY, and when the first message is processed; preserve the acknowledged message list; verify ack/offset, redelivery, duplicates, and ordering; and control reconnect rate and backlog drain. This evidence demonstrates that the system can safely continue exchanging events after a broker or network failure, rather than merely reopening a socket.
