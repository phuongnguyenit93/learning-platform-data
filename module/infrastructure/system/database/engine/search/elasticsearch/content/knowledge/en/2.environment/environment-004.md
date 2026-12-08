# Setting Up a Multi-Node Environment for Distributed Experiments

## 1. Objectives and Lab Scope

In the **Environment** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, this lesson walks through setting up a **three-node Elasticsearch cluster** on a single machine using Docker Compose. The purpose is to directly observe how nodes discover each other, elect a cluster-coordinating node, distribute shards, create replicas, and react when one node stops.

This lab supports the module's upcoming topics: document indexing, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, performance tuning, security, backups, and Java/Spring Data Elasticsearch connectivity. Here we focus on an **observable and reproducible distributed environment**; advanced querying and operational topics will be covered separately.

After this lesson, you should be able to:

- Launch three Elasticsearch nodes joining a single cluster and verify status via APIs.
- Distinguish **node**, **cluster**, **primary shard**, **replica shard**, and **master-eligible node**.
- Create an index with multiple shards/replicas and observe how copies are distributed across nodes.
- Stop one node, explain the resulting cluster health color change, and then recover it.
- Recognize common errors involving discovery, bootstrapping, memory, networking, and access permissions.
- Distinguish a multi-container lab on **one host** from a true multi-machine cluster.

> **Safety scope:** the example sets `xpack.security.enabled=false` strictly to reduce complexity for a local lab. Only the HTTP port on `127.0.0.1` is published to the host; do not deploy this configuration to public machines, shared systems, or production. Real clusters must enable authentication, authorization, and proper TLS, especially on inter-node traffic.

## 2. Understanding the Architecture Before Building

A **cluster** is a collection of Elasticsearch nodes collaborating to manage index metadata and data. Each **node** is an Elasticsearch process with an identifying name (`node.name`) sharing the same `cluster.name`. Nodes can assume roles such as master-eligible, data, or ingest; in this lab, the three nodes use default roles to keep observation straightforward.

- **HTTP API (default port 9200)** serves applications, admin tools, and requests such as `_search` and `_cluster/health`.
- **Transport (default port 9300)** handles internal communication between nodes. Containers on the same Docker network communicate using service names `es01`, `es02`, `es03`; port 9300 does not need to be published to the host.
- **Primary shard** holds a logical partition of an index's data and handles writes for that partition; a **replica shard** is a copy of the primary that can serve read queries and be promoted to primary when needed.
- One node is chosen as the **elected master**, responsible for coordinating metadata and deciding shard allocation. Master-eligible nodes participate in elections; a cluster with three master-eligible nodes normally requires a **quorum (2/3)** to elect and maintain a master.
- **Distributed does not mean three independent machines**: all three containers in this lesson run on the same host. If that machine fails, the entire lab stops; this cannot be considered host-level fault tolerance.

```mermaid
flowchart TB
  Client["Application / PowerShell / HTTP client"] -->|"HTTP localhost:9200"| ES1
  subgraph Machine["Single host running Docker"]
    subgraph Network["Docker network: es-lab-net"]
      ES1["es01: HTTP 9200, transport 9300"]
      ES2["es02: HTTP 9200, transport 9300"]
      ES3["es03: HTTP 9200, transport 9300"]
      ES1 <-->|"Internal transport"| ES2
      ES2 <-->|"Internal transport"| ES3
      ES1 <-->|"Internal transport"| ES3
    end
    V1[("esdata01")] --- ES1
    V2[("esdata02")] --- ES2
    V3[("esdata03")] --- ES3
  end
```

Each node has its **own data volume**. Never allow two nodes to share a data directory: Elasticsearch requires each node to manage its own data independently and synchronize copies through the cluster.

## 3. Preparing the Machine and Tools

### 3.1. Minimum Lab Requirements

| Component | Recommendation for Practice |
| --- | --- |
| Tooling | Docker Engine + Docker Compose v2; on Windows, Docker Desktop with WSL2 can be used |
| RAM for Docker | Allocate roughly 4–6 GB or more; each sample node uses a 512 MiB heap, plus off-heap overhead and caches |
| CPU | 2–4 vCPUs depending on machine; more CPUs speed up cluster startup and recovery |
| Free disk space | Around 8–10 GB or more for images, volumes, and experiment data |
| Connectivity | Host can pull images from `docker.elastic.co`; port `127.0.0.1:9200` is available |
| System privileges | Ability to adjust `vm.max_map_count` if required by bootstrap checks |

