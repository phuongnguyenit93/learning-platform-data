# Rolling Restarts, Full-Cluster Restarts, and Post-Startup Checks

## 1. Objectives and Scope

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch operates as a cluster of nodes serving master, data, ingest, coordinating, and other specialized roles. The cluster stores data in shards, distributes primaries/replicas across nodes, and uses an elected master to manage cluster state.

When OS patching, static configuration changes, hardware updates, or service restarts are required, operators must choose the appropriate restart procedure. Restarting in the wrong order can break master-eligible quorum, trigger unnecessary shard allocation, prolong recovery, or prevent the cluster from reforming as the original cluster.

This lesson distinguishes two procedures:

- **Rolling restart**: stopping and starting nodes one by one while remaining nodes continue serving the cluster. This procedure can maintain service availability if the cluster retains sufficient quorum and shard copies.
- **Full-cluster restart**: stopping all nodes, then restarting the cluster in a controlled sequence. During the stop window, Elasticsearch does not serve requests.

The final section provides a post-startup verification checklist covering cluster identity, master election, node membership, shard health, allocation settings, recovery, pending tasks, and smoke tests.

After this lesson, learners will be able to:

1. Choose between a rolling restart and a full-cluster restart based on maintenance goals.
2. Evaluate master-eligible quorum before stopping nodes.
3. Prepare snapshots, workloads, and disk capacity before restarting.
4. Pause replica allocation to avoid redundant recovery during maintenance.
5. Perform a per-node rolling restart and confirm cluster stability between stops.
6. Stop and start a full cluster in master-then-data node order.
7. Avoid reconfiguring `cluster.initial_master_nodes` when restarting an already bootstrapped cluster.
8. Verify cluster health, node membership, shard allocation, and recovery after startup.
9. Diagnose common issues such as quorum loss, nodes joining the wrong cluster, disk watermarks, and disabled allocation.
10. Write a runbook with abort conditions, continuation criteria, and a rollback plan.

## 2. Choosing the Right Restart Type

### 2.1. Rolling Restart

A rolling restart stops one node at a time. Remaining nodes maintain the elected master and continue processing requests if the cluster still has sufficient serving capacity.

Suitable when:

- Nodes need restarting after static configuration changes.
- OS or hardware maintenance is needed per node.
- Applying changes requiring restarts where the version and procedure support rolling.
- The cluster has enough master quorum, replica copies, and capacity to tolerate one node's temporary absence.

During a rolling restart, shard copies on the stopped node can temporarily become unassigned. Thus, the cluster may turn yellow during each step if replicas are missing, while primaries must stay active. Wait for the node to return, shards to stabilize, and master voting configuration to update before stopping the next node.

### 2.2. Full-Cluster Restart

A full-cluster restart stops every node and then restarts the cluster. This procedure takes the Elasticsearch service offline during the maintenance window.

Suitable when:

- Changing `cluster.name`, requiring a full restart per configuration rules.
- Synchronously applying multiple configurations or infrastructure changes that cannot be rolled.
- Shutting down the entire cluster for a maintenance window.
- An operational/upgrade procedure in version documentation requires a full-cluster restart.

A full restart requires special attention to cluster identity, master election, local shard recovery, and replica allocation. Once nodes have bootstrapped into a cluster, they must restart and rejoin the original cluster.

### 2.3. Quick Comparison

| Criterion | Rolling restart | Full-cluster restart |
| --- | --- | --- |
| Nodes stopped at once | One node at a time | All nodes |
| Service interruption | Can avoid downtime if cluster has sufficient fault tolerance | Service stops during restart |
| Master quorum | Must be maintained throughout the procedure | Not needed while all nodes are down; enough nodes needed to elect master on startup |
| Shard allocation | Temporarily restrict replica allocation at each step | Temporarily restrict replica allocation during shutdown and startup |
| Startup sequence | Start stopped node, confirm stability, then proceed | Master-eligible nodes first if dedicated masters exist, then data nodes |
| Continuation condition | Node joined, shards stable, voting config updated | All nodes joined, primary recovery done, then re-enable replica allocation |
| Primary risks | Losing quorum if too many master-eligible nodes stop; insufficient replicas/capacity | Failing to reform original cluster, missing local primary copies, recovery cascade |

A rolling restart is not synonymous with a version upgrade. For version upgrades, follow the compatibility matrix and upgrade procedure for your exact source/target versions; do not mechanically apply a routine restart runbook.

## 3. Pre-Restart Preparation

