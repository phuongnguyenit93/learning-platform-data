# Distinguishing client errors, broker errors, and cluster coordination errors

When an application fails to send a record or a consumer cannot read data from Apache Kafka, error messages typically appear on the client side. However, where an error is observed is not necessarily where the error originated. A producer can receive a timeout because a broker is overloaded, because a partition has no leader yet, or because the controller quorum in KRaft has not been able to complete a metadata change. Conversely, a single application can fail due to its own serializer, security configuration, or processing logic while the Kafka cluster continues operating normally.

To troubleshoot properly, distinguish three main layers:

- **Client errors:** originate in the application, Kafka client library, or the application's connection configuration.
- **Broker errors:** originate on the broker serving requests or managing partition data, replicas, and local resources.
- **Cluster coordination errors:** originate in the control plane, specifically the controller and KRaft metadata quorum, which manage metadata, broker registration, controller election, and partition state changes.

The three layers can interact with one another. A broker failure can trigger a leader change coordinated by the controller; while metadata updates, clients may receive temporary errors. Therefore, do not look only at the exception name in the application and jump immediately to a root cause.

## 1. Viewing Kafka as two operating planes

To classify errors, first understand request flows and component roles within the cluster.

Kafka can be viewed as two operating planes:

- **Data plane:** producers send records to partition leaders; consumers fetch records from brokers; follower replicas copy data from leaders.
- **Control plane:** controllers manage cluster metadata, broker registration, topics, partition assignments, leader elections, and structural changes.

In the KRaft architecture, controllers maintain the metadata log via the Raft mechanism. Controllers form a quorum. Brokers receive metadata and perform data-plane roles; in a combined configuration, a single node can simultaneously carry both broker and controller roles.

~~~mermaid
flowchart TB
    subgraph Client["Applications and Kafka clients"]
        P["Producer"]
        C["Consumer"]
        A["AdminClient"]
    end

    subgraph DataPlane["Data plane - Brokers"]
        B1["Broker 1<br/>Partition leader"]
        B2["Broker 2<br/>Replica follower"]
        B3["Broker 3<br/>Partition leader / follower"]
    end

    subgraph ControlPlane["Control plane - KRaft"]
        K1["Controller 1"]
        K2["Controller 2"]
        K3["Controller 3"]
        Q["Metadata quorum<br/>Raft log"]
        K1 --- Q
        K2 --- Q
        K3 --- Q
    end

    P --> B1
    C --> B1
    B1 --> B2
    A --> K1
    Q --> B1
    Q --> B2
    Q --> B3
~~~

Producers and consumers normally communicate directly with the broker serving the partition. They do not need to call the controller for every record. However, when a topic is created, a partition changes leaders, a broker joins, or metadata changes, the control plane must coordinate and distribute the new state to brokers.

This explains why losing the controller quorum does not necessarily stop all active produce/fetch requests immediately. Partitions that still have a valid leader can continue serving some data-plane requests. However, metadata changes and leader elections requiring the controller may stall; partitions without a new leader may remain unavailable until coordination recovers.

## 2. Client errors: problems in the application or connection side

Client errors typically affect a specific application, instance, consumer group, or processing flow. Other applications can continue using the same Kafka cluster normally.

### 2.1. Serialization and deserialization errors

Producers must convert keys and values into bytes before sending. Consumers must convert received bytes into application data types. If serializers/deserializers are incompatible with the data, errors occur on the client side.

Common examples:

- Producer uses a JSON serializer while topic configuration or consumers expect Avro.
- A required field is missing or has an invalid data type.
- Schema changed while consumers are not yet compatible.
- Consumer tries to parse an empty or null payload as a JSON object.
- Key serializers across producers are inconsistent, altering both key data and partition selection.

Errors may appear as SerializationException, DeserializationException, or RecordDeserializationException depending on the client and framework.

How to handle:

1. Record the topic, partition, offset, and schema info of the failing record if available.
2. Check serializer/deserializer settings and schema compatibility between producer and consumer.
3. Distinguish invalid records from infrastructure errors.
4. For undeserializable records, send the record to a dead-letter topic after an appropriate number of attempts instead of retrying infinitely.
5. Preserve raw bytes or necessary metadata so it can be investigated and replayed.

Deserialization errors are often tied to a specific record or schema. If all consumers fail across all partitions right after a deployment, check schema version changes or shared application configuration.

### 2.2. Client and connection configuration

