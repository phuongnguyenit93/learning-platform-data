# Initializing InfluxDB 1.x, InfluxDB 2.x, and InfluxDB 3 by Separate Branch

> **Chapter:** Installation and Tools  
> **Scope:** Hands-on installation, bootstrap, test write, and test query of InfluxDB for metrics, sensors, and events. Content separates InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core so you do not mix up commands, APIs, authentication configs, or query formats.  
> **Reference baseline:** December 2026. Commands are based on the corresponding official Docker images and documentation per line. Docker tags, CLI flags, quotas, and security mechanisms may change in later releases; check the documentation and `--help` of the **exact running version**.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Recognize the three **engine generations and initialization workflows**: v1 uses database/retention policy; v2 uses organization/bucket/token; v3 Core uses database, token, and SQL.
2. Start each branch using **Docker with persistent volumes** and non-conflicting host ports; verify running containers and distinguish host ports from container ports.
3. Practice creating storage targets, writing a **line protocol** point, and querying accurately with **InfluxQL (v1)**, **Flux (v2)**, and **SQL or InfluxQL (v3)**.
4. Connect Telegraf to the proper API/target, distinguishing `outputs.influxdb`, `outputs.influxdb_v2`, and `outputs.influxdb_v3`.
5. Avoid common errors when configuring tokens, bootstrapping over existing volumes, mismatching timestamp precision, lacking volume write permissions, confusing buckets with databases, or running Flux against v3.
6. Know what additional steps are needed before promoting a lab to production: TLS, least-privilege access, backup/restore, retention, ingest/query monitoring, and recovery readiness.

**Remember:** “InfluxDB” is not a single unified setup command. **Never initialize v1/v2 data with v3 mechanisms, and never share data directories across engines.**

## 2. Choosing the Right Branch Before Acting

| Aspect | **InfluxDB OSS 1.x** | **InfluxDB OSS 2.x** | **InfluxDB 3 Core** |
|---|---|---|---|
| Engine | TSM | TSM | Arrow/DataFusion/Parquet, object store |
| Example Docker image | `influxdb:1.13.2` | `influxdb:2` (major tag; pin verified release for deployment) | `influxdb:3-core` (Core line image) |
| Server process | `influxd` | `influxd` | `influxdb3 serve` |
| Matching CLI | `influx` v1 | `influx` v2 | `influxdb3` |
| Default HTTP inside container | `8086` | `8086` | `8181` |
| Initial objects created | `database` and `retention policy` | `organization`, `bucket`, `API token` | `admin token`, `database` |
| Practice querying | **InfluxQL** | **Flux**; InfluxQL via v1 compatibility + DBRP | **SQL** and InfluxQL; **Flux not supported** |
| Typical write API | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | `POST /api/v3/write_lp?db=...` on Core/Enterprise; v1/v2 compatible write APIs available |
| Authentication | v1 user/password, optional off in lab | API token; setup user/org/bucket | Token; Core has operator/admin tokens |
| Data hierarchy | database → retention policy → measurement | organization → bucket → measurement | database → table (line protocol measurement) |
| Retention admin CLI | `CREATE RETENTION POLICY` | bucket retention | `influxdb3 create database --retention-period ...` |

The examples below install only **OSS 1.x, OSS 2.x, and 3 Core** for learning. **InfluxDB 1 Enterprise, InfluxDB 3 Enterprise, Cloud Serverless, Cloud Dedicated, and InfluxDB 3 Cloud** have separate installation/auth/cluster/plan guides; do not label a Core container as Enterprise or Cloud merely because they share an engine.

### 2.1. Diagram of Three Independent Paths

~~~mermaid
flowchart TD
    A["Need to initialize InfluxDB to learn?"] --> V{"Identify engine/product"}
    V -->|InfluxDB 1.x OSS| B["Docker v1, port 18086<br/>database + retention policy"]
    V -->|InfluxDB 2.x OSS| C["Docker v2, port 28086<br/>initial user + org + bucket + token"]
    V -->|InfluxDB 3 Core| D["Docker v3, port 18181<br/>operator token + database"]
    B --> E["Write API v1 → Query InfluxQL"]
    C --> F["Write API v2 → Query Flux"]
    D --> G["Write API v3 → Query SQL/InfluxQL"]
    E --> H["Read point back, verify retention and Telegraf"]
    F --> H
    G --> H
~~~

## 3. Shared Lab Preparation

### 3.1. Prerequisites Before Running

