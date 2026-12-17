# Choosing a Practice Track and Pinning Server, CLI, and SDK Versions

## Problem: how do two engineers reproduce the exact same lab result?

A team wants to learn InfluxDB for storing **server metrics**, **sensor temperatures**, and **device events**. One person runs `influxdb:latest` on Docker, another installs the `influx` CLI and a new Python SDK, and a third copies a Flux query from InfluxDB 2 docs. All three send InfluxDB Line Protocol yet get different outcomes: the server might be v3, the CLI v2, and Flux is unsupported in InfluxDB 3.

For the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, to properly learn how to organize, query, and operate time-series data, you must **pick one product track first**, and then **pin the version of every component**. A reproducible lab record must capture: product, server version, exact CLI used, SDK and Python runtime, API/language, database/bucket name, storage config, Telegraf write path, and verification results.

**Expected outcome:** after this lesson, learners can select the right InfluxDB track, run an end-to-end write–read path, understand version pinning, distinguish API errors from version mismatches, and produce a "version lock manifest" ready for a repository or ops runbook. The version numbers below are **practice baselines verified on 2026-12-07**, not a promise that they remain the latest forever.

## 1. Choose a track by goal, not by familiar command names

| Practice goal | Recommended track | Data model and query | Appropriate tools |
|---|---|---|---|
| Starting fresh with metrics/sensors, SQL queries, learning Parquet/Arrow | **InfluxDB 3 Core** | `database → table`; **SQL** or InfluxQL | `influxdb3` CLI + `influxdb3-python` |
| Learning **Flux**, buckets, tasks, and built-in admin UI | **InfluxDB 2 OSS** | `organization → bucket`; **Flux**, InfluxQL via DBRP compatibility | `influx` 2.x CLI + `influxdb-client` |
| Maintaining existing workloads on legacy database/retention policies | **InfluxDB 1 OSS** | `database → retention policy → measurement`; **InfluxQL** | `influx` v1 shell + `influxdb` SDK |
| Requiring enterprise features, high availability, or historical queries beyond Core limits | **InfluxDB 3 Enterprise** | `database → table`; SQL/InfluxQL | `influxdb3`, v3 SDK; plus Enterprise license/configuration |
| No server administration | **Specific Cloud product** | Depends on Cloud (TSM), Cloud Serverless, Cloud Dedicated, or InfluxDB 3 Cloud | Product-appropriate SDK/API; record version/build reported by the service |

**Default starting choice from scratch:** use **InfluxDB 3 Core**, since modern goals focus on time-series collection and SQL querying. Switch to **2 OSS** when Flux/buckets/tasks are required, or **1 OSS** when compatibility with an existing v1 system is needed. For deep historical analysis, note that **InfluxDB 3 Core limits a single query's time range to roughly 72 hours**; Enterprise has different historical query capabilities and storage internals. Never pick Core assuming multi-year queries behave identically to Enterprise.

Selection flowchart:

```mermaid
flowchart TD
    A["InfluxDB hands-on lab"] --> B{"Pre-existing tech constraint?"}
    B -->|"v1: database/RP, InfluxQL"| C["1.x Track (legacy)"]
    B -->|"v2: Flux, bucket, tasks"| D["2 OSS Track"]
    B -->|"None"| E{"Need long historical queries or HA?"}
    E -->|"Yes"| F["Consider 3 Enterprise / appropriate Cloud"]
    E -->|"No"| G["3 Core + SQL Track"]
    C --> H["Pin server/CLI/SDK/API"]
    D --> H
    F --> H
    G --> H
    H --> I["Test write + read on the same data point"]
    I --> J["Save version and output evidence"]
```

### Do not equate three different version numbers

- **Server**: the software accepting writes, storing, and returning data. Examples: `InfluxDB 3 Core 3.12.3`; InfluxDB 2 OSS `2.10.1`.
- **CLI**: the program you run to administer or query. In v2, the `influx` CLI has been **versioned separately from `influxd`** since v2.1; for instance, server `2.10.1` works with CLI `2.9.1`. In v3, the `influxdb3` binary serves both server and CLI subcommands; if invoked inside the same server container, they share the exact same build.
- **SDK**: the library calling APIs from application code. Version `influxdb3-python==0.21.0` **does not** require server version `0.21.0`. Those follow independent release cycles; compatibility is determined by **endpoints, protocols, features, and live testing**.

