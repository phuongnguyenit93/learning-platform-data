# Running Prometheus in Docker with Externalized Configuration and Data

## 1. Objectives and Operational Context

In the **Installation** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Docker is a convenient way to deploy Prometheus: the application is packaged in an image, while scrape configs, recording/alerting rules, and time-series data are managed independently of container lifecycles. Designing this properly from the outset lets you upgrade images, update configurations, restart containers, and troubleshoot incidents without accidentally losing your metrics database.

This lesson focuses on three practical objectives:

1. **Externalized configuration**: `prometheus.yml` and rule files reside on the host and are mounted read-only into the container.
2. **Externalized data**: the TSDB directory is mounted at `/prometheus`, persisting even when the container is deleted or recreated.
3. **Verification and operations**: confirm `UP` targets, query PromQL, debug failures, tune retention, handle write permissions, reload configuration, back up, and perform controlled upgrades.

These skills form the foundation for scaling into service discovery, relabeling, TSDB tuning, recording/alerting rules, Grafana, and cardinality control.

> **Scope:** The commands below are lab instructions for Docker Engine and Docker Compose v2 (`docker compose`), prioritizing a Linux host or POSIX-compatible terminal. Do not run ownership changes, backup/restore commands, or configuration edits on production without verifying paths and operational policies. Lab files are created in a separate directory chosen by the practitioner and are not part of this course's data repository.

### What You Need to Prepare

- A machine with Docker Engine or Docker Desktop and the Compose plugin, with permission to run containers.
- Host TCP port `9090` free from other programs.
- Disk space allocated for TSDB and permission to create directories in the lab workspace.
- A terminal and HTTP utility such as `curl`; if using PowerShell, adjust directory-creation syntax and invoke `curl.exe`.
- A Prometheus image vetted by your organization and matching your OS/CPU. Examples below use tag **`prom/prometheus:v3.5.0` to illustrate version pinning**, without claiming it is the latest or longest-supported release at deployment time; production requires verifying security patches and preferring digest pinning.

## 2. Why Shouldn't Configuration and TSDB Stay Inside the Container?

A Docker container has a **writable layer** tied to that container's lifecycle. If you simply run an image with default settings and later delete the container, files created **only in the writable layer** can be lost along with the container. Meanwhile, Prometheus maintains critical artifacts that must persist:

- **Collection config**: jobs, scrape intervals, timeouts, service discovery, and relabeling.
- **Rule files**: recording rules, alerting rules, and definitions referenced from `prometheus.yml`.
- **TSDB**: time-series blocks, indexes, WAL, head chunks, and related metadata.
- **Retention policy**: retention duration and disk budget; this is a **setting**, not a backup strategy.

Deployment diagram:

```mermaid
flowchart LR
    H["Host: ./config/<br/>prometheus.yml + rules/"] -->|"bind mount read-only"| C["Container: Prometheus<br/>/etc/prometheus"]
    D["Host: ./data/<br/>TSDB blocks + WAL"] <-->|"bind mount read-write"| T["Container: /prometheus"]
    C --> S["Scrape targets<br/>/metrics"]
    T --> Q["PromQL / API / Grafana"]
    C --> Q
```

**Containers and data have separate lifecycles.** Restarting, swapping images, or recreating a container can still reuse `./data` when mounted properly. Conversely, deleting or mispointing the host data path can still wipe history even when using Docker.

### Three Storage Options to Understand

| Storage Method | Characteristics | Suitable for Prometheus Data? |
|---|---|---|
| Container writable layer | Tied to container lifecycle, hard to back up/move independently | Should not be used as a persistent storage strategy |
| **Bind mount** `./data:/prometheus` | Host path managed by you, easy to inspect files and integrate host backup workflows | Suitable when actively managing permissions, filesystem, and capacity |
| **Docker named volume** `prometheus-data:/prometheus` | Docker manages storage location, decoupled from container, convenient with Compose | Suitable when fixed host paths are unnecessary |

This lesson uses **bind mounts for both configuration and data** to clearly illustrate the two external directories. A later section shows the named volume alternative for comparison.

## 3. Understanding Default Container Paths First

In the official Prometheus image, commonly used locations are:

| Path Inside Container | Purpose | Mount Mode |
|---|---|---|
| `/etc/prometheus/prometheus.yml` | Primary config file, pointed to by `--config.file` | Read-only |
| `/etc/prometheus/rules/` | Recording/alerting rule files when configured under `rule_files` | Read-only |
| `/prometheus` | TSDB data directory, pointed to by `--storage.tsdb.path` | **Must be writable** |
| `:9090` | Web UI, PromQL, and HTTP API inside the container | Publish port matching access scope |

These are paths inside the **container** and do not necessarily exist on the host. You choose the host paths under `volumes`. Mounting the **same path** for both data and configuration is wrong: Prometheus needs to read config while writing WAL and blocks into TSDB.

Key flags:

```text
--config.file=/etc/prometheus/prometheus.yml
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--web.listen-address=0.0.0.0:9090
```

- `--config.file` determines the primary configuration file.
- `--storage.tsdb.path` determines where TSDB is stored; **must match the data mount target**.
- `--storage.tsdb.retention.time` limits how long data is kept by age; it does not mean data is backed up.
- `--web.listen-address=0.0.0.0:9090` lets the server listen on interfaces inside the container. Who can connect from the host or external networks depends on Docker port publishing, firewalls, and reverse proxies.

## 4. Creating the Lab Directory Tree

In a host terminal, create a dedicated folder and enter it:

```bash
mkdir -p prometheus-docker-lab/config/rules
mkdir -p prometheus-docker-lab/data
cd prometheus-docker-lab
```

After creating the files in the following steps, the structure will be:

```text
prometheus-docker-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── rules/
│       └── demo-alerts.yml
└── data/
    └── ... (Prometheus automatically creates blocks, WAL, and TSDB metadata)
```

The `data/` directory must start empty; Prometheus writes files into it upon successful startup. **Do not manually create or edit WAL, block, or index files inside** to "seed data".

On Windows with Docker Desktop, create the equivalent folders using File Explorer or PowerShell; Compose still reads `compose.yaml` and resolves relative paths from the project directory. Ensure the host directory is permitted by Docker Desktop for sharing with Linux containers.

## 5. Creating the External Prometheus Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - localhost:9090
```

This is a minimal self-scraping configuration:

1. Roughly every 15 seconds, Prometheus fetches its own metrics via `http://localhost:9090/metrics`.
2. `localhost:9090` in **this job** is valid because Prometheus self-scrapes within the container's own network namespace, where its web server is listening.
3. `rule_files` points to the rules directory mounted from `./config`. The example rule file is created below.
4. Additional scrape settings can be added later when introducing exporters, discovery, or relabeling.

Create `config/rules/demo-alerts.yml`:

```yaml
groups:
  - name: prometheus-lab
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus self-scrape failed"
          description: "Check the prometheus target and scrape errors."
```

This rule solely illustrates alerting mechanics and external rule files outside the container. **If the entire Prometheus process stops running**, it cannot evaluate rules or fire alerts; monitoring Prometheus's own availability requires an **external** checker.

## 6. Creating Docker Compose with Two Bind Mounts

Create `compose.yaml` in the lab root directory:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - type: bind
        source: ./config
        target: /etc/prometheus
        read_only: true
      - type: bind
        source: ./data
        target: /prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d
      - --web.listen-address=0.0.0.0:9090