- Running Docker Engine or Docker Desktop daemon; permissions to create containers, volumes, and publish ports.
- Disk space sufficient for **three separate Docker volumes** if running all three.
- Learner host with a **Bash** terminal (Linux, macOS, WSL2, or Git Bash). Multiline commands use Bash `\` continuation. On Windows PowerShell, convert each Docker command to a **single line** or replace line continuations with PowerShell backticks; do not copy `\` as a PowerShell continuation character.
- `curl` for API calls; on PowerShell use `curl.exe` since `curl` may be aliased to another cmdlet in legacy PowerShell.
- No conflicting containers named `influx1`, `influx2`, `influx3` already exist. Run `docker ps -a` before naming; do not delete old containers/volumes without knowing what data they hold.

Environment check commands (read-only, without modifying project data):

~~~bash
docker version
docker info
docker ps
~~~

**Lab port conventions**:

| Branch | Docker host URL for browser/curl | Address inside container |
|---|---|---|
| v1 | `http://127.0.0.1:18086` | `http://127.0.0.1:8086` |
| v2 | `http://127.0.0.1:28086` | `http://127.0.0.1:8086` |
| v3 Core | `http://127.0.0.1:18181` | `http://127.0.0.1:8181` |

`--publish 127.0.0.1:18086:8086` forwards **host port 18086** to **container port 8086**. Using `127.0.0.1` on the host keeps the lab accessible only locally. When running Telegraf in **another container**, `127.0.0.1` is localhost **of the Telegraf container**, so use the proper Docker network/service name.

### 3.2. Separate Data Directories and Avoid the `latest` Tag

- v1 stores data in `/var/lib/influxdb`, v2 in `/var/lib/influxdb2` with config typically in `/etc/influxdb2`, and the v3 Core example uses `/var/lib/influxdb3/data`.
- **Three distinct volumes** are mandatory in practice: never copy v1 data files into v3's storage directory as an “upgrade.”
- v1 illustrates explicit tag `1.13.2`, v2 illustrates major tag `2`, and v3 uses the `3-core` line. For production/staging reproducibility, pin a **verified release tag/digest** rather than relying on `latest` or assuming a major tag never changes content.
- Do not turn demo passwords/tokens into production secrets. `docker run -e ...` exposes environment variables in container metadata; production should use secret files/secret managers per official docs.

## 4. BRANCH 1 — Initializing InfluxDB OSS 1.x

> **Example version:** InfluxDB 1 OSS image `influxdb:1.13.2`. This section runs with **auth disabled and loopback port** to demonstrate the v1 protocol in a local lab. On real networks, enable authentication, restrict access, and encrypt traffic.

### 4.1. Starting a v1 Node with a Docker Volume

~~~bash
docker run --detach \
  --name influx1 \
  --publish 127.0.0.1:18086:8086 \
  --mount type=volume,source=influx1-data,target=/var/lib/influxdb \
  influxdb:1.13.2

docker logs influx1
docker exec influx1 influxd version
~~~

**Meaning:** The container runs `influxd`; data is preserved in the `influx1-data` volume even if the container is recreated via proper procedures. The HTTP port **inside the container** stays `8086`.

Test the API from the host:

~~~bash
curl --get 'http://127.0.0.1:18086/query' \
  --data-urlencode 'q=SHOW DATABASES'
~~~

Expected output is JSON listing databases, including at least the system database `_internal` if enabled in default config. Do not treat `_internal` alone as full proof: successful HTTP responses and clean `docker logs` confirm the service is operational.

### 4.2. Creating a Database and Retention Policy

~~~bash
docker exec influx1 influx -execute 'CREATE DATABASE lab_v1'

docker exec influx1 influx -execute \
  'CREATE RETENTION POLICY "lab_7d" ON "lab_v1" DURATION 7d REPLICATION 1 DEFAULT'

docker exec influx1 influx -execute \
  'SHOW RETENTION POLICIES ON "lab_v1"'
~~~

InfluxDB 1.x organizes data by **database + retention policy (RP)**. `lab_7d` is an RP retaining data for **7 days** (per server retention enforcement); `REPLICATION 1` fits a single lab node. In v1 queries, do not pass a v2 “bucket” since the models differ.

If the container reuses an old volume where the database/RP already exists, `CREATE` statements may warn of duplicates; inspect `SHOW DATABASES` and existing RPs first.

### 4.3. Writing a Point via the v1 API

~~~bash
curl --include --request POST \
  'http://127.0.0.1:18086/write?db=lab_v1&precision=ns' \
  --data-binary \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

