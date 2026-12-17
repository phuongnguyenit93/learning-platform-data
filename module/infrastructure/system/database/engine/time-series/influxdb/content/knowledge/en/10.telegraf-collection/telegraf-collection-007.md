# Choosing an Output Compatible with InfluxDB 1.x, 2.x, or 3

> **Chapter:** Collection with Telegraf  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; hands-on collection with Telegraf, retention, alerting, and operations.

## 1. Output Plugins Determine Where Data Is Sent

Telegraf splits its pipeline into two primary plugin groups:

- **Input plugins** collect metrics from CPU, memory, OS, HTTP endpoints, MQTT, Prometheus, network devices, or application services.
- **Output plugins** send collected metrics to InfluxDB, Kafka, OpenTelemetry, files, or other services.

Inputs can run cleanly while data still fails to appear in InfluxDB if the output uses the wrong plugin, wrong endpoint, wrong auth type, or maps to the wrong storage target. Therefore, when connecting Telegraf to InfluxDB, the first step is **identifying the exact target product and write API it supports**.

Plugin names look similar, yet configurations differ:

| Output Plugin | Introduced in Telegraf | Primary Write Target |
| --- | ---: | --- |
| `outputs.influxdb` | v0.1.1 | InfluxDB 1.x via HTTP or UDP |
| `outputs.influxdb_v2` | v1.8.0 | InfluxDB 2.x via HTTP; also used with v2-compatible APIs of several InfluxDB 3 products |
| `outputs.influxdb_v3` | v1.38.0 | Native HTTP write API of InfluxDB 3 Core/Enterprise |

These milestones are Telegraf versions introducing the plugin, not InfluxDB server versions. For instance, `outputs.influxdb_v3` arrived in Telegraf 1.38.0; the InfluxDB 3 Core/Enterprise server must expose the matching native API. Successfully parsing a plugin config does not prove the endpoint accepts requests. <sup>[1]–[4]</sup>

```mermaid
flowchart TD
    A["Identify server / service"] --> B{"Which write API is supported?"}
    B -->|"InfluxDB 1.x"| C["outputs.influxdb"]
    B -->|"InfluxDB 2.x / Cloud TSM"| D["outputs.influxdb_v2"]
    B -->|"InfluxDB 3 Core / Enterprise, native"| E["outputs.influxdb_v3 (Telegraf >= 1.38)"]
    B -->|"InfluxDB 3 compatibility v2"| D
    B -->|"InfluxDB 3 compatibility v1"| C
    C --> F["Check URL, auth, database"]
    D --> G["Check URL, token, org, bucket"]
    E --> H["Check URL, token, database"]
    F --> I["Validate config and test write"]
    G --> I
    H --> I
```

**Never select a plugin solely by version name without checking the API.** InfluxDB 3 can ingest writes from v1/v2 plugins via compatibility APIs, but that does not prove it supports every 1.x/2.x administrative, query, or schema behavior.

## 2. Plugin Selection Matrix by Target Product

| Target Product | Recommended Telegraf Output | Storage Mapping | Typical Authentication |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | `outputs.influxdb` | `database` + retention policy | Basic Auth (username/password) if enabled |
| InfluxDB OSS 2.x | `outputs.influxdb_v2` | `organization` + `bucket` | API token |
| InfluxDB Cloud (TSM) | `outputs.influxdb_v2` | Real organization + bucket | API token |
| InfluxDB 3 Core/Enterprise, native API | `outputs.influxdb_v3` (Telegraf 1.38+) | `database` | Database token |
| InfluxDB 3 Core/Enterprise, v2 compatibility API | `outputs.influxdb_v2` | `organization=""`, `bucket` = database name | Database token |
| InfluxDB 3 Core/Enterprise, v1 compatibility API | `outputs.influxdb` | `database` | Token placed in `password`; `username` ignored |
| InfluxDB Cloud Serverless | `outputs.influxdb_v2` | `organization=""`, `bucket` = Cloud bucket name | API token |
| InfluxDB Cloud Dedicated | `outputs.influxdb_v2` per service guide | `organization=""`, `bucket` = database name | Database token |

Two InfluxDB 3 exceptions to remember:

1. **Compatibility API:** lets legacy collector configs keep working, provided you configure mapping and auth fields specifically required by the compatibility endpoint.
2. **Different Cloud services:** Cloud (TSM) retains the 2.x organization/bucket model; Cloud Serverless and Cloud Dedicated run the v3 engine, yet their Telegraf guides instruct using `outputs.influxdb_v2` with an empty organization. Do not copy Cloud TSM configs directly to those two services.

Current Telegraf docs state `outputs.influxdb_v3` is supported for Core/Enterprise starting in 1.38.0; Cloud Serverless and Cloud Dedicated docs currently specify the v2 plugin. If using another new InfluxDB 3 Cloud tier or managed offering, check that service's dedicated Telegraf config page and account-supplied endpoints/credentials. <sup>[3]–[8]</sup>

## 3. Preparation Before Configuring Output

Before editing `telegraf.conf`, record the following details:

| Information | Illustrative Example | Why Needed |
| --- | --- | --- |
| Server product and version | InfluxDB OSS 2.7 or 3 Core | Select right output/API |
| Telegraf version | 1.38.x | Verify plugin availability |
| URL/port | `http://127.0.0.1:8086` or `https://region.example` | Point to write endpoint, not admin UI page |
| Storage target | Database or bucket | Avoid writing into wrong environment |
| Credential | Token or username/password | Right auth type and write scope |
| TLS/proxy | CA, client certificate, proxy if applicable | Secure connectivity across corporate networks |
| Data policy | Timestamp, tags, field types, retention | Ensure collector writes intended semantics |

**Principle of least privilege:** Telegraf usually needs only **write** permission to the target database/bucket. Do not hand out operator/admin tokens to collectors when scoped write tokens suffice. Never put real tokens in Git, sample files, or support logs; use environment variables or Telegraf secret stores.

### Checking Telegraf Version

```bash
telegraf version
telegraf --usage influxdb
telegraf --usage influxdb_v2
telegraf --usage influxdb_v3
```

`--usage` prints the exact plugin options recognized by your installed binary. If Telegraf is too old for `outputs.influxdb_v3`, upgrade Telegraf or use the v1/v2 compatibility API if allowed by the server and ops policy. Do not rename plugins in config files to "force" an old binary to speak a new API.

## 4. InfluxDB 1.x: Using `outputs.influxdb`

`outputs.influxdb` is Telegraf's classic output. It supports **HTTP or UDP**; HTTP is preferred when responses are needed to detect write errors. UDP should only be used when datagram semantics without per-request write confirmation are acceptable.

### 4.1. HTTP Config to InfluxDB OSS 1.x

Assuming InfluxDB 1.x listens on HTTP at `127.0.0.1:8086`, database `host_metrics` exists, and auth is enabled:

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "host_metrics"
  username = "${INFLUX_USER}"
  password = "${INFLUX_PASSWORD}"
  timeout = "5s"
```

Meaning of key options:

- `urls`: HTTP/UDP URL of InfluxDB; HTTP defaults to port 8086.
- `database`: destination database receiving metrics.
- `username`/`password`: Basic Auth when server requires authentication.
- `retention_policy`: target retention policy; leave empty for default policy.
- `skip_database_creation`: set `true` if database already exists or user lacks database-creation privileges.
- `timeout`: HTTP request timeout.

If authentication is disabled in a lab server, omit `username`/`password`. In production, never run unauthenticated InfluxDB 1.x reachable by Telegraf networks.

### 4.2. Selecting Retention Policy and Database by Tag

For InfluxDB 1.x, the plugin supports `retention_policy` or `retention_policy_tag`. With multiple databases per site, `database_tag` selects the database from a tag, and `exclude_database_tag` controls whether that routing tag stays in stored data.

```toml
[[outputs.influxdb]]
  urls = ["https://influx-v1.example.internal:8086"]
  database = "host_metrics"
  retention_policy = "autogen"
  username = "${INFLUX_USER}"
  password = "${INFLUX_PASSWORD}"
  skip_database_creation = true
```

Setting `skip_database_creation=true` is safe practice when Telegraf should only write data and lacks admin privileges. Provision databases and retention policies beforehand via dedicated admin tooling. Do not rely on output plugins to auto-create resources in locked-down environments.

### 4.3. When to Use UDP?

```toml
[[outputs.influxdb]]
  urls = ["udp://192.0.2.20:8089"]
  database = "host_metrics"
  udp_payload = "512B"
