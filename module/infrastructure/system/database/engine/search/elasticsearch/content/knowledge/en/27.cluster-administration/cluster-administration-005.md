# Allocation Awareness and Fault-Domain Replica Placement

## 1. Why Allocate Shards by Failure Domain?

An Elasticsearch cluster can run across multiple servers, racks, or availability zones. If both the primary and replica of the same shard reside in the same infrastructure zone, a failure in that zone can make all copies of that shard inaccessible.

For example, consider an index with one primary and one replica. If both copies sit in the same rack, a power or switch failure in that rack can take both out together. A replica only improves fault tolerance when placed in a failure domain independent from the primary.

**Shard Allocation Awareness** tells Elasticsearch which nodes belong to the same rack, zone, or physical location. Elasticsearch uses this information when allocating and balancing shards to reduce the risk of placing copies of the same shard in the same failure domain.

**Forced Awareness** adds a policy specifying expected location values. When a zone is lost, Elasticsearch can leave replicas unassigned instead of crowding missing copies into the surviving zone. This preserves failure-domain separation and avoids overloading the remaining zone, at the cost of fewer active replicas during the outage.

This lesson belongs to the **Cluster Administration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. Allocation awareness is a key component in designing fault-tolerant distributed clusters.

After this lesson, you will be able to assign custom node attributes for zones/racks, enable awareness, configure forced awareness, understand replica behavior when a zone fails, inspect allocation decisions, and choose deployment approaches suited to self-managed, ECK, or Elastic Cloud.

## 2. Shard Copies and Failure Domains

Each primary shard can have one or more replica shards. Primary and replicas make up the shard copies of the same shard ID.

Example of an index with one primary and one replica:

```text
Index: orders
Shard 0:
  zone-a / node-1: primary
  zone-b / node-3: replica
```

If `zone-a` suffers an outage, the replica in `zone-b` can still be promoted to primary. If both copies were in `zone-a`, a `zone-a` outage could take out both.

A **failure domain** is an infrastructure boundary where a single common failure can affect multiple nodes simultaneously. Common levels:

- **Host**: a physical server or virtual machine host.
- **Rack**: a group of servers sharing power, switches, or rack infrastructure.
- **Availability zone**: an independent infrastructure zone within a cloud region.
- **Region**: a larger geographic area, usually with independent networking and infrastructure.

Awareness can distribute only according to the attributes provided to the cluster. If nodes are mislabeled or physical zones actually share a failure domain, Elasticsearch cannot detect that automatically.

## 3. How Does Allocation Awareness Work?

Allocation awareness uses custom node attributes to group nodes by location. When an awareness attribute is enabled, Elasticsearch tries to distribute shard copies across different values of that attribute.

For example, each node has an attribute:

```text
node-1: zone = zone-a
node-2: zone = zone-a
node-3: zone = zone-b
node-4: zone = zone-b
```

Enable awareness by `zone`:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

If an index has one primary and one replica, Elasticsearch attempts to place the two copies in two different zones when sufficient nodes and other allocation constraints allow.

Awareness is not an algorithm that forces an equal number of shards on each node. It adds a failure-domain constraint to allocation decisions; other rules such as disk watermarks, allocation filtering, shard limits, and data tiers still apply.

## 4. Differences Between Awareness and Forced Awareness

| Criterion | Awareness | Forced awareness |
|---|---|---|
| Configuration | `cluster.routing.allocation.awareness.attributes` | `cluster.routing.allocation.awareness.force.<attribute>.values` |
| Purpose | Spread shard copies across currently present locations | Declare required locations to factor into allocation |
| When a zone is lost | Can move copies to the remaining zone | Can leave some replicas unassigned |
| Priority | Distribute shards across current topology | Preserve declared failure-domain boundaries |
| Risk to weigh | Copies may concentrate in surviving zones after an outage | Active replica count drops while a zone is absent |

Without forced awareness, when a zone is lost, Elasticsearch can by default allocate the lost shard copies onto remaining zones. This restores copy count but can force remaining zones to hold more shards and put copies of the same shard into one zone.

When forced awareness is enabled and all potential zones are declared, Elasticsearch prefers leaving some replicas unassigned while the required zone is missing. Replicas are allocated once nodes in the missing zone return or are added.

No single option fits every workload. Decide based on remaining capacity upon zone loss, fault-tolerance requirements, tolerance for unassigned replicas, and recovery objectives.

