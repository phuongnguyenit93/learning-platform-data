# Migrating Applications, SDKs, Tokens, and Dashboards in Stages

Migrating data to a new InfluxDB version is complete only when the components consuming that data also operate reliably. An InfluxDB 2.x server may already hold all the data while an application still writes to the legacy endpoint, an SDK still uses an obsolete authentication scheme, a token lacks bucket permissions, or dashboards query the wrong database and retention policy. Therefore, migrate workload groups in a verifiable sequence: prepare compatibility, establish identities and permissions, migrate applications/SDKs, migrate dashboards, and only then shut off legacy streams.

This lesson uses migrating from InfluxDB OSS 1.x to InfluxDB OSS 2.10 as the primary path. InfluxDB 2.10 retains a 1.x compatibility API to support the transition phase. Specific steps can vary across OSS, Enterprise, and Cloud; verify the actual version, product edition, client libraries, and dashboard tools before applying. Concepts such as `database`, `retention policy` (RP), `bucket`, organization, and DBRP mapping follow the 1.x/2.x model accurately.

## 1. Objectives and Principles of Staged Migration

A system typically has multiple consumer types accessing InfluxDB concurrently:

- Backend applications writing metrics, device states, events, or reading data for business processing.
- Agents such as Telegraf collecting data and dispatching it to the server periodically.
- SDKs/client libraries embedded in services, background jobs, scripts, or operational tools.
- Dashboards and observability systems such as Grafana, Chronograf, or product-embedded dashboards.
- Scheduled tasks, alerts, and external integrations that may call APIs directly or share credentials with applications.

Do not cut everything over at once. Split each consumer into a unit of change that can be deployed, tested, and rolled back independently. A consumer is considered migrated only after its write path, read path, access permissions, queries, monitoring, and recovery procedure have all been verified.

Two connection paths can coexist in InfluxDB 2.x:

```text
Applications / 1.x SDKs                  InfluxDB OSS 2.x
  /write, /query  --------------------->  1.x compatibility API
  database + retention policy            DBRP mapping -> bucket
  InfluxQL, v1 credentials

Applications / 2.x SDKs                  InfluxDB OSS 2.x
  /api/v2/write, /api/v2/query -------->  v2 API
  organization + bucket                   token authentication
  line protocol, Flux

Grafana / Chronograf
  InfluxQL ---------------------------->  /query + DBRP mapping
  Flux -------------------------------->  v2 API + organization + bucket
```

The compatibility path lets legacy apps continue running while transitioning incrementally. The v2 API path is the target for new code or upgraded application components. Both paths can access the same 2.x data once mappings, buckets, and permissions are properly configured.

## 2. Phase 0 — Inventorying Consumers and Dependencies

Before editing configurations, create a table covering every application, SDK, and dashboard. Record both operational metadata and how each consumer interacts with InfluxDB.

| Information to record | Example | Why it matters |
|---|---|---|
| Consumer name and owner | `telemetry-api`, Platform team | Identify deployer and sign-off owner |
| SDK/agent version | `influxdb-client-go`, Telegraf | Check supported endpoints and auth schemes |
| Current endpoint | `http://influx-v1:8086` | Identify URLs, ports, TLS, proxies, and DNS to update |
| APIs called | `/write`, `/query`, or custom API | Choose compatibility path vs. v2 API |
| Query type | InfluxQL, Flux | Assess whether queries stay as-is or require conversion |
| Database/RP | `telemetry/autogen` | Match against DBRP mappings and target buckets |
| Access behavior | Write-only, read-only, read/write | Scope least-privilege permissions |
| Credentials | Username/password, API token, secret reference | Prepare authentication and rotation plan |
| Frequency and load | Batch count, batch size, query cadence | Select canary consumer and monitor load |
| Other dependencies | Dashboards, alerts, CQs, Kapacitor, webhooks | Avoid overlooking indirect flows |

Do not search only for hostnames inside application source code. URLs and tokens can reside in environment variables, Kubernetes Secrets, Docker Compose files, systemd units, Telegraf configs, CI/CD variables, Grafana datasources, secret managers, or intermediary service configs. Also audit admin scripts and cron jobs, as they often sit outside main application deployment pipelines.

Classify every consumer into one of three groups:

1. **Maintain temporary compatibility:** cannot change code yet or awaiting release window; keep using 1.x APIs and InfluxQL.
2. **Upgrade SDK, keep business logic:** swap client libraries and connection settings to v2 APIs while keeping measurement/field/tag structure if schema is unchanged.
3. **Upgrade both queries and usage model:** convert from InfluxQL to Flux, from database/RP to organization/bucket, and update data selection and permissions.

Separating these three groups avoids forcing a single release to change endpoint, SDK, query language, schema, and credentials simultaneously.

## 3. Phase 1 — Preparing the Compatibility Layer and Target Server

### 3.1. Confirming DBRP Mappings Before Switching Clients

InfluxDB 2.x's 1.x compatibility API still accepts database and RP per legacy convention. DBRP mappings route each database/RP pair to its corresponding bucket. If mappings are wrong, applications may receive successful write responses while data lands in a bucket dashboards never read.

For each 1.x consumer, verify:

- The database and RP in client configuration have matching mappings.
- The default RP is mapped accurately if the client omits RP.
- The mapping points to the bucket holding migrated data with the proper retention.
- The token or v1 authorization has permissions on that exact bucket.

List mappings via CLI:

```bash
influx v1 dbrp list
```

Detailed mapping mechanics and bucket creation belong to the dedicated DBRP lesson. During application cutover, the key rule is verifying mappings using the exact database/RP sent by each consumer rather than merely checking that some mapping exists.

### 3.2. Understanding 1.x Compatibility API Limitations

InfluxDB OSS 2.10 provides two critical compatibility endpoints:

| Endpoint | Method | Role |
|---|---|---|
| `/write` | POST | Accepts line protocol in InfluxDB 1.x write format |
| `/query` | GET or POST | Executes InfluxQL queries in 1.x API format |

This is a compatibility layer for phased workload migration, not a full replica of every InfluxDB 1.x administrative capability. The InfluxQL compatibility API does not support `SELECT ... INTO` clauses; most database administration statements are likewise unsupported, except certain commands such as `DELETE` and `DROP MEASUREMENT`. Applications relying on unsupported statements must move to appropriate APIs/CLIs or be redesigned before decommissioning the old server.

InfluxDB 2.10 also does not natively support several alternative write protocols previously present in 1.x, such as Graphite, CollectD, OpenTSDB, Prometheus, and UDP. If your system ingests these protocols, deploy Telegraf as a translation layer to line protocol and verify the corresponding input/output plugins.

### 3.3. Verifying Authentication Before Routing Traffic to 2.x

InfluxDB 2.10 enforces authentication. If the legacy 1.x server ran with `auth-enabled = false`, never assume applications will continue writing anonymously after upgrading. Enable authentication and test credentials on the source before migrating. InfluxData documentation warns that when upgrading from a non-authenticated setup, client requests to 2.10 may be silently ignored without displaying explicit rejection errors.

With an automated `influxd upgrade`, InfluxDB 2.10 migrates non-admin 1.x users holding at least one privilege, along with their passwords and matching permissions, into the 1.x compatibility authorization store. Two groups are not automatically migrated:

- 1.x users with `admin = true`.
- Non-admin users with zero granted privileges.

Check on the source before upgrading:

```sql
SHOW USERS
SHOW GRANTS FOR "grafana-reader"
```

If dashboards use an admin account, create a read-only account prior to upgrading:

```sql
CREATE USER grafana-reader WITH PASSWORD '<password-from-secret-manager>'
GRANT READ ON "telemetry" TO "grafana-reader"
```

Substitute actual database and user names. Never put real passwords into committed scripts, tickets, or logs. Post-upgrade, inspect compatible authorizations via:

```bash
influx v1 auth list
```

If a user was not migrated or the source had auth disabled, create a compatible authorization on 2.x with exact required permissions. For example, granting read access to a bucket:

```bash
influx v1 auth create \
  --read-bucket <bucket-id> \
  --username grafana-reader
```

For write services, pass `--write-bucket <bucket-id>` for each bucket the service writes to. You can repeat `--read-bucket` or `--write-bucket` when a credential genuinely requires multiple buckets. Scope every authorization tightly to the consumer's role.

## 4. Phase 2 — Migrating Tokens and Permissions per Consumer

InfluxDB 2.x has two authentication concepts to distinguish:

- **2.x API token:** credential for the v2 API, CLI, v2 SDKs, and token-capable tools. Tokens belong to a user and carry resource permissions, usually bucket read/write permissions.
- **v1-compatible authorization:** username/password credentials for the 1.x compatibility API. Lets legacy clients keep using 1.x authentication conventions.

