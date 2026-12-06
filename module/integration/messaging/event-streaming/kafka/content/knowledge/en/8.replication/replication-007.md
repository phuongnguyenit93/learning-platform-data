# Unclean leader election and data loss trade-offs

Kafka uses replication to keep multiple copies of a partition across brokers. When a partition's leader fails, the controller must elect another replica as leader so producers and consumers can continue operating. The safest choice is a replica currently in the ISR (In-Sync Replicas), because that replica is considered to have kept up with the leader under Kafka's synchronization criteria.

If no ISR replica is available to become leader, Kafka faces a decision: keep the partition offline waiting for an in-sync replica to return, or allow a lagging replica to become leader to restore service. The latter mechanism is called **unclean leader election**. It can restore system availability faster, but it risks losing records that existed on the old leader and are missing from the elected replica.

This is a trade-off between availability and durability. The right configuration depends on data criticality, tolerance for losing events, and recovery time requirements for each topic.

## 1. Leader, followers, and ISR

Each partition has one leader replica and can have multiple follower replicas. Producers send records to the leader. Followers copy data from the leader to maintain replicas.

For example, topic `payments` has a replication factor of 3:

~~~text
Partition payments-0

Broker 1: Leader
Broker 2: Follower
Broker 3: Follower
~~~

Replication factor 3 means the partition has three replicas assigned across brokers. It does not mean all three replicas hold identical data at every instant.

### 1.1. What is ISR?

ISR is the set of replicas currently keeping up with the leader under Kafka's synchronization criteria. The ISR can change when brokers lose connectivity, followers copy slowly, or followers catch back up.

Example:

~~~text
Replica assignment: [Broker 1, Broker 2, Broker 3]
Current ISR:        [Broker 1, Broker 2]
Out of ISR:         [Broker 3]
~~~

Broker 3 is still assigned to the partition, but is currently not in the ISR. It may be lagging or disconnected long enough to have been removed from the ISR.

ISR is not a list of all running brokers. It is the list of replicas eligible to be considered synchronized with the leader at that time.

### 1.2. Log End Offset and High Watermark

Two concepts explain why a replica can lag behind:

- **Log End Offset (LEO):** the next offset position a replica can append to. LEO indicates how far the replica's log has written.
- **High Watermark (HW):** the offset boundary Kafka considers fully replicated per ISR state; records below HW are considered committed in the log.

Illustrative example:

| Replica | LEO | Interpretation |
|---|---:|---|
| Leader Broker 1 | 106 | Leader has appended up to offset 105 |
| Follower Broker 2 | 106 | Follower has kept up with the leader |
| Follower Broker 3 | 102 | Follower has only appended up to offset 101 |

If Broker 1 and Broker 2 belong to the ISR while Broker 3 is out of ISR, HW is determined based on the progress of replicas in the ISR. Records the leader has appended that have not yet replicated to required replicas may not yet be considered committed.

These values illustrate only the relationship between LEO and HW; exact calculations and internal offset markers must be understood per the protocol of the Kafka version in use.

## 2. Clean leader election and unclean leader election

When the leader stops operating, the controller coordinates choosing a new leader.

### 2.1. Clean leader election

Clean leader election picks a replica belonging to the ISR as the new leader. That replica is considered caught up with the log per ISR criteria, reducing the risk of losing records previously confirmed committed.

Example:

~~~text
Before failure:
  Broker 1: Leader,   LEO 106
  Broker 2: Follower, LEO 106, in ISR
  Broker 3: Follower, LEO 102, out of ISR

Broker 1 stops:
  Broker 2 is active and in ISR
  -> Broker 2 can be elected as the new leader
~~~

Broker 2 has the data required to continue serving the partition from the synchronized log. Broker 3 can remain a follower and catch up with the new leader once reconnected.

Clean election prioritizes consistency and durability. If no ISR replica is available, the partition may have to stay offline awaiting recovery.

### 2.2. Unclean leader election

