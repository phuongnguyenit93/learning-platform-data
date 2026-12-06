# Evaluating Volume Sharing and Multi-Replica Write Conflicts in Docker Compose

When a service handles increased traffic, operators can increase its container count with `docker compose up -d --scale web=3`. That operation spawns additional **replicas of the same service**, but it does not automatically turn filesystem data into a distributed storage system. If all three replicas mount `shared-data:/data`, they can **see the same data source** and modify the same file concurrently.

Sometimes this is intentional: multiple workers reading a shared dataset or one writer publishing files for readers. However, if two replicas simultaneously execute "read counter → add 1 → write back," updates can be lost. If two PostgreSQL servers open **the same PGDATA**, the consequences are far more severe: the database may refuse to start or be left in a dangerous state. **A shared volume only provides a place to store data; it does not provide locks, transactions, or consistency under concurrent writes.**

This lesson belongs to the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will identify when replicas actually share a volume, distinguish named/anonymous/bind/external volumes, assess risks by workload, reproduce a **lost update** with two Python writers, and demonstrate how **file locking** serializes operations on a single Linux Docker Engine. From there, you will know when to switch to database transactions, queues, a single writer, or storage designed for multi-writer access.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how `--scale SERVICE=N` creates multiple containers and affects mounts declared on a service.
2. Distinguish **the same logical volume name** from **a single physical data source**, especially when changing projects, drivers, or Docker hosts.
3. Predict when replicas **mount the same named volume** versus when **each container gets a separate anonymous volume**.
4. Evaluate risks of **lost updates**, file overwrites, partial reads, race conditions, metadata/permission conflicts, and filesystem locking issues.
5. Understand that `read_only: true` prevents writes from that container's mount, but does not create a snapshot or isolate other writers.
6. Understand why `external: true` or an external volume driver **does not automatically** guarantee multi-host, safe multi-writer capability.
7. Analyze specific workloads: PostgreSQL, SQLite, Redis, RabbitMQ, file uploads, caches, logs, and build directories.
8. Run a lab with two writers contending on `counter.txt`, observe a lost update, and compare with `fcntl.flock`.
9. Propose safer architectures: **single write owner**, database transactions, optimistic locking, queues/workers, sharding, or coordinated storage protocols.
10. Inspect mounts/replicas, resource limits, and clean up a stack without deleting data that should be preserved.

**Prerequisites:** Docker Engine or Docker Desktop running Linux containers, Docker Compose plugin v2, and daemon access. The lab uses `python:3.12-alpine`, needs no Dockerfile build, needs no host ports, and uses no credentials. Initial image pull is required. Lab content uses **disposable dummy data volumes only** and does not apply directly to production data.

## 2. What does "Scale" in Compose change?

Example:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
```

Start two replicas:

```bash
docker compose up -d --scale worker=2 worker
docker compose ps
```

Compose manages **two containers belonging to the same `worker` service**, sharing the same image, command, environment, networks, and mount declarations. Each container has its own PID, filesystem writable layer, network endpoint/IP, and lifecycle.

However, **the mount source in the service is repeated verbatim**. If `worker.volumes` points to a named volume, both containers use that same volume source. If the config uses an anonymous volume without specifying a source, each container can receive its own separate volume.

### 2.1. Diagram: scaling a service does not partition data

```mermaid
flowchart TB
    C["docker compose up --scale writer=2"] --> W1["writer replica 1"]
    C --> W2["writer replica 2"]
    W1 -->|"RW: /data"| V[("Named volume: project_shared-data")]
    W2 -->|"RW: /data"| V
    V --> F["shared counter.txt"]
```

The two arrows to the volume represent **two mounts**, not two copies of the data. The fact that multiple containers can mount one volume on the same Docker Engine **does not mean** software can safely write concurrently to the same file.

### 2.2. Common constraints when scaling

| Configuration | Problem when adding replicas | How to handle |
| --- | --- | --- |
| `container_name: fixed-name` | Compose cannot scale a service beyond one container with a fixed name | Remove `container_name`; use service name/labels/Compose CLI |
| `ports: ["8080:8000"]` | Every replica tries to bind the same **host port 8080** | Do not publish on worker services; use a proxy or controlled dynamic host ports |
| `volumes: ["shared:/data"]` | Replicas access the same named volume concurrently | Evaluate write permissions, workload, and synchronization |
| `volumes: ["/data"]` | Anonymous volumes can differ per container | Do not rely on them to share data across replicas |
| Identical `environment` | All replicas share the same app keys/roles/identifiers | Separate instance identities and permissions when truly needed |
| `depends_on` | Coordinates startup dependency, **not** write ordering across replicas | Use locks/transactions/queues at the data tier |
| `restart` | Manages container process lifecycle; does not resolve concurrent writes | Fix data ownership and error handling |
| CPU/RAM/disk | N replicas increase total load on the Engine | Constrain resources and monitor I/O and capacity |

**Do not use `container_name` just for a "memorable name" if you need to scale.** Docker service DNS on the network and `docker compose ps -q SERVICE` are usually enough to locate containers.

## 3. Distinguishing mount types with multiple replicas

In Compose, how a mount is declared determines **which data source** each container sees.

### 3.1. Named volume: the same logical source within the project

```yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared-data:/data

volumes:
  shared-data:
```

If the project name is `volume-scale-demo`, Compose typically creates a real volume named like `volume-scale-demo_shared-data`. When `writer` scales to 3 on **the same Docker Engine**, all three mount that same source at `/data`.

- **Can share files** across containers because it is the same source.
- **No automatic single-writer enforcement**.
- **No transactions for arbitrary files**.
- Named volumes exist independently of containers; normal `docker compose down` **does not delete** them.
- Changing the project name typically causes Compose to create **a differently named volume**, without sharing the old data automatically.

Top-level `volumes.shared-data` defines the logical resource; `services.writer.volumes` defines mounting it into the container. Do not confuse the two YAML sections named `volumes`.

### 3.2. Anonymous volume: each container gets its own source

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - /data
```

Here there is no `source` on the left; Docker creates an **anonymous volume** for the `/data` mount. When scaled, containers usually receive **separate** anonymous volumes rather than a shared store.