```

**Explanation of each critical setting:**

| Declaration | Effect | Notes |
|---|---|---|
| `image: prom/prometheus:v3.5.0` | Uses an illustrative pinned tag | Verify the tag is still supported and upgrade to a tested release before production; pin digests for strict binary control |
| `restart: unless-stopped` | Docker restarts the container when appropriate | Does not replace failure monitoring or backups |
| `127.0.0.1:9090:9090` | Host publishes web port only on loopback | Avoids exposing UI and API to public networks in the lab |
| `./config → /etc/prometheus` | Bind-mounts host config directory into container | `read_only: true` prevents Prometheus from modifying config files |
| `./data → /prometheus` | Bind-mounts TSDB directory from host | Must have sufficient write permissions, disk space, and inodes |
| `--config.file` | Selects the mounted primary config file | Path must match |
| `--storage.tsdb.path` | Selects the mounted TSDB directory | If mismatched, data may fall into the writable layer |
| `--storage.tsdb.retention.time=15d` | Limits data retention by age | Adjust to storage requirements; not a backup |

Compose v2 uses `docker compose` syntax (with a space). No `version:` key is needed at the top of modern Compose files; `version` is legacy in many modern environments and may trigger warnings.

**Security:** The Prometheus HTTP API should not be exposed directly to the Internet. The lab port binds only to host loopback; in enterprise environments, apply access control, TLS, firewalls/reverse proxies, or web configuration. Do not enable `--web.enable-admin-api` or `--web.enable-lifecycle` unless genuinely required and access-controlled.

### Connection Flow from Docker to Targets

```mermaid
flowchart TD
    H["Host machine<br/>127.0.0.1:9090"] -->|"Docker publish port"| P["Prometheus container<br/>:9090"]
    P -->|"self-scrape"| M["localhost:9090/metrics<br/>same container"]
    P -->|"scrape another app"| A["http://service-name:port/metrics<br/>same Docker network"]
    C["./config on host"] -->|"read-only"| P
    P -->|"write TSDB"| D["./data on host"]
```

If later scraping an application in **another container**, `localhost` inside Prometheus refers to the **Prometheus container itself**, not the application container. On the same Compose network, use the service name such as `app:8000` and the **container-internal** port. If the target runs on the host, use the OS-appropriate host gateway mechanism rather than assuming `localhost` means the host.

## 7. Validating Config Files Before Startup

Using an image containing `promtool`, you can run a temporary container **with the same Compose mounts** to validate:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

- `docker compose config` validates and prints the merged/interpolated Compose configuration, useful for catching YAML/mount errors.
- `promtool check config` validates the Prometheus config and referenced rule files, catching many syntax and structural issues before startup.
- `docker compose run --rm` spins up a temporary validation container and removes it afterward. It is **not** the main running service container; bind mounts are still used to access the files.

If `promtool` reports a missing file, verify the **in-container path** `/etc/prometheus/prometheus.yml` and the filename on the host. If it reports rule errors, fix `config/rules/demo-alerts.yml` before starting. Do not treat a configuration as valid simply because `compose.yaml` is valid YAML.

## 8. Starting and Verifying the Service

In the directory containing `compose.yaml`:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

These commands start the container in detached mode, show status, and print startup logs. If the image is absent locally, Docker pulls it from the configured registry; environments with restricted Internet access may need a registry mirror or internal image.

Check HTTP readiness:

```bash
curl -fsS http://127.0.0.1:9090/-/ready
```

Check the metrics endpoint:

```bash
curl -fsS http://127.0.0.1:9090/metrics
```

Open `http://127.0.0.1:9090` in a browser on the **host machine** and view **Status → Targets** (menu names may differ by UI version). Job `prometheus` should show **UP** after a successful scrape. On the PromQL query page, run:

```promql
up{job="prometheus"}
```

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_http_requests_total[5m])
```

Run these expressions **separately**. `up=1` proves the most recent scrape succeeded; `prometheus_tsdb_head_series` reports the number of series currently held in the TSDB head; `rate` needs at least two samples and only becomes meaningful once sufficient data has been collected. You can also test the API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up'
```

If `curl` fails right after startup, inspect `docker compose ps` and logs rather than assuming Prometheus has a data error.

### Distinguishing Server Health from Scrape Health

| Check | Meaning | Does Not Prove |
|---|---|---|
| `/-/ready` | Web server is ready to serve requests | All scrape targets are UP |
| `/-/healthy` | Process health endpoint | TSDB has long-term disk capacity |
| `up{job="prometheus"} == 1` | Prometheus successfully scraped its self-target | Dashboards and recording rules are accurate |
| `prometheus_tsdb_head_series` | Number of series in the TSDB head | Every business metric has data |
| `docker compose ps` | Container status | Scrape config is measuring the right data |

With real applications, check `up` per `job`/`instance` and the quality of business series, not merely container status.

## 9. Verifying Configuration and TSDB Actually Reside Outside the Container

The most important goal of this lab is proving that **recreating the container preserves written data** when bind-mounted correctly.

### 9.1. Inspecting Mounts with Docker

Read the container's mount metadata:

```bash
docker compose ps -q prometheus
```

Take the returned container ID and substitute it into:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

