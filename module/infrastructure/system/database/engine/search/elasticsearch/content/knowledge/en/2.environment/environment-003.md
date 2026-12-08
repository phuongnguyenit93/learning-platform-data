# Running a Learning Environment with Docker and Persistent Data Storage

## 1. Objectives and Context

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is an engine for indexing and searching documents, supporting full-text search, data analytics via aggregations, relevance scoring, vector queries, and Java/Spring Data Elasticsearch integration. Before practicing mappings, analyzers, or Query DSL, you need a working Elasticsearch environment that can be inspected over HTTP APIs and retains data across container recreation.

After this lesson, you will be able to:

1. Start an Elasticsearch node with Docker Compose and call the REST API.
2. Explain the roles of images, containers, ports, environment variables, and Docker volumes.
3. Create a document, stop/remove the container, and prove the document still exists after restarting.
4. Distinguish volume persistence from backup and recovery (snapshot/restore).
5. Recognize common errors involving memory, ports, directory permissions, passwords, and virtual memory limits.

**Scope:** a **single-node** learning environment on a personal machine. The sample configuration enables password authentication but uses unencrypted HTTP and binds ports only to `127.0.0.1` for learning convenience. Do not use this configuration as-is for production deployments or expose Elasticsearch on the public Internet.

## 2. Components and Data Flow

Elasticsearch runs as a process inside a container. The node's HTTP API listens on port `9200` inside the container; Docker maps that port to the host machine. Index files, shards, translogs, and related state are stored under `/usr/share/elasticsearch/data`. A **named volume** mounted at that path ensures data persists independently of the container lifecycle.

```mermaid
flowchart LR
    A["Java application / curl on host"] -->|"HTTP 127.0.0.1:9200"| B["Docker port mapping"]
    B --> C["Elasticsearch Container<br/>1 node"]
    C -->|"Read/write indices, shards, translog"| D[("Docker named volume<br/>esdata")]
```

| Component | Role | What to Remember |
| --- | --- | --- |
| Docker image | Elasticsearch software package and runtime at a specific version | Pin a specific tag to avoid unexpected changes from `latest`. |
| Container | A running instance of an image | Can be stopped, removed, and recreated. |
| Port `9200` | Elasticsearch HTTP REST API | Sample binds only to `127.0.0.1` on the learning machine. |
| Port `9300` | Inter-node transport communication | Does not need to be published in a single-node lab. |
| Named volume `esdata` | Stores Elasticsearch data files | `docker compose down` keeps volumes; `down -v` deletes Compose-managed volumes. |
| `.env` | Holds the initial password for the sample environment | Do not commit to Git; change the example password before use. |

A volume protects against data loss from deleting a **container**, not against deleting the volume, disk failures, or deleting indices via the API. A proper Elasticsearch backup uses the **snapshot/restore** mechanism targeting a separately configured repository.

## 3. Prerequisites

- **Docker Engine + Docker Compose plugin** (`docker compose` command); Docker Desktop can be used on Windows/macOS.
- Sufficient RAM and disk space. With Docker Desktop, allocate at least **4 GB RAM** to Docker; the sample setup reserves about **2 GB** for the container and **1 GB JVM heap**. This is sufficient for basic operations, not heavy vector/ML workloads.
- A terminal and an HTTP tool such as `curl`. In Windows PowerShell, invoke `curl.exe` to avoid the built-in `curl` alias on some PowerShell versions.
- Port `9200` on your host must not already be in use by another application.

Verify the tools:

```bash
docker --version
docker compose version
docker info
```

If `docker info` reports it cannot connect to the Docker daemon, start Docker Desktop or the Docker daemon before continuing.

> The example pins the image `docker.elastic.co/elasticsearch/elasticsearch:9.5.7` so steps remain reproducible. When choosing a different version, verify the actual tag in Elastic's registry, check that version's system requirements, and keep versions aligned across interconnected Elastic Stack products.

## 4. Creating the Docker Compose Configuration

Create a **dedicated lab directory** on your machine, such as `elasticsearch-lab`, and create the two files `.env` and `compose.yaml` shown below. These are files you create in your own practice directory, not configuration files inside the module's source code.

**File `.env`:**