A client may fail to connect due to:

- Wrong bootstrap server or wrong port.
- DNS failing to resolve broker hostnames.
- `advertised.listeners` addresses published by brokers being unreachable from the client's network.
- Firewalls, network policies, or routing blocking connections.
- Incorrect TLS truststore/keystore, expired certificates, or hostname mismatch.
- Incorrect SASL mechanism, username, password, or JAAS configuration.
- Client using a protocol version or configuration incompatible with the environment.

A subtle trap is when a client connects successfully to the bootstrap broker yet fails to connect to the actual leader broker. Bootstrap servers only help the client fetch initial metadata. Afterwards, the client connects to broker addresses advertised in metadata.

Therefore, when only one network environment encounters errors, inspect advertised.listeners and reachability to all brokers, not just the bootstrap address.

### 2.3. Authentication and authorization

Authentication verifies client identity; authorization checks whether the client has permission to perform the action.

Examples:

- SASL authentication fails due to wrong credentials or mechanism.
- TLS handshake fails due to certificates or trust chain.
- Client lacks ACL to write to the topic.
- Consumer lacks permission to read the topic or access the consumer group.
- AdminClient lacks permission to create topics or modify configurations.

Security errors typically repeat until credentials, certificates, or ACLs are fixed. Endless retries cannot resolve misconfiguration or missing permissions.

Distinguish the error source: bad credentials usually come from client secrets/configuration; denied ACLs are broker authorization decisions based on the principal and current policy. Both can surface as exceptions in the application.

### 2.4. Application-side timeouts and backpressure

A timeout is a symptom, not a conclusion about the root cause.

A producer can time out because:

- The application generates records faster than send capacity and the buffer fills up.
- The broker responds slowly or is unreachable.
- The network suffers packet loss or high latency.
- The partition is transitioning leaders.
- Request timeout or delivery timeout is configured too low.
- Consumers process slowly causing lag to rise, though producers continue sending normally.

Distinguish send-API timeouts, broker request timeouts, and producer delivery timeouts. On a timeout, the application may not know for sure whether the broker wrote the record. If resent without deduplication, business logic may execute twice.

Idempotent producers help limit retry duplicates within the session and protocol scope supported by Kafka. For side effects outside Kafka such as database writes, REST calls, or payment dispatches, applications still need idempotency keys, event IDs, or appropriate transaction/outbox patterns.

### 2.5. Programming and consumer processing errors

Errors appearing in only one consumer can stem from:

- NullPointerException or business logic bugs.
- Downstream database unreachable.
- Consumer committing offsets at the wrong time.
- Asynchronous processing losing ordering control.
- Handler blocking too long, causing the poll interval to exceed its limit.
- Infinite retries on a poison-pill record or invalid data.

In Spring Kafka, exceptions from listeners can be handled by an error handler. For unrecoverable data errors, DefaultErrorHandler with DeadLetterPublishingRecoverer and bounded backoff can route records to a dead-letter topic. For transient downstream system errors, bounded retries with exponential backoff are usually more appropriate.

Do not configure every exception to retry infinitely. That can wedge a partition on a single failing record and cause consumer lag to grow continuously.

## 3. Broker errors: issues in the data plane or broker resources

Brokers store partition logs, serve produce/fetch requests, maintain replicas, and manage local resources. A failing broker may affect only partitions with replicas or leaders on that broker, yet can have wider impact if it holds many critical partitions or the cluster lacks spare capacity.

### 3.1. Broker disconnects or stops operating

Possible causes include:

- Kafka process crashed or restarted.
- Host lost power or OS failed.
- Broker hit OOM or CPU overload.
- Network between the broker and other nodes was interrupted.
- Disk full, disk error, or log directory unwritable.
- Long JVM pause due to garbage collection.

Consequences depend on replica assignments and ISR status:

- If a partition has surviving eligible replicas, the controller can coordinate a new leader election.
- During leader election and metadata updates, producers/consumers may encounter temporary errors.
- If a partition has only one replica on the failed broker, that partition may become unavailable.
- If replicas are no longer eligible or ISR shrinks, producers may be unable to write when required acks and min.insync.replicas are not satisfied.

Do not conclude the entire cluster is down merely because one broker is unresponsive. Identify which partitions have leaders or replicas on that broker, and which partitions are actually offline.

### 3.2. Leader and replicas out of sync

