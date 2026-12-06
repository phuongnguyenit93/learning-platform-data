# Simulating Broker Failures, Network Interruptions, and Consumer Rebalances

## Testing Kafka Fault Tolerance with Controlled Fault Injection

Kafka is designed to keep serving when some components fail, yet actual recovery depends on replication factor (RF), In-Sync Replicas (ISR), `min.insync.replicas`, producer acknowledgements, timeouts, consumer group protocols, and how the application commits offsets.

A fault-tolerance test must inject reproducible faults, observe broker/client reactions, and verify data and application state after the system stabilizes. Merely seeing a container restart or a consumer reconnect is not enough to prove the system is safe.

This lesson focuses on three categories of scenarios:

- **Broker failure:** graceful broker stop, abrupt crash, or loss of leader/follower role.
- **Network interruption:** client losing connectivity to a broker, broker losing connectivity to another broker, or degraded latency/bandwidth.
- **Consumer rebalance:** members leaving a group, new members joining, consumers failing to poll on time, or losing connection to the group coordinator.

All fault-injection experiments must run in an isolated test/staging environment with test data and a recovery plan. Never run commands to stop brokers, drop network links, or kill containers in production as an ad-hoc experiment.

## 1. Testing Objectives and Principles

### 1.1 What Needs to Be Proven

A good fault test suite should answer:

1. Does Kafka continue accepting writes when remaining replicas still satisfy the durability policy?
2. When a leader broker is lost, does the partition elect a valid leader from the ISR?
3. When a follower is lost, do producers/consumers keep operating and does the follower catch up upon return?
4. When a client loses network connectivity, do producer retries and consumer reconnects stay within the timeout budget?
5. During a group rebalance, are partitions revoked/reassigned properly without offsets advancing past processed work?
6. If a record was processed yet its offset was not committed, does the application tolerate the duplicate?
7. After the fault is cleared, do ISR, consumer lag, connectors/tasks, and downstream systems return to baseline?

### 1.2 Distinguishing Infrastructure Faults from Application Progress Faults

Kafka consumers have two liveness mechanisms to understand:

- **Session/heartbeat:** the broker detects a member has stopped sending heartbeats within the session timeout.
- **Poll progress:** the consumer must keep calling `poll()` within `max.poll.interval.ms`; if the application fails to poll on time, the consumer can be evicted from the group even while heartbeats remain active.

A consumer hanging while processing a batch is not the same as a consumer losing network connectivity. Both scenarios can trigger a rebalance yet require different fault injection and diagnostics.

### 1.3 Classifying Fault Severity

| Fault Type | Example | What Is Tested |
|---|---|---|
| Graceful shutdown | Stopping a broker with SIGTERM/Docker stop | Shutdown, leader election, replica catch-up |
| Abrupt crash | SIGKILL/Docker kill | Process crash recovery, log recovery |
| Client-to-broker outage | Blocking TCP path from producer/consumer to broker | Retries, reconnect, request timeout |
| Broker-to-broker partition | Blocking inter-broker traffic | ISR shrink, replication lag, leader availability |
| Latency/bandwidth fault | Injecting latency, throttling throughput | Timeouts, backpressure, lag |
| Consumer member loss | Stopping a consumer | Session expiry, partition reassignment |
| Poll starvation | Intentionally blocking processing beyond max poll interval | Livelock detection and rebalance |
| Coordinator interruption | Losing connectivity to the broker acting as group coordinator | Group recovery and commit retries |

## 2. Choosing the Right Test Environment

### 2.1 Embedded Kafka

Embedded Kafka or simulated brokers are appropriate for verifying:

- Serialization/deserialization.
- Listener methods and Spring container wiring.
- Application-layer retries and error handlers.
- Commit modes, headers, converters, and business logic.

It is not reliable enough to prove production-like leader election, replica recovery, KRaft quorum, or inter-broker network partitions. Those tests require multiple real brokers and an appropriate topology.

### 2.2 Single-Broker Testcontainers

The Testcontainers Kafka module is convenient for spinning up a temporary broker for integration tests. A single broker suffices to verify client reconnects, producer timeouts, consumer restarts, and certain application behaviors.

One broker cannot prove replication factor 3, ISR shrink/expand, or leader failover across brokers. Never write a "broker failover" test by stopping the sole broker and concluding the cluster survives replica loss.

### 2.3 Multi-Broker KRaft Cluster

To test broker failures and replication, you need multiple brokers hosting replicas of the same partition. A practical test environment can use three combined broker/controller nodes or separate controllers and brokers depending on the goal.

Example three-node combined topology:

```mermaid
flowchart TB
    C1[Node 1<br/>Broker + Controller voter]
    C2[Node 2<br/>Broker + Controller voter]
    C3[Node 3<br/>Broker + Controller voter]
    P[orders-0<br/>RF=3, min ISR=2]
    P --> C1
    P --> C2
    P --> C3
    C1 <--> C2
    C2 <--> C3
    C1 <--> C3
```

