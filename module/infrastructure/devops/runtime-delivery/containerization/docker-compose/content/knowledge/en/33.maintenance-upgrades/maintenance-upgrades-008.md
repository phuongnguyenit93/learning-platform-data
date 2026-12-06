# Periodic Review of Data Limits, Logs, Build Cache, and Storage Capacity

## 1. Why Does a Stable Compose Stack Still Need Periodic Review?

An internal application with an API, PostgreSQL, and Redis runs via Docker Compose on a single host. Initially `docker compose up -d --wait` succeeds and every healthcheck turns green. Weeks later, the database grows, containers accumulate logs, developers keep building new images, and backups stay on the same filesystem. Without any significant YAML edits, the host starts reporting `No space left on device`, builds fail, or PostgreSQL fails to write WAL segments.

The hidden hazard is lumping four distinct consumers together under "Docker filled the disk":

1. **Application data:** tables/indexes, uploads, database WAL, named volumes, and bind mounts.
2. **Logs:** stdout/stderr retained by the Docker logging driver, log files inside volumes or on the host, and scheduler logs.
3. **Build cache and images:** BuildKit/builder layers and intermediate results, stale image tags/digests, package manager caches.
4. **Host storage:** the filesystem hosting Docker Root Dir, volume drivers, backup directories, OS logs, inodes, and separate mountpoints.

Running `docker system df` once does not constitute a policy. You need **review cadences, thresholds, owners, baseline records, keep/delete decisions, and controlled execution procedures**.

The lesson **"Periodic Review of Data Limits, Logs, Build Cache, and Storage Capacity"** sits in the **Maintenance and Upgrades** chapter of module **DEVOPS_DOCKER_COMPOSE**. The module covers declaring and operating multi-container stacks via services, networks, volumes, environment variables, and healthchecks; building reproducible dev/integration-testing stacks; and managing dependencies, secrets, persistent data, and runtime incidents. This topic focuses on the **maintenance cycle**: not merely reading disk numbers, but **evaluating limits and making safe decisions before and after every upgrade**.

**Learning outcomes:**

1. Classify storage types: named volumes, bind mounts, writable layers, images, build cache, Docker stdout logs, application file logs, and backups.
2. Explain how "limits" differ from "monitoring" and "retention", and distinguish which limits Docker Compose can vs. cannot enforce portably.
3. Measure bytes and inodes accurately on the Docker daemon host using `docker system df -v`, `docker volume ls/inspect`, and read-only filesystem tools.
4. Configure the `local` or `json-file` logging driver with rotation, then verify `HostConfig.LogConfig` on live containers.
5. Understand BuildKit/buildx builder caches, how they differ from running images, when cleanup is safe, and why `prune --volumes` is never default maintenance.
6. Define capacity budgets, alert thresholds, review cadences, ownership, and evidence checklists.
7. Run a Compose lab with an API reading a named volume, a **hard-bounded** data generator job, and a Dockerfile demonstrating build cache—touching zero real data.
8. Analyze deltas across two review rounds, forecast growth rates, and decide between capacity expansion or controlled retention.
9. Block rollouts when host headroom is insufficient and document maintenance outcomes post-upgrade.

> **Core principle:** "Reclaimable" does not mean "permitted to delete", "log rotation" does not mean all logs are bounded, and "volume exists" does not mean a backup exists. Periodic reviews must prioritize **data integrity and recoverability** ahead of reclaiming a few gigabytes.

## 2. Map Resources Before Calculating Limits

```mermaid
flowchart TD
    A["Docker Compose project"] --> B["Containers"]
    A --> C["Named volumes and bind mounts"]
    B --> D["stdout/stderr -> logging driver"]
    B --> E["writable layer + tmpfs"]
    B --> F["Application file logs"]
    A --> G["Deployed images"]
    H["BuildKit / Buildx builders"] --> I["Build cache"]
    J["Backup jobs"] --> K["Local dumps/snapshots"]
    C --> L["Filesystem / storage pool"]
    D --> L
    E --> L
    F --> L
    G --> L
    I --> L
    K --> L
    L --> M["Bytes, inodes, IOPS, headroom"]
    M --> N["Metrics + alerts + policy"]
```

On the same host, branches may sit on **different filesystems**. For instance, Docker `data-root` on one partition, backups on a separate mount, and uploads on NFS. Conversely, they may share **one physical disk** and one failure domain. Never sum one table and assume every source competes for the exact same partition.

### 2.1. Storage Inventory Table

| Type | Typical Location | Survives Container Recreate? | Review By |
| --- | --- | --- | --- |
| Image layers | Docker image store | Yes until deleted; pullable if artifact remains | Active use, version/digest, lifecycle |
| BuildKit cache | Builder cache store, backend-dependent | Persists after build; separate garbage collection | Age, size, builder owner, cache policy |
| Container writable layer | Container storage | Usually lost on container recreate | Catching misplaced state writes, layer growth |
| Docker stdout/stderr logs | Logging driver/host/remote sink | Depends on driver and container lifecycle | Rotation, retention, log volume, shipping |
| Named volumes | Local/remote Docker volume driver | Yes unless explicitly deleted | Dataset owner, size trend, backup, filesystem |
| Bind mounts | Host/daemon source path | Follows host path lifecycle | Data type, quota/permissions, retention |
| tmpfs | Memory-backed runtime mount | Not persistent across recreate | Size limit, RAM pressure, ephemeral data |
| App logs in mounts | App-managed volume/bind mount | Yes if mount persists | App logrotate/retention, avoiding duplication |
| DB WAL/indexes | Inside DB volume or dedicated DB layout | Yes if data volume persists | DB growth, WAL/archiving, vacuum/retention |
| Backups | Host path, volume, off-host/object store | Depends on location and policy | Backup age, size, off-host copy, restore test |

**Note:** `docker system df` reports only resources tracked by the Docker Engine backend; it **is not a full map** of bind mounts, external volumes, network filesystems, backup files, or remote log stores.

### 2.2. Container Limits Are Not Host Limits

```yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 256m
    pids_limit: 128
```

These are **memory/PID limits** for the service; they do not:

- Cap a named volume at 256 MiB.
- Limit how many bytes PostgreSQL writes into `/var/lib/postgresql/data`.
- Truncate backup files at 256 MiB.
- Bound the Docker logging driver or BuildKit cache.

Compose resource constraints must match Compose version, Docker Engine, and host cgroup support. Some I/O and storage quota features also depend on storage drivers and OS; never assume portability from a dev laptop to production.

### 2.3. Distinguish Four Easily Confused Concepts

| Concept | Meaning | Examples |
| --- | --- | --- |
| **Limit/quota** | Caps or restricts consumable resources | `tmpfs.size`, `mem_limit`, backend filesystem quotas |
| **Rotation** | Splits and cycles log files by size/count | `logging.max-size` and `max-file` |
| **Retention** | Keeps data by age/count/compliance rules | 7 daily + 4 weekly backups; 30-day app logs |
| **Monitoring/alert** | Tracks trends and warns before thresholds trip | Free disk, inodes, DB size, last backup, cache growth |

A sound system combines all four. For instance, a DB volume lacks a portable Compose disk quota, yet still requires monitoring, business retention, and capacity planning.

## 3. Reviewing Data Limits: Never Treat a Named Volume as Scratch Space

### 3.1. Every Dataset Inventory Must Have an Owner

For every stateful service, document at least:

- **Actual source and mount target:** named volume, bind source, or external storage.
- **Owner:** who decides keep/delete and who owns backups.
- **Data type:** transactions, regenerable cache, uploads, logs, queues, database indexes/WAL.
- **Reproducibility:** build cache can be deleted at rebuild cost; DB transactions cannot.
- **Retention:** is there valid deletion logic at the app/DB layer?
- **Current state:** bytes, inode/file counts where relevant, growth rate, measurement timestamp.
- **Backup/recovery:** RPO/RTO, off-host copies, restore drills, upgrade compatibility.

Never assume a volume named `cache` is safe to wipe. An application "cache" may hold non-reproducible state or unflushed data not yet written to durable storage.

### 3.2. Can Compose Set Disk Quotas Directly on Named Volumes?

With the standard Docker local volume driver, Compose **does not offer a portable byte-quota field** to declare "`db_data` max 20 GiB" across every host. To enforce hard bounds, evaluate:

- Host/infra-configured filesystem quotas or dedicated mounts.
- Storage/volume drivers supporting per-volume quotas or storage classes.
- Logical quotas, retention, or partitioning at the DB/app layer.
- Dedicated storage filesystems monitored separately.

These options depend on Engine/backend; never invent `volumes.db_data.size: 20g` expecting a universal Compose attribute.

### 3.3. PostgreSQL Data Has Multiple Components

A PostgreSQL volume holds:

- Heap data and indexes.
- WAL and transaction/recovery state.
- Temporary files, maintenance workspace, and extension data per config.
- Dead tuples from updates/deletes not yet reclaimed as expected.