Neither credential type is the web UI login password. The username/password used to sign into the InfluxDB 2.x UI cannot replace compatibility API credentials.

When running `influxd upgrade`, eligible 1.x users/passwords and permissions migrate into the 1.x compatibility store. That does not mean every application already has a native 2.x API token. Services upgrading to v2 SDKs must be issued dedicated tokens with corresponding bucket read/write permissions.

### 4.1. Choosing the Right Credential Type

| Consumer | Recommended credential | Typical permission scope |
|---|---|---|
| v2 SDK/API metric writers | 2.x API token | Write access to designated bucket |
| v2 SDK/API readers | 2.x API token | Read access to queried buckets |
| Grafana using Flux | 2.x API token | Read access to buckets and query metadata |
| Unmodified v1 apps | v1-compatible authorization or Token-scheme token | Permissions on buckets targeted by DBRP mappings |
| Dashboards using InfluxQL | API token or v1-compatible username/password | Read-only access on corresponding buckets |
| Admin tools | Dedicated admin token | Grant admin permissions only to authorized operators |

Create a native API token with read/write access on a specific bucket via CLI:

```bash
influx auth create \
  --read-bucket <bucket-id> \
  --write-bucket <bucket-id> \
  --description "telemetry-api"
```

Dedicated read-only token for dashboards:

```bash
influx auth create \
  --read-bucket <bucket-id> \
  --description "grafana-readonly"
```

Commands use host, organization, and admin token from CLI config or environment variables. Use an admin token to issue new credentials, then store new tokens in a secret store. Never give an Operator token or All-Access token to an app that only needs to write one bucket or a dashboard that only reads.

### 4.2. Authenticating 1.x Apps During the Compatibility Phase

With the 1.x compatibility API, you can pass a token header:

```http
Authorization: Token <INFLUX_API_TOKEN>
```

Legacy clients supporting only username/password can use Basic authentication or query-string authentication with v1-compatible credentials. If an authorization has no separate password configured, a token can serve as the password under compatibility API rules. Avoid passing credentials in query strings whenever clients support headers, as URLs leak into access logs, proxy logs, and telemetry.

Example testing a write to the 1.x compatibility endpoint:

```bash
curl --request POST \
  "https://influxdb-v2.example:8086/write?db=telemetry&rp=autogen&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'temperature,site=hcm value=31.2 1735689600000000000'
```

`db=telemetry` and `rp=autogen` must match the created DBRP mapping. Use TLS in real environments; the example illustrates request structure rather than complete network hardening.

### 4.3. Token Lifecycle Management

Issue a separate token per application or workload group sharing identical permissions. Store tokens in a secret manager or deployment platform vault; applications receive tokens at runtime via environment variables or secret mounts. Avoid embedding tokens in source code, container images, dashboard JSON, sample files, or logs.

When rotating tokens, follow this sequence:

1. Create a new token with the exact required permissions.
2. Update the secret store and roll out a canary instance.
3. Verify the canary reads/writes cleanly with zero `401`/`403` errors.
4. Roll out remaining instances.
5. Observe long enough to confirm old credentials are no longer in use.
6. Revoke the old token and log owner, purpose, creation date, and revocation date.

Version note: starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. When `influxd` starts with hashing enabled, unhashed tokens are converted to hashes on disk and plaintext token strings cannot be recovered from the server. Clients holding plaintext tokens continue authenticating normally, but operators must save required tokens prior to the first 2.9 startup. This applies to 2.x token lifecycles during upgrades; do not confuse it with migrating 1.x usernames/passwords into v1-compatible authorizations.

## 5. Phase 3 — Migrating Applications and SDKs

### 5.1. Choosing a Migration Path per Service

For a legacy service, migration can occur in two small steps:

1. Point the endpoint to the 2.x server while keeping the 1.x client, InfluxQL, and DBRP mappings. This validates data flow, networking, and compatible authentication.
2. In a subsequent release, upgrade to the v2 SDK, v2 tokens, organization/bucket, and Flux if needed. At that point, the service drops its dependency on legacy database/RP concepts.

If the current client library supports compatibility endpoints, code can stay unchanged initially. However, support depth depends on language, package version, and which APIs the app calls. Check the exact library's documentation; do not assume every 1.x SDK method works simply because line protocol writes succeed.