With three controller voters, the majority is two. Losing one node retains quorum; losing two nodes breaks majority and halts normal metadata coordination. When nodes act as combined broker/controllers, stopping a node impacts both the data plane and metadata quorum; document this scope in the test report.

If you want to separate broker failures from controller failures, run three dedicated controller voters and at least three brokers. That topology uses more resources yet clarifies root-cause analysis.

### 2.4 Toxiproxy for Network Fault Simulation

Toxiproxy is a TCP proxy that can sit between test clients and brokers or between containers. Testcontainers provides a Toxiproxy module to create proxies and apply toxics such as latency, bandwidth limits, or timeouts.

With Kafka, watch out for metadata and advertised listeners: clients bootstrap to one address, then receive broker endpoints and connect directly to advertised addresses. If you only proxy the bootstrap endpoint without proxying advertised broker endpoints, tests may bypass Toxiproxy entirely.

For broker-to-broker faults, route inter-broker listeners through proxies or inject faults at the container/network namespace level. Blocking only client listeners does not simulate replication disconnects between brokers.

### 2.5 Tool Selection Matrix

| Tool | Suitable For | Limitations to Remember |
|---|---|---|
| Embedded Kafka | Fast Spring/client logic tests | Does not replace a multi-broker cluster |
| Testcontainers Kafka | Integration tests with real broker | A single container does not create a multi-broker RF cluster by default |
| Docker Compose | Reproducible multi-node KRaft clusters | Must manage listeners, storage, and startup ordering manually |
| Toxiproxy | TCP latency, timeout, bandwidth, connection faults | Must proxy all endpoints under test |
| Linux `tc netem` | Delay, packet loss, reordering at network interface | Requires appropriate permissions and network namespace scope |
| Docker stop/kill | Graceful stops and container crashes | Stopping the wrong node or volume can break the test environment |
| Kubernetes/Chaos tooling | Faults in production-like topologies | Requires strict namespace, RBAC, and blast-radius controls |

## 3. Preparing the Cluster and Test Data

### 3.1 Topic and Producer Configuration