```

UDP provides no HTTP acknowledgment per batch. Packets can be dropped due to network issues, datagram size limits, firewalls, or socket buffers; the plugin cannot know how many points the server actually received and persisted. Target databases for UDP are normally configured on the server/receiver side. Do not pick UDP just to shave latency if you need confirmation that data was persisted.

**Recommendation:** use HTTP for pipelines needing response visibility, auth, TLS, and retries; choose UDP only after measuring, understanding payload limits, and accepting packet loss. <sup>[1], [9]</sup>

## 5. InfluxDB 2.x and Cloud TSM: Using `outputs.influxdb_v2`

InfluxDB 2.x organizes data by **organization** and **bucket**. `outputs.influxdb_v2` writes over HTTP and authenticates with an **API token**. It was introduced in Telegraf 1.8.0.

### 5.1. Config for InfluxDB OSS 2.x

Assuming InfluxDB OSS 2.x runs at `http://127.0.0.1:8086`, organization is `ops`, and bucket is `host_metrics`:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "host_metrics"
  timeout = "5s"
```

There is no `database` field in this plugin. Entering a bucket name into `database` or leaving `organization` blank on standard InfluxDB 2.x OSS causes requests to fail or target the wrong place. The token must hold **write** permission on the target bucket; read-only tokens are insufficient.

### 5.2. Config for InfluxDB Cloud (TSM)

Cloud TSM uses the same v2 output, with URLs pointing to the InfluxData regional endpoint:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://region-id.aws.cloud2.influxdata.com"]
  token = "${INFLUX_CLOUD_TOKEN}"
  organization = "ops-prod"
  bucket = "host_metrics"
  content_encoding = "gzip"
```

The URL above illustrates endpoint format only; copy your exact regional URL from the Cloud console. Do not use `localhost:8086` for hosted services. Use HTTPS, scope tokens to write access on required buckets only, and keep secrets out of logs.

### 5.3. Selecting Bucket by Tag

`outputs.influxdb_v2` supports `bucket_tag` to route metrics dynamically to buckets by tag; `exclude_bucket_tag` strips that routing tag from written data:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "default_metrics"
  bucket_tag = "target_bucket"
  exclude_bucket_tag = true
```

If a metric carries `target_bucket`, the plugin writes to that bucket; otherwise, it falls back to `bucket`. Use dynamic routing only when producers control allowed values and the token has permissions on all target buckets. Routing tags do not bypass authorization: the server still checks token permissions per bucket.

### 5.4. Key Options to Note

- `token`: API token; supports secret stores and environment variables.
- `organization`: organization name or ID as required by the API.
- `bucket`: destination bucket name.
- `bucket_tag`/`exclude_bucket_tag`: choose bucket from a metric tag.
- `content_encoding`: `gzip` or `identity`.
- `influx_omit_timestamp`: strips timestamps so the server assigns ingest time; enable only if receive-time semantics are desired and adjacent sample collisions are acceptable.
- `http_headers`, proxy, TLS, and `timeout`: used when infrastructure requires custom headers/proxies/certificates.

Do not enable `influx_omit_timestamp` merely to "fix timestamp errors." For sensor metrics, measurement time is part of the data itself; replacing it with server ingest time skews charts during network delays. <sup>[2], [6], [10]</sup>

## 6. InfluxDB 3 Core/Enterprise: Native Output vs. Compatibility Output

InfluxDB 3 offers native write APIs plus v1/v2 compatibility APIs. Telegraf can write via all three, yet **the native plugin is preferred whenever your Telegraf version supports it**; compatibility plugins fit preserving legacy collectors or staged migrations.

### 6.1. Native API: `outputs.influxdb_v3` (Telegraf 1.38+)

Introduced in Telegraf 1.38.0, `outputs.influxdb_v3` writes to InfluxDB 3 Core/Enterprise's native HTTP API. Example:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "host_metrics"
  timeout = "5s"
```

Key fields:

- `urls`: HTTP endpoint of InfluxDB 3; Core commonly uses port 8181 locally.
- `token`: database token authorized to write to the target database.
- `database`: destination database; InfluxDB 3 uses databases/tables instead of 2.x organizations/buckets.
- `timeout`: request timeout limit.