### 3.1. Capture Cluster and Node Inventory

Before maintenance, record cluster name, cluster UUID, version, node count, node roles, and elected master:

```http
GET /
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cat/master?v=true
GET /_cluster/health?level=cluster
```

The `GET /` response contains `cluster_name`, `cluster_uuid`, and `version`. The Cluster UUID identifies the bootstrapped cluster. Never confuse the original cluster with a new cluster that merely shares the same name.

Record:

- Which nodes are master-eligible, dedicated master, data, ingest, or coordinating-only.
- Which nodes hold critical primary/replica shard copies.
- Data node counts per tier and availability zone.
- Elected master and pending cluster-state tasks status.
- Any indices/data streams already yellow/red beforehand.

Do not begin maintenance without understanding pre-existing unassigned shards or errors. A cluster already yellow/red before restarting makes it hard to separate prior issues from maintenance issues.

### 3.2. Check Master Quorum

Elasticsearch uses a voting configuration to decide master elections and commit cluster state. A decision requires responses from more than half of the nodes in the voting configuration.

Operational rules:

- Never simultaneously stop half or more of the nodes in the voting configuration.
- With three or four master-eligible voting nodes, the cluster can tolerate one unavailable node.
- If the voting configuration has two or fewer nodes, all must remain running for the cluster to maintain quorum.
- After a master-eligible node leaves or joins, wait for the elected master to update the voting configuration before stopping another node.

The voting configuration may differ from the list of all running master-eligible nodes. Therefore, do not merely count nodes from inventory; inspect cluster state/logs and adhere to quorum limits.

Master election and shard allocation are separate concerns. Stopping a non-master data node still removes shard copies; stopping a master-eligible node can disrupt cluster state commits even when all data nodes remain online.

### 3.3. Check Cluster Health and Shard State

```http
GET /_cluster/health?level=indices
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/pending_tasks
```

Starting conditions should be:

- Cluster green, or yellow exceptions already understood and accepted.
- No unassigned primary shards.
- No unexplained abnormal recovery or relocation.
- Pending tasks not growing continuously.
- No disconnected nodes or recently joined nodes that have not stabilized.

If the cluster is red, halt a routine restart plan and address primary shards first. If yellow, identify missing replicas and why; do not reduce redundancy further before understanding the cause.

### 3.4. Check Disk and Capacity

Nodes with disk usage above the low watermark may start slowly or fail to receive shard allocations. Before restarting:

```http
GET /_cat/allocation?v=true&h=node,shards,disk.percent,disk.avail,disk.used
GET /_nodes/stats/fs,process,jvm
```

Verify:

- Disk has enough space for local recovery, translog, and shard allocation.
- No node exceeds low/high/flood-stage watermarks.
- Remaining nodes have enough CPU, heap, disk, and network to serve the workload during a rolling restart.
- Replicas of critical shards can be placed on different nodes/failure domains.
- Recovery bandwidth and concurrent recoveries do not cause overload.

Do not begin restarting nodes when disks are full or remaining nodes lack capacity. Free/expand disk and re-verify allocation first.

### 3.5. Snapshots and Recoverability

Replicas protect against node failure, not backups. Before major maintenance, confirm snapshot repositories work and a recent snapshot exists meeting defined RPO:

```http
GET /_snapshot
GET /_snapshot/my_repository/_all
```

Repository names in examples are placeholders. Substitute your cluster's registered repository.

Do not use filesystem copies of the data directory as backups. Elasticsearch requires the Snapshot/Restore API for supported data backup and recovery. For high-risk changes, also verify restore capability in a test environment.

### 3.6. Check Configuration and Versions

Before restarting, cross-check:

- `cluster.name`, `node.name`, `node.roles`.
- `discovery.seed_hosts` and transport addresses.
- TLS certificates, keystores, truststores, and file permissions.
- Plugins and plugin versions on nodes.
- JVM options, heap, system limits, and bootstrap checks.
- Keep `path.data` and `path.logs` unchanged per approved configuration.
- Elasticsearch version and plugin/client compatibility.

Do not arbitrarily change `path.data` and never share a data path between two nodes. Do not delete or edit files inside the data directory.

### 3.7. Do Not Re-Bootstrap an Old Cluster

`cluster.initial_master_nodes` is used only when creating a new cluster for the first time. After the cluster bootstraps successfully, this setting must be removed from configuration and must not be re-added when:

- Restarting a node.
- Rolling restarting.
- Full-cluster restarting.
- Adding a new node to an existing cluster.

