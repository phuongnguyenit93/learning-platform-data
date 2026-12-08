# Discovery, Initial Bootstrap, and cluster.initial_master_nodes

## 1. What Are Discovery and Cluster Formation?

An Elasticsearch cluster consists of one or more nodes coordinating to store, search, and manage data. When a node starts, it needs to know how to find other nodes, determine which cluster it belongs to, and participate in the master node election process. This sequence of operations is called **discovery and cluster formation**.

The process has two main scenarios:

- **A node that has never joined a cluster:** if creating a new cluster, the master-eligible nodes must perform an initial bootstrap to agree on cluster metadata and form a cluster UUID.
- **A node joining an existing cluster:** the node finds the cluster's master-eligible nodes via seed addresses, then receives the cluster state from the elected master. The new node does not bootstrap another cluster on its own.

There are two settings that are commonly confused:

- **discovery.seed_hosts:** a list of network addresses for a node to begin finding master-eligible nodes and peers.
- **cluster.initial_master_nodes:** an exact list of node names used to define the initial voting configuration when creating a new cluster for the first time.

The two settings serve different purposes. Seed hosts help find the path to peers; initial master nodes specify which nodes have the right to participate in the first bootstrap. Misconfiguration can prevent a node from finding a master, prevent the cluster from electing a master, or accidentally form multiple separate clusters.

This lesson belongs to the **Cluster Administration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects node discovery, transport networking, master-eligible roles, quorum, bootstrap configuration, cluster UUID, node enrollment, restarts, and troubleshooting.

After this lesson, you will be able to:

1. Explain discovery and cluster formation.
2. Distinguish between node discovery, master election, and cluster-state publishing.
3. Distinguish `discovery.seed_hosts` from `cluster.initial_master_nodes`.
4. Choose the right seed host addresses and transport port.
5. Configure bootstrap for a new cluster with one or three master-eligible nodes.
6. Keep `cluster.name` and `node.name` consistent.
7. Understand why initial master node names must match `node.name` exactly.
8. Remove `cluster.initial_master_nodes` after the cluster has formed.
9. Add a node to a running cluster without bootstrapping a new cluster.
10. Distinguish first startup, rolling restart, and full-cluster restart.
11. Understand quorum and the risk of split brain.
12. Check the cluster UUID to confirm nodes belong to the same cluster.
13. Diagnose `master_not_discovered_exception` and node join failures.
14. Build a safe discovery configuration for a production environment.

**Most important rule:** `cluster.initial_master_nodes` is used only for the initial bootstrap of a new cluster. Once the cluster has formed, remove this setting from the configuration of all nodes and never set it again for that cluster, even during a full-cluster restart.

## 2. Steps of Cluster Formation

### 2.1. Workflow

A node must find master-eligible nodes to join a cluster. When it does not yet know the elected master, the node starts the discovery process:

~~~mermaid
flowchart TD
    A["Node starts"] --> B["Read cluster.name and node roles"]
    B --> C["Read seed addresses"]
    C --> D["Probe transport endpoints"]
    D --> E["Identify master-eligible peers"]
    E --> F["Exchange peer list"]
    F --> G{"Cluster already bootstrapped?"}
    G -->|No| H["Initial master election / bootstrap"]
    G -->|Yes| I["Find current elected master"]
    H --> J["Form cluster and cluster UUID"]
    I --> K["Join existing cluster"]
    J --> L["Publish cluster state"]
    K --> L
~~~

This flow is a conceptual model. Actual discovery repeats rounds of probing, exchanging peers, and checking connectivity until the node finds a matching cluster or meets the conditions to bootstrap.

### 2.2. Discovery

Discovery is the process by which a node finds other nodes when it does not know the master. The process can run:

- When an Elasticsearch node has just started.
- When a node loses connection to the elected master.
- When the previous master fails and the cluster needs to elect a new master.
- When a new node wants to join an existing cluster.

The node starts with seed addresses and peers already known from previous cluster participation. The node probes addresses, verifies the remote node, and asks for the list of master-eligible peers that node knows. Exchanging peers allows discovery to propagate to other master-eligible nodes.

Seed hosts are not a fixed membership list and do not mean every address must respond in every discovery round. They are a starting point for finding peers. After a node joins the cluster, the elected master manages cluster membership and cluster state.

### 2.3. Master Election

Master election is the process in which master-eligible nodes agree on one node to serve as the elected master. Only nodes with the `master` role participate in electing a master.

The elected master is responsible for coordinating cluster state, for example:

- Creating or deleting an index.
- Updating mappings and settings.
- Allocating shards.
- Tracking node join/leave events.
- Publishing cluster state to other nodes.

A data node or ingest-only node cannot become the elected master if it does not have the `master` role.

### 2.4. Cluster-State Publishing

After the elected master modifies the cluster state, the master publishes the new state to the nodes in the cluster. These changes must be accepted by voting nodes through the quorum mechanism.

Without a stable elected master, many administrative and indexing operations are affected. Therefore, when a cluster reports master discovery errors, resolve discovery/quorum before investigating higher-layer application errors.

## 3. Node Roles and Master-Eligible Nodes

### 3.1. Master-Eligible Node

A node with the `master` role can participate in master election. A production cluster typically maintains a small, stable group of master-eligible nodes, commonly three dedicated master nodes placed across different failure domains.

Example:

| Node | Roles | Responsibility |
|---|---|---|
| es-master-a | master | Manage cluster state and election |
| es-master-b | master | Standby master-eligible node |
| es-master-c | master | Standby master-eligible node |
| es-data-a | data_hot, data_content | Store shards and serve queries |
| es-data-b | data_hot, data_content | Store shards and serve queries |
| es-ingest-a | ingest | Process ingest pipelines |

This is an example topology. Specific roles must match the workload, tier, and Elasticsearch version.

### 3.2. Dedicated Master Nodes

A dedicated master node runs only the `master` role and does not take on heavy data/ingest workloads. Separating roles helps the elected master handle cluster state and coordination more reliably when data nodes experience high indexing/search load.

Illustrative configuration:

~~~yaml
node.name: es-master-a
node.roles: [ master ]
~~~

Data node:

~~~yaml
node.name: es-data-a
node.roles: [ data_hot, data_content ]
~~~

A node with only data roles is not master-eligible. An ingest-only node is also not master-eligible if it lacks the `master` role.

### 3.3. Number of Master-Eligible Nodes

In a typical production cluster:

- 3 master-eligible nodes: the cluster can usually tolerate one master-eligible node becoming unavailable and still maintain quorum.
- 2 master-eligible nodes: if one node is lost, the remaining node does not have a majority to continue making decisions.
- 1 master-eligible node: no redundancy for master election.

With three master-eligible nodes, quorum is two votes. Do not stop half or more of the nodes in the voting configuration simultaneously if you want the cluster to keep operating.

Do not increase master-eligible nodes arbitrarily. The cluster automatically adjusts the voting configuration when nodes join or leave; topology should be designed and changed through an administrative procedure.

### 3.4. Do Not Confuse Master-Eligible with Elected Master

Master-eligible describes the capability to participate in elections. The elected master is the node that currently won the election and coordinates the cluster state. A cluster can have three master-eligible nodes, but only one elected master at a time.

## 4. discovery.seed_hosts

### 4.1. Purpose

`discovery.seed_hosts` provides addresses of master-eligible nodes so a node can start discovery.

Example:

~~~yaml
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Hostnames can be used:

~~~yaml
discovery.seed_hosts:
  - es-master-a.internal.example
  - es-master-b.internal.example:9300
  - es-master-c.internal.example:9300
~~~

Addresses can be hostnames, IPv4, or IPv6. For IPv6, enclose the address in square brackets when specifying a port, for example `[2001:db8::10]:9300`.

### 4.2. Transport Port

Elasticsearch uses the transport interface for node-to-node communication. The default port is typically 9300 if no other transport port is configured.

Concepts to distinguish:

| Component | Role |
|---|---|
| HTTP port | Client REST API, default usually 9200 |
| Transport port | Node-to-node communication, default usually 9300 |
| discovery.seed_hosts | List of host/port entries to probe |
| transport.publish_address | Address the node advertises for peers to connect to |
| network.host | Node-level bind/network configuration address |

A node can respond to REST API requests over HTTP 9200 and still fail to join the cluster if transport port 9300 is blocked by a firewall or the publish address is unreachable.

### 4.3. Seed Hosts Are Not the Initial Master List

Example:

~~~yaml
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

The list above contains network addresses. It does not mean `node.name` must have those IP values and does not replace `cluster.initial_master_nodes`.

The seed list should be diverse enough that a node can still find the cluster if one seed host is unavailable. It is not necessary to list every data node; typically you list master-eligible nodes.

### 4.4. DNS and Publish Addresses

When a seed host is a hostname, Elasticsearch uses DNS to resolve the address. If a hostname returns multiple IPs, all of them may be used during discovery.

In container/orchestrator environments, ensure:

- DNS returns reachable transport addresses.
- Containers have a route to peers' publish addresses.
- The publish address is not localhost or a private address unroutable from other nodes.
- Firewalls/security groups allow transport communication between nodes.
- TLS certificates/SANs match the hostnames/IPs in use.

Do not use HTTP URLs or paths in seed hosts. A seed host is a `host` or `host:port`.

## 5. cluster.initial_master_nodes

### 5.1. Purpose

`cluster.initial_master_nodes` defines the initial set of master-eligible nodes that have a vote in the very first master election of a new cluster.

Example of a cluster with three dedicated master nodes:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

This is a list of node names, not a list of seed host addresses. Elasticsearch uses this list to create the bootstrap voting configuration for a new cluster.

This setting is only needed for the initial bootstrap. Once the cluster has formed, nodes store metadata/cluster state on their data paths, and new nodes can obtain the information from the elected master.

### 5.2. Node Names Must Match Exactly

Suppose a node is configured with:

~~~yaml
node.name: es-master-a.internal.example
~~~

Then the initial master list must use the exact names:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a.internal.example
  - es-master-b.internal.example
  - es-master-c.internal.example
~~~

If `node.name` is a bare hostname:

~~~yaml
node.name: es-master-a
~~~

Then the list must use `es-master-a`, without adding a DNS suffix.

Do not mix:

- es-master-a
- es-master-a.internal.example

Those two strings are not equal for bootstrap configuration.

If `node.name` is not configured, it defaults to the machine's hostname. Therefore, read the actual `node.name` on each host before writing the initial master list.

### 5.3. The List Must Be Identical Across Configured Nodes

If `cluster.initial_master_nodes` is configured on multiple master-eligible nodes, all of those nodes must have the exact same list.

Correct:

~~~yaml
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

`es-master-a`, `es-master-b`, and `es-master-c` all use the exact list above.

