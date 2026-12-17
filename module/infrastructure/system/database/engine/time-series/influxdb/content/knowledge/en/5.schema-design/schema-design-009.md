# Separating Data by Customer, Environment, and Access Scope

> **Chapter:** Schema Design · **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson targets systems storing **metrics, sensors, and events** in InfluxDB: choosing data boundaries for customers (tenants), environments (dev/staging/prod), read/write permissions, retention, and collection tools. Hands-on labs run on **InfluxDB OSS 1.8.x** with InfluxQL and HTTP API v1; sections on InfluxDB 2.x/3.x describe mechanisms and items to verify per product. Never apply 1.x commands verbatim to 2.x buckets or 3.x SQL.

## 1. Problem: One InfluxDB, Multiple Data Groups

Suppose an IoT platform serves two customers, **Acme** and **Beta**. Each customer has production systems and testing environments. Telegraf or applications send sensor temperatures, CPU/RAM, HTTP request counts, and disconnect events. An operations team views all services; Acme engineers may only view Acme data; a Beta ingestion service may only write Beta data.

Three requirements must stay clearly separated:

1. **Customer (tenant):** Acme's data must never be exposed to or modified by Beta's identities.
2. **Environment:** dev/staging can generate test data, malformed schemas, high traffic, or heavy queries; it must never threaten prod. Viewing prod also requires narrower access than viewing dev.
3. **Access scope:** who/what can **write**, **read**, or **administer**, and at which level (database, bucket, or instance) per **InfluxDB version and edition**.

These boundaries are related but not identical. Setting `tenant_id=acme` as a tag helps filter results; it **does not create access control**. Setting `environment=prod` in a tag lets dashboards group data; it **does not isolate resources** or stop someone with read permission on the measurement from seeing prod data.

### 1.1. Objectives

After this lesson, you will be able to:

- Distinguish **logical grouping for queries** from **real security boundaries** and **operational/resource boundaries**.
- Choose among **shared measurement + tenant tag**, **separate databases/buckets**, or **separate instances** based on trust level, permissions, and scale.
- Design measurements, tags, and fields without causing runaway cardinality or leaking information through schemas.
- Practice creating databases per tenant/environment and granting scoped **READ/WRITE** permissions in InfluxDB OSS 1.x.
- Configure Telegraf ingestion, dashboards, and alerting to reduce cross-tenant read/write risks.
- Plan retention, backups, monitoring, and tenant migration as isolation requirements grow.

## 2. Three Types of Boundaries to Evaluate

### 2.1. Data and Permission Boundaries

**Tenant** is the entity owning a dataset—for instance, a company using a SaaS service. A tenant can own multiple sites, devices, applications, and environments. A user may be granted access to one tenant, multiple tenants, or only an approved summary dashboard.

**Environment** represents deployment lifecycle stages such as `dev`, `staging`, and `prod`. Dev and prod data for the **same tenant** still need separate permissions: developers may write to dev but must not write to prod; a staging bot must not accidentally write to prod due to a misconfiguration.

**Identity** at the infrastructure layer can be a user, service account, Telegraf collector, Grafana datasource, or ETL job. Each identity needs **least-privilege** permissions for its task, credential expiration/rotation, and a revocation path if a device is compromised.

### 2.2. Grouping for Queries Differs from Access Limits

A shared dataset might have line protocol like:

```text
room_temp,tenant_id=acme,environment=prod,site=hcm,device=thermo-01 celsius=29.1 1735689600000000000
room_temp,tenant_id=beta,environment=prod,site=hn,device=thermo-11 celsius=30.4 1735689600000000000
```

On InfluxDB 1.x, the query:

```sql
SELECT LAST("celsius")
  FROM "room_temp"
  WHERE "tenant_id" = 'acme' AND "environment" = 'prod'
  GROUP BY "device"
```

returns Acme data **if the application always appends that filter**. Yet if the querying identity holds `READ` permission on the database containing both tenants, they can also run `SELECT * FROM "room_temp"`, alter the filter, query `SHOW TAG VALUES`, or use another dashboard to view Beta. **A `WHERE` clause is a query filter, not a tag-level authorization policy.**

Consequence: if customers hold direct credentials/tokens to InfluxDB or can submit arbitrary queries, never rely on a shared database + tenant tag to guarantee they only see their own tenant, unless an **independent access-control layer** enforces policy and cannot be bypassed by users. In InfluxDB OSS 1.x, built-in permissions **do not** restrict `READ`/`WRITE` by tag, measurement, or retention policy (RP).

### 2.3. Separating Data Does Not Guarantee Resource Isolation

Creating multiple databases/buckets on **the same instance** separates permissions and data management, yet tenants still share CPU, RAM, disk I/O, storage capacity, connections, and engine quotas. One tenant generating excessive series or running heavy queries can degrade other tenants. If separate SLAs, strict isolation regulations, or large noisy-neighbor tenants apply, evaluate **separate instances/clusters/infrastructure accounts/projects** rather than merely renaming databases.

