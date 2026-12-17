# Running Docker and Docker Compose with Version-Pinned Images

## Practice Goals and Scope

InfluxDB is used to store time series such as CPU/RAM, sensor temperatures, and device events. When learning how to write data with Telegraf, query with SQL/InfluxQL/Flux, configure retention, or test alerts, **the practice environment must be reproducible**. If you use `influxdb:latest`, two learners running the lab at different times could pull different InfluxDB generations and encounter different APIs, CLI commands, storage engines, or initialization behaviors.

This lesson belongs to the **Installation and Tools** chapter of module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. The focus is running **a single InfluxDB instance in Docker**, translating that configuration to **Docker Compose**, pinning **patch-versioned image tags**, and verifying the actual running version. It provides a primary lab for **InfluxDB 3 Core**, an alternative lab for **InfluxDB 2 OSS**, and shows how to identify **InfluxDB 1/Enterprise/Cloud** branches. Initialization, connectivity, writing a point, and reading it back are part of verification; dashboard design and HA deployment are covered separately.

After completing this lesson, you will be able to:

1. Choose an image by **InfluxDB product and generation**; distinguish floating tags (`latest`, `2`, `3-core`) from fully pinned tags (`3.12.3-core`).
2. Create persistent Docker volumes, map ports safely, run with `docker run`, and express the equivalent configuration in Compose.
3. Pin images by **SHA-256 digest** when absolute byte-level reproducibility is required; also record CPU architecture and configuration.
4. Initialize tokens/databases or users/organizations/buckets according to the version, and perform a test write and read query for a point.
5. Verify data survives restarts/recreation, and recognize errors involving volume permissions, ports, tokens, endpoints, and CLI commands.

