# Distinguishing `influx`, `influxd`, `influxdb3` CLIs and Cloud Management Tools

> **Chapter:** Installation and Tools  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — learn how to organize and query time series in InfluxDB for metrics, sensors, and events; distinguish tags, fields, timestamps, product generations/query languages; practice ingestion via Telegraf, retention, alerting, and operations.

## 1. Why Is Just Remembering “InfluxDB CLI” Not Enough?

An engineer installs InfluxDB on a test machine, types `influx query` from a 2.x guide, yet the terminal opens a 1.x interactive shell. Another engineer runs `influxdb3 serve` against a Cloud URL expecting to launch a Cloud server on a laptop. A Cloud Dedicated administrator tries `influx bucket list` and receives an unsupported API error. All three confused the **tool** with the **target product/version**.

**Four names to distinguish:**

- **`influxd`**: the **server** daemon/program for InfluxDB OSS 1.x and 2.x. Handles HTTP APIs, storage, and query execution on the running host or container.
- **`influx`**: a **client** program spanning **two different CLI lineages**. InfluxDB 1.x ships an interactive InfluxQL shell; the 2.x `influx` CLI provides subcommands like `config`, `bucket`, `auth`, `query`, `write` for 2.x and certain compatible Cloud offerings.
- **`influxdb3`**: the CLI for the **InfluxDB 3 Core/Enterprise** generation, capable of running the server via `serve` and interacting with it via `create`, `show`, `write`, `query`. The newer **InfluxDB 3 Cloud** service also uses `influxdb3` remotely, though **customers cannot run `serve`**.
- **Cloud management tools**: includes the **Admin UI**, `influxctl`, Management HTTP API, and service-specific interfaces/CLIs. `influxctl` specifically serves **Cloud Dedicated and Clustered**; do not substitute 2.x `influx`.

By the end of this lesson, you will be able to select the right binary, know **which command starts a server**, which **creates databases/buckets**, which **writes and queries**, understand the matching **authentication mechanism**, and know which tool applies when InfluxData operates the infrastructure.

```mermaid
flowchart TD
    S["App / Telegraf / CLI / UI"] -->|HTTP / Flight / RPC| E{"Which product are you connecting to?"}
    E -->|OSS 1.x, OSS 2.x| D["influxd: server daemon"]
    E -->|Self-hosted 3 Core / Enterprise| C["influxdb3 serve: server"]
    E -->|InfluxData-managed Cloud| H["Hosted endpoint: server already running"]
    A["influx 1.x shell / influx 2.x CLI"] -->|Version-specific API| D
    B["influxdb3 query/write/admin"] -->|v3 API| C
    B -->|Supported Cloud 3 API| H
    M["Admin UI / influxctl / Cloud API"] -->|Cloud management| H
```

Having the same program name does not guarantee the **same interface**, **same REST API**, **same query language**, or **same permissions**.

## 2. Quick Decision Table: Which Version Are You Operating?

| Target Product | Who Runs the Server? | Typical Terminal Tool | Storage Unit | Appropriate Query Language |
| --- | --- | --- | --- | --- |
| InfluxDB **1.x OSS** | You run `influxd` | `influx` 1.x shell | Database + retention policy | **InfluxQL** |
| InfluxDB **2.x OSS** | You run `influxd` | `influx` 2.x CLI | Organization + bucket | **Flux** natively; InfluxQL via compatibility when configured |
| InfluxDB **3 Core** | You run `influxdb3 serve` | `influxdb3` | Database + table | **SQL** / **InfluxQL**, Flux unsupported |
| Self-hosted InfluxDB **3 Enterprise** | You operate nodes per Enterprise docs | `influxdb3` and cluster architecture tools | Database + table | **SQL** / **InfluxQL** |
| InfluxDB **Cloud (TSM)** | InfluxData | Cloud UI + `influx` 2.x CLI | Organization + bucket | Primarily **Flux** |
| InfluxDB **Cloud Serverless** (engine 3) | InfluxData | Cloud UI + `influx` CLI for admin/writes; SQL/Flight clients, community `influx3` for queries | Organization + bucket | **SQL** / **InfluxQL**; `influx query` **unsupported** |
| InfluxDB **Cloud Dedicated** / **Clustered** | Dedicated by InfluxData; Clustered self/vendor-managed | **`influxctl`** + Admin UI/Management API | Database + table | **SQL** / **InfluxQL** |
| **InfluxDB 3 Cloud** (newer Enterprise-engine service) | InfluxData | Remote **`influxdb3`** + **Admin UI** | Database + table | **SQL** / **InfluxQL** |

**The word “Cloud” does not uniquely identify an API.** Cloud (TSM), Cloud Serverless, Cloud Dedicated, and InfluxDB 3 Cloud have distinct docs and CLI scopes. Even within InfluxDB 3, a CLI feature present in Core/Enterprise is not necessarily exposed in Cloud because the provider retains server operations.

**Before running administrative commands**, confirm the **product name, version, endpoint, token capabilities/user permissions, and query language**. If you only have a Cloud URL, check your account's version details and product-specific docs; never guess the generation from a port number or the word “InfluxDB” in a logo.