Re-setting this value on restart risks creating a separate new cluster instead of recovering the original cluster. Use `discovery.seed_hosts` so nodes find existing master-eligible nodes; never perform initial bootstrap a second time.

### 3.8. Prepare Workloads and Dependent Services

Before maintenance:

- Notify dependent applications of the maintenance window.
- Check load balancers/client retries and connection pools.
- Stop or throttle non-essential ingest if needed.
- Identify active ML/datafeed tasks, transforms, snapshots, ILM, or long-running tasks.
- Confirm client-side queues can buffer data during interruption.
- Record rollback criteria and who holds authority to halt maintenance.

For Machine Learning, you can use upgrade mode or stop datafeeds/close jobs per operational needs. This is optional and depends on features/licensing in use.

## 4. Per-Node Rolling Restart

### 4.1. Understanding Allocation Settings During Maintenance

When a data node leaves the cluster, Elasticsearch may create replacement replicas on other nodes after delayed allocation expires. `index.unassigned.node_left.delayed_timeout` defaults to one minute. If a node is only pausing briefly for a restart, building new replicas only to move data back to the original node creates unnecessary I/O.

Before stopping a node, restrict future allocations to primary shards:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

`primaries` allows allocation of primary shards while preventing new replica allocations during maintenance. This setting:

- Affects only new allocations; does not move or unassign running shards.
- Does not prevent local primary shard recovery when the node restarts and shard allocation IDs match cluster state.
- Is a dynamic cluster setting requiring no cluster restart to change.

Do not leave this setting active after maintenance. When done with a node, restore default allocation by clearing the persistent override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

If the cluster has transient overrides or other settings from automation, inspect all effective settings before concluding allocation is re-enabled.

### 4.2. Procedure for One Node

Repeat the following procedure for each node, never running concurrently on multiple nodes:

**Step 1 — Verify conditions before stopping**

- Cluster still has an elected master.
- Master voting configuration retains quorum if the node about to stop is master-eligible.
- Primary shards remain active.
- Remaining nodes have adequate capacity and shard copies.
- No abnormal recovery or backed-up cluster-state tasks.

**Step 2 — Temporarily restrict replica allocation**

Run the `cluster.routing.allocation.enable: primaries` request from section 4.1. You can verify:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

**Step 3 — Reduce workload and flush if appropriate**

Indexing can continue during a rolling restart. However, if workload permits, pause non-essential ingest and flush to speed up post-restart recovery:

```http
POST /_flush
```

Flushing optimizes recovery time; it is not a snapshot backup and does not replace backups.

**Step 4 — Stop exactly one node**

On Linux with systemd:

```bash
sudo systemctl stop elasticsearch.service
```

For Docker, Kubernetes, or Elastic Cloud, use the respective platform's management mechanism. Do not delete container volumes, persistent volumes, or data directories.

**Step 5 — Apply planned changes**

For example: OS maintenance, node configuration changes, certificates, or hardware. Apply only tested files/settings; ensure other nodes still run compatible configurations.

**Step 6 — Start the node**

On Linux with systemd:

```bash
sudo systemctl start elasticsearch.service
```

Inspect logs to confirm the node passed bootstrap checks, established transport connectivity, and joined the existing cluster. Use APIs:

```http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health?level=cluster
```

Seeing the node in `_cat/nodes` is necessary, but not sufficient to conclude shard recovery is finished.

**Step 7 — Re-enable allocation**

Once the node has joined and cluster state is stable, clear the override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Monitor shard recovery and cluster health:

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=10m
GET /_cat/shards?v=true
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

If cluster design intentionally leaves replicas unassigned or has an approved yellow status, completion criteria must document that exception. For standard HA clusters, wait for green and stable recovery before continuing.

**Step 8 — Wait for voting configuration to stabilize**

If the restarted node is master-eligible, wait for the elected master to update the voting configuration after the node left/joined. Do not stop the next master-eligible node merely because the previous node appeared in `_cat/nodes`.

**Step 9 — Move to the next node**

Proceed only once the just-restarted node is stable, shard allocation meets criteria, recovery has no anomalies, and master quorum is intact. Repeat from Step 1.

### 4.3. Node Order in a Rolling Restart

There is no single fixed order for every topology. Consider node roles and failure domains:

- Master-eligible nodes: preserve quorum; restart one by one and wait for voting configuration stability each time.
- Data nodes: ensure primary/replica copies remain sufficient and other nodes have capacity while one node is absent.
- Ingest/coordinating nodes: can impact request routing, pipelines, and load balancers; check upstream routing before stopping.
- Nodes running ML workloads: decide whether jobs migrate to other nodes or pause per plan.

In clusters with dedicated master nodes, never restart multiple master-eligible nodes concurrently. Data node restarts do not necessarily have to wait for green at every step if maintenance criteria were designed accordingly, but primary availability and sufficient capacity must be maintained.

### 4.4. Concluding a Rolling Restart

After the final node:

1. Confirm all nodes joined the right cluster UUID and expected version.
2. Confirm `cluster.routing.allocation.enable` has returned to default.
3. Wait for primary/replica allocation and recovery to reach target status.
4. Confirm pending tasks and logs have no recurring errors.
5. Run ingest/search smoke tests.
6. Resume paused workloads, ML jobs/datafeeds, and automation schedules.
7. Record versions, timestamps, restarted nodes, and verification results.

## 5. Full-Cluster Restart

### 5.1. When Is a Full-Cluster Restart Needed?

A full restart applies when maintenance requires stopping all nodes or configurations cannot be rolled out node by node. Before choosing it, verify downtime is approved and applications can handle requests while Elasticsearch is unavailable.

If changing only dynamic settings, a restart is usually unnecessary. If only one node needs maintenance and the cluster qualifies, a rolling restart minimizes downtime and avoids taking the entire cluster offline.

### 5.2. Full-Cluster Restart Sequence

**Step 1 — Lock in maintenance window and stop ingest**

- Pause producers or route requests into durable queues.
- Stop indexing and write tasks that create extra load.
- Wait for in-flight requests to finish or time out cleanly.
- Capture baseline cluster state, node list, and shard health.

**Step 2 — Temporarily restrict replica allocation**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

This prevents the cluster from creating new replicas as data nodes stop sequentially, since those nodes are about to restart and still hold local shard copies.

**Step 3 — Flush**

After stopping indexing, perform a flush:

```http
POST /_flush
```

Flushing can shorten post-restart shard recovery. It does not guarantee recovery after total data loss and does not replace snapshots.

**Step 4 — Pause ML jobs/datafeeds if needed**

If the cluster runs ML jobs/datafeeds, you can temporarily enable upgrade mode:

```http
POST /_ml/set_upgrade_mode?enabled=true
```

After cluster recovery, disable upgrade mode:

```http
POST /_ml/set_upgrade_mode?enabled=false
```

This step is optional. For systems not using ML, skip it. If choosing to close jobs and stop datafeeds to persist exact model state, record the list of jobs/datafeeds to reopen after restarting.

**Step 5 — Stop all Elasticsearch nodes**

On each Linux host using systemd:

```bash
sudo systemctl stop elasticsearch.service
```

Stop all nodes in the cluster. With containers/orchestrators, use the platform's graceful shutdown process. Do not delete data paths or persistent volumes.

**Step 6 — Apply changes**

Apply approved config/infrastructure updates. Check configuration files and certificates across all relevant nodes. Preserve cluster identity and data paths. Do not add `cluster.initial_master_nodes` to restart configurations.

**Step 7 — Start master-eligible nodes first**

If the cluster has dedicated master nodes, start master-eligible nodes first. Wait for them to discover each other and elect a master before starting data nodes.

On Linux with systemd:

```bash
sudo systemctl start elasticsearch.service
```

Inspect logs and APIs after master quorum forms:

```http
GET /_cat/master?v=true
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health
```

If there are no dedicated master nodes, start enough master-eligible nodes per topology for the cluster to reform. Do not start a subset lacking quorum and try to form a new cluster.

**Step 8 — Start data nodes and remaining roles**

Once the elected master is active, start data nodes. Next start ingest/coordinating nodes or specialized roles per topology. Verify nodes join the old cluster and local shard copies begin recovering.

**Step 9 — Wait for all local primary shards to recover**

While replica allocation remains restricted, the cluster may start red and transition to yellow as primary shards with local copies recover. Wait for all nodes to join and primary shards to become active before enabling replica allocation.

```http
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
```

Do not re-enable replica allocation too early while data nodes have not yet joined and local primary recovery is incomplete; doing so can make Elasticsearch create new replica copies only to move them again when nodes holding local copies appear.

**Step 10 — Re-enable replica allocation**

Once all nodes have joined and primary shards have recovered, clear the override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Elasticsearch begins creating missing replica copies and balancing shards per allocation rules. Monitor:

```http
GET /_cat/health?v=true
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=30m
GET /_cluster/pending_tasks
```

Indexing/searching can resume once all primary shards are active and the system meets defined safety conditions. However, waiting for green and completed recovery generally restores full redundancy faster.

**Step 11 — Restore dependent services**

- Disable ML upgrade mode if enabled.
- Reopen ML jobs/datafeeds if closed.
- Resume producers and ingest pipelines.
- Resume paused scheduled tasks, transforms, or automation.
- Verify load balancers, client connection pools, and error rates.
- Run smoke tests before closing the maintenance window.

## 6. Post-Startup Checks

### 6.1. Verify Nodes Joined the Right Cluster

Run:

```http
GET /
GET /_cat/master?v=true
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
```

Cross-check:

- `cluster_name` and `cluster_uuid` match the pre-maintenance baseline.
- Elected master is present.
- Node counts and node roles match inventory.
- Nodes run expected versions and compatible plugins/configurations.
- No node joined the wrong cluster or exhibits abnormal duplicate naming.

If cluster UUID differs from baseline, stop further steps and investigate discovery/data paths. Sharing `cluster.name` does not mean it is the same cluster. Never delete data paths or form a new cluster as a quick fix.

### 6.2. Check Master and Cluster Coordination

```http
GET /_cat/master?v=true
GET /_cluster/pending_tasks
GET /_cluster/state?filter_path=cluster_name,master_node,metadata.cluster_coordination
```

Confirm there is an elected master and pending tasks are not backing up continuously. After master-eligible nodes join or leave, wait for the voting configuration to stabilize before ending maintenance or stopping another node.

If there is no master:

- Check discovery/election logs on master-eligible nodes.
- Verify transport networking, DNS, ports, and certificates.
- Confirm voting quorum is met.
- Check seed hosts and cluster name configuration.
- Do not re-add `cluster.initial_master_nodes` for an already bootstrapped cluster.

### 6.3. Check Allocation Settings

This is an often-overlooked post-maintenance step. Read effective settings:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

If `cluster.routing.allocation.enable` remains `primaries`, replica allocation is still restricted. Clear the persistent override:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Then re-check settings to confirm the effective value reverted to default `all`. If a transient override or automation re-applies the setting, fix that configuration source first.

### 6.4. Check Cluster Health

```http
GET /_cluster/health?level=cluster
GET /_cluster/health?wait_for_status=green&wait_for_no_initializing_shards=true&wait_for_no_relocating_shards=true&timeout=30m
```

Metrics to check:

| Field | What to verify |
| --- | --- |
| `status` | Green if all shard copies are assigned; yellow if only replicas remain unassigned; red if any primary is unassigned. |
| `number_of_nodes` | All nodes present per topology. |
| `number_of_data_nodes` | Sufficient data nodes per tier. |
| `active_primary_shards` | All required primary shards are active. |
| `active_shards` | Active shard copies growing back to desired count. |
| `initializing_shards` | Drops to 0 after recovery. |
| `relocating_shards` | Drops to 0 once rebalancing finishes. |
| `unassigned_shards` | Equals 0 or reflects understood and accepted exceptions. |
| `number_of_pending_tasks` | No abnormal backlog remains. |

`wait_for_status=green` is a way to wait until the cluster turns green or times out. It does not fix unassigned causes by itself. If it times out, continue investigating allocation rather than looping requests indefinitely.