Unclean leader election permits selecting an out-of-ISR replica as leader when no ISR replica is available.

An out-of-ISR replica may be missing records written by the old leader. When it becomes leader, the partition's log continues from whatever data that replica holds. Records that existed only on old replicas can be lost from the active history.

Example:

~~~text
Before failure:
  Broker 1: Leader,   LEO 106
  Broker 2: Follower, LEO 106, in ISR
  Broker 3: Follower, LEO 102, out of ISR

Failure:
  Broker 1 and Broker 2 are unreachable
  Broker 3 is the only remaining active replica

If unclean leader election is enabled:
  Broker 3 can be elected as the new leader
  Records from offset 102 onward are missing on Broker 3
  -> Those records risk being lost from the active log
~~~

If Broker 1 or Broker 2 later returns, they must synchronize with the new leader. Conflicting log portions may be truncated while followers catch up. Consequently, never assume old records will automatically reappear just because the old broker started back up.

### 2.3. Comparing the two mechanisms

| Criterion | Clean leader election | Unclean leader election |
|---|---|---|
| Elected replica | Replica belonging to ISR | Can select a replica outside ISR |
| Condition | An eligible ISR replica is available | No ISR replica is available |
| Availability | May have to wait for an ISR replica to return | Can bring partition back sooner |
| Risk of losing written records | Lower, aligned with replication and ISR guarantees | Can be high if the new replica lacks records |
| Priority | Durability and consistency | Availability |
| State when no ISR is available | Partition may remain offline | Can use lagging replica |

Clean election does not mean every record an application ever sent is guaranteed to exist. It protects data according to Kafka's replication and confirmation state. Producer settings, ISR, `min.insync.replicas`, and failure timing still shape actual guarantees.

## 3. Configuring `unclean.leader.election.enable`

The broker configuration **unclean.leader.election.enable** determines whether Kafka allows electing a leader from out-of-ISR replicas when no ISR replica is available.

~~~properties
# Prioritize durability: do not elect an out-of-ISR leader
unclean.leader.election.enable=false
~~~

When set to `false`:

- Kafka uses only replicas in the ISR for normal leader election.
- If no ISR replica is available, the partition may enter an offline state.
- The partition waits for a synchronized replica to return or be recovered through operational procedures.
- The system avoids actively selecting a lagging copy solely to restore service.

When set to `true`:

- Kafka can choose an out-of-ISR replica if no ISR replica is available.
- The partition may resume serving earlier.
- Data present on the old leader but absent on the elected replica can be lost.
- Consumers may observe a shortened history or a different log than before the outage.

In modern Kafka versions, `false` is typically the default, though you must check the effective broker configuration and running version. This is a broker/cluster-level (and topic-overridable) configuration, not a message attribute or a per-send producer option.

Do not enable unclean election simply to silence offline partition alerts. Before changing it, clearly identify which data could be lost and who accepts that business risk.

## 4. Relationship between `acks`, `min.insync.replicas`, and unclean election

These three configurations are often discussed together, yet they solve different problems:

- **acks:** what confirmation level the producer requires when writing records.
- **min.insync.replicas:** the minimum number of replicas the broker requires in the ISR for a write with `acks=all`.
- **unclean.leader.election.enable:** whether a leader may be elected from an out-of-ISR replica when no ISR replica remains available.

### 4.1. `acks=all` does not mean every assigned replica must confirm

With `acks=all`, the producer waits for replicas in the ISR to satisfy Kafka confirmation conditions. It does not wait for every replica ever assigned to the partition, including replicas already outside the ISR.

For example, replication factor is 3, yet ISR contains only Broker 1 and Broker 2. With `acks=all`, write confirmation relies on the current ISR set, without requiring out-of-ISR Broker 3 to confirm.

### 4.2. `min.insync.replicas` sets a safety threshold for writes

Suppose:

~~~text
replication.factor = 3
min.insync.replicas = 2
producer acks = all
~~~

When two replicas remain in the ISR, the broker can accept writes with `acks=all`. If the ISR shrinks to one replica, the broker rejects writes because `min.insync.replicas` is not met.