In the output, you should see a `bind` mount to `/etc/prometheus` in read-only mode and a `bind` mount to `/prometheus` with write access. Field names/formatting depend on Docker; the critical values are `Source` on the host and `Destination` in the container.

Inspect `./data` on the host:

```bash
ls -la ./data
```

Once Prometheus starts and writes TSDB, the folder may contain `wal/`, `chunks_head/`, metadata files, and block directories over time. Do not expect compacted `01...` block folders in the very first minute: Prometheus holds data in head/WAL before compacting into blocks.

### 9.2. Recreating the Container While Preserving Data

In the lab:

```bash
docker compose down
docker compose up -d
```

Because `./data` resides on the host, these two commands **do not delete the bind-mounted directory**. Once Prometheus is ready, re-check `up`, historical graphs, and contents of `./data`. You can run a range query to see samples scraped prior to container recreation.

**Note on gaps:** while Prometheus is stopped, it cannot scrape targets and there will be a data gap. Retaining old data does not mean the system "backfills" missed samples from downtime.

Do not treat this test as backup certification. Bind mounts protect data from **container deletion**, not from disk failure, accidental directory deletion, or OS corruption.

### 9.3. Docker Commands That Can Affect Data

| Operation | Typical Effect on `./data` Bind Mount |
|---|---|
| `docker compose stop prometheus` | Stops process; data stays on host |
| `docker compose start prometheus` | Starts existing container; reuses mount |
| `docker compose restart prometheus` | Restarts; reuses mount |
| `docker compose down` | Removes Compose containers/networks; **does not delete host bind mounts** |
| `docker compose up -d` | Creates/starts container from config; reattaches host directories |
| `docker compose down --volumes` | May delete Compose-managed **named volumes**; host bind-mount folders are not auto-deleted by Docker |
| Deleting `./data` directly on host | **Can cause data loss**; never do this without a backup |

Do not assume all storage mechanisms behave identically: bind mounts, named volumes, Kubernetes PVCs, Docker Desktop file sharing, and network storage have differing behaviors and permissions.

## 10. Reloading Configuration Without Modifying the Image

All config files live in `./config` on the host. You can add or update scrape jobs, alerting rules, or recording rules by editing files and reloading.

Example adding a new job to the **existing list** (without removing the `prometheus` job):

```yaml
  - job_name: node-exporter
    static_configs:
      - targets:
          - node-exporter:9100
```

This is only a **YAML fragment under `scrape_configs`**, not a full config file. The `node-exporter` job works only if a `node-exporter` service with `:9100/metrics` exists on the same Docker network or is resolvable/routable from the container. Do not copy this target if no matching exporter is deployed.

### Option A — Validate Then Restart (Easy to Follow in Lab)

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose restart prometheus
```

Pros: simple, no admin endpoints required. Cons: Prometheus stops scraping during the restart; account for downtime in real operations.

### Option B — Send SIGHUP to Reload (When Permitted by Workflow)

Prometheus can reload configuration upon receiving `SIGHUP`. After validating config:

```bash
docker compose kill -s SIGHUP prometheus
```

The Compose subcommand is named `kill`, yet with `-s SIGHUP` it **sends a reload signal**, not `SIGKILL`. Inspect logs and the configuration page afterward to verify the reload succeeded; if the config has errors, never assume the new version was applied.

Neither approach requires enabling `--web.enable-lifecycle`. That flag enables the HTTP `/-/reload` endpoint and requires strict access control; this lab disables it by default. Nor should `--web.enable-admin-api` be enabled just to reload.

### What Can Be Reloaded vs. What Requires Container Recreation?

- Scrape jobs, related scrape settings, and rule files are re-read from `prometheus.yml`/`rule_files` on a successful reload.
- **Command-line flags** such as `--storage.tsdb.retention.time`, `--storage.tsdb.path`, or `--web.listen-address` do not change via config reload; edit `compose.yaml` and **recreate the container** per operational procedure.
- Changing the image/upgrading also requires recreating the container while preserving data mounts.

On every change, re-verify `up`, queries, rules, dashboards, and charts around the change window. Syntactically valid configuration does not guarantee targets are reachable.

## 11. Using a Docker Named Volume to Avoid Managing Host Data Directories

An alternative `volumes` layout in `compose.yaml` is:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus

volumes:
  prometheus-data:
```