## 3. `influxd`: The Server Process for InfluxDB OSS 1.x and 2.x

### 3.1. Role of the Daemon

In InfluxDB OSS 1.x and 2.x, `influxd` is the **server process** receiving writes, managing storage, and serving queries and the HTTP API (typically on `localhost:8086`). It is a **long-running** process, usually managed as an OS service or Docker container process.

```text
Client / Telegraf  --->  http://127.0.0.1:8086
                               |
                               v
                        influxd (server)
                               |
                     storage + query engine
```

Test directly on a host **with the matching InfluxDB OSS installed**:

```bash
# Display server flags; does not start a new instance
influxd --help

# Start the server if no service/container already holds port 8086
influxd
```

The process holds the terminal and emits logs. When managed by a system service/container, inspect logs of **that service/container**; do not start another `influxd` pointing to the same data dir and port in another terminal. In InfluxDB 2.x, `influxd` also provides subcommands for inspection/backup/recovery depending on the release, yet everyday operations like listing buckets, creating tokens, and querying use the `influx` CLI or HTTP API.

### 3.2. Same Server Name Does Not Mean the Same Data Model

| Property | `influxd` 1.x OSS | `influxd` 2.x OSS |
| --- | --- | --- |
| Storage model | Database + retention policy; measurement, tags, fields | Organization + bucket; measurement, tags, fields |
| Familiar CLI query tool | `influx` 1.x shell (InfluxQL) | `influx` 2.x CLI (Flux) |
| Common authentication | v1 user accounts when auth is enabled | Tokens and organization/bucket |
| Typical HTTP listener | 8086 | 8086 |
| Data management | `SHOW DATABASES`, `CREATE DATABASE` in InfluxQL (with privileges) | `influx bucket`, `influx auth` CLI, UI, and API |

For a 2.x server, quick connectivity check from a **2.x client**:

```bash
influx ping --host http://127.0.0.1:8086
```

`influx ping` checks the health endpoint; it **does not verify** token permissions on a particular bucket. If health succeeds while queries fail, inspect the token/organization/bucket next.

**Never run `influxdb3 serve` to start InfluxDB 1.x/2.x**, and never use `influxd` as the server for 3.x Core/Enterprise. Both families may share InfluxQL or compatibility endpoints, yet they are **different engines**.

## 4. `influx` in 1.x: Interactive InfluxQL Shell

In InfluxDB 1.x OSS, running `influx` typically opens a **REPL (interactive shell)** connected to the `influxd` daemon. Commands inside the shell are **InfluxQL**, such as `SHOW DATABASES`, `USE`, `SELECT`, and `GROUP BY time()`.

```text
$ influx
> SHOW DATABASES
> USE building
> SHOW MEASUREMENTS
> SELECT "temperature_c" FROM "environment" WHERE time > now() - 15m LIMIT 5
> exit
```

This is an **interactive shell session**; `>` is the prompt, not part of the query. Without database `building` or measurement `environment`, queries return no data. `USE` only selects the database within the shell context; it does not create a database.

To execute a single statement non-interactively:

```bash
influx -execute 'SHOW DATABASES'
```

How to recognize the 1.x CLI: if running `influx` gives an interactive prompt accepting `SHOW DATABASES` directly, you are in the **1.x generation shell**. It does not imply `influx bucket list` or `influx query` from the 2.x CLI exist.

**Security note:** the examples assume default localhost config for demonstration. When authentication is enabled on the server, pass v1-compatible credentials; avoid putting real usernames/passwords in documentation or shell history. InfluxQL is not the language of the 2.x CLI `influx query`, nor does 1.x have 2.x bucket admin commands.

## 5. `influx` in 2.x: Client for Organizations, Buckets, Tokens, and Flux

In InfluxDB 2.x OSS, `influx` is a **multi-subcommand CLI**. It can be installed **separately from the `influxd` server**, even on a remote machine with HTTP access only. This tool relies on **host URL, organization, and API token**; tokens can come from flags, environment variables, or CLI config profiles.

### 5.1. Identifying the CLI Version via Help

```bash
influx --help
influx version
influx config list
```

If you see `config`, `bucket`, `auth`, `query`, `write`, `org`, and `task`, this is the **2.x** CLI; do not type InfluxQL directly after running `influx` as in the 1.x shell. On Windows, where multiple binaries with the same name may exist in `PATH`, inspect the resolved executable via `Get-Command influx` (PowerShell); on Linux/macOS use `command -v influx`. Pick the right CLI package if a legacy 1.x binary remains on the system.

### 5.2. Connecting to a 2.x Instance

Bash/Linux/macOS example targeting a 2.x server at `http://127.0.0.1:8086`, assuming organization `ops`, a valid token, and bucket `metrics` already exist:

```bash
# Token provided in INFLUX_TOKEN environment variable
influx config create \
  --config-name local-v2 \
  --host-url http://127.0.0.1:8086 \
  --org ops \
  --token "$INFLUX_TOKEN" \
  --active

# Verify profile and read access to list buckets
influx config list
influx bucket list
```

