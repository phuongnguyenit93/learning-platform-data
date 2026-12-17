# Preparing the Environment and Verifying Requirements for the Selected Version

> **Chapter:** Installation and Tools. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This guide prepares the environment for storing and querying time-series data in InfluxDB for metrics, sensors, and events. The primary hands-on examples use **InfluxDB OSS 2.x**, the `influx` CLI, **Flux**, and **Telegraf**; the comparison for InfluxDB 3 Core is separated to avoid version confusion.

Merely having a running container does not prove a system is ready to learn and operate InfluxDB. The host might be running the wrong generation, exposing ports to external networks, using an incompatible CLI, lacking persistent volumes, or holding a token that cannot read a bucket. The purpose of preparation is to **confirm the version and requirements**, **verify the host and connectivity**, and then **perform a write → query → restart test** with clear results.

## 1. What Do You Need to Achieve?

After this lesson, you will be able to:

1. Distinguish **InfluxDB OSS 1.x**, **OSS 2.x**, **InfluxDB 3 Core**, **3 Enterprise**, and Cloud services based on query requirements.
2. Verify **OS, CPU architecture, Docker/Compose, RAM, disk, access permissions, ports, and system clock**.
3. Understand the `influxd` server, `influx` CLI, UI/API, Telegraf, and the **Flux** query language in InfluxDB 2.x; avoid confusing them with `influxdb3`.
4. Create an InfluxDB OSS 2.x lab with **Docker Compose** and **named volumes**, initialize an org/bucket/token, and check health.
5. Write points using **line protocol**, query them back with **Flux**, send a metric with Telegraf, and verify persistence across restarts.
6. Draft sizing based on point count, cardinality, and retention; evaluate **GO/NO-GO** criteria for real environments.
7. Troubleshoot port mix-ups, Docker tags, precision, token permissions, wrong-version queries, and hostname errors when Telegraf runs in a container.

## 2. Finalizing the Product Line Before Downloading Software

Different InfluxDB generations have different models and interfaces. Do not pick an image solely because its name contains `latest`; examine the deployed product, query language, learning objectives, and actual capabilities.

| Version/Product | Data Organization | Querying | Tools/Access Endpoints | Best Suited When |
|---|---|---|---|---|
| **InfluxDB OSS 1.x** | Database and retention policy | InfluxQL; some versions/configs support Flux | v1-style CLI/API | Maintaining legacy systems, planning migration |
| **InfluxDB OSS 2.x** | **Organization → bucket**; tokens for read/write permissions | **Flux**; InfluxQL via compatibility path when configured | `influxd`, `influx` CLI, HTTP **8086**, `/api/v2/write` and `/api/v2/query` | Learning 2.x buckets, Flux, dashboards/tasks |
| **InfluxDB 3 Core** | Database, tables/columns, object/file storage | **SQL/InfluxQL**, **Flux is not supported** | **`influxdb3`** CLI, default HTTP **8181**, 3.x API | New deployments where Core limits match the workload |
| **InfluxDB 3 Enterprise** | 3.x engine with Enterprise features | SQL/InfluxQL | 3.x toolset/API | Scaling/HA/historical query needs match Enterprise features |
| **InfluxDB Cloud** | Provider-managed; multiple product generations | Depends on the specific Cloud plan | Service-specific URL, token, API | Wanting to avoid self-operating servers while still verifying the API version |

**Choice for the lab:** **InfluxDB OSS 2.10.1** is the **specifically pinned example version** to illustrate InfluxDB 2.x and Flux. Before production use, check patches, compatibility, and upgrade procedures for a currently supported release. Do not blindly copy all commands from this lesson to 3 Core just because the name InfluxDB is similar.

**Important constraint of 3 Core:** current documentation states a query time-range limit of approximately **72 hours** per query, so workloads requiring direct 90-day queries must re-evaluate requirements or assess another product such as 3 Enterprise. **Data retention capability** and **the ability to execute a long-range query** are two separate questions.

