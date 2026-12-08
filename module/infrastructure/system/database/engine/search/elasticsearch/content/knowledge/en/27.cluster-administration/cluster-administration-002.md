# Quorum, Voting Configuration, and Safe Master Node Changes

Elasticsearch needs an elected master node to coordinate the overall state of the cluster. The master manages changes such as creating indices, updating mappings and settings, allocating shards, and recording nodes joining or leaving the cluster. If master-eligible nodes cannot agree on who has the right to be master, the cluster may lose the ability to elect a new master or publish a new cluster state.

Elasticsearch solves this with the quorum and voting configuration mechanisms. During operations, administrators must understand which nodes have voting rights, the minimum number of votes to maintain quorum, how the cluster changes the voting node set, and the safe procedure for removing or replacing a master-eligible node. These are critical steps when performing maintenance, scaling out, scaling in, or troubleshooting cluster incidents.

## 1. Master Node vs. Master-Eligible Node

Elasticsearch distinguishes a node currently serving as master from a node capable of being elected master:

- **Master node:** the master-eligible node currently elected as master. It coordinates cluster state and cluster-wide administrative operations.
- **Master-eligible node:** a node with the `master` role, capable of participating in elections and becoming master if elected.
- **Voting-only node:** a node that participates in voting for cluster coordination but cannot be elected as master. This role must be paired with the `master` role.
- **Data node:** a node that stores shards and handles queries/writes. A data node does not automatically have voting rights without the `master` role.

In a large cluster, it is generally best to use dedicated master-eligible nodes, separating coordination responsibilities from search and ingest load. This keeps the master less affected by heavy queries, indexing, or garbage collection caused by data workloads.

Example configuration for a dedicated master-eligible node:

```yaml
cluster.name: production-search
node.name: es-master-01
node.roles: [ master ]
network.host: 10.0.1.11
discovery.seed_hosts:
  - 10.0.1.11:9300
  - 10.0.2.11:9300
  - 10.0.3.11:9300
```

A voting-only node can be configured as follows:

```yaml
cluster.name: production-search
node.name: es-voter-01
node.roles: [ master, voting_only ]
network.host: 10.0.4.11
discovery.seed_hosts:
  - 10.0.1.11:9300
  - 10.0.2.11:9300
  - 10.0.3.11:9300
```

A voting-only node can help add votes without taking on the master role or storing data. It still requires stable connectivity, adequate resources, and placement in an appropriate fault domain. Do not add voting-only nodes merely to increase node count without a quorum and topology plan.

You can check node names, addresses, roles, and which node is currently master with:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
```

The `master` role in the output indicates the node is capable of being master; the `master` column marks the node currently holding the master role. Do not confuse these two pieces of information.

## 2. How Quorum Protects the Cluster from Split Brain

Master-eligible nodes maintain a voting configuration. This configuration contains the identities of the nodes allowed to vote on cluster coordination decisions. When electing a master or publishing a new cluster state, the cluster requires enough approving votes to reach quorum.

For a voting configuration with $N$ votes, quorum is a majority:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Example:

| Votes in voting configuration | Quorum required | Votes that can be lost while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

With three votes, the cluster needs at least two votes to achieve quorum. If one node loses connectivity, the remaining two nodes can still reach agreement and keep the cluster running. If only one vote remains, the cluster lacks a majority to elect a new master or approve a new cluster state.

Quorum prevents two network partitions from both claiming to be a valid cluster and publishing conflicting state changes. Only the partition that can achieve a majority in the voting configuration can continue cluster coordination. This mechanism is the foundation of split-brain protection.

Keep in mind that quorum is calculated over the **voting configuration**, not the total number of nodes shown in `_cat/nodes`. Nodes with only `data` or `ingest` roles do not contribute votes. A voting-only node has a vote, while a regular master-eligible node both has a vote and can become master.

### Why Are Three Master-Eligible Nodes Commonly Used?

Three voting nodes distributed across three machines or three fault domains allow the cluster to tolerate one unavailable node and still have a majority. If all three nodes are placed on the same physical server, a single server failure can wipe out all votes; if all three are placed in the same failure zone, losing that zone can also cost the cluster its quorum.

Therefore, in production environments, the common setup is three dedicated master-eligible nodes distributed across independent servers and zones/racks. When using five votes, the cluster needs three votes and can tolerate losing two, though added operational cost and complexity must be weighed. A larger number does not automatically make a cluster better.

If a three-node cluster is scaled down to two nodes, both must remain operational to maintain quorum. The cluster can keep running while both nodes are up, but it no longer tolerates losing another node. Therefore, when replacing a master node, add the replacement node and confirm it has joined the voting configuration before removing the old node.

## 3. How Is the Voting Configuration Managed?

Elasticsearch uses a dynamic voting configuration mechanism. Cluster coordination automatically adjusts the set of voting nodes when master-eligible nodes join or leave the cluster according to safety rules. Administrators do not need to manually set a fixed quorum count for every node change.

The cluster state stores coordination information, including:

- `last_committed_config`: the committed voting configuration.
- `last_accepted_config`: the latest voting configuration that nodes have accepted.
- `voting_config_exclusions`: nodes excluded from the voting configuration during intentional maintenance.

You can inspect this state using the Cluster State API:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination
```