This is an **alternative** to the Compose file in Section 6; do not run both Compose files simultaneously and conflict over the same port. With a named volume, Docker manages the storage location, yet the volume remains independent of the container lifecycle.

Inspection commands:

```bash
docker volume ls
docker compose down
```

After a normal `docker compose down`, the named volume persists; however, `docker compose down --volumes` can delete it. Do not pass `--volumes` during production cleanup operations without knowing the consequences and having appropriate backups.

| Need | Bind Mount `./data` | Named Volume |
|---|---|---|
| Know exact data path on host | Explicit | Managed by Docker |
| Quick trial with minimal host permission setup | May require permission tweaks | Often more convenient |
| Host-based backup workflows | Directly accessible when service stopped | Requires mounting volume into a helper/backup container |
| Moving data between hosts | Copy/map host directory | Requires export/import or volume tooling |
| Risk from volume-removal commands | Bind path not removed by `down -v` | Named volume can be deleted |

**Do not confuse a named volume with a backup.** If the Docker daemon disk fails, named volumes still lose data.

## 12. TSDB Directory Permissions and Filesystem Issues

A common bind-mount error occurs when Prometheus cannot write to `/prometheus`:

```text
permission denied
error opening storage
opening storage failed
```

Cause: the process inside the image typically runs as an **unprivileged** user, while `./data` on the host may belong to a different user or be blocked by filesystem/SELinux/ACLs.

### Safe Diagnostic Procedure

1. Check startup logs: `docker compose logs --tail=100 prometheus`.
2. Check Compose mounts: does `./data` map to `/prometheus` and remain writable?
3. Inspect ownership/permissions of the **exact lab directory** on the host.
4. Determine the process's actual UID/GID from the image or runtime config; do not assume every image uses the same UID/GID.
5. Only after confirming UID/GID, grant permissions **specifically to the lab directory**; never run `chmod -R 777` or `chown -R` across an uncontrolled directory tree.

Example inspection commands from a Linux host:

```bash
ls -ld ./data
docker image inspect prom/prometheus:v3.5.0 --format '{{.Config.User}}'
docker compose logs --tail=100 prometheus
```

Some Prometheus images run as user `nobody` (commonly UID/GID 65534 on Linux), though you must verify against your image. Once you **have confirmed** the container genuinely needs UID/GID 65534 and `./data` was created solely for the lab, example permission setup is:

```bash
sudo chown 65534:65534 ./data
sudo chmod 750 ./data
```

These commands are **illustrative on Linux once UID/GID is confirmed**, not mandatory across all environments. With user-namespace remapping or rootless Docker, host-mapped UIDs differ. With Docker Desktop or SELinux-enabled hosts, check file-sharing policies or SELinux labels rather than blindly changing ownership. If the directory already contains data from an older process, inspect per-file permissions before applying recursive changes.

### Requirements for TSDB Storage Locations

TSDB is a database with WAL and compaction; pay attention to:

- Use a writable filesystem with appropriate stability; never mount it read-only.
- Ensure sufficient **disk space, inodes, and I/O**; monitor disk usage before retention limits are reached.
- Avoid having multiple Prometheus instances **write to the same TSDB directory**; each process needs its own data path.
- Never manually edit or delete individual WAL/block files while Prometheus is running.
- When using network filesystems or specialized storage, verify recommendations and safety/performance behavior for your Prometheus version rather than assuming every shared mount suits TSDB.

If running two independent Prometheus instances for high availability, do **not** share a single `./data`. Each instance needs its own TSDB; deduplication/federation/remote storage are separate architectural concerns.

## 13. Retention, Backup, and Restore: Externalized Data Is Not Enough

### 13.1. Time-Based and Size-Based Retention

To limit retained data, we already have:

```text
--storage.tsdb.retention.time=15d
```

You can also consider adding a size limit, e.g.:

```text
--storage.tsdb.retention.size=10GB
```

This is a **command-line flag** placed in Compose `command` (requiring container recreation), not a line in `prometheus.yml`. When both time and size limits are configured, data is retained up to whichever limit is reached first; still leave headroom for WAL/head, compaction, filesystem overhead, and sample growth.