**Deleting Docker logs never reclaims DB WAL.** Likewise, `VACUUM`/retention and data-file management are specialized DBA tasks; never manually delete `pg_wal` or run `rm -rf` inside a Docker volume because the host is nearly full.

### 3.4. Separate Business Data from Temporary Caches

| Dataset | Appropriate Limit / Retention | What Must Strictly Be Avoided |
| --- | --- | --- |
| PostgreSQL DB | Capacity plan, DB retention/migrations, backups | Pruning volume while DB is stopped |
| File uploads | Object lifecycle policy or verified host quota | Deleting "old" files still referenced by DB |
| Queue/spool | Backpressure, verified TTL, dead-letter handling | Wiping queues holding unprocessed jobs |
| Package cache | Owner-defined cache expiry/size policy | Lumping with DB data and wiping together |
| Scratch files | tmpfs/quota/TTL, cleanup when job exits | Storing business state in tmpfs |
| Data exports | Business and privacy-driven TTL | Keeping indefinitely inside container layer |

**Pre-change workflow:** read effective `docker compose config`, inspect live mounts with `docker inspect`, and verify backups. Remember changing `-p` renames default named volumes; seeing an empty DB does not prove old data was deleted.

## 4. Reviewing Logs: Local Rotation and Long-Term Retention Are Distinct Problems

### 4.1. Separate Log Sources

```text
Application stdout/stderr
    -> Docker logging driver (local/json-file/journald/remote...)

Application file logs
    -> /var/log/app.log in bind mount/volume or writable layer

PostgreSQL WAL
    -> database storage (NOT Docker logging)

Host/backup scheduler logs
    -> journald/syslog/host files or log collector
```

If a service configures `logging.max-size` yet disk usage keeps climbing, find **which branch** is growing. Stdout logger limits never cap `pg_wal`, dumps, package caches, or separate file loggers.

### 4.2. Using the Docker `local` Logging Driver with Rotation

Example:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

When supported by Engine/Compose:

- `max-size: "10m"` caps log file size per driver rules.
- `max-file: "3"` caps rotated log file count.
- Keep options as YAML strings.

Do not mistake this for an "exact 30 MiB hard cap across all project logs". This is a **per-container/driver** policy; metadata, compression, active files, replica counts, and external log sinks still incur overhead. Long-term log storage belongs in a dedicated log collector/store with its own retention and access controls.

### 4.3. `json-file`, `local`, and Other Drivers

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

`json-file` rotates when explicitly configured. `local` is built by Docker for convenient local logging with rotation and bounded disk footprint. With `journald`, `syslog`, or remote drivers, **verify** what the target backend supports for rotation/retention instead of copying `local` options blindly.

Compose logging settings apply at **container creation**. Editing YAML and running only `docker compose restart` leaves existing containers on old drivers/options. Verify runtime via `docker inspect .HostConfig.LogConfig` and recreate containers within a change window when needed.

### 4.4. Verify Runtime Configuration

```bash
docker compose -p myproject -f compose.yaml config --quiet
docker compose -p myproject -f compose.yaml config

cid="$(docker compose -p myproject -f compose.yaml ps -q api)"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$cid"
```

`myproject` and `api` are illustrative placeholders. **Do not** run against unverified live projects, and never print full `config` if environment secrets exist.

### 4.5. Log Volume Is Also a Signal-Quality Issue

Before bumping `max-file`, ask:

- How verbose is access logging, and are sensitive payloads logged?
- Is a crash loop emitting thousands of stack traces per second?
- Is the app double-logging to both stdout and a file?
- Is a failed log shipper backing up local queues/buffers?
- Do we need sampling, suppression, or structured JSON logs?
- Do audit/compliance rules require retaining logs longer than local rotation keeps them?

**Never edit or truncate files managed by the Docker logging driver directly** under `DockerRootDir` while active. Doing so risks losing evidence and confusing daemon log tracking.

## 5. Reviewing Build Cache: Reproducible Yet Never Pruned Blindly

### 5.1. Distinguish Images, Cache, Containers, and Volumes

| Object | Role | Impact of Deleting |
| --- | --- | --- |
| Deployed image | Artifact holding code/runtime | Future start/recreate must pull/build; artifact might be gone |
| Dangling/unused images | Images unreferenced by containers per CLI criteria | Might still be needed for rollback or audit |
| BuildKit cache | Cached build steps, layers, intermediate results | Slower future builds, higher network/CPU usage |
| Container writable layer | Modified files inside container | Loses state if data was saved in the wrong place |
| Named volume | Databases, app state, caches | Can destroy irrecoverable data |
| Registry cache | Remote CI/registry cache | Different retention/cost model from host cache |

An image "not currently running" can still be an **essential rollback artifact**. Conversely, stale BuildKit cache is rebuildable, yet clearing it slows builds or breaks them in offline environments.

### 5.2. BuildKit and Buildx Have Builder-Scoped Caches

Docker BuildKit/Buildx can use multiple builders (`docker`, `docker-container`, remote drivers, etc.). Inspect cache with:

```bash
docker system df
docker system df -v
docker buildx ls
```

If supported by your Docker/builder version:

```bash
docker buildx du
```

`docker buildx du` displays cache usage for the selected builder on supporting versions; it **does not automatically include cache across every remote builder**. Depending on the builder backend, some cache may not appear completely inside `docker system df`.

**Do not confuse two locations:**

- `~/.cache` or `node_modules/.cache` inside bind mounts/containers/CI workspaces is **application/toolchain cache**.
- BuildKit cache is **build-system cache**, managed per builder/driver.

They have separate lifecycles; pruning build cache does not remove pip/npm caches sitting inside named volumes or user directories.

### 5.3. Cache Policies Should Inventory Before Cleaning

Valid cleanup criteria include:

- Which builder and which owner/team uses it?
- Is cache regenerable—are source registries and internet available?
- Age/last-used, size, and whether multiple projects share the cache.
- Is a release, rollback, or build scheduled right after maintenance?
- Does the host actually face disk pressure, or is someone just wanting things "clean"?
- Is a minimum cache size needed so builds don't degrade severely?

Commands like `docker builder prune`, `docker buildx prune`, `docker image prune`, and `docker system prune` **delete resources**; never run them as the first step of a periodic report. Some accept filters, keep-storage, and prompts, yet semantics vary across versions/drivers and lack a universal portable dry-run.

### 5.4. Never Use `docker system prune --volumes` by Default

```text
DO NOT RUN AS ROUTINE PERIODIC MAINTENANCE:
docker system prune -a --volumes
docker volume prune
docker compose down --volumes
```

These commands can wipe images/volumes or state of stopped projects. "Unused" in Docker metadata does not mean "zero business value". In particular, a database volume may belong to a container **temporarily stopped for maintenance**, still needed to boot back up.

When an approved cleanup campaign runs, enforce inventory, allowlists, backups, scheduling, and explicit scope, then re-verify afterward. For persistent data, rely on owner-managed lifecycle processes rather than daemon-wide pruning.

## 6. Inspecting Host Filesystems: Bytes, Inodes, Mounts, and Docker Root Dir

