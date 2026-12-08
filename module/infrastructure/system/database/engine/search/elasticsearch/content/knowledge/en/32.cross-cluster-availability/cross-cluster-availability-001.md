# Designing Replicas by Failure Domain and Avoiding Single Points of Failure

An Elasticsearch cluster is truly highly available only when its data, cluster coordination, and application access paths can all withstand anticipated failures. Adding replicas helps protect shards when a node fails, but if both the primary and replica reside in the same rack or the same availability zone, an infrastructure outage can wipe out both copies.

This lesson focuses on high availability for Elasticsearch within the scope of the DATABASE_ENGINE_SEARCH_ELASTICSEARCH module: identifying failure domains, distributing primaries/replicas, configuring shard allocation awareness, placing master-eligible nodes, distributing client traffic, and testing node or full-zone loss. The final part extends to snapshots and cross-cluster replication to handle failures at the data center or region level.

## 1. Availability, redundancy, and disaster recovery

These three concepts are related but address different scenarios:

| Concept | Goal | Example |
|---|---|---|
| Redundancy | Have spare components so one copy can replace a failed one | A primary shard has a replica on another node |
| High availability (HA) | Maintain service availability when one or more components fail | Losing one node or one availability zone while the cluster keeps serving |
| Disaster recovery (DR) | Restore or fail over the service to an independent environment after a major outage | Losing an entire data center or region |

**A replica is not a backup.** An accidental document deletion or faulty update is replicated to the replicas. Replicas provide node fault tolerance and scale search capacity; snapshots restore data to an earlier point in time. When you need to survive an entire data center or region outage, consider an independent DR cluster.

### Failure domain

A failure domain is the scope within which a single infrastructure failure can take multiple components offline at the same time.

| Level | Possible failures | Risk mitigation |
|---|---|---|
| Process | JVM crash, Elasticsearch process stops | Controlled restart, another node takes over shards |
| Host | Server, RAM, power supply, or disk failure | Place shard copies on different hosts |
| Rack | Rack switch, PDU, or uplink failure | Distribute nodes and shards across racks |
| Availability zone | Power, network, or infrastructure outage in one AZ | Place data and master-eligible nodes across multiple AZs |
| Data center/region | Widespread outage, inter-region connectivity loss | Dedicated DR cluster, snapshots, or CCR |

Nodes on two different machines that share the same switch, PDU, or storage array may still belong to the same failure domain. When designing, classify according to physical infrastructure rather than node names alone.

## 2. How do primary shards and replica shards protect data?

Each shard of an index has one primary and may have one or more replicas. Elasticsearch distributes shard copies across eligible nodes. A shard copy is never placed on the same node as another copy of that same shard, but without awareness configured, the primary and replica can still end up on nodes in the same rack or zone.

Example of an index with one primary and one replica:

~~~text
Index: orders
Primary shard 0  -> node-a
Replica shard 0  -> node-b

Primary shard 1  -> node-c
Replica shard 1  -> node-d
~~~

If node-a fails, the replica of shard 0 can be promoted to primary once the cluster confirms the remaining copy is valid. The application continues reading/writing through the new primary after the cluster completes the necessary state transition.

The number of replicas is set at the index level:

~~~http
PUT /orders-000001/_settings
{
  "index": {
    "number_of_replicas": 1
  }
}
~~~

To apply this by default to future indices, declare it in an index template:

~~~http
PUT /_index_template/orders-ha
{
  "index_patterns": ["orders-*"],
  "template": {
    "settings": {
      "number_of_replicas": 1
    }
  }
}
~~~

Check both the index template and the actual index settings. Another template with higher priority can override the expected replica count.

### Choosing the replica count by number of failure domains

The number of shard copies equals:

~~~text
shard_copies = 1 + number_of_replicas
~~~

With three availability zones, you can consider:

| Replicas | Copies | Illustrative distribution | Meaning |
|---:|---:|---|---|
| 0 | 1 | AZ-A | No spare copy; losing the zone hosting the shard can make the shard unavailable |
| 1 | 2 | AZ-A and AZ-B | Two copies in two different zones; survives the failure of either zone hosting a copy |
| 2 | 3 | AZ-A, AZ-B, and AZ-C | One copy in each zone; two copies remain if one zone goes down |

One replica is usually a reasonable starting point to tolerate the loss of a single node or a single zone. Two replicas across three zones place one copy in each zone, increasing search capacity and fault tolerance, but also increasing storage, network traffic, and write overhead. The appropriate replica count depends on data criticality, RTO/RPO requirements, search load, and budget.

When there are more replicas than nodes or zones, Elasticsearch still must obey allocation constraints. Do not increase replicas just to make the health status green; clearly identify which failures must be tolerated and what resources will remain afterward.

## 3. Shard Allocation Awareness by rack or availability zone

Shard allocation awareness tells Elasticsearch which infrastructure location a node belongs to. When the allocator chooses where to place shards, it uses that attribute to spread primary and replica shards across different locations.

For a self-managed cluster, each node needs a node attribute. Example of data nodes across three AZs:

**AZ-A — elasticsearch.yml**

~~~yaml
node.name: es-data-a-01
node.attr.zone: az-a
node.roles: [ data ]
~~~

**AZ-B — elasticsearch.yml**

~~~yaml
node.name: es-data-b-01
node.attr.zone: az-b
node.roles: [ data ]
~~~

**AZ-C — elasticsearch.yml**

~~~yaml
node.name: es-data-c-01
node.attr.zone: az-c
node.roles: [ data ]
~~~

The zone attribute must accurately reflect the node's failure domain. If a node is in AZ-B but is mistakenly assigned `az-a`, Elasticsearch may place two copies of the same shard in the same physical AZ even though they appear separate in configuration.

Once nodes have the attribute, enable awareness at the cluster level:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Multiple attributes can be used, such as `rack_id,zone`, to describe multiple failure domain tiers. In that case, design and verify each attribute separately, avoiding missing or inconsistent values across nodes.

The node attribute configuration above applies to self-managed clusters. Elastic Cloud Hosted and Elastic Cloud Enterprise manage zone awareness through deployment configuration; custom node attributes cannot be set manually in the self-managed way. With ECK, use the operator's zone awareness mechanism if your deployed version supports it, so that Kubernetes scheduling and Elasticsearch shard allocation reflect the same failure domain.

When awareness is enabled, Elasticsearch distributes shard copies based on existing attribute values. If node counts across zones are unbalanced or there are many replicas, some replicas may remain unassigned because the allocator is enforcing distribution limits. Verify the actual state with `/_cat/shards` and allocation explain rather than looking only at node counts.

### Shard distribution illustration

With one primary and one replica, the two copies of each shard are placed in two different zones:

~~~mermaid
flowchart TB
    subgraph A["AZ-A"]
      A1["Data node A1"]
      A2["Primary shard 0"]
    end
    subgraph B["AZ-B"]
      B1["Data node B1"]
      B2["Replica shard 0"]
    end
    subgraph C["AZ-C"]
      C1["Data node C1"]
      C2["Other shards / spare capacity"]
    end
    A2 <-->|"Replication"| B2
~~~

In this example, shard 0 has two copies in AZ-A and AZ-B. AZ-C does not necessarily hold a copy of shard 0 when the index has only one replica. However, if AZ-A or AZ-B goes down, one copy remains. With two replicas, awareness can distribute three copies across all three zones.

## 4. Forced Awareness and behavior when an entire zone is lost

Standard awareness tries to distribute shards across currently available zones. If a zone disappears, Elasticsearch may reallocate the lost replicas into the remaining zones. This restores the active copy count, but can force surviving zones to shoulder additional storage and I/O load.

Forced awareness lets you declare the zones expected to exist. When a zone no longer has any nodes, Elasticsearch can leave replicas unassigned instead of piling all shard copies onto the remaining zones.

