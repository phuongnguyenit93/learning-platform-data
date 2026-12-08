# Cluster state, master election, and cluster formation conditions in Elasticsearch

## 1. Context: why does Elasticsearch need a coordination mechanism?

In the **Distributed Architecture** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we explore how multiple Elasticsearch processes coordinate into a unified cluster. The module covers indexing and full-text document search, building mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, as well as shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. All of these capabilities rely on a cluster with a consistent coordination state.

Suppose a product search system has three nodes. When an administrator creates an index, a new node joins, or a data node disconnects, all remaining active nodes must agree on questions such as:

- Which indices exist, and what are their mappings?
- Which nodes belong to the cluster?
- Where are primary shards and replica shards allocated?
- Which node is responsible for updating shared coordination information?
- During a network partition, which group of nodes has the authority to decide cluster structure changes?

Elasticsearch solves this through the **cluster state**, an **elected master node**, and voting rules based on **quorum**. Node **discovery** and initializing a new cluster (**bootstrapping**) allow this process to start safely.

After this lesson, you will be able to distinguish cluster state from document data; explain master election, voting-only nodes, and quorum; configure discovery and bootstrapping properly across the cluster lifecycle; analyze node-loss and network-split scenarios; and use REST APIs to inspect the master and cluster status.

## 2. What is cluster state?

**Cluster state** is the coordination data structure that nodes use to agree on how the cluster operates. In a formed cluster, the elected master node maintains the authoritative state and publishes changes to the remaining nodes.

One way to visualize it:

| Information group | Typical contents | Why it is needed |
|---|---|---|
| Cluster identity | Cluster name, cluster UUID, state version | Distinguishes the cluster and tracks update progression |
| Membership | List of nodes, IDs, roles, addresses | Knows which nodes can participate in processing or voting |
| Index metadata | Index names, mappings, index settings | Enables nodes to understand data structure and index behavior |
| Routing table | Status and placement of primary and replica shards | Determines which shards are usable or need recovery |
| Cluster settings | Configurations scoped to the cluster | Coordinates allocation and resource management |
| Coordination metadata | Voting configuration and coordination tracking data | Supports master election and safe state commits |

### 2.1. Cluster state is not the contents of all documents

Cluster state holds **metadata and routing information**, not all documents or Lucene posting lists. Actual documents live inside shards on data nodes. If an index contains millions of products, the cluster state does not need to store the full content of millions of products just to know where the index's shards reside.

When a search query is sent to a node, the coordinating node uses the cluster state to locate the relevant shards. Searching data and computing relevance scores happen on the appropriate shard copies; **the master is not a mandatory pass-through for every search or document write**.

### 2.2. Who creates and distributes cluster state?

Operations such as creating an index, changing mappings, updating certain settings, nodes joining/leaving the cluster, or relocating shards can trigger a cluster state update.

High-level flow:

```mermaid
sequenceDiagram
    participant A as Admin application
    participant M as Elected master
    participant V as Master-eligible voters
    participant D as Remaining nodes
    A->>M: Metadata change request
    M->>M: Compute new cluster state
    M->>V: Publish new state
    M->>D: Publish new state
    V-->>M: Acknowledge receipt of state
    Note over M,V: Quorum reached to commit
    M->>V: Notify state committed
    M->>D: Notify state committed
    V-->>M: Apply and acknowledge
    D-->>M: Apply and acknowledge
```

This is a simplified model: publication consists of a phase to distribute the new state, gather enough acknowledgements to **commit**, and then instruct nodes to **apply** the committed state. Nodes that have received the state but have not been notified of the commit are not yet considered to have applied the new state. If the cluster cannot commit within the publication timeout, the master may step down and trigger a new election.

Subsequent updates are typically sent as **diffs** rather than resending the entire state. A node missing state history, such as after rejoining, may be sent the full state to synchronize. Cluster state has a **version** for updates, and the coordination mechanism uses a **term** to manage master handoffs; you must never assume a node holding an older state has authority to publish new metadata on its own.