```dotenv
# Sample placeholder password only: replace with your own password before running
ELASTIC_PASSWORD=ThayMatKhauLab2026A1
```

In a Git-tracked project, add `.env` to `.gitignore`. In real environments, manage passwords through proper secrets management—never store real passwords in documentation, source code, or commands recorded in shell history.

**File `compose.yaml`:**

```yaml
name: elasticsearch-lab

services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    env_file:
      - .env
    environment:
      node.name: es-lab
      cluster.name: es-learning-cluster
      discovery.type: single-node
      xpack.security.enabled: "true"
      xpack.security.http.ssl.enabled: "false"
      ES_JAVA_OPTS: "-Xms1g -Xmx1g"
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - esdata:/usr/share/elasticsearch/data
    mem_limit: 2g
    ulimits:
      nofile:
        soft: 65535
        hard: 65535

volumes:
  esdata:
```

Explanation of key lines:

- `discovery.type: single-node` lets Elasticsearch form a single-node cluster automatically, suitable for labs; it does not represent a fault-tolerant cluster configuration.
- `xpack.security.enabled: "true"` enables authentication. `ELASTIC_PASSWORD` is read from `.env` via `env_file` to set the bootstrap password for the `elastic` account during initial security initialization.
- `xpack.security.http.ssl.enabled: "false"` disables TLS on the HTTP layer **strictly for local lab use**; authentication remains enabled. Therefore, URLs in the examples use `http://`. If TLS is configured per production guidance, URLs must change to `https://` and clients must trust the appropriate CA.
- `ports` maps `127.0.0.1:9200` on the host to `9200` in the container; other services on the same Docker network can reach it by service name `elasticsearch:9200`.
- `volumes` mounts the named volume `esdata` to Elasticsearch's data directory. This is what enables the persistence experiment.
- `mem_limit: 2g` caps container RAM; `ES_JAVA_OPTS` fixes the heap to `1g` for learning. In production, prefer Elasticsearch's automatic heap sizing and allocate resources per official recommendations.
- `nofile` raises the open file descriptor limit as required by Elasticsearch.

**Security note:** Because you explicitly declared manual security settings, Elasticsearch's automatic TLS certificate and enrollment token generation flow may not run as it does in default setups. Do not apply `https://` or `http_ca.crt` commands from auto-TLS guides to this HTTP lab. When moving to multiple nodes or shared networks, configure transport/HTTP security and certificates appropriately.

## 5. Starting Up and Verifying the API

Inside the directory containing `compose.yaml`:

```bash
# Validate Compose syntax and configuration
docker compose config --quiet

# Pull the image (if not present) and start in detached mode
docker compose up -d

# Check containers and ports
docker compose ps

# Follow startup logs (Ctrl+C only exits log tailing)
docker compose logs -f --tail=100 elasticsearch
```

Wait until the logs show the node has started and is ready to serve requests. Open another terminal and call the API using the `elastic` account; passing `-u elastic` lets `curl` prompt interactively for the password so it is not recorded in the command:

```bash
# Linux/macOS/WSL
curl -u elastic http://localhost:9200
curl -u elastic "http://localhost:9200/_cluster/health?pretty"

# Windows PowerShell: use curl.exe with the same flags
curl.exe -u elastic http://localhost:9200
```

The root API response normally includes the node name, cluster name, version number, and build info. The `_cluster/health` API returns a `green`, `yellow`, or `red` status:

- `green`: all primary and replica shards are allocated.
- `yellow`: all primary shards are active, but one or more replicas remain unassigned. On a single node, this can occur when an index has a default replica; it does not mean documents were lost.
- `red`: one or more primary shards are unassigned; check logs and cluster status.

If you call the API without credentials, the server normally returns `401 Unauthorized`. This indicates authentication is active, not a Docker error.

## 6. Hands-On: Proving Documents Persist Across Container Recreation

The objective is to create a document, read it back, remove the **container** with Compose while preserving the volume, and read the exact same document after starting again.

### Step 1 — Write a Document

In the lab directory, create `sample.json` with the following contents:

```json
{
  "course": "Elasticsearch",
  "lesson": "Docker va volume",
  "tags": ["docker", "persistence", "search"],
  "completed": false
}
```

Call the API to create/upsert document `lesson-1` in index `lab_lessons`:

```bash
# Linux/macOS/WSL use curl; Windows PowerShell replace curl with curl.exe
curl -u elastic -X PUT \
  "http://localhost:9200/lab_lessons/_doc/lesson-1?refresh=wait_for" \
  -H "Content-Type: application/json" \
  --data-binary "@sample.json"
```

On **PowerShell**, enter the entire command on one line, use `curl.exe`, and remove the Bash line-continuation character `\`:

```powershell
curl.exe -u elastic -X PUT "http://localhost:9200/lab_lessons/_doc/lesson-1?refresh=wait_for" -H "Content-Type: application/json" --data-binary "@sample.json"
```

A successful result contains `_index` set to `lab_lessons`, `_id` set to `lesson-1`, and `result` set to `created` or `updated`. Depending on prior state, HTTP status is typically `201` on creation or `200` on update.

### Step 2 — Read Back to Confirm

```bash
curl -u elastic "http://localhost:9200/lab_lessons/_doc/lesson-1?pretty"
curl -u elastic "http://localhost:9200/_cat/indices?v"
```

Expected: the document GET returns `found: true` and `_source` contains the written content. On PowerShell, substitute `curl.exe` for `curl`.

### Step 3 — Destroy and Recreate the Container

```bash
# Stop and remove project containers/networks while keeping the named volume
docker compose down

# Confirm the volume still exists (usually named elasticsearch-lab_esdata)
docker volume ls

# Recreate the container attached to the existing volume
docker compose up -d
docker compose ps
```

Once the node is ready, read the document again:

```bash
curl -u elastic "http://localhost:9200/lab_lessons/_doc/lesson-1?pretty"
```

**Success criterion:** `found: true` is still returned and `_source.lesson` is `"Docker va volume"` even though the container was replaced. This happens because the data path resides on the named volume rather than the container's ephemeral writable layer.

### Step 4 — Distinguishing Stop/Remove Commands

| Command | Effect | Named Volume Status |
| --- | --- | --- |
| `docker compose stop` | Stops containers without removing them | Kept |
| `docker compose start` | Restarts existing stopped containers | Kept |
| `docker compose down` | Stops and removes project-managed containers/networks | **Kept** |
| `docker compose up -d` | Creates/starts services per configuration | Reuses the project's matching named volume |
| `docker compose down -v` | Stops/removes containers, networks, **and Compose-managed volumes** | **Deletes lab data** inside this named volume |

Only run `docker compose down -v` when you want to **wipe all practice data**. After the volume is deleted, running `up -d` creates a fresh volume and the `lab_lessons` index will no longer exist. This is not needed to complete the persistence test.

## 7. How Do Named Volumes and Bind Mounts Differ?

Docker has two common ways to store host-side data:

| Criterion | Named Volume | Bind Mount |
| --- | --- | --- |
| Example | `esdata:/usr/share/elasticsearch/data` | `./esdata:/usr/share/elasticsearch/data` |
| Storage location | Docker manages the physical location | Learner selects the host path |
| Advantages | Fewer path and write-permission issues; easy in labs | Easy to inspect/manipulate directory layout from host |
| Things to watch | Must manage volume lifecycle and snapshots separately | Requires proper ownership/write permissions; differs across Linux, WSL2, and Docker Desktop |

Elasticsearch inside the official image runs as `uid:gid 1000:0`. If you replace a named volume with a bind mount on Linux, the host directory must permit read and write access for that user. A frequent error is mounting successfully only for Elasticsearch to fail with `AccessDeniedException` or `permission denied` when opening the data path. Never edit Lucene/shard files directly inside a volume to "fix an index"; use Elasticsearch APIs and snapshot/restore.

**Never share the same data directory simultaneously between two Elasticsearch nodes.** Each node needs its own data directory; never hot-copy files inside it as a backup.

## 8. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| `bind: address already in use` on port `9200` | Host port is already occupied | Check running processes/ports; change mapping to `127.0.0.1:9201:9200` and use URL `localhost:9201`. |
| Container exits abruptly, `exit 137`, or OOM reported | Docker/host out of RAM | Check `docker compose ps` and `docker compose logs elasticsearch`; allocate more RAM or reduce load. Never set heap larger than the container memory limit. |
| Logs report `vm.max_map_count` is too low | Host/VM kernel memory-map limit is insufficient | For recent Elasticsearch versions, check the `1048576` requirement; on Linux run `sudo sysctl -w vm.max_map_count=1048576` and persist in `/etc/sysctl.conf`. On Docker Desktop/WSL2, adjust it inside the Linux VM/host actually running the engine per platform docs. |
| `401 Unauthorized` | Missing credentials or wrong password | Pass `-u elastic`; if an older volume was already initialized, editing `.env` does not automatically change the stored account password. Reset it with `docker compose exec elasticsearch bin/elasticsearch-reset-password -u elastic -i` and sync `.env` for future reference. |
| Client reports `wrong version number`, `Empty reply`, or TLS/SSL error | Calling `https://` against an HTTP lab, or vice versa | Check `xpack.security.http.ssl.enabled`; this lab uses `http://localhost:9200`. |
| `permission denied` on `/usr/share/elasticsearch/data` | Bind mount denies write access to container UID | Switch back to a named volume or fix host directory permissions for `1000:0`. |
| Cluster `yellow` even though index is accessible | Replicas cannot live on the same node as primaries in a single-node cluster | In a lab, you can set `number_of_replicas: 0` on the index; in production, design multiple nodes and proper shard allocation. |
| Document vanished after restart | Previously ran `down -v`, changed project/volume name, or failed to mount the right data path | Run `docker volume ls`, `docker compose config`, verify volume mounts at `/usr/share/elasticsearch/data`, and keep the same project name. |