Each partition has one leader and may have multiple follower replicas. Producers write to the leader; followers fetch data from the leader to keep up with the log.

Important states:

- **ISR (In-Sync Replicas):** the set of replicas keeping up with the leader per Kafka's criteria.
- **Under-replicated partition:** a partition with a replica falling behind or lacking desired sync status.
- **Offline partition:** a partition currently without an available leader.

Several common error codes:

| Error code or exception | General meaning | What to check |
|---|---|---|
| NOT_LEADER_OR_FOLLOWER | Receiving broker is no longer the appropriate leader/follower for that request | Client metadata, current leader, and leader transitions |
| LEADER_NOT_AVAILABLE | Partition currently has no available leader | Replicas, ISR, brokers, and controller |
| NOT_ENOUGH_REPLICAS | Available replicas do not meet write conditions | ISR and min.insync.replicas |
| NOT_ENOUGH_REPLICAS_AFTER_APPEND | After appending, sufficient replicas still did not meet requirements | Replication status and write outcome may be uncertain to the application |
| REQUEST_TIMED_OUT | Request did not complete within the deadline | Broker load, network, disk, and timeout configs |
| UNKNOWN_TOPIC_OR_PARTITION | Broker does not recognize the topic/partition in current metadata | Topic name, permissions, metadata propagation, and topic creation |
| BROKER_NOT_AVAILABLE | Target broker is unavailable for the request | Broker process, network, and advertised.listeners |

Client exceptions may wrap protocol error codes. Inspect the root cause and actual error code if provided by the framework.

### 3.3. Disk, network, and broker resources

A broker can remain alive yet fail to serve well if resources are exhausted.

| Symptom | Possible cause | Diagnostic direction |
|---|---|---|
| Rising produce latency | Slow disk flush, high CPU, network congestion, long request queue | Broker metrics, disk latency, network, and request handlers |
| Rising fetch latency | Overloaded broker, replica lag, slow network | Fetch request latency, bytes in/out, replica fetchers |
| Rising under-replicated partitions | Followers falling behind leader | Replication traffic, disk, network, broker load |
| Offline log directory | Disk failure or mount no longer available | Log directory health, filesystem, and broker logs |
| Widespread request timeouts | Broker overload or network partition | Request queue, processor idle, network, and broker logs |
| One broker restarting repeatedly | OOM, JVM settings, disk, or OS error | Process logs, GC logs, kernel/system logs |

Do not merely raise timeouts to hide an overloaded broker. Larger timeouts keep requests backed up longer and obscure when the incident started. Identify which resource is the bottleneck.

### 3.4. acks and min.insync.replicas during broker failures

Producer config acks specifies the write acknowledgment level:

- acks=0: producer does not wait for broker acknowledgment.
- acks=1: waits for leader append acknowledgment.
- acks=all: waits for replicas in ISR to satisfy acknowledgment conditions per broker configuration.

min.insync.replicas sets the minimum ISR threshold for an acks=all write to be accepted. If ISR drops below this threshold, the broker rejects writes with errors related to NOT_ENOUGH_REPLICAS.

For example, replication factor is 3 and min.insync.replicas is 2. If one broker disconnects and ISR still has 2 replicas, producers can continue writing with acks=all. If ISR drops to 1, the broker rejects writes to protect the configured durability level.

This configuration is a trade-off between availability and durability. Do not arbitrarily lower min.insync.replicas or switch acks down to 1 just to make errors disappear, as that can increase data-loss risk if the leader subsequently fails.

## 4. Cluster coordination errors: controller and KRaft metadata quorum

Coordination errors differ from record-processing errors on brokers. They affect the cluster's ability to agree on metadata and decide which broker holds the leader role for each partition.

### 4.1. Role of the controller in KRaft

In KRaft, controllers maintain the metadata log using Raft. One controller is elected as the active controller; remaining controllers participate in the quorum to replicate the metadata log and can take over the active role when needed.

The controller manages changes such as:

- Registering and monitoring broker status.
- Creating or deleting topics.
- Creating partitions and changing assignments.
- Electing leaders and handling partition state changes.
- Updating metadata for brokers and clients to use.

The controller does not receive every produce/fetch record in place of partition leaders. Therefore, distinguish controller errors from errors on brokers directly serving data.

### 4.2. Loss of controller quorum

A quorum needs a majority of members to keep making progress. With three controllers, at least two healthy, communicating members are required for a majority. If only one controller remains, the quorum cannot commit new metadata.

