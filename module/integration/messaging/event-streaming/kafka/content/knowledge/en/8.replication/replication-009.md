# Rack awareness and placing replicas by failure domain

## Why does replica placement matter?

Replication factor tells you how many replicas a partition has, but simply counting copies is not enough to assess fault tolerance. If all three replicas of a partition sit inside the same rack, a power or switch outage in that rack can wipe out all three replicas simultaneously. A cluster may be configured with a replication factor of 3 and still fail to survive a single rack-level outage.

Kafka supports rack awareness so placement strategies can account for broker failure domains when distributing replicas. Each broker is assigned a rack identifier via the `broker.rack` configuration. When creating or reassigning partitions, the replica assignment algorithm can use this information to place replicas of the same partition onto different racks, provided topology and broker counts allow.

Rack awareness turns replication into fault tolerance aligned with real infrastructure. However, it does not create extra copies on its own, does not replace `acks` or `min.insync.replicas`, and does not guarantee uninterrupted cluster operation when a rack fails. You must design replica count, failure domain count, broker placement, write policies, and placement verification together.

In the KAFKA module, this knowledge connects topics, partitions, replication, producers, consumer groups, and KRaft with monitoring, tuning, and recovering event streaming clusters using Java/Spring Kafka.

## 1. What is a failure domain?

A failure domain is a set of resources that can be affected together by a single shared root cause. In Kafka infrastructure, common levels include:

- **Process:** a single broker process stops or crashes.
- **Host:** a physical server or virtual machine fails.
- **Rack:** multiple hosts sharing power, switches, or network infrastructure within one rack.
- **Availability zone (AZ):** an independent infrastructure zone within a region, exposed to zone-level power, networking, or operational outages.
- **Region:** a broader geographic region; losing a region is typically a disaster recovery and cross-cluster replication concern.

```mermaid
flowchart TB
    R[Region] --> Z1[Availability Zone A]
    R --> Z2[Availability Zone B]
    R --> Z3[Availability Zone C]
    Z1 --> A1[Rack A1]
    Z1 --> A2[Rack A2]
    Z2 --> B1[Rack B1]
    Z2 --> B2[Rack B2]
    Z3 --> C1[Rack C1]
    A1 --> H1[Broker host]
    A1 --> H2[Broker host]
    B1 --> H3[Broker host]
    C1 --> H4[Broker host]
```

The goal of replica placement is to avoid putting multiple copies of the same partition in the same failure domain that the system intends to survive. To survive a host failure, replicas must sit on different hosts. To survive a rack or AZ outage, replicas must be spread at the corresponding rack or AZ level.

A cluster can survive a single-broker failure yet still fail on a rack outage. For instance, three brokers might run on three distinct physical hosts while plugging into a shared switch and shared power feed. A switch or power failure can still disconnect all three brokers.

## 2. How does rack awareness work in Kafka?

### 2.1 Assigning a rack ID to each broker

Each broker declares its rack via the `broker.rack` property. Example of three brokers in three different racks:

```properties
# Broker 1 (KRaft)
node.id=1
broker.rack=rack-a
```

```properties
# Broker 2 (KRaft)
node.id=2
broker.rack=rack-b
```

```properties
# Broker 3 (KRaft)
node.id=3
broker.rack=rack-c
```

In Kafka versions using `node.id`, specify node identifiers according to that version's configuration; the example above focuses on the rack property. Brokers residing in the same physical rack must declare the exact same `broker.rack` value. Each independent rack needs a distinct value.

Rack values are operator-supplied labels. Kafka does not automatically discover which switch a server connects to or which AZ it lives in. If mislabeled, the algorithm may distribute replicas according to an imaginary topology and create a false sense of safety.

### 2.2 Rack-aware replica assignment

When allocating replicas for a partition, rack-aware assignment attempts to place replicas across distinct racks when enough racks and brokers exist. Example for a topic with replication factor 3 and a cluster with three racks, each having at least one eligible broker:

```mermaid
flowchart LR
    P[Partition orders-0] --> R1[Rack A: Broker 1, Replica]
    P --> R2[Rack B: Broker 4, Replica]
    P --> R3[Rack C: Broker 7, Replica]
```

When one rack is lost, the partition can still retain replicas in the remaining racks. Replica placement must also avoid placing two replicas of the same partition on the same broker; rack awareness extends placement decisions to a higher failure-domain tier.

Exact algorithms and how admin tools consume rack metadata can vary by Kafka version. Never assume setting `broker.rack` automatically moves existing partitions. Always verify actual assignments after creating topics or running reassignments.

### 2.3 Rack awareness does not automatically move old replicas