Distinguish clearly:

- An anonymous volume is **not ephemeral RAM**. It still persists in Docker's volume storage with its own lifecycle.
- On recreate, Docker/Compose may preserve old anonymous volumes in some cases or create new ones if renewed; after `down` then `up`, there is no stable name to automatically reattach like a named volume.
- Anonymous volumes are unsuitable as a **shared store** across multiple replicas, and should not be relied upon for data needing long-term retrieval.

### 3.3. Bind mount: same host path means concurrent edits on host files

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./output:/data
```

Each replica on the same Docker host/Compose project mounts **the same `./output` host directory** at `/data`, so all can write to the same files. Bind mounts provide no automatic locks or transactions.

Common side effects:

- Containers can modify or delete source code or artifacts on the host if mounted RW.
- UID/GID, Windows/macOS/Linux permissions, and Docker Desktop file sharing can alter behavior.
- Two CI jobs sharing a bind path can still collide **even with different project names**.
- A misconfigured bind mount source can mask the contents originally baked into that directory in the image.

For read-only data, explicitly declare `read_only: true`. For writable output directories, consider **separate paths per job/replica** plus an aggregation step afterward.

### 3.4. External volume: different lifecycle policy, not "multi-writer"

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared-existing:/data

volumes:
  shared-existing:
    external: true
    name: company-test-assets
```

Compose **does not create** an external volume if missing and does not remove it on `down -v`. However, `external: true` only governs **existing resource reference and lifecycle management**; it does not promise that:

- The volume can be mounted across multiple Docker hosts.
- Every writer sees data with the same latency/consistency.
- File locks work across hosts.
- A database can open the same data directory from multiple instances.

Those properties depend on **the storage backend/driver, filesystem, protocol, permissions, and software used**. Do not equate `external` with "ReadWriteMany" or distributed file locking.

### 3.5. Comparison table for scaling purposes

| Type | Source across replicas on one Engine | Is RW safe for same-file writes? | Lifecycle/trade-offs |
| --- | --- | --- | --- |
| Named volume with same source | **Shared** | **Not by default** | Stable identifier per project; data persists across `down` |
| Anonymous volume `- /data` | **Typically per container** | Not directly shared so not a same-file issue, yet hard to aggregate | Hard to reattach consistently across `down/up` |
| Bind `./output:/data` | **Shared host path** | **Not by default** | Visible on host; prone to CI conflicts and permission issues |
| External volume with same name | **Same referenced resource** if driver supports mount | **Not by default** | Shareable across projects; lifecycle outside Compose |
| Tmpfs | **Per container** | Not used as shared storage | In-RAM data, lost when container stops |
| Data via API/database/queue | Shares a **service** instead of a filesystem | Per system protocol/transactions | Clear data management boundary; better suited for multiple writers |

**Remember:** the first question is **"which exact volume?"**, the second is **"which exact path/file?"**, and the third is **"what guarantees correctness under concurrent writes?"**. Only after answering all three can you assess the risk.

## 4. Three conflict patterns common with multiple writers on one mount

### 4.1. Lost update: non-atomic read-modify-write

Suppose `/data/counter.txt` contains:

```text
0
```

Two replicas run the same logic:

```text
Replica A: READ 0
Replica B: READ 0
Replica A: WRITE 1
Replica B: WRITE 1
```

The final value is `1`, even though **two increments** occurred. One update was lost because the **read-then-write** sequence was not protected as a transaction.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant F as counter.txt
    participant B as Writer B
    A->>F: Read 0
    B->>F: Read 0
    A->>F: Write 1
    B->>F: Write 1
    Note over F: Result 1; should be 2
