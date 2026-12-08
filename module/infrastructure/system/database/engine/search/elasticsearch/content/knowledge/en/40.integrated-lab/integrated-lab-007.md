# Simulating Node Failure, Unassigned Shards, and Snapshot Recovery

An Elasticsearch node can go down due to server failure, network partition, or disk failure. When a node leaves the cluster, Elasticsearch re-evaluates the remaining shard copies and decides whether it can keep serving data. If a primary shard has no valid remaining copy, a portion of the data becomes unsearchable and unwritable until the shard is recovered.

This hands-on lab sets up a three-node Elasticsearch cluster, creates an index whose primary shard resides on node es-a, takes a snapshot into a shared filesystem repository, and simulates two failure levels: a stopped node whose data volume remains intact, and a node whose data volume is permanently lost. You will observe cluster health, diagnose why a shard is UNASSIGNED, recover the node when data still exists, and finally restore the index from the snapshot.

The lab uses Docker Compose and self-managed Elasticsearch. Volume deletion commands apply strictly to the named lab volumes declared in the Compose file below.

## 1. Desired Outcomes

After this lab, you can:

- Spin up a three-node cluster and verify all nodes have joined the same cluster.
- Distinguish between green, yellow, and red cluster health.
- Explain why a node leaving the cluster can leave replica or primary shards unassigned.
- Use CAT Shards and Cluster Allocation Explain to identify a shard, its primary/replica role, and the reason it cannot be allocated.
- Distinguish recovery from an intact data path versus recovery when no valid shard copy remains.
- Register a filesystem snapshot repository, create a snapshot, and inspect the snapshot.
- Delete an index that lost its primary and restore it from a snapshot.
- Verify document count, mapping, settings, and shard state after restore.
- Remove allocation rules used solely for simulation and enable replicas to return the index to a redundant state.

## 2. Understanding Cluster Status Before Starting the Lab

Cluster health reflects shard allocation state:

| Status | Meaning | Impact |
|---|---|---|
| green | All primary and replica shards are allocated | Full configured shard redundancy |
| yellow | All primary shards are active, but at least one replica is unassigned | Data remains accessible; redundancy is degraded |
| red | At least one primary shard is unassigned | Data belonging to that shard is unavailable |

green does not automatically mean data is redundant. An index with number_of_replicas set to 0 can still be green because Elasticsearch was not asked to create any replicas. The lab intentionally uses this setting to force a scenario where the primary shard loses its only copy when the node's data volume is deleted.

When a node stops, the outcome depends on remaining copies:

- If the primary remains running but a replica is lost, the cluster typically turns yellow.
- If the primary is lost but an in-sync replica remains, Elasticsearch can promote the replica to primary.
- If no valid shard copy remains, the primary becomes UNASSIGNED and the cluster turns red.

Therefore, you cannot conclude a snapshot restore is needed merely because a node stopped. First check cluster health, shard state, and the allocation explanation.

## 3. Lab Architecture

The lab uses three master-eligible and data nodes. When one node stops, the remaining two nodes can still maintain quorum to elect a cluster manager.

All three containers run on the same Docker host. This simulates node/process failures and cluster-level quorum, though it does not simulate physical host failure or independent fault domains. Production must place nodes across appropriate physical hosts or failure domains.

~~~mermaid
flowchart TB
    Client["REST client / PowerShell"]
    A["es-a<br/>master + data"]
    B["es-b<br/>master + data"]
    C["es-c<br/>master + data"]
    V[("Shared snapshot volume")]
    DA[("es-a data volume")]
    DB[("es-b data volume")]
    DC[("es-c data volume")]

    Client --> A
    Client --> B
    Client --> C
    A <--> B
    B <--> C
    C <--> A
    A --- V
    B --- V
    C --- V
    A --- DA
    B --- DB
    C --- DC
~~~

lab-products is created with one primary shard, zero replicas, and an allocation filter requiring node name es-a. This configuration is intentional to reproduce data copy loss deterministically; never pin shards to a single node like this in production.

The snapshot repository sits on a separate volume mounted at the same path on all three nodes. Deleting es-a's data volume will not delete the snapshot repository.

## 4. Environment Preparation

You need Docker Engine or Docker Desktop with the Docker Compose plugin. Allocate at least 4 GB of RAM to Docker Desktop so all three Elasticsearch nodes have enough memory to run the lab.

On Linux, set vm.max_map_count per current Elasticsearch Docker requirements:

~~~bash
sudo sysctl -w vm.max_map_count=1048576
~~~

With Docker Desktop using WSL 2, you may need to run this inside the docker-desktop environment:

~~~powershell
wsl -d docker-desktop -u root -- sysctl -w vm.max_map_count=1048576
~~~

If your Docker Desktop/WSL version uses a different configuration method, follow Elastic's corresponding system configuration instructions. You do not need to modify vm.max_map_count inside application containers.

Create a dedicated lab directory, such as elasticsearch-node-failure-lab, and save the Compose content below as compose.yaml. Do not place the lab inside a directory holding existing Elasticsearch data.

## 5. Spinning Up a Three-Node Cluster with Docker Compose

The Compose file below uses Elasticsearch 9.5.7. All three nodes share the same cluster name, discovery seed hosts, and path.repo setting. HTTP APIs bind only to the host's loopback address; transport port 9300 is used only inside the Docker network.

~~~yaml
services:
  es-a:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-a
    environment:
      - node.name=es-a
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - es-a-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

  es-b:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-b
    environment:
      - node.name=es-b
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9201:9200"
    volumes:
      - es-b-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

  es-c:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    container_name: es-c
    environment:
      - node.name=es-c
      - cluster.name=es-failure-lab
      - node.roles=master,data,ingest
      - discovery.seed_hosts=es-a,es-b,es-c
      - cluster.initial_master_nodes=es-a,es-b,es-c
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - path.repo=/usr/share/elasticsearch/snapshots
      - bootstrap.memory_lock=true
      - ES_JAVA_OPTS=-Xms512m -Xmx512m
    ports:
      - "127.0.0.1:9202:9200"
    volumes:
      - es-c-data:/usr/share/elasticsearch/data
      - snapshot-store:/usr/share/elasticsearch/snapshots
    mem_limit: 1g
    ulimits:
      memlock:
        soft: -1
        hard: -1

volumes:
  es-a-data:
    name: es-failure-lab-es-a-data
  es-b-data:
    name: es-failure-lab-es-b-data
  es-c-data:
    name: es-failure-lab-es-c-data
  snapshot-store:
    name: es-failure-lab-snapshot-store
~~~

In the lab, security is disabled to keep REST requests concise and focused on shard recovery. HTTP ports listen only on 127.0.0.1. Never use this configuration in environments reachable over external networks or containing real data.

path.repo is a static setting and must be identical across all master/data nodes participating in snapshots. The snapshot-store volume is mounted at `/usr/share/elasticsearch/snapshots` on all three nodes.

## 6. Starting and Checking the Cluster

Run inside the directory containing compose.yaml:

~~~powershell
docker compose up -d
docker compose ps
~~~

Check node A:

~~~powershell
curl.exe http://localhost:9200/
~~~

Wait for the cluster to reach green:

~~~http
GET _cluster/health?wait_for_status=green&timeout=120s
~~~

List nodes:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master,ip
~~~

The output must list es-a, es-b, and es-c; each node has master and data roles. Proceed only after the cluster has elected a cluster manager and all three nodes have joined the same cluster.

### Removing Bootstrap Configuration After Initial Startup

cluster.initial_master_nodes is used only to bootstrap a brand-new cluster. After the cluster forms, remove this line from all three services in compose.yaml; keep discovery.seed_hosts.

Apply the updated configuration one node at a time so the other two nodes always maintain quorum:

~~~powershell
docker compose up -d --no-deps --force-recreate es-a
~~~

Wait for es-a to rejoin and the cluster to stabilize, then repeat for es-b and es-c:

~~~powershell
docker compose up -d --no-deps --force-recreate es-b
docker compose up -d --no-deps --force-recreate es-c
~~~

Verify `_cat/nodes` and cluster health again. Recreating containers preserves named data volumes; do not pass `-v` to `docker compose down`.

## 7. Creating an Index Whose Primary Shard Resides on es-a

Create an index with one primary shard, zero replicas, and an allocation requirement by node name:

~~~http
PUT lab-products
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "index.routing.allocation.require._name": "es-a"
  },
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "integer"
      }
    }
  }
}
~~~

The `require._name` allocation filter is a hard constraint: the primary shard can only be allocated to the node named es-a. This creates a reproducible failure in the lab, not a recommended shard placement configuration for production.

Inspect shard placement:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

Expected: shard 0, role p, state STARTED, node es-a. The index's cluster health is green despite replica count being 0.