Declaring or changing `broker.rack` supplies topology metadata for future allocations. Existing replicas are not automatically migrated to new racks. If a cluster previously placed replicas poorly, plan partition reassignments to align replicas with the intended failure domains.

Reassignment must be executed under control because it generates replication traffic, consumes disk/network I/O, and can raise broker load. For large changes, split into batches, monitor ISR and under-replicated partitions, and preserve headroom for replication catch-up.

## 3. Choosing which failure domain to encode in `broker.rack`

`broker.rack` is a single value. Choose the most important topology tier across which replicas must be spread.

### 3.1 Using physical rack as the label

If the requirement is surviving a single rack failure within one AZ, use physical rack identifiers such as `dc1-az1-rack-a`, `dc1-az1-rack-b`. Replicas of the same partition will be spread across racks when enough brokers are present.

### 3.2 Using AZ as the label

If the priority requirement is surviving the loss of an AZ, use AZ names as rack values, such as `region-a`, `region-b`, `region-c`. Kafka then treats each AZ as an independent rack at the placement layer.

### 3.3 A single label cannot represent a full hierarchical topology

Suppose there are three AZs, each containing multiple physical racks. If `broker.rack` holds a globally unique rack ID across the region, the algorithm could pick three distinct racks that all happen to sit inside the same AZ. Conversely, if `broker.rack` holds the AZ ID, Kafka can spread replicas across AZs but cannot guarantee they land on different physical racks inside each AZ.

Therefore, identify the target failure domain:

| Fault tolerance goal | What `broker.rack` should represent |
|---|---|
| Loss of one host | Rack or host domain, depending on how hosts are managed |
| Loss of one rack | Physical rack or infrastructure group sharing power/switch |
| Loss of one AZ | Availability zone |
| Simultaneous multi-tier protection (rack and AZ) | Requires multi-tier placement rules/tooling and explicit placement verification; one label cannot express every constraint |

If multi-tier protection is needed, build custom placement rules and validation checks, or use cluster management tooling supporting hierarchical topologies. Do not assume Kafka infers an AZ -> rack -> host hierarchy from a single `broker.rack` string.

## 4. Choosing replication factor relative to rack count

### 4.1 When rack count is greater than or equal to replication factor

With at least RF independent racks and sufficient brokers per rack, you can place one replica of each partition per rack. With RF=3 and three racks, each partition can have one replica on each rack.

| Independent racks | Replication factor | Target placement |
|---:|---:|---|
| 3 | 3 | One replica per rack |
| 4 | 3 | Replicas on 3 of the 4 racks |
| 5 | 3 | Replicas on 3 of the 5 racks |
| 3 | 2 | Two replicas on two different racks |

Count genuinely independent failure domains as labeled, not raw broker count. Having 20 brokers all configured with `broker.rack=rack-a` still counts as a single rack from Kafka's perspective.

### 4.2 When rack count is smaller than replication factor

If RF exceeds the number of racks, at least one rack will hold more than one replica for some partitions. For example, with RF=3 and only two racks, the most balanced layout puts two replicas in rack A and one replica in rack B.

Assuming replicas are spread as evenly as possible across \(D\) failure domains, the maximum number of replicas landing in a single domain is at least:

\[
ReplicasInLargestDomain = \left\lceil \frac{RF}{D} \right\rceil
\]

The remaining replicas after losing the domain with the most replicas is approximately:

\[
SurvivingReplicas = RF - \left\lceil \frac{RF}{D} \right\rceil
\]

This is an estimate assuming even distribution; verify actual assignments because available brokers and topology constraints can skew placement.

Examples:

| Independent racks (D) | RF | Ideal distribution | Surviving replicas when losing the largest rack |
|---:|---:|---|---:|
| 3 | 3 | 1 + 1 + 1 | 2 |
| 2 | 3 | 2 + 1 | 1 |
| 3 | 5 | 2 + 2 + 1 | 3 |
| 2 | 4 | 2 + 2 | 2 |

If RF=3, D=2, and the rack holding two replicas fails, only one replica survives. With `min.insync.replicas=2`, producers using `acks=all` will be unable to continue writing until ISR recovers to threshold. This is why independent rack count must be evaluated alongside RF and min ISR.

## 5. Combining rack awareness with ISR and `acks`

Rack awareness decides where replicas live. ISR and `acks` decide write confirmation criteria when producers send records. The two complement each other.

Example for a critical topic:

```properties
# Producer configuration
acks=all
enable.idempotence=true
```

```properties
# Topic configuration
min.insync.replicas=2
unclean.leader.election.enable=false
```

