# Safe Repeatable Provisioning Automation and Multi-Environment Configuration Management

> **Chapter:** Resource Administration  
> **Scope:** Managing InfluxDB for system metrics, sensor data, and events across development, staging, and production environments. This lesson focuses on **idempotent provisioning**, controlled configuration, authentication secrets, detecting *configuration drift*, and differences across InfluxDB 1.x, 2.x, and 3.  
> **Target Environments:** Self-managed InfluxDB OSS 1.x, OSS 2.x, and **InfluxDB 3 Core**. Enterprise and Cloud services have distinct workflows for tokens, quotas, retention, APIs, and operational guarantees. Verify all examples against your **exact version** before applying in production.

## 1. Objectives and Problem Statement

Suppose an infrastructure team deploys monitoring for CPU, factory power consumption, and alert events across three environments:

- **dev:** engineers test schemas, queries, and Telegraf plugins.
- **staging:** simulates data, retention, and connectivity close to production.
- **prod:** ingests real data with strict security, retention, backup, and monitoring policies.

The team writes an "init InfluxDB" script and re-runs it on every deployment. The first run succeeds; subsequent runs may fail with "database already exists," regenerate unrecorded tokens, overwrite configurations, alter retention causing premature expiration, or accidentally apply production credentials in dev.

After this lesson, you will be able to:

1. Distinguish **one-time bootstrap**, **repeatable reconciliation**, **data migration**, and **runtime configuration updates**.
2. Describe the **read state → compare with desired config → create if absent → verify → report drift** loop and use it to prevent unintended side effects.
3. Design a shared declarative base across environments while **isolating varying endpoints, credentials, retentions, data volumes, and access controls**.
4. Target the right admin resources per InfluxDB generation: **database/retention policy** in v1, **organization/bucket/token** in v2, and **database/admin token** in v3 Core.
5. Implement an example *create-if-absent* database provisioning script for **InfluxDB 3 Core** without mistaking auth or network errors for "resource absent."
6. Build a CI/CD workflow covering linting, drift checks, dry-run/plan, per-environment deployment, postcondition verification, auditing, and data-safe rollback.

**Core Principle:** A repeatable operation must **converge to the same target state given unchanged inputs**, without duplicating resources or losing data; when encountering an unauthorized discrepancy, it must **halt with a clear error**.

## 2. Five Distinct Administrative Concepts

| Concept | Meaning | InfluxDB Example |
|---|---|---|
| **Bootstrap** | Initializing a system from an empty state | Creating the initial user/org/bucket/operator token |
| **Provisioning** | Creating desired resources | Provisioning a new database, bucket, RP, or scoped credential |
| **Reconciliation** | Re-running to converge actual state to desired state | "If bucket exists with matching retention, no-op; if absent, create" |
| **Migration** | Planned changes to structure, data, or app dependencies | Converting v2 Flux tasks to v3 SQL/jobs; moving to a database/bucket with new retention |
| **Configuration drift** | Live state diverges from approved declaration | Prod bucket retention is 7 days while Git specifies 90 days |

**Idempotent** does not mean "append `|| true` to every command." Receiving HTTP `409 Conflict` on a second bucket creation is only a signal; if that existing bucket retains data for **1 day instead of 90 days**, treating `409` as success hides dangerous configuration drift.

### 2.1. Separating Desired State, Observed State, and Discrepancies

~~~mermaid
flowchart TD
  A["Desired state<br/>Git / reviewed config"] --> C["Validate inputs and version"]
  B["Observed state<br/>Target instance API/CLI"] --> D["Diff by identity + attributes"]
  C --> D
  D --> E{"Status?"}
  E -->|"Absent"| F["Create with approved values"]
  E -->|"Present, matches"| G["No-op"]
  E -->|"Present, differs"| H["Fail and open separate change plan"]
  E -->|"Unreadable / uncertain"| H
  F --> I["Readback and validate postconditions"]
  G --> I
  I --> J{"Matches desired?"}
  J -->|Yes| K["Audit and finish"]
  J -->|No| H
~~~

Three standard outcomes of a reconcile run:

- **CREATED:** the resource was genuinely absent, was created, and passed readback verification.
- **UNCHANGED:** the resource exists and **key attributes** match; no write needed.
- **DRIFT/BLOCKED:** attributes differ, permissions fail, API errors occur, or state cannot be read to prove safety.

In practice, **UPDATED** also exists when a change is pre-approved and the product supports safe updates. This lesson intentionally separates retention/role/schema modifications from "ensure exists" reconciliation because they impact data, cost, or availability.

## 3. Resource Map Across InfluxDB Generations