### 2.3. Why does cluster state affect performance?

Many indices, many shards, bloated mappings, or constant mapping updates can enlarge metadata and increase the cost of publishing, transmitting, and applying state. Creating batches of indices and changing structures frequently can cause the cluster state task queue to back up. Consequently, the stability of the master, its storage speed, and network latency between master-eligible nodes can affect cluster-wide administrative operations.

**Do not repeatedly poll the full cluster state API for monitoring**: the response can be huge, and its internal structure is not guaranteed to remain stable across versions. Use dedicated APIs such as cluster health, nodes info, CAT master, and pending tasks; only fetch small portions of cluster state when needed for diagnostics.

## 3. Master node, master-eligible node, and voting-only node

Elasticsearch distinguishes a node's configured role from whether that node is currently elected as master:

| Term | Meaning |
|---|---|
| **Master-eligible node** | A node with the `master` role that can participate in coordination and voting. |
| **Elected master node** | The node elected by the required majority to serve as the current master; maintains metadata and cluster coordination decisions. |
| **Voting-only master-eligible node** | A node with `master` and `voting_only` roles; participates in voting but **cannot become the elected master**. |
| **Data node** | A node that holds shards and handles data/search; it may also carry the master role if configured to do so. |
| **Coordinating node** | The role of coordinating requests and merging search results; every node can coordinate requests, even those without shards. |

A normal cluster has **only one elected master at a time**. Not every master-eligible node is the currently elected master.

The elected master is responsible for managing cluster-wide changes, such as membership, index metadata, and shard allocation. Primary shards receive and process data writes on their respective data nodes; **the cluster master is distinct from a primary shard**.

### 3.1. Configuring roles with `node.roles`

A dedicated master node:

```yaml
node.name: master-a
node.roles: [ master ]
```

A node that can vote but cannot be elected master:

```yaml
node.name: voter-c
node.roles: [ master, voting_only ]
```

A dedicated data node:

```yaml
node.name: data-d
node.roles: [ data ]
```

In real configurations, a node can carry multiple roles. The examples above only illustrate individual roles; the cluster as a whole must still have appropriate data roles and any other roles required for the features in use.

Key points to remember:

- Only a node with `master` can additionally carry the `voting_only` role.
- A voting-only node contributes votes to decisions and participates in publication, so it still requires stable networking and storage.
- To tolerate losing one master-eligible node under the standard model, a cluster needs at least **three master-eligible nodes**, of which **at least two are actually eligible to be elected master**.
- Master-eligible nodes also require persistent `path.data` because cluster metadata is stored on disk, even if the node does not have the data role.
- In large clusters, dedicated master nodes are generally recommended so heavy search or ingest workloads do not disrupt coordination.

## 4. How does master election work?

**Master election** is the process by which master-eligible nodes coordinate to choose one node with authority to coordinate the cluster. This occurs when a cluster forms for the first time or when the previous elected master stops working or is no longer considered valid.

Elasticsearch uses a voting-based coordination mechanism; a node cannot declare itself master and be recognized by the cluster without **quorum**.

### 4.1. Quorum is a majority of the voting configuration

The **voting configuration** is the set of nodes whose votes are counted in decisions such as electing a master or committing cluster state. In many cases this set matches the current master-eligible nodes, though not always identically. Elasticsearch can automatically adjust the voting configuration as nodes join or leave the cluster, including optimizing the voting set in certain clusters with an even number of nodes.

Standard decision condition:

```text
Quorum = floor(number of nodes in voting configuration / 2) + 1
```

Examples for defined voting configurations:

| Voters in voting configuration | Minimum votes required | Concurrent voter losses tolerated while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

**Do not derive quorum solely from total node count**: data-only nodes do not vote in master elections. When the number of master-eligible nodes differs from the voting configuration, use the **number of voters in the active configuration** to reason about quorum; the number of data nodes does not directly alter that calculation.

### 4.2. Why does quorum prevent "split brain"?