When quorum is lost:

- Controllers cannot continue safely committing the metadata log.
- Structural changes such as creating topics, altering partition assignments, or coordination operations may fail or hang.
- If the active controller is lost and no quorum remains to elect a new controller, the control plane cannot restore the active role.
- Some partitions that already have leaders and stable metadata may continue serving the data plane.
- Partitions needing a new leader election or metadata change may remain unavailable until quorum recovers.

This is why a controller quorum needs an appropriate odd number of nodes, proper failure-domain distribution, and dedicated monitoring. Running three controllers on the same machine or the same failure domain does not provide real fault tolerance comparable to three independent domains.

### 4.3. Controller election and metadata propagation

When the active controller stops or loses connectivity, the quorum can elect a new controller if a majority remains. During the role transition:

- Some AdminClient operations may time out or receive temporary errors.
- Brokers may need to update metadata.
- Partition leaders may change.
- Clients may temporarily use stale metadata and send requests to a broker that is no longer leader.
- Requests can succeed again once new metadata is distributed and clients refresh metadata.

Errors such as NOT_CONTROLLER or related metadata errors should usually be examined in the context of Admin APIs and controller state, rather than automatically assuming brokers storing data are corrupted.

### 4.4. Broker registration and cluster identity

When a broker starts, it must join the right cluster and register with the controller. Startup or cluster-join failures can result from:

- Mismatched Cluster ID.
- Duplicate Node ID or misconfiguration.
- Metadata directory already formatted with a different cluster identity.
- Controller quorum unreachable.
- Incompatible listener or security configuration between broker and controller.
- Broker fenced or excluded from cluster state.

With KRaft, metadata directories and cluster IDs are key parts of cluster identity. Do not arbitrarily delete metadata directories or re-run format commands to try fixing a broker that fails to join. Read startup logs, inspect storage state, and verify cluster identity before intervening.

## 5. Comparison table of the three error groups

| Criterion | Client error | Broker error | Cluster coordination error |
|---|---|---|---|
| Typical scope | One application, instance, or consumer group | One broker or involved partitions | Metadata and multiple brokers/partitions |
| Primary component | Code, client config, serializers, client-side networking | Broker process, partition logs, replicas, disk, network | Active controller, controller quorum, metadata log |
| Examples | SerializationException, wrong SASL config, missing ACL permission, listener error | Broker unavailable, leader unavailable, ISR shrunk, disk full | Lost controller quorum, controller election, broker registration error |
| Symptoms | Only one client or one record type fails | Specific partitions unavailable or latency rises per broker | Admin operations fail, metadata/leader transitions stall |
| Was data written? | May not be sent, written, or uncertain if timed out | May be partially appended or fail durability requirements | Requests may wait or fail because metadata cannot change |
| Remediation direction | Fix code, schema, credentials, client network/config | Recover broker, disk, replicas, and ISR | Restore controller majority, controller election, and metadata propagation |

This table describes typical scopes. A client error can be a downstream consequence of a broker or controller issue; conversely, a misconfiguration rolled out across all services can cause every client to fail simultaneously even while the cluster is healthy.

## 6. Ordered diagnostic procedure

When an incident occurs, start from the blast radius before drilling into individual components.

### Step 1: Identify where and when the error occurs

Record:

- Start and end timestamps.
- Involved applications, client IDs, consumer groups, and topics.
- Partitions, offsets, and brokers mentioned in exceptions.
- Whether the error affects one record, one partition, one broker, or the entire cluster.
- Recent changes: application deployments, certificate rotations, ACL changes, broker restarts, partition increases, or configuration changes.

If only one consumer hits SerializationException on one offset, start with the data and deserializer. If multiple producers/consumers fail across multiple topics simultaneously, broaden inspection to brokers, networking, and controllers.

### Step 2: Read the root cause and retriability

Do not capture only the outermost exception line. Obtain the deepest root cause, Kafka error code if present, responding broker, and retryable status.

Initial classification:

- Fixed data/schema/configuration errors: normally do not retry until the cause is fixed.
- Temporary leader/metadata errors: clients can refresh metadata and retry per Kafka's mechanism.
- Overloaded broker or flaky network errors: retry with backoff and limits.
- Authorization errors: fix ACLs or credentials, do not retry infinitely.
- Timeouts with uncertain outcome: check event IDs and duplicate risk before resending via business logic.

### Step 3: Check topics, leaders, replicas, and ISR