Example of a three-zone cluster:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone",
    "cluster.routing.allocation.awareness.force.zone.values": "az-a,az-b,az-c"
  }
}
~~~

Declare the full list of expected zone values. When adding or changing zones, update the list accordingly per your deployment plan.

### Comparison of the two modes

| Scenario | Standard awareness | Forced awareness |
|---|---|---|
| All zones operational | Distributes copies across zones | Distributes copies across zones |
| One zone lost | May allocate lost copies into remaining zones | May keep some replicas unassigned |
| Remaining zone resources | May have to absorb extra copies | Avoids overloading copies beyond plan |
| Post-incident health | Can turn green after reallocation, but loses zone spread | Usually yellow if needed replicas cannot be placed in the expected zone |
| When the zone returns | Rebalances according to awareness | Replicas can be allocated back in that zone |

With forced awareness, a **yellow** state after losing a zone can be an intentional outcome by design. Primaries remain active and some replicas can still serve reads, while replicas that cannot be placed in the proper zone wait for the infrastructure to return. This is a trade-off between preserving copy count in surviving regions and preserving the designed failure domain separation.

Do not confuse yellow with data loss. Inspect each shard: if the primary is still active, the shard still has its primary copy to serve traffic; if a primary is unassigned, that shard cannot serve normally and the cluster may transition to **red**.

Forced awareness does not replace capacity planning. If you want the cluster to maintain sufficient performance after losing a zone, the remaining zones must have enough CPU, RAM, disk, and network headroom. Without sufficient resources, the system may stay operational but suffer reduced throughput, higher search latency, or prolonged recovery.

## 5. Designing master-eligible nodes and quorum

Shard replicas protect data. Master-eligible nodes protect cluster coordination: electing a master, updating cluster state, creating indices, changing mappings, and managing allocation.

Elasticsearch uses a quorum to prevent split brain. A decision is approved only with responses from **more than half** of the nodes in the voting configuration.

~~~text
quorum = floor(voting_nodes / 2) + 1
~~~

With three voting nodes, two votes are required. If one node is lost, the remaining two nodes can still elect a master and update cluster state. If half or more of the nodes in the voting configuration are lost simultaneously, the cluster may lose quorum and cannot continue making master-required decisions.

An HA cluster needs at least three master-eligible nodes, of which at least two must not be voting-only. Elasticsearch adjusts the voting configuration as nodes join or leave the cluster; during maintenance or node removal, wait for the voting configuration update to finish before removing another node.

You can inspect the current voting configuration:

~~~http
GET /_cluster/state?filter_path=metadata.cluster_coordination.last_committed_config
~~~

### Placing master nodes by zone count

**Three zones:** place one master-eligible node in each zone. If one zone goes down, the remaining two nodes can still form a majority. For large clusters, use dedicated master nodes to prevent search/indexing workloads from impacting cluster coordination.

**Two zones:** three master-eligible nodes can be placed with two nodes in zone-A and one node in zone-B. This design tolerates losing zone-B, which holds only one node; it does not tolerate losing zone-A, which holds two nodes, because the remainder lacks a majority. Never place an equal number of master-eligible nodes across two zones if the goal is to maintain quorum after losing either zone.

If you need to tolerate losing either of the two zones, add a voting-only master-eligible node in an independent third failure domain. You then have one master-eligible node in each of the two primary zones and one dedicated tiebreaker in the third zone. The tiebreaker must not receive client traffic and must not be used as a data node.

**More than three zones:** choose three zones to host three master-eligible nodes, typically one node per zone. There is no need to scale the number of master-eligible nodes with the number of data nodes; master nodes handle coordination, and the voting configuration should remain small and stable.

### Three-zone topology example

