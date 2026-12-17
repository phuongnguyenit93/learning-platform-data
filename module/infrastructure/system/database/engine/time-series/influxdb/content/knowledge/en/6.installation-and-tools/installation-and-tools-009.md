# Managing Configuration with Files, Environment Variables, and Startup Flags

> **Chapter:** Installation and Tools. **Scope:** Managing InfluxDB configuration for metrics, sensor, and event systems alongside the Telegraf agent. The main hands-on lab uses **InfluxDB OSS 1.8.x** on a Linux test host. Sections covering InfluxDB OSS 2.x, InfluxDB 3 Core, and Telegraf present **the exact mechanism of each product**, as filenames, environment variables, flags, and precedence differ. Examples using loopback addresses and disabled auth are strictly for local labs.

## 1. Problem Statement and Learning Objectives

Imagine a monitoring platform comprising InfluxDB, Telegraf across servers, sensor gateways, and alerting dashboards. On a development workstation, the HTTP API listens on `127.0.0.1:18086`; in production, the service needs an internal address and TLS; Telegraf must target the proper database/retention policy or bucket; and operators must raise query limits in a controlled manner. If you merely “edit the config file” while the running service pulls values from environment variables or startup flags, nothing changes.

**Configuration** consists of parameters governing how a program starts and operates: listeners, data paths, logging, resource limits, connectivity, authentication, and endpoint selection. At any point in time, the **effective** configuration depends on **value**, **source**, **version**, **the actual running process**, and **startup timing**.

After this lesson, you will be able to:

1. Distinguish **configuration files**, **environment variables**, **CLI flags**, **default values**, and how InfluxDB 1.x/2.x/3 Core load them.
2. Apply **precedence rules** accurately and spot when a setting is overridden by another configuration source.
3. Build an InfluxDB 1.x lab using `influxdb.conf`, verify `INFLUXDB_HTTP_BIND_ADDRESS` overriding the file, and understand `-config` file selection.
4. Configure Telegraf using TOML and `${...}` variable interpolation; validate data before and after enabling outputs.
5. Manage changes safely under systemd, Docker/Kubernetes: protect secrets, record versions, verify connectivity, monitor ingestion, and keep a rollback plan.

## 2. Identify Which Component You Are Configuring

A frequent mistake is confusing the **database server** with the **query CLI** or the **collection agent**:

| Component | Role | Typical Config Sources | Common Pitfall |
|---|---|---|---|
| `influxd` **1.x** | TSM server, listens on HTTP v1 API, stores database/RP | `influxdb.conf`, `INFLUXDB_*`, `influxd -config` | Passing 2.x `INFLUXD_*` variables to a 1.x server |
| `influx` **1.x** | CLI sending InfluxQL to server | Connection flags `-host`, `-port`, credentials | Changing CLI flags thinking it changes the server listener |
| `influxd` **2.x** | Server using buckets, organizations, tokens | `config.toml`/`config.yml`/`config.json`, `INFLUXD_*`, `influxd` flags | Assuming 1.x `influxdb.conf` is parsed as a 2.x file |
| `influxdb3 serve` **3 Core** | 3rd-generation engine server | `influxdb3` flags, `INFLUXDB3_*`, TOML file processed by systemd launcher on Linux packages | Assuming `serve` loads TOML files directly like 1.x `influxd` |
| `telegraf` | Agent collecting metrics/events, processing, and sending outputs | `telegraf.conf`, `--config`, `--config-directory`, TOML variable substitution | Confusing Telegraf's `outputs.influxdb` config with InfluxDB's `[http]` section |
| Docker/systemd/Kubernetes | Startup, environment injection, volumes/secrets, restarts | Environment, unit/service, Compose, ConfigMap, Secret, command flags | Editing host files while running process/container keeps old state |

### 2.1. Server, Data, and Queries Are Three Distinct Layers

Server settings like `bind-address`, WAL paths, or connection limits **are not** business data. In InfluxDB 1.x, InfluxQL statements like `CREATE DATABASE` or `CREATE RETENTION POLICY` manage **databases/RPs** and storage metadata; they do not modify `[http] bind-address` of the process. Conversely, changing the listener from `:8086` to `127.0.0.1:18086` does not alter databases, timestamps, measurements, tags, fields, or point retention.

A production system follows this flow:

```mermaid
flowchart LR
    A["Apps / devices / sensors"] --> B["Telegraf or gateway"]
    B -->|"Line protocol, auth, URL"| C["InfluxDB server"]
    C --> D["1.x Database/RP<br/>2.x Bucket<br/>3.x Database/table"]
    E["File + environment + startup flags"] --> C
    F["Telegraf TOML + environment + flags"] --> B
    G["Dashboards and alerts"] -->|"Query API"| C
```

When troubleshooting, map out **which configuration governs which arrow**. For example, fixing the URL in `outputs.influxdb` helps Telegraf locate the server, yet if the server binds the wrong port or a firewall blocks the listener, writes still fail.

## 3. Files, Environment Variables, and Startup Flags: Roles and Precedence

### 3.1. Three Ways to Supply the Same Setting