| Task | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Initial bootstrap | `influxd`; create admin user, database, and RP | Setup user, organization, bucket, initial operator token | Start `influxdb3 serve`; create operator token or load offline admin token |
| Data storage unit | `database` + `retention policy` | `organization` + `bucket` | `database` containing tables |
| CLI to read state | `influx` and InfluxQL `SHOW DATABASES`, `SHOW RETENTION POLICIES` | `influx` v2: `influx bucket list`, `influx org list`, `influx auth list` | `influxdb3 show databases`, `influxdb3 show tokens`, `influxdb3 show retention` per release |
| Create resource | `CREATE DATABASE`, `CREATE RETENTION POLICY` | `influx bucket create` or v2 API | `influxdb3 create database` or `POST /api/v3/configure/database` |
| Authentication | Admin/user/password when auth enabled | Operator token and scoped tokens | Operator/admin token; resource mechanisms per release |
| Server config | Config file + `INFLUXDB_*` env vars | `influxd` flags / config / `INFLUXD_*`; Docker init env | `influxdb3 serve` flags / `INFLUXDB3_*`; object store/volume |
| Typical write endpoint | `/write?db=...` | `/api/v2/write?org=...&bucket=...` | `/api/v3/write_lp?db=...`; write compatibility APIs |
| Queries | InfluxQL | Flux; InfluxQL compatibility via DBRP mapping | SQL and InfluxQL; **no native Flux** |

**Do not share a single resource reconciler verbatim across all three generations.** You can share principles, inputs, and approval workflows, but each adapter must understand its target's resource types, APIs, authentication, lifecycles, and limits.

### 3.1. Bootstrap Is Not "Run Init Env on Every Start"

In **InfluxDB OSS 2.x Docker**, variables such as:

~~~text
DOCKER_INFLUXDB_INIT_MODE=setup
DOCKER_INFLUXDB_INIT_USERNAME=...
DOCKER_INFLUXDB_INIT_PASSWORD=...
DOCKER_INFLUXDB_INIT_ORG=...
DOCKER_INFLUXDB_INIT_BUCKET=...
DOCKER_INFLUXDB_INIT_ADMIN_TOKEN=...
~~~

serve **initial setup on an uninitialized instance/volume**. Once the volume holds data, changing `DOCKER_INFLUXDB_INIT_BUCKET` does not convert the existing bucket into a new one. `GET /api/v2/setup` returns `allowed=true` only when onboarding is still open; if `false`, bootstrapping must be skipped in favor of authenticated admin APIs.

In **InfluxDB 3 Core**, initial setup can use `influxdb3 create token --admin`. To automate without exposing an unauthenticated bootstrap endpoint over the network, you can generate an **offline admin-token file** once, store the secret securely, and pass `--admin-token-file` to the server (where supported by your version).

**Never generate a new operator token on every deployment.** The token emitted on creation must be stored and managed as a long-lived secret; regenerating it unpredictably can break active client access.

## 4. Designing Standard Configs Across dev, staging, and prod

In a hypothetical config repository, organize declarations cleanly:

~~~text
infra/
  influxdb/
    base.yaml             # shared resource contract, zero secrets
    dev.yaml              # dev host, retention, database
    staging.yaml          # staging config
    prod.yaml             # production config
    README.md             # review, rollback, and ownership procedures
  telegraf/
    telegraf.conf.tmpl    # agent configuration template
~~~

**This layout is illustrative**; you do not need to create these exact files during this lesson. An example declarative configuration format:

~~~yaml
# base.yaml — custom controller model, NOT an InfluxDB server config file
service: DATABASE_ENGINE_TIME_SERIES_INFLUXDB
engine: influxdb3
edition: core
database:
  schema_mode: implicit
  name_prefix: sensor_metrics
  retention: 30d
  tags:
    - site
    - device_id
  fields:
    temperature_c: float
    humidity_pct: float
auth:
  secret_ref: secret-manager/influxdb3/admin
  store_plaintext_in_git: false
~~~

And environment overlays:

~~~yaml
# dev.yaml — override only explicitly permitted fields
environment: dev
endpoint: http://127.0.0.1:18181
database:
  name: sensor_metrics_dev
  retention: 7d
storage:
  backend: file
  volume_ref: influx3-dev-data
~~~

~~~yaml
# prod.yaml — illustrative values, not real secrets
environment: prod
endpoint: https://influx3.example.internal
database:
  name: sensor_metrics_prod
  retention: 90d
storage:
  backend: s3
  bucket_ref: secret-manager/influxdb3/prod/object-bucket
auth:
  secret_ref: secret-manager/influxdb3/prod/admin
~~~

Do not feed this illustrative YAML directly to `influxdb3 serve` expecting the server to parse it: it is a **desired-state schema for a custom controller/script**, which must translate fields into valid engine CLI/API calls and flags.

### 4.1. What Should Be Shared vs. Separated?

| Component | Shared or Separate? | Rationale |
|---|---|---|
| Tag/field definitions, units, timestamp precision | **Shared**, consistently tested | Prevents schema conflicts and inconsistent dashboards |
| API/version/edition | Explicitly declared **per environment** | Never run Flux on Core or v3 SQL on v2 |
| Retention | **Separate**, reviewed with safe minimums | Dev is shorter; prod must meet reporting needs |
| Database/bucket names | **Separate** per environment | Prevents miswriting data, tokens, and dashboards |
| Host/port/region/object store | **Separate** | Network topology, data locality, cost, and HA differ |
| Users, passwords, tokens, TLS keys | **Separate, fetched from secret manager** | Never reuse production credentials in dev |
| Telegraf input schema and parsing | **Shared** in templates | Standardizes tags/fields, reduces drift |
| Telegraf output URL/token/database | **Separate** | Writes to the right target with least privilege |
| Backup/restore and alerting thresholds | Shared policy framework, **separate** values | SLOs, retention, and recovery requirements differ |