`influx config create` typically writes URL/organization and token into a local CLI config file; this is **sensitive data** requiring strict filesystem permissions. If you prefer not to persist tokens on disk, supply `INFLUX_HOST`, `INFLUX_ORG`, and `INFLUX_TOKEN` env vars or per-command flags. Never hardcode real tokens in committed scripts.

Querying **Flux** on bucket `metrics`:

```bash
influx query \
  'from(bucket: "metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_idle")
    |> last()'
```

`range(start: -15m)` selects the last 15 minutes; `_measurement` and `_field` are standard Flux columns. If `cpu`/`usage_idle` does not exist in the bucket, the query returns empty even though the CLI and auth are valid.

### 5.3. Distinguishing Client and Server on the Same Host

```text
Terminal 1: influxd               # OSS 2.x server
Terminal 2: influx bucket list     # 2.x client calling HTTP API
Terminal 2: influx query '...'     # Client sends Flux, server executes
```

In specific Docker/server deployments, the `influx` client is not necessarily installed inside the same container as `influxd`. A “command not found” error may simply mean a **missing client binary** or misconfigured `PATH`, not a broken server.

## 6. `influxdb3`: One Binary Serving Both Server and Client Roles for InfluxDB 3

InfluxDB 3 Core and Enterprise use the `influxdb3` CLI family. That single name covers **commands with distinct roles**:

| `influxdb3` Command Group | Function | Replaces `influxd`? |
| --- | --- | --- |
| `serve` | Runs the InfluxDB 3 Core/Enterprise server per config | **Yes**, for self-hosted 3.x |
| `create` / `show` / `update` / `delete` | Administers databases, tables, tokens, supported resources | Acts as a **client** talking to the server |
| `write` | Writes line protocol to a database | Acts as a **client** |
| `query` | Reads via SQL or InfluxQL | Acts as a **client** |
| `debug` / `test` and other subcommands | Diagnostics and release-specific feature checks | Depends on server/CLI capabilities |

Crucial distinction: **`influxdb3 query` calls a running server's API, whereas `influxdb3 serve` starts the server itself**. When targeting a managed Cloud product, you may use a **subset** of client commands, while server-hosting commands remain unavailable.

### 6.1. Running InfluxDB 3 Core Locally

Assuming the **InfluxDB 3 Core** binary is installed and you have a writable data directory. In Bash on Linux/macOS:

```bash
# Inspect help without modifying data
influxdb3 --help

# Run development server, binding loopback only on the local machine
influxdb3 serve \
  --node-id lab-node-01 \
  --object-store file \
  --data-dir ./influxdb3-data \
  --http-bind 127.0.0.1:8181
```

`--node-id` identifies the node; `--object-store file` and `--data-dir` specify storage. The default HTTP port is typically **8181**. Bind loopback during single-host experiments; many examples default to `0.0.0.0`, exposing access to external hosts if firewall rules permit.

Current Core versions offer a **quick-start** mode by running `influxdb3` without `serve`, filling in defaults for learning. However, for reproducible operations, pass explicit `serve` parameters. Never reuse 2.x `influxd` configs with `influxdb3 serve` because flags, data directories, and storage architectures differ.

### 6.2. Creating Tokens and Databases on Core

In **another terminal** once the server is running:

```bash
# First time: create an operator token; output contains a secret, store securely
influxdb3 create token --admin

# After loading the generated secret into an environment variable:
# INFLUXDB3_AUTH_TOKEN = real token managed by a secret manager
influxdb3 create database lab_metrics
influxdb3 show databases
```

Running `influxdb3 create token --admin` initially creates a full-privilege **operator token**. This token differs from 2.x OAuth/organization tokens; avoid using operator tokens in everyday collection apps. Once created, the CLI accepts `--token` or `INFLUXDB3_AUTH_TOKEN`. On Core, generate the initial token **before exposing the service to external networks** so unauthorized users cannot claim operator access while the initialization endpoint is unprotected.

### 6.3. Writing a Point and Querying with SQL

Assuming `lab_metrics` exists, a valid token is exported, and the server runs on localhost:

```bash
# No timestamp supplied: server assigns ingestion time
influxdb3 write \
  --database lab_metrics \
  'room_temp,site=lab,room=A temperature_c=24.5'

# SQL is the default query language of the v3 CLI
influxdb3 query \
  --database lab_metrics \
  "SELECT time, site, room, temperature_c
   FROM room_temp
   WHERE time >= NOW() - INTERVAL '15 minutes'
   ORDER BY time DESC"
```

The line protocol point contains **measurement `room_temp`** (table), tags `site,room`, and field `temperature_c`. Letting the server assign ingestion time suits short experiments; real sensors must send **event timestamps** with accurate precision so network delays do not skew the time series.

To use **InfluxQL** on InfluxDB 3 Core:

```bash
influxdb3 query \
  --database lab_metrics \
  --language influxql \
  'SELECT temperature_c FROM room_temp WHERE time >= now() - 15m'
```