```mermaid
flowchart TD
    A["Data sources: Acme / Beta"] --> B{"Need direct access per tenant?"}
    B -->|No; trusted internal pipeline| C["Shared storage + tenant tag may suffice"]
    B -->|Yes| D{"Do databases/buckets enforce per-tenant permissions?"}
    D -->|Yes; isolation level sufficient| E["Separate databases/buckets per tenant and environment"]
    D -->|No; or strong isolation required| F["Separate instance/deployment or mandatory enforcing gateway"]
    C --> G["App enforces scope + tests against cross-tenant queries"]
    E --> H["Identities/tokens scoped to permitted data"]
    F --> I["Isolated resources and operational lifecycles"]
```

## 3. Data Organization Options

### 3.1. Selection Matrix

| Option | Example | Pros | Limits / Risks | Best Fit |
|---|---|---|---|---|
| **One database, one measurement, `tenant_id`/`environment` tags** | `telemetry.room_temp`, tag `tenant_id=acme` | Easy cross-tenant queries, fewer admin objects | No tag ACLs in OSS 1.x; DB permissions can read/write all tenants; shared retention/resources | Purely internal data or behind a scope-enforcing gateway |
| **Multiple retention policies in the same 1.x database** | `telemetry.raw_7d`, `telemetry.rollup_90d` | Separates **retention periods** and resolutions | RPs are **not** permission boundaries in OSS 1.x; DB users can access all RPs | Raw/rollup tiers sharing the same access scope |
| **Separate database per tenant and environment in 1.x** | `tenant_acme_prod`, `tenant_acme_dev`, `tenant_beta_prod` | `GRANT READ/WRITE` per database; easy per-DB RPs | Still shares instance resources; more DBs, users, CQs, backups, and configs to manage | Tenants needing direct credentials at manageable admin scale |
| **Separate bucket per tenant/environment in 2.x** | `tenant_acme_prod`, `tenant_beta_prod` | Bucket-scoped authorizations per permissions/deployment; retention per bucket | Buckets on one instance still share resources; token/org permissions must be exact | Systems built on 2.x org/bucket/token model |
| **Dedicated instance/deployment** | Dedicated InfluxDB for large or sensitive prod tenant | Isolates resources, operations, credentials, and lifecycle | Higher cost; more environments to monitor and upgrade | High SLAs, sensitive data, compliance mandates, or noisy workloads |

**Rule of thumb:** Pick boundaries according to **enforced permissions**, then weigh retention, schema, operations, and cost. Never use a retention policy as an access lock or treat a tag as a tenant database.

### 3.2. Recommended Model for the Two-Tenant Example

In InfluxDB 1.x, an illustrative layout:

```text
InfluxDB instance (dev/lab)
├── tenant_acme_prod
│   ├── raw_14d          (default)
│   └── hourly_180d
├── tenant_acme_dev
│   └── raw_2d           (default)
└── tenant_beta_prod
    ├── raw_14d          (default)
    └── hourly_180d
```

Inside each database:

- Measurements `cpu`, `room_temp`, `http_requests`, and `operation_event` keep **stable names** across tenants. Every DB follows the same schema contract so dashboard templates can be reused without mixing data.
- Tags capture **observation dimensions**: `host`, `site`, `device`, `service`, `region`; fields hold **values**: `usage_percent`, `temperature_c`, `requests_total`, `succeeded`.
- `tenant_id` and `environment` can still be included to aid exports or diagnostics, yet **must not** replace database boundaries or be trusted as the producer's auth proof.
- `raw_14d` and `hourly_180d` reflect raw vs. aggregated retention inside that tenant's database. Creating the target RP does not automatically configure downsampling CQs; a separate rollup query/pipeline is required.

Tenant names in database identifiers should be normalized technical codes without emails, phone numbers, usernames, tokens, sensitive data, or raw request strings. Use a registry/allowlist mapping tenant IDs to provisioned databases; **never** interpolate an `X-Tenant-ID` header directly into admin/query commands.

### 3.3. Environment Separation: Permissions Matter More Than Name Suffixes

Putting `dev` and `prod` in separate databases allows separate writers. However, if the same admin account or shared writer secret is deployed to every collector, `_prod` in the name still fails to block accidental writes. Deployment pipelines must bind **endpoint, database/bucket, RP, credential, and environment** as an auditable configuration; dev credentials **must lack write access** to prod.

Some teams deploy **separate dev and prod instances** to isolate resources and blast radius, then split tenants inside each instance. That operational boundary complements database/bucket separation.

## 4. Designing Schemas Within Each Tenant

### 4.1. Choosing Measurements, Tags, and Fields

Sample data from two Acme sites:

```text
room_temp,site=hcm,device=t-01 temperature_c=28.7,battery_pct=87i
room_temp,site=hn,device=t-02 temperature_c=26.4,battery_pct=93i
http_requests,service=checkout,instance=api-01 requests_total=1200i
operation_event,kind=deploy,service=checkout succeeded=true,release="2026.12-a"
```