The line protocol above has measurement `factory_sensor`, tags `site=hcm` and `device=s17`, and fields for temperature (float), humidity (float), and online status (boolean). **No timestamp appears at the end**, so the server assigns the current write time; this helps smoke testing, whereas delayed sensor readings must preserve the **actual event timestamp** with explicit precision.

**Expected result:** HTTP `204 No Content` on successful write. On `400`, verify line protocol syntax, field types, and precision; on `404`, check database name and port.

### 4.4. Reading Back with InfluxQL

~~~bash
curl --get 'http://127.0.0.1:18086/query' \
  --data-urlencode 'db=lab_v1' \
  --data-urlencode 'q=SELECT "temperature_c", "humidity_pct", "online" FROM "factory_sensor" WHERE time >= now() - 1h ORDER BY time DESC LIMIT 5'
~~~

~~~sql
-- InfluxQL v1 syntax, executed against database lab_v1
SELECT MEAN("temperature_c") AS "avg_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m);
~~~

**Verification:** the query returns the point with `temperature_c=28.6`, `humidity_pct=61.5`, and `online=true`. A single point suffices to verify the write/read path, not production ingestion throughput or retention behavior.

### 4.5. v1 Security Differences

InfluxDB 1.x supports **username/password** authentication; the v1 image provides initialization variables for an empty data directory such as:

~~~text
INFLUXDB_HTTP_AUTH_ENABLED=true
INFLUXDB_DB=lab_v1
INFLUXDB_ADMIN_USER=<ADMIN_USERNAME>
INFLUXDB_ADMIN_PASSWORD=<SECRET_PASSWORD>
~~~

These are **initialization environment variables**, not commands to inject into an already-running lab container. Configure them on **initial bootstrap of a fresh volume** and update clients/Telegraf with matching credentials. Never enable `auth-enabled` without verifying a valid admin account exists; test auth changes on an isolated environment first.

## 5. BRANCH 2 — Initializing InfluxDB OSS 2.x

> **Example version:** Docker image `influxdb:2` (pin exact version/digest in real deployments). v2 does not initialize with a simple “create database.” Setup creates an **admin user, organization, bucket, and API token**.

### 5.1. Preparing Password and Operator Token for the Lab

In a Bash terminal, enter two secrets complying with password/token rules. Examples use environment variables **for the lab session only**, without printing values to logs:

~~~bash
read -r -s -p 'v2 initial admin password: ' INFLUX2_PASSWORD
printf '\n'
read -r -s -p 'v2 initial operator token: ' INFLUX2_TOKEN
printf '\n'
export INFLUX2_PASSWORD INFLUX2_TOKEN
~~~

**Practical warning:** Docker stores initialization environment variables inside container metadata; `--env` is convenient for **labs**, not the most secure method for production. To use secret files instead, follow the [InfluxDB OSS v2 Docker Compose guide](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).

### 5.2. Creating the Container and Auto-Bootstrapping v2

~~~bash
docker run --detach \
  --name influx2 \
  --publish 127.0.0.1:28086:8086 \
  --mount type=volume,source=influx2-data,target=/var/lib/influxdb2 \
  --mount type=volume,source=influx2-config,target=/etc/influxdb2 \
  --env DOCKER_INFLUXDB_INIT_MODE=setup \
  --env DOCKER_INFLUXDB_INIT_USERNAME=admin_lab \
  --env "DOCKER_INFLUXDB_INIT_PASSWORD=$INFLUX2_PASSWORD" \
  --env DOCKER_INFLUXDB_INIT_ORG=plant_lab \
  --env DOCKER_INFLUXDB_INIT_BUCKET=sensor_lab \
  --env "DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=$INFLUX2_TOKEN" \
  influxdb:2

docker logs influx2
docker exec influx2 influxd version
curl 'http://127.0.0.1:28086/health'
~~~

Once setup completes, the v2 UI/API is at `http://127.0.0.1:28086`. Sign in to the UI using `admin_lab` and the entered password. Docker env initialization generally runs **only when the data volume has not yet been initialized**; do not expect changing `DOCKER_INFLUXDB_INIT_BUCKET` on subsequent runs to create a new bucket or alter an existing organization.

**Retention:** `sensor_lab` is only the bucket **name**, not an indication of 7-day or 30-day retention. Inspect and configure the retention policy in `Load Data → Buckets` or via the `influx bucket` API/CLI; never infer retention from a suffix like `_7d`.

### 5.3. Writing Data via API v2 and Token

~~~bash
curl --include --request POST \
  'http://127.0.0.1:28086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX2_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