Suppose you want to change the server's HTTP port:

- **File** records values that can be version-controlled, diffed, and applied consistently per environment.
- **Environment** supplies values at process launch; often used to vary dev/prod without rebuilding binaries/containers.
- **CLI flag** specifies a choice for a single invocation, handy in labs or testing overrides; in several versions, flags hold highest precedence.

There is no single **“CLI > env > file” rule applying uniformly across the entire ecosystem**. Check per product:

| Software | How Files Are Read | Precedence When Same Setting Appears in Multiple Sources |
|---|---|---|
| **InfluxDB OSS 1.x** | `influxdb.conf` per package default; `influxd -config /path/to/file` or `INFLUXDB_CONFIG_PATH` selects the file | **`INFLUXDB_*` variables override matching settings in the file**; `-config` overrides `INFLUXDB_CONFIG_PATH` for **file selection**, not all server flags share the same override mechanism |
| **InfluxDB OSS 2.x** | Looks for `config.*` in working directory or `INFLUXD_CONFIG_PATH` directory; YAML/TOML/JSON | **`influxd` flag > `INFLUXD_*` env var > config file > default** |
| **InfluxDB 3 Core** | `influxdb3 serve` accepts options and `INFLUXDB3_*` vars; DEB/RPM packages include TOML via systemd launcher | **CLI flag > environment**; the launcher converts TOML into environment variables before invoking `serve`. No direct TOML file parser applies across all launch modes |
| **Telegraf** | Reads TOML files specified via `--config`/`--config-directory`; substitutes `${VAR}` before parsing | Do not infer a generic override hierarchy; flags select files/modes, and variables are **interpolated inline** wherever `${VAR}` appears |

**Defaults:** if omitted from every source, the program falls back to **that version's defaults**. Defaults evolve across releases; on upgrade, never rely on an old sample config without comparing.

### 3.2. Two Frequently Confused Types of Precedence

**File-selection precedence** answers “which file does the process read?” **Value precedence** answers “once the file is read, which value wins?” In 1.x, `influxd -config /a.conf` selects `/a.conf` even if `INFLUXDB_CONFIG_PATH=/b.conf` is set; simultaneously, `INFLUXDB_HTTP_BIND_ADDRESS` still overrides `[http].bind-address` inside `/a.conf`. Both behaviors work together cleanly.

**Environment scope:** variables set in one terminal are inherited only by processes launched from that terminal (and their children). They **do not automatically update** an already-running systemd daemon, container, or Windows service. Exporting a variable in an interactive shell and seeing no change in a background service is a **process-environment** issue, not the server ignoring config.

### 3.3. Single Source of Truth

A maintainable system declares configuration in one authoritative flow: a Git repository containing **secret-free templates**, documentation noting versions and environment profiles, reviewed systemd/Compose/Kubernetes manifests, a secret manager storing credentials, and a deployment pipeline injecting values cleanly. Editing host files ad hoc, setting deployment env vars, and adding command-line overrides without tracking makes root-cause analysis very hard.

## 4. InfluxDB OSS 1.8.x Lab: Managing via `influxdb.conf`

**Prerequisites:** `influxd` 1.8.x binary and `curl` in a Linux/Unix lab environment, permissions to run processes and create folders under `/tmp`. Examples are strictly for a **test machine**, never production. Never run two instances pointing to the same data/WAL/meta paths. The lab binds HTTP to `127.0.0.1` with auth disabled because no external hosts are served.

### 4.1. Inspecting Defaults and Creating Separate Data Directories

Verify binary and inspect version defaults:

```bash
influxd version
influxd config
```

`influxd config` prints a reference configuration with defaults. Do not treat its output as absolute proof of the **effective config of another running service**: inspect the startup command, environment, and file of **that exact process**.

Prepare lab directories:

```bash
mkdir -p /tmp/influx1-config-lab/meta
mkdir -p /tmp/influx1-config-lab/data
mkdir -p /tmp/influx1-config-lab/wal
```

`/tmp` may be wiped on reboot and is used here only for demonstration. Real deployments use persistent volumes/disks, ownership matching the service user, backups, and capacity plans.

### 4.2. Creating the TOML File `influxdb-lab.conf`

Save the following as `/tmp/influx1-config-lab/influxdb-lab.conf`:

```toml
[meta]
  dir = "/tmp/influx1-config-lab/meta"

[data]
  dir = "/tmp/influx1-config-lab/data"
  wal-dir = "/tmp/influx1-config-lab/wal"

[http]
  enabled = true
  bind-address = "127.0.0.1:18086"
  auth-enabled = false
```

**Accurate explanation for InfluxDB 1.x:**

- `[meta].dir` stores metadata for databases, retention policies, users, shards, and CQs.
- `[data].dir` stores TSM data; `[data].wal-dir` stores the write-ahead log. All three must be protected and backed up properly; never move paths after data exists without a migration plan.
- `[http].enabled` turns on the HTTP listener; `bind-address` specifies IP/port; `auth-enabled=false` is **suitable only for a loopback lab**. In production, design HTTP authentication, TLS, firewall rules, and least-privilege accounts; never flip `false` to `true` without provisioning admin/collector accounts first.