The v3 plugin includes several options directly impacting write behavior:

| Option | Effect | Notes |
| --- | --- | --- |
| `database_tag` | Uses a metric tag value to pick database instead of default `database` | Control tag values; target database must exist/be permitted per server config |
| `exclude_database_tag` | Omits the routing tag from written points | Use when tag serves purely as routing metadata |
| `sync` | Waits for synchronous WAL persistence before acknowledging | Default `true`; setting `false` lowers latency at higher data-loss risk |
| `omit_timestamp` | Strips Telegraf timestamp so server assigns ingest time | Default `false`; enable only when receive time is intended |
| `content_encoding` | Compresses request body, default `gzip` | Can switch to `none`/`identity` if endpoint/proxy lacks support |
| `tls_ca`, `tls_cert`, `tls_key` | Configures CA and client certificates | Used for HTTPS/mTLS on private networks |
| `insecure_skip_verify` | Disables server certificate verification | Never enable in production |

**Keep `sync=true` when WAL persistence confirmation is required.** This option governs durability, not just speed tuning. Set `sync=false` only after explicitly accepting the risk and having source replay mechanisms.

### 6.2. Keeping Legacy v2 Configs When Writing to InfluxDB 3 Core

If running Telegraf older than 1.38 or retaining v2 plugins during migration, InfluxDB 3 Core supports the v2 compatibility write API. Map `bucket` to database:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  organization = ""
  bucket = "host_metrics"
```

In this setup:

- `organization` must be the empty string `""`.
- `bucket` holds the **InfluxDB 3 database name**.
- `token` is an InfluxDB 3 database token, not a 2.x org token.
- `urls` points to the 3 Core/Enterprise endpoint (typically port 8181), not 8086 of 2.x OSS.

A 2.x bucket and a 3.x database are distinct concepts even though the compatibility API reuses the `bucket` parameter. Do not rename `bucket` to `database` while keeping `outputs.influxdb_v2`; plugins validate only their own configuration schema.

### 6.3. Keeping Legacy v1 Configs via v1 Compatibility API

If a collector still uses `outputs.influxdb` and cannot upgrade yet to v3/v2 plugins, InfluxDB 3's v1 compatibility API can be used:

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8181"]
  database = "host_metrics"
  skip_database_creation = true
  username = "ignored"
  password = "${INFLUXDB3_TOKEN}"
```

Note the special mapping:

- `database` is the InfluxDB 3 database name.
- `skip_database_creation` is `true`; pre-create the database via v3 API/admin tools.
- `password` carries the database token.
- `username` is ignored by the compatibility API.
- Do not attempt database creation via the v1 compatibility API; the plugin cannot turn a compatibility endpoint into a v3 database admin tool.

Never apply the "ignored username / token in password" rule to real InfluxDB 1.x servers. On 1.x servers, both fields perform actual Basic Auth when authentication is enabled.

### 6.4. Cloud Serverless and Cloud Dedicated Use Dedicated Configs

Cloud Serverless docs instruct Telegraf to use `outputs.influxdb_v2` with an empty organization, `bucket` set to the Cloud bucket name, and a write token:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://cloud2.influxdata.com"]
  token = "${INFLUX_CLOUD_TOKEN}"
  organization = ""
  bucket = "metrics"
```

Cloud Dedicated also specifies `outputs.influxdb_v2` with an empty organization; `bucket` holds the service-provisioned **database name**:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://cluster-id.a.influxdb.io"]
  token = "${INFLUX_DEDICATED_TOKEN}"
  organization = ""
  bucket = "host_metrics"
```

URLs illustrate endpoint format only. Use your account's Cloud Serverless regional URL or Cloud Dedicated cluster URL. Never treat login/console URLs as write endpoints. Service documentation is authoritative for supported plugins; do not assume Core/Enterprise's native v3 plugin is the official config for every Cloud product. <sup>[3]–[8]</sup>

Version note: `outputs.influxdb_v2` was introduced in Telegraf 1.8.0, yet Cloud Serverless and Cloud Dedicated guides state **Telegraf 1.9.2 or higher** is required. Follow product-page minimums when deploying against hosted services, not just plugin introduction dates.

### 6.5. Comparing the Three Ways to Write to InfluxDB 3