Suppose there are three voters `A`, `B`, `C`, requiring at least two votes. The network splits into:

```text
Group 1                    Group 2
┌───────────────┐           ┌─────────┐
│ A      B      │           │ C       │
│ 2/3: quorum   │           │ 1/3     │
│ can elect     │           │ lacks   │
│ a master      │           │ quorum  │
└───────────────┘           └─────────┘
```

Only group `A+B` has the majority needed to elect a master and commit new state. Group `C` cannot simultaneously form another valid master. Any two subsets that are both **majorities** of the same voting configuration must overlap; this principle prevents two groups from committing conflicting decisions.

If the network partitions into groups without a majority, some requests may fail or be disrupted; per-shard reads/searches depend further on data state and how the cluster handles connections. **There is no guarantee that all read operations remain functional simply because a data node is alive.**

### 4.3. When the master stops working

1. Nodes detect that connections or health checks to the master have failed.
2. They restart discovery and the election process.
3. A candidate with enough valid votes is elected as the new elected master.
4. The new master resumes managing cluster state and coordinating shard recovery/allocation as needed.

While no master is elected, many metadata operations cannot complete. Elasticsearch may log messages such as `master not discovered yet` or return errors indicating no master has been discovered. Some data requests may also fail; distinguish coordination errors from primary shard unavailability errors.

**Adding replica shards does not add master election votes.** Replicas protect data availability on shards, whereas quorum protects the consistency of coordination decisions.

## 5. Conditions for forming a cluster

You must distinguish three scenarios: **bootstrapping a brand-new cluster**, **a node joining an existing cluster**, and **restarting a node/cluster that already has metadata**.

### 5.1. Discovery: how nodes find each other

When the current master is unknown, Elasticsearch uses **discovery** to find peers capable of coordination. A common starting point is `discovery.seed_hosts`, which lists reachable addresses of master-eligible nodes. Nodes query the peers they find to expand their list of known nodes.

Example:

```yaml
discovery.seed_hosts:
  - master-a.internal.example:9300
  - master-b.internal.example:9300
  - master-c.internal.example:9300
```

`9300` is typically the **transport port** for inter-node Elasticsearch communication; it differs from the **HTTP REST API port**, which is typically `9200`. Actual ports can vary by configuration. If DNS, networking, firewalls, or transport TLS prevent nodes from communicating, they will fail to complete discovery and join as intended.

`discovery.seed_hosts` is only a **starting hint for finding peers**, not a mandatory voter list for every election. Nodes can learn about additional peers via discovery and cluster state.

### 5.2. Bootstrapping: initializing a cluster for the first time

A **brand-new** cluster that has never formed and has no cluster metadata yet needs to establish an **initial voting configuration** to hold its first master election. For self-managed multi-node clusters, this mechanism uses the setting:

```yaml
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

This is a **list of `node.name` values of the master-eligible nodes participating in bootstrapping**, not a list of `host:port` seeds. Names must match `node.name` **exactly**, including whether short names or FQDNs are used.

Crucial rules:

1. Set `cluster.initial_master_nodes` only when **bootstrapping a new cluster for the first time**.
2. Every node configured with this setting during the same bootstrap must use the **exact same list**.
3. Do not set this on nodes without the master role.
4. **Once the cluster has formed successfully, remove this setting from the configuration of all nodes and never set it again for that cluster**, even when adding nodes or restarting the entire cluster.
5. Do not confuse `cluster.initial_master_nodes` with `discovery.seed_hosts`: the former specifies the initial set for the first master election, while the latter helps locate peer addresses.

Leaving `cluster.initial_master_nodes` in place after a cluster already exists increases the risk of misconfiguration and accidentally bootstrapping **a second cluster**. Separately formed clusters cannot be safely merged simply by giving them the same `cluster.name`.

### 5.3. Already-formed cluster: nodes joining or restarting

After bootstrapping, a cluster has its own metadata and **cluster UUID**. Nodes that have joined persist the necessary information on disk. When they restart, they use the saved data to locate and rejoin the **existing cluster**. Brand-new nodes learn coordination details from the active elected master via discovery.

In this state:

- Keep `cluster.name` consistent and configure discovery to reach key nodes.
- Ensure Elasticsearch versions are compatible with the cluster during upgrades/deployments.
- Ensure transport connectivity, TLS/certificate trust if security is enabled, reachable publish addresses, and valid roles.
- Preserve data in `path.data` for nodes that already hold metadata; never wipe data just to force a node to join.
- Do not re-add `cluster.initial_master_nodes`.

The **cluster UUID** distinguishes two separately bootstrapped clusters even if they share the same name. When a node reports a cluster UUID mismatch, investigate the metadata source/data path and formation history; never "fix" it by renaming the cluster or wiping data arbitrarily.

### 5.4. Decision flow diagram

```mermaid
flowchart TD
    Start["Elasticsearch node starts"] --> Prior{"Node belongs to an<br/>already-formed cluster?"}
    Prior -->|Yes| DiscoverExisting["Find existing peers/master<br/>using discovery and saved metadata"]
    Prior -->|No| New{"Bootstrapping a<br/>brand-new cluster?"}
    New -->|Yes| Bootstrap["Use initial_master_nodes<br/>to establish initial voters"]
    New -->|No| DiscoverExisting
    Bootstrap --> Reach{"Found required voters<br/>with quorum?"}
    DiscoverExisting --> Reach
    Reach -->|No| Retry["Continue discovery;<br/>check logs and connectivity"]
    Retry --> Reach
    Reach -->|Yes| Elect["Elect or recognize elected master"]
    Elect --> Join["Validate join conditions<br/>and sync cluster state"]
    Join --> Ready["Cluster/node operates<br/>under committed state"]
```

This diagram only distinguishes the stages. A node **without the master role** does not participate in elections itself; it keeps discovering until it finds an eligible elected master to join.

## 6. Example three-node self-managed configuration

This is an illustrative configuration for **a new lab cluster** of three nodes that are both master-eligible and store data. The addresses use the documentation IP range `192.0.2.0/24` and **must be replaced with real addresses**; the example omits transport TLS, certificates, and OS-level checks required for multi-node deployments.

| Node | `node.name` | `network.host` | Roles in example |
|---|---|---|---|
| A | `master-a` | `192.0.2.11` | `master, data, ingest` |
| B | `master-b` | `192.0.2.12` | `master, data, ingest` |
| C | `master-c` | `192.0.2.13` | `master, data, ingest` |

Example `elasticsearch.yml` for **node A, during initial bootstrap only**:

```yaml
cluster.name: search-lab
node.name: master-a
node.roles: [ master, data, ingest ]
network.host: 192.0.2.11

discovery.seed_hosts:
  - 192.0.2.11:9300
  - 192.0.2.12:9300
  - 192.0.2.13:9300

# ONLY for first-time initialization of a new cluster.
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

On nodes B and C, update `node.name`/`network.host` according to the table; keep `cluster.name`, `discovery.seed_hosts`, and the **exact same** `cluster.initial_master_nodes` during bootstrapping. Every node must be genuinely reachable on the transport port and have compatible security settings.

**Immediately after the cluster forms and has an elected master**, edit the configuration above to **completely remove**:

```yaml
cluster.initial_master_nodes:
  - master-a
  - master-b
  - master-c
```

Keep the rest of the discovery configuration appropriate so nodes can find peers when needed. This is a change to the lab's **configuration file**, not a REST API call modifying cluster state.

When adding data node D to an **existing** cluster, example configuration:

```yaml
cluster.name: search-lab
node.name: data-d
node.roles: [ data ]
network.host: 192.0.2.14
discovery.seed_hosts:
  - 192.0.2.11:9300
  - 192.0.2.12:9300
  - 192.0.2.13:9300
```