Abbreviated example:

```json
{
  "metadata": {
    "cluster_coordination": {
      "term": 12,
      "last_committed_config": [
        "node-id-master-01",
        "node-id-master-02",
        "node-id-master-03"
      ],
      "last_accepted_config": [
        "node-id-master-01",
        "node-id-master-02",
        "node-id-master-03"
      ],
      "voting_config_exclusions": []
    }
  }
}
```

The IDs in the example are hypothetical. When inspecting an actual configuration, compare the node IDs in the voting configuration with node IDs from the Nodes API to know exactly which nodes have votes. Do not infer the voting configuration solely from the number of online nodes.

During configuration changes, Elasticsearch must ensure decisions are safely committed across both the old and new configurations. Consequently, do not stop multiple master-eligible nodes simultaneously or calculate quorum based only on an outdated node list.

## 4. Distinguishing Discovery from Voting Configuration

Two settings frequently confused are `discovery.seed_hosts` and `cluster.initial_master_nodes`.

| Configuration | Purpose | When to use |
|---|---|---|
| `discovery.seed_hosts` | Provides node addresses for a node to find other nodes during discovery | Used in cluster configuration so nodes find each other on startup or join |
| `cluster.initial_master_nodes` | Specifies the master-eligible nodes used to bootstrap a brand-new cluster for the first time | Used only during initial cluster formation |
| Voting configuration | Identifies node IDs with voting rights in cluster coordination | Dynamically managed by Elasticsearch after the cluster has bootstrapped |

Example initial bootstrap configuration:

```yaml
cluster.name: production-search
node.name: es-master-01
node.roles: [ master ]
discovery.seed_hosts:
  - es-master-01.internal:9300
  - es-master-02.internal:9300
  - es-master-03.internal:9300
cluster.initial_master_nodes:
  - es-master-01
  - es-master-02
  - es-master-03
```

The nodes listed in `cluster.initial_master_nodes` must be exact node names and the list must be consistent across nodes participating in bootstrap. Once the cluster has formed, remove this setting from the deployment configuration. Do not re-add `cluster.initial_master_nodes` when restarting an existing cluster or adding a new node to a current cluster.

A new node joining an existing cluster needs the right `cluster.name`, appropriate network/discovery configuration, and secure transport connectivity; it does not need to bootstrap a new cluster. Setting `cluster.initial_master_nodes` wrongly when starting with an old data path or in an environment with an existing cluster can lead to an attempt to form a separate cluster and complicate recovery.

From Elasticsearch 7 onward, do not configure `discovery.zen.minimum_master_nodes` from legacy guides. Modern voting configuration and dynamic quorum have replaced the old manual minimum node count approach. Always use documentation matching the running version when upgrading discovery or cluster coordination settings.

## 5. Safely Removing a Master-Eligible Node Using Voting Exclusions

When needing to shut down or remove a master-eligible node, do not immediately stop the node and hope the cluster adjusts the voting configuration on its own. Use the Voting Configuration Exclusions API to ask the cluster to remove that node from the voting configuration before shutting it down.

This procedure applies to both regular master-eligible nodes and voting-only nodes. It helps the cluster update the voting configuration in a controlled sequence.