| Write Method | Minimum Telegraf | URL/API | Mapping | When to Choose |
| --- | ---: | --- | --- | --- |
| Native v3 | 1.38.0 | Native `/api/v3/write_lp` | `database` | New collectors wanting native API |
| Compatibility v2 | Per v2 plugin (1.8.0+); Cloud services specify own min | `/api/v2/write` | `organization=""`, `bucket=database` on Core/Dedicated; Serverless uses bucket | Retaining v2/Cloud configs |
| Compatibility v1 | Per v1 plugin (0.1.1+) | `/write` | `database`; token in `password` on 3 | Retaining legacy v1 collectors during migration |

Compatibility plugins handle **writing data**. They do not make InfluxDB 3 emulate all query languages, retention policies, org structures, or admin behaviors of older generations. Prefer native v3 on Core/Enterprise when possible and follow service docs for Cloud variants. <sup>[3], [4], [7], [8]</sup>

## 7. Shared Advanced Output Settings

### 7.1. Failover URLs Are Not Load Balancing

InfluxDB plugins accept a list of `urls`. Telegraf picks one URL per write cycle; if unreachable, the plugin may fail over to another endpoint per plugin version behavior. Do not interpret `urls` as per-point load balancing or consistent replication. If two URLs point to independent databases, data can split across different servers depending on which URL gets selected.

For a cluster, supply the node/endpoint URLs recommended by cluster docs. Never mix dev and prod URLs in one list just for "redundancy."

### 7.2. TLS and Certificates

When writing over HTTPS, verify:

- URL starts with `https://` and hostname matches certificate SANs.
- Internal CA is installed or configured via `tls_ca`.
- For mutual TLS, client certificate and private key match.
- Clocks on collector and server are synchronized so certs are not seen as not-yet-valid or expired.
- `insecure_skip_verify` stays `false` in production.

On `x509: certificate signed by unknown authority`, configure the right CA rather than disabling TLS verification permanently. If using a proxy, check proxy URL and allowlist rules for the database endpoint.

### 7.3. Secrets and Tokens

Example using an environment variable:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUXDB_TOKEN}"
  database = "host_metrics"
```

Telegraf also supports secret stores for tokens/passwords on supported plugins. Choose an OS/container-appropriate secret mechanism; restrict read permissions on config files; never print secret variables to logs or check values with `echo`.

### 7.4. One Pipeline with Multiple Outputs

Telegraf allows configuring multiple output plugins or multiple instances of the same plugin. Each output maintains its own buffer and receives metrics passing its own filters. For instance, send CPU metrics to InfluxDB 3 and debug metrics to a file:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "host_metrics"
  namedrop = ["debug_*"]

[[outputs.file]]
  files = ["stdout"]
  namepass = ["debug_*"]
```

`namedrop`/`namepass` filters must be checked against **actual measurement/metric names**. Outputs execute independently; one output failing does not roll back another. Hence, dual-writing during migration is not an atomic transaction across two databases. Monitor each output individually and reconcile counts.

## 8. Validating Configuration Before Running as a Service

Telegraf has two easily confused test modes:

| Command | What Does It Do? | Writes to InfluxDB? |
| --- | --- | :---: |
| `telegraf version` | Displays binary version | No |
| `telegraf --usage influxdb_v3` | Displays v3 plugin config supported by the binary | No |
| `telegraf --config telegraf.conf --test` | Runs input, processor, aggregator once and prints metrics | **No** |
| `telegraf --config telegraf.conf --once` | Runs one pipeline pass including outputs | **Yes** |
| `telegraf --config telegraf.conf` | Runs agent continuously on interval | **Yes** |

`--test` confirms inputs collect metrics, yet **does not verify output connectivity**. To test real writes, use `--once` with a test token and database/bucket. Service inputs waiting for pushed data may need `--test-wait` or a longer-running test environment.

### 8.1. Generating a Minimal Config File

Generate a skeleton containing only the desired CPU input and target output:

```bash
telegraf --input-filter cpu --output-filter influxdb_v3 config > telegraf.conf
```

On Windows PowerShell, use the Windows executable:

```powershell
.\telegraf.exe --input-filter cpu --output-filter influxdb_v3 config |
  Out-File -Encoding utf8 telegraf.conf
```