Use the topic describe command:

~~~bash
kafka-topics.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --topic orders
~~~

Observe:

- Whether partitions have leaders.
- Replica lists and ISR.
- Which partitions are under-replicated or offline.
- Whether many partitions depend on a single failed broker.

If a broker just restarted, watch whether ISR recovers. Do not force leader elections or delete replica data before understanding copy states.

### Step 4: Check the controller quorum in KRaft

Check quorum status with the metadata quorum tool:

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  describe \
  --status
~~~

Check leader ID, epoch, voter count, and quorum status per your Kafka version. If the command cannot connect, check broker endpoints, listeners, security, and controller logs.

In production, inspect controller and broker logs separately, because controller errors do not always appear completely in the logs of brokers receiving application requests.

### Step 5: Check brokers and infrastructure

Check:

- Kafka processes and restart counts.
- CPU, heap, garbage collection, and memory pressure.
- Disk utilization, latency, free space, and log directories.
- Network throughput, retransmissions, and broker/controller connectivity.
- Request latency, request queues, and network processors.
- Replica fetch lag, under-replicated partitions, and offline partitions.

Useful metrics typically include UnderReplicatedPartitions, OfflinePartitionsCount, IsrShrinksPerSec, request latency, request handler idle, network processor idle, and disk/log directory health. Exact metric names or exposure methods may vary by version and configuration.

### Step 6: Check consumer groups and downstream systems

If producers can still write yet the application cannot keep up, inspect lag:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --group billing-service
~~~

Determine which partitions show rising lag, which consumers lack assignments, whether offsets are advancing, and whether listeners are stuck on a failing record. Also inspect databases, HTTP services, or downstream systems called by listeners.

### Step 7: Confirm recovery using data and application behavior

After fixing the root cause:

- Produce a test record with a known event ID.
- Verify the broker returns a result and the record appears in the expected partition.
- Consume the record with the appropriate group.
- Verify there are no duplicates or repeated side effects.
- Verify ISR, offline partitions, consumer lag, and controller quorum have stabilized.
- Monitor long enough to be confident the error does not recur.

## 7. Handling retries properly in Java and Spring Kafka

Retries are only useful when errors can self-recover. A sound policy requires error classification, backoff, attempt limits, and deduplication mechanisms.

### 7.1. Producer: observing send outcomes

With Spring Kafka 3.x, KafkaTemplate.send returns a CompletableFuture. Send results and exception classification can be captured:

~~~java
@Service
public class EventPublisher {
    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public EventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreated event) {
        kafkaTemplate
            .send("orders", event.orderId(), event)
            .whenComplete((result, exception) -> {
                if (exception != null) {
                    // Log event ID, topic, key, and root cause.
                    // Route error to the appropriate retry policy.
                    handlePublishFailure(event, exception);
                    return;
                }

                // Record topic, partition, and offset when needed.
                handlePublishSuccess(event, result);
            });
    }

    private void handlePublishFailure(
            OrderCreated event,
            Throwable exception) {
        // Classify retriable/permanent and handle idempotently.
    }

    private void handlePublishSuccess(
            OrderCreated event,
            SendResult<String, OrderCreated> result) {
        // Record metadata of the sent record.
    }
}
~~~

This is an illustrative example. In real systems, ensure event IDs are stable and do not swallow exceptions causing callers to assume business work succeeded. If publishing is part of a business transaction, consider a transactional outbox rather than relying solely on callbacks.

### 7.2. Consumer: bounded retries and dead-lettering

For transient errors from databases or downstream services, retry with exponential backoff. For schema or invalid-payload errors, it is usually best to route the record to a dead-letter topic after preserving enough diagnostic context.

Spring Kafka provides DefaultErrorHandler and DeadLetterPublishingRecoverer to build this mechanism. Configuration should clearly define:

- Which exceptions are retried.
- Which exceptions are treated as non-recoverable.
- Retry count and backoff intervals.
- Destination topic for dead-letter records.
- How keys, headers, and exception metadata are preserved.
- Replay procedures after fixing data or code bugs.

Do not retry a failing record infinitely because it can stall a partition and raise lag for the entire consumer group.

### 7.3. Timeouts and uncertain write outcomes

If a producer times out, it is not always clear whether the record was written. Use an idempotent producer and appropriate retry settings. At the business layer, attach an event ID or idempotency key so consumers can recognize redelivered messages.