In InfluxDB 1.x line protocol, omitting the timestamp makes the server assign ingestion time; numeric timestamps default to Unix **nanoseconds** unless HTTP `precision` specifies otherwise. `temperature_c` is float, `battery_pct` and `requests_total` with suffix `i` are integers, `succeeded` is boolean, and double-quoted `release` is a string.

These examples carry distinct semantics: temperature is a gauge; `requests_total` is a **cumulative counter** needing delta/rate for new requests; `operation_event` is a discrete occurrence. Isolating tenants does not eliminate the need to distinguish data types, field types, and timestamps.

**Cardinality note:** In InfluxDB 1.x, measurement + tag set creates indexed series. Adding `tenant_id` in a shared database multiplies total tag combinations by tenants × hosts/devices × routes/status × other dimensions. Conversely, splitting into separate databases does not make data or series vanish; it separates namespaces and permission boundaries. Avoid tags like `request_id`, per-event UUIDs, or URLs with dynamic IDs; unique identifiers belong in fields, logs/traces, or specialized stores.

### 4.2. Avoid Creating Measurements per Tenant/Device

Do not auto-generate `cpu_acme`, `cpu_beta`, or `cpu_device_123456` when sources share the same metric type. With separate databases, every tenant's CPU measurement can still be named `cpu`; in an internal shared database, keep one `cpu` measurement and put reasonable-cardinality attributes in tags.

| Naming Style | Assessment | Rationale |
|---|---|---|
| `tenant_acme_prod.cpu` (database + measurement) | Fits database-level isolation in 1.x | Permission boundary at database, stable measurement name |
| `telemetry.cpu` with tag `tenant_id=acme` | Fits internal data or gateway-enforced scope | Easy shared queries, but no tag-level ACL in 1.x |
| `telemetry.cpu_acme_prod` and `telemetry.cpu_beta_prod` | Do not use for security | Users with `READ` on `telemetry` still see both measurements |
| `telemetry.raw_acme`, `telemetry.raw_beta` as two RPs | Does not solve access control | RPs inside the same database are not ACL boundaries |

If operations needs cross-tenant aggregates (active device counts, platform throughput), run an **authorized** internal pipeline reading source data and writing to a **dedicated summary measurement/bucket** with anonymized or purpose-scoped data. Never grant a tenant account read access across every database just to display aggregate KPIs.

## 5. Access-Control Models by InfluxDB Version

### 5.1. InfluxDB OSS 1.x: Database-Level Permissions

Key access-control commands in InfluxDB OSS 1.x:

```sql
CREATE USER "acme_prod_reader" WITH PASSWORD 'REPLACE_WITH_SECURE_PASSWORD'
GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"

CREATE USER "acme_prod_writer" WITH PASSWORD 'REPLACE_WITH_ANOTHER_SECURE_PASSWORD'
GRANT WRITE ON "tenant_acme_prod" TO "acme_prod_writer"

SHOW USERS
SHOW GRANTS FOR "acme_prod_reader"
SHOW GRANTS FOR "acme_prod_writer"
```

The `REPLACE_WITH_...` strings are **placeholders that must be replaced with unique secrets**, never used verbatim in live systems. Creating users/`GRANT` requires appropriate admin privileges. These commands are used in the Lab in Section 6.

| Identity | Scope to Grant | Must Not Have |
|---|---|---|
| `acme_prod_reader` | `READ` on `tenant_acme_prod` | `WRITE` or read access on `tenant_beta_prod` |
| `acme_prod_writer` | `WRITE` on `tenant_acme_prod` | Write access on `tenant_beta_prod`/`tenant_acme_dev` |
| `acme_dev_writer` | `WRITE` on `tenant_acme_dev` | Write access on `tenant_acme_prod` |
| `beta_prod_reader` | `READ` on `tenant_beta_prod` | Read access on Acme data |
| Operations admin | Managed via separate admin workflow | Never used as the default credential for agents/dashboards |

**Important limit:** User permissions in OSS 1.x are `READ`, `WRITE`, or `ALL` **on a database**; there is no `GRANT READ ON "db"."rp"."measurement"` or `GRANT ... WHERE tenant_id='acme'` to restrict down to an RP, measurement, field, or tag. A user with `READ` on `tenant_acme_prod` can read both raw and rollup RPs and all measurements in that DB. Restricting down to individual measurements requires splitting databases or introducing an enforcing, auditable, non-bypassable access layer.

**Enable authentication:** `CREATE USER` and `GRANT` do nothing if InfluxDB 1.x HTTP authentication remains disabled. On OSS 1.x, `auth-enabled = true` under `[http]` must be enabled per docs and the server restarted/configured properly. Before enabling it on an existing environment, create and verify an admin account, recovery path, and impact on agents/query clients. With auth off, "isolation tests" using two users prove nothing about permissions.

### 5.2. InfluxDB 2.x: Organization, Bucket, and Token