**Result:** HTTP `204` on success. The token requires **write** permission on the bucket; learners should avoid using the operator token inside production apps. In production, issue least-privilege tokens for ingestion instead of putting operator tokens in Telegraf.

### 5.4. Querying with Flux, Not v3 SQL

~~~bash
curl --request POST \
  'http://127.0.0.1:28086/api/v2/query?org=plant_lab' \
  --header "Authorization: Token $INFLUX2_TOKEN" \
  --header 'Accept: application/csv' \
  --header 'Content-Type: application/vnd.flux' \
  --data-binary '
from(bucket: "sensor_lab")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )'
~~~

Results are typically **Flux annotated CSV**, with columns like `_time`, `_measurement`, `_field`, `_value`, and tags. `_field` is the field key name; `_value` is the field value. A point with multiple fields appears as multiple rows in Flux's long-format output.

The v2 CLI can also inspect inside the container:

~~~bash
docker exec influx2 influx version
docker exec influx2 influx config ls
~~~

If running `influx query` from the host, provide `http://127.0.0.1:28086`, organization, and v2 token; do not assume a v1 `influx` CLI is the v2 `influx` CLI just because the executable name matches.

### 5.5. v2-Specific Mental Model

- **Organization** scopes tenancy/permissions, **bucket** holds data with retention, and **API token** grants access.
- Container port `8086` matches v1, but the primary query endpoint is `/api/v2/query` using Flux; the v2 write API takes `org` and `bucket`.
- InfluxQL compatibility in v2 **does not come with automatic DBRP mappings**. If a v1 app wants `/query?db=...` on v2, configure database/retention-policy mappings to the target bucket, token, and query behavior.
- Review Flux tasks, checks, and alerting if operating on v2; these components do not migrate as-is to v3.

## 6. BRANCH 3 — Initializing InfluxDB 3 Core

> **Specific product:** Self-managed InfluxDB **3 Core**. This is a **different** engine and CLI from v1/v2. InfluxDB 3 Enterprise and Cloud plans have different capabilities and workflows; the examples below **do not apply verbatim** to them. Core uses SQL/InfluxQL and does not officially support Flux queries.

### 6.1. Preparing a Writable Docker Volume

Current InfluxDB 3 Core images run the server under a non-root account. On some Docker environments, a newly created volume may lack write permissions. The example below creates a dedicated volume and grants ownership to UID/GID `1500:1500` (per current image docs):

~~~bash
docker volume create influx3-data

# Prepare permissions only on the v3 lab volume; do not touch v1/v2 volumes.
docker run --rm --user root \
  --mount type=volume,source=influx3-data,target=/var/lib/influxdb3/data \
  --entrypoint chown \
  influxdb:3-core 1500:1500 /var/lib/influxdb3/data
~~~

If using a bind mount to a Linux host folder instead of a named volume, grant the host folder matching ownership. On Windows Docker Desktop, permissions behave differently; check `docker logs` for `Permission denied`.

### 6.2. Starting the InfluxDB 3 Core Server

~~~bash
docker run --detach \
  --name influx3 \
  --publish 127.0.0.1:18181:8181 \
  --mount type=volume,source=influx3-data,target=/var/lib/influxdb3/data \
  influxdb:3-core influxdb3 serve \
  --node-id lab-node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data

docker logs influx3
docker exec influx3 influxdb3 --version
~~~

Here:

- **Host port** `18181` is what you call from the Docker host; the API inside the container listens on `8181`.
- `--node-id lab-node0` identifies the node in the storage layout; **keep the node ID stable** when restarting with the same volume.
- `--object-store file --data-dir ...` uses the volume filesystem for the lab. Production may use object storage like S3/Azure/GCS with dedicated backup/HA designs.
- **Do not use the memory object store** if data must survive restarts.

### 6.3. Creating the Operator Token **Before Network Exposure**

InfluxDB 3 Core enables token authorization. Initially, the **operator token** creation endpoint can be invoked while no tokens exist; therefore the lab container must remain **published only on loopback** until completed. Call the CLI **inside the container**:

~~~bash
docker exec influx3 influxdb3 create token --admin
~~~

The command outputs **a token shown only at creation**. Save it to a secret manager and export it for the Bash lab session (read silently; never paste tokens into Markdown/Git):

~~~bash
read -r -s -p 'v3 operator token: ' INFLUX3_TOKEN
printf '\n'
export INFLUX3_TOKEN
~~~

To pass the token to the CLI inside `docker exec`, set the environment variable explicitly:

~~~bash
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 create database --retention-period 7d sensor_lab
~~~