| Track | Server pin example | CLI pin example | Python SDK pin example |
|---|---|---|---|
| 1 OSS (legacy) | `influxdb:1.13.2` | `influx` shell from matching v1 image/server | `influxdb==5.3.2` |
| 2 OSS (Flux) | `influxdb:2.10.1` | `influx` CLI **2.9.1** (separate package) | `influxdb-client==1.50.0` |
| 3 Core (SQL) | `influxdb:3.12.3-core` | `influxdb3` **3.12.3** from same image | `influxdb3-python==0.21.0` |
| 3 Enterprise | `influxdb:3.12.3-enterprise` | `influxdb3` from matching Enterprise build | `influxdb3-python==0.21.0` after verifying required APIs |
| Managed Cloud | **Cannot pin server binary** if provider manages upgrades | CLI compatible with product API | API-compatible SDK; pin SDK version and re-test after service updates |

These versions are **an illustrative matrix** for learning compatibility control, not a vendor certification matrix and not an instruction to upgrade production machines. On legacy tracks, prioritize keeping **the exact running instance version** when reproducing bugs; do not switch to v1.13.2 solely because of this table. Every component still needs a smoke test.

## 2. Version pinning rules for reproducibility

### 2.1. Pinning strength from weak to strong

| Docker image reference | Meaning | Long-term reproducibility? |
|---|---|---|
| `influxdb:latest` | Default tag, can jump **major** versions or products | **No** |
| `influxdb:3-core`, `influxdb:2` | Tracks a branch, drifts to newer releases | **No** |
| `influxdb:3.12-core`, `influxdb:2.10` | Fixes minor, drifts across patches | Incomplete |
| `influxdb:3.12.3-core`, `influxdb:2.10.1` | Specifies patch and product | **Good for labs**, though Docker tags can technically be re-pushed by publishers |
| `influxdb@sha256:…` | Locks content **digest** of the image | **Strongest** for exact rebuilds, requires matching architecture and registry |

From 2026 onward, InfluxData Docker guidance emphasizes **not relying on `latest`** because tag mappings can shift across products. For instruction, **full version tags** are readable; for CI/production, pair readable tags with **verified digests**. Example commands to inspect the digest of a pulled image:

```bash
docker pull influxdb:3.12.3-core
docker image inspect influxdb:3.12.3-core --format '{{json .RepoDigests}}'
docker image inspect influxdb:3.12.3-core --format '{{.Os}}/{{.Architecture}}'
```

Record the **actual returned digest** and platform (`linux/amd64` or `linux/arm64`). Never grab an SHA-256 checksum for a `.tar.gz` download from a website and treat it as a Docker image digest: they are different checksums.

### 2.2. Pinning SDK and runtime versions

Example using **Python 3.11** on Linux/macOS/WSL (each track gets **its own virtual environment**):

```bash
python3.11 -m venv .venv-influx3
source .venv-influx3/bin/activate
python -m pip install 'influxdb3-python==0.21.0'
python -m pip check
python -m pip freeze
python --version
```

If studying **Flux/v2**, create a separate virtual environment and install `influxdb-client==1.50.0`. If reproducing **v1**, use `influxdb==5.3.2`. Package names, import modules, and APIs across all three SDKs **differ**:

```python
# v1: pip install influxdb==5.3.2
from influxdb import InfluxDBClient

# v2: pip install influxdb-client==1.50.0
from influxdb_client import InfluxDBClient

# v3: pip install influxdb3-python==0.21.0
from influxdb_client_3 import InfluxDBClient3
```

Pinning direct packages with `==` is only step one. `pip freeze` records **transitive dependencies**; use lockfiles/constraints files or your team's dependency manager to reproduce the exact **Python runtime and OS/architecture**. Never install all three SDKs into a single shared virtual environment just for convenience: class names overlap while APIs differ.