In InfluxDB 2.x, governance units are **organization**, **bucket** (with retention), and **API token/authorization** with granted permission scopes. Separating `tenant_acme_prod` and `tenant_beta_prod` into two buckets allows issuing tokens with **read/write access restricted to the chosen bucket**, provided authorizations strictly match requirements and all-access tokens are avoided.

Logical example (**not 1.x CLI commands**):

```text
Organization: ops-platform
  Bucket: tenant_acme_prod  → token A-read  (read bucket A)
                            → token A-write (write bucket A)
  Bucket: tenant_beta_prod  → token B-read  (read bucket B)
                            → token B-write (write bucket B)
```

A Flux query (when the deployed InfluxDB 2.x supports Flux) reads only from the specified bucket:

```flux
from(bucket: "tenant_acme_prod")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "room_temp" and r._field == "temperature_c")
  |> group(columns: ["device"])
  |> last()
```

Specifying the bucket name in `from` **does not grant access**: the querying token must hold read permission on that bucket. Never ship an organization `all-access` token to browsers, client apps, or per-tenant Telegraf instances. Do not assume two organizations sharing an instance automatically isolate CPU/disk or satisfy infrastructure isolation mandates.

### 5.3. InfluxDB 3.x: Check Edition and Available Permission Granularity

InfluxDB 3.x uses **databases, tables**, and 3.x-native APIs/queries; it supports SQL/InfluxQL, while authentication/authorization models **depend on Core, Enterprise, Cloud, and release version**. Do not carry 1.x `CREATE USER`/`GRANT READ ON` or 2.x per-bucket tokens blindly to 3.x.

For a specific 3.x deployment, before treating a database as a tenant boundary, verify in docs and live config:

- Can tokens/identities in this edition be **restricted to read/write per database**? Are admin privileges separated from data read access?
- Can one token access another database on the same instance? Which APIs inspect and revoke tokens?
- Do database/table listings, system metadata queries, catalog endpoints, and write endpoints obey the same scope?
- What database/table/tag/column limits, quotas, or resource isolation exist, and do sensitive tenants require dedicated instances?

If required permission boundaries cannot be verified, the safer architecture is **placing queries/ingestion behind a gateway enforcing identity and scope**, or isolating instances/deployments. `WHERE tenant_id = ...` in SQL remains only a filter, not an ACL.

## 6. InfluxDB OSS 1.8.x Lab: Separating Three Data Spaces

**Prerequisites:** A lab host running InfluxDB OSS 1.8.x on `localhost:8086` and the 1.x `influx` CLI. Practice on a **test instance** without these databases/users already present. `CREATE DATABASE`, `CREATE RETENTION POLICY`, `CREATE USER`, and `GRANT` require appropriate admin permissions. Remote testing requires authentication enabled; run on a test environment because enabling auth affects access for existing clients.

Do not use real production data or real passwords in the lab. `INSERT` examples **omit timestamps** so the server assigns current time, keeping samples inside the 14-day RP regardless of when you run the lab.

### 6.1. Create Databases by Tenant and Environment

Open the CLI from your shell:

```bash
influx -precision rfc3339
```

At the `>` prompt, **enter each statement on its own line** without combining commands using `;`:

```sql
CREATE DATABASE "tenant_acme_prod"
CREATE DATABASE "tenant_acme_dev"
CREATE DATABASE "tenant_beta_prod"

CREATE RETENTION POLICY "raw_14d" ON "tenant_acme_prod" DURATION 14d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "hourly_180d" ON "tenant_acme_prod" DURATION 180d REPLICATION 1
CREATE RETENTION POLICY "raw_2d" ON "tenant_acme_dev" DURATION 2d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "raw_14d" ON "tenant_beta_prod" DURATION 14d REPLICATION 1 DEFAULT
CREATE RETENTION POLICY "hourly_180d" ON "tenant_beta_prod" DURATION 180d REPLICATION 1

SHOW DATABASES
SHOW RETENTION POLICIES ON "tenant_acme_prod"
SHOW RETENTION POLICIES ON "tenant_acme_dev"
SHOW RETENTION POLICIES ON "tenant_beta_prod"
```

In a typical OSS 1.x setup, `CREATE DATABASE` also creates an infinite `autogen` RP. We set finite RPs as `DEFAULT` so writes omitting an RP automatically go to the new retention tier. **Changing the default RP does not move data already in `autogen`.** `hourly_180d` is intended for aggregated data; **it holds no data yet and does not auto-downsample** without configuring a continuous query or external pipeline.

### 6.2. Write the Same Schema into Two Databases

To avoid writing to the wrong target, switch databases with `USE` before each group:

```sql
USE "tenant_acme_prod"
INSERT node_load,host=edge-01,service=checkout used_pct=54.2
INSERT room_temp,device=t-01,site=hcm celsius=29.1

USE "tenant_beta_prod"
INSERT node_load,host=edge-01,service=checkout used_pct=67.8
INSERT room_temp,device=t-01,site=hn celsius=31.2

USE "tenant_acme_dev"
INSERT node_load,host=edge-01,service=checkout used_pct=12.5
```