**Privilege level:** the Core admin token has broad permissions. In corporate network deployments, never expose admin tokens in public dashboards; use HTTPS, secret managers, reverse proxies, and edition-appropriate access controls. V3 Enterprise adds specialized token types/roles; do not assume Core provides identical RBAC.

**Core retention:** `--retention-period 7d` sets retention **when creating the database**. In Core, database retention cannot be directly modified after creation; to change it, create a new database and migrate data. Omitting the flag leaves data without automatic retention expiration by default.

### 6.4. Writing a Point with the v3 CLI

~~~bash
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 write --database sensor_lab \
  'factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true'
~~~

`influxdb3 write` accepts line protocol; measurement `factory_sensor` becomes a **table** in database `sensor_lab`. Omitting the timestamp lets the server record the current time for smoke testing. For real sensors, send the **event time** timestamp with explicit units/precision; never replace original timestamps with server arrival time during offline data sync.

### 6.5. Querying with SQL (and Optional InfluxQL)

~~~bash
# SQL is the default language for influxdb3 query.
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 query --database sensor_lab \
  "SELECT time, site, device, temperature_c, humidity_pct, online
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"
~~~

~~~bash
# InfluxQL is also supported on InfluxDB 3.
docker exec \
  --env "INFLUXDB3_AUTH_TOKEN=$INFLUX3_TOKEN" \
  influx3 influxdb3 query --database sensor_lab \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "factory_sensor" WHERE time >= now() - 1h'
~~~

**Expected result:** SQL reads the point with `temperature_c=28.6`, `humidity_pct=61.5`, and `online=true`; InfluxQL returns mean `28.6` over the just-written window.

**Important Core limitation:** long retention **does not** mean querying the entire multi-month history in one query. Core docs note a query-range limit of **approximately 72 hours** under default file/query limits, even when querying an older historical slice. For multi-month reports, evaluate Enterprise or a rollup/architectural strategy; do not confuse this with “Core only stores 72 hours.”

### 6.6. Write API Compatibility Is Not Flux Query Support

Core provides **write compatibility endpoints** for v1/v2 clients, yet the primary model remains **databases and SQL/InfluxQL**. If v2 Telegraf uses `outputs.influxdb_v2` to write to Core:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:18181"]
  organization = ""
  bucket = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

In **Core v2 compatibility** above, `bucket` maps to the v3 database name and `organization` is left empty. This is **not** standard configuration for InfluxDB OSS 2.x or all Cloud products. Do not expect `/api/v2/query` with Flux to work on Core merely because `/api/v2/write` accepts points.

## 7. Comparing Post-Bootstrap Outcomes Across All Three Branches

| Task | **v1 OSS** | **v2 OSS** | **v3 Core** |
|---|---|---|---|
| Check version | `docker exec influx1 influxd version` | `docker exec influx2 influxd version` | `docker exec influx3 influxdb3 --version` |
| Created storage target | `lab_v1` + RP `lab_7d` | org `plant_lab` + bucket `sensor_lab` | database `sensor_lab` retention 7d |
| Write from host | `/write?db=lab_v1` port `18086` | `/api/v2/write` port `28086` | native `/api/v3/write_lp` port `18181` or CLI |
| Read back | InfluxQL | Flux | SQL/InfluxQL |
| Authentication | user/password if enabled | `Authorization: Token ...` | Core Bearer admin/operator token for HTTP API |
| Default UI | No built-in admin UI like v2 | Web UI on port 8086 | CLI/API; separate Explorer if installed |
| Docker storage | `influx1-data` volume | `influx2-data` + `influx2-config` | `influx3-data` |
| Primary Telegraf output | `outputs.influxdb` | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf native v3 support) |

**UI note:** InfluxDB 1 commonly pairs with Chronograf or Grafana; InfluxDB 2 includes a built-in UI for admin/buckets/tasks/checks; InfluxDB 3 Core must not be assumed to “have a v2 web UI on port 18181.” InfluxDB 3 Explorer is a separate tool.

### 7.1. Same Line Protocol, Different Context

A single record:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true 1735689600000000000
~~~

Across all three branches, **measurement, tags, fields, and timestamp** share the same concept. The number `1735689600000000000` represents **2025-01-01T00:00:00Z** when the API expects `ns` precision. However:

- v1 routes to **database + RP**;
- v2 routes to **organization + bucket**;
- v3 routes to **database/table**, using native `/api/v3/write_lp` or compatible APIs depending on product requirements.