**Never share one cluster and merely rename databases to pretend dev and prod are isolated** when security, compliance, or SLOs demand separation. Isolate instances, networks, IAM, and object-store namespaces appropriately.

### 4.2. Layered, Schema-Validated, Auditable Configuration

A configuration pipeline should execute:

1. Load **base** and apply the target environment overlay.
2. Validate YAML syntax, allowed keys, and version/edition compatibility; reject invalid fields (e.g., `schema_mode: explicit` on Core if unsupported).
3. Validate database names, retention, ports, and URLs; reject empty strings, accidental 0-day retention, or invalid names.
4. Resolve **secret references** at runtime via a secret manager—never commit tokens or print them in logs/diffs.
5. Generate a **plan** detailing *create/no-op/drift* with full **non-sensitive** attributes.
6. Record image version/digest, commit SHA, and change ID in the deployment audit log.

Use JSON Schema or equivalent config validation to catch typos like `retenion` (missing `t`); otherwise, an "infinite retention" default might silently take effect.

## 5. Idempotency and Fail-Closed Rules

### 5.1. Never Use API Errors to Infer Resource Absence

| Response | Possible Meaning | Proper Automation Behavior |
|---|---|---|
| `200 OK` from list/get | Successfully read state | Parse schema strictly; compare names and attributes |
| `201 Created`/`200 OK` from create (varies by API) | Create request likely succeeded | **Read back** to verify postconditions |
| `409 Conflict` from create | Name exists, or race with another job | Read back and compare with desired state; do not blindly treat as success |
| `401 Unauthorized` | Invalid/expired token | **Stop**; never attempt to bootstrap a new admin |
| `403 Forbidden` | Token lacks permissions | **Stop**; never auto-escalate privileges |
| `400 Bad Request` | Invalid name/retention/schema/format | **Stop**; fix desired state; do not retry indefinitely |
| `404 Not Found` from unverified endpoint | Wrong route/edition/host or missing resource | Conclude resource absent only when querying an **authenticated lookup API** |
| `429/5xx/timeouts` | Throttling or server/network failure | Bounded backoff; run GET readback before retrying POST create |

**Concurrency safety:** Two jobs may both observe "absent" and both issue POST create. The job receiving `409` must **query the final state** and compare against desired attributes—never append random suffixes to dodge conflicts.

### 5.2. Which Attributes Must Be Compared?

Checking only "database/bucket name exists" is insufficient. Depending on engine, verify:

- **Name + container/namespace:** database on the right instance, bucket inside the right organization.
- **Retention** and default RP—crucial because mismatches can delete data.
- **Schema mode and edition limits:** never silently switch implicit ↔ explicit.
- **Token/role permissions:** ingestion writes only where allowed; dashboards read only the intended scope.
- **Endpoint/TLS** and storage location (`object store`, volume, node ID) have not silently changed.
- **Deployment state:** server version, image digest, container/node counts, health checks.

If the current API does not expose a critical attribute for comparison, **never report UNCHANGED**. Require a separate admin verification step or emit `UNKNOWN/DRIFT_REVIEW_REQUIRED`.

## 6. Branch A — InfluxDB 1.x: Repeatable Database and Retention Policy Provisioning

InfluxDB 1 OSS uses InfluxQL and `/query` with **database → retention policy → measurement**. This example assumes the 1.x `influx` CLI can reach the server; when auth is enabled, provide valid admin credentials.

### 6.1. Recommended Administrative Flow

~~~text
desired:
  database: plant_v1
  retention_policy: raw_30d
  duration: 30d
  replication: 1
  make_default: true

read:
  SHOW DATABASES
  SHOW RETENTION POLICIES ON "plant_v1"

act:
  if database absent → CREATE DATABASE "plant_v1"
  if RP absent       → CREATE RETENTION POLICY ...
  if both match      → no-op
  if RP duration/default differs → stop and report drift for review

verify:
  SHOW RETENTION POLICIES ON "plant_v1"
~~~

InfluxQL statements specific to v1:

~~~sql
SHOW DATABASES;
CREATE DATABASE "plant_v1";

SHOW RETENTION POLICIES ON "plant_v1";
CREATE RETENTION POLICY "raw_30d"
  ON "plant_v1" DURATION 30d REPLICATION 1 DEFAULT;

SHOW RETENTION POLICIES ON "plant_v1";
~~~

**Do not blindly run the whole block every time** if the DB/RP already exists. Scripts/controllers should run `SHOW` first, parse **exact names**, compare attributes, and run `CREATE` only when absent. Per 1.x docs, creating an RP with the same name and identical attributes may succeed, whereas differing attributes fail—never rely on that behavior instead of explicitly comparing retention and default flags.