Check tools from a terminal or PowerShell:

```powershell
docker --version
docker compose version
docker info
```

If `docker info` fails to connect to the daemon, check Docker Desktop or the Docker Engine service before continuing.

### 3.2. Setting `vm.max_map_count`

Elasticsearch uses memory-mapped files to access indices. On Linux, if the kernel parameter `vm.max_map_count` is too low, bootstrap checks may refuse to start the node. For the lab, set a sufficiently high value:

```bash
sudo sysctl -w vm.max_map_count=1048576
sysctl vm.max_map_count
```

This command applies temporarily. To persist across reboots, configure sysctl per your OS administration guidelines. **On Windows + Docker Desktop/WSL2**, this setting must be applied inside the Linux environment running Docker/Elasticsearch, not via a sysctl command on Windows. Exact steps depend on Docker Desktop version, WSL2 configuration, and VM setup; consult corresponding documentation if logs report this error.

We do not need `ulimit memlock` in this example because `bootstrap.memory_lock` is **not enabled**. In production, resource limits must be intentionally configured and tested against the actual operating system.

## 4. Building a Three-Node Cluster with Docker Compose

Create a dedicated lab directory, e.g. `elasticsearch-3node-lab`, then create `compose.yaml` with the contents below. The example **pins the Elasticsearch 8.17.0 image** so all nodes share the same version; if you select another version, update **all three images together** and verify compatibility requirements before running.

```yaml
services:
  es01:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es01
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata01:/usr/share/elasticsearch/data
    ports:
      - "127.0.0.1:9200:9200"
    networks:
      - es-lab-net

  es02:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es02
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata02:/usr/share/elasticsearch/data
    networks:
      - es-lab-net

  es03:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.17.0
    environment:
      - node.name=es03
      - cluster.name=es-distributed-lab
      - discovery.seed_hosts=es01,es02,es03
      - cluster.initial_master_nodes=es01,es02,es03
      - network.host=0.0.0.0
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    volumes:
      - esdata03:/usr/share/elasticsearch/data
    networks:
      - es-lab-net

networks:
  es-lab-net:
    driver: bridge

volumes:
  esdata01:
  esdata02:
  esdata03:
```

### Meaning of Key Settings

| Setting | Role |
| --- | --- |
| `node.name` | Unique node identifier; used in logs, node listings, and bootstrapping |
| `cluster.name` | Cluster name that must match across all three nodes |
| `discovery.seed_hosts` | Addresses used to find peers during discovery; Docker service DNS resolves node names |
| `cluster.initial_master_nodes` | List of master-eligible nodes used **only when bootstrapping a brand-new cluster** |
| `network.host=0.0.0.0` | Allows the process to listen on network interfaces inside the container |
| `xpack.security.enabled=false` | Disables security for HTTP lab simplicity; use only in isolated environments |
| `ES_JAVA_OPTS` | Sets a 512 MiB heap per node for the lab; not a default production recommendation |
| `esdata01/02/03` | Isolates persistent storage for each node |
| `127.0.0.1:9200:9200` | Publishes only `es01`'s HTTP port on the host's loopback interface |

Only `es01` exposes an HTTP port to the host; you can still send queries to the cluster through this node, and Elasticsearch will coordinate work across the cluster as appropriate. `es02` and `es03` still run internal HTTP APIs, though port 9200 is not published outside the Docker network.

### Initial Startup

In the directory containing `compose.yaml`, run:

```powershell
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=80 es01 es02 es03
```

`docker compose config` validates Compose syntax and configuration before startup. If a node is not yet ready, check `docker compose logs --tail=150 es01` (substitute the node name). Initial image pulls and cluster formation take longer than subsequent restarts.

**Special note on bootstrapping:** `cluster.initial_master_nodes` is solely for forming a *brand-new* cluster for the first time. Once all three nodes have joined the same cluster and metadata is persisted in the volumes, **remove the `cluster.initial_master_nodes=es01,es02,es03` line from all three services** in `compose.yaml`, then reapply with `docker compose up -d` and confirm the cluster returns to a stable state. Never reuse this bootstrap setting when restarting an existing cluster, adding nodes, or troubleshooting incidents; misusing it risks forming an unintended separate cluster.