When startup fails, a useful investigation sequence is: `docker compose ps` → `docker compose logs --tail=200 elasticsearch` → `docker compose config` → inspect RAM, kernel settings, and volumes. The original error message in logs is usually far more reliable than repeatedly deleting containers or volumes.

## 9. Boundary Between Lab and Production Systems

A single-node environment is enough to study indices, mappings, analyzers, Query DSL, relevance, aggregations, and test Java or Spring Data Elasticsearch connectivity via `http://localhost:9200`. Depending on the Java/Spring Data client version, verify compatibility with the Elasticsearch major version.

Before production use, additionally design:

- TLS for both HTTP and transport, certificate/secret management, and least-privilege access control rather than relying solely on the `elastic` password.
- Multiple nodes, replica sizing, quorum, failure-domain separation, and monitoring for cluster health and shard allocation.
- Memory/heap strategy, disk watermarks, OS limits, retention, and sufficient capacity for aggregation or vector search workloads.
- A snapshot repository, backup schedule, and **restore testing**. Never use `docker cp` or copy a live data directory as a backup process.
- Version pinning, upgrade path verification, and Elasticsearch/Kibana/client compatibility maintenance.

Single-node deployment, disabled HTTP TLS, and loopback-only port binding in this lesson are strictly to simplify experimentation. When running on shared servers or accepting remote connections, replace them with a fully secured deployment configuration.

## 10. Reinforcement Exercises

1. **Persistence:** create an additional document `lesson-2`, run `docker compose down` followed by `up -d`, and prove both `lesson-1` and `lesson-2` still exist.
2. **Root cause:** change the host port from `9200` to `9201`, explain why the HTTP port inside the container remains `9200`, and verify with a request to `localhost:9201`.
3. **Volume analysis:** identify the volume name with `docker volume ls`, explain why `down -v` can erase data, and propose the right backup approach for Elasticsearch.
4. **Reading health:** create an index with replicas and explain why `yellow` can appear on a single-node cluster; distinguish `yellow` from `red` regarding primary shard readability.

**Expected outcome:** you can run Elasticsearch, send authenticated requests to the REST API, prove data survives container recreation, and understand the conditions under which data can actually be lost.

## Official Reference Documentation

- [Elastic — Start a single-node Elasticsearch cluster in Docker](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-basic)
- [Elastic — Start a multi-node cluster with Docker Compose](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-compose)
- [Elastic — Configure Elasticsearch Docker images in production](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-prod)
- [Elastic — Configure Elasticsearch with Docker](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-configure)
- [Elastic — Automatic security setup](https://www.elastic.co/docs/deploy-manage/security/self-auto-setup)
- [Elastic — Increase virtual memory](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/vm-max-map-count)
