# Leader epoch, broker epoch, and detecting stale state

Kafka is a distributed system: brokers can restart, partition leaders can change, networks can partition, and components can continue holding stale metadata for some time. Relying solely on broker IDs or offsets could mislead an old component into thinking it still has authority to coordinate a partition, or that a stale log segment is still valid data.

Kafka uses **epochs** as generation numbers to distinguish current state from prior state. In cluster architecture, two key types to understand are:

- **Leader epoch:** the leadership generation of a partition. The epoch changes when a partition gets a new leader.
- **Broker epoch:** the registration generation of a broker in the cluster. The epoch helps identify the broker's current incarnation and fence an old process.

These two epochs have different scopes. Leader epoch protects leadership history and partition log consistency; broker epoch protects a broker's lifecycle and authority to operate in the cluster. Together they help Kafka detect stale requests, replicas, or metadata state.

## 1. What is an epoch and why does Kafka need it?

In a distributed system, an ID establishes identity but is not enough to determine whether state is still fresh.

For example, a broker with ID 2 loses connectivity. The system restarts broker 2 on the same machine or a new process re-registers using the same broker ID. If components look only at broker ID, they struggle to tell whether requests come from the old process or the new process. Similarly, an old partition leader isolated from the cluster may still believe it holds the leader role.

Epochs add generation information:

| Information | Answers the question |
|---|---|
| Broker ID | Which component is participating in the cluster? |
| Broker epoch | Which registration/incarnation of that broker is this? |
| Partition ID | Which partition is being processed? |
| Leader epoch | Which leadership generation of the partition is this? |
| Offset | What is the record position in the partition log? |

An epoch acts as a **fencing token**: a component receiving a newer generation can cause requests from an older generation to be rejected. It prevents a process that has lost authority from continuing to act as though it were still the current owner.

An epoch is not a timestamp. You cannot infer wall-clock time from an epoch value, nor should you compare epochs across two different partitions or two different brokers to conclude which component is newer cluster-wide. Each epoch has its own scope and managing entity.

## 2. Partition leader epoch

### 2.1 Definition and when it changes

Each partition has one leader at a time. The leader epoch is the generation number associated with that partition's leadership history.

When a partition elects a new leader, Kafka increments the leader epoch. Brokers participating in replication track epochs to know which leadership generation a log belongs to and to identify log segments that no longer match the accepted history.

For example, partition `orders-0` goes through these states:

| Time | Leader | Leader epoch | Meaning |
|---|---:|---:|---|
| Initially | Broker 1 | 4 | Broker 1 is leading the partition at generation 4 |
| Broker 1 fails | Broker 2 | 5 | Broker 2 is elected as the new leader |
| Broker 2 fails later | Broker 3 | 6 | Broker 3 becomes leader at the next generation |

Epochs increment along the partition's history. Broker 2 may be leader of one partition at epoch 5 while simultaneously being a follower of another partition. A broker does not share a single leader epoch across all partitions.

Leader epoch differs from offset:

- Offset locates a record within a partition's log.
- Leader epoch identifies the leadership generation associated with an offset range in partition history.
- Offsets can be reused after Kafka discards an uncommitted log segment upon detecting log divergence.
- Epochs help replicas find a common boundary and avoid keeping log segments belonging to an old leadership history.

### 2.2 Leader epoch tied to log boundaries

Replicas store information about epochs and the starting offset of each leadership generation. A partition's history can be pictured as:

| Leader epoch | Leader during that period | Starting offset |
|---:|---:|---:|
| 4 | Broker 1 | 0 |
| 5 | Broker 2 | 120 |
| 6 | Broker 3 | 185 |

This table is an illustrative example. In Kafka, replicas maintain a leader epoch cache mapping epochs to their corresponding offsets. When a replica needs to determine which part of the log remains valid, it can exchange epoch information with the current leader.

A follower may have replicated additional records from an old leader before realizing leadership changed. If that log tail does not belong to the history accepted by the new leader, the follower must truncate the divergent log portion to resynchronize.

## 3. How does leader epoch help handle log divergence?

### 3.1 Scenario where two replicas have different log tails

Suppose partition `payments-0` has replication factor 3:

- Broker 1 is the leader at epoch 7.
- Broker 2 and broker 3 are followers.
- Broker 1 temporarily loses connectivity to the rest of the cluster yet can still accept writes from a still-connected client.
- Broker 2 is elected as the new leader at epoch 8.
- Broker 2 only has the log replicated up to offset 102, whereas broker 1 appended additional offsets 103–105.