In production, configuration changes should be rolled out sequentially following rolling restart procedures. Recreating all containers simultaneously here is only suitable for labs that do not require continuous availability.

## 5. Confirming All Three Nodes Formed One Cluster

Run the commands below on the host (PowerShell uses `curl.exe` to avoid the legacy Windows PowerShell `curl` alias; on Linux/macOS replace with `curl`).

```powershell
curl.exe "http://localhost:9200/"
curl.exe "http://localhost:9200/_cluster/health?pretty"
curl.exe "http://localhost:9200/_cat/nodes?v&h=name,ip,roles,master,heap.percent,ram.percent"
curl.exe "http://localhost:9200/_cat/master?v"
```

Expected once the cluster stabilizes:

- `_cluster/health` reports `cluster_name` as `es-distributed-lab` and `number_of_nodes` as **3**.
- `_cat/nodes` lists `es01`, `es02`, `es03`; one node shows `*` in the `master` column at the time of the query.
- `_cat/master` shows which node currently serves as the elected master. Do not predict in advance which node will win election.
- `status` may be `green` when all required shards are allocated; before any index is created, `green` does not yet prove that replicas are working.

**Three cluster health colors:**

| Color | Interpretation | Query Availability |
| --- | --- | --- |
| `green` | All primaries and replicas are allocated | Normally full |
| `yellow` | All primaries are allocated, but one or more replicas remain unassigned | Usually still queryable; redundancy is reduced |
| `red` | One or more primaries are unassigned | Some data may be unavailable; requires investigation |

Health color summarizes **shard allocation**, not a sole measure of performance, sync latency, security, or data durability.

## 6. Creating an Index to Observe Shards and Replicas

This example intentionally creates an index with **3 primary shards and 2 replicas per primary**. Total shard copies:

```text
3 primary × (1 primary copy + 2 replicas) = 9 shard copies
```

With three nodes and normal allocation, each copy of the same primary will reside on a **different node**. This makes behavior easy to observe when stopping one node: unassigned replicas push the cluster to `yellow`, while primaries remain available on the two surviving nodes.

In PowerShell, send the index creation request:

```powershell
$indexBody = @{
  settings = @{
    number_of_shards = 3
    number_of_replicas = 2
  }
  mappings = @{
    properties = @{
      name = @{ type = "text" }
      category = @{ type = "keyword" }
      price = @{ type = "long" }
    }
  }
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products" `
  -ContentType "application/json" -Body $indexBody
```

Equivalent Elasticsearch REST API request (such as in an API client supporting JSON bodies):

```http
PUT /lab-products
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 2
  },
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" }
    }
  }
}
```

Index a sample document and wait for a refresh so it becomes searchable:

```powershell
$docBody = '{"name":"Tai nghe chống ồn","category":"audio","price":1490000}'
Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products/_doc/101?refresh=wait_for" `
  -ContentType "application/json" -Body $docBody
```

Inspect status and shard allocation:

```powershell
curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v&h=index,shard,prirep,state,docs,node"
curl.exe "http://localhost:9200/_cat/indices/lab-products?v"
```

Once settled, `_cat/shards` should list **9 shard rows** for `lab-products`: each shard ID has one `p` (primary) row and two `r` (replica) rows. Copies of the same shard ID must never be allocated on the same node.

Illustrative example (actual placement may vary):

```text
index         shard prirep state   node
lab-products  0     p      STARTED es01
lab-products  0     r      STARTED es02
lab-products  0     r      STARTED es03
lab-products  1     p      STARTED es02
lab-products  1     r      STARTED es01
lab-products  1     r      STARTED es03
lab-products  2     p      STARTED es03
lab-products  2     r      STARTED es01
lab-products  2     r      STARTED es02
```

`number_of_shards` is typically fixed after index creation; changing primary shard count requires another index strategy (such as reindexing or split/shrink under eligible conditions). `number_of_replicas` can be adjusted dynamically.

## 7. Experimenting with Node Failure and Recovery

Proceed only when the cluster has **3 nodes**, the `lab-products` index is `green`, and all shard copies are `STARTED`.

### 7.1. Stopping One Node

```powershell
docker compose stop es03

curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/nodes?v"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v&h=shard,prirep,state,node"
```

In this experiment with **2 replicas across 3 nodes**, when `es03` stops:

1. The two remaining master-eligible nodes still form a majority so the cluster maintains an elected master; if `es03` happened to be master, the cluster elects a new one.
2. Every shard still has a copy on one of the two surviving nodes (in fact two copies before stopping, if prior allocation had finished).
3. Some replicas cannot be allocated because each shard needs three distinct nodes to hold three copies; `lab-products` health usually changes to **`yellow`**.
4. Applications can still read available data and send requests via `es01:9200`; original latency guarantees may no longer hold.

Verify the document is still searchable:

```powershell
curl.exe "http://localhost:9200/lab-products/_search?q=name:tai&pretty"
```

When experimenting with stopping an arbitrary node, remember the entry path. In the current Compose setup, only `es01` publishes an HTTP port to the host. If you stop **`es01`**, the cluster may continue running internally with `es02` and `es03`, but `localhost:9200` will **no longer be reachable**. This is a limitation of accessing via a single node; real deployments use multiple endpoints, load balancers, or clients with proper node discovery/failover strategies.

### 7.2. Restarting the Node

```powershell
docker compose start es03
docker compose ps
curl.exe "http://localhost:9200/_cluster/health/lab-products?pretty"
curl.exe "http://localhost:9200/_cat/shards/lab-products?v"
```

Watch as the node rejoins and replicas transition back to `STARTED`; the cluster returns to `green` provided there are enough nodes, resources, and no allocation blocks. Recovery can take time—do not treat an immediate `yellow` status right after `start` as a permanent failure.

### 7.3. Adjusting Replica Count and Re-Observing

If you lower `number_of_replicas` from 2 to 1, each shard only needs two copies and a cluster with **two active data nodes** can allocate all required copies to return to `green`, depending on state and allocation policies.

```powershell
$replicaBody = '{"index":{"number_of_replicas":1}}'
Invoke-RestMethod -Method Put `
  -Uri "http://localhost:9200/lab-products/_settings" `
  -ContentType "application/json" -Body $replicaBody