Field `temperature_c=28.6` is a float; `online=true` is a boolean. Sending `online="true"` makes it a string and can trigger a schema conflict if the field is already boolean. Tags `site`/`device` suit filtering by plant/device; timestamps must reflect **measurement time** when ingesting historical data.

## 8. Connecting Telegraf Properly for Each Branch

Telegraf collects metrics/sensors via **input plugins** and sends them to InfluxDB via **output plugins**. The examples below are **three separate output options**; each lab agent can use **one** output matching its target server.

Shared input if Telegraf runs on the host measuring total CPU:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
~~~

### 8.1. Telegraf → InfluxDB v1 OSS

~~~toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:18086"]
  database = "lab_v1"
  skip_database_creation = true
~~~

The v1 lab example has **auth disabled**. Once v1 auth is enabled, provide write-capable `username`/`password` rather than substituting v2/v3 tokens. `skip_database_creation = true` makes sense since the database was already created during bootstrap.

### 8.2. Telegraf → InfluxDB v2 OSS

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:28086"]
  organization = "plant_lab"
  bucket = "sensor_lab"
  token = "${INFLUX2_TOKEN}"
~~~

V2 uses organization, bucket, and API token. Supply the token via the **Telegraf process** environment using `${INFLUX2_TOKEN}` interpolation instead of pasting raw tokens into TOML.

### 8.3. Telegraf → InfluxDB 3 Core Native API

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:18181"]
  database = "sensor_lab"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

`outputs.influxdb_v3` requires **Telegraf 1.38 or newer** per InfluxData docs; the plugin calls native `/api/v3/write_lp`. For older Telegraf releases, `outputs.influxdb_v2` can use the compatibility API as in Section 6.6. For Cloud Serverless, check Cloud Serverless API docs before choosing a plugin because **Cloud Serverless does not accept the same native v3 write API as Core**.

To run Telegraf:

~~~bash
telegraf --config ./telegraf.conf
~~~

`telegraf --test --config ./telegraf.conf` helps test inputs/processors, though **service inputs** may yield no samples in test mode. Query InfluxDB back and inspect `docker logs`/Telegraf logs to confirm output writes truly succeeded.

**Container networking:** if Telegraf runs inside another Docker container, change `urls` to the service/container name and **internal port** on the shared Docker network. Do not use `http://127.0.0.1:18086` inside the Telegraf container because that points to Telegraf itself.

## 9. Do Not Confuse Bootstrapping with Migration

**Fresh initialization** creates an empty environment and test points. **Migration** moves existing data and workloads dependent on the legacy engine. Three migration paths require special care:

| Migration | What Must Be Inventoried | Do Not Assume |
|---|---|---|
| InfluxDB 1 → 2 | Database/RP → bucket/DBRP mapping, InfluxQL, user credentials → tokens, dashboards/Kapacitor | Directly copying v1 TSM volumes to v2 without an upgrade workflow; v2 tokens behave like usernames/passwords |
| InfluxDB 2 → 3 | Flux queries/tasks, bucket → database, tokens, Telegraf outputs, dashboards, alerting, retention | Flux tasks will run unchanged on v3; `/api/v2/write` compatibility means `/api/v2/query` works too |
| InfluxDB 1 → 3 | InfluxQL differences, TSM data to Parquet engine, retention, writer clients, HA/backup | Swapping the image from v1 to v3 on the **same data volume** is a valid upgrade |

For backfill migrations, send **epoch timestamps with explicit precision**, reconcile via `count/min/max/avg` and timestamps, and check duplicate-point handling (TSM vs. v3). Test on sample data first; prepare a rollback path; keep backups of source metadata and tokens.

## 10. Sustainable Operations After Initial Setup

### 10.1. Persistence and Backups

- `docker stop` or `docker rm` **does not automatically delete named volumes**; however, removing volumes, renaming volumes, or using `docker run --rm` with **unmounted data** loses data.
- **Having a volume does not mean having a backup.** Establish version-appropriate backup procedures, drill restores in an isolated environment, and back up configurations, users/tokens, and policies/buckets/databases as needed.
- V1/v2 use TSM and metadata-specific backup/restore tools; v3 uses object storage/WAL/catalog with a different backup/restore workflow. Never restore a v1 backup into v3 by copying filesystem files.
- **Never share a single data directory** across multiple running containers/engines; this risks locking/concurrent-write corruption, catalog damage, and data loss.
- When recreating v3 with an existing data volume, preserve `--node-id`; when using remote object stores, clearly design access, credentials, and namespaces.

### 10.2. Default Security by Branch