InfluxDB v2 client libraries call `/api/v2` APIs and target InfluxDB 2.x. Several v2 libraries also support InfluxDB 1.8+ via compatibility endpoints introduced in 1.8. Legacy v1 clients calling `/write` and `/query` can continue working with the 2.x compatibility API when DBRP and authorizations are right. For libraries targeting InfluxDB 1.7 or earlier, verify maintenance status and compatibility independently.

### 5.2. Configuration Changes When Moving to v2 SDKs

When moving from v1 SDKs to v2 SDKs, configurations typically change as follows:

| 1.x SDK/API | 2.x SDK/API |
|---|---|
| 1.x server URL | InfluxDB 2.x URL, including scheme/host/port/TLS |
| Database | Bucket |
| Retention policy | Configured on bucket; no longer a separate storage parameter in v2 write calls |
| Username/password | API token |
| No organization in legacy model | Organization or organization ID |
| `/write` | `/api/v2/write` |
| `/query` with InfluxQL | `/api/v2/query` with Flux in v2 API |
| v1 writer/reader client | Matching v2 SDK writer/query client |

Switching SDKs does not automatically rewrite InfluxQL queries into Flux. If an app only writes line protocol, changes focus on endpoint, token, organization, and bucket settings. If the app reads data, convert queries and verify results separately.

### 5.3. Example Writing Data via v2 API

A v2 line protocol write request requires organization, bucket, and precision:

```bash
curl --request POST \
  "https://influxdb-v2.example:8086/api/v2/write?org=observability&bucket=telemetry&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=hcm value=31.2 1735689600000000000'
```

An easily missed difference is `bucket` and `org` replacing `db` and `rp`. Check timestamp precision; sending nanosecond timestamps under another precision shifts data drastically in time. Verify measurement, tag set, field types, and timestamps after migrating.

Concise Go v2 client example:

```go
package main

import (
	"context"
	"log"
	"os"
	"time"

	influxdb2 "github.com/influxdata/influxdb-client-go/v2"
)

func main() {
	url := "https://influxdb-v2.example:8086"
	token := os.Getenv("INFLUX_TOKEN")
	org := "observability"
	bucket := "telemetry"

	client := influxdb2.NewClient(url, token)
	defer client.Close()

	writeAPI := client.WriteAPIBlocking(org, bucket)
	point := influxdb2.NewPoint(
		"temperature",
		map[string]string{"site": "hcm"},
		map[string]interface{}{"value": 31.2},
		time.Now(),
	)

	if err := writeAPI.WritePoint(context.Background(), point); err != nil {
		log.Fatalf("write point: %v", err)
	}
}
```

The example uses a blocking writer so write errors return immediately at the call site. With asynchronous writers, configure error handlers, monitor buffers, and flush/close cleanly at application shutdown to avoid losing buffered batches. Never log tokens or full headers during error handling.

### 5.4. Migrating Data Reads and Query Language

To keep InfluxQL during transition, continue using `/query` and DBRP mappings. To switch to the native v2 API, rewrite queries in Flux and query buckets directly. Example:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "temperature")
  |> filter(fn: (r) => r.site == "hcm")
  |> filter(fn: (r) => r._field == "value")
  |> last()
```

Compare legacy and new query outputs over identical time ranges, timezones, filters, and aggregates. Check differences in data types, null/missing fields, grouping, result ordering, row limits, and timestamp precision. A query returning HTTP success is insufficient proof of equivalent business results.

### 5.5. Migrating Telegraf and Data-Writing Agents

Telegraf is a critical consumer because output configs are often deployed independently of applications. During compatibility, `outputs.influxdb` can continue using database/RP and v1-compatible credentials. When switching to native v2, use `outputs.influxdb_v2` with URL, token, organization, and bucket.

Example v2 output configuration:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb-v2.example:8086"]
  token = "$INFLUX_TOKEN"
  organization = "observability"
  bucket = "telemetry"
```

Verify your Telegraf version supports the configured plugin and how environment variables expand in the runtime environment. If Telegraf writes through proxies or internal TLS, verify CA/certificate chains and DNS from the host running the agent. Monitor buffers, dropped metrics, retries, and flush times after changing outputs.

## 6. Phase 4 — Migrating Dashboards and Visualization

Dashboards are usually read-only consumers yet carry high operational impact because multiple teams rely on them. Keeping existing dashboards working via the compatibility API minimizes changes in the first wave. Once data and permissions stabilize, decide whether to convert queries to Flux or switch dashboarding platforms.