The v3 CLI defaults to **SQL** and switches to **InfluxQL** with `--language influxql`. **Flux is not supported in InfluxDB 3 Core.** Do not copy 2.x `influx query 'from(bucket: ...)'` into `influxdb3 query`; nor does `--bucket` work in place of `--database` with the v3 CLI.

## 7. Cloud Administration: Right UI, Right API, Right CLI

**Cloud is not a single uniform product.** InfluxData operates multiple service lines with different APIs and management workflows. A Cloud account or admin link might back onto TSM or InfluxDB 3; merely being able to sign in does not tell you whether to use `influx`, `influxctl`, or `influxdb3`.

### 7.1. InfluxDB Cloud (TSM): `influx` 2.x CLI and Cloud UI

On **InfluxDB Cloud (TSM)**, resources include **organizations**, **buckets**, **API tokens**, tasks, and dashboards. The Cloud UI, InfluxDB HTTP API, and 2.x `influx` CLI manage buckets/tokens per assigned permissions. The signature query language is **Flux**.

Recommended workflow:

1. Identify your **Cloud host URL** and organization in the account.
2. Create a token scoped to the target resources; avoid using all-access tokens in Telegraf by default.
3. Configure a connection profile via `influx config create --host-url ... --org ...` or use environment variables.
4. Run `influx bucket list` to verify permissions and `influx query` for Flux.

A read-only command once the Cloud profile is configured:

```bash
influx bucket list
```

Do not run `influxd` on a laptop to “start Cloud”: Cloud (TSM) servers are operated by InfluxData. The `influx` CLI only talks over the API; the Cloud UI is likewise a **management client**, not a local daemon.

### 7.2. InfluxDB Cloud Serverless: Engine 3, Yet 2.x `influx query` Does Not Work

**Cloud Serverless** runs the InfluxDB 3 engine with an **organization/bucket** resource layout and provides several v1/v2 compatibility APIs for writing/management. Per official docs:

- The 2.x `influx` CLI still handles **bucket/token management and writes** within supported API scope.
- **`influx query` is unsupported** because it targets **`/api/v2/query` using Flux**, whereas Cloud Serverless does not support that endpoint for SQL/InfluxQL queries.
- For **querying**, use **SQL/InfluxQL over Flight/Flight SQL** and InfluxDB 3 client libraries; you may also use the **community-maintained `influx3` data CLI** or compatible Flight tools.
- Cloud Serverless also supports InfluxQL via certain v1 compatibility endpoints; do not extrapolate that to full v1 or v2 API compatibility.

```text
Cloud Serverless:
  influx bucket list                  -> supported management
  influx write ...                    -> supported via compatibility API
  influx query 'from(bucket: ...)'    -> NOT supported
  InfluxDB 3 client/Flight SQL        -> SQL or InfluxQL queries
  influx3 data CLI (community)        -> queries / writes per tool capabilities
```

**`influx3` and `influxdb3` are two different names.** `influx3` is the community data CLI referenced in Cloud Serverless docs; `influxdb3` is the official CLI for InfluxDB 3 Core/Enterprise and is used with the newer **InfluxDB 3 Cloud** service. Do not assume installing `influxdb3` replaces every Cloud Serverless API.

To check whether your account is Cloud (TSM) or Cloud Serverless, inspect version/storage engine details in your organization UI. Login domain or pricing plan name alone does not uniquely identify the backend.

### 7.3. InfluxDB Cloud Dedicated and InfluxDB Clustered: `influxctl`

**Cloud Dedicated** provides a dedicated InfluxDB 3 cluster for customer workloads. The documented CLI tool is **`influxctl`**, featuring command groups:

| `influxctl` Group | Purpose |
| --- | --- |
| `auth` | Sign in/out using profile/provider authentication |
| `cluster` | View cluster information |
| `database` | Manage databases, retention, and allowed properties |
| `token` | Manage database tokens for reading/writing data |
| `management` | Manage management tokens |
| `user` | Manage users and permissions on the cluster |
| `write` / `query` | Write line protocol and execute SQL/InfluxQL queries |

Verify the exact CLI version and profiles:

```bash
influxctl version
influxctl --help
influxctl database --help
influxctl query --help
```

Example query in **Cloud Dedicated** with a configured connection profile and database token:

```bash
influxctl query \
  --database building \
  --token "$INFLUX_TOKEN" \
  "SELECT room, AVG(temperature_c) AS avg_temp
   FROM sensor_env
   WHERE time >= NOW() - INTERVAL '15 minutes'
   GROUP BY room"
```

`influxctl query` is primarily meant for inspection, debugging, and data exploration; long-lived applications should use appropriate clients/drivers. **Management** permissions for creating clusters/databases/tokens differ from **database tokens** that only read/write data. Never place full-privilege management tokens into Telegraf or Grafana.

**Do not use the 2.x `influx` CLI with Cloud Dedicated** just because a few commands seem to respond: InfluxData docs state this connection path is **unsupported**. **InfluxDB Clustered** also uses `influxctl`, though connection profiles and cluster deployment differ from Cloud Dedicated; follow the Clustered documentation for your operating release.