### Environment Sign-Off Sheet, Used Before Installation

```text
Product: InfluxDB OSS 2.x
Example version: 2.10.1 (patch pinned, re-verify before production)
Querying: Flux
Host OS: ....................
CPU arch: amd64 / arm64 / other
Mode: Docker Engine + Compose; Linux container
Lab address: http://127.0.0.1:8086
Data: named volume /var/lib/influxdb2
Config: named volume /etc/influxdb2
Organization: lab-ops
Bucket: lab_raw; retention: 7d
Collector: Telegraf; outputs.influxdb_v2
CLI: influx CLI 2.x, verified separately from server
Success criteria: version + health + auth + write + query + restart
```

The names and retention above are **lab samples**; do not infer that they represent metadata or policies of any specific organization.

## 3. Components and Responsibilities

```mermaid
flowchart LR
  S["Sensor / application / OS"] --> T["Telegraf input/parser"]
  T -->|"line protocol"| W["InfluxDB 2.x /api/v2/write"]
  C["influx CLI / UI / client"] --> A["HTTP API :8086"]
  A --> W
  A --> Q["/api/v2/query (Flux)"]
  W --> B["Bucket in organization"]
  B --> Q
  Q --> V["Result table / dashboard / alert"]
  D["Docker named volumes"] -. "persistent data + config" .-> B
```

| Component | Responsibility | Do Not Confuse |
|---|---|---|
| **`influxd`** | InfluxDB OSS 2.x server process | Successfully installing the CLI **does not mean the server is running** |
| **`influx`** | 2.x CLI: manages buckets, tokens, queries, writes | `influx version` is the **client** version, not the server version |
| **Telegraf** | Collects, normalizes, and sends metrics to InfluxDB | `--test` prints data but **does not write to outputs** |
| **Flux** | Query/pipeline language of 2.x | Does not run directly in InfluxDB 3 Core |
| **Docker/Compose** | Containers, network ports, volumes, and lifecycle | Restarting does not replace backup/restore |
| **API token** | Authentication, resource-scoped authorization | A write-only token does not inherently grant query permission |

**Note:** **InfluxDB OSS 2.x server (`influxd`)** and **CLI `influx`** packages are packaged and versioned separately. With native installation, the CLI may need to be installed separately. When using the OSS 2.x Docker image, you can inspect commands inside the image, but always verify they actually exist in the selected tag.

## 4. Checking the Operating System, CPU, and Docker

### 4.1 OS and Architecture

Check the exact Linux distro/Windows/macOS along with **amd64/x86_64** or **arm64/aarch64**. Docker Desktop on Windows/macOS typically runs Linux images inside a VM or WSL2; it is not a native Windows/macOS binary. Cross-check the image platform, deployment permissions, filesystem, and edge cases such as 64-bit Raspberry Pi before deciding.

**Linux/macOS, on the host:**