PowerShell 5 may default to UTF-16LE without an encoding flag; Telegraf expects UTF-8 TOML files. After generating the file, fill in target URL/token/database and remove unused plugins.

### 8.2. Test Input First, Then Output

```bash
# Step 1: inspect metrics generated by inputs without writing to destinations
telegraf --config telegraf.conf --test

# Step 2: run one complete pass including outputs
telegraf --config telegraf.conf --once
```

When running `--once`, check logs to confirm the output loaded, connected to the right host, and had requests accepted. Then query the exact database/bucket, measurement/table, and time window. Never rely solely on `--test` exit codes to conclude Telegraf wrote data.

## 9. Migrating Outputs When Upgrading InfluxDB

When migrating from InfluxDB 1.x/2.x to InfluxDB 3, update outputs incrementally. Inputs and processors can remain unchanged initially so effort stays focused on validating the write path.

### 9.1. Dual-Write to Old and New Systems

Example sending the same CPU metrics to legacy InfluxDB 2.x and new InfluxDB 3 Core:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://influx-v2.internal:8086"]
  token = "${INFLUX_V2_TOKEN}"
  organization = "ops"
  bucket = "host_metrics"
  alias = "legacy-v2"

[[outputs.influxdb_v3]]
  urls = ["http://influx-v3.internal:8181"]
  token = "${INFLUX_V3_TOKEN}"
  database = "host_metrics"
  alias = "target-v3"