Replication factor is chosen when creating the topic or planning partition reassignment, for example:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --create --topic orders --partitions 12 --replication-factor 3
```

In a cluster with three independent racks, target placement puts one replica in each rack. If one rack fails, the remaining two replicas can stay in the ISR. Once partition leadership is re-elected and ISR stabilizes, `acks=all` writes can continue because two replicas remain in the ISR, meeting `min.insync.replicas=2`.

Do not assume writes experience zero interruption. When the rack hosting the leader fails, partitions must elect new leaders; during failure detection, election, and metadata refresh, producers may see errors or timeouts. Retries and idempotent producers handle transient failures more safely, though applications still need monitoring and transient error handling.

If two replicas resided in the lost rack, ISR can drop to one. With min ISR equal to 2, Kafka rejects `acks=all` writes. This is protective behavior: the system refuses to accept new records when synchronized copies fall below policy.

### 5.1 Clean leader election

With `unclean.leader.election.enable=false`, Kafka will not elect an out-of-ISR replica as leader just to bring the partition online. This prevents picking a lagging copy and losing newer committed records. If all ISR members become unavailable, the partition stays offline until an eligible replica returns.

Rack awareness lowers the odds of losing all replicas in one rack outage, but it does not replace clean leader election. Both mechanisms solve different parts of durability and availability.

## 6. Design example: three racks and six brokers

Suppose a cluster spans three AZs, with two brokers per AZ:

| Broker | Availability zone | `broker.rack` |
|---|---|---|
| broker-1 | zone-a | zone-a |
| broker-2 | zone-a | zone-a |
| broker-3 | zone-b | zone-b |
| broker-4 | zone-b | zone-b |
| broker-5 | zone-c | zone-c |
| broker-6 | zone-c | zone-c |

Topic `orders` has RF=3. Desired replica assignment for one partition:

| Replica | Broker | Zone |
|---|---|---|
| Leader | broker-1 | zone-a |
| Follower | broker-3 | zone-b |
| Follower | broker-5 | zone-c |

Another partition can select `broker-2`, `broker-4`, and `broker-6` to distribute load. Leader distribution across brokers must be inspected separately; rack-aware replica placement does not automatically mean leader load is perfectly balanced.

```mermaid
flowchart TB
    T[Topic orders, Partition 0, RF=3]
    T --> A[Zone A: broker-1, Leader]
    T --> B[Zone B: broker-3, Follower]
    T --> C[Zone C: broker-5, Follower]
```

If `zone-a` fails, two replicas in `zone-b` and `zone-c` remain. Once an ISR replica is elected as the new leader, the partition can resume operating after failover. If both `zone-a` and `zone-b` fail simultaneously, only one replica survives and writes under min ISR=2 will stop.

## 7. Broker placement and replica placement are coupled decisions

Rack awareness only works if brokers are physically deployed in the intended infrastructure. Operators must verify:

- Every broker runs on its intended host and failure domain.
- `broker.rack` values accurately reflect the target rack or AZ.
- Brokers in the same rack are not accidentally assigned distinct rack IDs.
- Distinct racks do not share the same label.
- Enough brokers exist per rack to support initial placement and reassignments.
- Storage, networking, and power across failure domains are genuinely independent to the required level.

When running Kafka on Kubernetes, you can derive rack IDs from node labels such as `topology.kubernetes.io/zone` or infrastructure-provided rack labels. Ensure broker pods are scheduled with node affinity or topology spread constraints and that `broker.rack` receives the exact value from the host node. A multi-pod StatefulSet does not guarantee pods land across different AZs unless the scheduler enforces topology constraints.

## 8. Topology changes and replica reassignment

### 8.1 When adding a new rack

Adding a new rack or broker does not automatically migrate older replicas onto the new topology. To leverage the new rack, consider partition reassignment. This redistributes replicas to reduce load and improve fault tolerance.

Before reassigning:

1. Confirm new brokers declare the right `broker.rack` and are stably joined to the cluster.
2. Check disk capacity, network headroom, and existing replica counts on target brokers.
3. Generate a reassignment plan for partitions needing adjustment.
4. Execute in batches with an appropriate replication throttle.
5. Monitor ISR, under-replicated partitions, disk/network I/O, and consumer lag.
6. Verify final replica assignments meet failure-domain requirements.

### 8.2 When changing rack IDs

Changing `broker.rack` can cause topology metadata to diverge from how partitions were previously allocated. Depending on version and configuration management, updating broker properties may require updating config files and restarting brokers. More importantly, old replicas do not move automatically just because rack labels changed.

Do not change rack IDs in bulk without a reassignment plan. If two physical racks get merged under one label or one rack gets split arbitrarily, the placement algorithm could place replicas of the same partition into the same physical failure domain even though metadata claims they are separate.

### 8.3 Moving replicas can affect performance

Reassignment creates extra inter-broker traffic that competes with normal produce/fetch workloads. During migration, partitions may temporarily have copying replicas and incomplete ISRs. Set sensible reassignment rate limits, avoid moving too many partitions simultaneously, and schedule migrations during low-traffic windows when possible.

## 9. Verifying rack awareness after creating topics

Do not stop at checking broker configs. Verify actual assignments.

### 9.1 Viewing replicas and ISR

Run the following command to inspect partition leaders, assigned replicas, and ISR:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --describe --topic orders
```