Do not declare `cluster.initial_master_nodes` on node D. If the system is managed by Elastic Cloud, ECK, or an orchestration service, use the corresponding deployment configuration mechanism; the `elasticsearch.yml` examples here target **self-managed Elasticsearch**.

## 7. Thought experiments on quorum and node loss

### Scenario A: three master-eligible nodes, one loses connectivity

The cluster has voters `A, B, C`, quorum = 2. `C` loses connectivity, while `A+B` remain up. If the previous master was `C`, `A+B` can elect another master and continue committing new cluster state. When `C` returns, it syncs the authoritative state instead of forcing its stale state onto the cluster.

### Scenario B: only two master-eligible nodes

Quorum = 2, so when one node goes down, the remaining node lacks a majority. Even if many data nodes without the master role remain alive, they **cannot make up for the missing election vote**. Therefore, two master-eligible nodes alone do not provide a single-node fault-tolerant coordination design.

### Scenario C: two nodes eligible to be master, one voting-only node

```text
A = master
B = master
C = master + voting_only
```

All three can be in the voting configuration, quorum = 2. `C` cannot become the elected master, but it can serve as the tie-breaking vote if `A` or `B` loses connectivity. This is one way to achieve coordination fault tolerance with **at least two genuine master candidates**. Node C remains critical to committing cluster state.

### Scenario D: one data node lost, master remains healthy

If the lost node only has the data role and is **not in the voting configuration**, the coordination vote count does not decrease. The master can update the routing table, mark missing shards, and allocate copies when resources permit. Cluster health may turn `yellow` or `red` depending on surviving primaries/replicas, but **cluster health is separate from having master election quorum**.

### Scenario E: shutting down multiple master-eligible nodes for maintenance

Avoid stopping **half or more of the voting configuration** simultaneously. After adding or removing a master-eligible node, the voting configuration can update automatically, but it takes time to update and commit; verify that coordination has stabilized before removing another node. Removing multiple nodes at once requires proper voting configuration planning, and increasing `number_of_replicas` is never a substitute.

## 8. Hands-on observation via REST API

You need appropriate cluster monitoring permissions and a running Elasticsearch endpoint. The requests below use **Kibana Dev Tools Console** syntax; all are read-only requests that do not modify configuration or data.

### 8.1. Identify the cluster and current master

```http
GET /
GET /_cat/master?v
GET /_cat/nodes?v&h=name,ip,node.role,master
```

`GET /` typically returns `cluster_name`, `cluster_uuid`, and version info. `_cat/master` shows the currently elected master node; `_cat/nodes` lets you inspect nodes and the `master` column (usually `*` for the current master). If node names could be confusing, cross-check **node IDs** and actual addresses.

For two nodes connected to the same cluster, the `cluster_uuid` returned by `GET /` must match once the cluster has formed. Two endpoints returning the same `cluster_name` but **different `cluster_uuid` values** indicate you are talking to two separate clusters.

### 8.2. Inspect health and membership

```http
GET /_cluster/health?pretty
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles
```

`_cluster/health` shows `number_of_nodes`, `number_of_data_nodes`, `active_primary_shards`, `unassigned_shards`, and `status`; these are indicators of shard allocation status and **do not directly reflect quorum votes**. The `_nodes` API reveals each node's declared roles, allowing you to distinguish master-eligible, voting-only, and data-only nodes.

### 8.3. Inspect a small slice of cluster state

```http
GET /_cluster/state/version,master_node?filter_path=cluster_uuid,version,master_node
```

The response reports the state version and the ID of the elected master at the time of observation. When metadata administration operations succeed, the version can change; do not rely solely on a version increment to conclude a specific request has finished across all nodes.

When you need to inspect the **voting configuration** for troubleshooting:

```http
GET /_cluster/state/metadata?filter_path=metadata.cluster_coordination.last_committed_config
```

The returned values are the **node IDs** in the last committed voting configuration; cross-reference them with node info to see who holds votes. Internal field names can vary across versions, so use this only for targeted diagnostics. In routine operations, avoid fetching the entire `/_cluster/state`.