```bash
uname -s
uname -m
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

**Additional checks on Linux:**

```bash
cat /etc/os-release
free -h
df -h .
df -i .
```

`free` is a Linux command; on macOS, check RAM using the corresponding system tool. `df -h` checks disk space, and `df -i` checks inodes if the filesystem supports it.

**PowerShell on Windows:**

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, OSArchitecture, FreePhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth
Get-PSDrive -PSProvider FileSystem
wsl --status
docker version
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

`wsl --status` is useful if using WSL2/Docker Desktop on Windows. `docker version` must show that the **Docker daemon/server is reachable**, not just that the client is installed. Verify Docker Desktop is in Linux container mode to run Linux images.

### 4.2 Dependency Checklist

| Item | How to Check | Pass Condition |
|---|---|---|
| OS and CPU | `uname -m`/OS info, Docker tags | Binary/image available for the architecture |
| Docker Engine | `docker version` and `docker info` | Client can connect to the daemon |
| Compose plugin | `docker compose version` | Compose v2 runs properly |
| RAM/CPU | OS tools and Docker VM limits | Sufficient resources for writes, queries, indexing, compaction |
| Disk | `df -h`/PowerShell, volume permissions | Enough space for raw data, WAL/index, compaction, and backups |
| Network | Ports 8086/8181, DNS, firewall, proxy | Ports unoccupied; endpoints correct |
| Clock | UTC/NTP sync and sensor timestamps | Mechanism to check drift exists |
| Secrets | Tokens stored in a secret manager/appropriate permissions | No tokens leaked into repos/logs |
| Data persistence | Bind mounts or named volumes | Data/config survive restarts |
| Querying | Version-appropriate Flux/SQL | Smoke test returns expected results |

**Do not self-declare a universal “minimum RAM/CPU/disk for all InfluxDB deployments.”** Adequate numbers depend on series count, write volume, retention, compression, concurrent queries, downsampling, and SLAs. The lab configuration is only a starting point; production must benchmark a representative workload.

## 5. Estimating Capacity Before Launch

Suppose a system has **120 sensors**, each writing **one point containing three fields every 10 seconds**:

\[
N_\mathrm{point/day}=120\times\frac{86400}{10}=1\,036\,800.
\]

With full sampling:

- **Approximately 1.04 million points/day**;
- **Approximately 3.11 million field values/day**;
- **Approximately 7.26 million points/7 days** before accounting for host/Telegraf data or other sources.

This is the **nominal point count**, not disk size. Actual storage also depends on tag/field key cardinality, compression, WAL, index, shards, duplicate data, compaction, and storage configuration. Increasing sampling from 10 seconds to 1 second increases nominal points **10x**, requiring re-evaluation of write load.

Before deploying to production, determine:

1. `point/s` and peak/burst `point/s` across all sources; avoid confusing point count with field value count.
2. Series cardinality by measurement/tag/field: do not put per-sample timestamps, request IDs, or unique UUIDs into tags unnecessarily.
3. Raw retention and rollup retention; account for aggregation tasks, late-arriving data, and backups.
4. CPU/RAM/disk/IO headroom for compaction and wide queries.
5. A representative trial ingest test measuring write/query latency and actual storage usage before finalizing sizing.

## 6. Checking Ports, DNS, and Time

| Item | InfluxDB OSS 2.x | InfluxDB 3 Core |
|---|---|---|
| Default HTTP port | **8086** | **8181** |
| Example local URL | `http://127.0.0.1:8086` | `http://127.0.0.1:8181` |
| Primary query language | Flux | SQL/InfluxQL |
| Example query endpoint | `/api/v2/query` | 3.x query API |
| Example write endpoint | `/api/v2/write` | 3.x or compatibility write API |
| CLI | `influx` | `influxdb3` |

**Check listeners on Linux:**

```bash
ss -ltn
```

**On PowerShell:**

```powershell
Get-NetTCPConnection -LocalPort 8086 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 8181 -ErrorAction SilentlyContinue
```

An open port does not prove it is InfluxDB. Check the image/container/process and API health. In the lab, publish host ports only to **`127.0.0.1`**; when remote access is needed, add a firewall and TLS/reverse proxy before widening the bind.

**Timestamps:** the time a sensor takes a measurement may differ from when Telegraf collects it and when the server writes it. Synchronize UTC/NTP across components. The 2.x API interprets numeric epoch timestamps as **nanoseconds** if precision is not specified; epoch seconds require `precision=s`. If no timestamp is sent, the 2.x server uses ingestion time and loses the original event time if the source measured earlier.

**Container hostnames:** from inside a Telegraf container, `localhost:8086` points to the Telegraf container itself. If both services share a Compose network, the InfluxDB URL is **`http://influxdb2:8086`**, whereas Telegraf running natively on the lab host uses **`http://127.0.0.1:8086`**.

## 7. Lab with Docker Compose: InfluxDB OSS 2.x

### 7.1 Creating Compose with a Pinned Version