```

Both outputs keep separate buffers and write independently. Dual-write enables side-by-side comparison, but keep in mind:

- There is no atomic commit across servers; one output can succeed while the other fails.
- Never share one token when the two servers use distinct auth models.
- Preserve deterministic timestamps to compare identical observations; do not omit timestamps on one side.
- Track logs, buffers, retries, and dropped metrics **per output**.
- Do not assume identical point counts if retention, schema, filters, or dual-write start times differ.

### 9.2. Safe Cutover Procedure

1. **Inventory:** document inputs, processors, tags/fields, legacy outputs, databases/buckets, tokens, and endpoints.
2. **Provision new target:** create database, scoped write token, and endpoint/TLS for InfluxDB 3.
3. **Add new output in canary:** limit initially to one host group or metric subset.
4. **Reconcile:** compare start/end times, point counts by measurement, tags, aggregate values, and ingest lag.
5. **Expand dual-write:** monitor errors per output and confirm backlogs drain.
6. **Switch readers/dashboards/alerts:** update queries for the target engine rather than just changing writer URLs.
7. **Retire legacy output:** only after a sufficient reconciliation window and a documented rollback plan.

Do not delete legacy buckets/databases immediately after the new output begins receiving data. Keep them long enough to catch discrepancies in retention, field types, timestamps, or tag mappings.

### 9.3. Temporarily Retaining Legacy Configs

If Telegraf cannot yet upgrade to 1.38, use v2 or v1 compatibility plugins for InfluxDB 3 Core/Enterprise when enabled:

- V2 plugin: `organization=""`, `bucket` set to database name, v3 token.
- V1 plugin: `database`, `skip_database_creation=true`, `password` set to v3 token; `username` has no effect.

This is a **migration bridge**, not a reason to keep legacy configs indefinitely once the native plugin is available and recommended. After upgrading Telegraf, inspect the v3 plugin via `--usage influxdb_v3` and migrate collector groups incrementally.

## 10. Diagnosing Output Errors by Symptom

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `undefined plugin: influxdb_v3` or plugin missing | Telegraf older than 1.38 or binary lacks plugin | Run `telegraf version`/`--usage`; upgrade or use supported compatibility API |
| Connection refused to 8086/8181 | Wrong port, service stopped, or wrong container network | Verify endpoint per product; Core is typically 8181, OSS 1.x/2.x typically 8086 |
| HTTP 401 | Wrong token/password or rejected by server | Issue/supply correct credential type, check env var and endpoint |
| HTTP 403 | Valid credential lacking write permission | Grant write access on target database/bucket; do not swap in unrestricted admin tokens |
| Database/bucket not found | Wrong storage mapping or unprovisioned target | V1/3: verify database; v2/Cloud TSM: verify organization and bucket |
| InfluxDB 3 v2 compatibility complains about org | Passing a real 2.x organization to Core compatibility API | Set `organization=""`, `bucket` equal to database name |
| InfluxDB 3 v1 compatibility fails creating database | Plugin tries creating resources via v1 endpoint | Set `skip_database_creation=true` and create database with v3 tooling |
| Data lands in wrong target | Wrong URL, database/bucket, `database_tag`/`bucket_tag` | Check routing tag values and fallback defaults |
| Output logs no errors yet queries return empty | Querying wrong engine, measurement, time range, or retention | Query the right target and window; check write logs and database |
| TLS certificate errors | Missing CA, hostname mismatch, or expired cert | Configure CA/client cert and hostname; never disable verification in production |
| One output receives data, the other does not | Independent dual-write, different tokens/endpoints/filters | Inspect each output alias, buffer, logs, and filters |

### Separating Config Errors from Source Errors

If `--test` produces zero metrics, investigate inputs, OS permissions, plugins, and source data. If `--test` prints metrics yet `--once` fails, investigate output, URL, token, database/bucket, TLS, and HTTP responses. If `--once` succeeds yet dashboards remain empty, check the query engine, retention, timestamps, and schema on the read path.

## 11. Scenario Exercises for Choosing Outputs

### Scenario A — InfluxDB OSS 1.8, Older Telegraf

An InfluxDB 1.8 server uses database `server_metrics` with Basic Auth enabled. Telegraf needs to send CPU metrics over HTTP.

**Choice:** `outputs.influxdb`. Point `urls` to port 8086, set `database` to `server_metrics`, and supply `username`/`password` for a write-authorized user. Do not use `organization`/`bucket`, as those belong to v2 configs.

### Scenario B — InfluxDB OSS 2.7

Server 2.7 has organization `platform`, bucket `infra`, and an API token scoped to bucket writes.

**Choice:** `outputs.influxdb_v2` with `organization="platform"`, `bucket="infra"`, and token. Do not pick `outputs.influxdb_v3` merely because the Telegraf binary is new enough; native v3 targets InfluxDB 3 servers.

### Scenario C — InfluxDB 3 Core, Telegraf 1.38

Core runs on port 8181, database `infra` is created, and a database token is issued.

**Preferred choice:** `outputs.influxdb_v3` with `database="infra"`. This uses the native write API. If retaining an older v2 config, `outputs.influxdb_v2` works only with an empty organization and `bucket` set to the database name.

### Scenario D — InfluxDB 3 Core, Telegraf 1.34

The collector cannot upgrade in this change window yet must keep writing to Core.

**Temporary choice:** `outputs.influxdb_v2` over the v2 compatibility API, setting `organization=""`, `bucket` to the database name, and supplying the Core token. Schedule a Telegraf upgrade to switch to native v3 after testing.

### Scenario E — InfluxDB Cloud Serverless

A Cloud Serverless account has bucket `sensors` and a write API token. An old config has `organization="my-org"`.

**Choice:** `outputs.influxdb_v2` per Cloud Serverless docs; use the regional URL, `organization=""`, `bucket="sensors"`, and the write token. Standard 2.x org configs do not apply to this service's compatibility API.

### Scenario F — InfluxDB 3 Cloud Dedicated

Telegraf needs to write to database `production` on a Dedicated cluster.

**Choice:** per Cloud Dedicated docs, use `outputs.influxdb_v2`, the cluster URL, `organization=""`, `bucket="production"`, and a database token. Never assume `localhost:8181` or the Admin UI URL is the write endpoint.

### Self-Check Questions

**Question 1.** Which plugin introduced in Telegraf 1.38.0 writes natively to InfluxDB 3 Core/Enterprise?  
**Answer:** `outputs.influxdb_v3`.

**Question 2.** In `outputs.influxdb_v2` for InfluxDB OSS 2.x, can `organization` and `bucket` be left empty?  
**Answer:** No. Valid target organization, bucket, and a bucket-write token are required.

**Question 3.** When using `outputs.influxdb_v2` to write to InfluxDB 3 Core via compatibility API, how must `organization` be set?  
**Answer:** Empty string `""`; `bucket` carries the Core database name.

**Question 4.** When using `outputs.influxdb` to write to InfluxDB 3 Core via the v1 compatibility API, where does the credential go?  
**Answer:** The token is passed in `password`; `username` is ignored. The database must be pre-created with `skip_database_creation=true`.

**Question 5.** Does `telegraf --test` confirm requests to InfluxDB succeeded?  
**Answer:** No. `--test` runs inputs/processors/aggregators without running outputs. Use `--once` to execute a single pass including outputs.

**Question 6.** Can `outputs.influxdb_v3` be assumed for every InfluxDB 3 Cloud product?  
**Answer:** No, do not assume that. Check each service's documentation; Cloud Serverless and Cloud Dedicated currently specify the v2 compatibility plugin.

**Question 7.** Two outputs are configured for dual-write. If the legacy output succeeds while the new output fails, does Telegraf roll back the legacy write?  
**Answer:** No. Outputs have separate buffers and state; monitor, retry, and reconcile each independently.

## 12. Pre-Deployment Collector Checklist

- [ ] Identified the exact target product: InfluxDB 1.x, 2.x, Cloud TSM, 3 Core/Enterprise, Cloud Serverless, or Cloud Dedicated.
- [ ] Checked Telegraf version and plugin presence via `telegraf version`/`telegraf --usage`.
- [ ] Selected output matching the supported write API rather than guessing by server version name alone.
- [ ] URL points to the write endpoint and right port/region/cluster, not the management UI.
- [ ] Database, organization, bucket, and retention policy mappings match the target version/service.
- [ ] Token/password has least-privilege write scope and is stored in a secret store or environment variable.
- [ ] TLS CA, hostname, and client certificates verified; certificate verification not disabled in production.
- [ ] Inputs emit accurate metrics under `--test`; outputs verified via `--once` and target queries.
- [ ] Reviewed logs, HTTP responses, buffers, and dropped/rejected metrics.
- [ ] If dual-writing, reconciled both destinations and documented rollback before retiring the old output.

## 13. Key Takeaways

1. **InfluxDB 1.x:** use `outputs.influxdb` with database and Basic Auth as needed; prefer HTTP over UDP when write confirmation matters.
2. **InfluxDB 2.x / Cloud TSM:** use `outputs.influxdb_v2` with real organization, bucket, and API token.
3. **InfluxDB 3 Core/Enterprise:** Telegraf 1.38+ uses native `outputs.influxdb_v3`; v1/v2 plugins remain usable via compatibility APIs with dedicated mappings/auth.
4. **Cloud Serverless / Dedicated:** follow service docs; Telegraf guidance currently uses `outputs.influxdb_v2` with empty organization and `bucket` mapped to the service's bucket/database.
5. **Verify at the right layer:** `--test` validates inputs; `--once` validates outputs; querying the target confirms points actually landed.
6. **Migrate with reconciliation:** dual-writes are non-atomic; monitor each output separately, keep timestamps deterministic, and cut over only after verification.

### Official References

1. [Telegraf — InfluxDB v1.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb/): HTTP/UDP URLs, database, retention policy, Basic Auth, and database tag.
2. [Telegraf — InfluxDB v2.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): token, organization, bucket, bucket tag, and HTTP options.
3. [Telegraf — InfluxDB v3.x output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): plugin since 1.38.0, native API, database, sync, TLS, and encoding.
4. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): choosing native v3 or v1/v2 compatibility.
5. [InfluxDB 3 Core — Use Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): version requirements and connection examples.
6. [InfluxDB Cloud (TSM) — Use Telegraf](https://docs.influxdata.com/influxdb/cloud/write-data/no-code/use-telegraf/): v2 output for Cloud TSM.
7. [InfluxDB Cloud Serverless — Configure Telegraf](https://docs.influxdata.com/influxdb3/cloud-serverless/write-data/use-telegraf/configure/): regional URL, token, empty organization, and bucket.
8. [InfluxDB Cloud Dedicated — Configure Telegraf](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/use-telegraf/configure/): v2 output, cluster URL, empty organization, and database.
9. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): multiple outputs, filters, buffers, and write-error behavior.
10. [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/): `--test`, `--once`, input/output filters.
11. [Telegraf — Troubleshoot](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): inspecting inputs, outputs, logs, and connection errors.

**Conclusion:** Choose a Telegraf output based on the **actual write API of the target product**. Plugin names are only the starting point; URL, storage target mapping, token, and compatibility settings determine whether metrics land in the right database/bucket. Once configured, verify with a live test write and target readback before wide rollout.