### 6.1. Start from the Right Host

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker system df -v
```

`DockerRootDir` is the data directory reported by Docker Engine, not permission to edit/delete internal files. With Docker Desktop/WSL2 or remote daemons, `df` on your CLI machine **may not reflect the filesystem holding Docker volumes**. Measure on the actual Engine host/VM and storage backend.

On an authorized Linux Docker host:

```bash
df -h
df -i
```

- `df -h`: free/used filesystem bytes.
- `df -i`: free/used inodes; millions of tiny files can exhaust inodes while bytes remain free.
- If Docker data-root, backups, and bind mounts sit on separate partitions, measure each partition individually.

### 6.2. Reading `docker system df -v` Properly

```bash
docker system df
docker system df -v
```

This shows Engine-tracked images, containers, volumes, and build cache per backend. However:

- Docker shares image layers; summing individual image sizes **double-counts**.
- "Reclaimable" is a technical estimate, **not** business clearance to delete.
- Bind mounts and off-host storage may be excluded from expected totals.
- Disk filled by OS files, backup dumps, or separate VM disks may not show in Docker's breakdown.

Always pair `system df` with filesystem metrics and inventories.

### 6.3. Use `volume ls/inspect` Without Editing Raw Mountpoints

```bash
docker volume ls --filter label=com.docker.compose.project=example-project
docker volume inspect example-project_db_data
```

`example-project_db_data` is illustrative; actual names vary with `-p`, `name:`, or external volumes. Check `docker volume ls` and `docker inspect .Mounts` to confirm source/owner before forecasting or deleting.

For local volumes, `volume inspect` reports driver/mountpoint without necessarily giving total dataset bytes. For databases, pair SQL metrics (`pg_database_size`, table/index sizes) with host filesystem metrics. Never copy or delete live PGDATA files directly on the filesystem.

### 6.4. Never Overlook Inodes, Quotas, and Separate Filesystems

| Symptom | Check | What to Avoid |
| --- | --- | --- |
| `No space left on device` yet `df -h` shows free bytes | `df -i`, quotas, mount type, namespaces | Assuming Docker reported wrongly |
| `docker system df` small yet host full | OS logs, backups, bind mounts, journal, other apps | Running daemon-wide prune |
| DB volume huge despite few rows | WAL/indexes/bloat/maintenance | Deleting WAL manually |
| Image pulls fail | Docker Root Dir filesystem, inodes/registry/network | Swapping image tags randomly |
| Build cache grows after CI | Builder store + image store + CI workspace | Wiping shared builders unannounced |
| Backups fill partition | Backup staging/retention/off-host status | Deleting the last restorable backup |

## 7. Periodic Review Workflow: Measure → Compare Limits → Decide → Record Evidence

This is the core periodic workflow—**distinct** from emergency firefighting after a disk hits 100%.

### 7.1. Suggested Cadence by Impact

| Cadence | What to Review | Output |
| --- | --- | --- |
| Daily/automated | Free disk bytes/inodes, container health, backup age, log/DB growth | Metrics + threshold alerts |
| Weekly | `docker system df`, builder cache size, log/volume growth, failed jobs | Growth drivers and owners |
| Monthly | 30–90 day capacity forecast, quotas/retention, mount audit, image/build cache policy | Approved expansion/cleanup decisions |
| Pre-upgrade | Disk headroom for new image, migrations, temp files, rollback; latest backup | GO/NO-GO checklist |
| Post-upgrade | Actual disk delta, log rate, new images/cache, DB growth, health/backups | Variance report and follow-up |
| Quarterly | Restore drill, retention compliance, cost/storage trends, alert tuning | Recovery proof and updated policy |

These cadences are a **starting framework**. High-write workloads may require minute-level alerts, while small labs need less. Match cadence to growth rate, storage provisioning lead time, and RPO/RTO.

### 7.2. Minimum Fields in Every Review Record

| Field | Meaning |
| --- | --- |
| `observed_at` | Timestamp, timezone, measurement interval |
| `host/context` | Docker daemon/host identity, not just CLI laptop |
| `compose_project` | Relevant project/services |
| `filesystem` | Mountpoint/volume driver and capacity |
| `bytes_free / inodes_free` | Usable headroom |
| `data_bytes` | Dataset/volume/DB size and measurement source |
| `docker_log_policy` | Actual driver/rotation/retention |
| `build_cache_bytes` | Selected builder and scope |
| `backup_age/status` | Last validated backup/off-host copy/restore status |
| `growth_rate` | Delta since prior review, noting data source |
| `forecast/threshold` | Projected threshold breach date, alert conditions |
| `decision/owner` | Keep, optimize, expand, or approved cleanup |

Never put secrets, raw `docker inspect .Config.Env`, or private data into public reports. When comparing JSON configs, extract **non-sensitive fields only**.

### 7.3. Simple Capacity Forecast

Suppose a filesystem has \(F\) GiB free, needs \(H\) GiB reserved for spikes/backups/maintenance, and grows at average rate \(g\) GiB/day with \(g>0\):

\[
T_{\mathrm{days}} \approx \frac{F-H}{g}
\]

**Illustrative** example (not real measurements): 52 GiB free, 20 GiB headroom reserve, growing 2 GiB/day gives roughly 16 days until the reserve threshold. If provisioning more disk takes 10 days, action must start **before** the forecast drops to 10 days.

However, growth is rarely linear: PostgreSQL WAL, full backups, migration index rebuilds, and image pulls create sharp spikes. Add a **peak reserve** matching your workload rather than trusting averages alone.

### 7.4. Metrics Can "Drop" While Risk Increases

A cache prune can make `docker system df` look nicer, yet:

- Subsequent builds must re-download dependencies, costing time and bandwidth.
- Rollback images disappear locally right when a registry outage hits.
- Database disk usage stays unchanged because it lives on another filesystem.
- Backups still haven't shipped off-host.

A successful review is judged by **risk, reproducibility, and headroom**—not gigabytes deleted.

## 8. Lab: A Stack with Log Rotation, Bounded Data Growth, and Build Cache

The lab uses a **Python HTTP service** counting files inside a named volume, a one-shot `seed` service generating a fixed amount of dummy data, and a Dockerfile illustrating build cache. No PostgreSQL is needed because the goal is **measuring and reviewing limits**, not testing SQL or WAL. Once comfortable with the method, apply it to real stacks with DB, API, Redis, and workers.

### 8.1. Safety Scope

- **Use only a testing Docker Engine** authorized to create containers, images, and named volumes.
- Project name `capacity-review-lab` must not belong to any real app or data. If resources already exist, pick another unique name and substitute it consistently throughout the lab.
- Web binds only `127.0.0.1:18085:8000` on the host; no Docker socket, DB port, or full host filesystem mounts.
- Seed writes only to the lab named volume, generating **4 files × 256 KiB = 1 MiB** per batch. Check free space first.
- Do not run `docker system prune`, `docker builder prune`, or `down --volumes` to complete the lab.
- `python:3.12-alpine` must be pulled; the first run uses network and image disk space.
- The lab uses no real passwords/secrets, makes zero Docker daemon config edits, and does not alter global logging drivers.

Before starting:

```bash
docker context show
docker compose version
docker system df

docker ps -a --filter label=com.docker.compose.project=capacity-review-lab
docker volume ls --filter label=com.docker.compose.project=capacity-review-lab
```

If context points to a remote/production Engine or unknown resources already carry that project label, **stop**. `docker system df` is read-only, while `up`/`run` creates resources; confirm the host first.

### 8.2. Directory Tree

Create an empty test folder, e.g., `capacity-review-lab/`:

```text
capacity-review-lab/
├── compose.yaml
├── Dockerfile
└── app.py
```

No host data folder is needed: Docker creates and manages the named volume, preventing accidental writes into a real repo's `./data`.

## 9. `app.py`: HTTP Probe for File Count and Size

Create `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path("/data")