This avoids continuing to acknowledge new writes once synchronized copies drop below the chosen threshold.

However, `min.insync.replicas` is not a mechanism that prevents unclean leader election. It controls write admission, whereas unclean election controls leader selection when no ISR replica remains available.

### 4.3. How the configurations work together

| Producer acks | min.insync.replicas | Unclean election | Operational meaning |
|---|---:|---|---|
| all | 2 | false | Prioritizes durability; rejects writes when ISR is below 2 and keeps partition offline if no ISR is available |
| all | 2 | true | Writes still require at least 2 ISR, but when all ISR become unavailable, an out-of-ISR replica can be elected and data may be lost |
| 1 | 1 | false | Producer waits only for leader; still avoids electing out-of-ISR replicas, though un-replicated records can be lost on leader failure |
| 1 | 1 | true | Prioritizes higher availability; both write confirmation and leader election accept lower data protection |

For critical topics, a commonly considered baseline is replication factor 3, `acks=all`, `min.insync.replicas=2`, and unclean leader election disabled. This is a foundational setup and does not replace placing replicas across independent brokers and failure domains.

Even with `acks=all` and `min.insync.replicas=2`, if all replicas that ever acknowledged a record are lost or unrecoverable, data can still be lost. No replication setting replaces backups, recovery plans, and data protection processes.

## 5. Detailed data loss scenario

Consider partition `orders-0` with three replicas:

| Broker | Pre-failure role | Log state |
|---|---|---|
| Broker 1 | Leader | Has records up to offset 105 |
| Broker 2 | Follower, in ISR | Replicated up to offset 105 |
| Broker 3 | Follower, out of ISR | Only has records up to offset 101 |

Suppose a producer sends records up to offset 105 with `acks=all` while Broker 1 and Broker 2 are in the ISR. The records are acknowledged once the replicas in the ISR satisfy write conditions.

Afterward:

1. Broker 1 suffers a hardware failure.
2. Broker 2 also loses connectivity or becomes unrecoverable.
3. Broker 3 is the only active replica remaining, yet it is out of ISR.
4. If unclean election is disabled, the partition stays offline waiting for an ISR replica to recover.
5. If unclean election is enabled, Broker 3 can be elected leader.
6. The partition's new log contains data only up to offset 101; records 102–105 are absent on the new leader.

~~~mermaid
flowchart TD
    A["Before failure<br/>B1 and B2 in ISR<br/>B3 lagging behind"] --> B["B1 and B2 become unavailable"]
    B --> C{"Unclean leader election?"}
    C -->|false| D["Do not elect B3<br/>Partition offline<br/>Wait for ISR recovery"]
    C -->|true| E["Elect out-of-ISR B3"]
    E --> F["Partition resumes operating"]
    F --> G["Records missing on B3<br/>may be lost from active log"]
~~~

This illustrates a simultaneous loss of all synchronized replicas. In real operations, inspect log end offsets, high watermarks, replica states, and acknowledgement history to determine the exact scope of affected data.

### 5.1. Can a record already acknowledged to the producer still be lost?

Yes. `acks=all` only waits for replicas in the ISR at write time. If every replica that acknowledged the record subsequently becomes unavailable and an out-of-ISR replica is elected leader, the record may no longer exist in the active log.

That is why you must distinguish:

- **Producer acknowledgement:** the producer received confirmation that write conditions were met.
- **Replication factor:** number of replicas assigned to the partition.
- **ISR:** replicas currently considered synchronized.
- **Unclean election:** allowing selection of an out-of-ISR replica when no ISR choice remains available.

Do not interpret `acks=all` as an absolute guarantee against data loss across every combination of failures.

### 5.2. What might consumers observe?

After an unclean election, consumers can encounter several situations:

- Records that existed in the old leader's log can no longer be read from the new leader.
- The new log end offset may be lower than the old leader's log end offset.
- A consumer group's committed offset may exceed the new log end offset, causing `OffsetOutOfRangeException`.
- If the offset still falls within the new log's range, consumers may continue without automatically realizing intermediate historical records vanished.
- Downstream applications may retain state derived from old records while future replays no longer contain those records.

Reconcile event IDs, sequence numbers, database state, and application logs to assess business impact. Do not automatically reset offsets to `earliest` or `latest` before understanding which data was affected.

## 6. When should unclean election be enabled or disabled?

The decision depends on the topic's goals and data loss tolerance.

| Data type | Common priority | Usually appropriate policy |
|---|---|---|
| Payments, ledgers, confirmed orders | Durability and consistency | Disable unclean election |
| Account state, inventory | Durability, avoiding state rollback | Disable unclean election |
| Audit logs or compliance events | Preserving history | Disable unclean election |
| Telemetry regenerable from other sources | Availability may matter more | Can consider enabling if business accepts partial loss |
| High-frequency metrics, non-critical data | Continuous service and low recovery cost | Evaluate against actual RPO/RTO |
| Event streams replayable from source systems | Recoverable from upstream | Consider enabling only after verifying replay workflow |

No single choice fits every system. Define clearly:

- **RPO (Recovery Point Objective):** maximum amount of data loss acceptable.
- **RTO (Recovery Time Objective):** maximum duration of service unavailability acceptable.
- **Durability:** degree to which confirmed data is protected against failures.
- **Availability:** ability to continue serving when components fail.

Disabling unclean election generally results in a longer RTO when no ISR remains available, while upholding the rule against picking lagging copies. Enabling unclean election can shorten partition offline duration, though RPO may become greater than 0.

## 7. Checking configuration and replica state

### 7.1. Viewing leader, replicas, and ISR

Use `kafka-topics` to inspect partitions:

~~~bash
kafka-topics.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --topic orders
~~~

Observe these fields:

- `Leader`: broker currently serving the partition.
- `Replicas`: list of assigned replicas.
- `Isr`: list of synchronized replicas.
- Which partitions have no leader or a shrunken ISR.

If the ISR repeatedly shrinks, find why followers fail to keep up—such as slow disks, network congestion, or broker overload.

### 7.2. Checking broker configuration

Unclean election is a broker/cluster configuration (which can also be overridden per topic). Check broker config files or effective configuration through admin tools matching your Kafka version.

Example in `server.properties`:

~~~properties
unclean.leader.election.enable=false
~~~

If your environment supports dynamic broker configuration, viewing or updating settings may use `kafka-configs.sh` depending on version and config scope. Verify effective configuration across all relevant brokers; do not assume editing a file on disk takes effect immediately on running brokers.

### 7.3. Checking `min.insync.replicas`

You can inspect topic configurations:

~~~bash
kafka-configs.sh \
  --bootstrap-server broker-1:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
~~~

Check `min.insync.replicas`, cleanup policy, and related properties. Also verify whether producers actually use `acks=all`; topic configuration cannot substitute for producer configuration.

### 7.4. Monitoring replication metrics

Key indicators to monitor:

| Metric or signal | Meaning |
|---|---|
| UnderReplicatedPartitions | Partitions with replicas not keeping up |
| OfflinePartitionsCount | Partitions with no available leader |
| IsrShrinksPerSec | Rate at which replicas leave the ISR |
| IsrExpandsPerSec | Rate at which replicas rejoin the ISR |
| LeaderElectionRateAndTimeMs | Leader election activity and duration |
| Replica fetch lag | Progress gap between follower and leader |
| Produce request latency | Write request latency, which can rise when replication slows |

Set alerts for offline partitions and abnormal ISR shrinks. Track trends by broker and topic to detect when a specific broker consistently causes replicas to fall behind.

## 8. Procedure when a partition has no available ISR

When a partition is offline because no ISR replica can serve as leader, proceed in order.

### Step 1: Identify affected partitions and replicas