```

Even if **each individual write** is atomic at the filesystem level up to some boundary, the **entire READ → MODIFY → WRITE cycle** can still interleave and drop updates.

### 4.2. Overwrites, truncation, and partial reads

Suppose two containers export a report to the same path:

```text
/data/report.json
```

Writer A opens the file to write JSON version A; writer B also opens it in truncate/overwrite mode. Readers may observe an empty file, a partially written file, or an unexpected version.

**Improved pattern for publishing a complete file:** write to a temporary file **on the same filesystem**, flush as required, and rename over the target filename. On a filesystem with suitable POSIX semantics, same-filesystem rename lets readers see either the old or new file rather than half-written bytes. However:

- Rename **does not** turn two concurrent writers into a single transaction.
- If two writers both replace the target name, "last writer wins" still happens.
- Power-loss durability also involves `fsync` on both the file and directory.
- NFS/object-store gateways/Windows/bind mounts may exhibit differing semantics.

Thus rename solves only **part** of artifact publishing, not general multi-writer coordination.

### 4.3. Metadata, permission, and lock contention

Writers can:

- Create files/collide on names simultaneously.
- Change ownership/permissions so another replica cannot read.
- Delete a file while another worker still has it open.
- Open the same SQLite database with WAL/SHM files on storage lacking the locking semantics the app expects.
- Share a database directory managed by **one server**, breaking that server's exclusivity assumption.

An RW-mounted named volume does not automatically provide a **distributed mutex** or global write ordering. Even when the filesystem supports locking, **processes must cooperate to use locks properly**.

## 5. Evaluation by workload: what can be shared?

| Workload | Should replicas share one volume? | Recommendation |
| --- | --- | --- |
| Read-only **static assets** | Possible if backend supports it and publishing is consistent | Mount `read_only: true`; prefer immutable image assets when appropriate |
| **File uploads in the same directory** | Possible, but prone to name collisions, partial files, and metadata contention | Unique IDs, single-owner upload service, object storage, or atomic publish workflow |
| **Multiple workers writing separate files** | Usually viable if file paths are strictly disjoint | Namespace by job/replica; never write to a shared manifest/index without locking |
| **Multiple workers incrementing a counter in a text file** | **Unsafe** with naive read-modify-write | Database atomic `UPDATE` or cooperative locking on a supporting backend |
| **Multiple replicas logging to one file** | Risks interleaved lines, rotation, and permission issues | Log to stdout/stderr; let Docker log drivers/collectors handle it |
| **SQLite sharing one DB file** | Requires understanding locking/WAL and filesystem limits; risk grows with multiple writers | High write load or multi-host → use a centralized DB server |
| **Multiple PostgreSQL servers sharing PGDATA** | **Never do this** | One PostgreSQL server owns the data directory; clients connect over TCP |
| **Multiple Redis processes sharing a data directory** | **Should not** be used to build a "cluster" | Use Redis replication/Sentinel/Cluster protocols with separate data dirs |
| **Multiple RabbitMQ nodes sharing Mnesia/data directory** | **Do not** treat directory sharing as clustering | Each node has its own data dir/node identity; use official clustering mechanisms |
| **Reconstructible cache** | Usually no need to share a filesystem | Dedicated Redis service/in-memory cache or protocol-based distributed cache |
| **Build artifacts in parallel CI** | Possible, but avoid overwriting/sharing output paths | Per-job output directories, artifact store, and a post-completion merge step |

**Conclusion:** for systems with a **data management engine** such as PostgreSQL, Redis, or RabbitMQ, **share network connections to the service** rather than directly sharing a **data directory** across multiple server instances. Scaling clients/workers is much easier than scaling a database by co-mounting files.

## 6. Special cases: PostgreSQL, SQLite, and broker volumes

### 6.1. PostgreSQL: share the database over the network, never PGDATA across servers

**Severe anti-pattern:**

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: training-only
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

If you attempt:

```bash
# DO NOT RUN ON REAL DATA:
docker compose up -d --scale db=2
```

then **two PostgreSQL servers are configured to use the same data directory**. PostgreSQL requires exclusive ownership/cluster consistency; the second instance may refuse to start or create severe data corruption risks if that assumption is violated. Never treat Compose scaling as PostgreSQL HA.

**Proper mental model:**

```text
api-1 ─┐
api-2 ─┼── TCP db:5432 ── [one PostgreSQL server] ── [pgdata]
api-3 ─┘
```

API replicas share the **DB service over the network**, while the single DB server manages locks, transactions, and disk writes. PostgreSQL replication/HA requires designing nodes, storage, WAL, failover, and orchestration per PostgreSQL docs; **each instance has its own data directory**.

### 6.2. SQLite: multiple connections can lock for writes, but not unconditionally

SQLite generally supports multiple readers and coordinates writers on filesystems with **compatible locking semantics**. However:

- SQLite offers different writer concurrency than PostgreSQL and can return `database is locked` without proper busy timeouts/transactions.
- WAL mode has requirements around shared memory and filesystems; **do not assume WAL works safely across network filesystems/multi-host setups**.
- Docker Desktop bind mounts, NFS, or volume plugins may behave differently from local filesystems.
- Do not share an SQLite file across multiple replicas just because it mounts; read SQLite documentation and **test real concurrency on the final storage backend**.

If multiple APIs/workers write frequently or span multiple hosts, a centralized DB server is usually more appropriate than sharing an SQLite file via a volume.

### 6.3. Redis and RabbitMQ: use product-native cluster/replication protocols

A Redis cache can be deployed as its own service with API replicas connecting to `cache:6379`. Do not scale Redis and attach every container to the same `redis-data:/data` to "share cache." Data, snapshots/AOF, node identities, and clustering must follow Redis mechanisms.

RabbitMQ worker replicas can **consume from the same queue** (using AMQP and acknowledgments), whereas **RabbitMQ server replicas must not be clustered by mounting the same directory**. Each broker node needs its own identity and storage before using clustering/quorum queues/replication properly.

**Distinguish clearly:** scaling **worker consumers** for throughput is completely different from scaling **database/broker servers** for capacity and availability.

## 7. Scaling also requires checking resources and port conflicts

A volume issue can easily be masked by another error preventing containers from starting.

### 7.1. container_name prevents scaling

```yaml
services:
  worker:
    image: alpine:3.20
    container_name: fixed-worker
    command: ["sh", "-c", "sleep 3600"]
```

When scaling to 2, Compose cannot create two containers with the same fixed name. **Remove `container_name`** so Compose manages names and labels per project/service/replica.

### 7.2. Fixed host ports cannot be duplicated on the same IP

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

If you scale `api=2` on **the same host**, both containers try to bind host port 8080 and collide. This is independent of volumes.

**Solution:** place a reverse proxy/load balancer in its own service with the published port; backend replicas communicate over the Docker network without fixed host ports. If multiple host ports are needed, assign distinct ones or use controlled dynamic publishing and query the actual bindings.

### 7.3. Load and resource limits multiply by replica

For example, workers with explicit limits:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
    mem_limit: 256m
    cpus: 0.50
```

If three containers are created, in configuration you have **three 256 MiB limits** and per-container CPU caps, not a single shared 256 MiB budget for the entire service. Actual memory, overhead, and I/O depend on workload; the combined caps may exceed host capacity.

Beyond CPU/RAM, multiple writers hitting one volume can:

- Contend for IOPS/throughput.
- Increase `fsync` latency.
- Trigger timeouts/healthcheck flapping.
- Lengthen lock hold times and queue depth.
- Exhaust filesystem space or inodes.

When using `deploy.resources` or other resource limits, verify Engine/Compose version support and **actual values via `docker inspect`/`stats`**; do not assume every environment enforces reservations/limits identically.

## 8. Lab: reproduce a lost update between two replicas sharing a named volume

The lab is intentionally made **more deterministic** using a barrier: each writer **reads the value first**, writes a "ready" marker, and waits until **both markers** exist before writing its result. That guarantees both actually compute from **the same stale value**. We compare two modes:

1. **unsafe:** read then write without protecting the read-modify-write → expected to lose one increment.
2. **locked:** use `fcntl.flock` to hold a lock file on the same named volume across the entire read/modify/write → serializes the two increments on **Linux Docker Engine + local volume**.

**This is an educational lab, not a production distributed locking library.** `flock` is an advisory lock relying on cooperating writers and a filesystem with suitable semantics.

### 8.1. Practice file layout

Create the directory:

```text
volume-replica-lab/
├── compose.yaml
└── lab.py
```

Only two files. The volume is created automatically by Docker Compose; **do not** create a real data directory on the host. Run subsequent commands from inside `volume-replica-lab`.