class Handler(BaseHTTPRequestHandler):
    def send_text(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self.send_text(200, "healthy\n")
            return

        if self.path == "/stats":
            files = sorted(DATA_DIR.glob("*.dat"))
            total = sum(path.stat().st_size for path in files)
            self.send_text(
                200, f"files={len(files)} bytes={total}\n"
            )
            return

        self.send_text(404, "not-found\n")

    def log_message(self, fmt: str, *args: object) -> None:
        print("ACCESS " + (fmt % args), flush=True)


print("web listening on 0.0.0.0:8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Two points to note:

- `/stats` reports **only bytes of `*.dat` files in one directory**. It **does not** replace `df` or filesystem quotas, nor does it count image cache, Docker logs, or backups.
- `log_message` writes access logs to stdout, which Docker `logging` collects; we will verify rotation metadata **without** trying to generate gigabytes of logs.

This app has no authentication and is strictly for a loopback lab. Never expose filesystem-reporting endpoints publicly in production.

## 10. Dockerfile: Test Image and Cache-Busting Point

Create `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ARG BUILD_MARK=initial
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/app
COPY app.py /opt/app/app.py

RUN mkdir -p /data \
    && printf '%s\n' "$BUILD_MARK" > /opt/app/build-mark.txt

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/opt/app/app.py"]
```

Characteristics:

- `ARG BUILD_MARK` feeds a `RUN` step during build. Changing the mark and rebuilding forces the builder to recalculate layers/cache.
- `PYTHONDONTWRITEBYTECODE=1` stops Python writing `__pycache__`, convenient for read-only rootfs.
- `/data` is created in the image, then overlaid by a read-only named volume on `web`.
- `web` runs as UID 10001 and only **reads** lab data; `seed` runs separately to write into the volume.
- Building requires base image/network access. The new layer is tiny; never expect cache to grow by a fixed size on each mark.

In production pipelines, images must be built/tested/pushed/pinned by digest or managed release artifacts; this tag and build arg are for lab use only.

## 11. Complete `compose.yaml`: `web` Service and Profiled `seed`

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: capacity-review-web:lab
    ports:
      - "127.0.0.1:18085:8000"
    read_only: true
    user: "10001:10001"
    mem_limit: 128m
    pids_limit: 64
    tmpfs:
      - /tmp:size=16m
    volumes:
      - type: volume
        source: review_data
        target: /data
        read_only: true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    logging:
      driver: "local"
      options:
        max-size: "2m"
        max-file: "2"
    restart: "no"

  seed:
    profiles: ["maintenance"]
    image: python:3.12-alpine
    environment:
      BATCH_ID: "${BATCH_ID:-round-a}"
    volumes:
      - type: volume
        source: review_data
        target: /data
    read_only: true
    tmpfs:
      - /tmp:size=16m
    command:
      - python
      - -u
      - -c
      - |
        import os
        import re
        from pathlib import Path

        batch = os.environ.get("BATCH_ID", "round-a")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}", batch):
            raise SystemExit("BATCH_ID must be 1-24 safe characters")

        folder = Path("/data")
        per_file = 256 * 1024
        count = 4
        for number in range(count):
            target = folder / f"{batch}-{number:02d}.dat"
            try:
                with target.open("xb") as output:
                    output.write(b"x" * per_file)
                print(f"CREATED {target.name} {per_file}", flush=True)
            except FileExistsError:
                print(f"EXISTS {target.name}; left unchanged", flush=True)
        print("SEED_COMPLETE", flush=True)
    logging:
      driver: "local"
      options:
        max-size: "2m"
        max-file: "2"
    restart: "no"

volumes:
  review_data:
```

### 11.1. Design Rationale

| Component | Purpose |
| --- | --- |
| `web` | API reading the volume and emitting observable logs |
| `seed` with `maintenance` profile | Manual job, not auto-started with `up web` |
| Regex-validated `BATCH_ID` | Prevents path traversal or arbitrary long filenames |
| `4 × 256 KiB` | Bounds new bytes per batch, avoiding huge files |
| `open("xb")` | Creates only non-existent files; never overwrites matching names |
| Named volume `review_data` | Separates lab data from repo source and container writable layer |
| `web.volumes.read_only` | Web reads only; seed performs writes |
| `read_only` + `tmpfs` | Prevents storing business data in container writable layers |
| `local` log driver | Enables rotation for both services' stdout/stderr |
| `mem_limit`/`pids_limit` | Demonstrates resource limits **are not** disk quotas |

`seed` can still modify data inside **the lab's named volume**; run it only after confirming project name and volume ownership. `read_only: true` on `seed` locks its rootfs, **not** the `/data` volume mount.

This script bounds only **the data this script creates**. It imposes no hard quota on the volume: other processes with write access can add data. Never use it as production upload governance.

### 11.2. `profiles` Is Not Access Control

The `maintenance` profile prevents `seed` from starting in ordinary `up web`. Anyone with Docker daemon access can still invoke the service by name or enable the profile.

Never treat profiles as role-based access control. In production, jobs creating/deleting data need proper authorization, reviews, audits, and distinct identities.

## 12. Lab A — Validate Model Then Launch `web`

### 12.1. Validate YAML and Effective Config

Inside `capacity-review-lab`:

```bash
docker compose -p capacity-review-lab -f compose.yaml config --quiet
docker compose -p capacity-review-lab -f compose.yaml config
```

Verify in output:

- `web` publishes exactly one port `127.0.0.1:18085:8000`.
- `review_data` is a named volume, with no `./data` host bind mount.
- `web` mounts `/data` read-only; `seed` mounts it writable.
- `logging.driver=local`, `max-size=2m`, `max-file=2`.
- `web.mem_limit=128m` and `pids_limit=64`; **they do not limit disk**.
- `seed` carries profile `maintenance`, absent from default `up web`.

`config --quiet` creates no volumes, images, or containers, and does not verify free host ports or disk space; check host/context and project owner in Section 8 first.

### 12.2. Build with the First Mark

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  build --build-arg BUILD_MARK=round-a web

docker system df -v
```

Expect image `capacity-review-web:lab` to be built from the lab Dockerfile; build cache may appear/grow depending on the BuildKit backend, prior builds, and cache state. **Do not** expect cache to increase by exactly 1 MiB or any fixed constant.

### 12.3. Start and Verify `web`

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  up -d --wait --wait-timeout 90 web

docker compose -p capacity-review-lab -f compose.yaml ps -a

curl -fsS http://127.0.0.1:18085/healthz
curl -fsS http://127.0.0.1:18085/stats
```

Initially `/stats` should return:

```text
files=0 bytes=0
```

for a brand-new named volume. If different, stop and verify volume/project ownership—it may not be an empty lab.

`--wait` waits for running/healthy status per Compose healthcheck; it does not check data correctness inside the volume. On PowerShell, use `curl.exe` if `curl` is aliased. If your CLI lacks `--wait`, run `up -d web` and poll `ps`/health rather than assuming a fixed sleep suffices.

### 12.4. Compare Runtime Config Against YAML

Bash/zsh:

```bash
web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{json .HostConfig.LogConfig}}' "$web_id"
docker inspect --format '{{json .Mounts}}' "$web_id"
docker inspect --format '{{.HostConfig.Memory}}' "$web_id"
docker inspect --format '{{.HostConfig.PidsLimit}}' "$web_id"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$web_id"
```

On PowerShell 5.1, run `docker compose -p capacity-review-lab -f compose.yaml ps -q web` to capture the ID into `$webId = ...`, then run `docker inspect --format ... $webId`.

Inspect:

- `HostConfig.LogConfig.Type` and `Config`: `local` driver and options.
- `Mounts`: `Type=volume`, `Destination=/data`, `RW=false` for `web`.
- `HostConfig.Memory` is the applied memory limit in bytes, not volume capacity.
- `HostConfig.PidsLimit` and `ReadonlyRootfs` match design.

**If `config` looks right yet `inspect` disagrees**, the container was not recreated, you are on a different Engine context, or project name/file set drifted. `restart` is not the way to update logging or mount configs.

## 13. Lab B — Conduct Two Review Rounds Separated by a Batch

### 13.1. Round 0: Record Baseline Before Changes

In terminal:

```bash
docker system df
docker system df -v
docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab

curl -fsS http://127.0.0.1:18085/stats
```

In your review log, record timestamp, Engine context name, real volume name, Engine-reported figures, and `/stats`. `docker system df` numbers are **Engine-wide**: if other projects run on the host, those figures do not isolate the lab's exact footprint.

### 13.2. Round 1: Generate Batch A Data

Run the one-shot profiled job:

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps seed

curl -fsS http://127.0.0.1:18085/stats
```

Since `BATCH_ID` defaults to `round-a`, a fresh volume gets 4 files of 262,144 bytes each:

```text
files=4 bytes=1048576
```

If different, inspect `CREATED`/`EXISTS` output, real named volume, permissions, and preexisting files. Never delete the whole volume just to "make the numbers look nice".

### 13.3. Round 2: Add Only One New Named Batch

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps -e BATCH_ID=round-b seed

curl -fsS http://127.0.0.1:18085/stats
```

With both batches fresh and no other files:

```text
files=8 bytes=2097152
```

Logical lab data delta is **1 MiB**. Actual filesystem usage may differ slightly due to filesystem blocks, metadata, Docker volume overhead, and concurrent processes. Compare `/stats` strictly against its own definition rather than treating it as total Disk Usage.

### 13.4. Re-Running Same Batch Creates No Extra Data

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps -e BATCH_ID=round-b seed

curl -fsS http://127.0.0.1:18085/stats
```

Because the job uses `open("xb")`, it prints `EXISTS` for existing files without overwriting. On re-run, `/stats` stays flat assuming no external writes occurred.

This pattern illustrates **idempotency for a file generator**; real production systems must handle concurrency, atomic writes, quotas, rollbacks, mid-batch failures, and business consistency.

### 13.5. Build a Two-Round Review Table

| Field | Baseline | After Round A | After Round B |
| --- | --- | --- | --- |
| Project/context | Fill per host | Unchanged | Unchanged |
| `/stats files` | 0 (fresh) | 4 | 8 |
| `/stats bytes` | 0 (fresh) | 1,048,576 | 2,097,152 |
| Engine Docker bytes used | Measure | Measure | Measure |
| Disk free bytes/inodes | Measure on exact host | Measure | Measure |
| Logging driver/options | `local / 2m / 2` | Unchanged | Unchanged |
| Build cache size | Measure per builder | Unchanged | Re-measure |
| Decision | Baseline | Intentional growth | Keep data, no prune needed |

This table **tracks a hard-bounded workload**, not production thresholds. On a real system, even a 1 MiB jump paired with abnormal transaction spikes or failing backups demands investigation.

## 14. Lab C — Safely Generate Logs and Check Rotation Without Filling Disk

### 14.1. Emit Some Access Logs

```bash
curl -fsS http://127.0.0.1:18085/healthz
curl -fsS http://127.0.0.1:18085/stats
curl -fsS http://127.0.0.1:18085/stats

docker compose -p capacity-review-lab -f compose.yaml \
  logs --timestamps --tail=30 web
```

Expect `ACCESS ...` lines from the Python app. Do not generate >2 MiB of logs just to "watch rotation happen": in this lesson, **verifying the model and runtime `LogConfig`** proves the configuration. Stress-testing log rotation under load belongs in an isolated sandbox Engine with quotas and monitoring.

### 14.2. Scope Limits of the Output

`docker compose logs` displays only logs accessible via the Docker logging driver. It misses:

- Separate file logs written by the app to a volume.
- PostgreSQL WAL or database transaction logs.
- Host cron/systemd timer logs.
- Logs already shipped off-host.

If a container is deleted or the driver rotates old files out, local history is lost. Production requires log shipping and centralized retention per policy.

### 14.3. What Happens When You Edit Logging in YAML?

Suppose `max-size` changes from `2m` to `4m` and you run only `docker compose restart web`. `inspect HostConfig.LogConfig` still reflects the old container. Logging changes require **recreating the container per the Compose model** when permitted, not just restarting.

Never recreate production services solely to experiment with log rotation; schedule changes within approved maintenance windows.

## 15. Lab D — Inspect BuildKit Cache and Images After Two Builds