## 5. Scope by Deployment Type

How awareness is configured depends on where the cluster runs:

| Deployment type | Usage |
|---|---|
| Self-managed | Configure `node.attr.*` on each node and cluster awareness settings manually. |
| Elastic Cloud Hosted / Elastic Cloud Enterprise | Cannot set arbitrary custom node attributes; the platform manages availability-zone awareness per deployment config. |
| Elastic Cloud on Kubernetes (ECK) before 3.4 | Can manually configure node attributes, shard awareness, and Kubernetes scheduling. |
| ECK 3.4 or later | Prefer the `zoneAwareness` field on NodeSets so the operator configures both pod scheduling and Elasticsearch awareness. |

On Elastic Cloud Hosted and ECE, do not try to apply self-managed instructions for setting `node.attr.zone`. The platform already manages availability-zone distribution at the deployment level.

On ECK 3.4 or later, `zoneAwareness` is recommended because the operator coordinates topology spread constraints, node labels, and Elasticsearch allocation awareness. Enable it consistently across all NodeSets; changing this may trigger a rolling restart across all NodeSets. Manual configuration should be used only when a special topology is needed that the built-in field does not cover.

## 6. Designing Topology Before Configuring

Before enabling awareness, map nodes to actual infrastructure:

| Node | Zone | Rack | Role |
|---|---|---|---|
| es-data-1 | zone-a | rack-a1 | data |
| es-data-2 | zone-a | rack-a2 | data |
| es-data-3 | zone-b | rack-b1 | data |
| es-data-4 | zone-b | rack-b2 | data |

Attributes must reflect real failure domains. For instance, if two VMs run on the same physical host, labeling them in two different racks creates a false sense of safety.

Determine:

- How many independent zones/racks exist?
- How many data nodes and how much storage capacity are in each zone?
- How many replicas does each index have?
- If one zone is lost, do the remaining zones have enough CPU, memory, disk, and network to sustain the workload?
- How many master-eligible nodes exist and how are they distributed?
- Can clients connect across multiple zones or through a fault-tolerant load balancer?

Allocation awareness protects shard copy placement. It does not by itself guarantee the cluster can still elect a master, clients can still connect, or remaining capacity is enough for the workload.

## 7. Assigning Custom Node Attributes

For self-managed clusters, declare attributes individually on each node in `elasticsearch.yml`.

Node in `zone-a`, `rack-a1`:

```yaml
node.name: es-data-1
node.attr.zone: zone-a
node.attr.rack_id: rack-a1
```

Node in `zone-b`, `rack-b1`:

```yaml
node.name: es-data-3
node.attr.zone: zone-b
node.attr.rack_id: rack-b1
```

Command-line flags can be used when starting a node:

```bash
./bin/elasticsearch -Enode.attr.zone=zone-a -Enode.attr.rack_id=rack-a1
```

Nodes in the same location must use the exact same attribute value. Values are case-sensitive and must be consistent; for example, `zone-a` and `Zone-A` are treated as two different values.

If using multiple awareness attributes, declare each attribute on the node. Do not assign fake or random values just to make a node eligible for allocation.

## 8. Enabling Zone Awareness

After nodes have the `zone` attribute, enable awareness at the cluster level:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
```

This setting is dynamic and can be updated via the Cluster Update Settings API without restarting the cluster. Use `persistent` to retain the configuration across restarts.

If you want rack awareness:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "rack_id"
  }
}
```