### 6.1. Retaining Existing InfluxQL Dashboards

InfluxDB OSS 2.10 docs confirm existing dashboards and visualization tools can keep querying via the 1.x compatibility API `/query`. DBRP mappings created during upgrade route InfluxQL queries to buckets. If a dashboard used an admin account on source, replace it with a read-only user authorized on the displayed databases/buckets.

In Grafana, when selecting InfluxDB OSS 2.x with InfluxQL, the datasource requires:

- URL of the 2.x server.
- Query language set to InfluxQL.
- Database name mapped via DBRP.
- Token or v1-compatible username/password.

If using token authentication, Grafana expects the token value in the password field; the user field can be an arbitrary string per datasource guidelines. If using username/password, use a v1-compatible authorization, never InfluxDB 2.x UI login credentials. Click Save & Test and test a panel with a simple query first.

Every database/RP used by a dashboard must map to the right bucket. A panel may execute without error yet read wrong data if the default datasource points to the wrong database or RP. Check multi-datasource dashboards, template variables, annotations, and alert queries as well.

### 6.2. Converting Dashboards to Flux

If choosing Flux, the Grafana datasource needs organization, default bucket, and API token. Queries must read buckets via `from(bucket: ...)`, then filter time range, measurement, tags, and fields. When converting InfluxQL to Flux, audit:

- `WHERE time` and matching `range`, especially start/stop bounds.
- Tag/field conditions, string comparisons, and data types.
- Grouping, aggregation, selectors, and downsampling.
- Dashboard variables substituting database, RP, measurement, tag, or field.
- Legends, aliases, measurement units, null handling, and series order.
- Alert rules, annotations, and variable-repeated panels.

Do not assume queries convert automatically simply by flipping a query language dropdown. Convert one representative panel, compare outputs over identical time spans, and then roll out the pattern to similar panels.

InfluxDB 2.10 UI Data Explorer focuses on Flux and provides no direct InfluxQL querying in the UI. To retain InfluxQL dashboards, use Grafana or Chronograf with the compatibility API. Dashboard definitions, datasource settings, and query languages are distinct pieces; compatibility API queries succeeding does not mean all dashboard assets or alerts have migrated to the new model.

### 6.3. Dashboard Permissions

Create read-only credentials for dashboards. Tokens should only grant read access to relevant buckets and query metadata. With InfluxQL, use read-only v1-compatible authorizations. Never share Telegraf or backend service write tokens with Grafana.

Test from Grafana:

1. `Save & Test` succeeds.
2. A panel running a simple InfluxQL/Flux query returns data.
3. Time pickers, refresh intervals, and template variables work.
4. Dashboards spanning multiple databases/RPs or buckets are verified individually.
5. Read-only dashboard credentials are rejected if attempting bucket writes.

## 7. Phase 5 — Canary, Cutover, and Rollback

### 7.1. Choosing a Small-Scope Canary

Select a service with a clear owner, moderate load, and verifiable expected output. Switch that service's endpoint/credentials to 2.x, then confirm:

- Requests write to the right bucket or DBRP.
- Data lands with exact measurement, tags, fields, and timestamps.
- Read queries return results equivalent to source.
- No abnormal spikes in auth errors, timeouts, retries, full buffers, or dropped points.
- Server CPU, memory, disk, write latency, and query latency stay within operational limits.

Expand to the next group only after the canary stays stable long enough to cover write cycles, batch jobs, and periodic queries of that consumer.

### 7.2. Dual-Write and Data Reconciliation

If dual-write is needed during transition, write the same logical event to both systems with identical measurement, tag set, field set, and timestamp. Track errors independently per destination; success on one target does not imply success on the other.

Prevent two pipelines from inadvertently double-writing into a single target bucket. InfluxDB identifies points by measurement, tag set, and timestamp; rewriting the same identity merges/overwrites fields under duplicate point rules. This can mask retry bugs or split-brain writers. Clearly designate which consumer is authoritative at every stage.

Reconcile data using repeatable criteria:

| Criterion | How to compare |
|---|---|
| Time span | Min/max timestamps within identical windows |
| Representative metrics | Count, min, max, mean, or last by measurement/field |
| Grouping | Compare across tags like site, device, region |
| Latency | Delay from event generation to query visibility |
| Completeness | Detect gaps relative to ingest and batch schedules |
| Write errors | HTTP errors, retries, dropped points, buffer backlogs |