**Cloud Dedicated Admin UI:** visit **https://console.influxdata.com** and use the **Admin UI** to manage clusters, databases, tables, database/management tokens, users, and inspect activity. Official documentation emphasizes **not using InfluxDB 3 Explorer** (the standalone Core/Enterprise UI) to administer Cloud Dedicated. For automation, use `influxctl` or the service's **Management HTTP API**.

### 7.4. Newer InfluxDB 3 Cloud: `influxdb3` in Remote Instance Mode

**InfluxDB 3 Cloud** is the newer Cloud offering built on the Enterprise engine; it is **distinct** from `Cloud Serverless` and `Cloud Dedicated` above. The provider operates the server, while users manage an **instance** via the **InfluxDB 3 Cloud Admin UI** or a subset of the **`influxdb3`** CLI.

Connecting from a terminal (Linux/macOS; PowerShell shown below):

```bash
# Use the INSTANCE URL from Admin UI, not the login portal URL
export INFLUXDB3_HOST_URL="https://instance-id.enterprise.influxdb.io"

# During interactive login, do not set INFLUXDB3_AUTH_TOKEN
influxdb3 auth login --oauth

# Verify accessible instance details
influxdb3 show databases
```

`influxdb3 auth login --oauth` initiates a **device code** login flow, storing interactive session credentials via the CLI mechanism. For non-interactive workloads, applications use scoped database/resource tokens passed via `INFLUXDB3_AUTH_TOKEN` or `--token`. During interactive OAuth login, **leave `INFLUXDB3_AUTH_TOKEN` unset** because the CLI prioritizes an existing token and may bypass the interactive login session.

On **Windows PowerShell**, configure the host as follows:

```powershell
$env:INFLUXDB3_HOST_URL = "https://instance-id.enterprise.influxdb.io"
influxdb3 auth login --oauth
influxdb3 show databases
```

`https://instance-id.enterprise.influxdb.io` is strictly an **example**; copy your real *Instance URL* from the Admin UI Overview page. **`https://console.influxdata.com` is the account management portal**, not the instance's SQL/write endpoint; setting it as `INFLUXDB3_HOST_URL` leads to auth/connection failures.

**CLI scope note in Cloud 3:** `influxdb3 serve`, stopping/removing nodes, and internal server management commands are **not available** to Cloud users; some other Enterprise commands may also be unavailable. The Cloud CLI lists supported subcommands in its product reference page. Manage users/roles through the **Admin UI**. Never run self-hosted Enterprise node commands against a Cloud instance.

### 7.5. Control Plane vs. Data Plane Separation Diagram

```mermaid
flowchart LR
    A["Admin UI: console.influxdata.com"] --> M["Control plane: users, tokens, databases"]
    B["influxctl (Dedicated) / supported admin CLI"] --> M
    C["Telegraf / SDK / influxdb3 query/write"] --> D["Data plane: instance or cluster endpoint"]
    M -->|"Manages permissions & resources"| D
    D --> E["Metrics, sensor, and event data"]
```

The **control plane** handles account administration, access permissions, databases, and clusters. The **data plane** ingests line protocol, executes queries/Flight requests, and stores points. Both endpoints sometimes share a hostname in certain product tiers, yet in Cloud Dedicated / InfluxDB 3 Cloud they may be separated. When receiving HTTP 401/403, verify **correct host, correct token type, and correct permission scope**, not merely whether “the token strings look similar.”

## 8. One Task, Different Commands per CLI Generation

Suppose the requirement is: “Create storage for server-room metrics, send a `temperature_c` point from Telegraf, and read the last 15 minutes.” This table compares **approaches**, not commands to execute sequentially on a single backend.

| Task | 1.x OSS | 2.x OSS | 3 Core | Cloud Dedicated | InfluxDB 3 Cloud |
| --- | --- | --- | --- | --- | --- |
| Start local server | `influxd` | `influxd` | `influxdb3 serve` | Managed by Cloud | Managed by Cloud |
| Create storage target | InfluxQL `CREATE DATABASE` | `influx bucket create` | `influxdb3 create database` | `influxctl database create` or Admin UI | `influxdb3 create database` or Admin UI (with permissions) |
| Create/manage auth | v1 users/auth | `influx auth`, UI | `influxdb3 create token` | `influxctl token`, Management API, UI | Supported `influxdb3 create token`, UI |
| Inspect schema/resources | `SHOW MEASUREMENTS` | `influx bucket list` + Flux metadata | `influxdb3 show databases` + SQL | `influxctl database` and Admin UI | `influxdb3 show databases`, Admin UI |
| Write points | `influx` shell/HTTP/Telegraf | `influx write`/HTTP/Telegraf | `influxdb3 write`/HTTP/Telegraf | `influxctl write`/SDK/Telegraf | `influxdb3 write`/SDK |
| Query | InfluxQL shell | `influx query` (Flux) | `influxdb3 query` (SQL/InfluxQL) | `influxctl query` (SQL/InfluxQL) | `influxdb3 query` (SQL/InfluxQL) |

