# Impact of Controller Loss, Quorum Loss, and Network Partitions

In Kafka using KRaft, the controller quorum manages cluster metadata using the Raft consensus mechanism. Brokers store and serve partition data. Therefore, controller failures directly affect the ability to modify metadata and coordinate the cluster, while broker failures affect replicas and partition read/write availability. The two failure types are related, yet not synonymous.

When a controller leader stops, the remaining controllers can elect a new leader if a voter majority remains. When a majority of controller voters is lost, the quorum cannot commit new metadata. During that time, some partitions may still serve reads/writes if their leader brokers and relevant replicas remain active, though the cluster cannot fully recover or coordinate changes requiring the controller. Actual availability depends on broker state, partitions, ISR, networking, and producer/consumer configurations.

This lesson analyzes three scenarios: losing one controller, losing quorum, and network partitions; then relates them to replication, data serving availability, and recovery workflows.

## 1. Distinguishing the Control Plane and Data Plane

KRaft separates metadata coordination from storing and serving records:

- **Control plane:** controller voters maintain the metadata log, elect the controller leader, and coordinate broker state, topics, partitions, replica assignments, and partition leadership.
- **Data plane:** brokers receive Produce/Fetch requests, store partition logs, and replicate data across replicas.
- **Client:** producers, consumers, and `AdminClient` connect to brokers, fetch metadata, and send requests according to each client's role.

The controller quorum does not sit in the forwarding path of individual records. Normal producers send records directly to each partition's broker leader; consumers fetch data from appropriate brokers. Controllers supply metadata so components know which broker holds which role.

```mermaid
flowchart TB
    subgraph CP["Control plane - KRaft"]
        C1["Controller leader"]
        C2["Controller voter"]
        C3["Controller voter"]
        C1 <-->|"Metadata log / Raft"| C2
        C1 <-->|"Metadata log / Raft"| C3
    end

    subgraph DP["Data plane - Brokers"]
        B1["Broker 1\nPartition leader"]
        B2["Broker 2\nFollower / leader"]
        B3["Broker 3\nFollower / leader"]
        B1 <-->|"Replica fetch"| B2
        B2 <-->|"Replica fetch"| B3
    end

    P["Producer"] -->|"Produce"| B1
    U["Consumer"] -->|"Fetch"| B2
    C1 -.->|"Metadata / state"| B1
    C1 -.->|"Metadata / state"| B2
    C1 -.->|"Metadata / state"| B3
```

The diagram depicts roles only. Within a cluster, each broker can be leader for some partitions and follower for others. The controller leader does not relay individual records between producers and brokers.

## 2. How Does the Controller Quorum Work?

Controller voters maintain an ordered metadata log. One voter is elected leader; the leader coordinates writing metadata changes while remaining voters replicate the log. A change is considered committed only when acknowledged by a majority of voters under the quorum protocol.

With a quorum of `N` voters, the votes required for majority are `Q = floor(N / 2) + 1`. The number of voters that can be lost while preserving quorum is `F = N - Q`.

For example:

| Controller voters | Majority required | Voters that can be lost |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

These numbers count **voters** participating in the quorum. Controller observers (if configured) do not cast votes like voters. Two controller voters do not provide fault tolerance equivalent to three voters: the quorum still needs both votes, so losing one node loses quorum.

The controller quorum and a topic's replication factor are separate mechanisms:

- The controller quorum protects metadata and decides which metadata history is committed.
- Replication factor protects data copies of each partition.
- A cluster can retain its controller quorum yet lose a partition's leader; conversely, brokers can still be running when the controller quorum has lost majority.

## 3. When the Controller Leader Stops While Quorum Remains

This occurs when a controller leader stops or disconnects, yet the number of reachable voters still forms a majority. For example, a cluster has three voters and one voter fails.

The typical sequence is:

1. Remaining controllers detect that the leader is no longer active or reachable.
2. Eligible voters participate in electing a new controller leader.
3. One voter receives enough votes and becomes leader.
4. The new controller leader resumes from the committed metadata log and accepts new metadata changes.
5. Brokers and clients refresh metadata upon receiving updates.

```mermaid
sequenceDiagram
    participant C1 as Old controller leader
    participant C2 as Controller voter
    participant C3 as Controller voter
    participant B as Broker

    Note over C1,C3: Initially a 3-voter quorum is stable
    C1--xC2: Disconnect / process stopped
    C3->>C2: Elect new leader
    C2-->>C3: Receives majority of votes
    Note over C2,C3: C2 becomes new controller leader
    C2->>C3: Resume metadata log
    C2-->>B: Send metadata updates as needed
```

Typical impacts:

- **Brief control plane disruption:** during failure detection and new leader election, administrative operations requiring the controller may slow down or temporarily fail.
- **Committed metadata is preserved:** the new leader continues from the metadata history confirmed by the quorum.
- **Brokers can continue data plane traffic:** partitions with valid leaders can keep serving requests while controller election runs.
- **Cluster changes resume once quorum stabilizes:** creating topics, changing assignments, or onboarding brokers can resume once the new controller leader is active.

Losing the controller leader does not automatically mean losing record data. If controllers run on dedicated nodes while brokers remain up, partition logs stay on brokers. If a combined broker/controller node stops, that node also takes down the data replicas stored on it; the impact then spans both the control plane and data plane.

In a cluster with only one controller voter, stopping that node leaves no quorum to elect a replacement leader. A single-voter configuration fits learning or testing environments and provides no controller fault tolerance.

## 4. When a Majority of Controller Voters Is Lost

If the number of reachable voters drops below `Q`, the controller quorum cannot commit new metadata. For example, a three-voter cluster loses contact with two voters; the remaining voter cannot decide metadata changes on its own.

Affected operations can include:

- Electing a valid controller leader and maintaining leadership.
- Committing metadata changes for topics, partitions, and replica assignments.
- Registering brokers or fully processing broker state changes.
- Coordinating partition leader elections after broker failures.
- Performing administrative actions requiring the metadata quorum.

Two facts must be distinguished:

1. **Inability to commit new metadata** is the control plane limitation when quorum loses majority.
2. **Existing partition data on brokers** does not automatically vanish when quorum loses majority.

A broker can keep running with previously received metadata. Partitions with active leaders can continue serving certain read/write requests. However, this must not be taken as assurance that the cluster is operating normally: if additional brokers fail, replicas change state, or a new leader election is required, lacking a controller quorum blocks coordination. Requests needing fresh metadata may fail or time out.

Do not describe quorum loss as an instant kill switch for all brokers. Nor should you infer that open broker ports mean the cluster can still self-heal. Data plane availability depends on current partition leaders, available replicas, network paths between brokers and clients, and the specific request.

## 5. Impact on Partitions and Replication

The controller quorum and partition replication interact via metadata and broker status, yet they rely on distinct fault tolerance mechanisms.

### 5.1. Partition Leader Remains Active

If the broker holding a partition leader stays running and reachable by clients, read/write requests can continue based on current metadata and state. Followers can continue fetching data from the leader if broker-to-broker networking works.

For producers using `acks=all`, the leader broker waits for acknowledgment conditions from the ISR as configured. `min.insync.replicas` defines the minimum ISR count required to accept writes under that policy. For example, replication factor 3 and `min.insync.replicas=2` allows writes when at least two replicas are in the ISR; if ISR drops to one, write requests can be rejected due to insufficient replicas.

This protects data when a replica lags behind, but it does not replace the controller quorum. A partition leader continuing to run during controller quorum loss does not self-heal the metadata quorum.

### 5.2. Partition Leader Is Lost

If the broker holding a partition leader stops, an active controller is needed to update metadata and coordinate leader election. If the controller quorum still has majority, the controller can choose an eligible replica—normally from the ISR—as the new leader.