Choose retention based on scrape interval, cardinality, ingestion rate, storage capacity, and historical query needs. Increasing retention does not fix label designs that create excessive dynamic series. Long-term metrics typically require remote storage or dedicated long-term storage architectures.

### 13.2. Consistent Lab Backup by Stopping Prometheus

**Simple, file-consistent approach in a lab**: stop the process, then copy the entire TSDB directory to a backup location with sufficient space. Example below is for a Linux/POSIX shell, assuming you verified `./data` is the target TSDB directory:

```bash
docker compose stop prometheus

# Copy stopped data to a separate backup directory on the host.
cp -a ./data ./data-backup-lab

docker compose start prometheus
```

If lacking read permissions on TSDB files, perform backups using an appropriately privileged user or backup tool; do not loosen permissions recklessly. `cp -a` is an educational example preserving metadata on Linux filesystems; production should use integrity-verified backup tooling, off-host storage, and formal retention/recovery policies.

**Do not directly copy an active `data/` directory while Prometheus is writing** and treat it as a strictly consistent backup. For online snapshots, Prometheus supports TSDB snapshots via the admin API when properly configured; this requires enabling `--web.enable-admin-api` with **strict access restrictions**, approved procedures, and snapshot testing. The lab leaves the admin API disabled by default to avoid unnecessary attack surface.

### 13.3. Verified Restore

A sound restore workflow:

1. Stop Prometheus and verify no process is writing to the target TSDB.
2. **Preserve the current data directory** at another path as a fallback; avoid overwriting without confirmation.
3. Copy the **entire verified backup** into a fresh `./data` bind-mount directory, preserving ownership/write permissions.
4. Check data compatibility with the Prometheus version in use; do not blindly downgrade the image if TSDB format has upgraded or changed incompatibly.
5. Start, inspect logs, confirm readiness, `up`, historical queries, and data completeness.
6. Document the scrape gap window and rollback procedure.

Restores must be **tested periodically**, because an unreadable or unrecoverable backup fails recovery requirements. Never treat a Docker volume or `docker compose down` as a backup strategy.

## 14. Upgrading the Image Without Losing Configuration or Data

With bind mounts, the image contains only the Prometheus binary; data and configuration live outside. This makes upgrades easier, though it **does not guarantee every version is compatible**.

Recommended workflow:

1. **Choose version**: check release notes, flag changes, config schema, TSDB compatibility, and security advisories. Pin a tested image tag/digest; never rely on `latest` in production.
2. **Back up**: create a verified TSDB backup/snapshot and save matching config files.
3. **Validate configuration** with the target image's `promtool` if applicable.
4. **Update `image`** in `compose.yaml` and pull the image; verify a trusted registry source.
5. **Recreate the container** with Compose to pick up the new image while **preserving mounts**.
6. **Verify post-upgrade**: logs, ready, targets, rules, queries, Grafana, alert delivery, and TSDB utilization.

Example commands **after selecting and validating the target version**:

```bash
# Image field already updated in compose.yaml.
docker compose pull prometheus
docker compose up -d --no-deps prometheus
docker compose ps
docker compose logs --tail=100 prometheus
```

`docker compose up -d` reads the updated Compose spec and recreates the container when config or image changes. The `./data` path remains bind-mounted; if you accidentally alter `source` or `target`, Prometheus may boot with an empty TSDB, causing dashboards to lose history.

**Important:** ability to revert to the old image depends on on-disk data compatibility. Do not assume every upgrade can roll back simply by reverting the tag; backups and compatibility testing plans are mandatory for critical environments.

## 15. Security and Operating a Prometheus Container

Docker provides packaging, not comprehensive Prometheus security.

### Limiting Access Surface

- For labs, publish `127.0.0.1:9090:9090` for host-only access.
- Production requires dedicated network design, firewalls, authentication, and TLS via appropriate mechanisms (reverse proxy or `--web.config.file` depending on version); avoid leaving the HTTP API unprotected on the Internet.
- Do not allow untrusted users to edit `prometheus.yml` or rule files: scrape configs cause Prometheus to initiate outbound connections to endpoints, making config write access sensitive.
- Keep config mounts **read-only**, and restrict data mount write access to the required user.
- Do not mount the Docker socket `/var/run/docker.sock` into Prometheus merely for service discovery without specific justification, access controls, and risk assessment.