To verify durability when one broker is lost, create a topic with RF=3, then set `min.insync.replicas=2` and clean leader election. RF is a topic creation parameter; `min.insync.replicas` and unclean election are topic configs that can also be managed separately:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic orders --partitions 6 --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config unclean.leader.election.enable=false
```

Test producers should use:

```properties
acks=all
enable.idempotence=true
retries=2147483647
delivery.timeout.ms=120000
request.timeout.ms=30000
```

The timeout values above are illustrative for one test profile. Choose timeouts matching fault duration, SLAs, and client version. `delivery.timeout.ms` bounds total request wait, retries, and delivery; do not set it shorter than the fault window if the goal is testing producer recovery after a short outage.

`acks=all` waits for the current ISR, and `min.insync.replicas=2` requires at least two ISRs when handling produces. When ISR drops to one replica, the producer receives an insufficient-replicas error rather than writing below the durability threshold.

### 3.2 Creating Reconcilable Records

Do not use total record count as sole proof. Generate records with unique IDs and per-key sequences:

```json
{
  "eventId": "fault-test-000001",
  "key": "customer-42",
  "sequence": 1,
  "createdAt": "2026-11-20T12:00:00Z",
  "payload": {
    "status": "ACTIVE"
  }
}
```

The producer test records a manifest containing:

- Set of sent event IDs.
- Event IDs successfully ACKed by the broker.
- Expected keys and sequences.
- Payload hashes.
- Topic/partition/offset returned from callbacks.
- Start/end timestamps of each fault.

The consumer test records:

- Received event IDs.
- Delivery count per event ID.
- Partition/offset and timestamps.
- Time of side-effect processing.
- Committed offsets.
- Partition assignments and rebalance callbacks.

### 3.3 Capturing Initial Baseline State

Before each test case:

1. Verify all brokers and controllers are healthy.
2. Verify the topic has the expected RF, leaders, and ISR.
3. Verify no under-replicated or offline partitions exist beyond baseline.
4. Record consumer group members and assignments.
5. Record committed offsets, log end offsets, and consumer lag.
6. Record producer/consumer error rates, request latency, and throughput.
7. Save cluster ID, image versions, configuration, and test run ID.

Never run multiple fault cases concurrently against the same shared cluster; results become impossible to attribute and tests can interfere with each other.

## 4. Simulating Graceful Broker Shutdown

### 4.1 Objective

Verify cluster behavior when a broker leaves cleanly:

- Controller detects the broker leaving the cluster.
- Partition leaders on that broker move to valid replicas in the ISR.
- Producers retry and continue writing if `min.insync.replicas` is still met.
- Consumers continue fetching after refreshing metadata/leaders.
- Replicas on the stopped broker rejoin and catch up.

### 4.2 Execution Steps

In a test cluster with at least three brokers:

1. Pick a broker currently acting as leader for at least one RF=3 partition.
2. Record the partition's leader, replicas, ISR, and offsets.
3. Start continuous producing and concurrent consuming.
4. Stop the broker gracefully, e.g., `docker compose stop --timeout 60 broker-1`.
5. Wait for the controller to detect the departure and elect new leaders.
6. Monitor producer retries/errors and consumer fetches/rebalances.
7. Restart the broker using `docker compose start broker-1`.
8. Wait for followers to catch up and rejoin the ISR.
9. Reconcile event IDs, duplicates, offsets, and business state.

The example command applies only when the actual service name is `broker-1` inside a Docker Compose test project. Never run it against another compose project or a shared cluster.

### 4.3 Expected Results

- Partitions gain new leaders from the ISR.
- If ISR has two replicas remaining and `min.insync.replicas=2`, `acks=all` producers continue writing after leader election/retries.
- Consumers typically experience fetch retries or metadata refreshes and then continue reading. A leader change by itself does not necessarily trigger a consumer group rebalance; a rebalance happens only if membership, the coordinator, or assignments are affected.
- A returning broker does not automatically become leader for every partition; it must catch up to rejoin the ISR.
- Under-replicated partitions drop back to 0 after catch-up.
- Zero ACKed events are missing within the durability contract.
- Duplicates are evaluated against delivery semantics; consumers must be idempotent if side effects can re-execute.

### 4.4 Pass/Fail Criteria

| Check | PASS | FAIL |
|---|---|---|
| Leader election | New leader belongs to ISR | No leader or unclean election violating policy |
| Producer | Recovers within recovery budget | Loss of ACKed record beyond RPO or errors lasting past SLA |
| Consumer | Continues after leader change | Group hangs or lag grows without recovering |
| Replica recovery | Broker rejoins ISR | Replica fails to catch up or ISR shrinks further |
| Data integrity | No missing or corrupted ACKed events | Missing event ID or corrupted payload |

## 5. Simulating Abrupt Broker Crash

### 5.1 How Does It Differ from Graceful Shutdown?

Graceful shutdown gives a broker time to close sockets, flush state, and leave the cluster cleanly. An abrupt crash simulates a killed process or sudden power loss where the broker never completes its shutdown protocol.

In a Docker test environment, `docker kill broker-1` typically sends SIGKILL to the main process. Use this command only in an isolated environment; do not delete container volumes.

### 5.2 Scenario

1. Continuously write canary events and record producer ACKs.
2. Verify topic RF=3, min ISR=2, unclean leader election disabled.
3. Kill the broker acting as leader.
4. Measure the time until the controller detects broker loss and elects a new leader.
5. Monitor producer retries, delivery timeouts, and consumer leader refreshes.
6. Restart the broker.
7. Wait for log recovery and follower catch-up.
8. Reconcile ACKed event IDs against consumer outputs.

### 5.3 Expectations and Measurements

- Producers may see retriable errors during leader transition.
- In-flight requests may time out; producer idempotence and retry policies determine handling.
- Consumers may observe disconnects, fetch retries, or group rebalances if the coordinator/broker was impacted.
- The restarted broker must recover logs and replica state before catching up to the leader.
- Out-of-sync replicas must not be forced as leaders when clean election is required.

Measure at least:

- Time from kill to new leader election.
- Time until producer sends succeed again.
- Count of retries, timeouts, and non-retriable errors.
- Time until consumer fetches resume.
- Time until ISR recovers.
- Count of reprocessed events and duplicate side effects.

### 5.4 Distinguishing Broker Crash from Controller Quorum Loss

In a three-node combined broker/controller topology, killing one node reduces both broker count and controller voter count while leaving two of three voters. Killing two nodes can break controller majority. That is a separate quorum-loss test and should not be conflated with a single-broker crash scenario.

When controller quorum loses majority, metadata operations and cluster coordination are impacted. Do not diagnose data-plane produce/fetch errors solely from quorum status; inspect broker/partition leaders and client errors separately.

## 6. Simulating Follower Failure and ISR Shrink/Expand

### 6.1 Objective

Verify the leader continues serving when a follower stops fetching:

1. Topic has three replicas and ISR initially contains all three.
2. Block connectivity from a follower to the leader or stop the follower.
3. Wait for the follower to be removed from ISR via replica lag/failure detection.
4. Verify the producer still writes when ISR has two replicas and min ISR is two.
5. Remove the fault, start the follower, and wait for catch-up.
6. Verify ISR returns to three.

### 6.2 Do Not Equate Broker Online with Healthy ISR

A broker may re-register with the cluster while some replicas are still catching up. Recovery requires replicas to rejoin the ISR, not just the process showing as running.

Monitor:

- `UnderReplicatedPartitions`.
- `UnderMinIsrPartitionCount`.
- `IsrShrinksPerSec` and `IsrExpandsPerSec`.
- Replica fetcher lag/throughput.
- Leader/follower LEO and high watermark if exposed by tools.

### 6.3 Testing Two-Replica Loss

With RF=3 and min ISR=2:

- Lose one replica: ISR remains two; `acks=all` producers still succeed.
- Lose a second replica: ISR drops to one; produces are rejected per min ISR.

This is the expected result proving the durability policy works. Never lower min ISR to 1 just to make a test producer keep writing.

## 7. Simulating Client Network Interruptions

### 7.1 Distinguishing Connectivity Faults from Broker Crashes

Brokers may remain healthy while clients cannot reach them. Examples:

- Lost route from application to broker.
- TCP resets or connection timeouts.
- High packet loss or latency.
- Temporary firewall port block.
- Unresolvable DNS or advertised listener.

In these scenarios, the controller and replication can remain normal; only the client path is disrupted.

### 7.2 Using Toxiproxy

Place a proxy between test clients and Kafka brokers, then mutate toxics while producers/consumers are running. Common faults:

- Latency: inject two-way delay.
- Bandwidth: throttle byte rate.
- Timeout: drop/hang connections per toxic config.
- Reset peer or connection interruption: simulate TCP connection resets.

With Kafka, configure listeners so every broker endpoint returned in metadata routes through the proxy. If clients connect directly to a broker's advertised listener, faults on the bootstrap proxy will not affect subsequent requests.

### 7.3 Testing Producers Under Network Loss

1. Begin sending incrementing event IDs.
2. Inject latency or timeouts via the proxy.
3. Record retries, request timeouts, and delivery timeouts.
4. Restore connectivity.
5. Wait for producer callbacks to settle or return terminal errors.
6. Reconcile ACKed event IDs against consumer-read event IDs.

Expectations:

- Producers retry retriable errors within `delivery.timeout.ms`.
- If the outage exceeds `delivery.timeout.ms`, send futures/callbacks fail; the application must have a policy for unconfirmed records.
- Never assume a request timeout guarantees the broker did not write the record. The request may have been appended while the ACK was lost on the network; retries/idempotence and business idempotency handle this.
- After recovery, the producer must not remain stuck with a full buffer or unbounded internal backlog.

### 7.4 Testing Consumers Under Network Loss

1. Consumer is actively polling and processing records.
2. Block the client-to-broker path or coordinator path.
3. Observe heartbeats, fetch/commit errors, and group state.
4. Restore networking before and after session timeout in two separate test runs.
5. Verify the consumer rejoins or partitions move to another member.
6. Reconcile committed offsets against completed side effects.

Consumers may rebalance if they miss heartbeats or polls. If side effects succeeded yet offsets remained uncommitted, records can be redelivered. That is why consumers need idempotency keys or suitable transactions.

## 8. Simulating Network Partitions Between Brokers

### 8.1 Objective

Verify replication and controller behavior when brokers cannot communicate with each other while some clients can still reach one side.

This fault is more dangerous than a client disconnect because it can create two sets of nodes with divergent views of the cluster. In KRaft, a controller quorum majority remains required for the metadata log to progress.

### 8.2 Test Design

In a three-node environment:

1. Pick one node or inter-broker link.
2. Block inter-broker traffic in one or both directions using Toxiproxy or network namespaces.
3. Avoid blocking the entire controller quorum if testing only follower replication.
4. Observe ISR shrinks, controller leader, and broker registrations.
5. Remove the fault and verify replication catch-up.

If the topology uses combined broker/controllers, a network partition can affect both replication and controller quorum simultaneously. Document exactly which nodes can still reach which; never write vaguely "Kafka lost network".

### 8.3 Expectations

- Replicas falling behind may be dropped from ISR.
- Leaders accept writes only while ISR meets min ISR.
- Controller majority maintains the metadata quorum in scenarios with enough voters.
- Two valid leaders never accept writes simultaneously for the same partition in a single cluster.
- When networking recovers, followers catch up and ISR expands back.
- If quorum loses majority, metadata progress halts; do not recreate the cluster or format storage to "fix" the test.

## 9. Testing Consumer Rebalances

### 9.1 Causes of Rebalances

Rebalances occur when group membership or subscriptions change, or when a member is deemed invalid:

- A new consumer joins the group.
- A consumer shuts down or crashes.
- A consumer misses heartbeats past session timeout.
- The application fails to call `poll` within `max.poll.interval.ms`.
- Subscription/topic metadata changes.
- Partition count changes.
- Group coordinator or broker disruption occurs.

A rebalance is not necessarily a bug. It is the partition redistribution mechanism; the concerns are processing pauses, duplicates, incorrect commits, and rebalance storms.

### 9.2 Eager and Cooperative Rebalance

In the Classic group protocol, eager assignment revokes all partitions before reassigning. Cooperative assignment migrates partitions incrementally to shrink pause scope, depending on the assignor. In the newer Consumer group protocol, partition assignment is coordinated by the broker via server-side assignors; do not mechanically apply Classic client-side assignor settings.

Tests must record:

- Active group protocol.
- For Classic protocol: `partition.assignment.strategy` and selected assignor.
- For Consumer protocol: `group.remote.assignor` and broker `group.consumer.assignors`.
- Whether static membership (`group.instance.id`) is enabled.
- Whether a cooperative assignor such as `CooperativeStickyAssignor` is used.
- Member and partition counts before/after the fault.

Never compare rebalance durations across two tests with different assignors or protocols without noting the difference.

### 9.3 Adding a Member to a Group

Scenario:

1. Run one consumer with a fixed group ID on a six-partition topic.
2. Confirm the member owns all six partitions.
3. Start a second consumer with the same group ID and subscription.
4. Wait for the rebalance to finish.
5. Verify both members receive partitions per the assignor.
6. Stop the second member and verify partitions return to the remaining member.

Expectations:

- No partition is owned by two members in the same group at the same steady-state moment.
- Total assigned partitions equal the active subscribed partitions.
- Consumers continue advancing offsets after the rebalance.
- Duplicates may occur if records were processed yet commits had not finished.

### 9.4 Killing a Consumer Member

Scenario:

1. Run two consumers in the same group.
2. Record assignments and heartbeats.
3. Kill one consumer process without calling `close`.
4. Wait for session timeout or the corresponding failure-detection mechanism.
5. Verify the surviving member receives the revoked partitions.
6. Restart the killed member.
7. Verify the group rebalances and both members stabilize.

Measure the time from process death until partitions are reassigned to the surviving member. This duration depends on session timeout, group protocol, coordinator, and rebalance timing.

### 9.5 Intentionally Exceeding max.poll.interval.ms

To simulate a non-progressing consumer:

1. Set `max.poll.records` low to control batch size.
2. Set `max.poll.interval.ms` short in a test profile.
3. Intentionally block batch processing longer than the poll interval.
4. Observe the consumer leaving or being evicted from the group.
5. Verify offset commit fails because the member no longer owns the partition.
6. Verify another member re-reads the uncommitted records.

Example test configuration:

```properties
max.poll.records=5
max.poll.interval.ms=10000
enable.auto.commit=false
```

This configuration is for liveness testing, not a recommended production setting. Never put hardcoded sleeps inside production business handlers just to trigger rebalances.

### 9.6 Classic vs. Consumer Group Protocols

With `group.protocol=classic`, clients use `heartbeat.interval.ms` and `session.timeout.ms` within broker bounds; heartbeat interval must typically be smaller than session timeout. `partition.assignment.strategy` selects the client-side assignor for this protocol.

With `group.protocol=consumer`, heartbeat intervals and session timeouts are broker-managed using settings such as `group.consumer.heartbeat.interval.ms` and `group.consumer.session.timeout.ms`; clients do not configure the Classic equivalents. `group.remote.assignor` selects the server-side assignor, while the broker declares supported assignors via `group.consumer.assignors`. `max.poll.interval.ms` remains the limit on poll progress.

If a consumer uses static membership via `group.instance.id` and exceeds `max.poll.interval.ms`, partitions may not be reassigned immediately: the consumer stops heartbeating and reassignment waits until the session timeout expires. Include static/dynamic membership in the test matrix.

Therefore, tests must specify the group protocol and inspect configs for the exact Kafka/client version. Do not change `heartbeat.interval.ms` in a Consumer-protocol test and claim heartbeat behavior changed.

## 10. Checking Rebalance Callbacks and Offset Commits

### 10.1 ConsumerRebalanceListener

The Consumer API exposes callbacks:

- `onPartitionsRevoked`: partitions are about to be revoked; the application can finish and safely commit offsets while still holding ownership.
- `onPartitionsAssigned`: new partitions were assigned; the application can restore state or seek per policy.
- `onPartitionsLost`: partition ownership is already lost; never assume it is still safe to commit.

In Spring Kafka, `ContainerProperties` allows configuring a rebalance listener; `ConsumerAwareRebalanceListener` provides pre/post-commit revoke callbacks and lost callbacks to integrate application offset/state logic.

### 10.2 Listener Example in the Kafka Consumer API

```java
ConsumerRebalanceListener rebalanceListener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        log.info("Partitions revoked: {}", partitions);
        // Commit only offsets for records whose processing has completed.
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        log.info("Partitions assigned: {}", partitions);
        // Restore partition-local state if the application requires it.
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        log.warn("Partitions lost: {}", partitions);
        // Ownership is already lost; do not blindly commit stale positions.
    }
};
```

This snippet illustrates the callbacks; listener registration depends on the `subscribe` overload and client version. Never perform long database or network I/O inside callbacks because doing so prolongs the rebalance.

### 10.3 Ensuring Commits Never Exceed Processing

Suppose a partition has records at offsets 100, 101, 102:

- 100 succeeded.
- 101 is in progress.
- 102 has not started.

If the consumer commits offset 103, after a rebalance the new consumer starts at 103 and skips 101 and 102. Safe commits must represent the next offset after a contiguous sequence of completed records—offset 101 in this example.

If 100 and 102 finished while 101 has not, do not commit past the gap. For parallel processing, maintain a per-partition completion tracker.

### 10.4 Duplicates Are Expected to Be Tested, Not Always Failures

Under at-least-once:

- Side effects may succeed.
- Consumer has not committed offsets yet.
- A rebalance or crash occurs.
- Records are redelivered.

Tests should verify that final business side effects are not duplicated thanks to idempotency keys, unique constraints, inbox tables, or transaction boundaries. Never set a pass criterion of "zero duplicates received" for an at-least-once application.

## 11. Spring Kafka Example Observing Rebalances

Spring Kafka listener containers support rebalance listeners. The example below logs revoked/assigned/lost partitions; in production, commit and state-restoration logic must match your ack mode and transactions.

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, OrderEvent> kafkaListenerContainerFactory(
        ConsumerFactory<String, OrderEvent> consumerFactory) {

    var factory =
            new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
    factory.setConsumerFactory(consumerFactory);
    factory.setConcurrency(3);

    factory.getContainerProperties().setConsumerRebalanceListener(
            new ConsumerRebalanceListener() {
                @Override
                public void onPartitionsRevoked(
                        Collection<TopicPartition> partitions) {
                    log.info("Revoked partitions: {}", partitions);
                }

                @Override
                public void onPartitionsAssigned(
                        Collection<TopicPartition> partitions) {
                    log.info("Assigned partitions: {}", partitions);
                }

                @Override
                public void onPartitionsLost(
                        Collection<TopicPartition> partitions) {
                    log.warn("Lost partitions: {}", partitions);
                }
            });

    return factory;
}
```