## 8. Loading Data and Verifying Before the Snapshot

Insert three documents with fixed IDs. `refresh=wait_for` ensures documents appear in search before the request returns:

~~~http
PUT lab-products/_doc/P-100?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-100",
  "name": "Mechanical Keyboard",
  "category": "peripheral",
  "price": 120
}
~~~

~~~http
PUT lab-products/_doc/P-101?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-101",
  "name": "Wireless Mouse",
  "category": "peripheral",
  "price": 45
}
~~~

~~~http
PUT lab-products/_doc/P-102?refresh=wait_for
Content-Type: application/json

{
  "sku": "P-102",
  "name": "USB-C Hub",
  "category": "accessory",
  "price": 75
}
~~~

Check the count:

~~~http
GET lab-products/_count
~~~

Expected response has count equal to 3. Also check IDs and contents:

~~~http
GET lab-products/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": "asc"
    }
  ]
}
~~~

Record the count, IDs, mapping, and index settings. This serves as the baseline to verify against after recovery.

## 9. Registering the Filesystem Snapshot Repository

A filesystem repository must reside under one of the paths declared in `path.repo`. In Compose, every node mounts the same volume at `/usr/share/elasticsearch/snapshots`.

Register the repository:

~~~http
PUT _snapshot/lab-fs-repo
Content-Type: application/json

{
  "type": "fs",
  "settings": {
    "location": "/usr/share/elasticsearch/snapshots/lab-fs-repo"
  }
}
~~~

Verify the repository:

~~~http
POST _snapshot/lab-fs-repo/_verify
~~~

The response must list the nodes participating in verification. If the repository fails verification, check `path.repo`, read/write permissions of the Elasticsearch process, and ensure the same volume is mounted at the identical path on all nodes.

The filesystem repository here is a shared Docker volume on one Docker host. In production, use supported storage such as a shared filesystem, S3, Azure, or Google Cloud Storage matching your deployment; never assume a local Docker volume is durable backup storage.

Snapshots do not include node configuration or snapshot repository registrations. When restoring to a new cluster, configure `path.repo` on target nodes, mount the repository, and register it before sending a restore request. Here, cluster metadata still exists on es-b and es-c, so the already-registered repository remains usable.

## 10. Taking a Snapshot Before Inducing Failure

Take snapshots only while primary shards are active. Verify again:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=60s
~~~

Take a snapshot containing only the lab-products index without global cluster state:

~~~http
PUT _snapshot/lab-fs-repo/before-node-loss?wait_for_completion=true
Content-Type: application/json

{
  "indices": "lab-products",
  "include_global_state": false
}
~~~

Inspect the snapshot:

~~~http
GET _snapshot/lab-fs-repo/before-node-loss
~~~

Confirm:

- Snapshot state is SUCCESS.
- The indices list contains lab-products.
- Shard total is 1 and failed is 0.
- Snapshot completed before stopping the node.

A snapshot captures only data present at the time the snapshot was taken. Changes written afterward but before a failure may not appear in restored data. The potential data loss window depends on snapshot frequency and the application's RPO requirement.

## 11. Simulating Node es-a Stopping

Stop only node es-a:

~~~powershell
docker compose stop es-a
~~~

Nodes es-b and es-c remain running, so a cluster manager can still be elected. Query the API via es-b's port:

~~~powershell
curl.exe "http://localhost:9201/_cluster/health/lab-products?wait_for_status=red&timeout=60s&pretty"
~~~

Cluster es-failure-lab still has quorum, but index lab-products turns red because its sole primary shard was on the stopped node.

List surviving nodes:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master
~~~

List shards:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

Expected: primary shard 0 is UNASSIGNED, typically with reason `NODE_LEFT`. Since the index has no replicas, the cluster has no active data copy left.

## 12. Using Cluster Allocation Explain to Diagnose the Cause

Send the request:

~~~http
POST _cluster/allocation/explain
Content-Type: application/json

{
  "index": "lab-products",
  "shard": 0,
  "primary": true
}
~~~

Read the key fields:

| Field | Meaning |
|---|---|
| current_state | Current state of the shard |
| unassigned_info.reason | Event that caused the shard to become unassigned |
| can_allocate | Whether Elasticsearch can allocate the shard |
| allocate_explanation | Overall explanation |
| node_allocation_decisions | Per-node allocation decisions |
| deciders | Rules permitting or rejecting allocation |