InfluxDB 1 supports `ALTER RETENTION POLICY`, yet modifying retention/default affects live data: run it only inside an approved **change workflow** with backups, rollback plans, and expiration impact analysis.

### 6.2. Controlling v1 Server Configuration

v1 configures via `influxdb.conf` or `INFLUXDB_*` environment variables. **Environment variables override matching values in the config file**; if both define the same setting differently, reading only the file misrepresents runtime behavior.

Example:

~~~toml
# Fragment of influxdb.conf, NOT v2/v3 config
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
~~~

The auth setting can be overridden by `INFLUXDB_HTTP_AUTH_ENABLED`. For prod, also govern TLS, users/admins, read/write grants, backup security, and storage paths; never let a bootstrap script toggle auth on/off on deployments.

## 7. Branch B — InfluxDB OSS 2.x: One-Time Setup, Repeatable Bucket Management

In v2, the **user, organization, bucket, and initial operator token** are created during onboarding. Docker `DOCKER_INFLUXDB_INIT_MODE=setup` is for **uninitialized** volumes, not a reconciliation engine for restarts.

### 7.1. Distinguishing First Run from Subsequent Runs

~~~bash
# InfluxDB OSS v2: read-only setup status check.
curl --silent --show-error --fail \
  'http://127.0.0.1:28086/api/v2/setup'
~~~

Example response body:

~~~json
{"allowed": false}
~~~

- `allowed: true` → instance has not onboarded yet; run a **one-time setup workflow** for initial token/user/org in a controlled manner.
- `allowed: false` → instance is already set up; use only authenticated admin CLI/API calls.
- Never interpret **network errors, 401, or malformed JSON** as `allowed: true`. Halt and alert an operator.

After bootstrap, suppose you need to ensure bucket `sensor_metrics_dev` has 7-day retention inside org `plant_dev`:

~~~bash
# v2 CLI lab example; token injected via secret manager.
export INFLUX_HOST='http://127.0.0.1:28086'
export INFLUX_ORG='plant_dev'
# INFLUX_TOKEN injected from secret store; never hardcode literal tokens in files.

# 1. Read first; --json lets you verify name, orgID, id, and retentionRules.
influx bucket list \
  --org "$INFLUX_ORG" \
  --name sensor_metrics_dev \
  --json

# 2. ONLY if the bucket is genuinely absent and host/org are verified:
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_metrics_dev \
  --retention 7d

# 3. Read back and compare retention/organization:
influx bucket list --org "$INFLUX_ORG" \
  --name sensor_metrics_dev --json
~~~

**These commands illustrate the reconciler steps; do not paste and run all three when the bucket already exists.** A v2 bucket has a **bucket ID**; updating properties with `influx bucket update` requires the ID, not just the name. When an existing bucket shows a different retention, standard reconciliation should report **DRIFT** for review instead of silently altering production retention.

### 7.2. Multi-Environment Matrix

| Field | dev | staging | prod |
|---|---|---|---|
| Organization | `plant_dev` | `plant_staging` | `plant_prod` |
| Bucket | `sensor_metrics_dev` | `sensor_metrics_staging` | `sensor_metrics_prod` |
| Example retention | 7d | 30d | 90d |
| Token | Dev secret ref | Staging secret ref | Prod secret ref |
| Query API | v2 Flux | v2 Flux | v2 Flux |

**Note:** Cloud (TSM) also uses org/bucket/token, though you do not run Docker onboarding against a Cloud tenant. Cloud Serverless is a v3 product using buckets with different APIs; never assume swapping the host URL lets you reuse all v2 admin scripts verbatim.

## 8. Branch C — InfluxDB 3 Core: Safe Database Reconciliation API

In InfluxDB 3 Core, databases do not have separate v1 retention policies; measurements become **tables** via line protocol, and queries use SQL/InfluxQL. You use a **once-provisioned** admin token and the v3 API to guarantee database **existence**. Comparing effective retention and schema mode is an explicit verification step before declaring full convergence.

### 8.1. Example Prerequisites

- **InfluxDB 3 Core** running at `http://127.0.0.1:18181` on the lab host (container port `8181`).
- Admin token already created; `INFLUXDB3_AUTH_TOKEN` supplied at runtime from a secret store.
- `curl`, `jq`, and Bash installed. This example targets **Linux/macOS/WSL Bash**, not native PowerShell.
- Desired database `sensor_metrics_dev`, retention `7d`. Name/retention are examples only—never apply directly to prod.
- Core API `GET /api/v3/configure/database?format=json` returns database names in a JSON `databases` array. Use a release supporting this API; adapt per official docs for other releases.

### 8.2. *Create-if-Absent* Script with Thorough Error Checking

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${INFLUXDB3_AUTH_TOKEN:?Missing admin token}"
: "${INFLUXDB3_HOST_URL:?Missing host}"
: "${TARGET_DB:?Missing database name}"
: "${TARGET_RETENTION:?Missing desired retention}"