### 8.2. File lab.py — init, contending write, locked write, read

```python
import fcntl
import socket
import sys
import time
from pathlib import Path

DATA = Path("/data")
COUNTER = DATA / "counter.txt"
BARRIER = DATA / "barrier"
LOCK = DATA / "counter.lock"


def init():
    DATA.mkdir(exist_ok=True)
    BARRIER.mkdir(exist_ok=True)
    # Remove test markers only; DO NOT wipe the entire volume.
    for marker in BARRIER.glob("ready-*"):
        marker.unlink()
    COUNTER.write_text("0\n", encoding="utf-8")
    print("initialized: counter=0", flush=True)


def read():
    value = int(COUNTER.read_text(encoding="utf-8").strip())
    print(f"counter={value}", flush=True)


def unsafe():
    # Read before the barrier so both replicas keep a stale snapshot.
    before = int(COUNTER.read_text(encoding="utf-8").strip())
    replica = socket.gethostname()
    BARRIER.mkdir(exist_ok=True)
    (BARRIER / f"ready-{replica}").write_text(
        str(before), encoding="utf-8"
    )
    print(f"{replica}: read {before}", flush=True)

    deadline = time.monotonic() + 30
    while len(list(BARRIER.glob("ready-*"))) < 2:
        if time.monotonic() > deadline:
            raise SystemExit(
                "Barrier timeout: expected two writer replicas"
            )
        time.sleep(0.1)

    # No lock; both will write the same before + 1.
    time.sleep(0.3)
    COUNTER.write_text(f"{before + 1}\n", encoding="utf-8")
    print(f"{replica}: wrote {before + 1}", flush=True)


def locked():
    replica = socket.gethostname()
    # LOCK lives inside the same shared named volume.
    # Do not delete/recreate LOCK while writers hold the lock.
    with LOCK.open("a+") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            before = int(
                COUNTER.read_text(encoding="utf-8").strip()
            )
            print(f"{replica}: locked, read {before}", flush=True)
            time.sleep(0.4)
            COUNTER.write_text(
                f"{before + 1}\n", encoding="utf-8"
            )
            print(f"{replica}: wrote {before + 1}", flush=True)
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: lab.py init|read|unsafe|locked")

    action = sys.argv[1]
    actions = {
        "init": init,
        "read": read,
        "unsafe": unsafe,
        "locked": locked,
    }
    if action not in actions:
        raise SystemExit("Unknown action: " + action)
    actions[action]()
```

**Design explanation:**

- `COUNTER` and `LOCK` live under `/data`, the same shared named volume across all services in the lab.
- `unsafe` reads `counter.txt` **before signaling ready**, so once both markers appear, both hold the same `before` value.
- `BARRIER` is not a distributed lock; it only aligns timing to **trigger the lost-update condition**.
- `locked` holds an exclusive `flock` throughout **READ → MODIFY → WRITE**. Cooperating processes increment the counter sequentially.
- `init` intentionally resets the counter to 0 and clears old markers. **Never run `init` while a writer is still active.**
- Commands run inside a Linux container where `fcntl` is in Python's standard library; Windows containers require a different mechanism.

Do not use `COUNTER.write_text` as durable state storage: it is a learning aid for concurrency, lacking database-grade transactions and durability.

### 8.3. Complete compose.yaml file

```yaml
name: volume-replica-lab

x-lab-common: &lab-common
  image: python:3.12-alpine
  volumes:
    - type: volume
      source: counter-data
      target: /data
    - type: bind
      source: ./lab.py
      target: /app/lab.py
      read_only: true
      bind:
        create_host_path: false

services:
  init:
    <<: *lab-common
    profiles: ["tools"]
    command: ["python", "-u", "/app/lab.py", "init"]

  writer:
    <<: *lab-common
    command: ["python", "-u", "/app/lab.py", "unsafe"]

  writer-locked:
    <<: *lab-common
    profiles: ["safe"]
    command: ["python", "-u", "/app/lab.py", "locked"]

  reader:
    <<: *lab-common
    profiles: ["tools"]
    command: ["python", "-u", "/app/lab.py", "read"]

volumes:
  counter-data:
```

**Key points to observe:**

1. All four services share **the same `counter-data` source and `/data` target**, so on the same Engine they mount one named volume.
2. `lab.py` is a **read-only bind mount**: all replicas run the same code without modifying it from inside containers.
3. `&lab-common` and `*lab-common` are a **YAML anchor/alias within the same file**, reducing repetition only—they do not clone the volume into separate copies.
4. `writer` and `writer-locked` are **two separate services**, and will not be run simultaneously in the walkthrough so results remain clear.
5. No `container_name` or published `ports` are declared, so two replicas can be created without container-name or host-port collisions.
6. `init`, `reader`, and `writer-locked` use profiles so they do not run accidentally on a default project `up`.
7. `docker compose run --rm init` or `reader` invokes a service directly despite its `tools` profile; `writer-locked` is enabled via `--profile safe` when needed.

### 8.4. Validate configuration and initialize data

Inside the lab directory:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose run --rm init
docker compose run --rm reader
```

Expected output:

```text
initialized: counter=0
counter=0
```

If `./lab.py` does not exist, the bind mount will error thanks to `create_host_path: false`; create the file in the right spot instead of letting Compose silently create an empty directory.

**Important:** Re-initialize only when no writer is still running. Running `init` concurrently with an active writer adds a third writer and invalidates the lab result.

### 8.5. Scale the unlocked writer to two replicas

Run:

```bash
docker compose up -d --scale writer=2 writer
docker compose ps -a
docker compose logs writer
docker compose run --rm reader
```

`writer` containers are **short-lived jobs**, so they may show `Exited (0)` in `ps -a` once finished. If they show `running`, wait for both writer processes to finish and then inspect `ps -a` and `logs` again. Do not read the final result too early.

**Example logs (actual hostnames will differ):**

```text
writer-1: read 0
writer-2: read 0
writer-1: wrote 1
writer-2: wrote 1
```

Expected output from `reader`, **after both writers have exited cleanly**:

```text
counter=1
```

Why is it not 2? Both computed from the same initial value `0` and wrote `1`, with no serialization or transaction mechanism. **This is a lost update**, not Docker "failing to save the second write."

If `reader` prints `counter=1` while only **one** writer ran, that is **insufficient evidence of a lost update**. Check logs of **both replicas**, exit statuses, and barrier markers. If one replica timed out, re-initialize and run `--scale writer=2` cleanly.

### 8.6. Verify both containers share the same mount source

Retrieve writer container IDs (including exited ones):

```bash
docker compose ps -aq writer
```

For each actual ID, inspect the `/data` mount:

```bash
docker inspect <WRITER_ID_1> \
  --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}} {{.Source}}{{end}}{{end}}'