If the controller quorum has lost majority, leadership transition coordination can stall. The partition may temporarily lack a usable leader for clients, even though one or more replicas still hold data on disk.

If no ISR replica is available, the partition can remain unavailable until an eligible replica recovers. Enabling unclean leader election can allow electing an out-of-ISR replica in certain cases, at the risk of losing records not yet replicated to that replica. That is an availability vs. data loss trade-off to evaluate separately, not a remedy for controller quorum loss.

### 5.3. Controller Quorum Does Not Replace Data Replication

Consider a cluster with three controller voters and a topic with replication factor three:

- Losing one controller voter: metadata quorum still retains majority.
- Losing two controller voters: metadata quorum cannot commit new metadata.
- Losing one broker hosting a partition leader: the partition needs a leader election if an eligible replica exists.
- Losing a broker hosting a follower: ISR can shrink; writing with `acks=all` depends on `min.insync.replicas`.

A cluster can experience multiple simultaneous failures. When analyzing, inspect both the controller quorum and each partition's state; never use health on one side to assume the other side is healthy.

## 6. When a Network Partition Occurs

A network partition occurs when nodes remain running but cannot exchange traffic across part of the network. This is difficult to diagnose because each node still has local resources and logs, yet nodes see different subsets of the cluster.

Example of three controller voters split into two sides:

```mermaid
flowchart LR
    subgraph Majority["Majority side - 2 voters"]
        C1["Controller 1"]
        C2["Controller 2"]
        C1 <-->|"Raft quorum"| C2
    end

    subgraph Minority["Minority side - 1 voter"]
        C3["Controller 3"]
    end

    C2 x--x C3
    C1 x--x C3
```

In this example:

- The two-voter side retains majority, so it can elect or maintain a controller leader and keep committing metadata.
- The single-voter side lacks votes to elect a new leader or commit metadata independently.
- Once connectivity is restored, the isolated voter resynchronizes its metadata log from the valid quorum.

Raft guarantees a single committed metadata history via quorum; the minority side cannot create a competing committed metadata history against the majority side. This prevents two valid controller leaders from committing conflicting metadata changes.

### 6.1. Network Partition Between Brokers and Controllers

A broker can lose its connection to the controller quorum while retaining connectivity with some clients or other brokers. When that happens:

- The broker may retain the latest metadata it previously received.
- New metadata changes from controllers cannot reach the isolated broker.
- The controller quorum may mark the broker unreachable and adjust cluster state after timeouts.
- Brokers or clients holding stale metadata might send requests to an outdated leader; requests can be rejected, time out, or require metadata refresh.
- Upon reconnecting, the broker must resynchronize state and honor new metadata/epochs before serving properly.

Never assume an isolated broker can continue running indefinitely as if no incident occurred. Exact behavior depends on version, registration/fencing state, timeout settings, and request type.

### 6.2. Network Partition Between Brokers

If brokers cannot exchange replica fetches, followers can drop out of the ISR. The controller learns of status changes when reachable and updates metadata accordingly.

Consequences for producers:

- Producers may see errors when leaders become unreachable or metadata goes stale.
- With `acks=all`, an ISR below `min.insync.replicas` can cause brokers to reject writes.
- Retries can succeed after metadata updates and the partition has an appropriate leader/ISR; retries do not guarantee success if the underlying partition persists.

Consequences for consumers:

- Consumers can fail or time out fetching if the broker owning a partition is unreachable.
- Consumer groups can rebalance if members miss heartbeats or leave the group.
- Committed offsets remain stored per Kafka's mechanism; reprocessing depends on committed positions and application semantics.

### 6.3. Fencing and Epochs Prevent Stale Nodes from Acting as Valid Leaders

Kafka uses epochs and fencing mechanisms to detect stale leadership or broker states. When the controller changes partition leadership, updated metadata carries the corresponding epoch. Requests from an old leader or outdated state can be rejected once invalid.

