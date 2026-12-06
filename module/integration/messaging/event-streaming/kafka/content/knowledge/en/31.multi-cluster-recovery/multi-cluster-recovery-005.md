# Target Topic Naming, Data Filtering, and Replication Loop Prevention

When replicating data across multiple Kafka clusters, the same topic name can exist independently in multiple places. Without distinguishing original topics from mirrored topics, data from two clusters can semantically overwrite each other, be duplicated repeatedly, or cycle endlessly across clusters. A multi-cluster design must clearly specify **target cluster topic names, the scope of topics permitted for replication, and how to identify data that has already traversed a replication flow**.

Kafka MirrorMaker 2 (MM2) performs geo-replication through Kafka Connect source/connector tasks. MM2 can copy records, topic configurations, consumer group checkpoints/offsets, and ACLs as configured. Cross-cluster replication differs from partition replication factor within a single cluster: MM2 establishes a consume flow from the source and produces to the target, with its own latency and independent offsets.

## 1. Why Do We Need a Target Topic Naming Convention?

Suppose two clusters `west` and `east` both have an `orders` topic:

- `west.orders` contains events created in the West region.
- `east.orders` contains events created in the East region.
- An aggregation cluster receives data from both regions.

If the target only had a single topic named `orders`, data from both sources could mix into the same topic-partition. Consumers would then struggle to determine origin, ownership, ordering, and how to handle concurrent events for the same entity from both regions.

Remote topic names should represent the origin that produced the copy. With the default replication policy, MM2 prepends the source cluster alias before the topic name:

| Source cluster | Source topic | Topic on target |
|---|---|---|
| `west` | `orders` | `west.orders` |
| `east` | `orders` | `east.orders` |
| `west` | `payments.v1` | `west.payments.v1` |

As a result, a local `orders` topic on the target can coexist with `west.orders` and `east.orders`. Consumers choose the right stream based on origin and business policy.

```mermaid
flowchart LR
    subgraph WEST[Cluster west]
        W[orders]
    end
    subgraph EAST[Cluster east]
        E[orders]
    end
    subgraph CENTRAL[Cluster central]
        WR[west.orders]
        ER[east.orders]
        L[orders - local]
    end
    W -->|MM2 west to central| WR
    E -->|MM2 east to central| ER
```

A topic name is part of the contract between producers, consumers, ACLs, schemas, and replay systems. Decide the naming policy before enabling replication; changing the policy later can create new remote topics instead of renaming existing ones.

## 2. `ReplicationPolicy` in MirrorMaker 2

MM2 uses `ReplicationPolicy` to map source topic names to remote topic names on the target. The API has two commonly used implementations:

| Policy | Naming behavior | When to use |
|---|---|---|
| `DefaultReplicationPolicy` | Prepends source cluster alias and separator before topic name | Default choice; helps identify origin and supports multi-cluster topologies |
| `IdentityReplicationPolicy` | Keeps the source topic name unchanged | Use only when the architecture actively manages collisions, ownership, and loops with separate rules |

Default policy example:

```text
source alias = west
source topic = orders
separator = .
remote topic = west.orders
```

You can change the separator:

```properties
replication.policy.class=org.apache.kafka.connect.mirror.DefaultReplicationPolicy
replication.policy.separator=_
```

Remote topics will then take the form `west_orders`. The separator is a naming convention, not an automatically escaped delimiter in regex. If using `.` in regex, escape it as `\.` because an unescaped dot in regex matches any character.

### Role of Policy Methods

`ReplicationPolicy` does more than format remote names. The API also identifies a topic's origin, upstream topic name, and internal topics:

- `formatRemoteTopic(sourceClusterAlias, topic)`: builds the remote name.
- `topicSource(topic)`: returns the source cluster alias if the topic is a remote topic.
- `upstreamTopic(topic)`: returns the topic name on the immediate upstream cluster.
- `originalTopic(topic)`: finds the original topic name across multiple replication hops.
- `isInternalTopic(topic)` and `isMM2InternalTopic(topic)`: identifies internal topics needing special handling.