docker inspect <WRITER_ID_2> \
  --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}} {{.Source}}{{end}}{{end}}'
```

If both use the same named volume, you will see **the same volume name/source** for the `/data` mount. In PowerShell, keep each command on one line if not using compatible line continuation.

Do not hard-code container names like `volume-replica-lab-writer-1` in CI scripts; Compose naming rules can vary. Use `docker compose ps -q`/Docker labels and actual IDs.

### 8.7. Reset test data and run the locked writer

First ensure no writers are still running. You can inspect and remove finished `writer` containers:

```bash
docker compose ps -a
docker compose rm -f writer
```

`rm -f` here is for **stopped `writer` service containers** in the lab; never run it on active jobs. Then:

```bash
docker compose run --rm init
docker compose --profile safe up -d --scale writer-locked=2 writer-locked
docker compose --profile safe ps -a
docker compose --profile safe logs writer-locked
docker compose run --rm reader
```

**Expected once both `writer-locked` containers finish cleanly:**

```text
initialized: counter=0
writer-A: locked, read 0
writer-A: wrote 1
writer-B: locked, read 1
writer-B: wrote 2
counter=2
```

Replica order may swap. What matters is that **one writer acquires the lock, reads, writes, and releases the lock before the other completes its read-modify-write cycle**. The final value is `2` after two increments.

If a `writer-locked` container is still running or failed, wait/investigate before drawing conclusions. On a local Docker named volume/Linux Engine, `fcntl.flock` normally produces this expected result when **all writers use the same lock file**.

### 8.8. Why is flock not a "universal solution"?

In the lab, two cooperating Python processes use `flock` on the same local filesystem. However:

- `flock` is **advisory**: a process that ignores the lock can still write to the file.
- A library or database may use a different locking scheme; an external file lock you add does not replace that software's concurrency contract.
- A volume plugin, network filesystem, or multi-Docker-host setup may behave differently or not guarantee the same semantics.
- With lease-based distributed locks, if a client loses connectivity or pauses, you need **fencing tokens** to stop stale writers from writing; merely "holding a lock" is insufficient.
- Coarse-grained data locking can serialize multiple replicas into **one writer at a time**, yielding no write-throughput scaling.

**Use file locks only when requirements are clear, the backend supports them, and all writers cooperate.** For business state, DB/queue protocols are usually stronger choices.

### 8.9. Clean up the lab without accidentally deleting data

To stop/remove containers and networks while **keeping the named volume**:

```bash
docker compose --profile tools --profile safe down
```

To verify the volume still exists:

```bash
docker volume ls
```

Only when completely certain this is a disposable **lab project** volume that no longer needs to be kept:

```bash
# WARNING: deletes named volume data belonging to the lab project.
docker compose --profile tools --profile safe down -v
```

`down -v` can delete Compose-managed `counter-data`. Do not put this command into cleanup for real apps with databases, uploads, or test results you need to preserve.

## 9. Read-only sharing: restricts writes, does not create a snapshot

Multiple replicas often only need to read an image set, ML model, or non-sensitive configuration files. You can mount **the same source** read-only:

```yaml
services:
  frontend:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: assets
        target: /usr/share/nginx/html/assets
        read_only: true

volumes:
  assets:
```

If `frontend` scales and all replicas are read-only, you avoid the risk of **them overwriting** the shared source. However:

- `read_only: true` applies to **that container's mount**. Another writer with an RW mount can still mutate the source.
- Readers do not automatically get a **consistent snapshot** if a writer is updating multiple files.
- You need a release workflow: bake immutable assets into images, publish a new versioned directory and flip a pointer, or use manifests/versioning.
- Do not use shared volumes arbitrarily for secrets; Compose secrets/configs provide clearer provisioning and permissions for most cases.

**Distinguish write restriction from version consistency:** "readers cannot write" does not guarantee readers see a set of files from a single coherent release.

### 9.1. Single-writer, multiple-reader model

```mermaid
flowchart LR
    W["asset-publisher (1 writer)"] --> V[("shared assets volume")]
    V -->|"RO"| R1["web replica 1"]
    V -->|"RO"| R2["web replica 2"]
    V -->|"RO"| R3["web replica 3"]
```

This can work well on a single Docker host if the publisher guarantees **consistent versioned releases** and readers reload at the right time. If sharing across multiple hosts is required, design appropriate storage/replication; merely reusing the name `assets` in Compose on two hosts **does not create a cross-host shared volume**.

## 10. Replacing filesystem sharing with transactional protocols

When the data is business state, ask: **"Do we actually need a shared directory mount for this?"** Most of the time, the answer is **no**.

### 10.1. Using atomic updates in a database

Instead of every replica reading `counter.txt`, use PostgreSQL:

```sql
BEGIN;

UPDATE counters
SET value = value + 1
WHERE name = 'orders'
RETURNING value;

COMMIT;
```

If two transactions update the same row concurrently, PostgreSQL coordinates them via database transactions and locking. Applications must handle transaction errors/retries per error type and isolation level. Crucially, **API replicas do not open PostgreSQL's data directory**; they **send SQL to a DB service**.

For version-conditional updates, use optimistic concurrency:

```sql
UPDATE documents
SET body = 'new-body', version = version + 1
WHERE id = 42 AND version = 7;
```

The application checks **affected row count**; if 0, the row changed or the condition no longer holds, so handle the conflict/retry. This is far cleaner than overwriting a file unaware that another replica changed it.

### 10.2. Using queues and worker pools

```mermaid
flowchart LR
    A1["API replica 1"] --> Q[["Queue: jobs"]]
    A2["API replica 2"] --> Q
    A3["API replica 3"] --> Q
    Q --> W1["worker replica 1"]
    Q --> W2["worker replica 2"]
    W1 --> DB[("Database")]
    W2 --> DB