In other ecosystems, apply the same rule: `package-lock.json`/`npm ci` for Node.js, `go.mod` + `go.sum` for Go, and pinned dependency versions/lockfiles in Java/Gradle. Always record **language, runtime version, SDK package, and SDK version**, since "v3 SDK" is too vague to rebuild an environment.

### 2.3. Version lock manifest (illustrative template)

After picking a track, record a manifest like this in **your own practice project's** config docs; this is a template and **does not require creating a new file during the lesson**:

```yaml
lesson: influxdb-lab
checked_at_utc: "2026-12-07"
branch: "v3-core-sql"
deployment:
  product: "InfluxDB 3 Core"
  image: "influxdb:3.12.3-core"
  image_digest: "REPLACE_WITH_OBSERVED_SHA256_DIGEST"
  platform: "linux/amd64"
  host_endpoint: "http://127.0.0.1:8181"
  node_id: "lab-node-01"
  object_store: "file"
  database: "lab_metrics"
client:
  cli_binary: "influxdb3"
  cli_version: "3.12.3 (same image as server)"
  runtime: "Python 3.11.x"
  package: "influxdb3-python"
  package_version: "0.21.0"
  import_name: "influxdb_client_3"
contract:
  query_language: "SQL"
  query_api: "/api/v3/query_sql"
  write_api: "/api/v3/write_lp"
  timestamp_precision: "ns (or omit timestamp for server-assigned time)"
  expected_measurement: "cpu"
checks:
  server_version_verified: false
  cli_version_verified: false
  sdk_import_verified: false
  write_read_smoke_passed: false
```

`REPLACE_WITH_OBSERVED_SHA256_DIGEST` is an **unusable** placeholder; replace it with the real digest before strict deployment. The `false` booleans must only flip to `true` **after actual verification**, never guessed. Secrets like tokens/passwords **must never be committed to Git in manifests**.

## 3. Practice track A — InfluxDB 3 Core: SQL + v3 SDK

**Prerequisites:** Docker/Docker Desktop capable of running Linux images, host port `8181` available. Shell examples below target **Bash/WSL/Git Bash**; on PowerShell use `curl.exe` for HTTP calls and adjust environment variable syntax. Pick this track to learn modern line protocol, SQL, and columnar querying.

### A1. Start the pinned server with persistent volume

```bash
docker pull influxdb:3.12.3-core
docker volume create influxdb3-core-lab-data

# Default image uses UID/GID 1500:1500; grant ownership on the lab volume:
docker run --rm --user root \
  --volume influxdb3-core-lab-data:/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3.12.3-core 1500:1500 /var/lib/influxdb3/data

docker run -d --name influxdb3-core-lab \
  --publish 127.0.0.1:8181:8181 \
  --volume influxdb3-core-lab-data:/var/lib/influxdb3/data \
  influxdb:3.12.3-core influxdb3 serve \
    --node-id lab-node-01 \
    --object-store file \
    --data-dir /var/lib/influxdb3/data
```

**Why this config matters:** `--node-id` binds the node to its storage path, `--object-store file` persists data into the volume, and `--publish 127.0.0.1:8181:8181` restricts host exposure to loopback. The `chown` step only prepares the newly created lab volume. When restarting against the same data, keep the **same node ID** and volume. Do not use `--object-store memory` if tests must prove data survives restarts.

### A2. Verify the server and create an operator token

```bash
docker exec influxdb3-core-lab influxdb3 --version
curl -sS -i http://127.0.0.1:8181/ping

# Run once only on a fresh instance, from an interactive terminal:
docker exec -it influxdb3-core-lab influxdb3 create token --admin
```

Expect `influxdb3 --version` to print **3.12.3** and `GET /ping` to return headers `x-influxdb-version` and `x-influxdb-build: Core`. Never infer the server version from `SELECT version()`: in v3 SQL, that expression can return the **Apache DataFusion** version.