This is a scenario that can produce two divergent log tails. The records broker 1 appended while isolated may be uncommitted and absent from the history accepted by the new leader.

~~~mermaid
sequenceDiagram
    participant B1 as Broker 1 (old leader)
    participant B2 as Broker 2 (new leader)
    participant B3 as Broker 3 (follower)
    Note over B1,B3: Leader epoch 7
    B1->>B1: Append offsets 103-105
    Note over B1,B3: Network partition; B1 isolated
    B2->>B2: Elected leader, epoch 8
    B3->>B2: Fetch under current epoch
    B2-->>B3: Log belonging to epoch 8 history
    Note over B1,B2: B1 unaware leadership changed
    B1->>B2: Reconnect and sync as follower
    B2-->>B1: Exchange leader epoch and log boundaries
    B1->>B1: Truncate divergent log portion
    B1->>B2: Fetch missing log portion
~~~

In this example, specific offsets are illustrative only. Kafka does not merely compare LEO and cut the log at a fixed number; it uses leader epoch information to find the common point between the follower's history and the current leader's history.

### 3.2 Epoch exchange and finding the common point

Kafka has an epoch exchange protocol between replicas. Conceptually:

1. The follower tracks the epochs and offsets it has observed.
2. The follower or replica manager queries the current leader about the offset boundary of an epoch via the OffsetsForLeaderEpoch mechanism.
3. The leader returns the end offset belonging to the queried epoch, or the closest matching epoch information it holds.
4. The replica compares its history with the leader's result to locate the start of the invalid log portion.
5. The follower truncates the divergent log tail and fetches data again from the current leader.

This prevents followers from retaining records belonging to a discarded historical branch. It is especially important after failover, when a replica that previously followed an old leader must converge onto the new leader's history.

**Log truncation** is the operation of cutting off a log tail that is no longer valid. Kafka does not arbitrarily delete all records after a leader change; truncation is based on historical boundaries determined via epochs and replication/commit rules.

### 3.3 Example log before and after synchronization

Suppose two replicas have the following state before divergence is detected:

| Offset | Broker 1 (old leader, epoch 7) | Broker 2 (new leader, epoch 8) |
|---:|---|---|
| 100 | `PAYMENT_CREATED` | `PAYMENT_CREATED` |
| 101 | `PAYMENT_VALIDATED` | `PAYMENT_VALIDATED` |
| 102 | `PAYMENT_AUTHORIZED` | `PAYMENT_AUTHORIZED` |
| 103 | `PAYMENT_CAPTURED` | Not present |
| 104 | `PAYMENT_SETTLED` | Not present |
| 105 | `PAYMENT_CLOSED` | Not present |

If records 103–105 exist only on the old leader's log branch and are not accepted by the new leader, broker 1 removes that tail when resynchronizing. After fetching completes, both replicas share the same valid history per the current leader.

You cannot conclude a record will be truncated solely because a follower has not replicated it at some arbitrary moment. The outcome also depends on epoch history, commit state, ISR, and leader election results. With producers using `acks=all` and proper ISR settings, acknowledged data has stronger protection against broker failures, though acknowledgment conditions and cluster settings must still be clearly understood.

## 4. Broker epoch and broker lifecycle

### 4.1 Broker epoch identifies the current incarnation

Broker ID identifies a logical broker in the cluster. Broker epoch distinguishes registrations or incarnations of that broker with the controller.

In KRaft, a broker registers with the current controller and receives registration metadata including a broker epoch. When a broker restarts and registers as a new incarnation, the controller assigns a new epoch according to cluster registration state. Requests carrying an old epoch can be fenced.

Example:

| Event | Broker ID | Broker epoch | Status |
|---|---:|---:|---|
| Broker starts for the first time | 2 | 11 | Valid registration |
| Broker loses connection and restarts | 2 | 12 | New incarnation registered |
| Old process keeps sending requests | 2 | 11 | Detected as stale generation and may be fenced |

The numbers are illustrative only. Broker epoch is the broker's registration state in cluster metadata, not a process restart count tracked by the application itself.

### 4.2 Why is fencing old brokers necessary?