### 15.1. Capture Builder Info Before Changing Build Args

```bash
docker buildx ls
docker system df
docker system df -v

# Supported depending on Docker/Buildx version:
docker buildx du
```

If `docker buildx du` is unsupported by your CLI or builder driver, record **unavailable** instead of fabricating cache size. Distinguish:

- **Currently selected builder**, starred in `docker buildx ls`.
- Cache records retained by that builder.
- Images visible to `docker images`/Engine.
- Named volumes and Docker logs of created containers.

Build cache may reside in a builder container/volume, in Docker Engine storage, or remotely. Never treat one builder's cache as total host build storage.

### 15.2. Rebuild the Same Dockerfile with Mark B

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  build --build-arg BUILD_MARK=round-b web

docker system df -v
docker buildx ls
```

You changed an input to `RUN`, so the builder must recompute part of the layers/cache. Still:

- Total GB delta may be tiny or invisible due to shared/deduplicated/GC'd layers.
- Tag `capacity-review-web:lab` updates to the newly built image.
- **The running `web` container does not switch images automatically** just because `docker compose build` built a new one.
- `docker buildx du` reflects only the active builder; different backends report differently.

Check running state:

```bash
web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{.Config.Image}}' "$web_id"
docker inspect --format '{{.Image}}' "$web_id"
docker image inspect capacity-review-web:lab \
  --format '{{.Id}}'
```

`Config.Image` is the reference name on the container; `.Image` is the image ID at creation time. The tag now points to a newer ID. Seeing two different IDs is not a storage bug: it shows **the image artifact changed while the container has not been recreated**.

### 15.3. Should You Prune Just to Watch Cache Numbers Drop?

**No.** This lesson asks you to observe and document build costs/effects. Never run `docker builder prune` or `docker system prune` on shared hosts just for clean "before/after" screenshots.

When a team genuinely needs planned cache cleanup:

1. Identify the builder and owner.
2. Snapshot current images/cache/rollback artifacts.
3. Evaluate disk pressure, rebuild times, and registry/network availability.
4. Target only approved scopes, keeping rebuild fallbacks ready.
5. Monitor build times, disk headroom, and errors post-cleanup.

Builder cache is helpful when disk has headroom and builds run often. When disk pressure is high, manage cache via builder GC policies rather than ownerless daemon-wide deletes.

## 16. Lab E — Measure Filesystems and Identify Real Volumes

### 16.1. Inspect Docker Volumes by Project Label

```bash
docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab

web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{json .Mounts}}' "$web_id"
```

Look for the mount:

```text
Type:        volume
Destination: /data
RW:          false       (for service web)
Source:      Docker-managed volume mountpoint
```

The actual volume name is typically `capacity-review-lab_review_data`, yet always read Engine output rather than guessing on projects with `name:`, `external: true`, or different Docker contexts.

For local volumes:

```bash
docker volume inspect capacity-review-lab_review_data
```

`inspect` reports metadata like driver/mountpoint/labels, **without guaranteeing total application byte usage**. In the lab, `/stats` reports exact bytes for `*.dat` files defined by the app.

### 16.2. Inspect Engine Disk Usage

```bash
docker system df
docker system df -v
docker info --format '{{.DockerRootDir}}'
```

Never call `docker system df -v` the lab named volume's **exclusive** footprint when other projects share the Engine. Label it **Engine-wide observation**.

### 16.3. Check Bytes and Inodes on a Linux Docker Host

When directly on the **Linux host running the daemon**:

```bash
df -h
df -i
```

Under Docker Desktop, Docker Engine runs inside a VM; running these commands in your host OS/WSL terminal may measure a **different** filesystem from where Docker volumes actually live. If you lack visibility into the VM/host filesystem, document the observation limit rather than claiming laptop `df` reflects daemon capacity.

On Windows/WSL, consult the Docker Desktop dashboard, WSL VM, or host monitoring. Never modify VHDX files or Docker data-root internals directly in the lab.

### 16.4. Compare Before and After Metrics

| Metric | Changes on Seed? | Changes on Build? | Proper Scope Reading |
| --- | --- | --- | --- |
| `/stats bytes` | Yes, +1 MiB/fresh batch | Negligible (data unchanged) | Only `*.dat` files in `/data` |
| `docker system df` local volumes | May increase | Usually not from seed vs. builder | Engine-tracked Docker volumes |
| `docker system df` images | Not directly | May increase/decrease from images/layers | Images/shared layers |
| Builder cache | Not directly | May change | Active builder/backend |
| Host `df -h` | Free may drop | Free may drop | Specific filesystem, including other actors |
| Host `df -i` | Free inodes may drop | May change | Per-filesystem inodes |
| Docker stdout log usage | Minor logs on HTTP/jobs | Build logs live elsewhere | Driver logs and separate retention |

Seeing "free dropped 2 MiB" when the app wrote 1 MiB is not necessarily a bug: filesystem allocation, container metadata, image updates, or other processes contribute. Track timestamps, scopes, and trends instead of forcing columns to match to the byte.

## 17. From Measurements to Operational Budgets for Data, Logs, and Cache

### 17.1. Define a Capacity Budget by Category

**Hypothetical** example for an internal application host:

| Category | Current | Illustrative Budget / Retention | Owner | Action on Threshold |
| --- | ---: | --- | --- | --- |
| PostgreSQL DB/WAL | 18 GiB | Forecast growth; reserve for WAL/migrations | DBA/app owner | Review queries/retention/backups and expand |
| Uploads | 8 GiB | Business lifecycle; never auto-delete | Product owner | Move to object storage or DB-synced retention |
| Docker stdout logs | 0.8 GiB | Per-container rotation + central retention | Platform | Reduce log rate / check collector |
| BuildKit cache | 12 GiB | Age/size GC aligned with build cadence | CI/platform | Audit builder; clean approved cache only |
| Rollback images | 6 GiB | Retain approved release count for rollback | Release owner | Delete only out-of-policy artifacts |
| Local backups | 15 GiB | Stage temporarily until off-host verified | Backup owner | Ship off-host, safe retention |
| Filesystem headroom | 20 GiB | Reserve peak migration/backup + growth | Infra owner | Provision storage before dipping too low |

These numbers **are not Docker Compose fields** and are not enforced by Docker automatically. They form a **capacity budget document** guiding logging, GC, filesystem quotas, and alert configs, tuned to your workload.

### 17.2. Set Two-Dimensional Alerting Policies

Never alert solely on "exceeded 90%". Track:

- **Current thresholds:** free disk bytes, free inodes, log disk share, builder cache size.
- **Growth rate:** bytes/day or week, file count growth, WAL generation.
- **Lead time:** how long it takes to expand disks, resize volumes, offload backups, or handle incidents.
- **Peak reserve:** temporary headroom for image pulls, DB migrations/restores, backup archives, and rollbacks.
- **Alert resolution criteria:** safe headroom restored and growth cause fixed—not just deleting a few files to dip 1% below threshold.

For instance, forecasting threshold breach in 14 days when storage expansion takes 10 days is already an **actionable warning**, even if current free space looks comfortable.

### 17.3. Periodic Data Retention Must Align with Business Rules

For long-lived data:

1. Identify source of truth and classify data.
2. Check retention/compliance rules.
3. Define archive/export, backup, and restore before deletion.
4. Run dry-run reporting affected record/file counts where supported.
5. Obtain data owner approval.
6. After retention runs, verify app behavior, backup freshness, and actual reclaimed space.

A blind `find ... -mtime +N -delete` can break apps if references remain active elsewhere. Enforce retention at a data-aware layer rather than misusing Docker prune for business retention.

## 18. Pre-Upgrade Review: Budget Space for Rollback and Migrations

### 18.1. Image Upgrades Need More Space Than the New Image Size

When pulling a new image, the host temporarily holds:

- The running image kept for rollback.
- The new image, sharing only part of its layers.
- New build cache from CI or host builds.
- Elevated application logs during rollout.
- Temporary files/migrations.
- Staging snapshots/backups or exports for recovery.

If a team budgets only "new image adds 500 MiB" while a migration index rebuild needs 10 GiB of temp space, deployment can fail even though `docker compose config --quiet` passed.

### 18.2. Preflight GO/NO-GO

| Criterion | GO When | NO-GO When |
| --- | --- | --- |
| Image/artifact | Digest/release tested and pullable | Registry unreachable / unapproved tag |
| Docker model | Right `-f`, env, project, mounts, limits/log policy | Service points to wrong volume/path or port |
| Disk headroom | Covers planned peak + reserve | Forecast shows insufficient backup/migration space |
| Inodes | Enough for workload and temp files | Inode pressure unresolved in time |
| Database | Recent backup, migration plan, compatibility | Missing compatible rollback/backup |
| Build cache | Builder understood, no single-cache dependency | Cache cleanup breaks rebuildability |
| Logs/monitoring | Alerts active and evidence captured | Blind to failures or runaway log volume |
| Owner/approval | Accountable owner signed off | Resource ownership unverified |

**Never wipe DB volumes or rollback images just to make room for a new image without a recovery plan.** If headroom is short, expand storage or adjust timing/architecture.

### 18.3. Verify Post-Upgrade Deltas

Using the exact same Docker context and project:

```bash
docker compose -p myproject -f compose.yaml ps -a
docker compose -p myproject -f compose.yaml logs --tail=50
docker system df -v
```

These are command examples; logs can contain sensitive data. In real reports, store only redacted metrics:

- Before/after image IDs/digests.
- Image/cache size changes per builder scope.
- Free disk/inodes before, after, and hours post-stabilization.
- Data volume size and DB WAL growth.
- Restarts/health/error rate and log volume.
- Backup status and rollback readiness.

If post-upgrade log rate spikes sharply, do not simply increase `max-file`. An app bug may be spamming logs and heading for disk exhaustion within hours.

## 19. Sample Maintenance Cycle for a Live Compose Application Host

### 19.1. Preparation

Identify:

1. Host/context, exact project, and Compose file list.
2. Volumes and bind sources carrying business value.
3. Report recipients and cleanup decision-makers.
4. Backup freshness/restore evidence, maintenance windows, and traffic patterns.
5. Active alerts, filesystem capacity, and peak reserves.

Never run a script on a shared Engine scanning/deleting all teams' resources without explicit authorization.

### 19.2. Read, Verify, and Record Only

```bash
docker context show
docker system df -v
docker buildx ls
docker volume ls
docker ps -a
```

This is a **whole-Engine inventory** that may list other teams' projects; respect access boundaries and limit report sharing. Then scope to your project:

```bash
docker ps -a --filter label=com.docker.compose.project=myproject
docker volume ls --filter label=com.docker.compose.project=myproject
```

`myproject` is a placeholder; replace with the verified project. For individual services, inspect effective `config` and container `inspect`.

### 19.3. Review by Source Category

| Question | If "Unknown", Then |
| --- | --- |
| Which volume holds user data? | Do not delete; build inventory and find owner |
| Which logger is active on containers? | Inspect `LogConfig`; never edit raw log files |
| Does build cache belong to a shared builder? | Do not prune; identify teams and job owners |
| Is the latest backup off-host and restorable? | Block risky deletions and data upgrades |
| Which disk is actually under pressure? | Verify exact mountpoint/Engine host; never clean the wrong one |
| Is the rollback image still in the registry? | Keep local image/artifact per policy |
| If cleanup fails, how do we revert? | Not ready to execute cleanup |

### 19.4. Approval and Execution

A valid cleanup request should record:

- Specific resource scope and owner.
- Expected space reclaimed and post-cleanup measurement method.
- Selection criteria (age/usage/labels) and protected exceptions.
- Backup and reproducibility status.
- Operator, timestamp, and approvals.
- Impact detection and rollback/rebuild-from-source plan.

**Never automate daemon-wide prunes simply because cron allows hourly execution.** Automated cache GC can work when configured per isolated builder with keep thresholds and periodic checks.

### 19.5. Close the Feedback Loop

Post-maintenance:

1. Take fresh measurements on **the same host/filesystem/builder**.
2. Verify containers, healthchecks, and integration smoke tests.
3. Confirm backup jobs keep succeeding without lost credentials/artifacts.
4. Record actual space freed or why nothing changed.
5. Update forecasts and the next review date.
6. Re-investigate growth causes if issues recur.

Success means **improving headroom without trading away data, recoverability, or reproducibility**.

## 20. Automate Read-Only Reporting, Never Auto-Prune

### 20.1. Why Separate Reporting from Deletion?

Periodic review jobs read status, usage, and alerts. If that same job automatically wipes images, caches, and volumes past a threshold, a wrong project filter or a temporarily paused container can wipe recoverable resources.

Safe model:

```text
Collector / scheduler
  -> Read metrics, inventory, and capacity trends
  -> Generate report + alerts
  -> Owner classifies keep vs. clean data
  -> Approval + scoped runbook
  -> Separate maintenance execution
  -> Re-measure and archive record