If both zone and rack need to be considered:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone,rack_id"
  }
}
```

When declaring multiple attributes, Elasticsearch evaluates each attribute independently in allocation decisions. Therefore, design zone and rack values so they accurately reflect topology and do not create conflicting groups.

## 9. Verifying Node Attributes

Use the Nodes Info API to read attributes:

```http
GET /_nodes?filter_path=nodes.*.name,nodes.*.attributes
```

Abbreviated response:

```json
{
  "nodes": {
    "node-id-1": {
      "name": "es-data-1",
      "attributes": {
        "zone": "zone-a",
        "rack_id": "rack-a1"
      }
    },
    "node-id-2": {
      "name": "es-data-3",
      "attributes": {
        "zone": "zone-b",
        "rack_id": "rack-b1"
      }
    }
  }
}
```

Check cluster settings:

```http
GET /_cluster/settings?include_defaults=true&filter_path=*.cluster.routing.allocation.awareness*
```

If a data node lacks `zone`, or an attribute name has a typo, that node does not participate in allocation for that awareness attribute. Check all nodes eligible to hold shards, not just a single representative node.

## 10. Observing Shard Placement Before and After Awareness

Use the CAT Shards API:

```http
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node
```

Example placement before awareness is enabled:

```text
index  shard  prirep  state    node
orders 0      p       STARTED  es-data-1
orders 0      r       STARTED  es-data-2
```

If `es-data-1` and `es-data-2` are both in `zone-a`, primary and replica share the same failure domain.

After awareness takes effect and the cluster has sufficient nodes, placement can become:

```text
index  shard  prirep  state    node
orders 0      p       STARTED  es-data-1
orders 0      r       STARTED  es-data-3
```

Here, the primary is in `zone-a` and the replica is in `zone-b`. Whether a copy is primary or replica does not determine which zone is preferred; the goal is to spread copies across locations.

## 11. Awareness Rebalances Automatically When Adding a Zone

Suppose the cluster initially has only two nodes in `zone-a`. When zone awareness is enabled, Elasticsearch cannot yet split primary and replica across two zones because only one location value exists.

When nodes in `zone-b` are added, Elasticsearch can move shard copies to distribute them between the two zones.

Example:

```text
Initially:
  es-data-1: zone-a
  es-data-2: zone-a

After adding zone-b:
  es-data-1: zone-a
  es-data-2: zone-a
  es-data-3: zone-b
  es-data-4: zone-b
```

With one primary and one replica, Elasticsearch attempts to place one copy in each zone. Movement remains subject to disk watermarks, shard allocation filters, node roles, shard limits, and other deciders.

Do not expect placement changes to finish instantaneously. Monitor recovery and relocation until the cluster reaches the desired state.

## 12. Enabling Forced Awareness

Suppose the awareness attribute is `zone`, and valid zones are `zone-a` and `zone-b`.

Configure forced awareness:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b"
  }
}
```

The forced values list must include every location value that may exist in the topology. If adding `zone-c`, update the forced values list before or during the zone expansion procedure so Elasticsearch accounts for the new zone.

Forced awareness does not create nodes in the missing zone. It only affects allocation decisions when one or more declared location values are absent.

## 13. What Happens When a Zone Is Lost?

Suppose an index has one primary and one replica, with the two copies placed in two different zones:

```text
Before outage:
  zone-a: primary shard 0
  zone-b: replica shard 0
```

If `zone-b` is lost:

- The replica in `zone-b` disappears along with its node.
- The primary in `zone-a` can continue serving.
- Forced awareness does not allow placing that replica into `zone-a` just to meet copy count.
- The replica from `zone-b` remains unassigned until an eligible location returns or can be validly allocated.
- When `zone-b` recovers, Elasticsearch can recover the replica and return the cluster to full copy count.

With awareness without forced values, Elasticsearch can by default allocate the replica into `zone-a`. Copy count is restored faster, but both primary and replica may sit inside `zone-a` while `zone-b` is absent.

## 14. Comparison Example When One Zone Is Lost

| State | Regular awareness | Forced awareness |
|---|---|---|
| Both `zone-a` and `zone-b` healthy | Primary/replica spread across both zones | Primary/replica spread across both zones |
| `zone-b` lost | Replica may be reallocated to `zone-a` | Replica is kept unassigned |
| Active copy count | May return to full count if capacity allows | Reduced while the zone is missing |
| Load on `zone-a` | May increase from receiving extra shard copies | Avoids automatically crowding extra replicas due to `zone-b` loss |
| `zone-b` recovers | May need relocation to redistribute | Replica can be allocated back to `zone-b` |

Forced awareness is a policy decision. If the goal is to maintain full replica count at all costs, regular awareness may fit better. If the goal is to preserve failure-domain separation and avoid piling all copies onto surviving zones, forced awareness fits better.

In both cases, evaluate read/write capability during zone loss, replica recovery time, and remaining zone capacity.

## 15. Zone Count, Replica Count, and Fault Tolerance

The configured number of shard copies per shard is:

```text
number_of_copies = 1 + number_of_replicas
```

An index with one primary and one replica has two copies. With two zones, awareness can spread the two copies across two zones.

Design examples:

| Zones | Replicas | Total copies | Objective |
|---:|---:|---:|---|
| 2 | 0 | 1 | No backup copy. |
| 2 | 1 | 2 | Can place one copy in each zone. |
| 3 | 1 | 2 | Two copies can sit in two different zones; one zone holds no copy. |
| 3 | 2 | 3 | Can distribute copies across all three zones if capacity and rules allow. |

The table describes topological placement possibilities only. It does not mean increasing replicas automatically guarantees fault tolerance if nodes, disk space, or master quorum are lacking.

The number of awareness attribute values affects how Elasticsearch distributes copies across locations. If node counts across locations are uneven or an index has many replicas, some replicas may stay unassigned even though the cluster has nodes. Check copy counts, location counts, node counts, and allocation decisions rather than looking only at total nodes.

If you need to survive the loss of any single zone, it is crucial that every shard retains at least one valid copy when any single zone disappears. With multiple zones, awareness helps spread copies across locations; the required replica count depends on the number of zones and how many zones may be lost concurrently.

## 16. Combining Multiple Awareness Attributes

Multiple attributes can be used to account for multiple failure-domain tiers, for example:

```text
zone-a / rack-a1
zone-a / rack-a2
zone-b / rack-b1
zone-b / rack-b2
```

Enable both:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone,rack_id",
    "cluster.routing.allocation.awareness.force.zone.values": "zone-a,zone-b",
    "cluster.routing.allocation.awareness.force.rack_id.values": "rack-a1,rack-a2,rack-b1,rack-b2"
  }
}
```

Elasticsearch evaluates each attribute separately. Therefore, this setting does not mean it treats zone/rack pairs as a single composite key. Ensure rack values are meaningful cluster-wide and avoid reusing misleading names.

If the main goal is to avoid losing both copies when one zone fails, `zone` is usually the most important awareness attribute. Add rack awareness when topology and copy counts allow deeper distribution.

## 17. Distinguishing Awareness from Allocation Filtering

Awareness is a rule for distributing shard copies across locations. Allocation filtering is a mechanism for restricting or excluding nodes based on attributes.

Example index-level allocation filter:

```http
PUT /orders/_settings
{
  "index.routing.allocation.require.zone": "zone-a"
}
```

This setting requires the index's shards to be allocated only on nodes with `zone=zone-a`. If awareness is simultaneously enabled to spread across `zone-a` and `zone-b`, the two requirements can conflict and leave replicas unassigned.

Do not use allocation filtering to simulate awareness. If the goal is to avoid placing primary and replica in the same zone, use awareness. Use `require`/`include`/`exclude` filters only when you genuinely want to restrict where an index is allowed to reside.

Check index settings before making changes:

```http
GET /orders/_settings?include_defaults=true
```

## 18. same_shard.host and Host-Level Restriction

By default, Elasticsearch never places two copies of the same shard on the same node. However, if multiple Elasticsearch nodes run on the same physical server, two copies can still sit on two different nodes sharing the same host.

Setting:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.same_shard.host": true
  }
}
```

When enabled, Elasticsearch prevents multiple copies of the same shard from being allocated to different nodes that share the same network address/host.

This setting is useful when running multiple nodes per host. It does not replace zone awareness: two different hosts can still sit in the same rack or availability zone.

## 19. Allocation Deciders That Can Affect Outcomes

Awareness is only one of many deciders participating in allocation decisions. A replica may still remain unassigned even when topology is correct.

| Decider or condition | Meaning |
|---|---|
| `awareness` | Restricts distribution according to location values. |
| `same_shard` | Never puts primary and replica of the same shard on the same node. |
| `filter` | Index or cluster allocation filters exclude nodes from candidates. |
| `disk_threshold` | Disk watermarks block a node from receiving more shards. |
| `shards_limit` | Node has reached its shard count limit. |
| `max_retry` | Shard exceeded automatic allocation retry attempts. |
| `throttling` | Recovery or relocation is limited by concurrency. |
| `data_tier` | Node does not belong to a data tier matching the index. |

Do not remove awareness simply because a replica is unallocated. Read the allocation explanation to see which decider returned `NO` or `THROTTLE`.

## 20. Diagnosing with the Cluster Allocation Explain API

When a replica is unassigned, call:

```http
POST /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

The API returns details such as:

- `current_state`: current state of the shard.
- `unassigned_info`: reason the shard became unassigned.
- `can_allocate`: overall conclusion on allocation ability.
- `allocate_explanation`: primary explanation.
- `node_allocation_decisions`: per-node decisions.
- `deciders`: list of deciders with `YES`, `NO`, or `THROTTLE` reasons.

Example of a node rejected by awareness:

```json
{
  "node_name": "es-data-2",
  "node_decision": "no",
  "deciders": [
    {
      "decider": "awareness",
      "decision": "NO",
      "explanation": "node does not satisfy shard allocation awareness"
    }
  ]
}
```

The response above only illustrates structure. Read the actual message from the cluster because specific reasons depend on topology, settings, and version.

The API requires appropriate cluster privileges; API documentation lists `monitor` and `manage`. Apply least privilege appropriate for operators.

## 21. Troubleshooting Procedure When a Replica Is Unassigned

When a replica is not allocated, proceed in order:

1. Check nodes and attributes via `GET /_nodes`.
2. Check awareness and forced values via `GET /_cluster/settings`.
3. Check shard status via `GET /_cat/shards`.
4. Call Allocation Explain for the unassigned shard.
5. Read `NO` and `THROTTLE` deciders.
6. Check whether nodes in the missing zone are actually running.
7. Check disk watermarks, allocation filters, shard limits, and data tiers.
8. Fix the root cause, then let Elasticsearch allocate/recover automatically.
9. Verify the new placement using CAT Shards and cluster health.

If `can_allocate` is `no_valid_shard_copy`, the issue is not just awareness. Elasticsearch cannot find a valid data copy; check the nodes that previously held in-sync copies and restore from snapshot if no good copy remains.

If the shard has exceeded allocation retry attempts, fix the cause first and then use reroute retry. Do not run reroute repeatedly while awareness or capacity conditions still disallow allocation.

## 22. Recovery After a Zone Returns

When a lost zone returns to operation:

- Nodes rejoin the cluster and re-advertise node attributes.
- Elasticsearch re-evaluates shard copies needing allocation.
- Forced awareness allows replicas to be allocated once the required location value is present.
- Replica recovery syncs data from the primary or a valid shard source.
- Rebalancing continues until placement satisfies awareness and allocation rules.

Monitor:

```http
GET /_cluster/health/orders
GET /_cat/recovery/orders?v
GET /_cat/shards/orders?v&h=index,shard,prirep,state,node
```

Do not treat a node having just joined as proof the cluster has fully recovered. Wait for replica recovery to finish, check shard states, and confirm cluster health meets operational targets.

## 23. Best Practices

- **Assign attributes based on real infrastructure**: use independent zones/racks; do not assign arbitrary labels.
- **Set appropriate replicas**: if an index has no replicas, awareness cannot create backup copies.
- **Ensure capacity**: calculate surviving zone capacity when one zone is lost.
- **Choose forced awareness intentionally**: accept unassigned replicas if prioritizing failure-domain separation.
- **Use persistent settings**: manage cluster configuration via APIs and record it in operational procedures.
- **Keep node attributes consistent**: all eligible data nodes must declare accurate locations.
- **Check other deciders**: disk, filters, shard limits, and data tiers can block allocation.
- **Test zone failure in staging**: observe replicas, load, reads/writes, and recovery.
- **Monitor master quorum**: shard awareness does not replace multi-zone master-eligible node design.
- **Keep independent snapshots**: replicas do not replace backups.
- **Use operator-supported configuration**: on ECK 3.4+, prefer `zoneAwareness`; on Cloud Hosted/ECE, let the platform manage availability zones.
- **Document topology and decisions**: store zone/rack diagrams, replica counts, and allocation explain outputs to support audits.

## 24. Common Issues and Resolution

| Symptom | Possible cause | Resolution |
|---|---|---|
| Replica does not separate from primary | Awareness not enabled or wrong node attributes. | Check `node.attr.zone` and cluster awareness settings. |
| All copies sit in one zone after an outage | Forced awareness not enabled, so Elasticsearch reallocated to the surviving zone. | Configure forced values if replicas must stay unassigned when a zone is missing. |
| Replica stays unassigned even though zone has nodes | Missing/wrong attribute, filter, disk watermark, or shard limit. | Run Allocation Explain and fix the decider returning `NO`. |
| A node receives no shards | Node lacks a value for the required awareness attribute. | Add the right node attribute and verify node info. |
| New zone added but shards have not moved | Recovery/rebalance not finished or blocked by another decider. | Monitor CAT recovery, allocation explain, and cluster health. |
| Enabling rack and zone together produces unexpected placement | Attributes are evaluated independently, not as a single unique key pair. | Redesign values and test multi-attribute topology. |
| Allocation filter prevents awareness from being satisfied | Filter permits only one zone while awareness needs multiple locations. | Adjust index-level filters to match actual goals. |
| Multiple nodes on the same host hold copies | `same_shard.host` is false in a multi-node-per-host model. | Consider enabling the setting while still using rack/zone awareness. |
| ECK restarts NodeSets after change | `zoneAwareness` applies cluster-wide configuration. | Enable consistently across NodeSets and schedule a rolling restart. |
| Cannot configure custom attributes on Cloud Hosted | Platform disallows arbitrary user node attributes. | Use Cloud-managed availability-zone configuration. |

## 25. Practice Exercises

**Exercise 1 — Objective.** Why is shard allocation awareness needed?

*Answer:* So Elasticsearch knows which nodes share a failure domain and distributes primaries/replicas across different locations, reducing the risk of losing all copies when one zone fails.

**Exercise 2 — Node attributes.** How should two nodes in the same rack declare `rack_id`?

*Answer:* Both must use the exact same value, for example `node.attr.rack_id: rack-a1`.

**Exercise 3 — Enabling awareness.** Which setting enables zone-based awareness?

*Answer:* `cluster.routing.allocation.awareness.attributes: zone`.

**Exercise 4 — Forced awareness.** A cluster has `zone-a` and `zone-b`. Which setting declares both required locations?

*Answer:* `cluster.routing.allocation.awareness.force.zone.values: zone-a,zone-b`.

**Exercise 5 — Zone loss.** With one primary and one replica, forced awareness enabled, and the zone holding the replica lost, where does the replica go?

*Answer:* The replica may stay unassigned instead of being moved to the remaining zone. It is reallocated when a matching location returns and allocation conditions are met.

**Exercise 6 — Without forced awareness.** When a zone is lost, what can Elasticsearch do with the replica?

*Answer:* By default, it can allocate shard copies to the remaining zone if deciders and capacity permit.

**Exercise 7 — Multiple attributes.** Does `zone,rack_id` mean Elasticsearch treats the pair as a single unique value?

*Answer:* No. Elasticsearch evaluates each awareness attribute independently.

**Exercise 8 — Cloud Hosted.** Can you manually configure custom node attributes on Elastic Cloud Hosted like on self-managed?

*Answer:* No. Hosted/ECE automatically manages availability-zone awareness per deployment configuration.

**Exercise 9 — Diagnosis.** Which API explains why a replica is unassigned?

*Answer:* `POST /_cluster/allocation/explain`, passing the index, shard ID, and `primary: false`.

**Exercise 10 — Limitations.** Does awareness replace replicas, master quorum, or snapshots?

*Answer:* No. Awareness only controls placement; you still need replicas for backup shard copies, master-eligible nodes to maintain cluster coordination, and snapshots for backup/restore.

## 26. References

- [Elastic — Shard allocation awareness](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness): node attributes, awareness, forced awareness, and deployment scope.
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings): awareness settings, forced values, allocation filters, same-shard-host, and rebalancing.
- [Elastic — Node settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/node-settings): custom node attributes.
- [Elastic — Explain the shard allocations API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-allocation-explain): explaining unassigned shards and per-node decisions.
- [Elastic — Troubleshooting allocation with the cluster allocation API](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples): unassigned scenarios, allocation delay, max retry, and no valid shard copy.
- [Elastic — Advanced Elasticsearch node scheduling (ECK)](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s/advanced-elasticsearch-node-scheduling): zone awareness, topology spread constraints, and ECK 3.4+ configuration.
- [Elastic — Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters): requirements for zones, replicas, master-eligible nodes, and fault tolerance.

**Remember:** Awareness helps distribute shard copies across racks or zones. Forced awareness preserves declared failure domains and can leave replicas unassigned when a zone fails instead of crowding copies into surviving regions. Verify node attributes, cluster settings, replica counts, and allocation explain; awareness is just one part of HA design and must go hand in hand with capacity, master quorum, client routing, and snapshots.