The `Replicas` field lists broker IDs holding replicas of the partition; `Isr` lists broker IDs currently in the ISR; `Leader` identifies the leader broker. Map the broker IDs in the replica list back to the rack IDs configured on those brokers.

### 9.2 Checking placement by rack

For every partition, confirm:

1. Replica broker count equals the intended replication factor.
2. No two replicas of the same partition reside on the same broker.
3. Replicas span the target number of independent racks.
4. ISR has enough healthy replicas to meet `min.insync.replicas`.
5. Leaders and followers are reasonably balanced across brokers so no single broker shoulders excessive leadership or replication traffic.

You can build an automated audit report using `AdminClient` to fetch broker metadata, partitions, and replica assignments, then map broker IDs to racks. Have the report flag partitions with duplicate racks, low ISR counts, offline replicas, or zone constraint violations.

### 9.3 Distinguishing replica assignment from rack-aware reads

Rack-aware replica assignment places partition copies onto brokers in distinct racks. Kafka also offers mechanisms in supported versions to select closer replicas for certain consumer fetches based on client rack info and a replica selector. That addresses read locality, which is distinct from placing replicas for fault tolerance.

Configuring `broker.rack` correctly is part of broker topology, yet it does not mean consumers automatically read from the nearest follower. Configure and verify rack-aware replica selection separately if you want network locality optimization for consumers.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not configuring `broker.rack` | Placement lacks topology data to spread across racks | Assign accurate rack IDs to every broker |
| Giving brokers in the same rack different rack IDs | Kafka believes they belong to independent failure domains | Use one shared label per failure domain |
| Multiple physical racks sharing one label | Kafka cannot tell they are physically independent | Standardize rack IDs to match infrastructure topology |
| RF larger than rack count without checking min ISR | Losing one rack can drop ISR below the write threshold | Calculate surviving replicas for worst-case rack loss |
| Checking only RF without inspecting assignment | Enough replicas exist, yet multiple sit in the same rack | Cross-check broker IDs against rack IDs per partition |
| Assuming changing `broker.rack` moves old replicas | Old replicas remain at previous placements | Plan reassignments and verify afterward |
| Reassigning too many partitions at once | Spikes network/disk load and causes replica lag | Batch moves, throttle replication, and watch ISR |
| Confusing rack awareness with follower reads | Expecting consumers to auto-read from local replicas | Design replica placement and read selection separately |
| Placing KRaft voters and broker replicas in one failure domain | A single domain outage can take down both control and data planes | Distribute controller quorum and data replicas per separate failure models |

## 11. Production design checklist

Before deploying critical topics to production, confirm:

- Whether the target failure domain is host, rack, or AZ.
- Whether enough independent racks exist for the replication factor.
- That every broker has `broker.rack` matching its actual location.
- That each partition's replica assignment spans racks as intended.
- That replication factor, `min.insync.replicas`, `acks`, and unclean leader election align with RPO/RTO.
- That brokers and replicas have sufficient disk/network headroom when a rack fails and traffic shifts to surviving racks.
- That the KRaft controller quorum is distributed across failure domains independently of partition replica plans.
- That reassignment and broker/rack recovery procedures have been rehearsed.
- That dashboards track ISR, under-replicated/offline partitions, leader distribution, and replica placement by rack.

Run failure drills in staging: stop a single broker, then simulate losing an entire rack or zone under safe procedures. Measure failure detection time, leader election, ISR shrink/expand, producer retries, consumer lag, and recovery duration. A design meets requirements only when empirical test results match stated targets.

## Conclusion

Rack awareness enables Kafka to distribute replicas by failure domain using `broker.rack` labels. For a partition to survive a rack outage, replicas must sit on genuinely independent racks; replication factor must be chosen together with rack count, `min.insync.replicas`, and `acks`. If fewer racks exist than RF, one rack may hold multiple replicas and losing that rack can leave the partition without enough ISR to continue writing.

When operating KAFKA, model infrastructure topology first, assign rack IDs consistently, verify actual assignments, and run controlled reassignments whenever topology changes. Also separate replica placement from KRaft controller quorum placement and rack-aware read selection. These practices ensure replication protects against the real failure domains your system must survive, rather than merely increasing copy counts on paper.