Do not compare only bucket-wide point totals; measurements or tags can diverge while grand totals appear close.

### 7.3. Wave-Based Cutover

A manageable cutover sequence is typically:

1. Switch one canary writer and verify landed data.
2. Switch peer writers in controlled waves.
3. Switch readers/API consumers after verifying target data.
4. Switch dashboard and alert datasources after verifying queries.
5. Monitor all legacy streams; revoke credentials and shut down old endpoints only when zero dependent consumers remain.

In every wave, record old endpoints, old secret references, config versions, and cutover timestamps. If incidents occur, revert consumer configs to legacy endpoints following rehearsed procedures.

Rolling back after writing to 2.x requires a data plan. Reverting to 1.x without syncing post-cutover points leaves dashboards and apps missing recent data. Before cutover, decide how to handle that window: keep dual-write running during rollback, replay line protocol from target, or execute a tested reconciliation/backfill procedure. Never delete source data or revoke old credentials before the rollback window closes.

## 8. Post-Wave Verification

Use an identical checklist across every consumer wave for consistent comparison.

| Layer | Check | Pass criterion |
|---|---|---|
| Connectivity | DNS, TCP, TLS, URL, port | Consumer reaches the right instance |
| Authentication | Token or v1 authorization | Valid credential, zero `401` errors |
| Authorization | Test read/write per role | Authorized actions succeed; out-of-scope actions denied |
| Routing | DBRP or org/bucket | Writes and queries hit the right bucket |
| Data | Measurement, tags, fields, timestamps | Zero schema or precision mismatches |
| Queries | InfluxQL/Flux | Equivalent results over identical time ranges |
| Performance | Latency, throughput, queues/buffers | No degradation beyond operational thresholds |
| Dashboards | Panels, variables, alerts | Render and alert accurately |
| Recovery | Rollback/replay | Recoverable without dropping time windows |

A wave is marked complete only when application owners, data owners, and operations all sign off. Record SDK version, URL, credential type, bucket, query language, cutover timestamp, and test outcomes in deployment records.

## 9. Common Errors When Migrating Applications and Dashboards

| Symptom | Possible cause | How to investigate |
|---|---|---|
| 401 Unauthorized | Wrong/expired token, missing header, or UI password used by mistake | Check secret reference, `Authorization` scheme, and API type called |
| 403 Forbidden | Valid credential lacking bucket or metadata permissions | Check read/write bucket scopes and v1 authorization grants |
| 404 or empty query | Wrong URL, database/RP missing DBRP mapping, or empty bucket | Check endpoint, `influx v1 dbrp list`, and target bucket |
| Writes succeed yet dashboard is empty | Dashboard queries different DBRP or query uses wrong time range | Cross-check DB/RP, mappings, time picker, and direct queries |
| Timestamps far off current time | Client sends precision differing from `precision` parameter | Inspect nanosecond/microsecond/millisecond/second in writer |
| Panels fail after converting to Flux | Queries, variables, or group keys not translated equivalently | Inspect each panel over same time range, tag filters, and aggregates |
| Dashboards denied post-upgrade | Dashboard relied on an unmigrated admin user | Create read-only user/token and update datasource |
| Legacy app fails to authenticate | Source lacked auth or v1 authorization was not created | Create compatible authorization and update client config |
| Write batches lost on restart | Async writer not flushed/closed or buffer overflowed | Fix writer lifecycle, error handlers, retries, and buffer metrics |
| Rollback leaves gap in recent data | Legacy source missed points written after cutover | Replay or sync post-cutover interval before reverting |

If using query-string authentication, credentials can leak into access logs, proxy logs, or URL history. Switch to header authentication wherever clients support it and rotate tokens if secret exposure is suspected.

## 10. Example Migration Plan for a Telemetry System

Suppose a system has three consumers: `collector` using Telegraf to write, `telemetry-api` using the Go SDK to read/write, and Grafana running InfluxQL dashboards.