```

Data collection can be automated; decisions to delete data or alter logging/volume/daemon configs require separate access control.

### 20.2. Sample Read-Only Reporting Script for a Linux Host

The script below is **read-only** and can be saved as `review-capacity.sh` in an authorized practice environment. It never creates, stops, or deletes containers:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

project="${1:-capacity-review-lab}"

# Reject empty or malformed project names in reports.
if ! [[ "$project" =~ ^[a-z0-9][a-z0-9_-]{0,62}$ ]]; then
  echo "Invalid Compose project name" >&2
  exit 2
fi

printf 'review_utc=%s\n' "$(date -u +%FT%TZ)"
printf 'docker_context=%s\n' "$(docker context show)"
printf 'compose_project=%s\n' "$project"

echo '--- Docker server identity ---'
docker info --format 'engine={{.ServerVersion}} os={{.OperatingSystem}} root={{.DockerRootDir}}'

echo '--- Docker disk summary (Engine-wide) ---'
docker system df
docker system df -v

echo '--- Builders (Engine/builder scope may differ) ---'
docker buildx ls

echo '--- Scoped containers ---'
docker ps -a --filter "label=com.docker.compose.project=$project"

echo '--- Scoped volumes ---'
docker volume ls --filter "label=com.docker.compose.project=$project"

echo '--- CLI host filesystem (may differ from Docker daemon host) ---'
df -h
df -i

echo 'REVIEW_READ_ONLY_COMPLETE'
```

**Limitations that must be noted right inside reports:**

- `docker system df` and `buildx ls` can reflect **Engine-wide** or multi-project builder resources. Never report them as exclusive to one project.
- `df -h`/`df -i` execute on **the machine running the script**. With a remote Docker Engine or Docker Desktop VM, those numbers **do not necessarily match the filesystem holding Docker Root Dir**.
- This job records point-in-time state, **does not compute trends without prior reports**, and does not verify backups. Connect it to real monitoring/storage inventories in production.
- `docker info` can expose infrastructure metadata; control report storage location, read permissions, and retention.
- If `docker buildx ls` is absent on an older Docker CLI, handle compatibility explicitly rather than assuming the script runs identically everywhere.

### 20.3. Scheduling the Script

On Linux hosts, use an approved cron or systemd timer—for instance, weekly:

```cron
0 7 * * 1 /usr/local/sbin/review-capacity.sh capacity-review-lab
```

This schedule is **illustrative**; it does not install itself or create long-term report archives. Production jobs need explicit PATH, Docker context/credentials, read-only Engine access, secure metric/report delivery, exit-code and "last successful run" alerts, overlap locks, retries, and timeouts.

On Windows hosts, schedulers and `df` equivalents differ; use Docker Desktop/Windows monitoring or collectors running inside the appropriate Linux Engine/VM per policy.

### 20.4. Use JSON Config for Policy Checks Without Dumping Secrets

If CI has `jq` and wants to verify the logger in **the lab**:

```bash
docker compose -p capacity-review-lab \
  -f compose.yaml config --format json |
  jq -e '
    .services.web.logging.driver == "local"
    and .services.web.logging.options["max-size"] == "2m"
    and .services.web.logging.options["max-file"] == "2"
    and .services.web.read_only == true
    and (.services.web.mem_limit != null)
    and ((.services.web.volumes // []) | any(
      .type == "volume" and
      .target == "/data" and
      .read_only == true
    ))
  ' >/dev/null
```

If JSON representation of options varies by Compose version, check `docker compose config --format json` on that version. This is a **policy sample** for the lab service, not a substitute for filesystem or disk-metric validation. Real services may contain sensitive environment values; avoid printing raw JSON models to CI logs.

## 21. Operational Scenario: Host Nearly Full After Several Releases

### 21.1. Situation

Host A runs an API and database. Release images deploy daily, CI occasionally builds directly on the host, API logs spiked due to debug mode, and database WAL grew rapidly from a failing sync job. Dashboard reports:

```text
Disk used: 84% (up 3% in 24 hours)
Inodes:    64%
DB health: healthy
Backup:    recent local copy exists, off-host transfer lagging
BuildKit:  cache holds many old records
Logs:      API spiked after latest release
```

**This is a hypothetical scenario**, not real measurements from any company or reader's machine.

### 21.2. Wrong Investigation Moves

- Running `docker system prune -a --volumes` to "reclaim fastest".
- Manually deleting `pg_wal` because it looks huge.
- Raising `max-file` to retain more logs without fixing the log spike source.
- Deleting the only local backup before verifying off-host upload finished.
- Deleting every non-running image, including the latest rollback artifact.

These actions may drop disk usage briefly while sharply raising the odds of **unrecoverable failure**.

### 21.3. Right Investigation Sequence