Example **`compose.yaml`** on the learner's machine, using an OSS 2.x image with a specific tag (`2.10.1`):

```yaml
services:
  influxdb2:
    image: influxdb:2.10.1
    ports:
      - "127.0.0.1:8086:8086"
    volumes:
      - influxdb2-data:/var/lib/influxdb2
      - influxdb2-config:/etc/influxdb2
    restart: unless-stopped

volumes:
  influxdb2-data:
  influxdb2-config:
```

`influxdb:2.10.1` is a pinned example version to make the lab reproducible. Do not use `influxdb:latest` to ensure consistent behavior over time; verify supported tags and patches before real deployment.

`/var/lib/influxdb2` holds data and `/etc/influxdb2` holds configuration in the 2.x image; **named volumes** preserve them across container recreation. Host mapping `127.0.0.1:8086:8086` allows access only from the host loopback; external network access requires additional security design.

### 7.2 Validation and Startup

Run inside the learner's directory containing `compose.yaml` (Bash or a Docker-capable terminal):

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 80 influxdb2
```

Expected: Compose config is valid, the image pulls, the container is running, and logs contain no initialization errors. If it fails, stop here and diagnose the Docker daemon, architecture, volume permissions, or port conflicts.

**Verify server and CLI inside the container:**

```bash
docker compose images
docker compose exec influxdb2 influxd version
docker compose exec influxdb2 influx version
```

`influxd version` shows the **server**; `influx version` shows the **CLI client**. The two version numbers may differ because packages are versioned independently. If using a native installer, verify both independently following the same principle.

### 7.3 Initial Health Check

**Bash:**

```bash
curl -i http://127.0.0.1:8086/health
```

**PowerShell:**

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8086/health"
```

With OSS 2.x, `GET /health` returns **HTTP 200** when the instance is healthy. Hardened versions may hide parts of the response such as version/commit from unauthenticated callers; to check the server version, use `influxd version` or the actual image tag.

**HTTP 200 does not prove** tokens, buckets, write/query paths, or data persistence. Continue with the steps below.

### 7.4 Initial Setup via the 2.x UI

Open **`http://127.0.0.1:8086`** on the host and follow the initial setup steps of **InfluxDB OSS 2.x**:

1. Select **Get Started** and set the initial username and password.
2. Set the organization, e.g., **`lab-ops`**.
3. Create the first bucket **`lab_raw`**, with **7 days** retention for current test data.
4. Store the operator/admin token and credentials in a secret store; create least-privilege tokens for collection clients and dashboards.
5. Record the server address, org, bucket, retention, and token permissions for verification.

If using the Docker image with `DOCKER_INFLUXDB_INIT_*`, initial setup can be automated. **Do not hardcode real tokens in a committed Compose file**; refer to Compose secrets and the `DOCKER_INFLUXDB_INIT_*_FILE` variables of the OSS 2.x image. Once volumes are initialized, restarting the container **does not re-run setup**.

In InfluxDB OSS **2.9.0 and later**, token hashing is enabled by default: **do not expect to read back a lost token in plaintext**. When needed, issue a new token and rotate it with appropriate permissions.

## 8. Checking the CLI, API, and Authentication on OSS 2.x

### 8.1 CLI on the Host

The `influxd` server and `influx` CLI **are not the same binary**. If you want to run the CLI on the host, install `influx` 2.x from the official source for your chosen OS/CPU. Verify:

```bash
influx version
influx ping
```

`influx ping` only checks connectivity; it **does not** prove the token has read/write permissions.

**Bash** (using a token issued with proper permissions):

```bash
export INFLUX_HOST="http://127.0.0.1:8086"
export INFLUX_ORG="lab-ops"
export INFLUX_TOKEN="REPLACE_WITH_VALID_TOKEN"

influx bucket list --org "$INFLUX_ORG"
```

**PowerShell**:

```powershell
$env:INFLUX_HOST = "http://127.0.0.1:8086"
$env:INFLUX_ORG = "lab-ops"
$env:INFLUX_TOKEN = "REPLACE_WITH_VALID_TOKEN"

influx bucket list --org $env:INFLUX_ORG
```

In production systems, inject tokens via a secret store or secure mechanism to avoid exposing tokens in shell history, screenshots, logs, and source control. Telegraf's write-only token cannot be used to read buckets; queries must use a valid read token.

### 8.2 Smoke Test: Writing via Line Protocol

Using the **Bash CLI**, write a point *without a timestamp* so the server assigns the current time, avoiding old dates outside the 7-day retention:

```bash
influx write --org "$INFLUX_ORG" --bucket lab_raw \
  'lab_check,source=cli temperature_c=28.5,check_ok=1i'
```

**PowerShell** can use a single line:

```powershell
influx write --org $env:INFLUX_ORG --bucket lab_raw 'lab_check,source=cli temperature_c=28.5,check_ok=1i'
```

The line above contains measurement `lab_check`, tag `source=cli`, float field `temperature_c=28.5`, and integer field `check_ok=1i`. When omitting the timestamp, InfluxDB 2.x assigns the ingestion time; with real sensors, pass the **event timestamp** if measurement time must be preserved.

**Flux query via Bash CLI:**

```bash
influx query --org "$INFLUX_ORG" '
from(bucket: "lab_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "lab_check")
  |> filter(fn: (r) => r.source == "cli")
  |> filter(fn: (r) => r._field == "temperature_c")
'
```

Expected: one row with `_field=temperature_c`, `_value=28.5`, and `_time` near the write time. On PowerShell, you can paste the Flux query into the UI Data Explorer or pass the string using PowerShell quoting syntax.

### 8.3 Testing the 2.x HTTP API

**Bash**, write another point with tag `source=http`:

```bash
curl -i --request POST \
  "$INFLUX_HOST/api/v2/write?org=lab-ops&bucket=lab_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'lab_check,source=http temperature_c=29.1'
```

A successful write returns **HTTP 204 No Content**. In this example, the point has no timestamp, so `precision=s` does not alter the write time; it illustrates the rule when sending explicit epoch **seconds**. If you send `1704067200` in seconds without setting `precision=s`, the 2.x API defaults to **nanoseconds**, causing an incorrect timestamp or rejection.

**Bash**, query via API to verify without relying on the CLI:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/query?org=lab-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data-binary 'from(bucket: "lab_raw")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "lab_check")'
```

Flux results over the API default to **annotated CSV**, which may include `#datatype`, `#group`, and `#default` lines, **not** plain JSON.

### 8.4 Persistence Check

Run the restart commands:

```bash
docker compose restart influxdb2
docker compose ps
docker compose logs --tail 40 influxdb2
```

Once `/health` returns healthy again, re-run the Flux query from Section 8.2. Both `lab_check` points must still exist in the bucket (assuming they have not exceeded retention). Restarting verifies that **data survives a reboot**, which does not replace **backup and restore** testing. Do not run `docker compose down -v` when you want to keep data: the `-v` flag can remove Compose-managed volumes.

## 9. Preparing Telegraf and Testing Input/Output Separately

`Telegraf` is a data collection agent; `[[outputs.influxdb_v2]]` is the output plugin for InfluxDB OSS 2.x, distinct from legacy outputs or 3.x pipelines.

### 9.1 Checking Version and Configuration

```bash
telegraf version
```

Example **`telegraf.conf`** when Telegraf runs on the **host** and InfluxDB is at `127.0.0.1:8086`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "lab-ops"
  bucket = "lab_raw"
  token = "$INFLUX_TOKEN"