Specifically for **Cloud Serverless**, use `influx` for compatible administration/writes, **never `influx query`**. To query, use SQL/InfluxQL via Flight / InfluxDB 3 clients or the community `influx3` data CLI. This is an important exception showing why tools must be chosen by **product** rather than storage engine major number.

## 9. Admin CLIs and Telegraf Serve Two Different Purposes

**CLIs** are typically used by operators to provision databases/buckets/tokens, run verification queries, troubleshoot incidents, and update resources. **Telegraf** is a **continuous metrics collection agent**; Telegraf does not replace the server, nor can it create databases/tokens in all versions merely by “pointing an output at a URL.”

### Shared CPU Source Configuration

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
```

When Telegraf runs, this input produces measurement `cpu` and fields like `usage_idle`. To push data, add **exactly one output block matching your target product** below.

**InfluxDB 1.x OSS:**

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "lab_metrics"
```

Requires the database and, if auth is enabled, matching environment-configured username/password. This is a local test example; unauthenticated 1.x servers are not recommended on public networks.

**InfluxDB 2.x OSS:**

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "ops"
  bucket = "lab_metrics"
  token = "${INFLUX_TOKEN}"
```

This output block requires **bucket**, **organization**, and a write-capable token. `lab_metrics` is a **bucket** in 2.x.

**InfluxDB 3 Core/Enterprise (Telegraf >= 1.38):**

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  database = "lab_metrics"
  token = "${INFLUX_TOKEN}"
```

`outputs.influxdb_v3` uses InfluxDB 3's **native HTTP write API** and requires **Telegraf 1.38 or newer**. For older Telegraf versions, InfluxDB 3 Core also provides a **v2-compatible write API**: `outputs.influxdb_v2` can be used with `organization=""` and `bucket` set to the InfluxDB 3 **database name**, subject to server capabilities and permissions. API compatibility does not make InfluxDB 3 process overwrites or queries identically to 2.x.

Test collection on a host where Telegraf is installed:

```bash
# Tests inputs only, primarily printing metrics; does not prove database writes
telegraf --config telegraf.conf --test

# Runs the actual collector; monitor output logs
telegraf --config telegraf.conf
```

If `--test` prints CPU metrics yet `influxdb3 query` finds no data, trace **input → output → HTTP API/token → database → time range → field**. Typical faults include a token lacking write permissions, wrong Cloud/localhost address, confusing `bucket` with `database`, or samples not yet flushed. Never alter queries before data has actually reached the server.

## 10. How to Diagnose When “the CLI Doesn’t Work”

When troubleshooting, first gather **four facts**: which binary is executing, which URL it actually targets, which API/query language is in use, and the token type/permissions. Do not jump straight to dropping databases or reinstalling servers.

### 10.1. Step A: Verify Binaries on the Host

On Linux/macOS:

```bash
command -v influx
command -v influxd
command -v influxdb3
command -v influxctl

influx --help
influxdb3 --help
```

On Windows PowerShell:

```powershell
Get-Command influx, influxd, influxdb3, influxctl -ErrorAction SilentlyContinue |
  Select-Object Name, Source

# Run help on the exact executable selected by PATH
influx --help
influxdb3 --help
```

If `Get-Command influx` or `command -v influx` resolves to a 1.x binary, you will not have 2.x subcommands. Multiple binaries can coexist on one machine, provided you know the **exact path** of each version; avoid editing `PATH` recklessly and breaking existing scripts.

### 10.2. Step B: Check Server Address and Port

| Case | Common Misconfiguration Sign | What to Check |
| --- | --- | --- |
| OSS 1.x/2.x | Connection refused `127.0.0.1:8086` | Is `influxd` or the 2.x container/service running with right port mapping? |
| InfluxDB 3 Core | CLI defaults to `127.0.0.1:8181` while server sits on another host | Set `--host` or `INFLUXDB3_HOST_URL` to the actual endpoint |
| InfluxDB 3 Cloud | `INFLUXDB3_HOST_URL=https://console.influxdata.com` | Wrong **Admin UI URL**; use the **Instance URL** |
| Cloud Dedicated | `influxctl` missing profile/host/cluster | Configure cluster connection and authenticate via `influxctl` workflow |
| Telegraf in Docker | `localhost` inside container does not reach host | Use Docker service name/network or reachable hostname |

On a 2.x server, `influx ping --host ...` tests health. On a 3.x server, `influxdb3 show databases --host ...` verifies **connectivity and metadata read permissions** with a token, though missing permissions can cause it to fail even while the server is healthy. Read error messages rather than looking solely at pass/fail.

### 10.3. Step C: Cross-Check API and Query Language