# Restrict to safe lab naming and duration patterns.
[[ "$TARGET_DB" =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]] || {
  echo "Invalid database name" >&2; exit 2;
}
[[ "$TARGET_RETENTION" =~ ^[1-9][0-9]*(h|d|w)$ ]] || {
  echo "Invalid retention; expected e.g. 7d" >&2; exit 2;
}

base="${INFLUXDB3_HOST_URL%/}"
endpoint="$base/api/v3/configure/database"

list_databases() {
  curl --silent --show-error --fail \
    --get "$endpoint" \
    --data-urlencode "format=json" \
    --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
}

before="$(list_databases)" || {
  echo "Cannot read server state: STOP" >&2; exit 3;
}
printf '%s' "$before" | jq -e '.databases | type == "array"' >/dev/null || {
  echo "Unexpected database API response: STOP" >&2; exit 3;
}

if printf '%s' "$before" |
   jq -e --arg db "$TARGET_DB" \
     '.databases | index($db) != null' >/dev/null; then
  echo "EXISTS: $TARGET_DB"
else
  payload="$(jq -nc \
    --arg db "$TARGET_DB" \
    --arg retention "$TARGET_RETENTION" \
    '{db: $db, retention_period: $retention, schema_mode: "implicit"}')"
  curl --silent --show-error --fail \
    --request POST "$endpoint" \
    --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
    --header "Content-Type: application/json" \
    --data "$payload" >/dev/null || {
    echo "Create request failed; read back before retrying" >&2; exit 4;
  }
  echo "CREATED: $TARGET_DB"
fi

after="$(list_databases)" || exit 5
printf '%s' "$after" |
  jq -e --arg db "$TARGET_DB" \
    '.databases | index($db) != null' >/dev/null || {
  echo "Database not visible after reconciliation" >&2; exit 5;
}
echo "EXISTENCE_VERIFIED: $TARGET_DB"
~~~

Export variables before running the **hypothetical script saved in your tooling repo**:

~~~bash
export INFLUXDB3_HOST_URL='http://127.0.0.1:18181'
export TARGET_DB='sensor_metrics_dev'
export TARGET_RETENTION='7d'

# Inject INFLUXDB3_AUTH_TOKEN via secret manager.
# Example: bash ./ensure-influxdb3-database.sh
~~~

**Exact scope of this script:** It verifies **database existence** and creates it only if absent. It **does not verify** whether an already-existing database's retention or schema mode matches desired state. A complete production pipeline must add a step to **read back actual retention/config**, compare it, and only then mark state **CONVERGED**. Never label a name-only existence check as "fully idempotent across all attributes."

### 8.3. Verifying Retention and Handling Drift

After creation, inspect using tools **matching your release**:

~~~bash
export INFLUXDB3_DATABASE_NAME='sensor_metrics_dev'

# InfluxDB 3 Core CLI commands on releases supporting them:
influxdb3 show databases --format json
influxdb3 show retention --database sensor_metrics_dev
~~~

`influxdb3 show retention` reports **effective retention of tables**; a completely empty database without tables yet may omit entries here. In that case, verify via release-supported admin API/UI or metadata sources rather than assuming "retention is 7d." If unverifiable, the pipeline should record **REVIEW_REQUIRED**.

**Caution regarding Core update capabilities across versions:** Core's `create database` documentation still describes retention as **immutable after creation**, whereas release notes since **v3.2.0** describe retention update CLI/API options and newer API references include `PUT`. Because current documentation varies slightly by version, **do not place automatic retention-update commands inside a shared reconciler**. Pin your exact running version, inspect `influxdb3 update database --help`, and test in an isolated environment; when retention changes are needed, execute a **migration/change workflow** with backups, data verification, and approvals.

### 8.4. Provisioning an Offline Admin Token Exactly Once

InfluxDB 3 Core supports generating an offline admin token for safe automated bootstrapping:

~~~bash
# Run in a protected admin environment; restrict output file permissions.
# Execute ONCE per new instance.
influxdb3 create token --admin \
  --offline \
  --output-file /secure/secrets/influxdb3-admin-token.json

# On initial server startup for an instance without an admin token yet:
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --admin-token-file /secure/secrets/influxdb3-admin-token.json
~~~

`--admin-token-file` is a **server startup flag**, not a flag for `create database`. Mount the secret path securely into the server runtime; never bake token JSON into Git, Docker images, or logs. Once the server has its token, never re-run `create token --admin` repeatedly as an "ensure exists" step; manage the existing secret and follow official rotation/recovery procedures.

**Other products:** InfluxDB 3 Enterprise and 3 Cloud manage tokens, licenses, and HA differently from Core; Cloud Serverless has its own API/billing model. Every automation adapter must explicitly distinguish `engine: 3` and `edition/service`.

## 9. Separating Server Config, Schema, Pipelines, and Secrets

A complete deployment separates **at least four layers**:

| Layer | What Does It Manage? | Example |
|---|---|---|
| **Server/runtime** | Ports, TLS, object store, WAL, caches, log level, node ID | `influxdb3 serve --node-id ...` |
| **Database/resources** | Database/bucket/RP, retention, tokens, roles, schema mode | `sensor_metrics_prod` + 90d retention |
| **Ingestion and query** | Telegraf inputs/outputs, tags/fields, Flux/SQL, dashboards, alerts | `inputs.cpu`, `outputs.influxdb_v3`, SQL queries |
| **Secrets and identity** | Admin/passwords/tokens, TLS keys, cloud credentials | Environment-scoped secret references |

A Telegraf config commit must never alter retention; bumping a server image must never drop a database; rotating a token must never break dashboards because of stale hardcoded credentials.

### 9.1. Telegraf as a Clean Pattern for Templates + Environment Variables

Template specifically for InfluxDB **3 Core/Enterprise native write API**, requiring a Telegraf version with `outputs.influxdb_v3` (current docs: **1.38+**):

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["${INFLUXDB3_URL}"]
  database = "${INFLUXDB3_DATABASE}"
  token = "${INFLUXDB3_AUTH_TOKEN}"
~~~

Variables are injected into the **Telegraf process environment**. Example:

~~~text
dev:
  INFLUXDB3_URL=http://127.0.0.1:18181
  INFLUXDB3_DATABASE=sensor_metrics_dev
  INFLUXDB3_AUTH_TOKEN=<from dev secret manager>

prod:
  INFLUXDB3_URL=https://influx3.example.internal
  INFLUXDB3_DATABASE=sensor_metrics_prod
  INFLUXDB3_AUTH_TOKEN=<from prod secret manager>
~~~

Never print tokens during template rendering. For **InfluxDB OSS v2**, use `outputs.influxdb_v2` with `organization`, `bucket`, and a v2 token; for **v1**, use `outputs.influxdb` with database and user/password if auth is enabled. **Do not use the native v3 plugin for Cloud Serverless** just because its engine is v3: Serverless uses its own write compatibility API.

### 9.2. Testing Telegraf Output, Not Just Syntax

~~~bash
# Check inputs/processors where supported by plugin type.
telegraf --config ./telegraf.conf --test

# Run the real agent and verify points land in the target database.
telegraf --config ./telegraf.conf
~~~

`--test` does not collect from every service input and **does not prove output writes succeeded**. Staging pipelines should write a test metric, query the target database/bucket, verify tags/fields/time, and test invalid tokens, network outages, and retry/buffering behavior.

## 10. CI/CD: From Commit to Verified State

A practical GitOps/IaC workflow follows clear stages:

~~~mermaid
flowchart LR
    A["Pull request updates desired state"] --> B["Lint / validate schema"]
    B --> C["Resolve engine / version / edition"]
    C --> D["Read-only plan + drift report"]
    D --> E{"Impacts data or permissions?"}
    E -->|No| F["Controlled apply"]
    E -->|Yes| G["Review and migration plan"]
    G --> F
    F --> H["Readback state + smoke query"]
    H --> I["Audit log / metrics / change record"]
~~~

### 10.1. Pre-Apply Checks

1. **Static checks:** valid YAML/TOML, valid resource/retention names, pinned image tag/digest and adapter version.
2. **Security checks:** zero real tokens in diffs; secret refs exist per environment; admin tokens scoped strictly to admin stages; TLS enabled where required.
3. **Target preflight:** hostname, TLS certificate, server version/edition, existing org/database, and valid access permissions.
4. **Plan:** explicitly lists which resources are **CREATE**, **NO-OP**, or **DRIFT**; exclude `DROP/DELETE` from routine jobs.
5. **Blast radius:** evaluate whether retention/schema/query edits impact live data, alerts, or dashboards; enforce peer review accordingly.
6. **Postconditions:** read back resource state and run a version-appropriate write/query smoke test.

Never implement "auto-repair" blindly for every drift condition. For example, if prod retention suddenly reads 7d instead of 90d due to an out-of-band admin action, investigate the source and impact first rather than running bulk automated changes against an unhealthy cluster.

### 10.2. Promoting dev → staging → prod

- **dev:** test schemas, Telegraf, and parsers with synthetic data and short retention; run reconciliation twice to verify the **second run is a no-op**.
- **staging:** test server upgrades, backup/restore, retentions, SQL/Flux queries, alerts, and realistic load.
- **prod:** capture plan and approvals, deploy within a change window, watch error budgets, verify metrics, and keep rollback ready.

Promotions should execute the **same artifact/script version**, swapping only environment overlays and secret refs so behavior differences stem strictly from intentional config.

## 11. State Must Never Be Synced by Copying Raw Data Volumes

A common mistake is copying dev's data volume into staging or prod as a shortcut for "applying configuration." InfluxDB volumes hold catalogs, WAL/TSM/Parquet files, metadata, schemas, and tokens bound to **engine/version**. Copying volumes overwrites live state, leaks data across environments, and breaks recovery paths.

| Goal | Proper Approach |
|---|---|
| Provision matching DB names/retention across environments | Declare config and run **version-appropriate adapters** |
| Seed staging with representative data | Generate synthetic load or backfill approved, sanitized datasets |
| Upgrade InfluxDB 2 to 3 | Dedicated migration project: buckets/Flux/tokens/queries/Telegraf; never swap container images on the same volume |
| Change production retention | Change workflow evaluating data age, backups, and recovery |
| Back up prod | Engine/edition-consistent backup, verified restore, and proper secret/metadata archival |