The goal is to prevent two brokers from both being treated as valid leaders of the same partition in committed metadata history. Fencing does not heal the network by itself, nor does it guarantee all client requests succeed inside a split network. Clients may still observe transient errors until metadata and connections converge.

## 7. Summary Table of Scenarios and Impacts

| Scenario | Controller quorum | Partition/data plane | Observable impact |
|---|---|---|---|
| Loss of controller leader with majority remaining | Elects new leader and continues | Brokers can continue serving stable partitions | Brief disruption to admin operations |
| Loss of one voter in a 3-node quorum | Still retains majority | Usually no direct impact on partition data | Reduced tolerance for another controller failure |
| Loss of two out of three voters | Cannot commit new metadata | Some partitions with leaders may still serve; leadership changes may stall | Admin requests and cluster recovery restricted |
| Loss of controller leader in a 1-voter cluster | Quorum lost | Combined broker also stops if co-located; separate brokers may stay up | Control plane cannot elect a new leader |
| Loss of follower broker | Controllers keep operating | ISR may shrink | `acks=all` writes depend on min ISR |
| Loss of partition leader broker | Controller must coordinate leader election | Partition may pause until new leader elected | Producer/consumer retries or timeouts |
| Network partition splitting controllers 2-1 | Majority side keeps quorum; minority cannot commit | Data plane depends on which side holds brokers and partitions | New metadata commits only on majority side |
| Broker loses controller connection while keeping client connection | Controller may treat broker as inactive | Broker may keep stale metadata; requests may fail or be fenced | Stale metadata, timeouts, leader/epoch errors |
| Network partition between brokers | Controller may observe replica status changes | Followers drop from ISR; leader and replicas diverge | Rising lag, writes may be rejected |

## 8. Configurations Affecting Fault Tolerance

No single configuration guarantees Kafka stays readable/writable across controller or network failures. Quorum, replication, and client settings must work together.

| Configuration / concept | Role | Key considerations |
|---|---|---|
| Controller voter count | Defines metadata quorum | Use an odd number like 3 or 5 for clear fault tolerance |
| Controller quorum bootstrap/voter config | Identifies quorum members | Must be consistent with model and Kafka version |
| Replication factor | Number of replicas per partition | Place replicas across appropriate brokers and failure domains |
| `min.insync.replicas` | Minimum ISR for writes with `acks=all` | Increases durability but can reduce writability when ISR shrinks |
| Producer `acks` | Acknowledgment level requested by producer | `acks=all` waits for ISR condition; does not mean every configured replica must respond |
| Producer idempotence | Reduces duplicates from retries within producer scope | Does not replace external business-logic idempotency |
| Unclean leader election | Allows electing out-of-ISR replicas in specific cases | Can restore availability at the risk of data loss |
| Broker/controller timeouts and heartbeats | Detects unreachable nodes | Too-low timeouts can trigger false detections on flaky networks |
| Client retries/timeouts | Controls client reaction to transient errors | Retries must be bounded and observable; they cannot fix prolonged quorum loss |

For critical topics, a common design is replication factor 3, `min.insync.replicas=2`, and producer `acks=all`, placing replicas on brokers across separate failure domains. This is a design example, not a mandatory rule for every workload. Evaluate broker count, topology, storage cost, and latency requirements before applying.

## 9. Observing KRaft Quorum Health

Kafka provides `kafka-metadata-quorum` to inspect metadata quorum status on versions supporting this tool.

Check quorum status:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server localhost:9092 \
  describe --status
```

Useful fields typically include:

- **LeaderId:** node currently serving as leader of the metadata quorum.
- **LeaderEpoch:** epoch of the controller leader.
- **HighWatermark:** metadata log position committed by the quorum.
- **CurrentVoters:** current list of voters.
- **CurrentObservers:** current observers if used by the cluster.
- **MaxFollowerLag:** largest follower lag behind the leader reported by the tool.

Check metadata quorum replication progress:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server localhost:9092 \
  describe --replication
```