If you need access to the `Consumer` to save positions or acknowledge pending records, Spring Kafka provides `ConsumerAwareRebalanceListener`. Distinguish pre-commit revoke, post-commit revoke, and lost callbacks; do not invoke default revoke logic twice from the lost callback.

## 12. Fault Test Matrix

| ID | Fault Injection | Primary Expectation | Evidence |
|---|---|---|---|
| BKR-01 | Graceful stop of leader broker | New leader from ISR; producer/consumer recover | Leader/ISR, ACK, event IDs |
| BKR-02 | Abrupt kill of leader broker | Retries and clean election per policy | Error timeline, election time |
| BKR-03 | Stop follower | ISR shrinks; leader continues if min ISR met | ISR, under-replicated metrics |
| BKR-04 | Restart follower | Follower catches up and rejoins ISR | LEO/lag, ISR expand |
| BKR-05 | Lose two replicas | Produces rejected when ISR drops below min ISR | `NotEnoughReplicas` errors |
| NET-01 | Client-to-broker timeout | Producer retries; consumer reconnects | Request errors, recovery time |
| NET-02 | Client-to-broker latency | Controlled latency increase; no infinite hang | p99, timeouts, buffer usage |
| NET-03 | Broker-to-broker partition | ISR changes; quorum vs. data plane distinguished | ISR, controller status |
| NET-04 | Bandwidth limit | Throughput drops; lag grows then drains | Byte rate, lag trend |
| CG-01 | Add consumer member | Rebalance and valid assignment | Members/assignments |
| CG-02 | Kill consumer member | Partitions reassigned | Session/rebalance timing |
| CG-03 | Exceed `max.poll.interval` | Member loses ownership; commit fails safely | Poll interval, commit errors |
| CG-04 | Coordinator connection loss | Group recovers after reconnect | Group state, rebalance metrics |