**Idempotent provisioning is not a backup.** A provisioner can recreate an empty database with the right name, yet cannot restore a year of lost sensor history without backups and a tested restore plan.

## 12. Handling Tokens and Permissions in Automation

### 12.1. Tokens Have Their Own Lifecycle Separate from Databases

Token declarations should capture at least these governance attributes:

~~~yaml
# Illustrative policy declaration, NOT an InfluxDB API payload
token_policy:
  name: sensor-writer
  environment: prod
  target: sensor_metrics_prod
  permissions:
    - write
  secret_ref: secret-manager/influxdb/prod/sensor-writer
  rotation_owner: platform-team
~~~

Permission models and token syntax differ by engine/edition; for example, a **Core operator token** does not share the bucket-scoping model of v2 or v3 Enterprise tokens. Never treat generating a fresh admin token on every apply as proper permission management.

### 12.2. Safe Rotation Workflow

1. Issue a new credential with equivalent or least-privilege permissions for your product.
2. Store the new secret in the secret manager with versioning and expiry metadata.
3. Update Telegraf/apps/dashboards via secret references and perform a controlled reload/restart.
4. Verify writes/queries succeed with the new token and monitor for `401/403` errors.
5. Revoke the old credential **only after** all clients have migrated and a recovery path is confirmed.

For **v3 Core operator tokens**, regeneration and revocation carry special constraints. Follow your exact release's token docs and never "test rotate" directly in production without a verified procedure.

## 13. Drift Detection, Observability, and Auditing

### 13.1. Attributes to Scan Periodically

| Category | Common Drift | Symptom / Impact |
|---|---|---|
| Server version | Prod running an untested newer image tag | API/query behavior changes, write errors |
| Database/bucket/RP | Extra resources created or default changed | Data routed to wrong target |
| Retention | 7d instead of 90d | Points expire early, reports lose history |
| Credentials | New token not propagated to agents | `401/403`, missing metrics |
| Telegraf schema | Field flips float → string, tag renamed | Schema conflict, blank dashboards |
| Connection/TLS | Dev endpoint leaked into prod config | Misrouted data, leaks, or network errors |
| Storage | Changed data-dir / object bucket / node ID | Loss of access to historical data |
| Query/alert | Schedule, thresholds, or windows altered | False alerts or silent failures |

Track **CREATE/NO-OP/DRIFT/BLOCKED counts**, reconcile duration, permission errors, accepted points, rejected writes, query latency, token expiration, retention storage usage, and backup success. Automation logs should capture **environment, adapter version, git commit, operation, resource, and status**—never raw tokens or sensitive payloads.

### 13.2. Errors Must Be Distinguished from Drift

- **DRIFT:** API successfully read live state and proved it differs from desired state.
- **AUTH_FAILURE:** insufficient permissions to read state; never assume the resource is absent.
- **UNREACHABLE:** server/network unreachable; inspect health, DNS, TLS, and firewall.
- **UNSUPPORTED:** adapter does not support the edition/version/query language or resource type.
- **PARTIAL_APPLY:** create API timed out after possibly executing; read back state before retrying.

Separating result codes prevents workflows and dashboards from treating every failure as "recreate everything."

## 14. Practice: Evaluating Idempotency

> **Lab Environment:** Docker lab or authorized test instance. Never run admin-token creation, retention changes, or destructive commands in production solely for testing. These experiments can use any team test harness without tying to a specific IaC tool.

### 14.1. Mandatory Test Cases

| Test | Initial State | Expected Behavior |
|---|---|---|
| 1. Fresh create | Database does not exist | **CREATED**, readback confirms name/retention |
| 2. Repeat run | Database exists with matching config | **UNCHANGED**, no regenerated secrets or altered data |
| 3. Retention mismatch | Database exists with different policy | **DRIFT/BLOCKED**, never silently modifies |
| 4. Wrong host | Target points to another instance | Stops at identity preflight, never writes to wrong target |
| 5. Unauthorized token | API returns `401/403` | **AUTH_FAILURE**, never re-bootstraps admin |
| 6. Server unreachable | Timeout / DNS failure | **UNREACHABLE**, never logs speculative state |
| 7. Concurrent jobs | Both try to create resource | One creates; the other reads back and verifies upon conflict |
| 8. API POST timeout | Uncertain if create finished | Runs GET readback before retrying to avoid duplicate/conflicting state |
| 9. Telegraf bad schema | `temperature_c="28.6"` | Schema conflict caught; pipeline logs actionable error |
| 10. Secret rotation | New token issued | Clients cut over and verify read/write before old token revocation |

### 14.2. Sensor Workload Postcondition Check

After provisioning, write **one valid test point** for your branch, such as:

~~~text
factory_sensor,site=lab,device=s17 temperature_c=28.6,humidity_pct=61.5,online=true
~~~