### 8.4. Inspect pending tasks and shard allocation

```http
GET /_cluster/pending_tasks
GET /_cat/shards?v&h=index,shard,prirep,state,node
```

`_cluster/pending_tasks` is helpful when index creation, mapping updates, or shard allocation are slow because cluster state tasks are queued. `_cat/shards` helps locate primaries and replicas, though it does not directly explain master election.

Example checklist interpretation:

| Symptom | Possible inference | Next step |
|---|---|---|
| One elected master and sufficient quorum | Cluster has a valid coordination point | Check cluster health, shards, and pending tasks |
| No master discovered | Discovery, election, or quorum issue | Read master-eligible node logs, check voting config and transport network |
| Master present but cluster is `yellow` | Primaries are active, some replicas unassigned | Inspect allocation and replica placement conditions |
| Cluster is `red` | At least one primary shard is unassigned | Check shards, allocation, and available data |
| Many pending tasks | Cluster state updates are queued | Identify task types, metadata size, and master load |

## 9. Diagnosing failure to form a cluster or nodes unable to join

When a new node cannot see the cluster, do not rush to tweak quorum-related settings. Classify the problem by condition:

| Symptom | Possible cause | How to verify |
|---|---|---|
| `master not discovered yet` | Cannot reach enough peers/voters, missing bootstrap config, or network partition | Check `discovery.seed_hosts`, live voter count, and election logs |
| Cannot connect to `host:9300` | Wrong DNS, wrong transport port, firewall/NAT, unreachable publish address | Test direct connectivity and node network/transport settings |
| Node name mismatch during bootstrap | `cluster.initial_master_nodes` differs from `node.name`, e.g., mixing FQDNs and short names | Compare exact names in YAML and startup logs |
| Transport connection rejected | Incompatible TLS/certificate/authorization settings between nodes | Inspect handshake logs, CA, SANs, certificates, and security settings |
| Same `cluster.name` but fails to join | Likely two clusters with different `cluster_uuid` values or unmet join conditions | Compare `GET /` on each endpoint and metadata persisted on nodes |
| Node never joined a cluster but configured as if restarting | Missing valid bootstrap config for a brand-new cluster | Clearly distinguish first-time initialization from joining an existing cluster |
| Lost master after changing multiple nodes | Lost quorum or voting configuration has not finished updating | Check voter list before/after the change, restore enough nodes for quorum |
| Cluster has a master but index creation is very slow | Master overloaded, large cluster state, or backlog | Check `/_cluster/pending_tasks`, master resources, and publication speed |

### Short investigation workflow

1. Read startup/election logs of **every master-eligible node**, noting timestamps and node names.
2. Check `cluster.name`, `node.name`, roles, and version compatibility.
3. Verify `discovery.seed_hosts` points to the right **transport endpoints** with two-way connectivity; do not confuse with HTTP port `9200`.
4. Determine whether the cluster is **bootstrapping for the first time** or **restarting/joining**; only the former should have `cluster.initial_master_nodes`.
5. If the cluster already holds data, inspect the **cluster UUID** and on-disk metadata state; preserve data until the root cause is identified.
6. Identify the voting configuration and how many voters can actually communicate; check whether quorum exists.
7. Once a master is present, use cluster health, shard allocation, and pending tasks to resolve remaining data/metadata issues.

Coordination errors relate to **transport-layer** configuration and communication, whereas errors when sending Query DSL over HTTP may stem from permissions, mappings, or shards. Diagnose at the right layer before making fixes.

## 10. Misconceptions to avoid