```

API replicas **do not concurrently edit a state file**; they publish jobs. The worker pool consumes tasks per broker mechanics while the database handles transactions. Even so:

- Two workers may still process jobs affecting the same business entity, requiring **idempotency, data-tier locks, or key-based partitioning**.
- Brokers may redeliver unacknowledged messages, so design for at-least-once delivery.
- Increasing worker count does not guarantee global processing order.
- If a workload strictly requires one writer at a time, use a **single consumer** or appropriate partitioning/leader election guarantees.

**Key point:** a queue is a work-coordination tool, **not** a license for multiple processes to write to the same database file without concurrency control.

### 10.3. Partitioning data by replica/job to avoid contention

For independently generated artifacts, have each replica write to a unique destination path:

```text
/output/
  job-101/result.json
  job-102/result.json
  job-103/result.json
```

This ensures no two writers write to the same `result.json`. A downstream aggregation step can build an index/manifest from completed results. If a shared manifest is updated concurrently, protect that aggregation step separately.

Use **stable, non-sensitive job IDs** rather than relying solely on replica indices, since scaling up/down and recreates change instance identities.

### 10.4. Object storage or databases instead of shared mounts

For uploads across multiple hosts, object storage with unique keys, versioning, and conditional writes is often better than a shared NFS directory. Still verify the **actual semantics** of your chosen service: overwrite preconditions, read-after-write consistency, multipart uploads, ACLs, limits, and error handling.

Do not move data from a volume to object storage just to "dodge an error" while ignoring identity, transactions, or access controls. **Choose a protocol whose consistency contract fits the business logic.**

## 11. Scaling and multi-host filesystems: where people over-infer

In typical workflows, Docker Compose manages containers on **the Docker Engine the CLI talks to**. Named volumes using the `local` driver are scoped to that Engine/host. Across two different Engines:

```text
Host A: project_data  -> /var/lib/docker/volumes/... on Host A
Host B: project_data  -> /var/lib/docker/volumes/... on Host B
```

Two volumes **with the same text name** do not automatically share physical data. With NFS, CIFS, or distributed storage plugins, two hosts **may** see the same backend, but mountability, writes, locking, and durability must be guaranteed by the storage product and application.

### 11.1. Three layers of guarantees to separate

| Question | Who is responsible? |
| --- | --- |
| Can the container mount the data source? | Docker Engine, volume driver, filesystem, credentials |
| Do hosts/containers see the same bytes? | Storage topology, driver, coherence/cache semantics |
| Do concurrent writers produce correct results? | Application concurrency model, transactions/locking, and backend semantics |

A "yes" to "can it mount?" **does not** answer the other two.

**Do not mentally attach access modes like `ReadWriteMany`/`ReadWriteOnce` to Compose volumes and assume Compose enforces them.** Concepts from other orchestrators/storage APIs do not automatically become guarantees of `volumes:` in Compose. Read the official docs for your exact driver/orchestrator.

### 11.2. Fencing matters when a stale leader wakes up

Suppose two services use a lease-based distributed lock so only one writer is active. Writer A acquires the lock and stalls; the lease expires and Writer B acquires the lock. If Writer A wakes up and **still writes**, data can be corrupted even though "at any instant" only one lease was valid.

Systems need the ability to reject writes from **stale writers** using fencing tokens/epochs or proper coordination protocols. That is why you should never build HA databases out of a simple lock file on a shared NFS volume.

## 12. Methodical concurrency testing

A test that scales to N and checks that containers are `running` **does not prove** data correctness. You must assert content invariants after all workers finish.

### 12.1. Recommended test matrix

| Scenario | How to set up | What to verify |
| --- | --- | --- |
| 1 writer | `--scale writer=1`, skip 2-writer barrier or use single-writer mode | Contention-free baseline |
| 2 writers reading stale value | `unsafe` lab with barrier | Lost update occurs: final 1 instead of 2 |
| 2 writers with cooperative lock | `locked` lab | Final 2 if both jobs succeed |
| 1 writer ignoring the lock | Mix locked and unlocked writers (in an isolated lab) | Advisory locking does not protect against non-cooperating writers |
| Reader reading during write | Writer writes a large file without atomic publish | Partial/incomplete reads can occur |
| Recreate one replica | Keep source volume, recreate container | Data persists; ensure retries do not duplicate writes |
| Change project name | New project with regular named volume | Different data due to project-scoped volume |
| Host storage out of space | Isolated test env with quota | App reports write errors and preserves consistency? |
| Replica crash mid-operation | Intentionally kill disposable lab process | Recovery, retry, idempotency, lock release |
| Run on different volume driver | Staging test on real backend | Locking, latency, rename, fsync, quota semantics |

**Test safety:** never test crashes, disk exhaustion, truncation, or file deletion on production volumes. Destructive tests must use strictly disposable projects/volumes with clear ownership.

### 12.2. Track both logs and outcomes

Signals to collect:

- Whether each replica **started/finished and its exit code**.
- How many operations were requested versus how many actually succeeded.
- Final values in the data store and business invariants.
- Lock wait time, retry counts, and timeout errors.
- I/O latency, memory/CPU pressure, OOM logs, and healthcheck failures.

In the lab, `counter=1` is meaningful only after verifying **both writers exited 0**. In real systems, an invariant like "completed jobs equal acked jobs" may also require accounting for duplicates/retries.

### 12.3. Parallel CI also needs per-project volume isolation

If two independent CI jobs both use:

```yaml
volumes:
  test-data:
```

and each runs `docker compose -p ci-job-a` and `docker compose -p ci-job-b`, they normally get two distinct Compose-managed named volumes. But if changed to:

```yaml
volumes:
  test-data:
    external: true
    name: shared-test-data