~~~mermaid
flowchart TB
    subgraph ZA["Availability Zone A"]
      MA["Master-eligible M1"]
      DA["Data nodes A"]
      IA["Ingest nodes A"]
    end
    subgraph ZB["Availability Zone B"]
      MB["Master-eligible M2"]
      DB["Data nodes B"]
      IB["Ingest nodes B"]
    end
    subgraph ZC["Availability Zone C"]
      MC["Master-eligible M3"]
      DC["Data nodes C"]
      IC["Ingest nodes C"]
    end
    MA <-->|"Voting / cluster state"| MB
    MB <-->|"Voting / cluster state"| MC
    MA <-->|"Voting / cluster state"| MC
    DA <-->|"Shard copies"| DB
    DB <-->|"Shard copies"| DC
~~~

Workload-serving roles such as data, ingest, machine learning, and coordinating also need to be distributed across multiple zones if applications depend on them. Having three master nodes but only one ingest node in AZ-A still creates a single point of failure for the ingest path.

## 6. Distributing client traffic and supporting components

A cluster with enough primaries, replicas, and master nodes can still stop serving applications if every request flows through a single endpoint.

### Avoiding a single node as the sole gateway

You can configure the Elasticsearch client with multiple node addresses or use a failover-capable load balancer/reverse proxy. If using dedicated coordinating nodes, deploy multiple nodes and spread them across multiple zones. Never send client requests to dedicated master or voting-only nodes just to reuse available addresses.

Example access diagram:

~~~mermaid
flowchart TB
    APP["Application / Kibana / Logstash"]
    LB["HA Load Balancer"]
    subgraph A["AZ-A"]
      C1["Coordinating / data node A"]
    end
    subgraph B["AZ-B"]
      C2["Coordinating / data node B"]
    end
    subgraph C["AZ-C"]
      C3["Coordinating / data node C"]
    end
    APP --> LB
    LB --> C1
    LB --> C2
    LB --> C3
~~~

The load balancer itself must also be highly available. A single load balancer, single DNS resolver, single NAT gateway, or single firewall can become a SPOF outside Elasticsearch. Use managed services or redundant appliances/instances spanning failure domains; configure health checks to remove unhealthy endpoints and restore them once the node recovers.

### Maintaining redundancy across node roles

| Component | Risk if only one exists | Redundant design |
|---|---|---|
| Master-eligible | Cannot elect a master when the single node is lost | At least three voting members per quorum |
| Data | Shards may lose available copies | Multiple data nodes, primary/replica in different zones |
| Ingest | Pipelines or ingest endpoints stop | Ingest nodes across multiple zones, or let data nodes handle it |
| Coordinating | Clients have no node to accept requests | Multiple coordinating nodes or send to multiple nodes |
| Machine learning/transform | Jobs stop running or slow down when a node is lost | Place nodes and capacity according to feature requirements |
| Load balancer | Requests cannot reach the cluster | Failover-capable endpoint or LB |
| Ingest source/queue | No new data even while Elasticsearch is healthy | Replicate queues, checkpoints, and consumer groups per platform |
| Snapshot repository | Cannot restore from backup | External repository, redundant storage |
| DNS, secrets, certificates | Clients cannot resolve or authenticate | Redundant services and credential lifecycle testing |

If you explicitly declare `node.roles`, list all roles the node needs. Cross-cluster search and cross-cluster replication require `remote_cluster_client`; ingest pipelines require `ingest`. When separating roles, never leave a critical role with only a single node or confined to a single zone.

## 7. Controlling shard availability on writes

By default, a write operation waits only for the primary shard to be active before proceeding. This allows writes to continue in situations where replicas are not yet allocated, though redundancy at write time is lower than configured.

You can require a certain number of shard copies to be active before executing a write:

~~~http
PUT /orders-000001/_doc/order-1001?wait_for_active_shards=all
{
  "order_id": "order-1001",
  "status": "paid",
  "total": 1250000
}
~~~

The value can be `1`, a positive integer not exceeding the total number of copies, or `all`. You can set a default via the index setting `index.write.wait_for_active_shards`, or override it per request.

Understand the limitations of this setting:

- `wait_for_active_shards` checks the number of active copies **before** the write operation begins.
- If copies are missing, the request waits and retries until copies become active or it times out.
- This setting reduces write availability when only one copy remains, but does not guarantee every replica succeeds in writing after the operation has started.
- The `_shards` section in the response indicates how many shard copies succeeded or failed replication.