Columns can vary by Kafka version. Pass `--command-config client.properties` if the cluster requires authentication or TLS. Check `--help` on your deployed Kafka binary if syntax or output fields differ.

When investigating, combine these sources:

1. Quorum status and leader epoch from the metadata quorum tool.
2. Controller logs for leader elections, voter disconnects, metadata log write errors, or timeouts.
3. Broker logs for registration failures, controller disconnects, fencing, and replica errors.
4. Partition states, leaders, ISR, and under-replicated partitions.
5. Producer/consumer metrics such as request latency, error rates, retries, consumer lag, and rebalances.
6. Network, DNS, firewall, disk I/O, and system clock health across nodes.

A single status query reflects only one point in time. If the cluster is recovering, sample repeatedly to see whether `HighWatermark` and follower lag are progressing.

## 10. Troubleshooting and Recovery Workflow

When the controller quorum loses majority or the network partitions, the top priority is determining which nodes remain reachable and restoring the metadata quorum. Proceed in a controlled sequence:

### Step 1: Identify Incident Scope

- Check which controller voters are running, their node IDs, and connection states.
- Determine whether the cause is stopped processes, host failure, full disks, or network errors.
- Identify which voters lie on each side of a partition and which side retains majority.
- Check which brokers remain active and which partitions still have leaders.

Do not conclude quorum is lost just because a single `AdminClient` call timed out; verify actual quorum state, logs, and connectivity.

### Step 2: Restore Connectivity and Resources

- Restore DNS, routing, firewalls, and required controller/broker ports.
- Check latency, packet loss, and network health between voters.
- Verify disk space, data directory permissions, and filesystem errors.
- Restore existing controller nodes with their exact node IDs, cluster ID, and cluster metadata directories.

Never create a new KRaft cluster to replace a failing quorum. Metadata directories hold critical cluster state; arbitrary reformatting or deletion can destroy the ability to recover metadata history.

### Step 3: Wait for Quorum Leader Election and Metadata Sync

Once enough voters can communicate, the quorum can elect a new leader or continue with the current leader. Verify:

- A valid `LeaderId` exists.
- `HighWatermark` advances when new metadata commits.
- Followers catch up on the metadata log.
- Repeated election errors or continuous disconnects have stopped.

If a recovering node has an older metadata log, let the quorum mechanism synchronize it via Kafka's protocol. Never manually copy or edit metadata log files between nodes.

### Step 4: Verify Brokers and Partitions

Once the control plane stabilizes:

- Confirm brokers register and are not unexpectedly fenced.
- Verify partitions have valid leaders.
- Check ISR, under-replicated partitions, and offline partitions.
- Confirm followers catch up with leaders.
- Inspect producer errors/retries and consumer lag/rebalances.

Do not rush to enable unclean leader election to bring a partition online before assessing data loss risks. If a partition lacks eligible ISR replicas, evaluate data recovery options and acceptable data loss thresholds explicitly.

### Step 5: Restore Traffic and Verify Applications

- Test produce/consume on a test topic or approved flow.
- Confirm offset commits, retries, and application idempotency.
- Monitor request latency, error rates, consumer lag, and replication state.
- Return traffic to normal volume only once brokers, quorum, and partitions are stable.

## 11. Actions to Avoid During Quorum Loss

Certain actions can worsen an incident:

- **Do not reformat an existing controller's metadata directory** just because the node fails to start. Formatting is storage initialization, not a standard quorum repair step.
- **Do not generate a new cluster ID for a cluster needing recovery.** Nodes must belong to the same cluster and retain exact identity.
- **Do not delete the metadata log or manually copy data directories across controllers.** Doing so can break quorum history and state.
- **Do not arbitrarily alter voter membership while quorum is unstable.** Membership changes must follow procedures supported by your Kafka version and current quorum state.
- **Do not enable unclean leader election hastily.** It can elect a replica missing records and cause data loss.
- **Do not treat infinite retries as a solution.** Prolonged retries add extra load and mask root errors; enforce backoff, limits, and metrics.