The file needs to specify only **options differing from defaults**. Commented lines in sample configs are not active values; only uncommented settings override defaults.

### 4.3. Starting with the File-Selection Flag

From the lab shell:

```bash
influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

The command runs the server in the foreground; keep that terminal open to watch logs. Open **another terminal** to verify:

```bash
curl -i http://127.0.0.1:18086/ping
```

On the v1 `/ping` endpoint, success normally returns HTTP **204 No Content**, optionally with server version headers. This smoke-tests the listener, not ingestion/query or production security. On `connection refused`, check startup logs, listening ports, selected file, conflicting processes, and firewall rules.

The 1.x `influx` CLI is a **client**; to connect to the lab server:

```bash
influx -host 127.0.0.1 -port 18086
```

Do not confuse the client's `-port` flag with the server's `bind-address`.

### 4.4. Switching the Selected File via `INFLUXDB_CONFIG_PATH`

**Stop the lab process from the previous step** before trying another launch method; never run two processes pointing at the same meta/data/WAL simultaneously. Then run:

```bash
export INFLUXDB_CONFIG_PATH=/tmp/influx1-config-lab/influxdb-lab.conf
influxd
```

The server loads the file pointed to by `INFLUXDB_CONFIG_PATH` when `-config` is omitted. When both are present:

```bash
export INFLUXDB_CONFIG_PATH=/tmp/another-influxdb.conf
influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

`-config` takes precedence **for selecting the file**, so in this example the process loads `influxdb-lab.conf`. `/tmp/another-influxdb.conf` is a **hypothetical path to illustrate precedence**; you do not need to create it to finish the lab.

### 4.5. Proving an Environment Variable Overrides a File Setting

Keep `[http] bind-address = "127.0.0.1:18086"` in the file. Stop the lab process, then launch **a single process** with:

```bash
INFLUXDB_HTTP_BIND_ADDRESS=127.0.0.1:18087 \
  influxd -config /tmp/influx1-config-lab/influxdb-lab.conf
```

`INFLUXDB_HTTP_BIND_ADDRESS` maps to `[http].bind-address` in 1.x, so **18087 beats 18086** from the file. Verify in another terminal:

```bash
curl -i http://127.0.0.1:18087/ping
curl -i http://127.0.0.1:18086/ping
```

Expected: `18087` responds cleanly; `18086` has no listener from **this lab process**. If another process happens to listen on `18086`, curl alone is inconclusive—check PID/process and logs. After the lab, stop the server and unset unused variables:

```bash
unset INFLUXDB_CONFIG_PATH
unset INFLUXDB_HTTP_BIND_ADDRESS
```

Variables may still be configured inside systemd/Compose; `unset` in a shell **does not modify** running units/containers.

### 4.6. v1 File-to-Environment Mapping

| Location in `influxdb.conf` | InfluxDB OSS 1.x Environment Variable | Purpose |
|---|---|---|
| `[http] bind-address = "127.0.0.1:18086"` | `INFLUXDB_HTTP_BIND_ADDRESS` | HTTP listen address/port |
| `[http] auth-enabled = true` | `INFLUXDB_HTTP_AUTH_ENABLED` | Require HTTP authentication |
| `[http] enabled = true` | `INFLUXDB_HTTP_ENABLED` | Enable HTTP listener |
| `[meta] dir = "/path/meta"` | `INFLUXDB_META_DIR` | Metadata directory |
| `[data] dir = "/path/data"` | `INFLUXDB_DATA_DIR` | TSM data directory |
| `[data] wal-dir = "/path/wal"` | `INFLUXDB_DATA_WAL_DIR` | WAL directory |
| `[data] index-version = "tsi1"` | `INFLUXDB_DATA_INDEX_VERSION` | Index type for **new shards**; evaluate before changing |
| `[retention] check-interval = "30m"` | `INFLUXDB_RETENTION_CHECK_INTERVAL` | Retention policy enforcement interval |

**Do not mix layers:** `INFLUXDB_RETENTION_CHECK_INTERVAL` sets how often **enforcement runs**; how long data actually remains in a database/RP is controlled by RP admin statements like `CREATE RETENTION POLICY ... DURATION 14d`. Setting the check interval to 5 minutes **does not** set a 5-minute TTL on measurements.

## 5. InfluxDB OSS 2.x: `config.*`, `INFLUXD_*`, and `influxd` Flags

**Key difference:** InfluxDB 2.x uses **organizations, buckets, and API tokens**; 2.x `influxd` server settings use option names such as `http-bind-address`, `bolt-path`, `engine-path`, and `INFLUXD_*` variables. Do not copy 1.x `[http] ...`/`[data] ...` sections into 2.x.

### 5.1. Configuring via TOML/YAML/JSON Files

InfluxDB OSS 2.x documentation supports `config.toml`, `config.yml`/`config.yaml`, or `config.json`. At startup, `influxd` looks for `config.*` in the **working directory**; to point elsewhere, set **`INFLUXD_CONFIG_PATH` to the **directory** containing `config.*`**, not the direct file path (unlike 1.x `INFLUXDB_CONFIG_PATH`).