Here, the **exact same measurement and tag set** can exist in multiple databases without merging into one point: databases/RPs are independent namespaces. `node_load.used_pct` is a percentage gauge; if a `requests_total` counter is added later, never run `MEAN(requests_total)` pretending it is requests/second.

In the CLI, query independently of the active `USE` database via **fully qualified three-part names**:

```sql
SELECT LAST("used_pct") FROM "tenant_acme_prod"."raw_14d"."node_load" WHERE time >= now() - 1h
SELECT LAST("used_pct") FROM "tenant_beta_prod"."raw_14d"."node_load" WHERE time >= now() - 1h
SELECT LAST("used_pct") FROM "tenant_acme_dev"."raw_2d"."node_load" WHERE time >= now() - 1h
```

Expected values are **54.2**, **67.8**, and **12.5**, assuming no other writers target the same measurement in the lab. Sharing a hostname like `edge-01` does not imply shared physical hardware between two customers; in production, source identifiers must be scoped cleanly per tenant namespace.

### 6.3. Create Users Restricted to Reading/Writing One Database

While in the CLI as an admin, replace **placeholder passwords** with strong, distinct secrets managed outside the repo:

```sql
CREATE USER "acme_prod_reader" WITH PASSWORD 'REPLACE_WITH_SECURE_PASSWORD'
CREATE USER "acme_prod_writer" WITH PASSWORD 'REPLACE_WITH_ANOTHER_SECURE_PASSWORD'
CREATE USER "beta_prod_reader" WITH PASSWORD 'REPLACE_WITH_BETA_SECURE_PASSWORD'
CREATE USER "acme_dev_writer" WITH PASSWORD 'REPLACE_WITH_DEV_SECURE_PASSWORD'

GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"
GRANT WRITE ON "tenant_acme_prod" TO "acme_prod_writer"
GRANT READ ON "tenant_beta_prod" TO "beta_prod_reader"
GRANT WRITE ON "tenant_acme_dev" TO "acme_dev_writer"

SHOW GRANTS FOR "acme_prod_reader"
SHOW GRANTS FOR "acme_prod_writer"
SHOW GRANTS FOR "beta_prod_reader"
SHOW GRANTS FOR "acme_dev_writer"
```

Expected output shows **each account holds only a single grant on its assigned database**, with no `ALL` or grants on another tenant's database. When a tenant needs both its own raw and rollup tiers, `READ` on the database covers both RPs. **You cannot grant READ only on `hourly_180d` while denying raw within the same database using InfluxDB OSS 1.x built-in ACLs.** If policy requires that separation, split into another database by access tier or expose an intermediate API/dashboard serving only aggregated data.

### 6.4. Verify Permissions via HTTP API v1

This section is **meaningful only when authentication is enabled and a valid admin exists**; with auth off, results do not reflect `GRANT`s. Using **Bash**, `curl --user 'username'` prompts interactively for the password, keeping passwords out of command history and lesson files:

```bash
# Expected success: reader has permission to read Acme's database.
curl -i -G --user 'acme_prod_reader' \
  --data-urlencode 'db=tenant_acme_prod' \
  --data-urlencode 'q=SELECT LAST("used_pct") FROM "raw_14d"."node_load" WHERE time >= now() - 1h' \
  'http://localhost:8086/query'

# Expected authorization error: same reader cannot read Beta.
curl -i -G --user 'acme_prod_reader' \
  --data-urlencode 'db=tenant_beta_prod' \
  --data-urlencode 'q=SELECT LAST("used_pct") FROM "raw_14d"."node_load" WHERE time >= now() - 1h' \
  'http://localhost:8086/query'
```

The first query should return JSON results; the second must be rejected for **insufficient privileges**, even though measurement/field names match. Exact HTTP status/error body details can vary by config/patch; inspect the error payload rather than hardcoding verbatim strings.

Test writer permissions with a single write:

```bash
curl -i --user 'acme_prod_writer' -XPOST \
  'http://localhost:8086/write?db=tenant_acme_prod&rp=raw_14d' \
  --data-binary 'node_load,host=edge-02,service=checkout used_pct=48.0'
```

A successful `/write` v1 request typically returns **HTTP 204 No Content**; switching `db` to `tenant_beta_prod` with the same identity **must be rejected** when authorization is enforced. Thus, protection comes from **scoped credentials and database permissions**, not from client-supplied `service`/`host` tags.

**Lab limitation:** You have not proven CPU/RAM/disk isolation. All three DBs still share one instance. Also avoid running `DROP DATABASE`, `DROP RETENTION POLICY`, or `REVOKE` during practice if there is any risk of hitting another user's environment.

## 7. Telegraf Collection and Protecting the Write Path

### 7.1. One Writer Credential per Tenant and Environment

For InfluxDB 1.x, Telegraf uses `outputs.influxdb`. Example **config for an Acme prod agent**, showing the binding between endpoint, database, RP, and identity:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["https://influxdb.example.internal:8086"]
  database = "tenant_acme_prod"
  retention_policy = "raw_14d"
  username = "acme_prod_writer"
  password = "REPLACE_AT_DEPLOY_TIME"