These detection methods allow MM2 to distinguish local topics from already-mirrored topics. When implementing a custom policy, you must preserve remote and internal topic detection semantics; changing only the formatting string without updating detection logic can break loop prevention or cause internal topics to be replicated.

## 3. Configuring Replication Flows and Target Topic Names

MM2 configures clusters by alias and defines directional flows using `{source}->{target}` syntax.

Active/passive example from `primary` to `dr`:

```properties
clusters=primary,dr

primary.bootstrap.servers=broker-1.primary:9092,broker-2.primary:9092
dr.bootstrap.servers=broker-1.dr:9092,broker-2.dr:9092

replication.policy.class=org.apache.kafka.connect.mirror.DefaultReplicationPolicy
replication.policy.separator=.

primary->dr.enabled=true
primary->dr.topics=orders,orders\..*,payments\..*
```

With this configuration, topics `orders`, `orders.v1`, and `payments.v2` from primary are created on DR with the `primary.` prefix. For example, `orders.v1` becomes `primary.orders.v1`.

Flows are directional. Setting `primary->dr.enabled=true` does not automatically enable the reverse direction. To replicate both ways, you must also declare `dr->primary.enabled=true` and decide explicitly which topics are permitted in each direction.

### Aliases Must Be Stable

The cluster alias appears in remote topic names and MM2 metadata. Therefore:

- Use short, unique, and stable aliases across the entire topology.
- Do not use broker hostnames as cluster identities.
- Do not change aliases arbitrarily when moving MirrorMaker processes or data centers.
- If two sources share the same alias, remote topics can collide and lose origin distinction.

Prefixes lengthen topic names. Verify that names remain within Kafka's topic name length limit after adding the alias and separator, especially when source topics are already near maximum length.

## 4. Filtering Topics with Include and Exclude

MM2 supports topic lists or regular expressions:

- `topics`: selects source topics permitted for replication; default is `.*`.
- `topics.exclude`: excludes topics from the selected set; exclude takes precedence over include.
- `topic.filter.class`: replaces the default filter implementation when more complex logic is needed.

Example replicating only domain topics while excluding retry/DLQ:

```properties
primary->dr.topics=orders\..*,payments\..*,customers
primary->dr.topics.exclude=.*\.retry,.*\.dlq,.*\.test,connect-configs,connect-offsets,connect-status
```

The three Connect names in the example are common ones; replace them with the exact `config.storage.topic`, `offset.storage.topic`, and `status.storage.topic` values of your running workers. If those topics have custom names, exclude their exact actual names.

The regexes here escape `.` to match a literal dot in topic names. Topic `orders.v1` matches `orders\..*`; `ordersXv1` does not match.

MM2 also supports global include/exclude configuration overridden per flow. If multiple flows have different scopes, configure filters explicitly on each flow to avoid accidentally sharing an overly broad filter.

### Namespace Selection Example

Suppose application topics use namespaces `sales`, `billing`, `identity`, while operational topics use namespace `ops`:

```properties
west->central.enabled=true
west->central.topics=sales\..*,billing\..*
west->central.topics.exclude=.*\.retry,.*\.dlq,sales\.sandbox\..*
```

Result:

| Topic on `west` | Result |
|---|---|
| `sales.orders` | Replicated |
| `sales.customers` | Replicated |
| `billing.invoice` | Replicated |
| `sales.orders.retry` | Excluded |
| `sales.orders.dlq` | Excluded |
| `sales.sandbox.events` | Excluded |
| `identity.users` | Does not match include |
| `ops.audit` | Does not match include |

Do not use `topics=.*` in production without reviewing system topics, test data, retry/DLQ, and sensitive data. An explicit allowlist filter prevents accidentally replicating out-of-scope or compliance-restricted data.

## 5. Internal Topics and Special MM2 Flows