In this scenario, node es-a is down and there are no replicas. Allocation explanation may report `no_valid_shard_copy`. This indicates no valid shard copy remains to allocate. Inspect the actual response because the cause can differ if the cluster is in another state.

Never run `allocate_empty_primary` to force a shard active before verifying data. That command creates an empty primary and can discard previously acknowledged writes.

## 13. Branch A — Node Returns with Data Volume Intact

In the first branch, simply restart the container without deleting the data volume:

~~~powershell
docker compose start es-a
~~~

Wait for cluster recovery:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Check the shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

Check document count:

~~~http
GET lab-products/_count
~~~

Expected: the primary shard returns to STARTED on es-a and count remains 3. Because the node returned with its original data path, Elasticsearch can use the intact shard copy on disk.

This scenario represents a temporary node outage. Snapshots are not the first tool to reach for when a node merely disconnects temporarily and its data path remains intact. Let the node rejoin and monitor recovery before deciding to restore.

## 14. Branch B — Simulating Loss of the Node's Data Volume

This branch simulates losing the disk containing the shard. Run only in the lab because the next command permanently deletes the named volume `es-failure-lab-es-a-data`.

Stop the node:

~~~powershell
docker compose stop es-a
~~~

Delete only node A's data volume:

~~~powershell
docker volume rm es-failure-lab-es-a-data
~~~

Restart the service. Docker creates a new empty data volume:

~~~powershell
docker compose up -d es-a
~~~

Wait for es-a to reappear in the cluster:

~~~http
GET _cat/nodes?v=true&h=name,node.role,master
~~~

After the new node joins, check cluster health and shards:

~~~http
GET _cluster/health/lab-products
~~~

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node,unassigned.reason
~~~

The primary may still remain UNASSIGNED even though a node with the same name es-a has returned. The new node lacks the old shard data; a node name does not substitute for a valid shard copy.

Run Allocation Explain again:

~~~http
POST _cluster/allocation/explain
Content-Type: application/json

{
  "index": "lab-products",
  "shard": 0,
  "primary": true
}
~~~

If the response reports `no_valid_shard_copy`, that matches losing the sole data volume holding the primary. This is when recovery from a snapshot or another valid data copy is required.

## 15. Verifying the Snapshot Still Exists After Node Loss

The snapshot repository sits on volume `es-failure-lab-snapshot-store`, separate from `es-failure-lab-es-a-data`. Nodes es-b and es-c still mount the repository and can read snapshots.

Check the snapshot via es-b's port:

~~~http
GET _snapshot/lab-fs-repo/before-node-loss
~~~

If the repository remains accessible and the snapshot status is SUCCESS, this snapshot can be used to restore the index.

Never copy, modify, or delete files inside a repository while Elasticsearch is using it. Snapshot repositories have their own metadata and segment structure; arbitrary filesystem operations can corrupt the repository.

## 16. Deleting the Failed Index and Restoring the Snapshot

Elasticsearch does not restore directly over an open index with the same name. In this lab, lab-products is red with no remaining shard copies; delete the failed index metadata before restoring.

~~~http
DELETE lab-products
~~~

Confirm the index is gone:

~~~http
GET _cat/indices/lab-products?v
~~~

The index is no longer listed; some clients represent querying a non-existent index as HTTP 404.

Restore the exact index from the snapshot:

~~~http
POST _snapshot/lab-fs-repo/before-node-loss/_restore?wait_for_completion=true
Content-Type: application/json

{
  "indices": "lab-products",
  "include_global_state": false,
  "ignore_unavailable": false
}
~~~

Restoring requires a running cluster with an elected cluster manager. The repository must be registered and accessible, and the snapshot version must be compatible with the target cluster.

The snapshot stored index settings, including the es-a allocation requirement. Since es-a has been restarted, a matching node is present. Elasticsearch recovers the primary shard from the snapshot repository.

## 17. Monitoring Recovery and Verifying Data

Wait for the index to return to green:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Check the shard:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

Check detailed recovery status:

~~~http
GET lab-products/_recovery?human=true
~~~

Verify document count:

~~~http
GET lab-products/_count
~~~

Expected count is 3. Verify contents:

~~~http
GET lab-products/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "sku": "asc"
    }
  ]
}
~~~

Expected IDs: P-100, P-101, P-102. Compare names, categories, prices, and mapping against the pre-snapshot baseline. Consider the restore complete only after the primary shard is active and data is verified.

## 18. Removing the Allocation Pin and Enabling Replicas