Each test case must document fault duration, fault scope, expected recovery time, data contract, and cleanup procedure.

## 13. Observation and Evidence Collection

### 13.1 Broker/KRaft Metrics

Monitor at least:

- `OfflinePartitionsCount`.
- `UnderReplicatedPartitions`.
- `UnderMinIsrPartitionCount`.
- `IsrShrinksPerSec` and `IsrExpandsPerSec`.
- Produce/fetch request rates, latency, and error rates.
- Replication bytes in/out and replica fetcher lag.
- Request queue time, CPU, disk I/O, and network throughput.
- KRaft controller leader, quorum status, and metadata log progress.

Metric/MBean names vary by Kafka version and exporter. Verify exact metric names in the Kafka version under test.

### 13.2 Consumer Metrics

Monitor:

- `rebalance-rate-per-hour`.
- `rebalance-latency-avg` and `rebalance-latency-max`.
- `last-poll-seconds-ago`.
- `time-between-poll-avg` and `time-between-poll-max`.
- `assigned-partitions`.
- `records-consumed-rate` and `bytes-consumed-rate`.
- `records-lag-max` or per-partition lag from monitoring tools.
- Commit latency and commit failures.

### 13.3 Producer Metrics

Monitor:

- Record send rate and byte rate.
- Request latency p50/p95/p99.
- Retry rate and error rate.
- Request timeouts and delivery timeouts.
- Buffer available bytes and waiting threads.