Not every topic in a source cluster is a business event requiring mirroring. MM2 uses several topics to manage replication:

| Topic Type | Role | How to Handle |
|---|---|---|
| Heartbeats | Signals that flow/cluster connectivity is alive and path is observable | Let MM2 manage; configure heartbeat replication per monitoring goals |
| Checkpoints | Stores consumer group offset mapping from source to remote topic | Do not treat as business topic; let `MirrorCheckpointConnector` manage |
| Offset-syncs | Maps source offsets to remote offsets | Do not copy manually; let MM2 manage location and replication |
| `__consumer_offsets` | Internal topic of the consumer group coordinator | Do not replicate as a business topic; use MM2 checkpoint/offset translation |
| Kafka Connect internal topics | Stores Connect worker configs, status, and source offsets | Explicitly exclude active Connect topics unless designed otherwise; not all are excluded automatically by MM2 |
| Retry/DLQ topics | Stores failed records and application retry state | Replicate only if DR/replay policy explicitly requires it |

MM2 4.4's default topic filter excludes certain internal names such as `__`-prefixed topics, `.replica` topics, and MM2 internal topics. Connect names such as `connect-configs`, `connect-offsets`, or `connect-status` do not match `__.*`; if `topics=.*`, they may be selected unless explicitly excluded. Actual names depend on the Connect worker's `config.storage.topic`, `offset.storage.topic`, and `status.storage.topic`. However, `heartbeats.replication.enabled` defaults to allowing heartbeat topic replication even when not matched by `topics`; if set to `false`, heartbeats are replicated only when allowed by the topic filter.

Do not add `__.*`, `mm2.*\.internal`, or similar patterns to include just to "copy everything" without understanding the impact. In particular, never copy `__consumer_offsets` directly as a substitute for checkpoint translation: offsets on remote topics do not necessarily equal source offsets because replication is an independent append stream.

## 6. Preventing Replication Loops with DefaultReplicationPolicy

A loop occurs when a record created on cluster A is replicated to B, and that copy is then replicated back to A and continues cycling through other flows. Without origin detection, data can be appended repeatedly, inflating traffic and creating unwanted topics.

With `DefaultReplicationPolicy`, remote topics carry the source cluster alias prefix. MM2 recognizes remote topics to manage the replication path. In a standard active/active configuration, when bidirectional flows are declared in the same MirrorMaker configuration, MM2 can prevent mirroring records back to their origin cluster without needing manual `topics.exclude` rules solely to break loops.

Example:

```properties
clusters=west,east
west.bootstrap.servers=broker-west:9092
east.bootstrap.servers=broker-east:9092

west->east.enabled=true
east->west.enabled=true
```

Suppose `orders` is created at West:

1. West has local topic `orders`.
2. Flow `west->east` creates remote topic `west.orders` on East.
3. Reverse flow `east->west` is not used to bring the `west.orders` copy back as a new copy of itself on West.
4. East can still create local events in its `orders` topic; those events are replicated to West under `east.orders`.

```mermaid
flowchart LR
    subgraph W[Cluster west]
        WL[orders - local]
        WR[east.orders - remote]
    end
    subgraph E[Cluster east]
        EL[orders - local]
        ER[west.orders - remote]
    end
    WL -->|west to east| ER
    EL -->|east to west| WR
    ER -. do not replicate back to source .-> WL
    WR -. do not replicate back to source .-> EL
```

An important condition is that related active/active flows are managed consistently within the same MM2 configuration using a replication policy capable of identifying remote topics. If splitting flows across independent systems, using a custom policy, or using `IdentityReplicationPolicy`, you must design and test loop prevention separately; never assume simply enabling two connectors is loop-free.

## 7. `IdentityReplicationPolicy` and the Risk of Losing Origin Tracking

`IdentityReplicationPolicy` preserves topic names during replication. For example, `orders` in West stays named `orders` in East. This looks convenient for applications since subscriptions need not change, but introduces risks:

- Cannot clearly distinguish local `orders` from `orders` arriving from another cluster by name alone.
- If the target already has a topic of the same name with local data, two streams can contend over the same topic.
- Active/active can mix events created by two regions and obscure ownership.
- Loop prevention and multi-hop origin tracking are no longer supported via default prefixes.
- Replay, failback, or auditing record origin becomes harder.

Choose identity policy only when the architecture has alternative rules isolating topics, ownership, and replication paths. For example, you might use a strict one-way allowlist where only one cluster has write rights to the topic per phase, with no reverse flow enabled for the same topic set. Test failover/failback and record origin before production.

If custom remote naming rules are needed, implement a custom `ReplicationPolicy` with tests covering `formatRemoteTopic`, `topicSource`, `upstreamTopic`, `originalTopic`, and internal topic detection. Do not override only the formatting method while neglecting the remaining methods.

## 8. Multi-Hop and Multi-Cluster Topologies

MM2 can deploy various topologies:

| Topology | Flow | Purpose |
|---|---|---|
| Active/passive | `A->B` | One-way DR; B receives copies from A |
| Active/active | `A->B`, `B->A` | Both regions produce local data and exchange remote topics |
| Fan-in | `A->C`, `B->C`, `D->C` | Aggregate data from multiple regions into one cluster |
| Fan-out | `A->B`, `A->C`, `A->D` | Distribute data from one source to multiple regions |
| Forwarding/multi-hop | `A->B`, `B->C` | Forward data through an intermediate cluster |

Fan-in example:

```mermaid
flowchart LR
    A[Cluster west] -->|west.orders| C[Cluster central]
    B[Cluster east] -->|east.orders| C
    D[Cluster north] -->|north.orders| C
```

With default naming, aliases distinguish identically named topics from different origins. With multi-hop, the MM2 API can resolve upstream and original topics across hops; the remote name at each leg carries the source of the current flow. Align topology and aliases so operators understand origin and avoid accidentally creating cyclic flows across clusters.

Not every topology should use forwarding. Each hop adds replication latency, connectors/tasks, and another place to monitor. If the goal is fan-in, it is usually better to define direct flows from sources to central rather than unnecessary detours.

## 9. Consume Remote, Produce Local

In active/active, a useful rule is that applications **read remote data but write new events to local topics**. For example, an application in East reads `west.orders`, processes at East, and emits new events into East's local `orders`. Flow `east->west` will replicate the new events as `east.orders`.

Benefits:

- Keeps event origin clear.
- Avoids writing directly back into remote topics managed by MM2.
- Simplifies setting separate ACLs for local topics and remote topics.
- Reduces the chance of consumers/producers accidentally creating an echo loop.

However, consume-remote/produce-local does not resolve business conflicts when two regions update the same entity. Kafka MM2 is not a multi-master database and does not automatically merge competing updates. Applications still need per-entity ownership, versions/sequences, conflict resolution, or partitioned write rights.

## 10. Filtering Data by Domain, Environment, and Sensitivity

Topic filters serve as a data control layer. Categorize topics into:

- **Business topics:** events needed in DR or aggregation clusters.
- **Operational topics:** metrics, technical audits, retries, DLQs, and internal streams; replicate only if required.
- **Environment-specific topics:** sandbox, test, temporary replays; usually excluded from production DR.
- **Sensitive topics:** personal data, payments, or secrets; replicate only when legal policies, encryption, and access controls permit.

Allowlist example for DR:

```properties
primary->dr.topics=orders\..*,payments\..*,inventory\..*
primary->dr.topics.exclude=.*\.retry,.*\.dlq,.*\.sandbox\..*,.*\.test
```

Do not rely on topic names as the sole security layer. Combine:

- Source ACLs so MM2 reads only authorized topics.
- Target ACLs so MM2 creates/writes only required remote topics.
- TLS/SASL for connections between MM2 and both clusters.
- Appropriate schema/subject naming policies if using Schema Registry.
- Data retention, encryption at rest, and consumer permissions on the target.
- Audit logs tracking which topics are replicated and who changed filters.