curl.exe "http://localhost:9200/_cat/shards/lab-products?v"
```

This changes the **redundancy level**. Lowering replicas can turn health `green`, but fewer copies exist; you cannot conclude the system is "safer" simply because the color changed from `yellow` to `green`.

### 7.4. Limit of Two-Node Failure

If **two of three master-eligible nodes** are lost, the single remaining node normally lacks a majority to maintain a master; the cluster cannot operate normally even though some data remains on disk. Never use `cluster.initial_master_nodes` to force the surviving node into a new cluster. Handling quorum loss has dedicated recovery procedures and depends on actual data state.

## 8. Observation Tools for Upcoming Lessons

The table below lists useful endpoints for inspecting cluster status, node resources, and shard allocation:

| API | Purpose | Questions It Answers |
| --- | --- | --- |
| `GET /_cluster/health` | Cluster-wide shard allocation health | Are all primaries/replicas present? How many nodes exist? |
| `GET /_cat/nodes?v` | Node list and concise metrics | Which nodes are alive? Which node is master? |
| `GET /_cat/shards/{index}?v` | Location and state of each shard copy | Are any replicas `UNASSIGNED`? |
| `GET /_cat/indices?v` | Brief per-index summary | How many primaries/replicas? Document count and size? |
| `GET /_nodes/stats` | Detailed per-node statistics | How are heap, JVM, indexing, search, and filesystem behaving? |
| `GET /_cluster/allocation/explain` | Explains why a shard allocation failed or hasn't happened | Why is a replica unassigned? |
| `GET /_cat/recovery/{index}?v` | Shard recovery progress | How far along is shard copying/recovery? |

To ask Elasticsearch why a specific shard is unassigned, call `GET /_cluster/allocation/explain?pretty` when an unassigned shard actually exists; response fields pinpoint causes such as insufficient eligible nodes, allocation constraints, or disk thresholds.

Several endpoints have richer JSON counterparts compared to `_cat/*`. CAT APIs are designed primarily for manual inspection; when writing administrative automation or Spring/Java integrations, prefer JSON APIs for stable parsing.

## 9. Troubleshooting Common Errors

| Symptom | Causes to Check | Lab Resolution |
| --- | --- | --- |
| `docker compose up` reports port 9200 in use | Another app/container occupies the host port | Change host port, e.g., `127.0.0.1:19200:9200`, and query via `localhost:19200` |
| Container exits with `vm.max_map_count` | Linux environment kernel limit is too low | Increase sysctl on the host/VM running containers per Section 3 |
| Node killed, OOM reported, or `ExitCode 137` | Host out of memory; three JVMs and Docker exceed limit | Increase RAM allocated to Docker or lower test load; read logs to confirm root cause |
| `master not discovered`, cluster fails to form | Wrong `discovery.seed_hosts`, node names, network, or bootstrap settings | Verify unique `node.name`, Compose DNS names, cluster name, and logs across all three nodes |
| `_cat/nodes` shows only one or two nodes | Remaining node hasn't started, failed transport connection, or joined a different cluster | Check `docker compose ps`, missing node logs, port 9300 reachability, and matching config |
| `yellow` even with all three nodes running | Unassigned replicas, too many replicas requested, or shard allocation blocked | Inspect `_cat/shards`, `_cluster/allocation/explain`, disk watermarks, and error messages |
| `red` or `UNASSIGNED` shard is primary | Primary unavailable, node down, data or allocation issue | Stop destructive actions; inspect logs and allocation reasons, prioritize recovering original node/data |
| HTTP returns `401` or TLS connection fails | Accessing a security-enabled cluster rather than this lab config | Check endpoint and config; use HTTPS and credentials matching the real cluster |
| Newly written document not found | Elasticsearch is near real-time; not refreshed yet | Use `refresh=wait_for` during experiments or wait for automatic refresh |

Diagnosis should follow **container state → node logs → cluster node count → shard allocation → resources**. Avoid deleting volumes or spinning up a new cluster before understanding why a node failed to join.

## 10. Managing Data and Cleaning Up the Environment

Commonly used commands:

```powershell
# Stop processes while preserving containers and volumes
docker compose stop

# Restart existing containers
docker compose start

# Stop and remove Compose-managed containers/networks; keep named volumes
docker compose down

# Start again from compose.yaml; data persists via named volumes
docker compose up -d
```

**Be careful with `docker compose down -v`:** the `-v` flag also deletes Compose-managed named volumes in this project, meaning **all Elasticsearch lab data is lost**. Use it only when you intentionally want to start fresh and accept losing data. Never delete an individual node's data directory to "fix" discovery errors, as that risks losing shards and cluster metadata.

Replicas keep the cluster serving data during a single-node outage, but **do not replace snapshots**: if a user deletes an index or the cluster encounters logical corruption, those changes propagate to replicas. When studying backups, configure a snapshot repository and practice restoring to verify recoverability.

### Moving from Lab to a Multi-Machine Environment

This Compose model is suitable for learning distributed mechanics but provides no host-level or availability-zone fault tolerance. When running across multiple machines, redesign:

1. Real IP/DNS addresses and transport networking; do not rely on internal Docker Compose service names across independent hosts.
2. HTTP/transport encryption, authentication, and authorization; issue certificates matching node identities.
3. Node roles, number of master-eligible nodes, quorum capability, and primary/replica placement across failure domains.
4. Capacity, heap, CPU, disk I/O, OS limits, network segmentation, and monitoring.
5. Independent snapshot repository, recovery runbooks, upgrade/rolling-restart procedures, and realistic load testing.

Scaling search, aggregations, and vector search depends on index design and per-node resources. A `green` three-node cluster does not yet prove the system meets latency, throughput, or production recovery requirements.

## 11. Self-Check Questions

1. For an index with 4 primary shards and 1 replica, how many total shard copies exist when fully allocated? Can two copies of the same shard live on the same node?
2. Why can `es02` and `es03` still communicate with `es01` when Compose does not publish port 9300 to the host?
3. When `es01` stops while the other two nodes remain running, why does `localhost:9200` lose connectivity even though the cluster still has an elected master?
4. Why does an index with `number_of_replicas=2` normally turn `yellow` when only two nodes remain, yet still remain searchable?
5. When is `cluster.initial_master_nodes` used? Why must it be removed after initial cluster formation?
6. What differentiates a three-container lab on one laptop from an Elasticsearch cluster spanning three physical servers?

**Expected outcome:** you have a three-node Elasticsearch environment you can launch, inspect for health, check primaries/replicas, and use for single-node failure experiments. From here, you can proceed to mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, and cluster administration grounded in direct observation.