Using `all` can cause writes to wait or time out while a zone is down and replicas have not yet recovered. This is a trade-off between write availability and requiring active copies before writing. Choose based on business requirements: whether data can tolerate writes with only the primary active or must wait for all copies before proceeding.

## 8. Snapshots and Cross-Cluster Replication for DR

### Snapshots: point-in-time recovery

A snapshot is a cluster backup stored in a repository external to the cluster. Snapshots can restore indices after accidental deletion, hardware failure, or a widespread outage. Store the repository on storage independent of the cluster's data path to avoid having a single failure destroy both live data and backups.

Example workflow:

1. Register a snapshot repository on independent storage.
2. Create a Snapshot Lifecycle Management (SLM) policy for automated backups.
3. Monitor snapshot status and retention.
4. Test restores into another cluster or an isolated environment.
5. Record backup/restore times and recoverable data.

Snapshots are not an instant failover mechanism. Restoring takes time to transfer data and rebuild cluster state. Snapshots also do not automatically back up node configuration files, transient cluster settings, security configuration files, or registered repository definitions. Verify required feature states and cluster settings in your DR plan.

### Cross-cluster replication: independent standby cluster

If you need to tolerate data center or region failures, you can deploy two independent clusters and use Cross-Cluster Replication (CCR):

~~~mermaid
flowchart LR
    APP["Application writing data"]
    subgraph DC1["Data center / Region A"]
      LEADER["Leader index"]
      CA["Cluster A"]
    end
    subgraph DC2["Data center / Region B"]
      FOLLOWER["Follower index (read-only)"]
      CB["Cluster B"]
    end
    APP --> CA
    CA --> LEADER
    LEADER -->|"CCR: replicate operations"| FOLLOWER
    FOLLOWER --> CB
    CLIENT["Client on failover"] --> CB
~~~

CCR uses a leader/follower model. Applications write to the leader index; the follower pulls changes from the leader and stays read-only. This approach fits when connectivity between data centers has higher latency or lower reliability than intra-cluster node networking.

In unidirectional failover, if cluster A goes down:

1. Determine how caught up the follower index in cluster B is.
2. On cluster B, pause following on the follower index.
3. Close the follower index, call unfollow, and then reopen the index to convert it into a writable regular index.
4. Shift ingest and search traffic to cluster B; update clients, Logstash, Beats, or Elastic Agent per the runbook.
5. Verify aliases, index templates, policies, permissions, and applications before opening traffic.
6. When cluster A returns, execute failback per the runbook so cluster A follows the new leader.

Illustrative operation sequence on the follower index:

~~~http
POST /orders/_ccr/pause_follow
POST /orders/_close
POST /orders/_ccr/unfollow
POST /orders/_open
~~~

A follower index does not accept direct writes before promotion. CCR also does not automatically replicate system indices, security settings, ILM/SLM policies, snapshot repository settings, or full cluster configuration. Synchronize these components through appropriate configuration management and snapshots.

Monitor replication lag to understand your actual RPO. If the leader fails before the follower receives all changes, the newest data may be absent from the standby cluster. CCR does not replace snapshots: use both replication for fast failover and snapshots to restore data/feature states.

### Choosing a stretched cluster or multiple clusters?

| Need | Design direction |
|---|---|
| Host/rack fault tolerance | Replicas and rack awareness |
| Single AZ fault tolerance | One multi-AZ cluster, awareness, quorum, and multi-AZ client routing |
| Close data centers, stable network | May consider a single cluster stretched across sites if latency/bandwidth suffice |
| Distant regions or unstable inter-region network | Independent clusters per region, using CCR/CCS as needed |
| Recovering deleted or corrupted data | Independent snapshot repository and restore procedure |

A single cluster stretched across sites depends heavily on low-latency, stable node-to-node connectivity with sufficient bandwidth. If sites are far apart or network links are unreliable, separating into independent clusters connected via CCS/CCR is usually more appropriate.