| Need | Typical API / Language | Mismatch Error |
| --- | --- | --- |
| Query InfluxDB 1.x | InfluxQL via `/query`, 1.x `influx` shell | Sending Flux `from(bucket:...)` to the InfluxQL parser |
| Query InfluxDB 2.x | Flux via `/api/v2/query`, `influx query` | Sending SQL `SELECT ...` into `influx query` expecting SQL |
| Query InfluxDB 3 Core | SQL via `/api/v3/query_sql` or `influxdb3 query`; InfluxQL supported separately | Running `influx query` expecting 2.x Flux on engine 3 |
| Query Cloud Serverless | SQL/InfluxQL via Flight/Flight SQL, v1-compatible InfluxQL when applicable | Calling `/api/v2/query`: unsupported |
| Query Cloud Dedicated | `influxctl query`, InfluxDB 3 client/Flight SQL | Using 2.x `influx` outside supported scope |
| Query InfluxDB 3 Cloud | `influxdb3 query` against Instance URL | Invoking self-hosted `serve` or pointing at the Admin UI |

Key point: **v1/v2 write API compatibility does not mean Flux query APIs are supported**. For instance, InfluxDB 3 Core provides write endpoints compatible with older Telegraf releases, without turning into a full InfluxDB 2.x server for all `influx` commands.

### 10.4. Step D: Check Tokens and Data

**401** typically indicates missing/invalid credentials; **403** typically indicates insufficient authorization; **404** may indicate wrong endpoint, path, or nonexistent resource. Some services customize responses, so always read the **HTTP body**, CLI logs, and product-specific docs. Never assume every error code has a single universal cause.

When investigating missing metrics, check in order:

1. **Is it the right server?** Confirm product/version, process, and endpoint.
2. **Does the CLI support that command?** Check `--help` on the running binary.
3. **Are credentials properly scoped?** 2.x `influx` uses org/bucket-bound tokens; `influxdb3` uses product-3 tokens/OAuth; `influxctl` has its own profiles and token types.
4. **Does the storage target exist?** Database/retention policy (1.x), bucket (2.x/Cloud Serverless), database (3 Core/Dedicated/3 Cloud).
5. **Do the point's measurement/table, tags, fields, and timestamp match?** E.g., Telegraf's `cpu` and `usage_idle`.
6. **Is the query filter too narrow?** Samples older than retention or skewed by timezone will not show in `last 15m`.
7. **Were there unread write errors?** Check partial batch writes, data type conflicts, queues/retries, and write permissions.

### 10.5. Managing Secrets and Least Privilege

Query tokens should only hold **read** permission, Telegraf tokens normally need only **write** permission to the target store, while admin tokens remain reserved for administration. This brings two benefits: reducing accidental data corruption risk and making permission denials easy to diagnose.

Never place real tokens into URLs, terminal screenshots, example files, or repositories. The v2 CLI may store tokens in local profiles; InfluxDB 3 Cloud may cache OAuth credentials; `influxctl` uses connection profiles. Scrub tokens and sensitive details before sharing logs with support.

Operations such as **deleting databases**, **revoking tokens**, **changing retention**, or **upgrading/enabling extensions** carry operational impact unlike read-only queries. Never use full-admin credentials for routine write/test experiments on production; practice in an isolated lab and verify backup/recovery readiness before irreversible actions.

## 11. Self-Check Practice Scenarios

### Scenario A: Both `influxd` and `influx` Binaries on Host

You inherit a VM listening on port `8086`, and `influx --help` lists `bucket`, `auth`, and `query`. A teammate suggests typing `SELECT * FROM cpu` directly into the interactive shell.

**Analysis:** the installed `influx` is the 2.x CLI. It does not open a 1.x `SELECT` shell; use `influx query` with Flux, or a configured compatibility API/language. `influxd` is the server binary, not an alternative interactive query command.

### Scenario B: Cloud Serverless Rejects Flux Queries

`influx bucket list` succeeds, yet `influx query 'from(bucket:"metrics") |> range(start:-1h)'` reports an unsupported endpoint.

**Analysis:** Cloud Serverless supports `influx` for certain admin/write operations but **does not support Flux's `/api/v2/query`**. Use SQL/InfluxQL via InfluxDB 3 tools/SDKs and Flight/compatible endpoints instead of assuming the token is broken simply because Flux fails.

### Scenario C: Cloud Dedicated Cluster Provided, Yet No `influxd` Running Locally

You receive a Cloud Dedicated cluster and Admin UI URL, but your terminal lacks `influxd`. Someone suggests installing `influxdb3 serve` to “launch the cluster.”

**Analysis:** Cloud Dedicated clusters are already operated by InfluxData. Use the **Admin UI** at `console.influxdata.com` and **`influxctl`** with valid profiles/credentials to administer or query. Do not run a local server to bring up a Cloud cluster.

### Scenario D: InfluxDB 3 Cloud CLI Fails After `auth login`

`influxdb3 auth login --oauth` fails when `INFLUXDB3_HOST_URL` is set to `https://console.influxdata.com`.

**Analysis:** that is the **Admin UI** URL, not the Instance URL. Copy the instance endpoint from the Admin UI Overview page, set the host variable properly, authenticate OAuth against that endpoint, and verify with `influxdb3 show databases`.

### Scenario E: Telegraf Writes Cleanly, Yet SQL Query Returns Empty

Telegraf 1.38 uses `outputs.influxdb_v3`, Core runs on port 8181, and output shows no errors. You query `SELECT * FROM cpu WHERE time > NOW() - INTERVAL '1 minute'` and get zero rows.