### Monitoring the Monitoring System

Useful queries:

```promql
# Self-scrape target status
up{job="prometheus"}
```

```promql
# Number of series in TSDB head
prometheus_tsdb_head_series
```

```promql
# Samples scraped per target
scrape_samples_scraped{job="prometheus"}
```

```promql
# Scrape duration
scrape_duration_seconds{job="prometheus"}
```

```promql
# Rule evaluation errors across groups, when emitted by the version
prometheus_rule_evaluation_failures_total
```

Monitor process memory, CPU, I/O, host disk space, sample ingestion rate, WAL/compaction errors, and data age as needed. Do not treat `up=1` as proof that all recording rules, alerts, or Grafana panels work properly. Detecting that the **Prometheus process died** requires an external monitor, since a dead process cannot alert on itself.

### Connecting Grafana

Grafana running on the host can reach `http://127.0.0.1:9090` in the lab. If **Grafana also runs in another container**, `127.0.0.1` inside the Grafana container is Grafana itself, not Prometheus. When both services share a Compose network, use the service address such as `http://prometheus:9090` and check network policies.

## 16. Common Errors and Troubleshooting

| Symptom | Common Cause | Check/Resolution |
|---|---|---|
| Container starts then immediately exits | Invalid `prometheus.yml` syntax or file missing from mount | Run `promtool check config`, read logs, verify `--config.file` |
| `permission denied` at `/prometheus` | Host bind directory unwritable by container user | Check UID/GID, filesystem/SELinux, and ownership of the exact data directory |
| `read-only file system` writing WAL | `read_only` mistakenly set on TSDB mount or host FS is read-only | Ensure `./data → /prometheus` is writable |
| Prometheus runs yet loses history after container recreation | Changed mount `source`, omitted data mount, or changed `--storage.tsdb.path` | Inspect `docker inspect .Mounts`, old host paths, and backups |
| `curl 127.0.0.1:9090` fails | Container not ready, port conflict, wrong port publish | `docker compose ps`, logs, `/-/ready`, port status |
| Target `DOWN` despite Prometheus ready | Wrong scrape endpoint, DNS/network/TLS/firewall, timeout | Check `/targets` and specific scrape error |
| Scraping another app via `localhost` yields nothing | `localhost` resolves to the Prometheus container | Use Docker service name and internal container port |
| Edited `prometheus.yml` yet targets unchanged | Not reloaded/restarted or reload failed | `promtool`, SIGHUP or restart, inspect logs |
| Rules do not appear | Wrong `rule_files` path or file absent from mount | Check glob, YAML file, and rule loading logs |
| `up=1` yet expected app metric missing | Metric not instrumented or dropped by relabeling | Compare `/metrics` directly with PromQL; inspect labels |
| TSDB grows rapidly | Tight scrape interval, long retention, high cardinality | Check series count, dynamic labels, histogram buckets, disk usage |
| Alerts send no notifications | Alert rule not firing or Alertmanager unconfigured | Check rules/alerts, Alertmanager connectivity, and routing |
| `docker compose down -v` wiped volume | Used named volume with volume-deletion flag | Restore from backup if available; formalize cleanup procedures |
| Upgrade/downgrade failures | Flag changes or incompatible on-disk data | Read release notes, restore verified backup, never edit TSDB files manually |

### Ordered Diagnostic Workflow

1. **Container:** is `docker compose ps` running? Do logs show config parsing, TSDB, or permission errors?
2. **Mounts:** is config at `/etc/prometheus` and data at `/prometheus` with the right mode?
3. **Process:** does `/-/ready` respond validly and is web listening on 9090?
4. **Scrape:** does `/targets` list expected jobs in UP state?
5. **Data:** do `up`, `count_over_time`, and internal metrics have fresh samples?
6. **Rules:** do expressions return data, evaluate cleanly, and reach Alertmanager when firing?
7. **UI and long-term:** does Grafana data source connect on the right network, are labels stable, does TSDB have disk headroom, and is retention appropriate?

Stepping outward from the container layer to the application layer prevents fixing the wrong layer. For instance, if a target is DOWN because `localhost` targeted the wrong container, changing retention or TSDB will not solve it.