Suppose a machine running broker 2 loses connectivity to the controller while the old process has not stopped. An operator starts a new broker 2, or the orchestration environment spins up a new incarnation using the same broker ID.

If both processes keep sending requests as a valid broker 2, the cluster can experience state conflicts. The controller needs to recognize one current incarnation and reject requests from the old incarnation.

Broker epoch provides a generation token to identify stale requests. When a controller or broker receives a request carrying an old epoch, Kafka can return a fencing error such as `FENCED_BROKER_EPOCH`, depending on the API and processing path.

This protects broker and replica management operations from a process that has lost authority. It also prevents an old broker from continuing to update state or perform replication operations after a new incarnation has been recognized.

### 4.3 A broker epoch is not a leader epoch

| Characteristic | Leader epoch | Broker epoch |
|---|---|---|
| Scope | One partition | One broker |
| Tied to | Partition leadership history | Broker registration/incarnation |
| Changes when | Partition elects a new leader | Broker registers a new incarnation with the controller |
| Primary purpose | Identify log history and fence old leaders | Fence old broker processes/registrations |
| Observable effect | Replicas may need to find a common point and truncate divergent logs | Requests from old brokers can be rejected |

A broker can have a current broker epoch of 12 while simultaneously leading partition A at leader epoch 5 and partition B at leader epoch 9. Broker epoch cannot substitute for leader epoch.

## 5. Identifying different forms of stale state

In Kafka operations, "stale" can describe several distinct conditions. Identify which component holds outdated information before intervening.

### 5.1 Stale leader

A broker was previously the leader, but the partition has elected a new leader. The old broker may not have received updated metadata yet or may not have completed transitioning to a follower.

Signs:

- Old broker sends requests with an old leader epoch.
- New broker has already been designated as leader by the controller.
- Requests or replication operations are rejected because the epoch is no longer valid.
- Old replica needs to resynchronize its log with the current leader.

The remedy is letting the broker receive updated metadata, transition to follower, and perform the sync/truncation procedure. Do not try to force the old broker to stay leader merely because its process is still alive.

### 5.2 Stale broker incarnation

An old broker process remains active after a new incarnation has registered with the same broker ID.

Signs:

- Broker re-registers and receives a new epoch.
- Requests from the old process carrying a lower broker epoch are fenced.
- Logs may show `FENCED_BROKER_EPOCH` errors or messages related to stale registration/heartbeats.

The remedy is identifying which process or container owns the broker ID, stopping the old incarnation, and ensuring only the currently orchestrated process uses that broker ID.

### 5.3 Stale metadata on the client

A producer or consumer may hold metadata pointing to a previous leader. After failover, the client still attempts to send requests to the old broker.

Signs:

- Client receives errors such as `NOT_LEADER_OR_FOLLOWER` or protocol-version-specific metadata errors.
- Client refreshes metadata and redirects requests to the new leader.
- For a brief window, requests may fail and be retried.

Standard Kafka clients have built-in metadata refresh mechanisms. Applications should use official clients with appropriate retry/backoff settings, and should not treat every error from leader transitions as a permanent business failure.

### 5.4 Stale replica log

A follower has a local log containing a tail inconsistent with the current leader's history.

Signs:

- Follower needs to resynchronize after failover.
- Follower's log end offset does not reflect the true common boundary.
- Broker logs record epoch reconciliation or log truncation.
- Replica needs to re-fetch data from the leader.

Do not manually delete log directories just because a follower has a different offset from the leader. Kafka has epoch-based log synchronization. Deleting data directly can remove useful copies and prolong recovery time.

## 6. Common epoch errors

Error names and where they surface depend on the API, Kafka version, and broker role. Several common error codes:

| Error | General meaning | How to handle |
|---|---|---|
| `FENCED_LEADER_EPOCH` | Request carries a leader epoch that is stale or invalid relative to current partition state | Refresh metadata/epoch; let replica follow the current leader |
| `UNKNOWN_LEADER_EPOCH` | Broker does not recognize the epoch referenced by the request | Update metadata and retry according to new state |
| `FENCED_BROKER_EPOCH` | Broker request belongs to an old incarnation fenced by the controller | Stop the old process; inspect broker ID and registration |
| `NOT_LEADER_OR_FOLLOWER` | Receiving broker does not hold the appropriate role for the partition | Client refreshes metadata and sends to the current broker |