Incorrect:

~~~yaml
# es-master-a
cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
~~~

~~~yaml
# es-master-b
cluster.initial_master_nodes:
  - es-master-b
  - es-master-c
~~~

Inconsistent lists can cause multiple independent clusters to bootstrap. Once two clusters have formed, Elasticsearch has no safe operation to merge them into one cluster.

### 5.4. Do Not Configure on Master-Ineligible Nodes

Data-only or ingest-only nodes must not configure `cluster.initial_master_nodes`.

Example data node:

~~~yaml
node.name: es-data-a
node.roles: [ data_hot, data_content ]
cluster.name: search-prod
discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

This node finds master-eligible peers using seed hosts and joins the already-bootstrapped cluster. Do not add `cluster.initial_master_nodes` to a data node.

### 5.5. Do Not Leave the Setting Present After Bootstrap

Immediately after the cluster has successfully formed for the first time:

1. Verify the cluster has an elected master and a cluster UUID.
2. Verify the master-eligible nodes have joined the same cluster.
3. Remove `cluster.initial_master_nodes` from `elasticsearch.yml` on all nodes.
4. Keep `discovery.seed_hosts` or an appropriate seed provider for subsequent startups.
5. Never put `cluster.initial_master_nodes` back for this cluster.

This is a mandatory rule. If you keep this setting, a future misconfiguration or loss of a data path could cause a node to bootstrap a new cluster alongside the old cluster. The consequences may be unrecoverable without data loss.

### 5.6. Do Not Use When Joining or Restarting

Do not configure `cluster.initial_master_nodes` in the following cases:

- A new node joining an existing cluster.
- A cluster node restarting.
- A rolling restart.
- A full-cluster restart.
- Upgrading a cluster that already has cluster metadata.

Nodes that have already joined a cluster store the necessary information in the data path. When restarting, they use the saved metadata and discovery settings to find the current cluster.

## 6. Bootstrapping a New Cluster with Three Master-Eligible Nodes

### 6.1. Example Topology

Suppose we are creating cluster `search-prod` consisting of:

| Node | IP | node.name | Roles |
|---|---|---|---|
| Master A | 10.10.0.11 | es-master-a | master |
| Master B | 10.10.0.12 | es-master-b | master |
| Master C | 10.10.0.13 | es-master-c | master |
| Data A | 10.10.0.21 | es-data-a | data_hot, data_content |
| Data B | 10.10.0.22 | es-data-b | data_hot, data_content |

All three master nodes share the same `cluster.name` and the same seed list. The initial master list is also identical across all three.

### 6.2. Configuration of es-master-a

~~~yaml
cluster.name: search-prod
node.name: es-master-a
node.roles: [ master ]

network.host: 10.10.0.11
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.3. Configuration of es-master-b

~~~yaml
cluster.name: search-prod
node.name: es-master-b
node.roles: [ master ]

network.host: 10.10.0.12
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.4. Configuration of es-master-c

~~~yaml
cluster.name: search-prod
node.name: es-master-c
node.roles: [ master ]

network.host: 10.10.0.13
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300

cluster.initial_master_nodes:
  - es-master-a
  - es-master-b
  - es-master-c
~~~

### 6.5. Data Node Configuration

~~~yaml
cluster.name: search-prod
node.name: es-data-a
node.roles: [ data_hot, data_content ]

network.host: 10.10.0.21
transport.port: 9300
http.port: 9200

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

The data node does not have `cluster.initial_master_nodes`. It only needs to find the master-eligible nodes to join the cluster.

### 6.6. Startup and Bootstrap

Before starting, confirm:

- All three master nodes have the same `cluster.name`.
- Each node has a unique `node.name`.
- The initial master list is identical on all three.
- Every entry matches `node.name` exactly.
- Seed hosts point to reachable transport endpoints.
- Transport ports are open between nodes.
- Transport TLS configuration is appropriate if security is enabled.
- Node data paths are fresh data paths that do not belong to another cluster.

Start the master-eligible nodes. Once quorum of the initial bootstrap configuration is reached, one node is elected as master and the cluster is formed. Then start the data nodes so they join the cluster.

### 6.7. After the Cluster Has Formed

Check the elected master and cluster health. Then remove `cluster.initial_master_nodes` from the configuration of all three master nodes. Data nodes did not have this setting in the first place.

Keep `discovery.seed_hosts` on all nodes so subsequent restarts or discoveries can find the master-eligible nodes.

Do not keep the initial master list as a permanent membership list. Post-bootstrap membership and voting configuration are managed by the cluster.

## 7. Bootstrapping One Node First and Scaling Out

### 7.1. Simple Approach

You can bootstrap one master-eligible node into a single-node cluster first, then have other master-eligible nodes join.

Example first node:

~~~yaml
cluster.name: search-lab
node.name: es-master-a
node.roles: [ master ]

network.host: 10.20.0.11
transport.port: 9300

discovery.seed_hosts:
  - 10.20.0.11:9300

cluster.initial_master_nodes:
  - es-master-a
~~~

Do not configure `cluster.initial_master_nodes` on the nodes that will join later.

This approach is simple to start with, but the cluster has no fault tolerance for master election until other master-eligible nodes join and the voting configuration is updated.

### 7.2. Adding the Second and Third Master Nodes

The new node has the configuration:

~~~yaml
cluster.name: search-lab
node.name: es-master-b
node.roles: [ master ]