### Step 1: Check Cluster Status

Check health, nodes, roles, and the current voting configuration:

```http
GET _cluster/health?pretty
GET _cat/nodes?v&h=name,ip,node.role,master
GET _cluster/state?filter_path=metadata.cluster_coordination
```

This should be done when the cluster is stable, no master election is in progress, and shards are in the desired state. If the cluster has lost quorum or has master instability, halt the maintenance plan and resolve coordination first.

Identify the exact node name or node ID to remove. The node name must match the value Elasticsearch reports; if names can duplicate or change easily, use the node ID to avoid confusion.

### Step 2: Create a Voting Configuration Exclusion

Example removing node `es-master-03` from the voting configuration:

```http
POST _cluster/voting_config_exclusions?node_names=es-master-03&timeout=1m
```

The API will request the cluster to update the voting configuration so it no longer counts votes from the excluded node. Wait for the request to complete and re-check cluster state:

```http
GET _cluster/state?filter_path=metadata.cluster_coordination
```

Proceed only once the configuration has been updated and the node being removed is no longer in `last_committed_config`. If the request times out or returns an error, do not stop the node as planned; first inspect coordination status and determine whether the exclusion was committed.

### Step 3: Stop the Node

Once the voting configuration has been safely updated, stop Elasticsearch on the node being removed using your environment's service management or orchestration procedure. Do not delete the node's data path at this step unless there is a separate plan to reuse or discard the data.

Monitor the cluster:

```http
GET _cluster/health?wait_for_status=yellow&timeout=5m
GET _cat/nodes?v&h=name,ip,node.role,master
```

If this is a three-node cluster and you remove one node without adding a replacement, the remaining two votes will both be required to maintain quorum. The cluster will no longer tolerate losing another voting node.

### Step 4: Clear the Voting Exclusion

Once the node has left the cluster and removal is complete, clear the exclusion:

```http
DELETE _cluster/voting_config_exclusions?wait_for_removal=true&timeout=1m
```

`wait_for_removal=true` tells the API to wait until the excluded node has left the cluster before clearing the exclusion list. Check the cluster state again to confirm the exclusions list is empty and the voting configuration reflects the current set of nodes.

Do not leave old exclusions behind after completing maintenance. Lingering exclusions can affect subsequent voting configuration adjustments.

## 6. Replacing a Master Node While Maintaining Quorum

Replacing a node in an add-before-remove pattern preserves vote count and minimizes the time the cluster lacks fault tolerance. For example, a cluster has three master-eligible nodes `es-master-01`, `es-master-02`, `es-master-03` and needs to replace `es-master-03`.

Recommended procedure:

1. **Prepare the new node:** provision appropriate compute and storage, configure the same `cluster.name`, the `master` role, discovery seed hosts, TLS, and transport authentication. Do not configure `cluster.initial_master_nodes` on a node joining an existing cluster.
2. **Have the new node join:** start the node and check `_cat/nodes`. Confirm the node appears with a master-eligible role and there are no join errors or cluster UUID mismatches.
3. **Wait for the voting configuration to update:** inspect `last_committed_config` and confirm the new node has been included in the voting configuration. Merely seeing the node in `_cat/nodes` is not enough to conclude it has a vote.
4. **Remove the old node using a voting exclusion:** call `POST _cluster/voting_config_exclusions` for the old node, wait for the configuration to commit, and only then stop the old node.
5. **Clear the exclusion and verify:** after the old node leaves the cluster, call the DELETE API and re-verify quorum, health, current master, and voting configuration.

During replacement, do not stop any other master-eligible node. If the new node has not yet joined the voting configuration, keep the old node running and troubleshoot the join error first.

## 7. Rolling Restarts and Role Changes

A rolling restart restarts nodes one by one to apply OS patches, configuration changes, or Elasticsearch upgrades. For master-eligible nodes, the order and number of nodes stopped simultaneously directly affect quorum.

Operational principles:

- Check cluster health and voting configuration before each turn.
- Restart only one master-eligible node at a time; wait for the node to return, join the cluster, and for cluster coordination to stabilize before continuing.
- Do not simultaneously restart a majority of nodes in the voting configuration.
- With three votes, only one node can be unavailable while preserving quorum; while that node is restarting, do not restart a second master-eligible node.
- If changing `node.roles`, treat this as a configuration change requiring a restart. Plan so the cluster maintains sufficient quorum throughout the role transition.