## 17. Comprehensive Lab Exercises

### Exercise 1 — Prove Two Independent Mounts

Requirements:

1. Create two host directories `config/` and `data/`.
2. Mount `config/` read-only at `/etc/prometheus`.
3. Mount `data/` writable at `/prometheus`.
4. Start Compose and verify both mounts via `docker inspect`.
5. Recreate the container, confirm config files remain intact, and historical samples remain queryable.

**Expected answer:** the two mounts have distinct `Destination` paths and proper permissions; Prometheus self-scrapes; recreating the container does not delete host data. Explain that while the container was stopped, **samples not collected during that gap** do not magically reappear.

### Exercise 2 — Spot the Configuration Error

Given an incorrect Compose file:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    volumes:
      - ./config:/etc/prometheus:ro
      - ./data:/var/lib/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
```

**Question:** Why can data disappear when the container is recreated?

**Hint:** `./data` is mounted at `/var/lib/prometheus`, yet `--storage.tsdb.path` points to `/prometheus`. Consequently, Prometheus writes data to an **unmounted** path likely inside the writable layer. Fix `target: /prometheus` or align the storage flag; inspect actual mounts before assuming safety.

### Exercise 3 — Explain Network Namespaces

Prometheus and a `checkout` app run in two separate containers on the same Compose network. The app exposes `/metrics` on port 8080. Which config makes more sense?

```yaml
# Wrong in most two-container setups:
targets: ["localhost:8080"]

# Right when checkout is the resolvable service name on the same network:
targets: ["checkout:8080"]
```

**Explanation:** `localhost` inside Prometheus is the **Prometheus container**, not the checkout container. Service names resolve via Compose internal DNS when sharing a network and matching the service port.

### Exercise 4 — Distinguish Persistence from Backup

A team argues: "We bind-mounted `./data`, so we don't need backups." Counter this argument.

**Hint:** bind mounts keep data from **disappearing with the container**, yet data can still be lost due to disk failure, accidental deletion, filesystem corruption, host loss, or admin mistakes. Backups require independent, consistent copies with **tested restores**; for online snapshots, use a Prometheus-appropriate workflow with a strictly controlled admin API.

### Exercise 5 — Write a Runbook for Config Changes Without Extended Downtime

Write a procedure:

1. Edit `config/prometheus.yml` or rule files on the host.
2. Validate `docker compose config` and `promtool check config`.
3. Send `SIGHUP` to reload Prometheus without enabling the admin API.
4. Check logs, target status, query results, and rules.
5. If reload fails, fix/restore the configuration and reload again per procedure; never declare success solely because the signal command exited 0.

**Completion criteria:** ability to explain why config mounts should be read-only, why TSDB mounts must be writable, why `--storage.tsdb.path` must match the data mount target, and why config reloads do not alter command-line flags.

## 18. Summary and Deployment Checklist

Before considering a Dockerized Prometheus ready, verify for yourself:

- [ ] Image chosen from a trusted source; tag/digest tested with an upgrade plan.
- [ ] `prometheus.yml` and rules live outside the container and mount **read-only**.
- [ ] TSDB lives outside the container, mounts **read-write**, and matches `--storage.tsdb.path`.
- [ ] Process user has write permissions, appropriate filesystem, and adequate capacity.
- [ ] UI/API are not accidentally exposed to the Internet; admin/lifecycle APIs are controlled.
- [ ] `promtool check config`, readiness, `/targets`, and key PromQL queries are verified.
- [ ] Reload or restart procedure is established; flag changes recreate containers cleanly.
- [ ] Data survives container recreation, yet backup/restore has its own **separate** workflow.
- [ ] Retention, cardinality, WAL/TSDB, and disk usage are monitored.
- [ ] Grafana, recording/alerting rules, and Alertmanager are verified as needed—without equating `up=1` with whole-system health.

**Key takeaway:** Docker makes Prometheus easy to package and redeploy, yet **separating configuration and TSDB from the container**, setting proper mount paths and permissions, verifying persistence, and maintaining backups are what make operations safe. Once this foundation is solid, you can build out the **scrape → discovery/relabeling → TSDB → PromQL → rules → Grafana** pipeline independent of short container lifecycles.