```

Telegraf reads `INFLUX_TOKEN` from the process environment variable. Issue a **write-only token** scoped to the target bucket once initial setup is complete. `inputs.cpu` collects CPU metrics; it **does not** generate temperature sensor data. Collecting sensor data requires an appropriate input (MQTT, HTTP, file, specialized plugin) along with verification of tags, fields, timestamps, and units.

### 9.2 Two Distinct Test Modes

```bash
# Test input/parser, print metrics to console; DOES NOT write to output.
telegraf --config telegraf.conf --test

# Execute one cycle including output; writes data if configured correctly.
telegraf --config telegraf.conf --once
```

In Telegraf, `--test` does not run output plugins and therefore **cannot be used to conclude that ingestion succeeded**. For some service inputs that wait for pushed data, try `--test-wait` or run an actual source rather than expecting points immediately.

### 9.3 Verification Query

In InfluxDB OSS 2.x, run Flux:

```flux
from(bucket: "lab_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_user")
```

Expect CPU points after `--once` sends successfully. If `--test` shows metrics but the bucket has no data, check the output URL/token/permissions and Telegraf logs.

If running **Telegraf in a container on the same Compose network**, change the URL:

```toml
urls = ["http://influxdb2:8086"]
```

`influxdb2` is the Compose **service name** from Section 7. From another container, `localhost` does not reach InfluxDB.

## 10. Separate Preparation Branch for InfluxDB 3 Core

Use this branch **instead of the OSS 2.x workflow** when the requirement is actually SQL/InfluxQL on the 3.x engine. Before deploying, check these points:

1. **Architecture:** match the OS and appropriate binary (Linux AMD64/ARM64, macOS Silicon, Windows AMD64, etc., per the release page). Do not assume every image/binary supports every architecture.
2. **CLI:** verify `influxdb3 --version`; `influx version` from 2.x does not verify 3.x components.
3. **Port:** defaults to **8181**, distinct from **8086** in OSS 2.x.
4. **Storage:** InfluxDB 3 uses object storage or the filesystem for object data; configure a **persistent** directory/object store, not memory-only when persistence is needed.
5. **Initial token:** before creating the first **admin token**, do not allow other hosts to reach the API; bind/publish on host loopback or protect with a firewall. 3 Core documentation warns that the initial token endpoint may accept unauthenticated requests during this window.
6. **Language:** 3 Core supports **SQL and InfluxQL**; **Flux is not supported**. 2.x Flux tasks do not run automatically after switching engines.
7. **Retention:** in 3 Core, retention is set per **database**; `none` denotes infinite retention. **`0d` does not mean infinite** like `--retention 0` in OSS 2.x. Core docs state retention must be chosen when creating a database according to edition/product limits.
8. **Core limits:** check database/table limits, the approximately **72-hour** query limit, historical/HA features, and version-specific compatibility; workloads exceeding these limits need 3 Enterprise or an alternative architecture.
9. **UI:** InfluxDB 3 Explorer is a separate component; it does not include the same built-in Data Explorer as OSS 2.x by default.

**Example checking the 3 Core image/CLI with Docker** (without creating a persistent data server yet):

```bash
docker pull influxdb:3-core
docker run --rm influxdb:3-core influxdb3 --version
```

`influxdb:3-core` is a floating tag; for reproducibility, pin the **patch tag** of a verified release. To run 3 Core with persistent data, follow dedicated instructions for `node-id`, `object-store`, `data-dir`, volumes, tokens, and server bind. Do not take a 2.x TSM data volume, swap the image directly to 3.x, and treat it as a migration.

### Quick Version Rule Comparison

| Aspect | OSS 2.x | InfluxDB 3 Core |
|---|---|---|
| CLI | `influx`, server `influxd` | `influxdb3` |
| Data model | Organization/bucket | Database/table |
| Query | Flux | SQL/InfluxQL |
| Port | 8086 | 8181 |
| Writing data | `/api/v2/write` | 3.x API or compatible API by capability |
| Infinite retention | Bucket `0` | Database `none` |
| Primary UI | Built into 2.x | Separate Explorer |
| Storage | TSM, WAL/index | Parquet/object-store architecture |

## 11. Operational Readiness: Persistence, Permissions, and Health

Include the following items in your production checklist:

- **Persistent storage and backup:** named volumes/bind mounts or object store, clear read/write permissions, backup schedule, and **restore drills**. A successful restart does not guarantee recovery after disk failure.
- **Data lifecycle:** raw and rollup buckets have appropriate retention; when backfilling, check whether timestamps fall outside retention. Retention is not backup.
- **Least-privilege tokens:** operator token for admin; bucket-scoped **write** token for Telegraf; **read** token for dashboards. Never commit real tokens to repositories.
- **Network:** open ports only to required peers; add TLS/reverse proxy/firewall before allowing external client access.
- **Clock:** monitor NTP/UTC and drift across sensors, gateways, and collectors; do not diagnose empty queries without checking timestamp precision first.
- **Monitoring:** health alongside write/query probes, disk, compaction, ingest rate, query latency, 401/403 errors, retries, buffer drops, and latest sample age.
- **Performance:** review tag cardinality, range filters, retention, and concurrent query count rather than blindly throwing RAM at the problem.
- **HA/RPO/RTO:** verify whether the product and architecture meet availability and recovery objectives; never assume a lab container meets production requirements.

## 12. Symptom-Based Troubleshooting

| Symptom | Likely Cause to Check | Action |
|---|---|---|
| `docker compose` not recognized | Compose plugin missing or Docker daemon stopped | Check `docker compose version` and `docker version` |
| Image error `no matching manifest` | Wrong OS/CPU architecture | Compare tag/platform against `uname -m` or Windows CPU info |
| Port 8086 already in use | Another process/container holds the listener | Check `ss -ltn` or `Get-NetTCPConnection` |
| Container Up but UI blank | Service error, wrong port mapping, firewall/WSL2 | Inspect `docker compose logs`, `/health`, and ports |
| `/health` 200 but writes fail | Setup incomplete, wrong bucket/org, token lacks write | Check UI, token permissions, HTTP status |
| HTTP `401/403` | Invalid/expired token or insufficient permissions | Use a properly scoped token rather than opening everything |
| Write 204 but query finds no points | Wrong `_time` precision, too narrow range, wrong filter, or no read permission | Check timestamp, bucket, tags, `_field`, `_measurement` |
| Flux returns error on 3 Core | Wrong engine/query language/API | Use SQL/InfluxQL for 3 Core or a 2.x server for Flux |
| Data missing after restart | Wrong/lost volume, replaced instance, wrong org/bucket | Inspect volumes, configuration, API, and backups |
| `telegraf --test` shows metrics but DB is empty | Test mode does not run outputs | Use `--once`, check output URL/token/logs |
| Telegraf container fails connecting to `localhost:8086` | `localhost` refers to the Telegraf container itself | Use service hostname `influxdb2` |
| Old backfill rejected | Retention or timestamp precision | Check UTC epoch, retention, HTTP error response |
| Slow queries or rapid disk growth | Unsuitable cardinality/retention/range | Measure workload, control tags, apply downsampling |

## 13. Verified Practice Exercises

**Exercise 1 — Choosing a Version.** One team needs to learn **Flux** with org/bucket/token and 2.x tasks; a second team needs modern SQL; a third team requires long-range historical queries with high SLA. **Suggested answer:** use **OSS 2.x** for the first team; evaluate **3 Core** for the second if its limits fit; the third team must evaluate **3 Enterprise** or an alternative architecture based on actual SLA requirements.

**Exercise 2 — Sizing.** 300 sensors, one point with 4 fields every 15 seconds. Compute points/day and over 14 days:

\[
300\times\frac{86400}{15}=1\,728\,000\ \text{points/day};
\quad 14\text{ days}=24\,192\,000\ \text{points}.
\]

There are approximately **6,912,000 field values/day** if every point includes all 4 fields. **Exact storage in GB cannot be inferred** from point count without benchmarking tags/cardinality/compression/engine.

**Exercise 3 — Verifying the 2.x Lab.** Complete and record outputs for: `influxd version`, `influx version`, `GET /health` 200, bucket `lab_raw`, write `lab_check`, query returning `28.5°C`, restart, and query still returning data. **Not passed** if you only have the line “container Up.”

**Exercise 4 — Telegraf Output.** `telegraf --test` prints CPU metrics, yet InfluxDB has no points. Why? **Answer:** test mode does not run outputs; use `--once` or the actual agent with valid token/bucket/URL.

**Exercise 5 — Ports and Docker.** Telegraf in another container on the same Compose network uses `http://localhost:8086`. Why is this wrong? **Answer:** `localhost` is the Telegraf container; it needs `http://influxdb2:8086`.