### 13.4 Correlating on a Single Timeline

Record a single unified timeline with:

1. Fault start timestamp.
2. Container/process/network action.
3. Broker/controller log events.
4. Leader/ISR/group state changes.
5. Producer errors/retries.
6. Consumer rebalance callbacks.
7. Fault removal timestamp.
8. Time throughput/lag returned to baseline.

Without a timeline, it is hard to tell whether the first visible error was the root cause or merely a symptom of a rebalance.

## 14. Automating with Testcontainers and Toxiproxy

### 14.1 Test Dependencies

Example Gradle dependencies for Testcontainers 2.x; pin versions per your project:

```gradle
testImplementation("org.testcontainers:testcontainers-kafka:2.0.5")
testImplementation("org.testcontainers:testcontainers-toxiproxy:2.0.5")
```

Module names and APIs can change across major versions. Check documentation for your exact version before copying into a real build.

### 14.2 Test Lifecycle

An automated integration test typically follows these steps:

1. Create a dedicated Docker network for the test.
2. Start the Kafka container and Toxiproxy on that network.
3. Register listeners so test clients connect through the proxy.
4. Create topics and producer/consumer fixtures.
5. Send canary events and verify baseline.
6. Apply a toxic or stop a broker.
7. Wait for conditions via Awaitility/polling with finite timeouts.
8. Remove the toxic or restart the broker.
9. Verify data and metrics.
10. Close consumers/producers and clean up containers/networks.