## 9. Monitoring shard distribution and quorum

After configuration, inspect both overall health and the actual placement of every shard.

### Cluster health

~~~http
GET /_cluster/health?level=shards
~~~

Interpretation:

- **green**: all primary and replica shards are allocated.
- **yellow**: all primaries are active, but some replicas are unassigned.
- **red**: at least one primary shard is unassigned.

After losing a zone with forced awareness enabled, the cluster may intentionally stay in the yellow state. Confirm that primaries remain active, critical shards are still serving, and unassigned replicas match the missing zone. If red, identify the missing primary shard and the allocation reason.

### Inspecting node and shard placement

~~~http
GET /_cat/nodes?v&h=name,ip,node.role,master
GET /_cat/shards?v&h=index,shard,prirep,state,node
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Use these APIs to verify:

- Nodes belong to the right zones per physical infrastructure.
- Primary and replica of the same shard do not reside in the same failure domain.
- Actual replica counts match indices/templates.
- Awareness and forced awareness are enabled with the expected zone values.
- Master nodes still have sufficient quorum.

### Finding why a shard is not allocated

When a replica is unassigned, call allocation explain:

~~~http
POST /_cluster/allocation/explain
{
  "index": "orders-000001",
  "shard": 0,
  "primary": false
}
~~~

The response provides the allocation decision and relevant deciders, such as awareness, disk watermarks, allocation filters, or lack of eligible nodes. Do not automatically increase replicas or disable awareness just to turn the cluster green without understanding the cause.

### Monitoring replication and recovery

Beyond health, monitor:

- Count of initializing, relocating, and unassigned shards.
- Recovery time, remaining bytes to copy, and network throughput.
- Disk usage per node/zone, not just total cluster capacity.
- CPU, heap/GC, indexing pressure, and write/search latency.
- Count of failed or timed-out requests during primary promotion and recovery.
- CCR follower lag and snapshot/SLM status.

After an incident, the cluster may remain operational but with reduced capacity. Rebalancing and recovery create extra disk/network load; remaining capacity must be enough to handle workload while simultaneously restoring redundancy.

## 10. Testing failure scenarios

HA cannot be verified solely by reading configuration files. Run failure drills in a staging environment or during an approved maintenance window, using representative data and traffic.

Before simulating node or zone loss, confirm the cluster is green, every critical index has at least one replica, primaries/replicas are spread across zones, and client traffic has paths to multiple zones. If the baseline is already yellow or has unassigned primaries/replicas, failure drill results will not represent the intended HA topology.

| Scenario | Expected outcome | What to measure |
|---|---|---|
| One data node stops | Replica is promoted if needed; shard remains available | Primary promotion time, request errors, recovery time |
| One AZ is lost | Every shard retains at least one copy in surviving zones; master quorum remains | Health, p95/p99, throughput, disk headroom |
| Master-eligible node stops | Remaining two voting members keep quorum in a three-voting-node cluster | Master election time, cluster state updates |
| One ingest node stops | Ingest traffic shifts to remaining nodes | Queue, throughput, pipeline errors |
| One coordinating node stops | Client retries or LB routes requests to other nodes | Connection failures, request retries, latency |
| Load balancer endpoint fails | Backup endpoint continues receiving traffic | DNS/LB failover time, client reconnect |
| Inter-AZ network partition | Cluster avoids split brain; availability may drop until quorum is clear | Master logs, voting configuration, shard availability |
| Entire data center lost | DR cluster is promoted and clients are rerouted per runbook | RPO, RTO, replication lag, missing configuration |

### Runbook when losing a zone

An incident response procedure should follow a clear order:

1. Confirm the scope of the outage: node, rack, AZ, or inter-region network failure.
2. Verify a master has been elected and the cluster has quorum.
3. Check that primary shards are active or which replicas were promoted.
4. Confirm unassigned shards are indeed replicas held back by forced awareness.
5. Check remaining zones' capacity, disk watermarks, CPU, heap, and network.
6. Verify client traffic has shifted to healthy endpoints.
7. Shed load or throttle background tasks if recovery impacts SLOs.
8. When the zone returns, monitor shard recovery, relocation, and redundancy status until the cluster stabilizes.