## 11. Deliberate Topic Config and ACL Syncing

MM2 can sync topic configurations and ACLs. Common options:

```properties
sync.topic.configs.enabled=true
sync.topic.acls.enabled=true
```

Syncing does not mean every source setting suits the target. For example, replication factor, `min.insync.replicas`, retention, quotas, cleanup policies, or security principals may differ between clusters. MM2 has `config.properties.exclude` to skip certain properties; defaults exclude properties related to throttling, timestamps, and durability such as `min.insync.replicas` or `unclean.leader.election.enable`.

Decide who owns topic configs on the target:

- If the target is pure DR, most configs can be synced while retaining target-appropriate durability settings.
- If the target runs local workloads, avoid letting MM2 overwrite configs managed independently by operators.
- If ACL principals differ between clusters, use separate mapping/automation instead of blind copying.

## 12. Validating Topic Names and Filters Before Enabling a Flow

Before running MM2, build an expected mapping table:

| Source cluster | Source topic | Include? | Exclude? | Expected target topic |
|---|---|---:|---:|---|
| `primary` | `orders` | Yes | No | `primary.orders` |
| `primary` | `orders.retry` | Yes by broad pattern | Yes | Not replicated |
| `primary` | `payments.v1` | Yes | No | `primary.payments.v1` |
| `primary` | `connect-offsets` | Yes by `.*` | Not auto-excluded by `__.*`; must explicitly exclude if keeping local | `primary.connect-offsets` if included and not excluded |
| `primary` | `__consumer_offsets` | No | Yes by internal filter | Use checkpoint translation, do not copy directly |

Test regexes against an actual topic list before rollout. For topic names with dots, hyphens, or version suffixes, verify both matching and non-matching cases. Excludes should cover retry/DLQ/test if outside DR scope.

After enabling the flow, inspect the target:

```bash
bin/kafka-topics.sh --bootstrap-server broker-dr:9092 --list

bin/kafka-topics.sh --bootstrap-server broker-dr:9092 \
  --describe --topic primary.orders
```

Validate source and target using a set of events with unique `eventId`, key, and timestamp. Do not rely solely on remote topic creation; verify records actually arrive, partition mappings are accurate, and no out-of-filter records appear.

## 13. Verifying Loop Prevention

A loop test should verify both absence of erroneous duplication and valid replication:

1. Create topic `orders` on cluster A.
2. Send a record with `eventId=A-001`.
3. Wait for the record to appear in `A.orders` on B.
4. Wait across multiple refresh/replication cycles; confirm `A-001` does not return to A as a new record.
5. Send local record `eventId=B-001` into topic `orders` on B.
6. Confirm the record appears in `B.orders` on A.
7. Check occurrence counts by event ID, topic name, partition, and timestamp.

For fan-in or multi-hop, generate events from each source and verify origin aliases on every target. Observe metrics long enough to catch slow loops driven by connector refresh intervals, rather than checking only after the initial poll.

### Signals to Monitor

- List of remote topics created on each target.
- Records/bytes replicated per flow.
- Replication latency and source/target partition lag.
- Heartbeat topic and latest heartbeat timestamp.
- Checkpoint/offset-sync progress when migrating consumer groups.
- Task failures/restarts and authorization errors creating/writing topics.
- Duplicate event IDs or records appearing in unintended topics.

If bytes/records grow exponentially or nested topic aliases appear unexpectedly, stop the problematic flow before deleting topics. Preserve metadata, logs, and event IDs to trace the path. Do not delete remote topics while connectors are still running because MM2 can recreate them or continue writing.