### 6.5. Check Shard Allocation

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cat/allocation?v=true&h=node,shards,disk.percent,disk.avail
```

If shards remain unassigned, run Allocation Explain for the exact index/shard/role:

```http
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": false
}
```

Read `can_allocate`, `allocate_explanation`, and `deciders`. Common causes include disabled allocation, disk watermarks, awareness/filters, missing nodes in a matching tier, per-node shard limits, or recovery failure.

If a primary is unassigned, prioritize restoring local copies or resolving involved nodes/data paths. Do not force-allocate a stale/empty primary just to turn health green.

### 6.6. Check Recovery

```http
GET /_cat/recovery?v=true&active_only=true
GET /orders/_recovery?human=true&detailed=true
```

Inspect recovery:

- Is it progressing or stuck at a stage?
- Are source/target nodes right?
- Do file bytes and translog operations keep advancing?
- Are there repeated recovery failures?
- Do disk, network, and CPU have headroom for recovery alongside application workloads?

Do not conclude maintenance is finished simply because all nodes appeared. Nodes may have joined while shards are still initializing, relocating, or replicas are not yet in-sync.

### 6.7. Check Node Resources and Logs

```http
GET /_nodes/stats/jvm,fs,process,thread_pool,transport,indices
```

Compare against baseline:

- JVM heap and garbage collection.
- Available disk, disk I/O, and filesystem errors.
- CPU/process health.
- Thread pool queues and rejected tasks.
- Transport connections and network errors.
- Search/indexing throughput and latency.

Read Elasticsearch logs on each node to detect bootstrap check failures, plugin load failures, TLS errors, transport connection failures, corrupted shard warnings, or repeated allocation failures.

### 6.8. Read/Write Smoke Test

Run smoke tests on a dedicated canary index reserved for operational verification. Do not arbitrarily write test documents into business indices.

For example, if index `restart-smoke-009` does not exist yet:

```http
PUT /restart-smoke-009
{
  "mappings": {
    "properties": {
      "check_id": {
        "type": "keyword"
      },
      "checked_at": {
        "type": "date"
      }
    }
  }
}
```

Write, read, and search:

```http
PUT /restart-smoke-009/_doc/probe-1?refresh=wait_for
{
  "check_id": "post-restart",
  "checked_at": "2026-11-29T14:00:00Z"
}

GET /restart-smoke-009/_doc/probe-1

GET /restart-smoke-009/_search
{
  "query": {
    "term": {
      "check_id": "post-restart"
    }
  }
}
```

When finished testing, delete the canary index after verifying the exact name:

```http
DELETE /restart-smoke-009
```

Beyond API tests, confirm real applications can connect through load balancers, TLS/authentication works, ingest/search show no error spikes, and client retries do not create business duplicates.

### 6.9. Resume Workloads in Batches

Do not reopen all producers, batch jobs, and ML tasks simultaneously if the cluster just underwent heavy recovery. Resume in stages:

1. Re-enable critical ingest and watch indexing latency/rejections.
2. Re-enable search traffic and watch search latency/rejections.
3. Reopen scheduled jobs, transforms, datafeeds, and ML workloads.
4. Monitor shard relocation, pending tasks, disk, and heap.
5. Verify error rates and upstream queue backlogs return to normal.

If the cluster is not yet green while all primary shards are active, resume workloads only if the runbook allows and applications accept reduced redundancy during recovery.

## 7. Post-Restart Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cannot elect master | Missing voting quorum, transport network error, or master nodes cannot discover each other | Check voting configuration, logs, seed hosts, DNS, ports, and TLS. |
| Node does not join cluster | Wrong cluster name, wrong discovery, certificate/transport error, or wrong data path | Compare config and cluster UUID; stop misconfigured node and investigate before rejoining. |
| Node creates new cluster UUID | Accidental cluster bootstrap or `cluster.initial_master_nodes` re-added | Stop the accidentally bootstrapped node, preserve data path, restore existing cluster config, and verify UUID. |
| Cluster red after startup | One or more primary shards not yet recovered | Check local shard copies, node logs, and Allocation Explain; do not delete shard data. |
| Prolonged yellow cluster | Replica allocation still disabled, delayed allocation, missing nodes, or disk watermark | Check effective cluster settings, allocation deciders, and disk. |
| Replicas not allocated | `cluster.routing.allocation.enable` still `primaries`/`none` or nodes fail rules | Clear override to `null` when appropriate; fix filters/awareness/capacity. |
| Slow recovery | Disk/network limits, large shards, or many concurrent recoveries | Monitor CAT Recovery, disk, CPU, and network before changing recovery limits. |
| Bootstrap check failure | Host/system/JVM settings fail production checks | Fix file descriptors, memory map, network/discovery, or system settings per logs. |
| Plugin fails to load | Incompatible plugin version or missing on node | Install matching plugin/version on involved nodes and restart per procedure. |
| TLS handshake failure | Expired certificate, wrong SAN/CA, or mismatched keystores | Check certificate chain, hostnames, expiry, and file permissions. |
| Pending tasks grow steadily | Slow cluster state updates, overloaded master, or heavy allocation changes | Check master resources, task backlog, and allocation churn. |
| Cluster green but applications error | Load balancer, credentials, TLS, endpoint, or client pool not recovered | Run application-level smoke tests and check logs/client retries. |
| Node exceeds low watermark | Nearly full disk slows or blocks startup/allocation | Free/expand disk and verify allocation; do not raise watermarks to mask errors. |

### 7.1. If Allocation Remains Disabled

Check:

```http
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