| Risk | Mitigation |
|---|---|
| v1 lab has auth disabled | Bind strictly to loopback/isolated network; enable user/password, TLS, and least privilege on real networks |
| v2 operator token shared across all apps | Issue bucket-scoped tokens, rotate regularly, and store securely |
| v3 Core has no operator token yet while port is exposed | Create token **before publishing to the network**, use firewall/loopback bind or preconfigured admin token |
| Passwords/tokens committed to repos, public configs, or logs | Use secret managers/secret files, tighten permissions, never put real tokens in committed examples |
| Plaintext HTTP across untrusted networks | Use HTTPS/reverse proxy supported by the edition; verify server identity and TLS config |
| Broad InfluxDB accounts operating on production data | Separate credentials/roles for ingest, read-only dashboards, and admin where supported |

### 10.3. System Monitoring

- **Ingest:** accepted/rejected points, HTTP `400/401/403/429/5xx`, write latency, backpressure, Telegraf buffers.
- **Storage:** disk/volume saturation, WAL/object-store errors, retention and compaction, backup/restore status.
- **Query:** p95 latency, timeouts, query ranges, rows/bytes returned; watch Core query range limits.
- **Time:** timestamp precision `s/ms/us/ns`, UTC, NTP, late/future data, timezone display conventions.
- **Schema:** correct tag/field types, stable table/measurement names, avoid dynamic field keys; v3 forbids changing a field column's type across points.

## 11. Post-Installation Troubleshooting Matrix

| Symptom | Branch and Common Cause | How to Check / Fix |
|---|---|---|
| `bind: address already in use` | Host port already occupied | Check `docker ps`; change the branch's **host port**, keep container port matching engine |
| `Cannot connect to Docker daemon` | Docker Desktop/daemon not running | Check `docker version`/`docker info` and Docker Desktop |
| v1 `database not found` on write | `lab_v1` not created, wrong `db`/port | Run `SHOW DATABASES` on v1; verify host `18086` |
| v2 `401 unauthorized` | Invalid/expired token or hitting wrong host | Check `Authorization: Token`, org/bucket, bucket permissions |
| v2 re-init lacks new user/bucket | Reusing an already initialized data volume | Inspect UI/CLI; create resources via UI/API instead of editing bootstrap env vars |
| v3 `401 unauthorized` | Missing or wrong operator/admin token | Check `INFLUXDB3_AUTH_TOKEN`, attach token to CLI/HTTP |
| v3 `Permission denied` on `data-dir` | Volume/mount disallows writes by container user | Check UID/GID permissions for the image, fix on the lab volume |
| Query returns no data | Timestamp differs from now, wrong precision, wrong filter | Write a test point without timestamp, query `now()-1h`, check timezone |
| `field type conflict` | Wrote float then sent int/string to same field | Standardize line protocol and schema; inspect raw payload |
| Telegraf fails writing from another container | Using localhost in wrong scope or wrong host port | Use Docker network, service name, and container port |
| Flux fails on v3 | Using v2 query language against engine 3 | Rewrite in SQL or InfluxQL; do not treat write API compatibility as Flux support |
| `404 Not Found` on v3 UI | Calling v2 UI routes on Core `8181` | Use v3 CLI/API and separate Explorer if installed |

### 11.1. 5-Step Diagnostic Workflow

1. **Identify the branch:** `docker ps`, image tag, `docker exec ... version`; never rely on port alone.
2. **Check the server:** `docker logs` and the appropriate health/status endpoint; verify container stability vs. restart loop.
3. **Verify credentials and target:** database/RP (v1), org/bucket/token (v2), database/token (v3).
4. **Write a minimal point:** a single line protocol point without timestamp for testing; verify HTTP 204 or CLI success.
5. **Query with the right version:** InfluxQL v1, Flux v2, SQL v3; verify raw data before blaming Grafana or Telegraf.

## 12. Branch-Specific Practice Exercises

### Exercise A — Picking the Right Command

The system runs container `influxdb:2`, with org `plant_lab` and bucket `sensor_lab`. You attempt to run:

~~~bash
influxdb3 create database sensor_lab
~~~

**Answer:** Wrong branch. `influxdb3` is the v3 CLI, whereas v2 manages buckets via UI/`influx bucket ...` and v2 tokens. Use the v2 `influx` CLI / HTTP API v2 with proper org/bucket authentication.

### Exercise B — Remapping Ports When Running All Three Servers Together

You need host port `8086` free for another application while still running all three InfluxDB instances. Show valid mappings.

**Answer:**

~~~text
v1: 127.0.0.1:18086:8086
v2: 127.0.0.1:28086:8086
v3: 127.0.0.1:18181:8181
~~~