The restored index still carries the setting restricting allocation to es-a. That was only for simulation. Remove this requirement and enable one replica:

~~~http
PUT lab-products/_settings
Content-Type: application/json

{
  "index.routing.allocation.require._name": null,
  "index.number_of_replicas": 1
}
~~~

Setting `null` clears the allocation requirement and resets the setting to default. Elasticsearch can now place the replica on a different data node from the primary.

Wait for green cluster health:

~~~http
GET _cluster/health/lab-products?wait_for_status=green&timeout=120s
~~~

Verify primary and replica reside on two different nodes:

~~~http
GET _cat/shards/lab-products?v=true&h=index,shard,prirep,state,node
~~~

The expected output shows one p row and one r row, both STARTED, on two different nodes. Verify count is still 3.

## 19. Lessons on Replicas and Snapshots

Replicas and snapshots address two distinct classes of risk:

| Mechanism | Goal | Limitations |
|---|---|---|
| Replica shard | Maintain an online copy for promotion on node loss | Not an independent backup; accidental deletes or bad updates replicate immediately |
| Snapshot | Store backups outside node data paths | Subject to RPO based on snapshot schedule; requires repository and restore procedure |
| Persistent data volume | Preserve data across container/node process restarts | Does not protect against disk loss or volume deletion |
| Shared snapshot repository | Allow nodes to access shared backups | Must protect storage integrity, access permissions, and availability |

Production requires combining topology-appropriate replicas, snapshot schedules, retention, periodic restore drills, and repository capacity monitoring. Do not treat green status as proof that backups are restorable.

## 20. RPO and RTO in This Scenario

RPO (Recovery Point Objective) is the maximum tolerable data loss, typically measured as the time between the last change and the latest restorable snapshot.

RTO (Recovery Time Objective) is the target time for the service to resume operation after an incident. RTO spans incident detection, node or cluster recovery, shard restoration, data verification, and reopening writes.

In this lab:

- Node returns with data volume intact: recovery time mainly depends on the node rejoining the cluster and shard recovery.
- Data volume lost: data recovers up to the `before-node-loss` snapshot timestamp; writes after the snapshot can be lost.
- Snapshot restore: RTO depends on shard size, repository throughput, network, disk, and cluster resources.

Record the elapsed time from stopping the node to returning the index to green, and from starting restore to completing document verification. These are lab measurements, not production RTO commitments.

## 21. Troubleshooting

| Symptom | Check | Resolution |
|---|---|---|
| Node fails to join cluster | `GET _cat/nodes`, container logs, `discovery.seed_hosts`, cluster name | Fix discovery/networking and confirm node joins the right cluster UUID |
| Cluster has no cluster manager | Surviving master-eligible node count, transport connectivity | Restore quorum; do not bootstrap a new cluster over old data paths |
| Yellow index | CAT Shards to locate UNASSIGNED replicas | Check data node count, replica count, allocation filters, and disk watermarks |
| Red index | CAT Shards and Allocation Explain for primaries | Locate surviving nodes/data copies before restoring |
| `no_valid_shard_copy` | Whether the node holding the in-sync copy has returned | If no valid copy remains, restore from snapshot |
| Allocation rejected by filter | `node_allocation_decisions` and `deciders` | Check `index.routing.allocation.require/include/exclude` |
| Repository fails verification | `path.repo`, mount paths, and filesystem permissions | Standardize config on master/data nodes and check read/write permissions |
| Snapshot missing desired index | Snapshot indices, state, `shards.failed` | Take a fresh snapshot while primary shards are active |
| Restore fails because index exists | Check for an index with the same name | Delete the failed index in the lab or restore under a different name |
| Restore cannot allocate | Allocation Explain and index allocation settings | Check nodes matching allocation filters, disk, and shard limits |
| Restore finishes but health is not green | CAT Shards, `_recovery`, replica allocation | Wait for recovery; inspect replica allocation constraints |
| Repository missing new snapshots | Read/write repo registration, repository path, snapshot list | Verify the cluster points to the right repository and snapshot name |

When Allocation Explain returns `no_valid_shard_copy`, do not attempt to allocate an empty primary just to turn the cluster green. Determine whether the node holding the old shard can be recovered or whether a snapshot restore is required.

## 22. Actions to Avoid During Real Incidents