If the setting remains `primaries`, restore:

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

Then monitor shard recovery. Do not rely solely on cluster health immediately after flipping the setting; allocation takes time to complete.

### 7.2. If the Cluster Has No Elected Master

Do not keep restarting remaining nodes and do not create a new cluster. Check:

- How many master-eligible nodes are running.
- How many votes the voting configuration requires.
- Whether nodes share the same cluster UUID and cluster name.
- Whether transport addresses resolve and connect.
- Whether logs show `master not discovered`, election failures, or cluster UUID mismatches.

Restore enough master-eligible nodes from the original cluster and fix network/configuration errors. Do not add `cluster.initial_master_nodes` or delete data directories to force a master election.

### 7.3. If a Primary Shard Has Not Recovered

Inspect shard state and allocation explanation:

```http
GET /_cat/shards?v=true&h=index,shard,prirep,state,node,unassigned.reason
GET /_cluster/allocation/explain
{
  "index": "orders",
  "shard": 0,
  "primary": true
}
```

Verify whether the old node can return and holds a valid local shard copy. If no in-sync copy remains, prioritize snapshot restore per a verified procedure. Force-allocating a stale/empty primary is an operation accepting data loss, not a default troubleshooting step.

## 8. Practice: Restart Runbook on a Lab Cluster

This lab uses a self-managed Elasticsearch cluster with three master-eligible/data nodes or an equivalent topology. Service stop/start commands must run on the exact lab hosts. Do not run on production or shared clusters.

### 8.1. Record Baseline

```http
GET /
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cat/master?v=true
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
GET /_cluster/pending_tasks
```

Record cluster UUID, node names, node roles, elected master, cluster health, and shard allocation. Begin only when the cluster is stable and has sufficient master quorum.

### 8.2. Rolling Restart a Data Node

**1. Identify the data node to restart** using `_cat/nodes` and `_cat/shards`. Confirm primary shards still have active copies on other nodes.

**2. Pause replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}
```

**3. Flush if wanting to reduce recovery work:**

```http
POST /_flush
```

**4. Stop the exact node on the lab host:**

```bash
sudo systemctl stop elasticsearch.service
```

**5. Start the node again:**

```bash
sudo systemctl start elasticsearch.service
```

**6. Confirm the node joined:**

```http
GET /_cat/nodes?v=true&h=name,ip,node.role,master,version
GET /_cluster/health?level=cluster
```

**7. Re-enable allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

**8. Wait for cluster stability:**

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_relocating_shards=true&timeout=10m
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

If the node is master-eligible, check the elected master and wait for the voting configuration to update before repeating. Only then restart the next node.

### 8.3. Full-Cluster Restart in the Lab

**1. Record baseline** as in step 8.1 and verify snapshot/recovery readiness.

**2. Pause indexing and restrict replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": "primaries"
  }
}

POST /_flush
```

**3. Stop Elasticsearch on all lab nodes:**

```bash
sudo systemctl stop elasticsearch.service
```

Run on each host in the lab cluster. Do not delete data paths or volumes.

**4. Start master-eligible nodes first** if the topology has dedicated masters:

```bash
sudo systemctl start elasticsearch.service
```

Wait for an elected master to form:

```http
GET /_cat/master?v=true
GET /_cat/nodes?v=true
```

**5. Start data nodes and remaining roles.** Confirm every node joins the old cluster and local primary shards begin recovery.

**6. Wait for all primary shards to become active** while replica allocation remains restricted:

```http
GET /_cluster/health?level=cluster
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
```

**7. Re-enable replica allocation:**

```http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.enable": null
  }
}
```

**8. Wait for green and inspect recovery:**

```http
GET /_cluster/health?wait_for_status=green&wait_for_no_initializing_shards=true&wait_for_no_relocating_shards=true&timeout=30m
GET /_cat/recovery?v=true&active_only=true
GET /_cluster/pending_tasks
```

**9. Run smoke tests** using a canary index, then resume producers and workloads.

### 8.4. Lab Pass Criteria

- Cluster UUID before and after restart is identical.
- All nodes joined the cluster with the right roles/versions.
- An elected master exists and master quorum works.
- `cluster.routing.allocation.enable` returned to default.
- Zero unassigned primary shards.
- Replica shards recovered per configuration.
- Cluster reached desired health, usually green.
- Read/write/search smoke tests succeeded.
- No abnormal pending tasks or recovery failures.