**Exercise 6 — Retention Differences.** In 2.x, retention `0` means infinite; in 3 Core, does creating a database with `0d` mean infinite? **No.** Per Core documentation, use `none` for infinite retention.

## 14. GO/NO-GO Decision Checklist

Check each item before moving to the next lab exercise:

- [ ] **Version/tag/OS/CPU arch** and query language chosen and recorded in the environment sheet.
- [ ] Docker/Compose or native binary **properly installed**, CLI/server report versions, and logs look normal.
- [ ] **CPU/RAM/disk** verified and sized for point/s, cardinality, and retention with headroom.
- [ ] Ports/endpoints appropriate, lab does not expose external ports unintentionally; clocks synchronized.
- [ ] **Data/config** reside on persistent volumes; backup/restore responsibilities understood.
- [ ] OSS 2.x has **org, bucket, and properly scoped tokens**; initial setup completed.
- [ ] **GET /health** responds and **write → Flux query** actually returns points.
- [ ] Data within retention remains queryable after server restart.
- [ ] Telegraf `--test` verifies inputs and `--once` verifies actual output.
- [ ] Measurement schema defines rules for tags/fields/units/timestamps and missing-data handling.

If any item fails, it is a **NO-GO for any lab step depending on that item**; resolve the root cause and re-verify instead of drawing conclusions from incomplete test data.