- Do not delete a node's data directory or Docker volume before identifying which shard copies remain.
- Do not run `docker compose down -v` if you still need to keep data volumes or snapshot volumes.
- Do not copy Elasticsearch data directories via file copy as a substitute for snapshots.
- Do not modify files inside a snapshot repository using filesystem tools while Elasticsearch is using it.
- Do not register the same repository across multiple clusters with concurrent write access; secondary clusters should register it read-only.
- Do not restore a snapshot over an open index with the same name.
- Do not restore a snapshot whose version is incompatible with the target cluster.
- Do not use `allocate_empty_primary` to bypass `no_valid_shard_copy`.
- Do not run `allocate_stale_primary` without fully understanding the risk of discarding newer acknowledged writes.
- Do not leave security off or publish transport ports externally in production environments.

Snapshots are Elasticsearch's supported backup mechanism. Direct file copies of node data directories are not a supported backup/restore strategy because they do not guarantee cluster-wide consistency.

## 23. Lab Cleanup

To keep the snapshot for practicing restore again, simply stop the containers:

~~~powershell
docker compose stop
~~~

Once finished and you no longer need lab data, remove containers, network, and named volumes:

~~~powershell
docker compose down -v
~~~

The `-v` flag deletes `es-failure-lab-es-a-data`, `es-failure-lab-es-b-data`, `es-failure-lab-es-c-data`, and `es-failure-lab-snapshot-store`. Do not run this command if you wish to preserve the snapshot.

## 24. Extension Exercises

**Exercise 1 — Comparing Replica Promotion**

Create another index with one replica, placing primary and replica on two different nodes. Stop the node holding the primary and observe the replica being promoted. Compare cluster health behavior with the zero-replica index.

**Exercise 2 — Creating Unassigned Replicas**

Create an index with two replicas when only two data nodes exist. Observe yellow cluster health, then add a data node or reduce the replica count so the cluster can reach green.

**Exercise 3 — Misconfigured Allocation Filter**

Set `index.routing.allocation.require._name` to a non-existent node. Use Allocation Explain to identify the filter decider, then fix or clear the setting and watch the shard allocate.

**Exercise 4 — Restoring to a Different Name**

Restore a snapshot using `rename_pattern` and `rename_replacement` to create a new index. Compare counts and contents before switching the application to the restored index.

**Exercise 5 — Measuring RTO**

Measure the elapsed time from deleting the data volume until restore completes, shards are active, and the search API returns all three documents. Repeat with a larger snapshot to observe how shard size impacts restore time.

**Exercise 6 — Inspecting the Repository**

Run repository verify, list snapshots, inspect shard failures, and practice registering the repository read-only on another test cluster.

## 25. Completion Checklist

- [ ] Three nodes joined the same cluster and a cluster manager was elected.
- [ ] Removed `cluster.initial_master_nodes` after the initial bootstrap.
- [ ] `lab-products` had one primary shard on `es-a`.
- [ ] Loaded three documents and verified count equals 3.
- [ ] Snapshot `before-node-loss` reached `SUCCESS`.
- [ ] Upon stopping `es-a`, observed `UNASSIGNED` primary and red cluster health.
- [ ] Used Allocation Explain to inspect the cause.
- [ ] Upon restarting the node with its data volume intact, the shard self-recovered.
- [ ] Upon deleting the data volume, the shard could not recover onto the new node based on node name alone.
- [ ] Snapshot repository persisted after the node's data volume was deleted.
- [ ] Deleted the failed index and restored the snapshot successfully.
- [ ] Verified three documents after restore.
- [ ] Removed the allocation pin and enabled replicas.
- [ ] Cluster returned to green with primary and replica on two distinct nodes.
- [ ] Recorded actual lab RPO/RTO measurements.

## Official References

- [Elastic — Start a multi-node Elasticsearch cluster with Docker Compose](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-compose)
- [Elastic — Discovery and cluster formation settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/discovery-cluster-formation-settings)
- [Elastic — Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Elastic — Shared file system repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/shared-file-system-repository)
- [Elastic — Create or update a snapshot repository API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create-repository)
- [Elastic — Create a snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create)
- [Elastic — Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elastic — Restore snapshot API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore)
- [Elastic — Diagnose unassigned shards](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnose-unassigned-shards)
- [Elastic — Cluster allocation explain API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-cluster-allocation-explain)
- [Elastic — Shard allocation, relocation, and recovery](https://www.elastic.co/docs/deploy-manage/distributed-architecture/shard-allocation-relocation-recovery)
- [Elastic — Update index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings)
- [Elastic — Important system configuration](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/important-settings-configuration)