If side effects reside in a database, use unique constraints, inbox tables, or appropriate transactions. Kafka exactly-once does not automatically extend into exactly-once across every external system.

### 7.4. Do not blindly retry fencing or security errors

Certain errors require changing application state or configuration rather than retrying the same request:

- ProducerFencedException: transactional producer has been fenced by another producer with the same transactional ID; the old instance must stop.
- AuthenticationException: credentials or authentication configuration must be fixed.
- AuthorizationException: principal lacks permissions; check ACLs.
- SerializationException: data or serializer must be fixed.
- RecordTooLargeException: check record size and corresponding limits.
- InvalidTopicException or invalid configuration: fix topic name or configuration.

For transient broker/leader errors, Kafka clients normally have built-in retry and metadata refresh mechanisms. Understand retries, delivery.timeout.ms, request.timeout.ms, retry.backoff.ms, and enable.idempotence rather than writing unbounded retry loops outside the client.

## 8. Real-world scenarios and reasoning

### Scenario A: Only one consumer fails to read a record

One consumer reports DeserializationException at a specific offset, while other consumer groups continue reading the topic normally.

Most likely this is a data, schema, or application deserializer issue. Inspect the raw record, schema version, and consumer configuration. If the record cannot be processed, route it to a dead-letter topic per policy and let the partition continue.

### Scenario B: Multiple producers time out on the same broker

Multiple applications sending to partitions whose leaders reside on broker-2 all time out. Partitions on other brokers continue working.

This is a sign to inspect broker-2, its network, disk, request queue, and leader assignments. Check which partitions are offline or under-replicated, then inspect broker logs and host resources.

### Scenario C: Topic creation and AdminClient both fail

Commands to create topics or alter partitions fail while some producers continue writing to active partitions.

Inspect the active controller, KRaft quorum, controller logs, and broker-to-controller connectivity. If majority is lost, the control plane cannot commit new metadata even though some data-plane requests keep running.

### Scenario D: A broker stops, ISR shrinks, and producers are rejected

A topic has replication factor 3, min.insync.replicas 2, and acks=all. After a broker disconnects, several partitions have only one replica left in ISR.

The broker rejects writes to uphold the configured durability condition. Recover the broker or replicas so ISR returns above the threshold. Do not lower min.insync.replicas solely to clear errors without evaluating data-loss risk.

### Scenario E: All clients from one network cannot connect

Clients in one subnet time out connecting to brokers, while clients in another network continue working.

Check firewalls, DNS, routes, TLS inspection, and advertised.listeners. A healthy broker does not guarantee every client network can reach the addresses the broker advertises.

## 9. Common misconceptions

- **"An exception appearing in the producer means the producer caused the error."** The client is where the error is observed; the cause may lie in a broker, network, or controller.
- **"A timeout guarantees the record was not written."** The outcome can be ambiguous. Resending requires idempotency or an event ID.
- **"One dead broker means the entire cluster stops."** Impact depends on partition leaders, replicas, ISR, and load distribution.
- **"Losing the controller quorum immediately stops all produce/fetch."** The data plane for partitions that still have leaders can continue some operations; metadata changes and leader elections requiring the controller may stall.
- **"NOT_LEADER_OR_FOLLOWER means data is corrupted."** Usually metadata needs refreshing and leader assignment checked; this can be a temporary error during leader transitions.
- **"Retrying every exception makes the system more resilient."** Retrying permanent errors adds load, prolongs incidents, and can pin a partition on an unprocessable record.
- **"Lowering min.insync.replicas is always a quick recovery fix."** This lowers data protection when replicas are insufficient.
- **"KRaft controller and broker are one role."** They can reside on the same node in combined mode, yet metadata coordination and partition serving remain distinct roles.

## 10. Conclusion

Client errors, broker errors, and cluster coordination errors differ in origin and blast radius. Client errors typically lie in code, schemas, serializers, connection settings, or security. Broker errors involve broker processes, partition leaders, replicas, ISR, and host resources. Cluster coordination errors involve the controller, metadata log, and KRaft quorum.

When troubleshooting, determine the scope first, read the root cause and error code, inspect leaders/ISR, and then verify the controller quorum and broker resources. Only retry recoverable errors, using backoff and attempt limits; for timeouts or side effects outside Kafka, always design for idempotency. Classifying along the data plane and control plane helps locate the exact component needing recovery, cuts unnecessary retries, and protects event-stream consistency.