> **Environment:** shell commands below assume **Bash** on Linux/macOS or **WSL 2** with Docker Desktop on Windows. In PowerShell, syntax for `$VAR`, `read -s`, and line continuation `\` differs; you can run all Bash examples inside WSL. Files `compose.v3.yaml`, `compose.v2.yaml`, and `secrets/*` are shown as *templates for the learner to create in a personal lab directory*; this lesson does not create those files inside the repository.

## 1. You Must Pick the Image for the Right Product

| Learning Branch | Example Pinned Docker Image | Container Port | Primary Data Location | Query Language / API |
|---|---|---|---|---|
| **InfluxDB 1 OSS** (legacy) | `influxdb:1.13.2` | `8086` | `/var/lib/influxdb` | InfluxQL, `/query` |
| **InfluxDB 2 OSS** | `influxdb:2.10.1` | `8086` | `/var/lib/influxdb2` and config `/etc/influxdb2` | Flux on `/api/v2/query`; compatible InfluxQL |
| **InfluxDB 3 Core** (**primary lab**) | `influxdb:3.12.3-core` | `8181` | Data dir specified with `--object-store file` | SQL/InfluxQL, `/api/v3/query_sql` |
| **InfluxDB 3 Enterprise** | `influxdb:3.12.3-enterprise` | `8181` | Depends on Enterprise config, topology, engine | SQL/InfluxQL, Enterprise administration |
| **Cloud managed** | No corresponding self-hosted server image | Service endpoint | Provider-managed | Choose the API of the exact cloud product |

The example tags in the table were cross-checked against Docker Hub and InfluxData documentation on **2026-12-07**. They serve as **lab baselines**, not a guarantee that they remain the newest or longest-supported releases. For existing systems, pick the **exact version currently running** when reproducing incidents; do not change the image merely to match the example. `3.12.3-core` and `3.12.3-enterprise` are different **products**, not just different labels.

**Why avoid `latest`?** Tags are **mutable references** in a Docker registry. `latest` does not mean the safest image, nor does it indicate the major version. InfluxData has warned about `latest` mappings changing across generations; therefore, never use it for reproducible work. Tags like `3-core`, `2`, and `3.12-core` can also **float across patches**. Always write out the full **major.minor.patch + product suffix**.

### Version Details to Record in a Lab Report

```text
Docker image tag:  influxdb:3.12.3-core
Server binary:     influxdb3 --version -> 3.12.3 (verify directly)
CLI:               influxdb3 included in the 3 Core image
Application SDK:   pinned separately, e.g., influxdb3-python
Docker platform:   linux/amd64 or linux/arm64
Image digest:      sha256:<actual registry digest string>
```

Server, CLI, and SDKs **do not share a single version scheme**. In InfluxDB 2, `influxd` (server) and the `influx` CLI can have different versions; in InfluxDB 3, the `influxdb3` binary is invoked with administrative subcommands. Always check the version **on the container actually serving traffic**, rather than inferring it from a client installed on a workstation.

## 2. Host Preparation and Tool Checks

Minimum requirements: working Docker Engine/Docker Desktop, **Docker Compose V2 plugin** (the space-separated `docker compose` command), sufficient disk space for images and data, and network access to pull from the registry. Windows hosts should use Docker Desktop with Linux containers and WSL 2. If the Docker daemon is not running, every `docker run`/`docker compose` command fails to connect to the daemon.

```bash
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image ls influxdb
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
```

Check both sections of `docker version`: **Client** (Docker CLI) and **Server** (daemon). `docker info` reports whether the daemon runs Linux or Windows containers; the InfluxDB images in this lesson run as Linux containers. Before starting, check whether host ports `8181` or `8086` are already occupied by another container. You do not need to run every branch simultaneously; choose **one lab branch** matching your goal.

### Structure of a Practice Workspace

The tree below illustrates a *directory created by the learner*, not pre-generated repository files:

```text
influx-lab/
├── compose.v3.yaml       # runs v3 Core lab only
├── compose.v2.yaml       # runs v2 OSS lab only if studying Flux
├── secrets/              # used only in v2 lab; never commit
│   ├── influxdb2-username
│   ├── influxdb2-password
│   └── influxdb2-token
└── image-lock.txt        # manifest recording observed tag/digest/platform
```

Add `secrets/` to your project's `.gitignore`; tokens/passwords must never enter Git, screenshots, or shared logs. Run Compose from the directory containing the template file so relative secret paths resolve properly.

## 3. Lab A — InfluxDB 3 Core via Docker Run

The v3 Core branch is suitable when learning **tags, fields, timestamps, SQL**, and modern metrics/sensor data. Core uses **Parquet** storage and limits **a single query's** time range to around 72 hours; it does not provide Flux. Do not apply v2's `DOCKER_INFLUXDB_INIT_*` initialization flags to v3 images.

### A1. Pull the Pinned Image and Inspect Metadata

```bash
docker pull influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core \
  --format 'Image={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
docker image inspect influxdb:3.12.3-core \
  --format '{{json .RepoDigests}}'
```

`inspect` retrieves the **actual values** of the pulled image; never copy a digest from another host into configuration blindly. `RepoDigests` may hold digests referencing the manifest/manifest list, whereas `Image ID` is the image config digest. Distinguish the two; to pin in Compose, use the verified `repository@sha256:<registry digest>` format.

### A2. Create a Named Volume and Set Permissions for the Image

The InfluxDB 3 Core Docker image runs as a **non-root user, UID/GID 1500:1500**. If a bind-mounted directory or named volume is not writable, the server may fail to start or fail to create WAL/object-store files. For a new lab volume, set ownership before starting:

```bash
docker volume create influxdb3-run-data

# Run chown only on the newly created lab volume, never point it at production data folders.
docker run --rm --user root \
  --volume influxdb3-run-data:/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3.12.3-core 1500:1500 /var/lib/influxdb3/data
```

Named volumes are managed by Docker and are less prone to Windows/WSL file-sharing permission errors than bind mounts. With bind mounts, you must create the host folder and grant write permission to UID 1500; on Docker Desktop, permission mapping can differ from native Linux, so always inspect logs and test an actual write.

### A3. Start the Server with a Persistent File Object Store

```bash
docker run --detach \
  --name influxdb3-run \
  --publish 127.0.0.1:8181:8181 \
  --volume influxdb3-run-data:/var/lib/influxdb3/data \
  influxdb:3.12.3-core influxdb3 serve \
    --node-id lab-run-01 \
    --object-store file \
    --data-dir /var/lib/influxdb3/data

docker ps --filter name=influxdb3-run
docker logs --tail 80 influxdb3-run
docker exec influxdb3-run influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping
```

Explanation:

- `--publish 127.0.0.1:8181:8181`: publishes port **8181** only to **host loopback**; not exposed to the Internet/LAN by default. Inside the container, the server still listens on container port `8181`.
- `--node-id lab-run-01`: node identifier affects the storage path; must **stay unchanged** when reusing existing data.
- `--object-store file` and `--data-dir`: writes persistently to the volume; `--object-store memory` is **unsuitable** for testing persistence across restarts.
- `--name` targets the specific server container; tag `3.12.3-core` pins the software version.

**First check:** `GET /ping` can return `x-influxdb-version` and `x-influxdb-build` headers; once tokens are enabled, unauthenticated requests may receive an authentication error. Use `GET`, and do not rely on `HEAD /ping`. If the server is not ready yet, check `docker logs` and wait until startup finishes.

### A4. Create the Admin Token Before Allowing Access from Elsewhere

```bash
# Run once on a new instance; store the output in a secret manager.
docker exec -it influxdb3-run influxdb3 create token --admin
```

The operator token carries high privileges and is displayed only upon creation; do not record it verbatim in lab notes. **Before an operator token exists**, InfluxDB 3 Core's token initialization endpoint has a window accepting unauthenticated requests, so always **keep host bind on loopback** (or isolate via firewall) until token creation is complete. In automated/production deployments, consider a **preconfigured admin token** per dedicated documentation instead of waiting on a manual command.

In Bash, read the token into a local environment variable (without placing it directly in command history):

```bash
read -r -s -p 'InfluxDB 3 token: ' INFLUX3_TOKEN
printf '\n'
```

### A5. Create a Database, Send a Point, and Read It Back

```bash
# CLI inside the container using the lab token from the host:
docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUX3_TOKEN" \
  influxdb3-run influxdb3 create database lab_metrics

# Write via native v3 HTTP API; omit timestamp so the server uses the current time.
curl -sS -i --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'cpu,host=lab-01,env=dev usage_pct=42.5,cores=8i'

# SQL via v3 API:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT time,host,usage_pct,cores FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 5"
```

The point above has measurement/table `cpu`, two tags `host` and `env`, and two fields `usage_pct` (float) and `cores` (integer via the `i` suffix). Omitting the timestamp lets the server assign the write time; recent data is convenient to inspect within a one-hour window. Successful writes typically return **HTTP 204**; the query response should include `host=lab-01` and `usage_pct=42.5`. `accept_partial=false` prevents the lab from silently accepting part of a batch when a line is invalid.

`docker exec -e` passes the token into the process environment for practice; anyone with Docker/host admin rights can inspect process environments. For production, use a secret management mechanism designed for that infrastructure.

### A6. Verify Data Across Restart

```bash
docker stop influxdb3-run
docker start influxdb3-run
docker logs --tail 40 influxdb3-run

# Query all most recent rows without restricting to a 1-hour window:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUX3_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT time,host,usage_pct FROM cpu ORDER BY time DESC LIMIT 5'
```

Data must remain because the **named volume** exists outside the container and `node-id` is still `lab-run-01`. If results disappear after **changing node-id or using a different volume**, that is not a SQL bug; you may be pointing at a different storage namespace. `docker stop/start` only checks restart of the same container; the Compose section verifies container **recreation** while preserving volumes.

## 4. Lab B — Equivalent Configuration Using Docker Compose V2

Docker Compose describes server runtime settings as reviewable YAML: **image**, **command**, **ports**, **volumes**, and restart policy. Compose **is not** a different InfluxDB version and **does not lock an image** if the file still uses a floating tag.

### B1. Compose for InfluxDB 3 Core

Create **`compose.v3.yaml`** in your personal lab directory with:

```yaml
services:
  influxdb3:
    image: influxdb:3.12.3-core
    ports:
      - "127.0.0.1:8181:8181"
    command:
      - influxdb3
      - serve
      - --node-id=lab-compose-01
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - influxdb3_data:/var/lib/influxdb3/data
      - influxdb3_plugins:/var/lib/influxdb3/plugins
    restart: unless-stopped

volumes:
  influxdb3_data:
    name: influxdb3-compose-data
  influxdb3_plugins:
    name: influxdb3-compose-plugins
```

This file pins both the **image tag** and **node ID**. Compose automatically manages the network for the `influxdb3` service; if you later add a Telegraf container in the same file, its internal hostname will be `http://influxdb3:8181`. Conversely, clients running **on the host** use `http://127.0.0.1:8181`. `localhost` **inside the Telegraf container** refers to the Telegraf container itself, not the database.

**Important:** Lab A is occupying host port `8181`. Before switching to Lab B, stop it with `docker stop influxdb3-run`; the two labs use **separate volumes and node IDs** and do not share data. To run both simultaneously, change the **host port** in Compose to `127.0.0.1:8281:8181` and connect via `8281`, keeping the container port at `8181`.

### B2. Prepare Ownership for Both Compose Named Volumes

```bash
docker volume create influxdb3-compose-data
docker volume create influxdb3-compose-plugins

docker run --rm --user root \
  -v influxdb3-compose-data:/var/lib/influxdb3/data \
  --entrypoint chown influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/data

docker run --rm --user root \
  -v influxdb3-compose-plugins:/var/lib/influxdb3/plugins \
  --entrypoint chown influxdb:3.12.3-core \
  1500:1500 /var/lib/influxdb3/plugins
```

This is a **one-time preparation on empty volumes**, before the server writes data. Do not run uncontrolled permission changes on production volumes holding data. If using bind mounts, replace this step by setting appropriate host ownership/permissions.

### B3. Validate, Start, Observe Logs, and Verify the Server

```bash
# Run in the directory containing compose.v3.yaml
docker compose -f compose.v3.yaml config --quiet
docker pull influxdb:3.12.3-core
docker compose -f compose.v3.yaml up -d --pull never
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=80 influxdb3
docker compose -f compose.v3.yaml exec influxdb3 influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping
```

`config --quiet` checks Compose syntax; `up -d` starts in detached mode, and `logs` aids diagnostics. `--pull never` uses the **already-pulled image** and stops Compose from silently fetching a different tag during startup. However, **a tag can still be reassigned** when someone explicitly runs `docker pull` later; total immutability requires pinning by **digest** in Section 6.

After starting, create a **dedicated operator token for Lab B**:

```bash
docker compose -f compose.v3.yaml exec influxdb3 \
  influxdb3 create token --admin

read -r -s -p 'InfluxDB 3 Compose token: ' INFLUX3_COMPOSE_TOKEN
printf '\n'

docker compose -f compose.v3.yaml exec \
  -e INFLUXDB3_AUTH_TOKEN="$INFLUX3_COMPOSE_TOKEN" \
  influxdb3 influxdb3 create database lab_metrics
```

The token from **Lab A** does not work on Lab B because they use **different volumes/catalogs**. Create the token once when the instance has no operator token, store it in a secret store, and use `$INFLUX3_COMPOSE_TOKEN` when running HTTP write/read commands like in Step A5.

### B4. Recreate Container While Preserving Data

After writing a test point to Lab B, run:

```bash
# Remove Compose project service containers/network, KEEPING named volumes.
docker compose -f compose.v3.yaml down
docker compose -f compose.v3.yaml up -d --pull never
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=30 influxdb3

# Reuse the Lab B token to read data:
curl -sS -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUX3_COMPOSE_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT time,host,usage_pct FROM cpu ORDER BY time DESC LIMIT 5'
```

**Expected conclusion:** data survives `down` and `up` because **named volumes are not removed**. Strictly **avoid** adding `-v` to `docker compose down -v` during persistence verification: that flag deletes Compose-managed named volumes and can wipe lab data. `docker volume prune` and `docker system prune --volumes` also require extreme caution.

## 5. Alternative Lab — InfluxDB 2 OSS with Compose and Secrets

This branch is for labs requiring **Flux**, **buckets**, tasks, and the built-in InfluxDB 2 UI. It does not use native `/api/v3/*` endpoints, `influxdb3 serve` flags, or `INFLUXDB3_AUTH_TOKEN`. The host port is `8086`, TSM data lives in `/var/lib/influxdb2`, and configuration lives in `/etc/influxdb2`.

### C1. Prepare Three Secret Files for Initial Setup

Bash example **in your personal lab directory**:

```bash
umask 077
mkdir -p secrets
printf '%s' 'labadmin' > secrets/influxdb2-username

read -r -s -p 'InfluxDB 2 admin password: ' INFLUX2_PASSWORD
printf '\n'
printf '%s' "$INFLUX2_PASSWORD" > secrets/influxdb2-password
unset INFLUX2_PASSWORD

read -r -s -p 'InfluxDB 2 operator token: ' INFLUX2_OPERATOR_TOKEN
printf '\n'
printf '%s' "$INFLUX2_OPERATOR_TOKEN" > secrets/influxdb2-token
unset INFLUX2_OPERATOR_TOKEN
```

Keep secret files **outside Git**, enforce strict permissions, and avoid short/guessable tokens. These secrets are mounted into the container at `/run/secrets/...`. Docker Compose secrets are intended for **self-hosted labs** and are not a dedicated secret store; anyone with read access to the host filesystem or container can still access them.

### C2. Contents of `compose.v2.yaml`

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    ports:
      - "127.0.0.1:8086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME_FILE: /run/secrets/influxdb2-username
      DOCKER_INFLUXDB_INIT_PASSWORD_FILE: /run/secrets/influxdb2-password
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN_FILE: /run/secrets/influxdb2-token
      DOCKER_INFLUXDB_INIT_ORG: laborg
      DOCKER_INFLUXDB_INIT_BUCKET: lab_metrics
    secrets:
      - influxdb2-username
      - influxdb2-password
      - influxdb2-token
    volumes:
      - influxdb2_data:/var/lib/influxdb2
      - influxdb2_config:/etc/influxdb2
    restart: unless-stopped

secrets:
  influxdb2-username:
    file: ./secrets/influxdb2-username
  influxdb2-password:
    file: ./secrets/influxdb2-password
  influxdb2-token:
    file: ./secrets/influxdb2-token

volumes:
  influxdb2_data:
  influxdb2_config:
```

Unlike v3, the official v2 image provides **automatic setup** via `DOCKER_INFLUXDB_INIT_*` when the **data volume has no existing state**. On restarts with an already initialized volume, those environment variables **do not re-create** users, tokens, or buckets. Changing `DOCKER_INFLUXDB_INIT_BUCKET` to a new name and running `up -d` does not rename or add the bucket automatically: manage it via administrative operations on the running instance.

### C3. Run and Verify v2 Parameters

```bash
docker compose -f compose.v2.yaml config --quiet
docker pull influxdb:2.10.1
docker compose -f compose.v2.yaml up -d --pull never
docker compose -f compose.v2.yaml ps
docker compose -f compose.v2.yaml logs --tail=80 influxdb2
docker compose -f compose.v2.yaml exec influxdb2 influxd version
curl -sS http://127.0.0.1:8086/health
```

Expect `influxd version` and the `version` field of `/health` to confirm **server 2.10.1**; the v2 web UI is at `http://127.0.0.1:8086`. `influx version` is the **CLI** version and is not evidence of the server version. If initialization errors occur, inspect logs, secret file permissions, and **volume state** before retrying; never run `down -v` as a “quick fix” if you need to keep existing data.

Test writing a point via API v2, prompting for the token on the host (do not read tokens from logs):

```bash
read -r -s -p 'InfluxDB 2 token: ' INFLUX2_TOKEN
printf '\n'

curl -sS -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=laborg&bucket=lab_metrics&precision=ns' \
  -H "Authorization: Token $INFLUX2_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=lab-01,env=dev usage_pct=42.5'

curl -sS -X POST \
  'http://127.0.0.1:8086/api/v2/query?org=laborg' \
  -H "Authorization: Token $INFLUX2_TOKEN" \
  -H 'Accept: application/csv' \
  -H 'Content-Type: application/vnd.flux' \
  --data 'from(bucket: "lab_metrics") |> range(start: -1h) |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_pct")'
```

A successful write returns `204 No Content`; the Flux query should show `_measurement=cpu` and `_value=42.5`. Unlike v3 SQL, Flux projects data into `_time`, `_measurement`, `_field`, and `_value` columns alongside tags. Double-check the URI, `org`, and `bucket` names if no data is returned.

### If Studying InfluxDB 1 OSS

InfluxDB 1 is the **legacy** branch using InfluxQL and `/var/lib/influxdb`; never reuse volumes/configs across v2/v3. Minimal Docker example for a localhost lab on a separate port:

```bash
docker volume create influxdb1-lab-data
docker run -d --name influxdb1-lab \
  -p 127.0.0.1:8286:8086 \
  -v influxdb1-lab-data:/var/lib/influxdb \
  influxdb:1.13.2
docker exec influxdb1-lab influxd version
curl -sS -i http://127.0.0.1:8286/ping
```

This example only demonstrates **pinning the image and volume**. V1 still requires creating databases/retention policies and configuring dedicated authentication outside a lab. Docker v1/v2/v3 have **incompatible on-disk storage structures**; simply changing the image tag while keeping the old volume is not a valid upgrade.

## 6. Image Tags and Digests: Two Levels of Version Locking

### 6.1. What Benefit Does a Full Version Tag Provide?

For example:

```yaml
services:
  influxdb3:
    image: influxdb:3.12.3-core
```

This tag identifies the **exact software release** and is easy to review. However, a Docker registry **can reassign a tag to a different manifest** (due to publisher rebuilds or registry updates). If the whole team requires **the exact same image bytes**, lock the **digest of the approved image** as well.

### 6.2. Inspecting the Real Digest and Using It in Compose

```bash
docker pull --platform linux/amd64 influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core \
  --format '{{json .RepoDigests}}'
docker image inspect influxdb:3.12.3-core \
  --format '{{.Os}}/{{.Architecture}}'
```

Check `RepoDigests`, registry, and actual platform. Once you have the **full** verified `sha256:<digest>` string, you can update the image line in Compose using this **syntax example**:

```yaml
services:
  influxdb3:
    # Replace placeholder with the verified digest from the registry.
    image: influxdb@sha256:REPLACE_WITH_REAL_DIGEST
    platform: linux/amd64
```

`REPLACE_WITH_REAL_DIGEST` is a **placeholder, not a runnable image**. Never use a tarball checksum from a download page as a Docker manifest digest. The digest of a **multi-arch manifest list** and that of a **per-architecture image manifest** may also differ; record both the exact source and platform to prevent “works on my machine” discrepancies.

**Reviewable practice:** in lab documentation, record the reference tag (`influxdb:3.12.3-core`), actual digest, platform, verification date, and reviewer name. In production Compose, use the immutable digest, keeping the human-readable tag/version in a comment for operators.

### 6.3. Lockfiles Beyond the Image

Pinning the Docker image alone is not enough for reproducibility. An environment record also needs:

| Component | Example Value | Why It Matters |
|---|---|---|
| Image | `influxdb:3.12.3-core` | Server/product version |
| Digest and platform | Observed SHA-256 + `linux/amd64` | Exact bytes/architecture |
| Compose config | Git revision of `compose.v3.yaml` | Ports, volumes, commands, restart policy |
| Node ID | `lab-compose-01` | Matches existing catalog/object-store prefix |
| Storage backend | `file`, volume `influxdb3-compose-data` | Identifies where data lives |
| Database/retention | `lab_metrics`, retention in days | Querying and data lifecycle |
| CLI/SDK/Telegraf | Individual versions, API details | Avoids confusing client with server |
| Timestamp and evidence | Version headers/health, smoke test results | Proves runtime matches manifest |

## 7. Persistent Storage, Backups, and Lab Limitations

Docker containers **can be deleted and recreated**, while DB data must live on independent storage. Distinguish:

| Mechanism | After Same-Container Restart | After Container Recreation | Notes |
|---|---|---|---|
| **Container writable layer** (no mount) | Usually persists | **Lost if old container is deleted** | Unsuitable for durable data |
| **Named volume** | Persists | Persists **if the same volume is reused** | Easy for labs, path managed by Docker |
| **Bind mount** | Persists | Persists if mapped to the same host folder | Requires host permissions, file sharing, host backups |
| **InfluxDB 3 `memory` object store** | Not guaranteed | Lost | Temporary demos only, not for persistence testing |
| **Configured S3/object storage** | Persists per object store policy | Persists if reattached with matching bucket/prefix/node | Different architecture with dedicated IAM/backup governance |

**Volume persistence does not equal having a valid backup.** Databases may maintain WALs, catalogs, metadata, and storage files updated while the server is running; casually copying files during active writes may produce an inconsistent snapshot. For production backups, follow **version- and engine-specific backup/restore instructions**, drill restores in an isolated environment, and verify restored data points and permissions. For InfluxDB 3 Enterprise, also verify whether the cluster uses the legacy or upgraded Parquet engine and its topology.

### Safe Operational Inspection Commands

```bash
docker volume ls
docker volume inspect influxdb3-compose-data
docker compose -f compose.v3.yaml ps
docker compose -f compose.v3.yaml logs --tail=100 influxdb3
docker stats --no-stream
```

`docker volume inspect` does not validate InfluxDB data consistency; it only inspects Docker volume metadata. `docker stats` samples container CPU/memory; inspect time-series metrics emitted by the application to evaluate ingest/query performance.

## 8. Connecting Telegraf and Applications with Compose

Confusing the **host endpoint** with **service DNS** is a common mistake when containerizing Telegraf:

```text
Application running on host
     |
     | http://127.0.0.1:8181
     v
Docker host port 8181 ---> Compose service "influxdb3":8181
                                ^
                                |
                     http://influxdb3:8181
                                |
                     Telegraf on same network
```

When Telegraf is in the same Compose project, use the service hostname `influxdb3`; **do not use** `localhost:8181` because that points to the Telegraf container. If Telegraf runs on the host, use `127.0.0.1:8181`. For InfluxDB 2, the service is `influxdb2` and the port is `8086`.

Line Protocol can be sent to v3 Core via the native API or v1/v2 compatibility APIs; Telegraf can use `[[outputs.influxdb_v2]]` where the v3 database maps to the `bucket` parameter in the compatibility API. Therefore, **a v2 plugin name does not imply the server must be v2**. Pin the **Telegraf image version**, plugin, config, and secret token if adding that container; do not assume Core-only routes work identically on every cloud product.

**Do not use `depends_on` alone as a substitute for readiness checks.** Compose may start containers in order while InfluxDB is still loading its catalog or before tokens/databases exist. Configure product- and auth-appropriate readiness probes; applications/Telegraf should retry with backoff on connection failures. Avoid container healthchecks invoking `curl` *inside the container* if the image lacks the `curl` binary; use tools present in the image or probe from the host/client.

## 9. Docker and Compose Troubleshooting Table

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| `Cannot connect to Docker daemon` | Docker Engine/Desktop not running or wrong context | Check `docker version`, `docker context ls`, start the right daemon |
| `port is already allocated` | Host 8086/8181 occupied by another service | Run `docker ps`; stop the conflicting lab or change the **host port** |
| v3 container exits immediately with `Permission denied` | UID 1500 cannot write to volume/bind mount | Check mount and ownership; chown the **lab volume** before starting |
| v3 empty after recreation | Different node ID, volume, data-dir, or object-store | Match `--node-id`, `--data-dir`, and volume name |
| `docker compose config` error | Bad YAML indentation/colon, wrong secret name or path | Fix template file; check relative paths |
| v2 ignores new bucket/admin after env edit | `DOCKER_INFLUXDB_INIT_*` applies only at **initial setup** | Administer via the running server; do not wipe volumes to re-init |
| `401`/`403` on write | Wrong or under-privileged token; Lab A token used on Lab B | Verify token/DB/bucket; do not print tokens to logs |
| `404` on `/api/v3/query_sql` | Running v2 or wrong reverse proxy/endpoint | Check headers/build and use generation-appropriate route |
| `GET /ping` returns a different version than selected image | Hitting wrong port/container or proxy | Check `docker compose ps`, `docker exec ... --version`, and URL |
| `docker pull` fails to reproduce old bytes | Tag was reassigned or different platform pulled | Use approved digest along with `platform` |
| Write returns `204` but query finds no point | Wrong database/bucket, timestamp/precision, or time range | Verify write/read target and query recent time window |
| V3 SQL reports `Flux not supported` | Running a v2 Flux query against v3 | Rewrite in SQL/InfluxQL or practice on the 2 OSS branch |
| Containerized Telegraf cannot reach `localhost` | `localhost` refers to the Telegraf container itself | Use Compose service hostname and container port |

### Three Distinct Verification Levels

1. **Container running:** `docker compose ps` or `docker ps` reports running. Does not prove the DB is ready.
2. **Server on exact version:** binary inside container + `GET /ping` or `GET /health` (v2) confirms build/product. Does not prove reads/writes work.
3. **Data path working:** database created/accessible, HTTP write succeeds, query returns matching fields/tags/timestamp, and data survives restart/recreate. This is the passing level for this lab.

## 10. Capstone Exercise and Acceptance Criteria

**Scenario:** your team needs a lab for temperature and CPU sensor telemetry where data survives restarts. Person A uses Windows Docker Desktop, Person B uses Linux. Both must read the same schema and run the same queries.

Execute along **one chosen branch** (defaulting to v3 Core):

1. Record **product + full image tag + platform** before pulling. For absolute byte-level reproducibility, record the verified **digest**.
2. Run via `docker run` with a named volume, bind the port to `127.0.0.1`, and confirm `influxdb3 --version` and `GET /ping`.
3. Create an admin token securely, create a database, and test writing:

   ```text
   cpu,host=lab-01,env=dev usage_pct=42.5,cores=8i
   environment,device_id=sensor-01,site=factory-a temperature_c=26.4,humidity_pct=58.0
   ```

4. Run the Compose setup **with separate volumes**, create its token/database, write both points again, and query with SQL.
5. Run `docker compose down` (without `-v`), `up -d`, and verify **both points** remain. Save logs/evidence with **tokens redacted**, alongside query output and binary version.
6. Explain why if Team B uses `influxdb:latest` or puts `localhost` inside a Telegraf container, their lab may behave differently from Team A's.

**Passing criteria:** correct v3 Core `3.12.3-core` branch (or explicitly stated branch), matching version headers/binary, recorded image/digest/architecture, persistent volumes, no exposed tokens, points written with tags and fields, SQL returning accurate data **after recreation**, and a reviewable Compose configuration. For the v2 branch, substitute SQL/database with Flux/org/bucket and prove setup runs only on a fresh volume.

## 11. Official Source Documentation for Deployment Reference

Commands and tags in this lesson are based on official documentation; before production deployment, consult the matching release docs as Docker images, flags, and APIs can change across versions:

1. [Docker Hub — InfluxDB official image and tags](https://hub.docker.com/_/influxdb/tags) — look up `influxdb:3.12.3-core`, `2.10.1`, `1.13.2`, and per-platform details.
2. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/) — pinning specific image versions and selecting architecture.
3. [InfluxDB 3 Core — Set up (Docker and Compose)](https://docs.influxdata.com/influxdb3/core/get-started/setup/) — `influxdb3 serve`, node ID, volumes, UID 1500, loopback bind, tokens, and Compose.
4. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/get-started/write/) and [Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — writing Line Protocol, SQL/InfluxQL queries, and API verification.
5. [InfluxDB 2 OSS — Docker Compose](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/) — `DOCKER_INFLUXDB_INIT_*`, Docker secrets, data/config volumes.
6. [InfluxDB 1 OSS — Install with Docker](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/) — port 8086, v1 directories, and running legacy containers.
7. [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/) and [Image digests](https://docs.docker.com/dhi/core-concepts/digests/) — `image`, `ports`, `volumes`, `secrets`, and pinning by digest.

**Remember:** an InfluxDB Docker/Compose lab is reproducible when **product, image tag/digest, platform, volumes, node ID, API, and write–read results** are all verified. Getting a container running is only step one; data living in the right location and surviving recreation is what proves the setup is suitable for learning and operations.