```

This is an **illustrative config**; never use placeholder passwords in production. Inject secrets via a secret manager/environment variables and mechanisms suited to your Telegraf version; keep secrets out of logs and source control, and enforce TLS off localhost. `urls` must point to your real deployment endpoint, not a demo address.

Telegraf writes host CPU metrics to the right database/RP because the output explicitly targets it. For a Beta agent, deploy a separate configuration with `database = "tenant_beta_prod"` and a **Beta-only writer**. Never share one admin account across all agents: if one agent is compromised, a shared token expands the blast radius.

**Do not trust client-supplied tenant tags:** when receiving telemetry from devices or third parties, determine tenant from the **authenticated identity** and a controlled mapping on the gateway/collector. A malicious client can trivially flip `tenant_id=acme` to `tenant_id=beta`; the real boundary is where authenticated credentials and routing decisions live.

### 7.2. Separating Read and Write Pipelines

```mermaid
flowchart LR
    A["Acme devices / Telegraf"] --> B["Acme prod writer"]
    C["Beta devices / Telegraf"] --> D["Beta prod writer"]
    B --> E["Acme prod database"]
    D --> F["Beta prod database"]
    E --> G["Acme prod reader"]
    F --> H["Beta prod reader"]
    G --> I["Acme dashboard"]
    H --> J["Beta dashboard"]
```

When connecting Grafana/dashboards to InfluxDB:

- Use datasources/credentials with **READ** permission on the exact target database/bucket—never writer or admin tokens.
- Never expose multi-tenant database tokens to browsers, shared URLs, or client-side SDKs.
- If dashboards allow arbitrary InfluxQL/Flux/SQL queries, **credential scope** must be narrow enough that even free-form queries cannot leave the authorized tenant.
- For internal multi-tenant dashboards, test template variables, queries, panels, CSV exports, APIs, and alert notification channels to prevent leaking tenant/device names or cross-tenant data.

In 2.x, Telegraf uses `outputs.influxdb_v2`, configured by token, organization, and bucket—do not merely rename the output plugin while leaving 1.x `database/retention_policy` keys intact. In 3.x, pick the supported output, URL/API, and auth per product/release, and test with a scoped token before rollout.

## 8. Retention, Alerting, Operations, and Cost

### 8.1. Retention Is a Data Policy, Not an ACL Boundary

A tenant may need 14 days of raw CPU, 180 days of hourly rollups, and 365 days of critical incident events. In OSS 1.x, one database can hold multiple RPs, yet any user with `READ` on that database can read **all RPs** inside it. If raw events contain sensitive payloads while rollups can be shared, consider a **separate database for sanitized/anonymized rollups** or an enforcing middleware service. Do not expect adding an RP alone to satisfy security mandates.

Retention does not perform downsampling automatically. You need a continuous query (`CQ`) or processing pipeline to compute and write aggregates into the target RP/bucket. When designing rollups:

- Gauges: retain appropriate min/max/mean so anomalies are not smoothed away, and separate missing data from zero.
- Cumulative counters: compute deltas/rates with reset handling; never use `MEAN(counter_total)` as throughput.
- Events: windowed `COUNT` supports statistics, though per-event payloads and ordering are lost once raw expires.

### 8.2. Dividing Operational Responsibilities

| Item | Per Tenant | Per Environment | Per Instance |
|---|---|---|---|
| Read/write permissions | Dedicated identity, least privilege | Dev writer blocked from prod | Admin separated from applications |
| Retention | Contractual/SLA duration | Dev typically shorter than prod | Total system disk capacity |
| Backup & restore | Clear tenant scope and point-in-time | Test restores in isolated env | Backup schedule, encryption, storage |
| Ingest monitoring | Success/error/lag per tenant | Prod alerts prioritized over dev | Disk, CPU, RAM, queues, shards, and series |
| Cost | Storage/series/queries per tenant | Separate dev/prod baselines | Resource quotas and capacity |
| Alerting | Routed to responsible team | Never page test failures as prod incidents | Monitor data loss and system faults |

**Cardinality and noisy neighbors:** One tenant emitting millions of `request_id` tag values can strain indexes and queries on a shared instance. Monitor series count and write rate per tenant, audit real host/device/route counts, and cap dynamic dimensions at the source. Where OSS 1.x lacks per-tenant quotas meeting your needs, enforce limits at collectors/gateways or provision dedicated instances.

**Backup/restore:** Infrastructure-level backups may contain data for many tenants simultaneously. Exporting, copying, restoring Tenant A to staging, or sharing dumps with support must obey access and secrecy controls equivalent to production. Test per-tenant restores to verify no cross-tenant data leakage. Retention **does not replace backups**, and backups **do not replace** contractual data deletion/retention policies.

### 8.3. Alerts Must Bind to the Right Subject and Delivery Scope

Sensor fault query example:

```sql
SELECT LAST("temperature_c")
  FROM "room_temp"
  WHERE time >= now() - 10m
  GROUP BY "site", "device"