Never use long `Thread.sleep()` calls to guess when a rebalance finishes. Wait on observable conditions such as callbacks firing, leader changes, ISR recovery, or consumers receiving all event IDs.

### 14.3 Conceptual Test Logic Example

```java
@Test
void producerRecoversAfterTemporaryNetworkOutage() {
    // Arrange: create topic, producer, consumer and expected event IDs.
    sendBaselineEvents();
    awaitBaselineConsumed();

    // Fault: route the client connection through Toxiproxy,
    // then enable a temporary timeout/latency toxic.
    enableNetworkFault();

    // Act: continue sending uniquely identified events.
    sendEventsDuringFault();

    // Recover: remove the toxic and allow reconnect.
    disableNetworkFault();

    // Assert: wait for final send results and compare event IDs,
    // payload hashes, duplicates and processing outcomes.
    awaitProducerSettled();
    awaitConsumerCaughtUp();
    assertNoMissingAcknowledgedEvents();
    assertBusinessEffectsAreIdempotent();
}
```

This is an illustrative skeleton; fixture methods must be implemented according to your Testcontainers/Toxiproxy version and test harness. Tests must enforce an overall timeout so CI does not hang if the broker fails to recover.

### 14.4 When Not to Use Single-Broker Testcontainers

Do not use a single Kafka container to draw conclusions about:

- Leader election among replicas.
- ISR shrink/expand with RF=3.
- `min.insync.replicas` when losing two replicas.
- Controller quorum majority.
- Broker-to-broker network partitions.

These scenarios require a multi-broker/controller cluster. Use Testcontainers for client behavior; use Docker Compose/Kubernetes test topologies or dedicated chaos environments for cluster-level failures.

## 15. Controlled Test Execution Procedure

### Before the Test

- Choose an isolated test cluster and confirm the right project/network.
- Verify no production data is present.
- Snapshot configurations, cluster ID, broker list, and topic assignments.
- Verify RF, min ISR, and unclean election policies.
- Record producer/consumer baselines and the expected event manifest.
- Define fault duration, timeouts, and recovery deadlines.
- Ensure a clear way to clear faults and restart nodes.

### During the Test

- Activate only one fault class at a time.
- Log exact timestamps and targets.
- Never delete volumes or format storage.
- Monitor brokers, controllers, producers, consumers, and downstream systems.
- Abort the experiment if controller quorum or test data goes outside expected bounds.

### After the Test

- Remove all toxics/firewall rules.
- Restart stopped nodes.
- Wait for ISR, leaders, and consumer groups to stabilize.
- Verify no under-replicated/offline partitions remain beyond baseline.
- Reconcile event IDs, payload hashes, duplicates, and business effects.
- Collect logs/metrics and compute recovery times.
- Clean up test resources only after evidence is saved.

Never use `docker compose down -v` as a default cleanup step if you need to retain volumes for investigation or test-data recovery. That command can destroy persistent volumes.

## 16. Acceptance Criteria for Fault Tests