For example, assuming directory `/etc/influxdb2-lab/` contains `config.toml`:

```toml
http-bind-address = "127.0.0.1:18086"
bolt-path = "/var/lib/influxdb2-lab/influxd.bolt"
engine-path = "/var/lib/influxdb2-lab/engine"
log-level = "info"
```

`bolt-path` and `engine-path` must point to writable, persistent storage if data must endure. This configuration is **strictly for a 2.x server**, not 1.x `influxd`.

Illustrative startup:

```bash
export INFLUXD_CONFIG_PATH=/etc/influxdb2-lab
influxd
```

This assumes directories/files exist, permissions are valid, and no other service occupies the port.

### 5.2. 2.x Precedence Rules

Order in InfluxDB OSS 2.x:

```text
influxd CLI flag > INFLUXD_* env var > config.* > default
```

For example, if the file sets `http-bind-address = "127.0.0.1:18086"`, yet you run:

```bash
export INFLUXD_HTTP_BIND_ADDRESS=127.0.0.1:18087
influxd --http-bind-address=127.0.0.1:18088
```

**18088** takes effect because CLI flags rank highest. Without the flag, **18087** from the environment wins; without either flag or env var, the file sets **18086**. This is the **documented 2.x rule**; do not apply it blindly to 1.x or 3.x processes.

### 5.3. Inspecting Running 2.x Server Configuration

InfluxDB OSS 2.x provides the client command:

```bash
influx server-config
```

or the HTTP API `GET /api/v2/config` with appropriate auth/permissions to inspect **runtime configuration**. Not all settings or secrets are exposed, and availability depends on version/auth; never share output containing sensitive infrastructure details. In a lab, `/health` or dashboard queries verify server health, while the core principle remains checking **the exact process and endpoint**.

Distinguish **server config** from creating **buckets** and retention: creating a bucket occurs via the 2.x UI/API/CLI after the server starts; `engine-path` does not dictate when a bucket's data expires.

## 6. InfluxDB 3 Core: Flags and Environment, Plus TOML via Linux Launcher

InfluxDB 3 Core uses the `influxdb3` executable. Per Core documentation, the server starts with `influxdb3 serve` (or quick-start on supported builds). For reproducibility, examples use explicit `serve` syntax with local filesystem storage:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3-lab
```

`node-id` identifies the node; `object-store=file` uses filesystem storage; `data-dir` specifies where data lives. Paths must exist with proper permissions per deployment procedure; use persistent storage if keeping data. Never launch a lab process against a production data directory.

### 6.1. Using `INFLUXDB3_*` Variables Instead of Flags

Equivalent configuration for the options above:

```bash
export INFLUXDB3_NODE_ID=node0
export INFLUXDB3_OBJECT_STORE=file
export INFLUXDB3_DATA_DIR=/var/lib/influxdb3-lab
influxdb3 serve
```

In InfluxDB 3 Core, **CLI flags override environment variables** for the same option. For instance, with `INFLUXDB3_NODE_ID=node0` set, running `influxdb3 serve --node-id node1 ...` gives `--node-id node1` higher precedence. For certain global options (such as `--num-io-threads`), the flag must appear **before** the `serve` subcommand:

```bash
influxdb3 --num-io-threads=4 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3-lab
```

Do not apply a single blanket assumption to every option's semantics or default; consult the option reference of your running 3 Core release.

### 6.2. DEB/RPM TOML File Is a Special Case

For **InfluxDB 3 Core DEB/RPM packages**, current docs place Linux service configuration at `/etc/influxdb3/influxdb3-core.conf`. **The systemd launcher reads this TOML file and translates each key into an `INFLUXDB3_*` variable** before invoking `influxdb3 serve`.

Conceptual example of some keys:

```toml
node-id = "node0"
object-store = "file"
data-dir = "/var/lib/influxdb3"
```

Do not assume running `influxdb3 serve` directly or every container image automatically discovers and parses this TOML file. **`serve` does not read TOML directly** per current Core docs; file effectiveness depends on the **package's launcher/unit**. CLI flags override variables generated by the launcher. Because option names, service configs, and launch scripts can change, check `influxdb3 serve --help` and version docs before upgrading.

Starting in **InfluxDB 3 Core 3.11.0**, several option/environment names changed; legacy aliases may still be accepted but are marked deprecated. When upgrading, compare new vs. old names instead of assuming legacy env vars stay valid forever.

### 6.3. Avoid Mixing Up All Three Generations

| Purpose | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Typical file | `influxdb.conf` (TOML-style sections) | `config.toml`/`config.yml`/`config.json` | TOML in DEB/RPM packages handled by **launcher** |
| Specifying file path | `influxd -config /path/file` or `INFLUXDB_CONFIG_PATH=/path/file` | `INFLUXD_CONFIG_PATH=/path/dir` holding `config.*` | Managed by package script/unit; `serve` does not load TOML directly |
| Env prefix | `INFLUXDB_*` | `INFLUXD_*` | `INFLUXDB3_*` |
| Listener example | `[http] bind-address` | `http-bind-address` | `--http-bind`/3.x listener option (check `--help`) |
| What to avoid | Configuring 2.x with a 1.x file | Copying 1.x `[http]`/`[data]` into a 2.x file | Assuming 3.x CLI accepts `influxd -config` |

For unfamiliar variables, check the mapping table **in the documentation of your actual version**. Even a common setting like “HTTP port” differs in name and syntax across generations.

## 7. Telegraf: TOML Files, Environment Interpolation, and Flags

A properly configured server is not enough; the collector must gather and deliver data. Telegraf configures its pipeline via `telegraf.conf` (TOML) with `[agent]`, `[[inputs.*]]`, `[[processors.*]]`, and `[[outputs.*]]` sections. For InfluxDB **v1**, the matching output plugin is `outputs.influxdb`; v2 uses `outputs.influxdb_v2`; newer Telegraf releases offer `outputs.influxdb_v3` for v3 endpoints.

### 7.1. Telegraf Example Sending CPU and RAM Metrics to InfluxDB 1.x

Assume the server runs at `127.0.0.1:18086`, and database `config_lab` plus RP `raw_7d` exist with write access. Contents of `telegraf.conf`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[global_tags]
  environment = "lab"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb]]
  urls = ["${INFLUX_URL}"]
  database = "${INFLUX_DB}"
  retention_policy = "${INFLUX_RP}"
```