1. **Identify failure domains:** do Docker Root Dir, PostgreSQL volumes, backup staging, and OS logs share the same 84%-full filesystem?
2. **Classify growth drivers:** DB/WAL, logging, build cache, images, backups.
3. **Capture metrics:** free disk bytes/inodes, builder cache size, runtime log configs, backups, and last verified off-host transfer.
4. **Slow growth before it hits 100%:** diagnose the WAL-generating sync job and API debug logging with app/DB owners.
5. **Protect recovery:** ensure backups are restorable and rollback images remain accessible.
6. **Evaluate approved cleanups:** genuinely stale/unused cache, logs already backed by external retention, retired artifacts. Each requires approval.
7. **Build capacity forecast:** 84% alone tells half the story; +3%/day growth rate and expansion lead time dictate urgency.
8. **Post-action:** re-measure and confirm DB writes, backup jobs, API health, and error rates.

### 21.4. What to Document in the Postmortem

| Question | Conclusion to Record |
| --- | --- |
| Primary growth driver? | WAL retention from failed archiving, API logs, or cache? |
| Did alerts fire early enough? | Did %-only thresholds ignore growth rate and lead time? |
| What commands ran? | Were any resources deleted, and who approved? |
| Were backups/rollbacks protected? | Which off-host backup was verified restorable? |
| How much space was reclaimed? | Measured on the exact filesystem without double-counting shared layers |
| What follow-up fixes? | Retention, alerting, storage expansion, DB/app bug fixes |

A strong postmortem updates **policies and review loops**, rather than merely writing "cleared cache, error gone".

## 22. Troubleshooting Table: Pinpointing the True Growth Source

| Symptom | Hypotheses to Distinguish | Safe Action |
| --- | --- | --- |
| `No space left on device` | Disk bytes, inodes, quotas, read-only mount | `df -h`, `df -i` on exact host; no reflexive prune |
| `docker system df` small yet host full | Bind mounts, backups, OS logs, other filesystems | Host storage inventory and mountpoints |
| Local volume balloons suddenly | Database WAL/indexes, uploads, app data | App/DB metrics, source inspect, owner review |
| Database healthy yet disk keeps growing | WAL archiving/long transactions/broken retention | DBA investigates and resolves DB-natively |
| Container logs fill fast | Debug level, crash loops, traffic access logs | Logs/rate, `LogConfig`, fix spam at source |
| `local.max-size` set yet disk still climbs | App file logs or DB WAL/backups outside stdout | Identify the right storage category |
| `LogConfig` in inspect differs from Compose | Old container not yet recreated | Schedule controlled recreate |
| `docker compose logs` misses old events | Rotation, container removed, remote driver | Central log retention; collect pre-cleanup |
| Build cache grows after release | Builder created new layers; un-GC'd cache | Buildx builder inventory, age/size/owner |
| `docker system df` misses cache | Separate `docker-container`/remote builder | `docker buildx ls/du` per backend |
| Cleaning builder cache slows builds | Cache was still useful | Reassess GC thresholds and rebuild cost |
| Deleting old image breaks rollback | Rollback artifact unprotected | Retain per release policy and registry digests |
| `docker volume prune` proposes deleting volume | Unattached volume still holds value | Check labels/owners/backups; abort prune |
| App writes files to container rootfs | Lacks appropriate writable mount | Move state to volume or tmpfs per semantics |
| `docker volume inspect` shows no size | Metadata differs from disk usage | App/DB metrics on actual source, host monitoring |
| `df -h` in WSL differs from Docker Desktop UI | CLI host differs from daemon VM | Verify Docker context/daemon disk |
| Low free disk before migration | DB temp/index rebuilds + new image need peak space | Block rollout, expand storage, or replan |
| Backup job dumps larger than expected | Varying compressibility and staging copies | Measure size/rate, reserve space, stream off-host |
| Backup fresh yet off-host upload incomplete | Local copy fails failure-domain policy | Alert and finish transfer/checksum |
| Log rotation active yet compliance needs 90 days | Local files rotate out too early | Central retention / encrypted log store |
| `mem_limit` set yet volume grows large | Memory quota differs from disk quota | Separate filesystem/storage quotas/retention |
| `tmpfs` fills before disk | tmpfs size/RAM cap | Tune scratch workload/quotas carefully |
| Re-running `seed` adds no data | Same `BATCH_ID`, exclusive-create files | Read `EXISTS`; pick new lab ID if needed |
| `seed` cannot write | RO volume mount, permissions, disk full | Check model/inspect/mounts/host; never `chmod` whole volume |
| Web `/stats` differs from `system df` | Different scopes, shared layers/metadata | Document scope; never "reconcile" by deleting data |
| Scheduled review stopped running | Cron/timer/agent failed or Engine perms changed | Alert on last-success; check job exit/logs |
| Disk still 90% after cleanup | Cleaned wrong filesystem/builder or other growth | Verify exact mount/source and growth driver |

### 22.1. How to Use This Table

Never start with "which command frees the most space?". Ask:

1. **Which filesystem/Engine** has the problem?
2. **Who owns** the data?
3. Is the data **reproducible**?
4. What do **backups/rollbacks** protect?
5. Which **read-only command** tests the hypothesis?
6. If cleaning is needed, what is the **smallest approved scope**?

All state-mutating steps belong in dedicated changes/runbooks, never inside periodic measurement scripts.

## 23. Review Questions and Answers

### Q1. Why is `docker system df` insufficient for capacity reporting?

**A:** It inspects only Engine/backend-tracked Docker resources; bind mounts, host backups, OS logs, external storage, and separate builder caches may be omitted or incomplete. Pair with filesystem/inode metrics and inventories.

### Q2. Does `mem_limit: 128m` limit a named volume to 128 MiB?

**A:** No. That is a container memory limit. Standard Compose local named volumes have no portable disk quota field.

### Q3. Why shouldn't "Reclaimable 20 GiB" trigger automatic deletion?

**A:** Docker defines reclaimability technically based on current references, unaware of rollback images or business-critical volumes. Always verify ownership, retention, and backups.

### Q4. Does `logging.max-size` rotate PostgreSQL WAL?

**A:** No. Docker logging drivers control stdout/stderr per supported driver; PostgreSQL WAL is database storage.

### Q5. Why doesn't `docker compose restart` apply new logging settings?

**A:** Restart reuses the existing container; `HostConfig` logging options are fixed at container creation. Recreate under an approved model change.

### Q6. Does `json-file` rotate by default in every setup?

**A:** Never assume so. Check `max-size`/`max-file` options and daemon defaults; other drivers behave differently. Inspect runtime `LogConfig`.

### Q7. What does `docker buildx du` measure?

**A:** Cache usage of the currently selected builder where supported; it does not automatically aggregate remote or other builders. Always record the builder/backend with the measurement.

### Q8. Why might build cache be worth keeping?

**A:** It speeds builds and cuts network/CPU usage; clearing cache slows builds, especially if registries/networks falter. Clean by age/size/owner policy and real disk pressure.

### Q9. Can named volume `review_data` be hard-capped at 2 MiB using a `size` field in Compose?

**A:** There is no universal portable byte-quota field across all local Docker named volumes. The lab generator limits only what it writes itself; enforcing total limits requires filesystem, volume driver, or application quotas.

### Q10. What happens when re-running `seed` with the same `BATCH_ID`?

**A:** For existing files, `open("xb")` raises `FileExistsError`, which the script catches to print `EXISTS` without overwriting. That gives simple lab idempotency.

### Q11. How much do two fresh lab batches add?

**A:** Each batch writes 4 × 256 KiB = 1,048,576 bytes; two fresh batches total 2,097,152 payload bytes. Filesystem allocated blocks may differ.

### Q12. Why might 15% free disk still be too tight for an upgrade?

**A:** Image pulls, DB migrations, backups, and rollbacks require absolute peak headroom; on smaller disks or fast-growing workloads, 15% can run out. Track absolute bytes, peak reserves, and provisioning lead time.

### Q13. Why monitor inodes when free bytes look ample?

**A:** Every file normally consumes an inode; once inodes hit 100%, no new files can be created regardless of free bytes. Many-small-file workloads hit this often.

### Q14. How can cleaning unused images break rollback?

**A:** Older images may be rollback artifacts; if the registry pruned them or network fails, you cannot start the previous release. Retain per release policy and digests.

### Q15. Are build cache and `node_modules` the same thing?

**A:** No. BuildKit cache belongs to the builder; `node_modules` inside volumes/bind mounts is toolchain/app data. Each has its own lifecycle and management tools.

### Q16. Does a successful local backup protect against host failure?

**A:** No. Sitting in the same failure domain means host disk loss destroys both data and backups. Keep off-host copies and run restore drills.

### Q17. Why not run `down --volumes` to free disk while the DB is stopped?

**A:** It can wipe the project's named volume even though the DB was only paused for maintenance. State remains valuable and must be protected.

### Q18. Why doesn't `volume inspect` metadata replace DB size metrics?

**A:** `volume inspect` reports mostly driver, mountpoint, and labels rather than live app/DB byte usage. Combine filesystem/DB metrics with inventory.

### Q19. How do weekly and monthly review cycles differ?

**A:** Weekly reviews catch near-term shifts: cache/log/volume growth. Monthly reviews reassess budgets, forecasts, retention, capacity, and ownership. Adjust frequency to growth speed.