If a node needs to switch from a data role to a master role or vice versa, evaluate shard allocation, storage, and load as well. Changing a role does not immediately put the node into the voting configuration; verify the status after the node restarts and joins the cluster.

## 8. Quorum Loss and Common Symptoms

When a cluster no longer has a majority of votes in the voting configuration, it cannot elect a new master or commit cluster state. This condition is usually accompanied by discovery/coordination errors, repeated master elections, or failed administrative requests.

Common symptoms:

- Logs report inability to discover an eligible master or reach quorum.
- APIs return errors such as `master_not_discovered_exception`.
- Nodes repeatedly participate in elections without establishing a stable master.
- Operations requiring cluster state updates, such as creating indices, updating settings, or changing allocation, cannot complete.

When encountering this situation:

1. Check transport networking between master-eligible nodes, DNS, firewalls, TLS, and network latency.
2. Identify which nodes are running, which have lost connectivity, and the most recently committed voting configuration.
3. Inspect logs of master-eligible nodes for causes of failed elections, node restarts, or disk/resource errors.
4. Restore connectivity or restart the exact nodes needed to regain a majority of votes in the current voting configuration.
5. Do not arbitrarily delete data paths, change the cluster UUID, bootstrap a new cluster, or set `cluster.initial_master_nodes` to force a master election in an existing cluster.

If multiple nodes are lost simultaneously and quorum cannot be restored, follow the official disaster recovery procedure for your exact Elasticsearch version and preserve data paths/cluster metadata so specialists can assess them. Do not use a fresh cluster bootstrap as a routine fix, as it can create a separate cluster and sever the link to existing data.

## 9. Common Configuration and Operational Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Stopping multiple master-eligible nodes simultaneously | Voting configuration may lose majority | Perform sequentially, waiting for cluster stability after each node |
| Counting every node in `_cat/nodes` as one vote | Miscalculating quorum | Consider only node IDs in the voting configuration; check roles and `voting_only` |
| Using `cluster.initial_master_nodes` when restarting an old cluster | May accidentally initialize a new cluster or disrupt recovery | Use only during initial bootstrap, then remove from config |
| Treating `discovery.seed_hosts` as the quorum list | Confusing discovery addresses with voting nodes | Track the voting configuration in cluster state |
| Shutting down a master-eligible node before creating an exclusion | Cluster must adjust as the node leaves, potentially reducing quorum tolerance | Create a voting exclusion, wait for commit, then stop the node |
| Leaving exclusions behind after maintenance | Voting configuration may remain unexpectedly constrained | Clear exclusions and verify the list is empty |
| Adding a new node without checking the voting configuration | Assuming an extra vote exists before the node is committed into the config | Check `last_committed_config` before removing the old node |
| Configuring `minimum_master_nodes` from legacy guides | Using a setting incompatible with modern mechanisms | Rely on dynamic voting configuration in Elasticsearch 7+ |

## 10. Production Master Node Change Checklist

- [ ] Identify the node to change and its exact node ID/roles.
- [ ] Check cluster health, current master, and `last_committed_config`.
- [ ] Calculate quorum from the actual voting configuration, not total node count.
- [ ] Confirm no other master-eligible node maintenance is in progress.
- [ ] If replacing, bring the new node into the cluster first and confirm it has a vote in the committed configuration.
- [ ] Create a voting exclusion for the old node and wait for the new configuration to commit.
- [ ] Stop the old node only after confirming it has left `last_committed_config`.
- [ ] Clear voting exclusions after the node has left the cluster.
- [ ] Re-verify cluster health, current master, voting configuration, and remaining fault tolerance.
- [ ] Document vote count, fault domains, and recovery plan for future maintenance.

Quorum and voting configuration determine whether a cluster can continue coordinating when nodes fail. Always rely on the committed voting configuration, use voting exclusions when intentionally removing master-eligible nodes, and prefer adding a replacement node before removing the old one. This process helps the cluster maintain a majority of votes and avoids incorrect bootstrap or recovery actions during maintenance.