`INFLUX_URL`, `INFLUX_DB`, and `INFLUX_RP` here are **operator-chosen application variables** substituted by Telegraf into TOML; they are **not** InfluxDB 1.x server `INFLUXDB_*` config variables.

Export variables in the shell launching Telegraf:

```bash
export INFLUX_URL=http://127.0.0.1:18086
export INFLUX_DB=config_lab
export INFLUX_RP=raw_7d
telegraf --config ./telegraf.conf --test
```

In Telegraf, `"${INFLUX_URL}"` is a TOML string and requires double quotes. When interpolating numeric/boolean values from env vars per Telegraf syntax, quoting must match the **target TOML type**. Telegraf substitutes `${VAR}` **before parsing the config**; InfluxDB's parser never sees `${VAR}`.

### 7.2. Testing Before Actually Sending Data

`telegraf --config ./telegraf.conf --test` collects once, **prints output to stdout, and skips outputs**; seeing CPU/mem metrics on stdout **does not prove** data reached InfluxDB. Once the database/RP and credentials are ready, test:

```bash
telegraf --config ./telegraf.conf --once
```

`--once` collects and **writes through outputs**, then exits. Next, verify with 1.x InfluxQL in a CLI connected to the right server:

```sql
SHOW DATABASES
USE "config_lab"
SHOW RETENTION POLICIES ON "config_lab"
SHOW MEASUREMENTS
SELECT LAST("usage_idle") FROM "raw_7d"."cpu" WHERE time >= now() - 15m
```

Actual field names depend on the plugin/version/`inputs.cpu`; run `SHOW FIELD KEYS FROM "cpu"` if the query returns empty. If your app emits events or sensor telemetry instead of CPU/mem, the input plugin differs while env var and output principles stay identical.

**Target creation prerequisite:** InfluxDB 1.x `/write` requires the database to exist. If `config_lab` or RP `raw_7d` does not exist yet, create them in the admin CLI **on the exact lab instance**, rather than relying on Telegraf to auto-create every database/RP:

```sql
CREATE DATABASE "config_lab"
CREATE RETENTION POLICY "raw_7d" ON "config_lab" DURATION 7d REPLICATION 1 DEFAULT
```

These are data/metadata operations, not server startup options.

### 7.3. Multiple Telegraf Configuration Files

Telegraf supports:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --config-directory /etc/telegraf/telegraf.d \
  --test