| Wave | Consumer | Change | Verify before proceeding |
|---|---|---|---|
| Prep | Entire system | Inventory DB/RP, SDKs, URLs, credentials; create buckets and DBRPs; verify auth | Mappings, retentions, and permissions accurate |
| 1 | Grafana | Keep InfluxQL, switch URL and datasource credentials to read-only v1 auth/token | Save & Test, panels, variables, alerts |
| 2 | Telegraf | Switch output to `outputs.influxdb_v2` and bucket write token | Buffers, dropped metrics, write latency, points in bucket |
| 3 | `telemetry-api` writer | Upgrade Go SDK to v2, configure org/bucket/token | Write errors, schemas, timestamps, reconciliation queries |
| 4 | `telemetry-api` reader | Convert InfluxQL queries to Flux by use case | Business results and latency |
| 5 | Cleanup | Revoke unused v1 credentials, retire legacy endpoints per plan | Zero requests from legacy consumers; rollback window closed |

This order is illustrative. If dashboards are mission-critical operational displays, you can keep them stable while monitoring canary writers. If Grafana relied on an admin account, replace it with read-only credentials before switching the datasource. If read/write services depend on complex queries, splitting writer and reader migrations into two releases may be safest.

## 11. Deployment Checklist

### Pre-Migration

- [ ] Inventoried applications, SDKs, Telegraf, dashboards, alerts, and scripts.
- [ ] Recorded endpoints, API paths, query languages, DB/RPs, and permissions per consumer.
- [ ] Verified target InfluxDB version and compatibility of each client library.
- [ ] Created/verified DBRP mappings and target buckets.
- [ ] Enabled and tested authentication; identified users that will not auto-migrate.
- [ ] Provisioned least-privilege credentials for writers, readers, and dashboards.
- [ ] Stored required tokens/secrets in a secret manager and defined rotation procedures.
- [ ] Prepared test data, baseline queries, and rollback criteria.

### During Migration

- [ ] Migrated a single canary consumer first.
- [ ] Verified DNS, TLS, endpoints, tokens, and access permissions.
- [ ] Confirmed written points land in right buckets with accurate timestamps/fields/tags.
- [ ] Compared legacy/new queries over identical time ranges.
- [ ] Monitored latency, write errors, retries, buffers, dropped metrics, and server load.
- [ ] Switched dashboards and alerts after verifying datasources.
- [ ] Recorded cutover timestamps and rollback data replay steps.

### Post-Migration

- [ ] Confirmed zero consumers remain on legacy endpoints/credentials.
- [ ] Revoked legacy tokens and authorizations by verified group.
- [ ] Archived mappings, token owners, SDK versions, and datasource configs.
- [ ] Closed rollback window and handled legacy source per retention policy.

## 12. Technical Conclusion

In an InfluxDB 1.x to 2.x migration, the 1.x compatibility API and DBRP mappings bridge legacy applications, SDKs, and dashboards. That bridge lets you shift traffic wave by wave while other consumers keep operating. When upgrading natively to v2 SDKs/APIs, connection settings shift to tokens, organizations, and buckets; read queries may need rewriting into Flux. Access permissions must match each consumer's role, especially read-only dashboards and write-only apps.

Cutover is safe only after verifying writes, query results, permissions, performance, and how post-cutover data is handled during rollback. Only then should legacy credentials be revoked and the compatibility period concluded.

## References

- [InfluxDB OSS v2 — Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — user migration, dashboard compatibility, authentication, and upgrade limitations.
- [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — DBRPs, authorizations, buckets, and manual migration steps.
- [InfluxDB OSS v2 — InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — `/query`, `/write`, and compatible authentication mechanisms.
- [InfluxDB OSS v2 — Use Grafana with InfluxDB OSS](https://docs.influxdata.com/influxdb/v2/tools/grafana/) — configuring Flux/InfluxQL datasources, tokens, and v1 authorizations.
- [InfluxDB OSS v2 — Use InfluxDB client libraries](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/) — client libraries supporting the v2 API.
- [InfluxDB OSS v2 — Go client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/go/) — configuring URL, token, organization, bucket, and writing data in Go.
- [InfluxDB OSS v2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/security/tokens/) — token types, permissions, and token hashing from v2.9.
- [InfluxDB OSS v2 — `influx auth create`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/) — creating bucket-scoped API tokens.
- [InfluxDB OSS v2 — `influx v1 auth create`](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/auth/create/) — creating 1.x-compatible authorizations.
- [InfluxDB OSS v2 — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/get-started/query/) — differences between Flux and InfluxQL in 2.x.
- [InfluxDB OSS v2 — Tools and integrations](https://docs.influxdata.com/influxdb/v2/tools/) — Grafana, Chronograf, and integrations.