| Category | Passing Condition |
|---|---|
| Durability | Events ACKed per producer contract are not lost beyond RPO |
| Leader election | New leader comes from ISR when clean election is required |
| ISR recovery | Replicas rejoin ISR after fault removal and catch-up completes |
| Producer | Retries/timeouts stay within budget; terminal errors are handled cleanly by the app |
| Consumer | Rejoins, assignments, and poll progress return to normal |
| Offsets | Never commit past contiguously completed records |
| Duplicates | Duplicates are handled idempotently per delivery semantics |
| Ordering | Per-partition/per-key ordering holds as designed |
| KRaft | Controller quorum retains majority during required fault scenarios |
| Recovery | Lag, throughput, request latency, and error rates return to baseline |
| Evidence | Reproducible timeline, logs, metrics, manifest, and test results exist |

Do not require zero duplicates across every at-least-once system. Criteria must align with application semantics and how side effects are protected.

## 17. Common Testing Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Stopping the sole broker and calling it a replication test | No followers/ISR exist to elect a leader | Use a cluster of at least three brokers with RF=3 |
| Proxying only the bootstrap listener | Clients connect directly to advertised broker endpoints | Proxy all advertised broker endpoints |
| Killing broker and controller together without noting scope | Unclear whether data plane or quorum failed | Separate broker-only and controller-quorum tests |
| Using `acks=1` to test RF=3 durability | ACKs do not wait for the full ISR | Use `acks=all` and policy-defined min ISR |
| Lowering min ISR when a fault happens | Masks the durability policy | Keep config intact and verify expected produce errors |
| Using sleep to wait for rebalance | Tests become flaky under varying CI load | Wait on callbacks/assignments/conditions with timeouts |
| Asserting zero duplicates under at-least-once | Duplicates can occur when commits haven't finished | Assert idempotent business outcomes |
| Committing offsets in the `lost` callback | Consumer already lost partition ownership | Never commit stale positions after `lost` |
| Checking only that container is `RUNNING` | Broker may not yet be in ISR or hold leaders | Inspect topic describe, quorum, and metrics |
| Leaving network toxics active | Pollutes subsequent tests | Clean up toxics in `finally`/fixture teardown |
| Deleting volumes during cleanup | Destroys logs needed for investigation | Delete only after test evidence is saved and verified |
| Running unbounded chaos tests in production | Uncontrolled blast radius | Use staging or approved game days |

## 18. Production and CI Checklist

- [ ] Unit tests cover serialization, business handlers, and idempotency.
- [ ] Integration tests use a real Kafka broker for producer/consumer behavior.
- [ ] Cluster-level tests use multiple brokers and appropriate RF.
- [ ] Graceful broker shutdown and abrupt crash tests exist.
- [ ] Follower loss, ISR shrink, and catch-up tests exist.
- [ ] Client network loss, latency, and bandwidth tests exist.
- [ ] Inter-broker partition tests exist if required by architecture.
- [ ] Consumer join/leave, crash, and poll starvation tests exist.
- [ ] Classic vs. Consumer group protocol is tested matching deployment config.
- [ ] Assertions cover event IDs, payload hashes, ordering, and duplicates.
- [ ] Checks verify offset commits never exceed processing completion.
- [ ] Dashboards cover broker, KRaft, producer, consumer, and rebalance metrics.
- [ ] Each test defines clear timeouts, cleanup, and fault scope.
- [ ] Fault tests run in isolated environments with no production data.
- [ ] Recovery evidence is captured after clearing faults.

## Conclusion

Simulating broker failures, network interruptions, and consumer rebalances must be designed as distinct scenarios. Broker shutdowns/crashes test leader election and ISR; Toxiproxy or network fault injection tests retries, reconnects, and timeouts; consumer membership/poll faults test rebalances, offset commits, and idempotency.

Tests are valuable when faults are reproducible and outcomes are measurable: leader/ISR, controller quorum, producer ACKs/errors, consumer assignments, committed offsets, event IDs, payload hashes, lag, and recovery time. Use a single broker for client integration tests, a multi-broker cluster for replication/quorum tests, and proxy advertised listeners properly to test network paths. After every fault, confirm the system returns to a stable baseline before marking a test PASS.

## References

- Apache Kafka 4.2 Consumer Configs: https://kafka.apache.org/42/configuration/consumer-configs/
- Apache Kafka 4.2 KafkaConsumer Java API: https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html
- Apache Kafka 4.2 Monitoring: https://kafka.apache.org/42/operations/monitoring/
- Apache Kafka 4.2 KRaft Operations: https://kafka.apache.org/42/operations/kraft/
- Testcontainers for Java — Kafka Module: https://java.testcontainers.org/modules/kafka/
- Testcontainers for Java — Toxiproxy Module: https://java.testcontainers.org/modules/toxiproxy/
- Spring for Apache Kafka — Rebalancing Listeners: https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/rebalance-listeners.html
- Docker CLI — Stop Containers: https://docs.docker.com/reference/cli/docker/container/stop/
- Docker CLI — Kill Containers: https://docs.docker.com/reference/cli/docker/container/kill/