## 15. Conclusion

A reliable InfluxDB environment starts with selecting the right **generation and tools**, checking the **runtime platform**, and proving that the **data flow actually writes, queries, and survives restarts**. Within the scope of metrics, sensors, events, and Flux in this course, an **InfluxDB OSS 2.x** lab is the direct approach; remember that `influxd`, `influx`, Telegraf, and Flux serve distinct roles.

When choosing **InfluxDB 3 Core**, double-check **SQL/InfluxQL, object storage, CLI, query limits, retention, ports, and initial token setup**. Thorough preparation ensures subsequent lessons on tags/fields/timestamps, Telegraf, retention, alerting, and operational tuning build on **meaningful, version-accurate, and verifiable** data.

### Official Reference Documentation

- [InfluxDB OSS 2.x — Installation and separate CLI](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB OSS 2.x — Initial setup via UI/CLI/API](https://docs.influxdata.com/influxdb/v2/get-started/setup/).
- [InfluxDB OSS 2.x — Docker Compose and secrets](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
- [InfluxDB OSS 2.x — HTTP GET /health](https://docs.influxdata.com/influxdb/v2/api/health/).
- [InfluxDB OSS 2.x — Write API and line protocol](https://docs.influxdata.com/influxdb/v2/get-started/write/), [Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB 3 Core — Installation and OS/arch support](https://docs.influxdata.com/influxdb3/core/install/).
- [InfluxDB 3 Core — Setup, object store, and initial token warning](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
- [InfluxDB 3 Core — SQL/InfluxQL queries and limits](https://docs.influxdata.com/influxdb3/core/get-started/query/), [database retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [Telegraf — Installation/version](https://docs.influxdata.com/telegraf/v1/introduction/installation/), [test and once](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/), [outputs.influxdb_v2](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