| Incorrect claim | Accurate understanding |
|---|---|
| "A node assigned the `master` role is the current master." | The `master` role only means **master-eligible**; the cluster elects **one elected master**. |
| "The cluster has 10 nodes so quorum is 6." | Quorum is computed from the **voting configuration**, not all data/ingest nodes. |
| "Voting-only nodes do not participate in cluster state." | They cannot be elected master, yet they still vote and participate in publication steps requiring quorum. |
| "Having replicas is enough to elect a master." | Shard replicas relate to data, not coordination votes. |
| "`discovery.seed_hosts` is the list of initially elected masters." | It is a list of **peer addresses for discovery**; initial bootstrapping uses `cluster.initial_master_nodes`. |
| "`cluster.initial_master_nodes` must stay forever for restarts." | It must be **removed after initial bootstrap** and never reused for an already-formed cluster. |
| "Sharing `cluster.name` makes two clusters merge automatically." | Each formed cluster has its own **cluster UUID** and cannot be safely merged simply by matching names. |
| "Every search query must pass through the elected master." | Searches are usually coordinated directly between the receiving node and shards; the master handles global metadata. |
| "`green` proves the master cannot be lost." | `green` describes shard allocation at measurement time; quorum resilience and availability still depend on node architecture. |

## 11. Self-check exercises

**Exercise 1.** A cluster has three master-eligible nodes `A`, `B`, `C`, all in the voting configuration. When `A` is disconnected, can `B` and `C` elect a new master?

**Suggested answer:** Yes. Quorum is 2/3; `B+C` form a majority. This assumes B/C are eligible candidates (not both voting-only) and can communicate with each other.

**Exercise 2.** A cluster has one master-eligible node and five data-only nodes. If the master-eligible node stops, can the five data nodes elect a master among themselves?

**Suggested answer:** No. Data-only nodes do not participate in the voting configuration; the cluster must have master-eligible nodes satisfying coordination requirements.

**Exercise 3.** Compare these two settings:

```yaml
discovery.seed_hosts: ["master-a:9300", "master-b:9300", "master-c:9300"]
cluster.initial_master_nodes: ["master-a", "master-b", "master-c"]
```

**Suggested answer:** The first line is a list of **addresses to discover peers**; the second is **node names defining the initial bootstrap voters**. Once the cluster forms successfully, keep discovery but remove initial master nodes.

**Exercise 4.** In an already-formed cluster, `GET /` from two endpoints returns the same `cluster_name` but different `cluster_uuid` values. Are these two nodes in the same cluster?

**Suggested answer:** No. That indicates **two separate clusters**, requiring investigation of how they were bootstrapped and connected; do not force a merge by deleting metadata.

**Exercise 5.** `_cluster/health` reports `yellow`, while `_cat/master` still shows a master. Is this an election issue or a shard allocation issue?

**Suggested answer:** Primarily an **unassigned replica shard** issue. The cluster still has an elected master, so inspect shard allocation and data-holding nodes.

**Exercise 6.** Why can frequent mapping updates across thousands of indices slow down index creation and cluster setting updates?

**Suggested answer:** Those operations modify metadata in the cluster state, which the master must process and publish to other nodes. A large state and long update queue increase coordination latency.

## 12. References

- [Elastic Docs — Discovery and cluster formation](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation): overview of discovery, quorum, election, and cluster state.
- [Elastic Docs — Cluster state](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/cluster-state-overview): cluster state contents and the publication/commit process.
- [Elastic Docs — Voting configurations](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-voting): quorum and configuring voting nodes.
- [Elastic Docs — Bootstrapping a cluster](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-bootstrap-cluster): the rule that `cluster.initial_master_nodes` is for first-time use only.
- [Elastic Docs — Node roles](https://www.elastic.co/docs/deploy-manage/distributed-architecture/clusters-nodes-shards/node-roles): master-eligible, dedicated master, and voting-only nodes.
- [Elastic Docs — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings): discovery and bootstrap parameters.
- [Elastic API — Get the cluster state](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-state): state reading API and caveats for monitoring usage.

Understanding **cluster state** explains why mapping changes, index creation, and shard allocation require consensus. Understanding **master election and quorum** helps you design fault-tolerant clusters without conflicting decisions. Knowing the difference between **discovery**, **initial bootstrap**, and **cluster rejoin** is fundamental to deploying, scaling, and recovering Elasticsearch safely.