Then query back:

~~~sql
-- InfluxDB 3 Core/Enterprise SQL only
SELECT time, site, device, temperature_c, online
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'lab'
ORDER BY time DESC LIMIT 10;
~~~

In InfluxDB OSS 2.x, run the matching **Flux** query:

~~~flux
from(bucket: "sensor_metrics_dev")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r.site == "lab" and r._field == "temperature_c")
~~~

In InfluxDB 1.x, run **InfluxQL**:

~~~sql
SELECT "temperature_c", "online"
FROM "factory_sensor"
WHERE time >= now() - 1h
  AND "site" = 'lab'
ORDER BY time DESC LIMIT 10;
~~~

**Important:** Writing a test point modifies data; use a dedicated test database/bucket or a planned tagging/cleanup approach. In InfluxDB 3, repeatedly writing identical timestamp/tags/fields has no guaranteed "last write wins" semantics, so never rely on overwriting a single point to test idempotency.

### 14.3. Self-Assessment

**Q1.** A v2 pipeline receives `409` because bucket `sensor_metrics_prod` already exists. Can it report success?  
**Answer:** Not yet. Read back the bucket in the target org and verify retention and relevant attributes. If everything matches desired state → UNCHANGED; otherwise → DRIFT and review.

**Q2.** Dev and prod share the same schema; should you copy dev's InfluxDB 3 volume to prod to speed up initialization?  
**Answer:** No. Volumes contain stateful data, metadata, and secrets. Provision prod cleanly from declarative config via API/CLI, and handle data via controlled backup/restore/backfill.

**Q3.** You updated `DOCKER_INFLUXDB_INIT_BUCKET` for v2 Docker and restarted, yet the new bucket did not appear. Why?  
**Answer:** That variable only runs during **initial onboarding** on an empty volume. Already-initialized instances require admin CLI/API calls to create new buckets and verify retention.

**Q4.** A 3 Core reconciler verifies the database exists, yet cannot read retention because the database has no tables yet. Can it mark everything valid?  
**Answer:** No. Report only that the resource **exists**; retention remains unverified. Use release-supported metadata APIs/UI or halt with `REVIEW_REQUIRED`. Never infer retention from database names or InfluxQL `SHOW RETENTION POLICIES` (which may display synthetic compatibility values).

**Q5.** Prod monitoring loses data because Telegraf is sending to `http://127.0.0.1:18181` from a separate container. What went wrong?  
**Answer:** `127.0.0.1` points to Telegraf's own container. Use the service hostname and port on the shared Docker network, along with proper TLS/secrets and target database.

## 15. Deployment Checklist and Official References

### 15.1. Change Approval Checklist

- [ ] Confirmed target's **engine + edition + version**.
- [ ] Desired state explicitly specifies database/bucket name, retention, schema mode, and permissions.
- [ ] Base/environment overlays validated; zero plaintext tokens or passwords in Git.
- [ ] Adapter reads observed state cleanly before create/update; never masks `401/403/404/429/5xx`.
- [ ] Plan reports CREATE / UNCHANGED / DRIFT with exact resource ID and org/instance.
- [ ] Zero `DROP/DELETE` commands in routine jobs; retention/schema changes use dedicated workflows.
- [ ] Edition-appropriate backup/restore verified for data-impacting changes.
- [ ] Postconditions read back resources and run an ingest/query check on a test database.
- [ ] Telegraf token/endpoint/schema match target environment, and alerts/retention are operational.
- [ ] Runbook documents rollback, owner, commit/change ID, and final result.

### 15.2. Official Documentation

1. [InfluxDB 1 OSS — Managing databases and retention policies with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
2. [InfluxDB 1 OSS — Config file and environment variable precedence](https://docs.influxdata.com/influxdb/v1/administration/config/).
3. [InfluxDB 2 OSS — GET/POST setup API and onboarding status](https://docs.influxdata.com/influxdb/v2/api/setup/).
4. [InfluxDB 2 OSS — Docker Compose / secret files and one-time initialization](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/).
5. [InfluxDB 2 OSS — CLI bucket creation](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/), [bucket listing](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/list/), [bucket update](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/update/).
6. [InfluxDB 3 Core — Creating databases and retention/schema mode notes](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
7. [InfluxDB 3 Core — Database management API and response codes](https://docs.influxdata.com/influxdb3/core/api/database/).
8. [InfluxDB 3 Core — CLI show databases](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/databases/) and [show retention](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/retention/).
9. [InfluxDB 3 Core — Offline admin tokens and preconfigured tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/), [token security](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/).
10. [InfluxDB 3 Core — Release notes for version-specific retention update support](https://docs.influxdata.com/influxdb3/core/release-notes/).
11. [InfluxDB 3 Core — Configuring Telegraf v3 and compatibility](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

**Key Takeaway:** Safe automation means being able to **run repeatedly and prove the final state is right**. For InfluxDB, that proof must cover **the right instance, data model, retention, access permissions, and write/query path**; whenever proof is incomplete, stop and report drift instead of blindly modifying a system holding live time-series data.