This is **Docker host port : container port**, not three servers internally listening on different ports inside their containers.

### Exercise C — Query Versions

Match each query snippet to the product:

~~~sql
-- (1)
SELECT MEAN("temperature_c") FROM "factory_sensor" WHERE time >= now() - 1h;

-- (2)
SELECT AVG(temperature_c)
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

~~~flux
// (3)
from(bucket: "sensor_lab")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> mean()
~~~

**Answer:** (1) is v1 InfluxQL, which also runs on v3 via **InfluxQL mode**; (2) is v3 SQL; (3) is v2 Flux. V2 also supports InfluxQL through its compatibility API when DBRP is mapped; do not assume SQL (2) works on OSS v2.

### Exercise D — Tokens and Retention

A factory wants to keep sensor data for only 7 days on v3 Core. Someone created `sensor_lab` without retention and later tried changing it to 7 days with an SQL query. What is wrong?

**Answer:** Core sets retention **at database creation** via `influxdb3 create database --retention-period 7d`; this property cannot be updated in place in Core. Create a new database with the intended retention and migrate data if initialized incorrectly.

### Exercise E — Telegraf Running in Another Container

Telegraf runs in container `collector` on the same Docker network as `influx3`. In the v3 output, `urls = ["http://127.0.0.1:18181"]` fails. Why?

**Answer:** `127.0.0.1` inside `collector` is not the Docker host. Place both containers on the **same network**, configure `urls = ["http://influx3:8181"]`, and verify token and database. Connect to `127.0.0.1:18181` only from the host.

## 13. Lab Completion Checklist

| Check | v1 | v2 | v3 Core |
|---|---|---|---|
| Image/server version confirmed | ☐ | ☐ | ☐ |
| Dedicated volume and host port used | ☐ | ☐ | ☐ |
| Storage target created successfully | database/RP | org/bucket | database |
| Lab-appropriate authentication verified | local only | v2 token | v3 operator/admin token |
| One line protocol point written | ☐ | ☐ | ☐ |
| Query returns the written point | InfluxQL | Flux | SQL |
| Retention **verified**, not guessed from name | ☐ | ☐ | ☐ |
| Telegraf output targets right destination and credentials | ☐ | ☐ | ☐ |
| Backup/restore plan ready if keeping data | ☐ | ☐ | ☐ |

Upon completion, learners should be able to explain **why** each command belongs to its branch rather than copy-pasting blindly. For example, “Bucket” is a v2 admin concept, “InfluxQL query” applies to v1 and v3 (when selecting the language), whereas the “native v3 write API” is the primary target for Core/Enterprise while some Cloud products have distinct APIs.

## 14. Official Reference Documentation

Links organized by product line for reference when images/CLIs evolve:

1. [InfluxDB 1 OSS — Installing and running Docker, v1 images, volumes, bootstrap](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/).
2. [InfluxDB 1 OSS — Getting started with databases and InfluxQL](https://docs.influxdata.com/influxdb/v1/introduction/getting-started/).
3. [InfluxDB OSS v2 — Docker and DOCKER_INFLUXDB_INIT_*](https://docs.influxdata.com/influxdb/v2/install/).
4. [InfluxDB OSS v2 — Docker Compose and secret files](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
5. [InfluxDB OSS v2 — Write data](https://docs.influxdata.com/influxdb/v2/write-data/).
6. [InfluxDB OSS v2 — Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/).
7. [InfluxDB 3 Core — Binary/image installation](https://docs.influxdata.com/influxdb3/core/install/).
8. [InfluxDB 3 Core — Server setup, Docker mounts, securing operator tokens](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
9. [InfluxDB 3 Core — Creating admin/operator tokens](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/token/admin/).
10. [InfluxDB 3 Core — Creating databases, retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
11. [InfluxDB 3 Core — Writing data](https://docs.influxdata.com/influxdb3/core/get-started/write/).
12. [InfluxDB 3 Core — SQL and InfluxQL queries, Core limits](https://docs.influxdata.com/influxdb3/core/get-started/query/).
13. [InfluxDB 3 Core — Configuring Telegraf v3/v2/v1 outputs](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
14. [Telegraf — Plugin/reference](https://docs.influxdata.com/telegraf/v1/).

**Key takeaway:** Initializing by the right branch means using the **right image, volumes, authentication model, storage objects, and query language**. Once you can write a point, query it back with the version-matched query language, and understand backup/retention/Telegraf for that branch, you have a trustworthy foundation for real metrics, sensor, and event pipelines.