Run the last command only when **no operator token exists yet**. Store the generated token string in a secret store; it is **shown only once at creation** and cannot be retrieved later. Keep the lab port bound solely to loopback before token creation because v3 Core's initial token creation endpoint may accept unauthenticated requests. Production environments must use pre-provisioned token workflows and proper network protections.

### A3. Create a database, write a current point, and query SQL

In **Bash**, set the token in your local session by reading from your secret store (never hardcode live values into shared docs):

```bash
read -r -s -p 'InfluxDB3 operator token: ' INFLUXDB3_AUTH_TOKEN
echo

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 create database \
  --retention-period 7d lab_metrics

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 write --database lab_metrics \
  'cpu,host=lab-01,env=dev usage_user=41.2'

docker exec -e INFLUXDB3_AUTH_TOKEN="$INFLUXDB3_AUTH_TOKEN" \
  influxdb3-core-lab influxdb3 query --database lab_metrics \
  "SELECT time, host, env, usage_user FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

Here `cpu` is the measurement/table, `host` and `env` are tags, and `usage_user` is a field; omitting the timestamp lets the server assign **current time**. This fits **Core's** roughly 72-hour query window limit and avoids historical timestamp mix-ups. When passing explicit timestamps, declare precision `ns/us/ms/s`; this is part of the data contract to lock alongside producers.

Note: passing secrets via `docker exec -e` is convenient in a lab, yet shell/CLI commands can expose secrets in process lists or history. Never pass operator tokens this way in shared systems; use secret stores and scoped permissions instead. In InfluxDB 3 Core, retention period is set at **database creation**; future changes follow product limits, so do not treat `7d` as freely mutable later.

### A4. Pin the Python SDK and verify the query path

Example inside a virtual environment with `influxdb3-python==0.21.0` installed:

```python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host="http://127.0.0.1:8181",
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
    database="lab_metrics",
)
try:
    rows = client.query(
        query="SELECT time, host, usage_user FROM cpu LIMIT 5",
        language="sql",
    )
    print(rows.to_pylist())  # PyArrow table, not a Flux result
finally:
    client.close()
```

When running the script **on the host**, `INFLUXDB3_AUTH_TOKEN` must be set in the Python process's own environment (separate from the container). `InfluxDBClient3.query` uses **Arrow Flight/gRPC**; if HTTP CLI queries succeed while the SDK reports connection failures, check proxy/gateway Flight forwarding and TLS before blaming server/SDK compatibility.

**Checkpoint A:** you read one `cpu` row with `host=lab-01`, and recorded server `3.12.3`, CLI `3.12.3`, and SDK `0.21.0`. Stop the lab with `docker stop influxdb3-core-lab`; restarting with `docker start` keeps data intact in the same container/volume. **Do not delete the volume** if persistence evidence is still needed.

## 4. Practice track B — InfluxDB 2 OSS: bucket + Flux + v2 CLI

Choose this only when the task requires **Flux**, **buckets**, **tasks**, or the exact OSS v2 interface. Default port is `8086`; this storage line uses **TSM**, distinct from the v3 engine.

### B1. Start server 2.10.1 and initialize org/bucket

```bash
docker pull influxdb:2.10.1
docker volume create influxdb2-lab-data
docker volume create influxdb2-lab-config

# These variables hold lab credentials; populate from a local secret before running.
read -r -s -p 'Lab admin password: ' INFLUX2_LAB_PASSWORD
echo
read -r -s -p 'Lab API token: ' INFLUX2_LAB_TOKEN
echo

docker run -d --name influxdb2-lab \
  --publish 127.0.0.1:8086:8086 \
  --volume influxdb2-lab-data:/var/lib/influxdb2 \
  --volume influxdb2-lab-config:/etc/influxdb2 \
  --env DOCKER_INFLUXDB_INIT_MODE=setup \
  --env DOCKER_INFLUXDB_INIT_USERNAME=labadmin \
  --env DOCKER_INFLUXDB_INIT_PASSWORD="$INFLUX2_LAB_PASSWORD" \
  --env DOCKER_INFLUXDB_INIT_ORG=laborg \
  --env DOCKER_INFLUXDB_INIT_BUCKET=lab_metrics \
  --env DOCKER_INFLUXDB_INIT_ADMIN_TOKEN="$INFLUX2_LAB_TOKEN" \
  influxdb:2.10.1