Never force-allocate a stale primary or delete data just to turn the cluster green before determining which copy holds the latest data. For primary loss with no valid copy, execute data restoration according to the snapshot/DR policy.

### Defining and testing RTO/RPO

- **RTO (Recovery Time Objective):** maximum acceptable time to restore service after an outage.
- **RPO (Recovery Point Objective):** maximum acceptable amount of data loss, usually expressed in data time.

Intra-cluster replica promotion usually handles node failures faster than snapshot restores, but actual duration depends on failure detection, master election, shard promotion, and client retries. CCR can reduce RTO at the data center level, but RPO depends on replication lag at the moment of outage. Snapshot RPO depends on backup schedule, and RTO depends on data volume to restore.

Set targets based on business requirements and measure them via failure drills; do not infer RTO/RPO from the replica count alone.

## 11. Common design mistakes

- Placing primary and replica on different nodes that are in the same rack or the same AZ.
- Enabling awareness with incorrect or missing node attributes on some data nodes.
- Using forced awareness without declaring all zone values.
- Creating two zones with equal numbers of master-eligible nodes and expecting either zone loss to retain quorum.
- Deploying three master nodes but placing all three in the same AZ.
- Having multiple data nodes but only one ingest node or one coordinating endpoint.
- Using a single load balancer as the sole entry point.
- Increasing replicas without accounting for disk, network, recovery, and write overhead.
- Using `wait_for_active_shards=all` without realizing requests may wait or time out when a zone is lost.
- Confusing yellow from unassigned replicas with red from unassigned primaries.
- Treating replicas as backups and having no independent snapshots.
- Treating CCR as synchronous, failing to monitor lag, and lacking a failover/failback runbook.
- Testing only single-node stops without testing full failure-domain loss or client traffic paths.

## 12. HA design checklist

- [ ] Identify real failure domains: host, rack, AZ, data center, and region.
- [ ] Choose replica count based on zone count, data requirements, and budget.
- [ ] Set `node.attr.zone` accurately on each appropriate node.
- [ ] Enable `cluster.routing.allocation.awareness.attributes`.
- [ ] Decide whether to use forced awareness to preserve capacity for zone recovery.
- [ ] Verify primary/replica placement using `_cat/shards`.
- [ ] Have at least three master-eligible nodes for HA and place them according to quorum/failure domains.
- [ ] Never place more than half of the voting configuration in one zone if you want to survive losing that zone.
- [ ] Distribute ingest, coordinating, and other required roles across multiple zones.
- [ ] Configure clients to use multiple nodes or an HA load balancer.
- [ ] Verify DNS, secrets, certificates, network, and snapshot repository do not create SPOFs.
- [ ] Choose `wait_for_active_shards` based on write availability and redundancy requirements.
- [ ] Maintain external snapshots and regularly test restores.
- [ ] If using CCR, monitor lag and maintain promote/failback runbooks.
- [ ] Test node loss, AZ loss, master loss, endpoint loss, and DR cluster failover.
- [ ] Record measured RTO/RPO, resource headroom, and remaining limitations.

## References

- [Elastic: Design for resilience](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience)
- [Elastic: Resilience in small clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-small-clusters)
- [Elastic: Resilience in larger clusters](https://www.elastic.co/docs/deploy-manage/production-guidance/availability-and-resilience/resilience-in-larger-clusters)
- [Elastic: Shard allocation awareness](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery/shard-allocation-awareness)
- [Elastic: Voting configurations](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting)
- [Elastic: Node roles](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles)
- [Elastic API: Create or update a document](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-index)
- [Elastic: Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic: Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
- [Elastic: Uni-directional disaster recovery](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/uni-directional-disaster-recovery)
- [Elastic: Uni-directional recovery — failover when clusterA is down](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_failover_when_clustera_is_down)