If a majority of voters are permanently lost or metadata storage is corrupted, that is a disaster recovery scenario requiring official documentation for your exact version and your organization's backup/restore plan. Never apply a generic recovery procedure before assessing remaining metadata copies.

## 12. Lab Scenarios for Testing Environments

You can verify these behaviors using a non-critical KRaft lab cluster with three controller voters and separate brokers. Never test by shutting down production nodes or severing production networks.

### Scenario A: Loss of One Controller Voter

1. Record initial quorum status via `kafka-metadata-quorum describe --status`.
2. Stop one controller voter in the lab environment.
3. Observe controller logs and quorum status.
4. Confirm the remaining two voters maintain majority and a valid controller leader.
5. Verify producers/consumers on stable partitions.
6. Restart the stopped voter and observe metadata replication catching up.

Expected outcome: brief control plane interruption during failure detection/election, while the three-node quorum continues operating with two voters.

### Scenario B: Loss of Controller Voter Majority

1. Use a lab cluster with three voters.
2. Stop two voters or isolate them from the remaining voter.
3. Observe that the lone voter cannot maintain quorum.
4. Verify metadata operations and controller-dependent commands fail or time out.
5. If brokers remain running, observe separately the status of partitions with leaders and data plane requests.
6. Restore connectivity or the two stopped voters, then verify the quorum elects a leader and resynchronizes.

Expected outcome: no new metadata commits while lacking majority. Some existing data operations may continue running, but the cluster must not be considered healthy.

### Scenario C: 2-1 Network Partition

1. Use network namespaces, container networks, or a controllable lab network.
2. Split three controller voters into a two-node side and a one-node side.
3. Observe that the majority side retains quorum while the minority side cannot commit metadata.
4. Restore network connectivity.
5. Confirm the isolated voter resynchronizes its metadata log and quorum stabilizes.

Never run this procedure on machines handling real workloads. When creating network partitions, ensure out-of-band access to restore connectivity so you do not lock yourself out of the lab.

## 13. Fault Tolerance Evaluation Checklist

| Question | What to confirm |
|---|---|
| How many controller voters exist? | Enough voters to tolerate failures per availability target |
| Which failure domains host the voters? | Not all concentrated on a single host, rack, or zone if HA is needed |
| How many voters can be lost? | Calculated by voter majority, never counting observers as voters |
| Are brokers separated from controllers? | Impact assessed when a combined node stops |
| Do critical topics have suitable replication factors? | Replicas spread across separate brokers and failure domains |
| Is `min.insync.replicas` appropriate? | Balances data durability and writability |
| Is the metadata quorum monitored? | Tracks leader, `HighWatermark`, follower lag, and election errors |
| Are partitions monitored? | Tracks offline partitions, ISR, under-replicated partitions, and leaders |
| Does a recovery runbook exist? | Covers recovering old voters, metadata storage, and networking |
| Have scenarios been rehearsed in lab? | Verified single voter loss, quorum loss, and network partitions |

## 14. Key Takeaways

- Losing the controller leader does not necessarily lose quorum. If a voter majority remains, a new controller can be elected and the control plane continues.
- Losing voter majority prevents KRaft from committing new metadata; brokers may continue serving part of the data plane using known state, but the cluster cannot fully coordinate changes.
- Network partitions give majority and minority sides different capabilities. Only the side holding quorum can commit metadata.
- Replication factor, ISR, `acks`, and `min.insync.replicas` determine partition data protection; the controller quorum protects metadata.
- Fencing and epochs prevent stale leader states from remaining valid, though clients may still encounter errors and timeouts while metadata converges.
- Recovering quorum requires preserving the exact cluster ID, node IDs, and metadata storage. Never reformat or delete metadata directories arbitrarily.

When operating Kafka, diagnose the KRaft quorum, brokers, and individual partitions separately. Only by cross-checking all three perspectives can you accurately assess which data the cluster can still serve, which operations are blocked, and which component needs recovery first.