```

This query only inspects recent values in the selected database; the alerting engine must:

1. Execute with credentials authorized to read **only the target tenant/environment** or via an authorized alerting service.
2. Check **data freshness** and sample sufficiency rather than assuming "zero points" means healthy.
3. Route notifications to the right recipients without leaking site/host names, dashboard links, logs, or payloads from other tenants.
4. Separate prod and dev alert rules and channels; validate with simulated data before enabling production paging.

Tools such as Kapacitor, Chronograf, or Grafana can provide alerting depending on version and stack. An InfluxQL `SELECT` itself neither sends emails nor enforces notification permissions.

## 9. When Should Isolation Be Upgraded?

Minimizing administrative objects when small makes sense, yet know the **signals to upgrade isolation**:

- **From shared DB + tag to separate DBs/buckets:** users or devices need direct query credentials; per-tenant retention/deletion rules differ; risk of missing a tenant filter becomes unacceptable.
- **From separate DBs/buckets to separate instances:** one tenant's writes, queries, or cardinality grow disproportionately; independent backups/restores, maintenance windows, or strict resource/compliance isolation are required.
- **From shared writer to per-source writer:** need to revoke one device/tenant without disrupting others; need write auditing and narrower credential blast radius.

### 9.1. Safe Tenant Migration Plan

Suppose Acme and Beta share `telemetry` with a `tenant_id` tag, and you want to move Acme to `tenant_acme_prod`:

1. **Inventory everything:** measurements, fields/tags, timestamp precision, RPs, CQs, dashboards, alerts, tokens, Telegraf sources, and effective retention.
2. **Provision the target** with RPs/buckets, schema contract, credentials, and backups; verify Acme credentials **cannot read or write Beta**.
3. **Scoped backfill:** copy only Acme points from a trusted source, verify tenant filters, and reconcile by time range/measurement; in InfluxQL 1.x, `SELECT ... INTO` can copy within an instance while preserving tags via `GROUP BY *` where suitable—chunk time windows to avoid overload and handle schema differences.
4. **Cut over ingestion:** update routing/credentials per producer; avoid uncontrolled double-writes or dropped points at cutover. Monitor source/target metrics, latency, and timestamp duplicates.
5. **Switch queries/dashboards:** update tenant-specific datasources, alerts, and user permissions; verify cross-tenant queries are denied.
6. **Revoke legacy access:** after validating read/write behavior, remove broad credentials and retire legacy source data per approved retention/deletion rules.

On a shared database, **merely changing a tag** does not move data into a new security boundary. Even with separate databases, if tokens still hold `ALL` across all databases, permission migration is **incomplete**. Every change affecting production data requires a rollback and recovery plan.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| "Tag `tenant_id` is enough to block cross-tenant access" | Tags are query dimensions; broad credentials can drop the filter | Separate DBs/buckets with scoped permissions or an enforcing gateway |
| "RPs `raw_a` and `raw_b` are separate permission domains" | OSS 1.x grants permissions per database across all RPs | Separate databases when access rights differ |
| "Using measurements `cpu_acme`/`cpu_beta` isolates tenants" | Any user with `READ` on the DB sees both measurements | Use separate databases or an appropriate isolation layer |
| "One admin token across all Telegraf agents is convenient" | One leaked secret exposes writes/reads across all tenants | Dedicated service accounts with `WRITE` only on target |
| "`_prod` in the DB name keeps things safe" | The same credential can still hold dev and prod access | Separate credentials and test denied access explicitly |
| "Separate buckets means separate CPU/disk" | Multiple buckets on one instance share hardware resources | Add quotas/gateway or dedicated instances when needed |
| "Putting `WHERE tenant_id` in the dashboard makes it secure" | Users can edit queries, export data, or call the API directly | Scoped datasources/tokens and test every query path |
| "Reading raw means reading rollup is fine anyway, since it's a different RP" | 1.x DB permissions do not restrict by RP | Separate data tiers requiring different permissions into different DBs |
| "Dropping `tenant_id` from isolated DBs means no registry is needed" | Easy to misroute writes, backups, or migrations | Maintain a tenant → database, owner, credential, and policy registry |
| "No error metrics means the tenant is healthy" | Collector, token, or ingest pipeline may be completely down | Heartbeats, missing-data alerts, per-tenant write success/lag |

## 11. Practice Exercises and Suggested Answers

### Exercise 1 — Choosing the Right Boundary

A system has 8 tenants. All data is accessed **only through an internal backend**, which authenticates the tenant and injects query filters. Six months later, two customers ask for **direct InfluxDB credentials** for their BI tools. Is a shared DB + `tenant_id` still an adequate permission boundary in InfluxDB OSS 1.x?

**Answer:** No, if customers can run arbitrary InfluxQL directly using a `READ` credential on the shared DB: they can omit `WHERE tenant_id` and read other tenants. You need separate DBs with `GRANT READ` per database, or an intermediate gateway that enforces scope and cannot be bypassed. The backend that strictly controls queries can continue using the shared DB for internal tasks if risks remain managed.

### Exercise 2 — Designing a Permission Matrix

You have three spaces: `tenant_acme_prod`, `tenant_acme_dev`, `tenant_beta_prod`. Grant access for: (a) read-only Acme prod dashboard; (b) write-only Acme dev collector; (c) read-only Beta prod dashboard.

**Illustrative answer for pre-created 1.x users:**

```sql
GRANT READ ON "tenant_acme_prod" TO "acme_prod_reader"
GRANT WRITE ON "tenant_acme_dev" TO "acme_dev_writer"
GRANT READ ON "tenant_beta_prod" TO "beta_prod_reader"
```

None of these identities receives grants on any other DB. With auth enabled, intentionally attempt cross-database reads/writes and verify **authorization denied**.

### Exercise 3 — How Retention Differs from Access Control

Acme wants 14-day raw metrics and 180-day hourly rollups; an external support team should see only rollups. Should you put `raw_14d` and `hourly_180d` in **the same DB** and grant `READ` to the support team?

**Answer:** No, if you rely on OSS 1.x built-in permissions to block support from reading raw. `READ` on the database covers both RPs. Write sanitized rollups to a separate database where the support reader only has permissions on that DB, or expose an intermediate API serving aggregated data without broad InfluxDB access.

### Exercise 4 — Estimating Cardinality and Where to Limit

Each tenant has 100 devices, each emitting 5 measurements; there are 40 tenants. Assuming one series per device per measurement with unchanging tags, **roughly** how many series is that? What happens if you add a `request_id` tag with 10,000 new values **per device/measurement**?

**Answer:** Initial estimate is `40 × 100 × 5 = 20,000 series` under simplified assumptions. If each baseline series receives 10,000 distinct request IDs and all combinations are written, combinations can reach `20,000 × 10,000 = 200 million series`. This is a logical series estimate, not an exact RAM forecast. Avoid request ID tags—move IDs to fields/logs/traces, and enforce cardinality and ingest limits before a tenant degrades the shared instance.

### Exercise 5 — Diagnosing a Cross-Tenant Access Incident

Grafana has two dashboards, Acme and Beta, yet both share datasource `influx_admin`. Acme queries include `WHERE "tenant_id"='acme'` and Beta uses `WHERE "tenant_id"='beta'`. A user with panel edit rights in Acme saw Beta's data. List three immediate actions and long-term architectural changes.

**Suggested answer:** (1) Immediately revoke arbitrary query/edit permissions and overly broad credentials; (2) assess exposure scope and audit query/export logs; (3) replace the datasource with a narrowly scoped reader and audit all panels/exports/APIs. Long-term: separate DBs/buckets with scoped credentials, standardized dashboard templates, automated cross-tenant access-denied tests, and centralized secret/role management. Never rely on locking template variables in the UI alone: datasource permissions must still be enforced server-side.

## 12. Key Takeaways and Official References

- **A tenant tag is a data-model dimension; a database, bucket, token, or instance is what creates real permission boundaries depending on version.** Never treat `WHERE` as an ACL.
- **InfluxDB OSS 1.x grants `READ/WRITE/ALL` per database**, not per RP, measurement, or tag. RPs govern retention and storage layout, not access separation.
- **InfluxDB 2.x uses org/bucket/token**; issue narrow bucket-scoped tokens and verify config. **InfluxDB 3.x requires checking edition/release docs** to confirm whether database permissions and APIs enforce your requirements.
- **Prod and dev environments need separate credentials and policies**, and may require dedicated instances to isolate load and operational blast radius.
- **Telegraf, Grafana, and backends** must use task-scoped identities, routing tenants via authenticated sources rather than client-supplied tags.
- **Retention, CQs/rollups, backups, alerting, and cardinality** must all be planned per tenant; multiple DBs/buckets on one instance still share compute and I/O.

Official documentation to consult for your **exact deployed version**:

1. [InfluxDB OSS v1 — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/) — enabling authentication, users, `GRANT`, database and API permission scopes.
2. [InfluxDB OSS v1 — Manage users and permissions](https://docs.influxdata.com/influxdb/v1/query_language/manage-user/) — `CREATE USER`, `GRANT READ/WRITE`, `SHOW GRANTS`, and `REVOKE`.
3. [InfluxDB OSS v1 — Manage database and retention policy](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE DATABASE`, `CREATE RETENTION POLICY`, `DEFAULT`, `DURATION`.
4. [InfluxDB OSS v1 — HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/) and [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — reading/writing and structuring points.
5. [InfluxDB OSS 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) and [Manage buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — token permissions, buckets, and retention.
6. [InfluxDB 3 Core documentation](https://docs.influxdata.com/influxdb3/core/) — verifying authentication/authorization, databases, and queries/APIs by version.
7. [Telegraf outputs](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — distinguishing `outputs.influxdb` from `outputs.influxdb_v2` and outputs for corresponding InfluxDB versions.