**Analysis:** CPU collection may occur every 60 seconds, flush may not have fired yet, host clocks may be skewed, the query might target the wrong database, or retention may have dropped points. Widen the window, verify `database`/`cpu`/`_measurement` per the active query engine, and inspect input/output logs. `influxdb3` queries table `cpu` with SQL and has no `_measurement` column like Flux; avoid blindly copying 2.x queries.

### Quick Review Table

| Question | Answer |
| --- | --- |
| What command starts the InfluxDB OSS 2.x server? | `influxd` (or a service/container running this binary). |
| Command to list buckets with the InfluxDB 2.x CLI? | `influx bucket list`. |
| Command to start self-hosted InfluxDB 3 Core? | `influxdb3 serve` with proper flags; quick-start exists for labs. |
| Which CLI runs SQL queries on InfluxDB 3 Core? | `influxdb3 query --database ... "SELECT ..."`. |
| CLI for administering Cloud Dedicated clusters? | `influxctl` and Admin UI/Management API. |
| Can you run `influx query` with Flux on Cloud Serverless? | No, `/api/v2/query` is unsupported. |
| Is `influx3` a shorthand alias for `influxdb3`? | No; `influx3` is a community data CLI noted in Cloud Serverless documentation. |
| Should `console.influxdata.com` be passed as `--host` for InfluxDB 3 Cloud queries? | No; use the Instance URL, as Admin UI serves management. |
| Which native InfluxDB 3 output plugin does Telegraf 1.38 offer? | `[[outputs.influxdb_v3]]`. |

## 12. Operational Principles to Remember

1. **Select CLIs by product, not command name.** The 1.x `influx` shell, 2.x multi-command `influx`, 1.x/2.x `influxd` server, and 3.x `influxdb3` serve distinct roles.
2. **Distinguish local from Cloud.** Run `influxd` or `influxdb3 serve` only when you actually operate the server; for Cloud, tools connect to an already-hosted instance/cluster.
3. **Distinguish query generations.** InfluxQL is common in 1.x; Flux in 2.x; SQL/InfluxQL in 3.x. InfluxDB 3 does not support Flux merely because it exposes 2.x-compatible write APIs.
4. **Read Cloud docs per service.** Cloud TSM and Serverless share `influx` for certain actions, Dedicated uses `influxctl`, and the newer InfluxDB 3 Cloud uses `influxdb3` for supported remote commands.
5. **CLIs, Telegraf, and UI complement one another.** CLIs/Cloud UIs handle admin/diagnostics; Telegraf collects metrics continuously; the server/hosted engine stores and queries.
6. **Scope tokens and hosts carefully.** Do not confuse Instance URLs with the Admin UI, choose appropriate read/write/admin tokens, and keep secrets out of code files.

### Official Reference Documentation by Product Line

1. [InfluxDB 1 OSS — `influx` interactive shell](https://docs.influxdata.com/influxdb/v1/tools/shell/): launching the shell and running InfluxQL queries.
2. [InfluxDB 2 OSS — `influxd` server](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/): daemon and server-side subcommands.
3. [InfluxDB 2 OSS — Installing and using the `influx` CLI](https://docs.influxdata.com/influxdb/v2/tools/influx-cli/): configuring host, org, and token.
4. [InfluxDB 2 OSS — `influx` CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/): `bucket`, `auth`, `query`, `write`, `config`.
5. [InfluxDB 3 Core — `influxdb3` CLI reference](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/): `serve`, `create`, `query`, `write`, `show`.
6. [InfluxDB 3 Core — `influxdb3 serve`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/serve/): node, object store, data dir, and quick-start options.
7. [InfluxDB 3 Core — `influxdb3 query`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/query/): SQL/InfluxQL, database, token, and host.
8. [InfluxDB 3 Core — Setup and securing the operator token](https://docs.influxdata.com/influxdb3/core/get-started/setup/): startup tokens, bind configs, and pre-network protection advice.
9. [InfluxDB Cloud (TSM) — Admin](https://docs.influxdata.com/influxdb/cloud/admin/): organizations, buckets, tokens, and admin UI.
10. [InfluxDB Cloud Serverless — Get started](https://docs.influxdata.com/influxdb3/cloud-serverless/get-started/) and [unsupported `influx query`](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/cli/influx/query/): CLI scope, SQL/Flight, and API compatibility.
11. [InfluxDB Cloud Dedicated — `influxctl`](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/cli/influxctl/) and [Admin UI](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/): managing databases, tokens, users, and queries.
12. [InfluxDB Clustered — `influxctl`](https://docs.influxdata.com/influxdb3/clustered/reference/cli/influxctl/): managing clusters via corresponding profiles.
13. [InfluxDB 3 Cloud — Configuring CLI OAuth/Instance URL](https://docs.influxdata.com/influxdb3/cloud/get-started/setup/) and [Supported `influxdb3` commands](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/): differences between self-hosted and Cloud CLIs.
14. [InfluxDB 3 Core — Configuring Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) and [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/): `influxdb`, `influxdb_v2`, and `influxdb_v3` by version.