- Run `kafka-topics --describe` to inspect leader, replicas, and ISR.
- Identify which brokers are stopped, disconnected, or have failed log directories.
- Review broker and controller logs around the time the partition lost its leader.
- Record log end offsets, high watermarks, and replica states if exposed by monitoring tools.

### Step 2: Attempt to recover an ISR replica

Prioritize restoring a broker or storage volume that previously belonged to the ISR:

- Restore networking between the broker and cluster.
- Resolve full disks, filesystem errors, or unavailable log directories.
- Restart the broker following operational procedures.
- Allow the follower time to fetch and catch up with the appropriate leader/replica.
- Confirm the replica returns to the ISR before proceeding.

If an ISR replica recovers, clean election lets the partition resume with a synchronized copy.

### Step 3: Evaluate data and decide RPO

If no ISR replica can be recovered, evaluate:

- Can this data be regenerated from databases, outbox tables, or upstream systems?
- Do reliable backups or snapshots exist?
- Which events were already acknowledged to producers?
- What is the maximum data loss the business owner accepts?
- Should the partition remain offline to preserve data recovery options?

This is a business and operational decision. Never automatically enable unclean election before determining the scope of potential data loss.

### Step 4: If unclean election is approved

Execute only under an approved change process:

1. Record replica states and metadata before making changes.
2. Preserve logs or snapshots from old brokers if still accessible and needed for investigation.
3. Confirm which replica will become the new leader and what data level it holds.
4. Apply the configuration change in the way appropriate for your Kafka version and cluster policy.
5. Monitor leader election, log end offset, and partition status.
6. Check consumer offsets, event IDs, and business state once the partition resumes operating.
7. Document the potential data loss window and plan regeneration from other sources if available.

After recovery, review the configuration. Never leave a temporary emergency change as a permanent default policy without an explicit RPO decision.

### Step 5: Synchronize and verify returning replicas

When an old broker returns:

- Verify the broker joins the right cluster and receives current metadata.
- Monitor follower fetches and ISR expansion.
- Confirm the replica catches up with the new leader.
- Check consumer lag, offsets, and downstream data state.
- Do not delete or reformat log directories to force a replica to rejoin without understanding its data state.

An old replica may need to truncate log segments that conflict with the new leader before continuing synchronization. That is part of recovery after a leader change.

## 9. Common design mistakes

- **Enabling unclean election so every partition stays online.** Partitions may resume serving, yet data written on old replicas can be lost.
- **Assuming `acks=all` means every assigned replica confirmed.** `acks=all` is based on the current ISR.
- **Assuming `min.insync.replicas` prevents all data loss.** It sets a threshold for new writes; it does not prevent loss if all confirmed copies fail.
- **Confusing unclean election with preferred leader election.** Preferred leader election tries to return leadership to the preferred replica, normally within the ISR; unclean election can select an out-of-ISR replica.
- **Assuming the controller quorum replicates partition data.** KRaft quorum stores metadata and coordinates the cluster; partition record data is replicated between brokers.
- **Resetting consumer offsets immediately upon seeing `OffsetOutOfRange`.** Determine log start/end offsets and data loss impact before picking `earliest` or `latest`.
- **Recovering a broker by deleting log directories.** Doing so can destroy the last copy holding recoverable data.
- **Failing to verify failure-domain distribution.** Replication factor 3 across three brokers on the same machine or failure domain does not provide matching fault tolerance.

## 10. Conclusion

Unclean leader election allows Kafka to select an out-of-ISR replica as leader when no ISR replica remains available. It can restore partition availability faster, but the elected replica may lack records already confirmed by the previous leader. When that happens, the active log can be shortened and consumers or downstream systems can be impacted.

For critical data, generally disable unclean leader election, paired with an appropriate replication factor, `acks=all`, and `min.insync.replicas` aligned with durability requirements. When no ISR remains available, prioritize recovering synchronized replicas and assessing data before accepting unclean election. If you must trade durability for availability to avoid an offline partition, explicitly define RPO, preserve recoverable copies, and verify business state once the new leader is active.