### Q20. A review job logged "PASS" without measuring the Docker daemon host—is that enough?

**A:** No. The script may have measured the CLI laptop or WSL rather than the daemon filesystem. Reports must state exact sources/mountpoints and observation limits.

### Q21. Should age-based retention auto-delete old backups when the last three backups failed?

**A:** No. The oldest copy might be the last restorable backup. Guard retention on verified backup success, off-host checks, and minimum recoverable copies.

### Q22. Why shouldn't you generate huge logs to prove rotation on a shared host?

**A:** It burns disk/I/O and risks disrupting other projects. Checking config and runtime `LogConfig` suffices in the lab; stress testing belongs in isolated quota-bounded sandboxes.

### Q23. After rebuilding, `docker image inspect` gives a different image ID than the container's `docker inspect .Image`—why?

**A:** The tag now points to the newly built image while the running container keeps the image ID from when it was created. That is runtime drift managed during deploy, not a reason to delete cache.

### Q24. When is a periodic review finished?

**A:** When measurements are tied to the exact host/builder/project, checked against thresholds/retention, assigned decisions and owners, and alerts/follow-ups are logged. You do not need to delete something every cycle.

## 24. Checklists: Periodic, Pre-Upgrade, and Post-Upgrade Reviews

### 24.1. Before Collecting Metrics

- [ ] I know which Docker Engine/context is measured; laptop CLI vs. Engine host clearly distinguished.
- [ ] I record timestamps, timezones, and Compose CLI/Engine versions for cross-round comparison.
- [ ] I verified project name, Compose files, `-f` order, and variable/`--env-file` sources.
- [ ] I have read access to the host/builder and avoid touching out-of-scope systems.
- [ ] I know which filesystems/mountpoints back Docker Root Dir, data volumes, bind sources, and backup staging.
- [ ] I never expose secret values, database dumps, or raw `docker inspect .Config.Env` in reports.

### 24.2. Data and Volumes

- [ ] Named volumes and bind mounts have owners, data types, backup policies, and retention.
- [ ] I inspect mount sources/targets/drivers, not just volume names in YAML.
- [ ] I do not confuse `./data` bind mounts with `data` named volumes, or let `-p` shifts spawn stray volumes.
- [ ] I track DB sizes/indexes/WAL and uploads at the app layer, not only `docker system df`.
- [ ] I separate regenerable caches from non-deletable datasets.
- [ ] Data retention jobs use appropriate tests/dry-runs/backups and approvals.
- [ ] Data volumes have off-host backup plans and restore drills where required.
- [ ] I never use `down --volumes`/`volume prune` as reflexive maintenance.

### 24.3. Logs

- [ ] I separate stdout logs, app file logs, DB WAL, and scheduler logs.
- [ ] Running containers carry the approved `HostConfig.LogConfig`.
- [ ] Drivers configure suitable rotation/retention; I never blindly copy `local` options to incompatible drivers.
- [ ] Log volume/rate/error spikes are monitored with owners assigned to investigate spikes.
- [ ] Central log storage exists when compliance needs history beyond local rotation.
- [ ] No sensitive secrets/PII are written into logs or public reports.
- [ ] I never manually truncate/delete raw daemon-managed Docker log files.

### 24.4. Images and Build Cache

- [ ] I separate running images, rollback images, builder cache, and package/app caches.
- [ ] Active buildx builder and backend are recorded alongside cache measurements.
- [ ] I never report one builder's cache size as total cache across all builders.
- [ ] I know which caches are shared with CI/other teams and the rebuild cost of clearing them.
- [ ] Before pruning, scope, owner, approval, retention, and rollback exceptions are verified.
- [ ] Cache cleanup success is judged by headroom and post-maintenance CI build times, not gigabytes freed.

### 24.5. Storage, Quotas, and Forecasting

- [ ] I track free bytes and free inodes on the Docker daemon host's exact filesystems.
- [ ] I inspect separate filesystems if DB volumes/backups/logs sit on dedicated mounts.
- [ ] I know `mem_limit`/`pids_limit` do not cap named volume disk usage.
- [ ] I rely on disk quotas only where the storage backend/filesystem supports and verifies them.
- [ ] I track trends across cycles and reserve peak headroom for backups and migrations.
- [ ] Alert thresholds factor in both growth rate and storage provisioning lead time.
- [ ] `docker system df` is never the sole input to capacity budgeting.

### 24.6. Pre/Post-Rollout

- [ ] Sufficient headroom exists for the new image, rollback artifact, migrations, and temporary data.
- [ ] Latest backup is verified restorable within RPO/RTO.
- [ ] GO/NO-GO triggers exist if disk/inodes run low or image pulls fail.
- [ ] I never delete rollback images/volumes just to squeeze in a new release.
- [ ] Post-rollout, I compare image IDs, log rates, data volume growth, disk deltas, health, and business tests.
- [ ] Maintenance logs capture owners, decisions, follow-ups, and next review dates.
- [ ] Monitoring scripts stay read-only; mutating/deleting commands follow separate change control.

## 25. Controlled Lab Cleanup: Without Touching Other Projects' Data

### 25.1. Collect Evidence Before Stopping

Inside `capacity-review-lab`:

```bash
docker compose -p capacity-review-lab -f compose.yaml ps -a
docker compose -p capacity-review-lab -f compose.yaml \
  logs --timestamps --tail=40 web

docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab
docker system df
```

If writing down practice results, save sanitized metrics: app file/byte counts, logging driver/options, image IDs, Docker Root Dir/Engine scope, and timestamps. Never attach real data or secrets.

### 25.2. Stop Only the Lab Project's Containers and Networks

After confirming project labels and ownership:

```bash
docker compose -p capacity-review-lab -f compose.yaml down
```

By default, `down` tears down project-managed containers and networks while **preserving named volume `review_data`**. Image `capacity-review-web:lab` and BuildKit cache also remain on the Engine. This reinforces a key lesson: **container cleanup does not delete all resources**.

`seed` used `run --rm`, so its one-off container already exited and removed itself, while the seeded files remain in the volume. If an earlier `run` crashed or was killed, a stopped container may linger; check via project label before cleaning up.

### 25.3. If You Want to Reclaim Disposable Lab Data

This lesson **does not require** deleting the volume to finish. If you later want the space back, proceed only after verifying:

1. Exact volume source/driver/labels and project name.
2. Zero valuable data or other projects sharing it.
3. Permission to delete lab-created resources.
4. Evidence captured with zero need to restore/keep lesson data.
5. **Scoped resource cleanup** under control—never daemon-wide prunes.

Never copy `docker volume prune` or `docker system prune -a --volumes` from warning boxes into your shell. They appear as **operations to avoid without approval**, not lab steps.

### 25.4. What the Lab Did and Did Not Prove

| Evidence | Valid Conclusion |
| --- | --- |
| `config --quiet` passed | Compose model is structurally valid in lab context |
| `inspect HostConfig.LogConfig` shows `local`, `2m`, `2` | Runtime logger created with expected options |
| Web `/stats` rose 0 → 1 MiB → 2 MiB | App ingested two bounded data batches |
| Named volume survived `run --rm` | One-off container lifecycle differs from data volume lifecycle |
| Build mark B changed image tag/ID | Build artifacts can update while running containers wait to recreate |
| `docker system df` and `buildx ls/du` gave metrics | Engine resources and builder cache can be partially distinguished |
| `df -h`, `df -i` on exact host | Measured bytes/inodes of target filesystem |
| `down` kept named volume by default | Container/network cleanup differs from data cleanup |

The lab **did not prove** per-filesystem quotas work, did not stress-test log rotation up to 2 MiB, did not benchmark BuildKit across every backend, does not replace database backups, and did not simulate disk-full failure. Test those separately in controlled sandboxes and operational processes.

## 26. Summary and Operational Takeaways

A Docker Compose maintenance cycle should never be judged by "how many times prune ran". It must answer:

- **Data:** What do volumes/bind mounts hold, who owns them, and are retention and backups verified?
- **Logs:** What are actual drivers/rotation; are non-Docker file logs and long-term log retention managed?
- **Build cache:** Which builder holds cache, does it serve CI or rollbacks, and is GC truly needed?
- **Capacity:** Which filesystems hold resources, what bytes/inodes remain, what are growth rates and upgrade peak headroom?
- **Process:** Are measurement cadences, alerts, records, approvers, and post-intervention checks in place?

**Key takeaway:** `docker system df -v` is one observation input—**not** a complete capacity map and **not** a deletion checklist. `logging.driver: local` with `max-size`/`max-file` bounds local stdout/stderr logs, **not** database WAL, separate file logs, or named volumes. BuildKit cache is rebuildable yet valuable to CI and rollbacks; check builders/owners before clearing. Compose limits like `mem_limit`/`pids_limit` **are not disk quotas**. Review **the exact Docker Engine host**, combining bytes, inodes, growth, backups, and peak reserves; every deletion needs scope, approval, and post-maintenance verification. **The goal is a system that stays healthy and recoverable through the next upgrade—not a prettier disk chart achieved by deleting the wrong data.**