## 14. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `IdentityReplicationPolicy` without clear ownership/filters | Local and remote data share names; hard to track origin and loops | Revert to default policy or design a custom policy with origin tracking |
| Duplicate or changing aliases | Remote topic collisions or newly spawned topics | Standardize unique, stable aliases |
| `topics=.*` without proper excludes | Accidentally replicates retry, test, internal, or sensitive topics | Use domain allowlists and explicit excludes |
| Unescaped dot in regex | Overly broad or missed topic matches | Test regexes on real names; use `\.` for literal dots |
| Two MM2 processes targeting the same cluster with different configs | Connector configs can conflict | Synchronize one consistent config across all processes for the target |
| Separate active/active flows with a custom policy not recognizing remote topics | Risk of replication loops | Share unified topology/config or test loop prevention separately |
| Replicating `__consumer_offsets` directly | Target offsets fail to map accurately to remote topics | Use `MirrorCheckpointConnector` and offset translation |
| Uncontrolled topic config sync | Target receives unsuitable durability/retention configs | Use `config.properties.exclude` and manage config ownership |
| Checking only topic existence | Misses missing records, duplicates, or wrong destinations | Audit records by event ID and flow mapping |

## 15. Procedure for Rolling Out New Naming/Filters

1. Inventory topics and identify owners, classification, source clusters, and dependent consumers.
2. Select aliases and `ReplicationPolicy`; document expected remote topic names.
3. Define topology: one-way, active/passive, active/active, fan-in, or multi-hop.
4. Write include/exclude rules per flow; list internal, retry, DLQ, test, and sensitive topics.
5. Verify post-prefix topic names, regex matches, and collisions with existing target topics.
6. Prepare ACLs, topic configs, replication factors, and schema compatibility on the target.
7. Pilot on a canary topic using reconcilable event IDs.
8. Verify remote naming, record counts, partitions, offset mappings, and loop prevention.
9. Expand allowlists domain by domain; monitor replication latency, task errors, and byte rates.
10. When changing policies, build a migration plan for old/new remote topics, consumer subscriptions, and retention; never change aliases or separators mid-flight without migrating applications.

## 16. Multi-Cluster Replication Design Checklist

- [ ] Each cluster has a unique and stable alias.
- [ ] `DefaultReplicationPolicy` is used unless there is a specific reason for another policy.
- [ ] Remote topic names determined for all critical topics.
- [ ] Source-target flows declared explicitly; never assume flows are automatically bidirectional.
- [ ] Include/exclude rules tested against actual topic lists.
- [ ] Explicit decisions made for retry, DLQ, test, internal, and sensitive topics.
- [ ] `__consumer_offsets` is not replicated directly; checkpoint/offset translation is used.
- [ ] Heartbeat, checkpoint, and offset-sync topics are managed by MM2.
- [ ] Active/active uses consistent topology/config and loop testing prior to production.
- [ ] Custom/identity policies have dedicated origin tracking and loop prevention designs.
- [ ] Applications consume remote and produce local when appropriate; per-entity conflict resolution designed separately.
- [ ] Topic config and ACL syncing do not overwrite target-specific policies.
- [ ] Replication latency, task errors, heartbeats, and duplicate event IDs monitored.
- [ ] Migration plan exists before changing naming policies or cluster aliases.

## References

- [Apache Kafka 4.4 Geo-Replication: Cross-Cluster Data Mirroring](https://kafka.apache.org/44/operations/geo-replication-cross-cluster-data-mirroring/)
- [Apache Kafka 4.4 MirrorMaker Configs](https://kafka.apache.org/44/configuration/mirrormaker-configs/)
- [Kafka 4.4 ReplicationPolicy API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/ReplicationPolicy.html)
- [Kafka 4.4 DefaultReplicationPolicy API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/DefaultReplicationPolicy.html)

Naming target topics by origin, filtering topics by domain, and letting the replication policy recognize remote topics are three cooperating layers. `DefaultReplicationPolicy` helps distinguish copies and enables MM2 to avoid replication loops in consistently configured topologies; include/exclude restricts the data transferred; and custom/identity policies demand dedicated origin tracking. By testing topic mappings, event IDs, and bidirectional flows, a multi-cluster system becomes much easier to operate, replay, and recover.