network.host: 10.20.0.12
transport.port: 9300

discovery.seed_hosts:
  - 10.20.0.11:9300
  - 10.20.0.12:9300
  - 10.20.0.13:9300
~~~

Do not add `cluster.initial_master_nodes`. Node `master-b` finds `master-a` via seed hosts and joins the existing cluster.

When adding `master-c`, do the same. Wait for the elected master to update the voting configuration before performing the next topology change.

### 7.3. When to Choose This Approach?

Bootstrapping one node first is suitable for:

- Labs or development.
- Environments that need to install nodes step by step.
- New clusters provisioned via an enrollment workflow.
- Cases where an initial period without HA is acceptable.

For production, design a fault-tolerant bootstrap from the start if possible, and ensure initial master nodes are configured consistently.

## 8. Adding a Node to an Existing Cluster

### 8.1. New Node Configuration

A new node requires:

- `cluster.name` matching the current cluster.
- A unique `node.name`.
- Appropriate `node.roles`.
- `discovery.seed_hosts` pointing to the current master-eligible nodes.
- Working transport network/TLS communication.
- A data path that does not yet contain metadata from another cluster.

Example:

~~~yaml
cluster.name: search-prod
node.name: es-data-c
node.roles: [ data_hot, data_content ]

network.host: 10.10.0.23
transport.port: 9300

discovery.seed_hosts:
  - 10.10.0.11:9300
  - 10.10.0.12:9300
  - 10.10.0.13:9300
~~~

Do not set `cluster.initial_master_nodes`. The joining node receives cluster state from the elected master after being accepted.

### 8.2. Seed List Should Contain Master-Eligible Nodes

A new node should be able to reach multiple seed addresses, avoiding dependence on a single host. If one seed is unavailable, the remaining addresses still allow discovery to proceed.

The seed list does not need to contain every data/ingest node. What matters is being able to reach master-eligible peers.

### 8.3. Verify the Node Joined

Use:

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

Verify that the new node appears, has the correct roles, and the `master` column identifies the elected master.

Check cluster health:

~~~http
GET _cluster/health
~~~

Check node and cluster metadata:

~~~http
GET /
~~~

Do not rely solely on checking the new node's HTTP response. A node can serve local HTTP while still not having joined the cluster.

## 9. cluster.name, Cluster UUID, and Data Path

### 9.1. cluster.name

`cluster.name` logically identifies the cluster. Nodes only form the same cluster when `cluster.name` matches.

Example:

~~~yaml
cluster.name: search-prod
~~~

Use separate names for dev, staging, and production to avoid accidental connections.

`cluster.name` is not the cluster UUID. Two independent clusters can share the same `cluster.name` while still having different cluster UUIDs.

### 9.2. Cluster UUID

The cluster UUID is generated when the cluster bootstraps successfully. `GET /` returns `cluster_name` and `cluster_uuid`.

Abbreviated example response:

~~~json
{
  "name": "es-master-a",
  "cluster_name": "search-prod",
  "cluster_uuid": "a1b2c3d4e5f6-example",
  "version": {
    "number": "9.x"
  }
}
~~~

The UUID value above is illustrative. Check the UUID across nodes to confirm they belong to the same cluster.

If two groups of nodes have bootstrapped separately, they will have different UUIDs. Changing `cluster.name` or `discovery.seed_hosts` does not automatically merge two clusters.

### 9.3. Data Path Stores Cluster Metadata

Elasticsearch stores the metadata needed for a node to recognize the cluster it joined in the data path. Therefore:

- A node restarting with an existing data path looks for its previous cluster.
- A node that already belongs to another cluster cannot simply change its seed list to join a new cluster.
- Deleting the data path is an action that destroys metadata and local shard data.
- Do not delete the data path to try to fix discovery without first confirming cluster state and snapshots.

If a separate cluster is accidentally bootstrapped instead of joining the intended cluster, remediation may require stopping the node, cleaning the data path, and bootstrapping/joining properly again. This operation can cause local data loss; only perform it when confirmed to be a new node/test cluster or when a snapshot restore plan is in place and approved by an administrator.

## 10. Quorum and Voting Configuration

### 10.1. What Is Quorum?

Elasticsearch requires a majority of nodes in the voting configuration to agree in order to elect a master or commit cluster state. With $N$ nodes, quorum is strictly more than half of the votes:

\[
quorum = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Example:

| Voting nodes | Quorum | Nodes that can be unavailable |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

These numbers assume the voting configuration has the exact number of nodes shown in the table and there is no transitional state.

### 10.2. Preventing Split Brain

Quorum prevents two groups of nodes separated by a network partition from independently making conflicting cluster state decisions. A group can only continue if it has a majority in the voting configuration.

Do not manually configure a legacy "minimum master nodes" setting. Modern quorum/voting configuration is managed by Elasticsearch; old settings from earlier versions are not the way to fix discovery.

### 10.3. Voting Configuration Changes with Membership

After a master-eligible node joins or leaves, the elected master may update the voting configuration. This process takes time.

When removing multiple master-eligible nodes, follow the proper node removal instructions and wait for the voting configuration to stabilize before stopping the next node. Do not stop half or more of the voting nodes simultaneously.

### 10.4. Initial Voting Configuration Differs from Running Voting Configuration

`cluster.initial_master_nodes` specifies the bootstrap configuration for the first election. Once the cluster is operating, Elasticsearch manages the voting configuration. Do not reuse the initial setting to change membership or restore quorum.

## 11. Single-Node Discovery and Auto-Bootstrap

### 11.1. Development Mode

When no discovery settings are configured and the node is in development mode, Elasticsearch can automatically bootstrap into a single-node cluster on first start.

Auto-bootstrap is convenient for local runs, but should not be relied on for multi-node production clusters. If seed hosts or initial master nodes are configured, default auto-bootstrap does not take place.

### 11.2. discovery.type: single-node

You can force a node to form a single-node cluster:

~~~yaml
discovery.type: single-node
~~~

In this mode, the node elects itself as master and does not join a cluster with other nodes.

Use this only for labs, local development, or intentionally designed single-node cases. Do not use this setting on a node intended to join a multi-node cluster.

### 11.3. Single-Node Production

A single node can bind transport to an interface outside loopback while still using single-node discovery. Understand bootstrap checks and other production requirements; single-node discovery provides no HA. If the node fails, the cluster has no replacement master node.

## 12. Network and Transport Requirements

### 12.1. Transport Connectivity

Nodes in the same cluster must communicate over the transport layer. With default settings, the transport port is typically 9300.

Check:

- Firewalls allow TCP transport between nodes.
- Security groups/network policies do not block connections.
- Hostnames/DNS resolve properly.
- `transport.publish_address` is reachable from peers.
- Do not bind transport to loopback in a multi-node cluster.
- TLS certificate chain and SANs match.
- Nodes share the same `cluster.name`.

### 12.2. HTTP Connectivity Is Not Enough

You may be able to call:

~~~http
GET http://10.10.0.21:9200/
~~~

and receive a response, but that only proves the HTTP endpoint works. A node can still fail to join the cluster if the transport port is unreachable.

### 12.3. Incorrect Publish Address

In environments with multiple NICs, NAT, containers, or Kubernetes, a node may bind the right interface but advertise the wrong publish address. Peers find the seed node but then fail to connect to its publish address.

Check node info:

~~~http
GET _nodes/transport
~~~

Verify publish/bound addresses on each node. Configure `network.host`, `transport.bind_host`, or `transport.publish_host` only when necessary and according to the actual topology.

### 12.4. Transport TLS

In a cluster with security enabled, transport TLS protects node-to-node communication and authenticates nodes. Nodes must have matching certificate/trust configurations.

Do not disable TLS to work around handshake errors in production. Inspect certificate expiry, CA trust, SAN/hostname, node certificates, and transport SSL configuration across all nodes.

## 13. First Startup, Restart, and Full-Cluster Restart

### 13.1. Comparing Scenarios

| Scenario | cluster.initial_master_nodes | discovery.seed_hosts |
|---|---|---|
| Initial bootstrap of a new cluster | Yes on initial master-eligible nodes per bootstrap plan | Yes to find peers in a multi-node setup |
| New node joining a running cluster | No | Yes |
| Single node restart | No | Yes |
| Rolling restart | No | Yes |
| Full-cluster restart | No | Yes |
| Creating a brand-new cluster after retiring old cluster | Only for new bootstrap after a clear data path/snapshot plan | Yes if multi-node |

### 13.2. Restarting a Single Node

A node that has already joined a cluster has cluster metadata on its data path. On restart:

1. The node reads its existing data path.
2. The node uses discovery seed hosts/known peers to locate the cluster.
3. The node connects to the elected master or master-eligible peers.
4. The node receives cluster state and rejoins.

Do not add `cluster.initial_master_nodes` to "help" a node restart. Doing so creates the risk of bootstrapping a new cluster.

### 13.3. Rolling Restart

During a rolling restart:

- Stop one node in a planned order.
- Maintain sufficient quorum of master-eligible nodes.
- Wait for the node to return and the cluster to stabilize.
- Proceed to the next node only after shard/node health is satisfactory.
- Do not change the initial master list.
- Do not delete data paths.

With three voting nodes, stop only one node at a time to preserve a two-node quorum.

### 13.4. Full-Cluster Restart

When all nodes are stopped and then started again, Elasticsearch can recover the cluster from saved data paths. Do not use `cluster.initial_master_nodes` for a full-cluster restart.

If the cluster cannot recover, investigate data paths, node discovery, quorum, and logs. Do not bootstrap a new cluster over existing data paths or delete metadata just because the cluster starts slowly.

## 14. Enrollment and Deployment Platforms

### 14.1. Enrollment Workflow

Modern Elasticsearch versions can support enrollment tokens and a node reconfiguration tool during self-managed installation. This workflow can automatically configure discovery seed hosts and security for a new node.

When using enrollment:

- Follow the installation guide for the corresponding version.
- Do not mix manual configuration that conflicts with the enrollment flow.
- After adding nodes, verify seed hosts across the cluster.
- Consolidate config so nodes can restart and rejoin.
- Remove `cluster.initial_master_nodes` from config after bootstrap if still present.

### 14.2. ECK, ECE, and Elastic Cloud

Orchestration platforms may manage discovery settings and node lifecycle automatically. Do not apply self-managed configuration directly to resource manifests if a platform controller manages them.

The foundational principles still hold: bootstrap happens only once, the cluster needs quorum, and joining nodes must find the master. However, configuration changes should be performed through the platform's official mechanisms.

## 15. Checking the Cluster After Bootstrap

### 15.1. Check Cluster Identity

~~~http
GET /
~~~

Verify:

- `cluster_name` is correct.
- `cluster_uuid` has a value.
- `version` matches expectations.
- The node is responding for the right cluster.

Call this on each node and compare `cluster_uuid`. Nodes belonging to the same cluster must report the same UUID.

### 15.2. Check Elected Master

~~~http
GET _cat/master?v
~~~

The API returns the current elected master node. If there is no master, inspect logs and the health API instead of continuing with mapping/index changes.

### 15.3. Check Node Membership

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

Verify that the expected nodes have joined and have the right roles.

### 15.4. Check Cluster Health

~~~http
GET _cluster/health?pretty
~~~

The statuses:

- `green`: primary and replica shards are allocated.
- `yellow`: primary shards are allocated, but some replicas are not allocated.
- `red`: at least one primary shard is not allocated.

Cluster health does not replace checking master election. A local node returning HTTP without having joined the cluster does not count as a formed cluster.

### 15.5. Check Cluster Settings and Node Info

~~~http
GET _cluster/settings?include_defaults=true
~~~

~~~http
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.transport
~~~

Check discovery/network configuration in node configuration files or deployment configuration; not every static setting can be read back through the cluster settings API.

## 16. Troubleshooting Discovery and Master Election

### 16.1. master_not_discovered_exception

When there is no elected master, the REST API may return HTTP 503 with `master_not_discovered_exception`.

Logs typically show a message from `ClusterFormationFailureHelper`, for example:

~~~text
master not discovered or elected yet
~~~

Common causes:

- Not enough master-eligible nodes to form quorum.
- Incorrect or inconsistent `cluster.initial_master_nodes`.
- Node names do not match.
- `discovery.seed_hosts` points to wrong host/port.
- Transport port blocked by firewall.
- Unreachable publish address.
- Mismatched `cluster.name`.
- Invalid TLS handshake or certificate.
- Node experiencing long pauses due to GC/VM/resource pressure.

### 16.2. Node Name Mismatch

For example, logs indicate expected node names are:

~~~text
[es-master-a, es-master-b, es-master-c]
~~~

But the discovered node has the name:

~~~text
es-master-a.internal.example
~~~

If `node.name` uses an FQDN, then the initial master list must also use the FQDN. Check the actual configuration and make it consistent before restarting a fresh cluster bootstrap.

### 16.3. Insufficient Quorum

If a cluster has a voting configuration of three nodes, it needs two nodes to continue. If only one node remains, the cluster cannot elect a new master on its own.

Do not try to fix this by setting `cluster.initial_master_nodes` to the one surviving node. That is not how quorum is restored and can create a new cluster with a different UUID.

Locate and restore the previous master-eligible nodes to regain quorum. If quorum cannot be restored, follow disaster recovery procedures based on snapshots and Elastic Support guidance; do not arbitrarily create a new cluster over old data.

### 16.4. Seed Host Unreachable

Check:

- DNS resolution on each node.
- TCP connectivity to the transport port.
- Security group/firewall.
- Transport publish address.
- Routing between subnets.
- IPv6 bracket syntax.
- Transport TLS handshake.

One unreachable seed host does not necessarily break the cluster if other seed addresses are available. However, if all seed hosts are unreachable, the node cannot discover the cluster.

### 16.5. Master Elected but Node Does Not Join

If an elected master is stable but a node fails to join:

- Check logs of the affected node.
- Check master logs.
- Check the node role.
- Check `cluster.name`.
- Check transport TLS and publish address.
- Check whether the node has a data path from another cluster.
- Use the Health API to see which condition the node is missing.

### 16.6. Continuous Master Elections

If logs repeatedly show `elected-as-master` followed by `master node changed`, the master may be unstable.

Check:

- GC pauses.
- CPU saturation.
- Network latency/loss.
- VM pauses and clock discontinuity.
- Disk I/O stalls.
- Transport timeouts.
- Resource pressure on master-eligible nodes.

Collect logs from all master-eligible nodes for at least several minutes, rather than reading only one node. Avoid changing expert discovery/election timeout settings before having evidence.

## 17. REST Lab: Bootstrapping a Three-Node Cluster

The lab below simulates configuring three master-eligible nodes. IP addresses are examples; replace them with reachable transport addresses in your test environment. This is a configuration guide and does not launch a cluster automatically.

### 17.1. Node Table

| Node | Example IP | Name | Role |
|---|---|---|---|
| Master A | 192.168.50.11 | lab-master-a | master |
| Master B | 192.168.50.12 | lab-master-b | master |
| Master C | 192.168.50.13 | lab-master-c | master |
| Data A | 192.168.50.21 | lab-data-a | data_hot, data_content |

### 17.2. Common Configuration for Three Master Nodes

On `lab-master-a`:

~~~yaml
cluster.name: lab-search
node.name: lab-master-a
node.roles: [ master ]
network.host: 192.168.50.11
transport.port: 9300
http.port: 9200
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
cluster.initial_master_nodes:
  - lab-master-a
  - lab-master-b
  - lab-master-c
~~~

On `lab-master-b`, change `node.name` to `lab-master-b` and `network.host` to `192.168.50.12`. Keep the seed list and initial master list unchanged.

On `lab-master-c`, change `node.name` to `lab-master-c` and `network.host` to `192.168.50.13`. Keep the seed list and initial master list unchanged.

In production with security enabled, add TLS transport settings and certificates per the deployment guide. Do not copy a non-TLS lab configuration into production.

### 17.3. Data Node Configuration

~~~yaml
cluster.name: lab-search
node.name: lab-data-a
node.roles: [ data_hot, data_content ]
network.host: 192.168.50.21
transport.port: 9300
http.port: 9200
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
~~~

The data node does not have `cluster.initial_master_nodes`.

### 17.4. Verification After Starting

From a joined node:

~~~http
GET /
~~~

~~~http
GET _cat/nodes?v&h=name,ip,node.role,master
~~~

~~~http
GET _cat/master?v
~~~

~~~http
GET _cluster/health?pretty
~~~

Verify all three master-eligible nodes and the data node are present. The cluster UUID must be identical when calling `GET /` on each node.

### 17.5. Removing the Initial Bootstrap Setting

After the cluster has formed:

1. Open the configuration of each master node.
2. Delete `cluster.initial_master_nodes`.
3. Keep `discovery.seed_hosts`.
4. Confirm no node still has the initial setting configured.
5. Save the configuration so future restarts do not re-bootstrap.

You do not need to restart the cluster just to delete the config line; what matters is that the setting is no longer loaded on the next startup.

### 17.6. Trying to Add a New Node

Configure `lab-data-b`:

~~~yaml
cluster.name: lab-search
node.name: lab-data-b
node.roles: [ data_hot, data_content ]
network.host: 192.168.50.22
transport.port: 9300
discovery.seed_hosts:
  - 192.168.50.11:9300
  - 192.168.50.12:9300
  - 192.168.50.13:9300
~~~

Start the new node and check `_cat/nodes`. Do not add `cluster.initial_master_nodes`.

### 17.7. Trying a Restart

Restart a data node or master node following the maintenance procedure. Keep the existing data path and do not add the initial master list. Verify the node rejoins the same cluster UUID and the elected master remains stable.

Do not try deleting a data path on a cluster with real data to simulate re-bootstrapping.

## 18. Java Integration and Automated Operations

### 18.1. Discovery Is Not Controlled via REST Client

The Java API Client communicates with Elasticsearch over the HTTP API. Discovery and cluster formation are node-level functions configured in `elasticsearch.yml`, environment variables, or the deployment platform.

A Java application should not try to form a cluster by calling a REST API in place of bootstrap configuration.

### 18.2. Health Check from Java

An application can use the Java API Client to check cluster health after nodes are running:

~~~java
ClusterHealthResponse health = client.cluster().health();

String clusterName = health.clusterName();
String status = health.status().jsonValue();
int numberOfNodes = health.numberOfNodes();
~~~

Syntax may vary by Java API Client version. This health check does not replace verifying cluster UUID, node roles, and discovery logs during bootstrap.

### 18.3. Readiness and Liveness

In container orchestration:

- Liveness checks whether the process is still running.
- Readiness checks whether the node is eligible to receive traffic per application policy.
- Cluster health checks shard/cluster status.
- Master election/discovery must be monitored separately via API/logs.

Do not restart containers repeatedly just because the cluster does not yet have quorum in the first few seconds. A restart loop can make bootstrap harder to stabilize.

### 18.4. Infrastructure as Code

Put the following settings in version control or deployment templates:

- `cluster.name`.
- `node.name`.
- `node.roles`.
- `discovery.seed_hosts`.
- `cluster.initial_master_nodes` only in the initial bootstrap configuration.
- Transport/network settings.
- TLS certificates and trust configuration.
- Data path/storage mapping.

After bootstrap, a new config release must remove `cluster.initial_master_nodes`. Subsequent node additions only use `discovery.seed_hosts` and the existing join process.

### 18.5. Change Control

Changing discovery or master roles is a critical infrastructure change. Before deploying:

1. Confirm cluster UUID and cluster name.
2. Confirm the current voting configuration.
3. Confirm how many master-eligible nodes are healthy.
4. Confirm which nodes are being added or removed.
5. Verify transport connectivity/TLS.
6. Plan restarts around quorum.
7. Have a snapshot/restore plan for disaster recovery scenarios.
8. Monitor logs and cluster health after each change.

## 19. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| master_not_discovered_exception | No quorum or discovery failure | Check master nodes, logs, and transport network |
| Node cannot find seed | Wrong seed host, DNS failure, or closed transport port | Check `discovery.seed_hosts` and port 9300 |
| Node finds peer but does not join | Mismatched `cluster.name`, TLS, or data path | Check cluster identity and transport handshake |
| Bootstrap does not complete | Wrong initial master list or lack of quorum | Check the list and node names |
| Cluster forms multiple UUIDs | Nodes bootstrapped with different lists | Stop changes, identify the right cluster, and recover per procedure |
| FQDN/bare hostname mismatch | Initial master list does not match `node.name` | Use the exact `node.name` string |
| Data node forms its own separate cluster | Misconfigured initial master or single-node discovery | Remove wrong config and evaluate data path before joining |
| Restarted node does not join | Data path, seed hosts, or transport network error | Check logs and saved metadata |
| Full restart has no master | Missing quorum or lost data path/metadata | Restore old nodes; do not arbitrarily re-bootstrap |
| HTTP works but cluster does not join | Transport port unreachable | Check TCP 9300 and publish address |
| Continuous master elections | Network, GC, CPU, or VM pause | Analyze logs from multiple nodes and resource metrics |
| TLS handshake failure | Wrong CA, certificate, SAN, or expiry | Check transport TLS on all nodes |
| Node joins then leaves | Node deemed unhealthy or resource issue | Read logs of master and affected node |
| Quorum lost after maintenance | Too many voting nodes stopped | Restore majority before making further changes |
| Single-node discovery prevents other nodes joining | `discovery.type` set to `single-node` | Use only for intentional single-node clusters |

### 19.1. Diagnostic Procedure

1. Call `GET /` on each node and compare `cluster_uuid`.
2. Check `cluster.name` and `node.name`.
3. Check `node.roles` to identify master-eligible nodes.
4. Check `cluster.initial_master_nodes` only during a fresh bootstrap phase.
5. Check `discovery.seed_hosts` and DNS.
6. Check transport port and publish address.
7. Check transport TLS handshake.
8. Check elected master and quorum.
9. Collect logs from all master-eligible nodes for at least five minutes.
10. Check CPU, GC pauses, network, and VM pauses.
11. Do not delete data paths without a recovery plan.
12. If cluster UUIDs already differ, stop and identify the authoritative data source before proceeding.

## 20. Bootstrap and Discovery Checklist

- [ ] Determined whether this is a new cluster or a node joining an existing cluster.
- [ ] `cluster.name` is identical across all nodes.
- [ ] `node.name` is unique and documented.
- [ ] `node.roles` fits the topology.
- [ ] Master-eligible nodes are properly identified.
- [ ] `discovery.seed_hosts` points to reachable transport endpoints.
- [ ] Transport port is open between nodes.
- [ ] Publish address is reachable from peers.
- [ ] Transport TLS is valid if security is enabled.
- [ ] `cluster.initial_master_nodes` appears only in new bootstrap configuration.
- [ ] Initial master list uses exact node names.
- [ ] Initial master list is identical across configured master nodes.
- [ ] Initial master setting is not configured on master-ineligible nodes.
- [ ] Sufficient quorum is available for initial bootstrap.
- [ ] Elected master and cluster UUID have been verified.
- [ ] `cluster.initial_master_nodes` was removed after cluster formation.
- [ ] Joining nodes do not have the initial master setting.
- [ ] Restarts/full restarts do not re-add the initial master setting.
- [ ] Voting configuration is monitored when changing master nodes.
- [ ] A backup/restore plan exists before destructive data path actions.
- [ ] Logs and monitoring are in place to handle discovery failures.

## 21. Self-Check Questions

1. How does discovery differ from master election?
2. Why does a node need transport communication to join a cluster?
3. What type of information does `discovery.seed_hosts` contain?
4. Does `cluster.initial_master_nodes` contain node names or IP addresses?
5. Why do these two settings not replace each other?
6. Why must initial master node names match `node.name` exactly?
7. Why must the initial master list be identical across master nodes?
8. What can happen if each node bootstraps with a different list?
9. Why should `cluster.initial_master_nodes` not be placed on a data-only node?
10. When must `cluster.initial_master_nodes` be removed?
11. Why should this setting not be set when restarting a node?
12. Why should this setting not be set during a full-cluster restart?
13. How does `discovery.type: single-node` affect node joining?
14. How does Cluster UUID differ from `cluster.name`?
15. Why does Elasticsearch not merge two different cluster UUIDs?
16. What is the quorum of three voting nodes?
17. Can a cluster with two master-eligible nodes survive losing one node?
18. If HTTP 9200 works but a node does not join, what needs to be checked?
19. Does an unreachable seed host always break the cluster?
20. How do you verify the elected master and cluster membership?
21. Design a bootstrap for three master nodes and one data node.
22. Design a procedure to add a new node without re-bootstrapping the cluster.
23. Describe how to handle a node that accidentally bootstrapped into a single-node cluster.
24. Why should you not delete the data path to try to fix a discovery error?
25. Plan a rolling restart to preserve quorum.

## 22. Official References

- [Elasticsearch — Discovery and cluster formation](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation): overview of discovery, quorum, voting configuration, and cluster-state publishing.
- [Elasticsearch — Bootstrapping a cluster](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-bootstrap-cluster): `cluster.initial_master_nodes`, node name matching, initial bootstrap, and scenarios where the setting must not be used.
- [Elasticsearch — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings): `discovery.seed_hosts`, `discovery.type`, and `cluster.initial_master_nodes`.
- [Elasticsearch — Discovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/discovery-hosts-providers): seed providers, peer probing, and the discovery process.
- [Elasticsearch — Quorum-based decision making](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-quorums): majority, quorum, voting configuration, and master election.
- [Elasticsearch — Troubleshoot discovery](https://www.elastic.co/docs/troubleshoot/elasticsearch/discovery-troubleshooting): `master_not_discovered_exception`, unstable master, and node join failures.
- [Elasticsearch — Bootstrap checks](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/bootstrap-checks): production mode, network binding, and discovery checks.
- [Elasticsearch — Important settings](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration): important settings for self-managed clusters.
- [Elasticsearch — Self-managed installation tutorial](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/tutorial-self-managed-install): adding nodes, enrollment, and consolidating discovery configuration.

**Remember:** `discovery.seed_hosts` provides addresses to find peers; `cluster.initial_master_nodes` is the list of node names for the initial bootstrap election. Names must match exactly, the bootstrap list must be consistent, and the setting must be removed after the cluster forms. Joining nodes and restarting nodes only use the existing cluster's discovery configuration. When troubleshooting, check cluster UUID, quorum, transport connectivity, node names, and logs from all master-eligible nodes before considering data path operations.