## 9. Checklists Before, During, and After Maintenance

### Before Restart

1. Have you chosen rolling or full-cluster restart and documented why?
2. Are maintenance window, downtime, and approvers clear?
3. Have you recorded cluster UUID, version, node roles, and elected master?
4. Do cluster health and shard allocation have a clear baseline?
5. Does the master voting configuration retain quorum at every step?
6. Does the snapshot repository hold a recent snapshot and is the restore procedure verified?
7. Is disk usage below the low watermark and do remaining nodes have enough capacity?
8. Are plugins, TLS, JVM, and discovery configurations consistent?
9. Have you ensured `cluster.initial_master_nodes` is not re-added when restarting the old cluster?
10. Do producers, queues, ML jobs, and scheduled tasks have a plan?

### During Rolling Restart

1. Is only one node stopped at a time?
2. Has replica allocation been appropriately restricted?
3. Has the stopped node started and joined the right cluster?
4. Have shard recovery and health met criteria before stopping the next node?
5. Has the master voting configuration stabilized after each master-eligible node?
6. Was the allocation setting restored before the next step?

### During Full-Cluster Restart

1. Was indexing stopped and flush completed?
2. Was replica allocation restricted before stopping data nodes?
3. Did all nodes stop gracefully?
4. Did dedicated master nodes start and elect a master before data nodes?
5. Did all nodes join the old cluster UUID?
6. Did local primary shards recover before re-enabling replica allocation?
7. Was replica allocation re-enabled?

### After Restart

1. Do cluster UUID, node roles, and versions match the baseline/plan?
2. Are elected master and pending tasks stable?
3. Have allocation settings returned to default?
4. Are there zero remaining unassigned primary shards?
5. Have replica recovery and relocation completed, or are exceptions approved?
6. Are disk, heap, CPU, network, and thread pools normal?
7. Do reads/writes/searches and real applications work?
8. Have producers, ML jobs/datafeeds, and scheduled tasks resumed?
9. Have error rates, latency, and upstream backlogs returned to normal?
10. Have maintenance logs and verification results been saved?

## 10. Reinforcement Exercises

1. **Choosing a restart strategy:** propose three maintenance scenarios and explain which use a rolling restart and which require a full-cluster restart.
2. **Quorum:** for voting configurations of 3, 4, and 5 nodes, compute the maximum number of nodes that can be unavailable simultaneously while keeping quorum.
3. **Allocation:** explain why setting `cluster.routing.allocation.enable` to `primaries` before restarting helps, and why the setting must be restored afterward.
4. **Rolling lab:** restart nodes one by one in a lab cluster, recording cluster health, master, and recovery between steps.
5. **Full restart:** stop the entire cluster, start dedicated master nodes first and then data nodes, observing red → yellow → green.
6. **Bootstrap:** explain why `cluster.initial_master_nodes` must not be added when restarting an already bootstrapped cluster.
7. **Startup checks:** list the APIs to run to verify cluster UUID, elected master, nodes, shards, recovery, and pending tasks.
8. **Disk watermark:** simulate a node lacking disk for shard allocation; use CAT Allocation and Allocation Explain to find the cause.
9. **Application smoke test:** design a canary index and test create/get/search/delete after restart.
10. **Incident runbook:** write a maintenance abort procedure for when a node fails to join, quorum is lost, or a primary shard fails to recover.

**Completion criteria:** learners choose the appropriate restart type, preserve quorum during rolling restarts, start a full cluster in the right sequence, restore replica allocation, and verify cluster/application operation through post-startup checks.

## 11. Official References

- [Elastic — Full Cluster restart and rolling restart procedures](https://www.elastic.co/docs/deploy-manage/maintenance/start-stop-services/full-cluster-restart-rolling-restart-procedures)
- [Elastic — Quorum-based decision making](https://www.elastic.co/docs/deploy-manage/distributed-architecture/discovery-cluster-formation/modules-discovery-quorums)
- [Elastic — Important Elasticsearch settings](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration)
- [Elastic — Cluster-level shard allocation and routing settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cluster-level-shard-allocation-routing-settings)
- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Get cluster health API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-health)
- [Elastic — Get shard recovery information API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-recovery)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)

The restart steps here describe self-managed Elasticsearch. For Elastic Cloud or Kubernetes/operator-managed deployments, use the respective platform's rolling/full restart procedures. API names, defaults, and supported states may change by version; verify documentation for the exact version before maintenance.