```

`DOCKER_INFLUXDB_INIT_*` variables only initialize an **empty, uninitialized volume**. Restarting a container with existing data **does not re-run setup** or replace stored tokens/buckets. In production, avoid passing passwords/tokens in Docker env vars visible via `docker inspect`; this is strictly for an isolated loopback lab.

### B2. Write, read, and verify versions

```bash
docker exec influxdb2-lab influxd version
curl -sS http://127.0.0.1:8086/health

curl -sS -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=laborg&bucket=lab_metrics&precision=ns' \
  --header "Authorization: Token $INFLUX2_LAB_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'cpu,host=lab-01,env=dev usage_user=41.2'
```

With the **separately installed** v2 `influx` CLI, verify version and query Flux:

```bash
influx version  # expects CLI 2.9.1, not server 2.10.1
influx query \
  --host http://127.0.0.1:8086 \
  --org laborg \
  --token "$INFLUX2_LAB_TOKEN" \
  'from(bucket: "lab_metrics") |> range(start: -1h) |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")'
```

Once the `influx` CLI is configured, the matching Python SDK is `influxdb-client==1.50.0`, imported with `from influxdb_client import InfluxDBClient`. The v2 SDK calls `/api/v2/write` and `/api/v2/query`; **do not** switch to `influxdb3-python` merely to try SQL syntax.

**Checkpoint B:** `/health` confirms **server 2.10.1**; `influx version` confirms **CLI 2.9.1**; Flux query reads data from bucket `lab_metrics`. If using the InfluxQL API, configure **DBRP** mappings (database/retention policy ↔ bucket) instead of guessing from bucket names.

## 5. Practice track C — InfluxDB 1 OSS: InfluxQL and retention policies

This track serves **reading and maintaining legacy v1 systems**, not defaults for greenfield projects. Example runs released **v1.13.2** on host port `8087` to avoid conflicting with the v2 track:

```bash
docker pull influxdb:1.13.2
docker volume create influxdb1-lab-data

docker run -d --name influxdb1-lab \
  --publish 127.0.0.1:8087:8086 \
  --volume influxdb1-lab-data:/var/lib/influxdb \
  influxdb:1.13.2

docker exec influxdb1-lab influxd version
curl -sS -i http://127.0.0.1:8087/ping
```

Create a database and write a point via **HTTP API v1**:

```bash
# Run only in an unauthenticated lab; do not copy this setup to production.
curl -sS -X POST 'http://127.0.0.1:8087/query' \
  --data-urlencode 'q=CREATE DATABASE lab_metrics'

curl -sS -i -X POST \
  'http://127.0.0.1:8087/write?db=lab_metrics' \
  --data-binary 'cpu,host=lab-01,env=dev usage_user=41.2'