```

`--config-directory` loads additional **`*.conf`** files from the folder. Every file must be **valid standalone TOML**; you cannot open `[[inputs.cpu]]` in file A and continue its options in file B. Declare `[agent]` **once** in the first file loaded. Plugins can appear multiple times, so accidentally leaving two `[[outputs.influxdb]]` blocks can duplicate writes to **two targets** or leak data.

Recent Telegraf releases also support `TELEGRAF_CONFIG_PATH` to select the default config when `--config` is omitted. For reproducible environments, record explicitly which files and directories the service unit loads; never inspect a single file and assume it represents the entire config.

### 7.4. Reference Secrets Instead of Hardcoding Them in Files

Telegraf supports environment variable substitution, though environment variables may still be exposed via process dumps, service definitions, crash reports, or admin tools depending on OS permissions. Telegraf documentation supports **secret store plugins** via `@{store_id:secret_name}` syntax; use them when deployments must protect tokens/passwords. Never commit passwords into `telegraf.conf`, and never print rendered configs with expanded secrets into shared logs.

If targeting InfluxDB 2.x output, swap the plugin and connection fields per version:

```toml
[[outputs.influxdb_v2]]
  urls = ["${INFLUX_V2_URL}"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "${INFLUX_V2_ORG}"
  bucket = "${INFLUX_V2_BUCKET}"
```

This illustrates **2.x output**; do not run it alongside v1 `outputs.influxdb` unless intentionally dual-writing. In production, replace env tokens with secret stores or equivalent secret management. For InfluxDB 3 Core, choose the exact v3 output matching your Telegraf release and 3.x auth/database; never guess plugin names.

## 8. Deploying Configuration Under systemd, Docker, and Kubernetes

### 8.1. systemd: Edit the Right Source and Restart the Right Service

A Linux package may place server config at `/etc/influxdb/influxdb.conf` (1.x) or use a package-specific unit. Inspect unit definitions and overrides:

```bash
systemctl cat influxdb
systemctl show influxdb -p ExecStart -p Environment -p EnvironmentFiles
```

The service name here is `influxdb`; substitute the actual unit name for your package/edition. If the unit passes `-config`, edit the **exact file referenced by `ExecStart`**. If the unit or an `EnvironmentFile` sets `INFLUXDB_HTTP_BIND_ADDRESS`, that variable can override the file. `systemctl daemon-reload` applies **unit/drop-in edits**; for the process to pick up new config, a **service restart** following maintenance procedures is usually required. `reload` works only if the service/agent explicitly supports config reload—never assume.

**Note:** `systemctl cat` can reveal paths and environment variables; scrub secrets before sharing outputs. For production services, back up the prior config, test on staging, and verify ingest error rates and rollback readiness.

### 8.2. Docker: Container Port vs. Host Port

Conceptual example running InfluxDB 1.x **in an isolated lab container**:

```bash
docker run --rm --name influx1-config-lab \
  -p 127.0.0.1:18086:8086 \
  -e INFLUXDB_HTTP_BIND_ADDRESS=:8086 \
  -v influx1_lab_data:/var/lib/influxdb \
  influxdb:1.8
```

`-p 127.0.0.1:18086:8086` publishes **host port 18086** to **container port 8086**. `INFLUXDB_HTTP_BIND_ADDRESS=:8086` configures the **listener inside the container**; binding `127.0.0.1` **inside the container** can break container port forwarding. Use named volumes for lab data so data survives container removal; never share one volume concurrently between two servers.

**Clear distinction:** In Section 4's bare-metal lab, the server bound `127.0.0.1:18086` directly; in this Docker example, the server binds `:8086` internally while Docker forwards `18086 → 8086`. Even though host `curl` hits `http://127.0.0.1:18086/ping` in both cases, internal configurations differ.

With Docker Compose, variables under `environment:`, mounted files, and `command:` interact per the **container server version's** precedence rules. Editing `.env`/Compose does not automatically update a running container's environment; you normally must perform a **controlled container recreation** to apply new env vars. Never use `latest` image tags in reproducible environments; pin versions and watch startup/entrypoint changes during upgrades.

### 8.3. Kubernetes: ConfigMap, Secret, and Rollout

A common organizational pattern:

```text
ConfigMap       → non-secret parameters and config templates
Secret/CSI      → tokens, passwords, TLS private keys
Deployment/Pod  → env, args/command, volume mounts, and image version
PVC             → persistent data
Service/Ingress → network routing to the exact listener
```

**Order of evaluation:** Kubernetes delivers config to the process; **InfluxDB or Telegraf** still decides which file/env/flag wins. Updates to mounted ConfigMaps propagate to the filesystem after a short sync delay, yet the process **does not necessarily auto-reload**. Environment-injected Secrets likewise do not refresh inside already-running processes. A controlled rollout/restart is normally required, while ensuring data sits on a PVC and readiness/liveness probes hit the right endpoint.

Avoid storing all credentials inside a single ConfigMap merely for convenience; use Secrets as intended, backed by RBAC, encryption at rest where available, and least-privilege secret access policies.

## 9. Controlling Configuration for Retention, Security, Performance, and Alerting

### 9.1. Grouping Settings by Risk Level

| Category | Example Settings | Risk if Misconfigured | Verification Check After Change |
|---|---|---|---|
| Network | Bind address, port, TLS endpoint | Agents disconnect; API accidentally exposed | Ping/health on target endpoint, check host binds and firewall |
| Security | HTTP auth, tokens, secret store | Unauthenticated access or broken collector writes | Test both authorized and unauthorized requests |
| Storage | Data dir, WAL dir, object store, volume | Process starts with empty datastore; data missing or durability lost | Inspect storage mounts, version, old data queries, backups |
| Retention | Server enforcement interval; separate RP/bucket retention | Premature data expiration or disk exhaustion | Inspect actual RP/bucket policy, verify data/retention jobs |
| Agent | Telegraf input/output, URL, batch/flush | Dropped samples, queue growth, writes to wrong bucket/DB | `--test` + write smoke test + query readback |
| Logging | Log level, query logging, debug | Disk exhaustion, sensitive queries/payloads leaked | Monitor log volume, ingest errors, and log redaction |
| Query/resources | Query concurrency, cache, memory | Slowness/OOM or noisy-neighbor impact on other tenants | Benchmark in staging, monitor CPU/RAM/latency |

**Operational rule:** changing listener addresses or auth should always trigger verification of Telegraf, Grafana/Kapacitor, and alerting; the full collect → store → query loop must pass. Changing RP/bucket can make dashboards appear empty if queries still point to the old target. Remember **database/RP** in 1.x differs from **org/bucket** in 2.x.

### 9.2. Secrets and File Permissions

Distinguish:

- **Nonsecret config**: ports, intervals, database/bucket names, measurements, data paths, log levels; suitable for Git with review.
- **Secret**: passwords, tokens, API keys, TLS private keys; keep outside Git and never put real production values in example files.
- **Filesystem permissions**: the InfluxDB/Telegraf service account must read config files and write data/WAL; never grant broad write access to all users.

Environment variables are **convenient**, though not inherently secret: anyone able to read service unit definitions, process dumps, Pod specs, or crash dumps may view them depending on platform. When rotating tokens, verify the running process/agent actually picks up the new token and re-verify read/write; rotating a secret in a secret manager **does not automatically update** live connections.

### 9.3. Configuration Must Be Auditable and Rollback-Ready

Safe change pattern:

1. Record **server/Telegraf version**, image release, host/environment, config file path, variables/flags, and current port/endpoint.
2. Take a **secret-scrubbed** config snapshot and a data backup per policy.
3. Change **one logical group of settings** with a clear rationale; review diffs on files/manifests.
4. Validate syntax/flags using tools from the exact version; test startup and impact on staging.
5. Deploy in a controlled rollout, restarting/recreating as needed; verify listeners and permissions, and watch query/write errors, Telegraf queues, and disk/RAM.
6. On failure, revert to the verified configuration/version and restore ingestion; never treat a config rollback as undoing deleted or miswritten data.

Avoid changing data paths, engine versions, authentication mechanisms, and retention simultaneously in a single unrecoverable step: isolating why data disappeared becomes very difficult.

## 10. Troubleshooting: The File Looks Right, Yet the Service Behaves Wrongly

| Symptom | Possible Cause | What to Inspect |
|---|---|---|
| Edited `bind-address`, server still listens on old port | Process not restarted; env/flag overriding; edited wrong file | PID, ExecStart, file path, env of the **running process**, actual listening port |
| 1.x `influxd` ignores new file | `-config` points elsewhere, `INFLUXDB_CONFIG_PATH` picks another file | Startup command and logs; verify exact 1.x file path |
| 2.x InfluxDB ignores `config.toml` | `INFLUXD_CONFIG_PATH` points to a **file** instead of a directory, wrong filename, or wrong working dir | Inspect directory holding `config.*` and startup logs |
| Directly run 3 Core ignores TOML | Only the package's systemd launcher translates TOML to env; `serve` does not read TOML itself | Check package unit, launcher script, env vars, and flags |
| Telegraf `--test` prints metrics, dashboard empty | `--test` **skips outputs**, DB/RP missing, wrong URL/permissions | Run `--once` in lab, inspect output errors, then query readback |
| Telegraf fails parsing TOML | Unset `${VAR}`, wrong quotes for type, plugin split across files | Check service env, ensure each TOML file is self-contained, avoid printing secrets |
| Adding `config-directory` doubles metrics | Duplicate outputs or inputs across multiple `*.conf` files | Audit loaded plugins and every included file |
| Docker exposes `-p`, curl fails | Server inside container binds wrong IP/port, unhealthy, firewall | Distinguish host port from container port, inspect logs |
| API reachable externally when meant to be internal | Bound all interfaces `:8086` and published widely | Tighten bind address, firewall/network policy, and TLS |
| Missing data alerts after changing RP/bucket | Telegraf writes to new target, dashboards/queries still read old one | Align URL + DB/RP or org/bucket + credentials |
| Changed data dir, server starts with empty DB | New path or volume without migrating old data | Stop before modifying, inspect mounts and backups, avoid deleting old data dir |

### 10.1. A Minimal Verification Chain

Matching the exact server version:

```text
[1] Which process is running? Which binary and version?
        |
[2] Which file does it read? Which env vars? Any flag overrides?
        |
[3] Are listener/health on the right address/port and auth?
        |
[4] Does Telegraf --test output valid sample metrics?
        |
[5] Run a controlled write; does the API accept it?
        |
[6] Does a query read back from the exact DB/RP or bucket?
        |
[7] Do dashboards/alerts receive fresh data without staleness?
```

Never treat Telegraf `--test` as proof that writes succeeded. Conversely, `/ping` returning 204 alone does not verify schema, write permissions, retention, or dashboard queries.

## 11. Reinforcement Exercises with Solutions

### Exercise 1 — Determining the Winning Source in InfluxDB OSS 1.x

`/etc/influxdb/lab.conf` contains:

```toml
[http]
  bind-address = "127.0.0.1:18086"
```

The process runs:

```bash
INFLUXDB_HTTP_BIND_ADDRESS=127.0.0.1:18087 \
  influxd -config /etc/influxdb/lab.conf
```

**Question:** What is the HTTP listener? Does `-config` make the file value beat the environment variable?

**Answer:** `127.0.0.1:18087`, because `INFLUXDB_HTTP_BIND_ADDRESS` overrides the setting in the file. `-config` only **selects** which file is read; it does not disable environment overrides.

### Exercise 2 — Determining the Winning Source in InfluxDB OSS 2.x

2.x `config.toml` sets `http-bind-address = "127.0.0.1:18086"`. Environment has `INFLUXD_HTTP_BIND_ADDRESS=127.0.0.1:18087`. The process runs `influxd --http-bind-address=127.0.0.1:18088`.

**Answer:** `127.0.0.1:18088` because **flag > environment > file**. Without the flag, `18087` wins. Remember that 2.x `INFLUXD_CONFIG_PATH` points to the **directory** containing `config.*`.

### Exercise 3 — Understanding InfluxDB 3 Core TOML

A technician creates `/etc/influxdb3/influxdb3-core.conf`, then manually runs the `influxdb3 serve` binary outside systemd and sees none of the file's values applied.

**Answer:** In the documented InfluxDB 3 Core model, the DEB/RPM package's TOML file is read by the **systemd launcher** and converted into `INFLUXDB3_*`. Directly invoking `serve` does not parse that file. Inspect the launcher/unit, or pass `INFLUXDB3_*` env vars/flags explicitly. Also check option name changes on your running version (especially 3.11.0+).

### Exercise 4 — Telegraf “Collects Successfully” Yet InfluxDB Has No Metrics

`telegraf --config ./telegraf.conf --test` prints CPU metrics to stdout, yet `SELECT * FROM "cpu"` returns no points. Can you conclude the InfluxDB output is broken?

**Answer:** **Not yet**, because `--test` does not execute outputs. After verifying URL, database/RP, credentials, and lab state, test with `--once` to actually write; check output error logs and query the target store over the right time window. Never assume printed CPU lines equal a successful HTTP write.

### Exercise 5 — Finding Faults in a Production Change

An engineer changes `[http] auth-enabled=true` in an InfluxDB 1.x config file without restarting. Meanwhile, the Telegraf token is updated in a personal shell variable while Telegraf runs as a systemd service.

**Answer:** Two mismatches exist: the server keeps running old config until restarted/reloaded via the proper workflow; the Telegraf systemd service never inherits variables from a personal interactive shell. Edit the **proper config/EnvironmentFile/service manager**, provision accounts before enabling auth, roll out/restart cleanly, verify unauthenticated requests are rejected, and confirm the write-scoped collector still succeeds.

### Exercise 6 — Which Config Actually Controls TTL?

Someone changes `INFLUXDB_RETENTION_CHECK_INTERVAL` from 30m to 5m expecting all CPU metrics to be retained for only 5 minutes. Why is that conclusion wrong?

**Answer:** That variable only adjusts **how frequently retention enforcement runs** in 1.x, not the RP's `DURATION`. Data TTL is governed by the retention policy applied to that measurement's database; shard-group deletion and check schedules are also not exact down to the second per point. Inspect `SHOW RETENTION POLICIES ON "database"` and configure an appropriate RP.

## 12. Practical Application Checklist and Reference Documentation

Before marking any configuration change complete, verify:

- [ ] Recorded **binary/edition/version** of server, CLI, Telegraf, and container images.
- [ ] Confirmed **which file is loaded**, **which process's environment** applies, and which startup flags override.
- [ ] Managed configuration centrally, kept secrets outside source control, and planned secret rotation.
- [ ] Verified listeners, network, TLS, auth, and query/write permissions match dev/prod requirements.
- [ ] Routed DB/RP (1.x), org/bucket (2.x), or database/table (3.x) accurately.
- [ ] Verified writable, persistent, backed-up storage; confirmed data/WAL changes will not launch an empty datastore.
- [ ] Verified Telegraf `--test` PASS, **write smoke test** PASS, query readback PASS, and dashboards/alerts receive **fresh** data.
- [ ] Assigned ownership, captured config diffs, monitored post-change health, and prepared a rollback path.

Official documentation to consult by exact version:

1. [InfluxDB OSS v1 — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — `influxdb.conf`, `INFLUXDB_CONFIG_PATH`, `-config`, `INFLUXDB_*` mappings, and defaults.
2. [InfluxDB OSS v1 — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — enabling `auth-enabled` and provisioning permissions.
3. [InfluxDB OSS v1 — Manage databases and retention policies](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — distinguishing server config from actual RP retention durations.
4. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `config.*` layout, `INFLUXD_CONFIG_PATH`, and CLI/env/file precedence.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `INFLUXDB3_*`, `serve` flags, TOML via systemd, and option renames.
6. [InfluxDB 3 Core — `influxdb3 serve`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/serve/) — node ID, object store, data directory, and flags.
7. [Telegraf — Configure Telegraf](https://docs.influxdata.com/telegraf/v1/configuration/) and [Configuration file](https://docs.influxdata.com/telegraf/v1/configuration/file/) — TOML, file locations, `--config-directory`.
8. [Telegraf — Environment variables](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — `${VAR}` interpolation, TOML quoting by type, protecting secrets.
9. [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/) — `--test` skips outputs, `--once` writes outputs.