Fencing errors are usually signals of generation transitions or registration state changes. They do not automatically mean data is corrupted. Read controller, broker, and client logs around the same timestamp to distinguish normal failover from an old process that is still running.

Do not handle every epoch error by retrying endlessly. Retrying only helps when the client or broker can refresh metadata and converge onto the new generation. If an old broker keeps sending requests after being fenced, resolve the process lifecycle or orchestration configuration.

## 7. Observation and diagnosis in a Kafka cluster

### 7.1 Identifying partition leaders and ISR

Use the topic describe command:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
~~~

The output shows the leader, replica list, and ISR of each partition. This is the starting point for identifying which broker is leader and which replicas have caught up.

This command is not a tool that displays full leader epochs or broker epochs. Do not infer epochs solely from broker IDs or ISR.

### 7.2 Checking controller quorum status in KRaft

~~~bash
kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
~~~

This command displays metadata quorum status, the controller leader, and information related to the metadata log. It helps verify the controller quorum is operating, but does not replace checking per-partition leader epochs.

In KRaft, controllers manage cluster metadata and coordinate changes such as broker registration, leader changes, and metadata updates. If the controller quorum loses quorum or continuously changes leaders, metadata operations can become slow or fail to execute.

### 7.3 Reading broker and controller logs

When encountering fencing or log truncation errors:

1. Record the timestamp and affected partitions.
2. Identify current leaders, broker IDs, and ISR using `kafka-topics --describe`.
3. Correlate logs of the old broker, new broker, and controller around the failover timestamp.
4. Search for messages mentioning leader epoch, broker epoch, registration, fencing, replica fetch, and log truncation.
5. Check whether the same broker ID is running concurrently across two processes/containers.
6. Verify followers have returned to the ISR and leadership is stable after synchronization.
7. Check producer/consumer errors to confirm whether clients refreshed metadata and recovered requests.

Log message wording can vary by version. Use timestamps, broker IDs, partitions, and correlation/request context to link events across logs.

### 7.4 Distinguishing normal leader transitions from prolonged stale state

| Observation | Normal leader transition | Possible prolonged stale state |
|---|---|---|
| Partition leader | Moves to another broker and stabilizes | Changes repeatedly or brokers record differing views |
| Client requests | Some requests retry during metadata refresh | Persistent `NOT_LEADER_OR_FOLLOWER` errors |
| Replicas | Followers catch up and rejoin ISR | ISR repeatedly shrinks; followers fail to converge |
| Broker registration | One valid incarnation registers | Old and new brokers contend for the same broker ID |
| Epoch fencing | Occurs around generation transition | Repeats from an old process or misconfigured orchestration |

Do not treat a single occurrence of a fencing error as a critical incident if it happens right as a broker or leader transitions generations. What matters is whether errors continue after metadata has stabilized.

## 8. How epochs relate to other mechanisms

Kafka has several types of generations/epochs serving different purposes. Do not confuse all of them with leader epochs or broker epochs.

| Mechanism | Scope | Purpose |
|---|---|---|
| Leader epoch | Partition | Identify leadership generation and handle log divergence |
| Broker epoch | Broker registration | Fence old broker incarnations |
| Controller/metadata leader epoch | Metadata quorum/controller | Identify leadership generation of the metadata log |
| Producer epoch | Producer ID | Fence old producers and support idempotence/transactions |
| Consumer group generation | Consumer group | Identify membership generation after rebalance |
| Transaction coordinator epoch | Transaction coordinator | Fence old coordinators in transaction processing |

For example, when a consumer group rebalances, the group's generation changes. This is not a partition's leader epoch. When a producer uses idempotence, the producer epoch helps brokers distinguish producer incarnations; that is also not a broker epoch.

Distinguishing scopes helps diagnose accurately: a `FENCED_LEADER_EPOCH` error relates to partition leader history; `FENCED_BROKER_EPOCH` relates to broker incarnation; producer fencing errors belong to producer or transaction lifecycles.

## 9. Practical example: broker restarts after failover

Suppose a cluster has three brokers and partition `orders-0`:

- Broker 1 is the leader at leader epoch 12.
- Brokers 2 and 3 are followers in the ISR.
- Broker 1 suffers a prolonged disconnect.
- Broker 2 is elected leader at leader epoch 13.
- Broker 1 restarts and registers with the controller as a new incarnation, receiving a new broker epoch.

Recovery sequence:

1. Controller records the new leader of `orders-0`.
2. Broker 2 serves producers/consumers under the new metadata.
3. Broker 1 re-registers and receives a new broker epoch.
4. Broker 1 receives current partition metadata and becomes a follower.
5. Broker 1 compares the leader epoch history of its local log with the new leader.
6. If there is a divergent log tail, broker 1 truncates the invalid portion.
7. Broker 1 fetches the missing data.
8. Once caught up and eligible, broker 1 can rejoin the ISR.

~~~mermaid
flowchart TD
    A["Broker 1 is leader, leader epoch 12"] --> B["Broker 1 loses connectivity"]
    B --> C["Broker 2 elected leader, epoch 13"]
    C --> D["Broker 1 starts and registers new incarnation"]
    D --> E["Controller assigns new broker epoch"]
    E --> F["Broker 1 receives metadata and becomes follower"]
    F --> G["Compare leader epoch, find common log point"]
    G --> H["Truncate divergent log portion if needed"]
    H --> I["Fetch missing portion"]
    I --> J["Catch up to leader and can rejoin ISR"]
~~~

In this scenario, the new broker epoch does not increment the partition's leader epoch. The leader epoch already incremented when broker 2 was elected leader. The new broker epoch only identifies the new incarnation of broker 1.

## 10. Operational principles to avoid stale state

- Maintain unique broker IDs and only one orchestrated incarnation per broker ID.
- Use clear process/container management to avoid leaving an old broker running after replacement.
- Monitor leader elections, ISR shrink/expand, and offline partitions to spot abnormal state transitions.
- Ensure stable networking between brokers, controllers, and replicas.
- Use standard Kafka clients to leverage metadata refresh and leader-transition error handling.
- Configure bounded retries/backoff; do not infinitely retry a fenced request.
- When a follower recovers, let Kafka perform epoch reconciliation and log truncation via replication.
- Do not delete log directories or manually edit checkpoints/metadata while a broker is running.
- Retain broker/controller logs long enough to correlate events around failovers.
- Test broker restarts and leader failovers in staging to verify replica convergence and client recovery.

## 11. Diagnostic checklist

When encountering epoch-related errors or suspecting stale state, answer these questions in order:

- [ ] Which partition, which broker, and at what timestamp did the error occur?
- [ ] Which broker is the current leader of the partition?
- [ ] Did the leader epoch change due to a leader election?
- [ ] Did the broker register a new incarnation and receive a new broker epoch?
- [ ] Are two processes/containers using the same broker ID?
- [ ] Does a replica hold a log tail differing from the current leader?
- [ ] Has the broker finished synchronizing and returned to the ISR?
- [ ] Did producers/consumers refresh metadata after the leader error?
- [ ] Did fencing errors appear only during the generation transition or continue persistently?
- [ ] Do broker and controller logs contain enough context to correlate the events?

Leader epoch and broker epoch are two distinct layers of protection in Kafka's architecture. Leader epoch helps replicas agree on log history after a partition changes leaders; broker epoch helps the controller recognize the current broker incarnation and reject operations from old processes. Combining these two mechanisms with metadata refresh, replication, ISR, and diagnostic logs helps a Kafka cluster recover consistently after failover and prevents stale state from continuing to impact event streams.

## References

- [Apache Kafka protocol documentation](https://kafka.apache.org/protocol.html) — describes requests/responses, epochs, and protocol error codes.
- [Apache Kafka design documentation](https://kafka.apache.org/documentation/#design) — replication, leader election, and log consistency.
- [Apache Kafka KRaft documentation](https://kafka.apache.org/documentation/#kraft) — controller quorum and metadata management in KRaft.
- [KIP-101: Alter Replication Protocol to use Leader Epoch rather than High Watermark for Truncation](https://cwiki.apache.org/confluence/display/KAFKA/KIP-101%3A+Alter+Replication+Protocol+to+use+Leader+Epoch+rather+than+High+Watermark+for+Truncation) — leader epoch mechanism used to determine log boundaries when replicas resynchronize.
- [KIP-631: The Quorum-based Kafka Controller](https://cwiki.apache.org/confluence/display/KAFKA/KIP-631%3A+The+Quorum-based+Kafka+Controller) — quorum-based controller architecture and KRaft metadata.

Error names, protocol details, and observation tools may vary across Kafka versions. When troubleshooting in practice, verify against the protocol documentation and logs of the exact version deployed.