curl -sS -G 'http://127.0.0.1:8087/query' \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SELECT * FROM cpu LIMIT 5'
```

This is **InfluxQL**, using the **database + retention policy + measurement** model rather than v2 buckets or v3 SQL tables. Python SDK `influxdb==5.3.2` provides a distinct `InfluxDBClient` class for the legacy API. When reproducing legacy issues, match the exact existing server, config file, retention policies, shard durations, and access controls. The example allows unauthenticated HTTP **only because it binds loopback for a synthetic-data lab**; real systems must enforce authentication/TLS per policy.

**Checkpoint C:** `/ping` and `influxd version` confirm 1.13.2; HTTP `/query` returns the CPU row just written. Do not run `influx bucket` or `influxdb3 query` against v1.

## 6. Enterprise and Cloud tracks: same API does not mean same product

| Deployment | Can you pin the server binary? | What must be pinned or recorded? |
|---|---|---|
| **Self-managed InfluxDB 3 Enterprise** | Yes; e.g., `influxdb:3.12.3-enterprise` | Image/digest, license, topology, storage mode, v3 CLI, SDK, schema/APIs, cluster history |
| **InfluxDB 3 Cloud** | Provider manages binary | Product name, endpoint, API capabilities, check timestamp, SDK, and query contract |
| **Cloud Serverless / Dedicated** | Provider manages service software | Product/region/endpoint, supported query/write APIs, SDK, service-side changes |
| **InfluxDB Cloud (TSM)** | Provider-managed | Explicitly record **TSM/v2**, Flux/InfluxQL, buckets, tokens, SDK for active API |

For **3 Enterprise**, beyond the version number you must record the **actual storage engine**: a fresh cluster on Enterprise 3.11+ may use the upgraded `.pt` engine, whereas an older cluster upgraded only by binary may still store Parquet. Never trigger an engine conversion command inside a lab meant only to check versions. Enterprise also does not turn into Core simply because both share the `influxdb3` CLI.

For **Cloud Serverless**, the backend is generation v3, yet **writes** commonly use v1/v2-compatible APIs while queries use SQL/InfluxQL. Do not assume every native v3 Core endpoint exists on Cloud Serverless. For **Cloud (TSM)**, watch for Flux and buckets; never infer v3 SQL from the "InfluxDB Cloud" label. On Cloud, replace "pinning the binary" with **recording the published product/release**, CLI/SDK versions, API surface, and **running a smoke test after every service change**.

## 7. Telegraf, precision, and data contracts must also align

After pinning server/CLI/SDK, also record the **ingest path** so the lab reflects collecting metrics, sensors, and events:

| Target server | Telegraf data delivery | Meaning |
|---|---|---|
| 1 OSS | `[[outputs.influxdb]]` → `/write` | Database/retention policy; v1 authentication config |
| 2 OSS / Cloud (TSM) | `[[outputs.influxdb_v2]]` → `/api/v2/write` | Organization, bucket, and token |
| 3 Core/Enterprise | v3 write API or **v1/v2 compatible**; Telegraf may use `outputs.influxdb_v2` | Under v2 compatibility, **bucket maps to the v3 database** |
| Cloud Serverless | Use the **write endpoint published by the product** (often v1/v2 compatible) | Do not assume Core's native `/api/v3/write_lp` |

Shared sample payloads:

```text
cpu,host=lab-01,env=dev usage_user=41.2
sensor,device_id=s-01,site=factory-a temperature_c=26.4
device_event,device_id=s-01,level=warn active=true
```

Everything before the space is **measurement and tags**; after the space are **fields**; omitting the timestamp lets the receiving server assign current time. In operational labs, lock down timestamp meaning and unit (such as nanosecond), decimal precision, field types, and retention policy. **Tags** filter and group series; placing every unique ID into tags drives high cardinality on v1/v2 TSM. Telegraf and its plugins should also have their versions/configs pinned whenever tests depend on plugin behavior, even though this lesson focuses on server/CLI/SDK.

## 8. Verify before finalizing the manifest

Do not mark an environment "locked" right after installing packages. Prove **the exact instance, tools, and data contract** in order:

1. **Server:** send `GET /ping` to **the real URL your application uses**; on v2 also inspect `GET /health`. Verify `x-influxdb-version`, `x-influxdb-build`, or health `version`; match against the server binary inside the container/host. Reverse proxies may strip headers, so do not equate missing headers with an empty version.
2. **CLI:** verify binary path and version (`influx version` on 2.x CLI; `influxdb3 --version` on v3; `influxd version` for v1/v2 servers). Avoid invoking another CLI on `PATH` or on a laptop and mistaking it for the server.
3. **SDK:** verify Python version, `pip show`, `pip freeze`, import module, and dependencies. Distinguish packages `influxdb`, `influxdb-client`, and `influxdb3-python`.
4. **Write:** send one line protocol point with **tags, numeric field, and known timestamp** (or omit timestamp and record "server-assigned time"). Verify HTTP status/CLI output; successful HTTP writes typically return `204 No Content`.
5. **Read:** query using the matching language from the target database/bucket, confirming values, tags, and timestamps. Use a suitable time window, especially on Core.
6. **Persistence and isolation:** restart **the same container/volume** if verifying durability; preserve node ID. Test in `dev` rather than accidentally writing to `prod`. Do not delete volumes or run engine upgrades during a smoke test.
7. **Record evidence:** log check date, product, server build, digest if applicable, CLI, SDK, sample query output, and owner. Only then submit the manifest and lockfiles for review.

### Common error diagnostic table

| Symptom | Likely check | Resolution |
|---|---|---|
| Flux returns "not supported" | Are you hitting **InfluxDB 3**? | Use v3 SQL/InfluxQL or switch to the proper v2 track |
| `influx version` shows 2.9.1 while server shows 2.10.1 | v2 CLI is **versioned separately** | Normal if features/APIs pass tests; record both |
| `404` calling `/api/v3/query_sql` | Hitting v2, wrong gateway, or wrong Cloud product? | Verify product/endpoint rather than blindly bumping versions |
| `401`/`403` | Missing/wrong token type or missing scope; v3 probes may require tokens | Supply a token matching the API; never paste secrets in logs |
| `200`/`204` on write yet query returns zero rows | Wrong database/bucket/org; timestamp outside range; wrong precision | Compare write/read targets, widen time range appropriately |
| v3 SDK fails gRPC/Flight while HTTP SQL works | Proxy/TLS/Flight forwarding, network, SDK compatibility | Inspect Flight transport and verify matching SDK |
| Data lost on restart | `memory` object store, unmounted volume, changed node ID, or wrong instance | Pin storage config/volume and verify persistence |
| Results change after `docker pull` with same tag | Tag drifted or platform changed | Compare image digest, platform, config, and endpoints |

## 9. Self-assessment exercise and completion criteria

Take a hypothetical project: Telegraf collects CPU every 10 seconds, temperature sensors report every minute, and device events emit on state changes. Pick **one** track from Section 1, write one CPU point via API/CLI, and query it back. For your chosen track, answer: *why this track; which server/CLI/SDK versions; at which step would a wrong token/API/precision be caught; and what evidence enables reproducing it on another machine?*

**A passing lab deliverable** includes:

- Track choice naming the **exact product** and rationale, not just "InfluxDB".
- Full versions of **server + CLI + SDK** (and runtime), plus **install source** and image digest if using Docker.
- Database/bucket name, query language, and write/query APIs **matching the generation**.
- Line protocol sample, actual write–read outputs, timestamp rules, and retention settings.
- Explicit notes for Cloud/Enterprise if the server or storage is provider-managed or unverified.

## Sources for version and API verification

Links below point to official InfluxData documentation and package registries; cross-check again on your **actual execution date** before applying to production:

1. [Docker Hub — influxdb official images and tags](https://hub.docker.com/_/influxdb/tags): confirms `1.13.2`, `2.10.1`, `3.12.3-core`, `3.12.3-enterprise`.
2. [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/) and [Get started: Set up](https://docs.influxdata.com/influxdb3/core/get-started/setup/): image pinning, volumes, UID 1500, node ID, tokens.
3. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) and [InfluxDB 3 CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/): SQL/InfluxQL, Core query span limits, and CLI syntax.
4. [InfluxDB OSS v2 — Install](https://docs.influxdata.com/influxdb/v2/install/) and [influx CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/): server `2.10.1`, separate CLI `2.9.1`.
5. [InfluxDB OSS v1 documentation](https://docs.influxdata.com/influxdb/v1/): working with databases/retention policies and InfluxQL.
6. [PyPI — influxdb3-python](https://pypi.org/project/influxdb3-python/0.21.0/), [influxdb-client](https://pypi.org/project/influxdb-client/1.50.0/), and [influxdb](https://pypi.org/project/influxdb/5.3.2/): package names and SDK versions used in examples.
7. [InfluxDB 3 Core — Compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): v1/v2-compatible endpoints when migrating ingest tools from legacy systems.

**Bottom line:** version pinning means locking **a verified practice contract** covering server, CLI, SDK, APIs, data shape, and storage configuration. Only once each piece is identified and write–read tested against the exact instance can lessons on tags/fields/timestamps, Telegraf, retention, alerting, and operational tuning be reliably reproduced.