```

both projects access the same named external volume and break test isolation. Likewise, bind-mounting a shared host directory breaks isolation.

**Distinct project names are only the first step.** Audit `external`, `name`, bind host paths, published ports, and image tags to ensure CI jobs do not collide.

## 13. Diagnosing errors caused by scaling replicas and volumes

| Symptom | Possible cause | Investigation / fix |
| --- | --- | --- |
| Compose refuses to scale to 2 | Fixed `container_name` present | Remove fixed container name; use service DNS/labels |
| Second replica fails with `port is already allocated` | Two replicas publish the same host port | Remove ports on workers/backends; add proxy or dynamic ports |
| Two writers write yet counter is below write count | Lost update, missing transactions/locks | Reproduce with barrier; use DB atomic updates or suitable locks |
| JSON file occasionally empty or malformed | Concurrent truncate/partial write | Single writer or atomic publish + versioning |
| Replica B cannot see Replica A's file | Separate anonymous volumes, wrong project/host, or mount path | Inspect `.Mounts`, compare source/target |
| Replica on another host cannot see data | `local` named volume lives on two different Engines | Design shared backend/driver or use a data API |
| External volume mounts yet multi-writer fails | Backend lacks required locking/consistency | Check storage docs; never infer safety from mount success |
| Second PostgreSQL replica fails to start | Shared PGDATA or volume/port conflict | **Never scale PostgreSQL on the same PGDATA** |
| SQLite reports `database is locked` | Writer contention, timeouts, or incompatible filesystem | Check transactions/WAL/busy timeout; consider a DB server |
| Redis snapshots/AOF behave strangely | Multiple Redis instances writing the same directory | Separate data dirs; use proper Redis HA/clustering |
| RabbitMQ node ID/data directory conflict | Scaling broker sharing one volume | Give each broker node its own identity and storage |
| `:ro` set yet reader sees changing data | Another writer has an RW mount | Read-only mount does not provide a snapshot |
| File lock works locally yet fails on NFS | Different lock/coherence semantics | Check driver docs, test on real backend, use distributed coordination |
| Adding replicas doesn't increase throughput | Lock/disk/DB contention, CPU throttling | Measure IOPS, lock wait, resource saturation; shard/single-writer |
| Changing project name leaves DB "empty" | New project-scoped volume created | Inspect old volume; do not delete data hastily |
| `down -v` destroys data | Project named volumes deleted | Restore backups; never use `-v` to debug concurrency |
| `docker compose restart` doesn't change mounts | Restart does not apply updated container specs | Use `docker compose up -d SERVICE` to recreate when needed |
| Flaky CI results | Race conditions, external/shared host paths, tests lacking barriers | Isolate projects/volumes and write invariant-checked stress tests |

### 13.1. Safe diagnostic sequence

1. **Right project?** Check `docker compose -p NAME ps -a` and the actual project name.
2. **How many actual replicas?** Check `docker compose ps -a SERVICE`, states, and exit codes—not just desired config.
3. **Same mount source?** Use `docker inspect` on `.Mounts`, checking `Type`, `Name`, `Source`, `Destination`, and `RW`.
4. **Who is writing?** Identify owning processes/apps, file paths, and truncate/rename/delete operations.
5. **Is the data source protected?** Are proper transactions, advisory locks, leases, or optimistic versioning in place?
6. **Which volume backend?** Local driver, bind, NFS, CIFS, or plugin—what are its locking/rename/durability guarantees?
7. **What reproduces the bug?** Use dummy data and isolated barrier/stress tests; never corrupt real volumes.
8. **Timing and resources?** Inspect latency, IOPS, CPU/mem, network, retries, and healthchecks.
9. **Fix at the data model:** choose single writer, DB server, queue, sharding, or supported storage rather than just bumping retries.
10. **Clean up safely:** never run `docker system prune`/`volume prune` or `down -v` on uninventoried data.

### 13.2. Useful inspection commands

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 writer
docker compose ps -aq writer
docker volume ls
docker stats --no-stream
```

To inspect mounts on a specific container:

```bash
docker inspect <CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

Never paste full `docker inspect`/`config` output into uncontrolled channels when a stack uses secrets. Metadata and environment variables can contain sensitive data; share only reviewed mount/status fields.

## 14. Design checklist before scaling a data-writing service

- [ ] I know which services are **stateless** and which own persistent data.
- [ ] I understand `--scale` creates multiple containers but **does not** split volumes per replica.
- [ ] Which mounts share a source/target and which are per-container anonymous volumes?
- [ ] If using named volumes, are the project name and storage driver configured as designed?
- [ ] If using external volumes/bind mounts, could multiple projects/hosts accidentally share one source?
- [ ] Can multiple writers touch **the same file, manifest, index, or DB directory**?
- [ ] If writing concurrently, do I have transactions/locking/atomic operations with suitable semantics?
- [ ] If using `flock`, do all writers cooperate and does the underlying filesystem truly support it?
- [ ] If multi-host HA is needed, do I have product-appropriate storage/replication/fencing?
- [ ] I am **not** scaling PostgreSQL on the same PGDATA or Redis/RabbitMQ brokers on the same data directory.
- [ ] API/worker clients talk over DB/queue protocols via service DNS instead of mounting data directories.
- [ ] Scaled services do not declare fixed `container_name` or colliding fixed host ports.
- [ ] Read-only readers have a plan for consistent snapshot/version updates of shared data.
- [ ] Per-replica logs/artifacts use separate paths or centralized collection.
- [ ] At least two writers were tested against clear invariants with **both verified to complete**.
- [ ] IOPS, CPU/RAM resources, latency, and per-replica concurrency limits were checked.
- [ ] Important named volumes are backed up; `down -v` is never used to fix concurrent-write bugs.
- [ ] CI uses isolated projects/volumes with no unintended shared bind paths or external volumes.
- [ ] Sensitive data does not leak into logs, broad mounts, or untrusted user-supplied code.

## 15. Self-check exercises and answers

**Q1.** When running `docker compose up -d --scale worker=3 worker` with `volumes: ["shared:/data"]`, does Compose create three separate `shared` named volumes per replica?

**Answer:** No. Within the same Compose project and Docker Engine, all three replicas normally mount **the same logical named volume source** `shared` at `/data`. Volumes are not automatically cloned per replica.

**Q2.** What happens if you change it to `volumes: ["/data"]` instead?

**Answer:** Docker creates an anonymous volume for each container's `/data` mount, so replicas usually get separate data sources. It is unsuitable for shared data and lacks a stable name to reattach automatically after `down/up`.

**Q3.** Why do two writers both doing `read 0` then `write 1` lose an increment?

**Answer:** Because read-modify-write is non-atomic and unserialized. Both writers compute from the same stale snapshot; the final result is 1 instead of 2.

**Q4.** Does `read_only: true` on three web replicas guarantee they all see an immutable snapshot?

**Answer:** No. It only forbids writes through those readers' mounts. Another writer with RW access can still modify the source; versioning/atomic publishing/snapshots are needed as required.

**Q5.** Does an external volume automatically allow sharing across multiple Docker hosts and multiple writers?

**Answer:** No. `external: true` only changes resource provisioning/lifecycle policy. Multi-host mounts and concurrency depend on the storage driver/backend and software.

**Q6.** Why must you not scale PostgreSQL to two servers sharing `pgdata:/var/lib/postgresql/data`?

**Answer:** A PostgreSQL server requires exclusive management of its data directory for database consistency. Two servers opening the same PGDATA is not replication/HA and risks startup refusal or data corruption.

**Q7.** How should multiple API servers share PostgreSQL?

**Answer:** API replicas connect **over the network to a single DB service** and use SQL transactions/atomic updates; never mount PGDATA into APIs.

**Q8.** `docker compose up -d --scale api=2` fails even though the API writes no files. What else could cause it?

**Answer:** Fixed `container_name` or `ports` sharing the same host published port across both replicas, as well as resource/health/startup failures.

**Q9.** In the lab, does `counter=1` prove a lost update if only one writer container ran?

**Answer:** No. You must confirm both replicas ran and exited 0, both read 0, and both wrote 1. The final value alone is insufficient.

**Q10.** Why does `flock` produce a final value of 2 in the lab?

**Answer:** Both writers cooperatively acquire an **exclusive lock on the same lock file inside the shared volume** and hold it across READ/MODIFY/WRITE, preventing overlapping updates on a local filesystem supporting locking.

**Q11.** Does `flock` make PostgreSQL HA when two servers share PGDATA?

**Answer:** No. An external lock you add does not replace PostgreSQL's internal locking, WAL, recovery, and replication protocols. Never use it to justify sharing PGDATA.

**Q12.** With RabbitMQ, does scaling worker consumers mean scaling brokers on a shared directory?

**Answer:** No. Multiple workers connect to queues via AMQP; broker clustering/storage is separate and must not be built by having multiple brokers write to one data directory.

**Q13.** Why can two CI jobs with different `-p` names still overwrite each other's artifacts?

**Answer:** If both bind-mount the same host path or use the same external volume, they still share a data source outside the project. Project names do not isolate those resources.

**Q14.** Does renaming a temporary file onto `report.json` resolve all conflicts between two writers?

**Answer:** No. It helps readers avoid seeing a half-written file on supporting filesystems, but two writers can still overwrite each other's output; ownership/versioning/transactions/locking are still needed.

**Q15.** For a PostgreSQL counter, should you do an unlocked `SELECT value` followed by `UPDATE value=<old + 1>`, or `UPDATE ... SET value=value+1`?

**Answer:** Updating directly inside a DB transaction avoids the lost update of reading outside a transaction and writing from a stale snapshot. Still handle transaction errors and retries under the chosen isolation level.

**Q16.** When scaling from 2 to 10 replicas while every write waits on one file lock, will write throughput necessarily increase?

**Answer:** No. The lock can become a bottleneck while 10 replicas increase CPU/memory/I/O overhead. Measure and consider sharding or a database/queue suited to the workload.

**Q17.** Does a `local`-driver named volume automatically sync data across two Docker hosts just because the name matches?

**Answer:** No. Identical names on two Engines do not mean a shared backend; you need a suitable storage topology or to go through a service/data API.

**Q18.** Why is `docker compose down -v` the wrong fix when suspecting a data race condition?

**Answer:** It can delete named volumes, causing data loss without fixing concurrency logic. Inspect mounts, protect writes, and back up before making changes.

## 16. Summary

- **Scaling multiplies containers, not named volumes.** If a service declares `shared:/data`, replicas within a project/Engine can view and write to the same filesystem.
- **Named volumes, bind mounts, and external volumes** can all act as **shared data sources**; anonymous volumes are usually per-container. They differ in lifecycle and naming, and **none provide transactions automatically**.
- **Multiple RW mounts do not mean safe multi-writer access.** Lost updates, truncations, metadata races, and lock conflicts remain the application's responsibility to solve.
- **Read-only mounts** restrict writes from a given container, but do not provide a consistent snapshot if another writer modifies the source.
- **File locks only work when all writers cooperate and the backend supports them.** Never assume local `flock` works as a distributed/multi-host lock.
- **Never let multiple PostgreSQL/Redis/RabbitMQ servers write to the same data directory.** Scale clients/workers over service protocols; design database/broker HA properly per product.
- **Prefer single write ownership, database transactions, optimistic versioning, or queues** for business state. Partition output paths by job/replica for artifacts.
- **Check ports, `container_name`, and total resource load when scaling**, alongside volume risks.
- **Tests must verify invariants and confirm all replicas completed**, not just check that containers are running or read a single final value.
- **Never use `down -v` to resolve race conditions.** Named volumes holding valuable data need backups/restores and clear ownership.

### Official references

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Compose file: Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — docker compose up, including --scale](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose services: container_name](https://docs.docker.com/reference/compose-file/services/#container_name)
- [Docker Docs — Compose resource constraints](https://docs.docker.com/reference/compose-file/services/#mem_limit)
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html)
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html)
- [Redis — Documentation](https://redis.io/docs/latest/)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)

When evaluating a scaling plan, do not ask only **"can we create N replicas?"**. Ask **"where does each replica read/write, what is the source of truth, who owns update rights, and what mechanism guarantees concurrent updates do not conflict?"**. Docker Compose provides a reproducible environment to test those assumptions; correctness under concurrent writes must still come from a well-designed data model, storage backend, and application protocol.
