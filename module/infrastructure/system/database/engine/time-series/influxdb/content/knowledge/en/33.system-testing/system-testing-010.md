# Testing Authorization, Retention, and Recovery in Isolated Environments

> **Chapter:** System Testing  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — mastering how to organize and query time-series data in InfluxDB for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and appropriate query languages; practicing collection with Telegraf, data retention, alerting, and operational optimization.

## 1. Objectives and Testing Scope

Authorization, retention, and recovery testing must prove three independent properties:

1. **Authorization:** an identity can perform only granted actions; out-of-scope operations must be rejected.
2. **Retention:** data within the retention period remains queryable; expired data is no longer returned per version semantics; physical deletion timing is verified separately.
3. **Recovery:** from a verified backup, required data and metadata can be restored into a test instance/namespace, and post-restore data matches the snapshot baseline.

This lesson applies to InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core, and InfluxDB 3 Enterprise. Do not share one command set across generations: v1 grants permissions by database and user/password; v2 grants permissions via API tokens per organization/bucket; v3 Core uses tokens and an ABAC model; v3 Enterprise 3.12 adds multi-user authentication and opt-in RBAC. <sup>[1], [2], [3], [4]</sup>

System testing does not replace application testing. It verifies InfluxDB's behavior, configuration, and operational procedures at API/CLI/storage boundaries. A test passes only when evidence covers both permitted actions and rejected actions, and when restored data is independently reconciled.

## 2. Safety Rules and Isolated Environments

### 2.1. Create a Separate Failure Domain

Run tests in one of the following environments:

- A dedicated container/VM with its own volumes and ports;
- A dedicated test instance with dedicated database/bucket/prefixes;
- A test namespace or project with isolated IAM and object storage.

Never point test scripts at production endpoints, never reuse operator/admin tokens or live application tokens, and never run `DROP DATABASE`, `DROP RETENTION POLICY`, `influx delete`, `restore`, or overwrite operations on live data.

Before testing, record:

- Generation, edition, patch version, and storage engine;
- Test instance URL/port, database/bucket, and node/cluster ID if applicable;
- Auth configuration, token type, role, or user under test;
- Active retention and shard-group duration (if used by that generation);
- Object store type, backup path, and matching restore procedure;
- UTC timestamps, target RPO/RTO, and verification dataset list.

### 2.2. Identifiable Resource Naming

Use a unique prefix for test runs, for example:

| Resource | Illustrative Name |
| --- | --- |
| Database/bucket | `system_test_2026` |
| Authorization measurement/table | `auth_probe` |
| Retention measurement/table | `retention_probe` |
| Recovery measurement/table | `restore_probe` |
| Identifying tag | `test_run=st010` |
| Reader user | `qa_reader` |
| Writer user | `qa_writer` |
| Read token | `qa-read-only-st010` |
| Write token | `qa-write-only-st010` |
| Backup | `st010-baseline` |

Do not use generic names like `test`, `temp`, or `backup` in shared environments where collisions with others can occur.

### 2.3. Preparing Deterministic Data Fixtures

Load a small dataset with fixed timestamps and distinguishing tags:

```text
auth_probe,env=isolated,test_run=st010,host=db-a value=10i 1796601600000000000
auth_probe,env=isolated,test_run=st010,host=db-b value=20i 1796601660000000000
auth_probe,env=isolated,test_run=st010,host=db-a value=30i 1796601720000000000
retention_probe,env=isolated,test_run=st010,host=db-a value=40i 1796601780000000000
restore_probe,env=isolated,test_run=st010,host=db-a value=50i 1796601840000000000
```

This is an example line protocol fixture for InfluxDB 1.x/2.x compatibility APIs; adjust measurement, bucket, and precision to match the endpoint under test. For InfluxDB 3, write into a test database/table using a supported write API. Record point count, fields, tag sets, min/max timestamps, and sentinel values before backup as the post-restore comparison baseline.

### 2.4. Minimum Test Matrix

| Group | Test Case | Expected Result |
| --- | --- | --- |
| Authentication | Missing token, invalid token, wrong password | Rejected when authentication is enabled |
| Read scope | Read-only account/token | Queries succeed; writes rejected |
| Write scope | Write-only account/token | Writes succeed; data queries rejected |
| Resource scope | Token for database/bucket A accesses B | Rejected |
| Privilege escalation | Standard identity calls admin API | Rejected |
| Revocation | Revoke token then reuse it | New requests rejected |
| Retention | In-retention vs out-of-retention points | Distinguished accurately per version semantics |
| Retention physical cleanup | Wait for enforcement/compaction | Expired data cleaned up per engine cycle |
| Backup integrity | Backup has manifest/checksum and metadata | Readable, identifies version and timestamp |
| Restore | Restore into isolated target | Sentinel data and target metadata verified |

## 3. Testing Authorization on InfluxDB 1.x

### 3.1. Confirm Authentication Is Actually Enabled

In InfluxDB 1.x OSS, authentication is disabled by default. When disabled, credentials sent in requests are ignored and every client gets full privileges; testing users/passwords in that state yields false passes. Enable `[http].auth-enabled = true`, create at least one admin user, and verify unauthenticated requests are rejected before running role tests. <sup>[1]</sup>

Create a dedicated database and retention policy for the test:

```sql
CREATE DATABASE "system_test_2026";

CREATE RETENTION POLICY "rp_test_1h"
ON "system_test_2026"
DURATION 1h
REPLICATION 1
SHARD DURATION 1h;

SHOW RETENTION POLICIES ON "system_test_2026";
```

On single-node InfluxDB OSS, replication factor creates no extra replicas; use `REPLICATION 1`. A new retention policy has a minimum duration of one hour. <sup>[5]</sup>

### 3.2. Creating Reader and Writer Users

Run with an admin user inside the isolated instance:

```sql
CREATE USER "qa_reader" WITH PASSWORD 'Reader-Test-Only';
CREATE USER "qa_writer" WITH PASSWORD 'Writer-Test-Only';

GRANT READ ON "system_test_2026" TO "qa_reader";
GRANT WRITE ON "system_test_2026" TO "qa_writer";

SHOW GRANTS FOR "qa_reader";
SHOW GRANTS FOR "qa_writer";
```

Verify the following matrix:

| Identity | `SELECT` from test DB | Write Line Protocol | Create/drop DB or retention policy |
| --- | --- | --- | --- |
| Admin | Allowed | Allowed | Allowed |
| `qa_reader` | Allowed | Denied | Denied |
| `qa_writer` | Denied | Allowed | Denied |
| No credentials | Denied | Denied | Denied |

Do not grant `ALL` to reader/writer simply for test convenience; the goal is proving least-privilege per database. `READ`, `WRITE`, and `ALL` permissions for non-admin users are managed per database. <sup>[1]</sup>

### 3.3. Running Positive and Negative Tests

Query as reader:

```bash
curl --fail-with-body --user "qa_reader:Reader-Test-Only" \
  --get "http://localhost:8086/query" \
  --data-urlencode "db=system_test_2026" \
  --data-urlencode "q=SELECT * FROM auth_probe"
```

Write as writer (adjust measurement/tags to match your fixture):

```bash
curl --include --user "qa_writer:Writer-Test-Only" \
  --request POST \
  "http://localhost:8086/write?db=system_test_2026&rp=rp_test_1h&precision=ns" \
  --data-binary 'auth_probe,env=isolated,test_run=st010 value=1i'
```

Then run negative tests:

- Use `qa_reader` to call the write endpoint: must return an authorization error.
- Use `qa_writer` to query the database: must return an authorization error.
- Use an ungranted user to read/write: must be rejected.
- Use a non-admin user to `CREATE DATABASE`, `DROP DATABASE`, `CREATE RETENTION POLICY`, or `DROP RETENTION POLICY`: must be rejected.
- Revoke `READ`/`WRITE` grants and confirm subsequent requests reflect the updated permissions.

Save status codes, sanitized response bodies, and corresponding server logs. Never treat an empty HTTP 200 query response as proof data was returned; verify row counts and contents.

### 3.4. Testing Retention Policies and Deletion Behavior

List retention policies and confirm the test policy has the expected duration and default flag:

```sql
SHOW RETENTION POLICIES ON "system_test_2026";
```

Write two point sets: one inside the one-hour window, one with timestamps already past expiry. Monitor queries before and after retention enforcement runs. InfluxDB 1.x manages retention by shard group; actual retention duration depends on shard-group duration. For RP durations shorter than two days, default shard-group duration is one hour. <sup>[5]</sup>

In a separate test, verify `ALTER RETENTION POLICY` changes duration/default effectively. Do not use `DROP RETENTION POLICY` casually: it permanently removes all measurements and data stored under that policy. If testing deletion, operate strictly on RPs prefixed with `system_test_` and double-check the target database immediately before execution. <sup>[5]</sup>

### 3.5. Testing Backup/Restore on v1

InfluxDB OSS 1.13 supports portable and legacy backup formats. The portable format fits 1.5–1.13 and Enterprise; legacy format mainly serves older 1.x compatibility. Backup utilities skip the WAL and in-memory cache, so un-flushed points must be factored into RPO calculations. <sup>[6]</sup>

Example backing up a test database:

```bash
influxd backup -portable \
  -db system_test_2026 \
  /backup/st010-v1
```

Restore into a renamed database on the test instance:

```bash
influxd restore -portable \
  -db system_test_2026 \
  -newdb system_test_2026_restore \
  /backup/st010-v1
```

Portable backup/restore uses the RPC service (default `127.0.0.1:8088`) and requires the target InfluxDB to be running. Restoring directly into an already-existing database is unsupported; use `-newdb` or a separate target instance. Run offline restores with legacy format only per that version's stopped-service and data/meta directory instructions. <sup>[6]</sup>

After restoring, check `SHOW DATABASES`, `SHOW RETENTION POLICIES`, point counts, min/max timestamps, measurements, and sentinel tags/fields. Never conclude a restore succeeded just because the command exited 0.

## 4. Testing Authorization and Retention on InfluxDB OSS 2.x

### 4.1. Creating a Short-Retention Bucket

In InfluxDB 2.x, data is stored in buckets under an organization. Create a test bucket with a one-hour retention:

```bash
influx bucket create \
  --org system-test \
  --name st010-retention \
  --retention 1h

influx bucket list --org system-test
```

Record the bucket ID for bucket-scoped permissions. Minimum bucket retention is one hour; `0` means infinite retention. <sup>[7]</sup>

### 4.2. Creating Separate Read and Write Tokens

Use an operator token or authorization-managing token to create two tokens:

```bash
influx auth create \
  --org system-test \
  --read-bucket "$BUCKET_ID"

influx auth create \
  --org system-test \
  --write-bucket "$BUCKET_ID"
```

The CLI prints raw tokens once; store them in the test environment's secret store and exclude them from logs/artifacts. Read/Write tokens can be scoped to specific buckets; All Access applies across an organization, while Operator grants system-wide access. <sup>[2], [8]</sup>

Run tests:

| Token | Query granted bucket | Write granted bucket | Query/write other bucket |
| --- | --- | --- | --- |
| Read-only | Allowed | Denied | Denied |
| Write-only | Denied | Allowed | Denied |
| All Access | Allowed within org | Allowed within org | Cannot cross orgs |
| Operator | Allowed system-wide | Allowed system-wide | Allowed |
| Missing/invalid token | Denied | Denied | Denied |

Example write with a write-only token:

```bash
curl --include --request POST \
  "http://localhost:8086/api/v2/write?org=system-test&bucket=st010-retention&precision=ns" \
  --header "Authorization: Token $WRITE_TOKEN" \
  --data-binary 'auth_probe,env=isolated,test_run=st010 value=1i'
```

Query with the read token via Flux API:

```bash
curl --include --request POST \
  "http://localhost:8086/api/v2/query?org=system-test" \
  --header "Authorization: Token $READ_TOKEN" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/vnd.flux" \
  --data 'from(bucket: "st010-retention") |> range(start: -1h)'
```

Send the same query with `WRITE_TOKEN` to verify queries are rejected. Send a write with `READ_TOKEN` to verify writes are rejected. Distinguish HTTP `401` (missing/bad credentials) from `403` (authenticated but insufficient permissions) per the version under test.

### 4.3. Testing Retention and Data Deletion

Bucket retention is configured at the bucket level. Retention enforcement in OSS 2.x deletes shard groups, not individual points. An expired point can remain queryable until the entire shard group containing it falls past retention and the retention service drops the shard group. Therefore, do not expect disk usage to drop the instant the clock crosses retention. <sup>[9]</sup>

Test sequence:

1. Write a point with a timestamp inside the one-hour window.
2. Write a point with an expired timestamp into a separate measurement.
3. Query both and record results right after writing.
4. Wait for retention enforcement to run and old shard groups to expire.
5. Re-query to confirm the shard group was dropped and expired points no longer return.
6. Confirm newer points within retention remain intact.

For manual deletion tests, use a test bucket and explicit time bounds:

```bash
influx delete \
  --bucket st010-retention \
  --start '2026-12-01T00:00:00Z' \
  --stop '2026-12-02T00:00:00Z' \
  --predicate '_measurement="retention_probe" AND test_run="st010"'
```

Never omit the predicate when intending to delete only one measurement/tag set: omitting the predicate deletes every point in the bucket within the specified time range. <sup>[10]</sup>

### 4.4. v2 Backup and Full Restore

InfluxDB OSS 2.x uses `influx backup` and `influx restore` CLI commands to back up data and metadata. Back up to a dedicated directory:

```bash
influx backup /backup/st010-v2 \
  --host http://localhost:8086 \
  -t "$OPERATOR_TOKEN"
```

To test restore, use a disposable 2.x instance. For full restores, the operator token on the target must match the source operator token so subsequent metadata and data restore steps authenticate cleanly:

```bash
influx restore --full \
  --operator-token "$OPERATOR_TOKEN" \
  /backup/st010-v2
```

If backups were taken from InfluxDB 2.9.0+ with token hashing enabled, full restore requires CLI v2.8.0+ and `--operator-token`. From 2.9.0 onward, token hashing is enabled by default; legacy raw tokens cannot be recovered from hashes, so back up required operator tokens before starting upgrades. Never run full restore against a live user-facing instance: it replaces target metadata. <sup>[11], [12]</sup>

After restoring, check buckets/orgs, retention, authorizations, required tasks/dashboards, and sentinel data. When testing single-bucket restores instead of full restores, use the bucket-rename option to avoid overwriting existing buckets; do not assume restores merge into existing buckets.

## 5. Testing Authorization and Retention on InfluxDB 3 Core

### 5.1. Confirming Token Authentication

InfluxDB 3 Core enables authorization by default. CLI and HTTP APIs require valid tokens; admin tokens have full access. The first operator token is named `_admin` and cannot be deleted like regular tokens. <sup>[3], [13]</sup>

In a Core test instance:

```bash
influxdb3 create token --admin
```

Save the raw token immediately when returned. Test three cases:

- No token: CLI/API operations requiring authorization must be rejected.
- Invalid or revoked token: requests rejected.
- Valid admin token: can create databases, write/read data, and run supported admin operations.

The InfluxDB 3 Core CLI currently documents creating tokens with the `--admin` option; do not apply Enterprise's database-scoped resource-token syntax to Core. If tests require separated read/write permissions, run against an edition supporting resource tokens or align tests with the actual capabilities of the Core release running. <sup>[13]</sup>

### 5.2. Testing Database Retention

InfluxDB 3 Core sets retention at the database level. Create a test database with one-hour retention:

```bash
influxdb3 create database \
  --retention-period 1h \
  system_test_2026
```

Key rules:

- Default retention is infinite; use `none` to express no expiration.
- Supported units are `h`, `d`, `w`, `mo`, and `y`; do not use minutes or seconds.
- Minimum effective period is one hour.
- Database retention period in Core can be set only at database creation and cannot be edited later.
- Values `0h` or `0d` cause all data to be filtered out at query evaluation time; they do not mean infinite like in v1/v2.

Expired points are filtered from queries immediately at query time, though physical files may remain in object storage until retention enforcement cleans them up. Verify query results and storage/object listings separately; those two signals do not necessarily change simultaneously. <sup>[14]</sup>

To test changing retention in Core, do not attempt calling a database update API. Create a second test database with another duration, or create a new database and migrate fixtures to it. This is expected behavior, not a permission error. <sup>[14]</sup>

### 5.3. Testing Core Backup/Restore

InfluxDB 3 Core has no built-in backup/restore command. Data and metadata live in object storage; backup is an ordered object-copy procedure. Never use the `memory` object store for recovery tests because data in it is non-persistent. <sup>[15]</sup>

With a filesystem object store, use a dedicated data directory and node ID for testing. During backup, execute during downtime or low load and copy in this order:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

During restore, stop the server and restore in this order:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Restores overwrite target data. Verify the target object-store prefix, node ID, backup date, and checksum/manifest before starting. After restarting the test instance, query sentinels, inspect schemas/tables, and verify min/max timestamps. Never share object-store prefixes with nodes serving other workloads. <sup>[15]</sup>

## 6. Testing Authorization, Retention, and Recovery on InfluxDB 3 Enterprise

### 6.1. Testing Database Resource Tokens

InfluxDB 3 Enterprise supports database/resource tokens scoped for read and write permissions. Create a read-only token for the test database:

```bash
influxdb3 create token \
  --permission "db:system_test_2026:read" \
  --name "qa-read-st010" \
  --token "$ADMIN_TOKEN"
```

Create a write-only token:

```bash
influxdb3 create token \
  --permission "db:system_test_2026:write" \
  --name "qa-write-st010" \
  --token "$ADMIN_TOKEN"
```

Verify the read token can query the test database but cannot write; the write token can write but cannot query; tokens for database A cannot access database B. Raw tokens display only at creation; store them in the test secret store and revoke them afterward. <sup>[16]</sup>

### 6.2. Testing Multi-User RBAC in Enterprise 3.12+

Multi-user authentication and RBAC are officially supported starting in Enterprise 3.12, disabled by default. Enable in the test instance with `--user-auth-type basic` or `--user-auth-type oauth`; basic sign-in requires a PKCS#1 JWT signing key. Existing `apiv3_` workflow tokens are unaffected by enabling RBAC. <sup>[4]</sup>

Create test users and assign built-in roles:

| Role | Permitted Actions | Must Be Rejected |
| --- | --- | --- |
| Admin | Full access; manage users, roles, tokens, and databases | No built-in role restrictions |
| Auditor | List/describe databases; read token, user, and role metadata | Cannot query data, cannot write data |
| Member | Query/write data; create databases; create/read/delete tokens; read users/roles | Cannot delete databases; cannot manage users, roles, or admin tokens |

Auditors and Members cannot access system endpoints like `health`, `metrics`, `ping`, `ready` and cannot query `_internal`. Therefore, Auditor tests should use metadata list/describe calls only, not data `SELECT`s as positive tests. <sup>[3]</sup>

Additional tests:

- Users without valid sessions/JWTs must be rejected.
- Auditors querying/writing data must be rejected.
- Members can create databases and query/write permitted data; deleting databases and managing users/roles must be rejected.
- Admins can execute administrative actions in the test instance.
- Test `apiv3_` tokens before and after enabling RBAC to confirm workflow tokens are not confused with JWT sign-ins.

A boundary to include in security tests: users permitted to create resource tokens can create tokens with broader database scopes than their own database role. Do not grant token-creation privileges to untrusted users; run this negative/positive verification only on an isolated instance and document it as a known model boundary. <sup>[3]</sup>

### 6.3. Testing Database and Table Retention

Enterprise supports retention at both database and table levels. Table retention overrides database retention for that specific table. Retention is enforced at query time; expired points cease appearing in queries even though Parquet files may remain until retention enforcement and compaction clean them up. <sup>[17]</sup>

Illustrative scenario:

```bash
# Default database retention: 90 days
influxdb3 create database --retention-period 90d system_test_2026

# Table metrics kept only 7 days
influxdb3 create table \
  --database system_test_2026 \
  --tags sensor_id \
  --retention-period 7d \
  metrics
```

Verify:

- Points older than 7 days in `metrics` are no longer returned.
- Tables without explicit retention use the 90-day database retention.
- Updating database retention takes effect on tables inheriting the database policy.
- Tables with their own retention preserve that policy when database retention changes.

Enterprise allows updating database retention after creation, but does not support updating table retention after table creation. Supported duration units are `h`, `d`, `w`, `mo`, `y`; do not use `m` or `s`. Values `0h`/`0d` filter data immediately at query time, unlike v1/v2 where zero duration means infinite. <sup>[17]</sup>

### 6.4. Testing Enterprise Backup/Restore

Select the procedure matching the active storage engine, not just the image tag:

| Storage Engine | Procedure |
| --- | --- |
| Upgraded storage engine | Use built-in backup/restore CLI/API; requires a node with compaction and an admin/operator token |
| Legacy Parquet engine | Use Enterprise's manual object-storage procedure in exact file order |

On the upgraded storage engine, backup/restore must be enabled via the corresponding storage-engine flag/config and must run on a compactor node (including `mode=all` nodes). Backup/restore endpoints execute asynchronously; poll status until `completed` or `failed`. Only one restore may run across the entire cluster at a time. <sup>[18]</sup>

Example initiating backup on an Enterprise test instance:

```bash
influxdb3 create backup \
  --name st010-baseline \
  --token "$ADMIN_TOKEN"

influxdb3 status backup \
  --name st010-baseline \
  --token "$ADMIN_TOKEN"
```

Run these commands only after verifying the instance uses the upgraded storage engine and the target node runs compaction. If the API returns `503`, check node roles/engine before assuming a permissions bug. For clusters still running the legacy Parquet engine (initialized on 3.10 or earlier without storage upgrade), follow Enterprise's manual object-storage backup/restore procedure rather than mechanically copying Core's ordering. <sup>[18], [19]</sup>

After restoring, verify sentinel data, schema/catalog, retention policies, node status, and access controls. Re-provision or verify secrets/tokens per separate procedures; never assume all external credentials outside the object store were restored automatically.

## 7. End-to-End System Test Scenarios

### 7.1. Identified Test Case Suite

| ID | Generation | Precondition | Action | PASS Condition |
| --- | --- | --- | --- | --- |
| AUTH-01 | All | Auth enabled | Call API without token | Request rejected |
| AUTH-02 | All | Valid token | Query/write within scope | Permitted action succeeds |
| AUTH-03 | v1/v2/v3 Enterprise | Reader or read token | Attempt write | Rejected |
| AUTH-04 | v1/v2/v3 Enterprise | Writer or write token | Attempt query | Rejected |
| AUTH-05 | v2/v3 Enterprise | Token scoped to DB/bucket A | Access resource B | Rejected |
| AUTH-06 | v3 Enterprise | Auditor/Member user | Call out-of-role action | Rejected per role matrix |
| AUTH-07 | v2/v3 | Revoked test token | Send new request | Rejected |
| RET-01 | v1/v2 | 1h RP/bucket | Write in-window and expired points | Pre-cleanup reflects shard-group enforcement; post-cleanup expired shard vanishes |
| RET-02 | v3 Core | 1h database retention | Query points older than cutoff | Expired points filtered at query time |
| RET-03 | v3 Enterprise | DB 90d, table 7d | Query that table and another table | Table policy overrides DB policy |
| RET-04 | v3 Core | Database created with retention | Attempt retention update | Update unsupported; test records expected limitation |
| RET-05 | v3 Enterprise | Database/table with retention | Update DB retention | DB policy updates; table override stays unchanged |
| BAK-01 | v1/v2/v3 | Stable baseline fixture | Create backup | Backup readable with required manifest/metadata |
| RST-01 | v1/v2/v3 | Verified backup | Restore into isolated target | Target data and metadata restored |
| RST-02 | v1/v2/v3 | Restore finished | Query sentinels and measure RTO/RPO | Values match baseline within target bounds |
| RST-03 | v3 Enterprise | Upgraded engine and compactor node | Asynchronous backup/restore | Status reaches `completed`; data verified |

Not every test case applies to every edition. For example, Core lacks Enterprise's multi-user RBAC, and Core's CLI documents only the admin-token flow; tests requiring read/write resource tokens must run on editions supporting resource tokens. Mark `N/A` with a justification rather than forcing `PASS`.

### 7.2. Execution Order for a Test Cycle

1. Provision test instance and verify version/edition, authentication, and object store.
2. Create test-prefixed database/bucket; create users/tokens matching that generation's permission model.
3. Load fixtures and confirm admin queries return exact point counts, timestamps, and sentinel values.
4. Run positive authorization tests before negative authorization tests to avoid confusing fixture bugs with permission bugs.
5. Create dedicated retention policy/database/table, write points on both sides of the cutoff, and observe query and physical cleanup behavior.
6. Take a baseline backup once the write path stabilizes; record timestamp and manifest.
7. Restore into a separate instance/namespace; never restore over the source instance.
8. Re-run sentinel queries, check metadata and permissions, and measure RPO/RTO.
9. Revoke test tokens/users and clean up resources after archiving evidence artifacts.

### 7.3. Verifying Post-Restore Results

Before backup, capture a reproducible baseline:

| Property | How to Capture |
| --- | --- |
| Database/bucket/table | Name and ID, if present |
| Point count | `COUNT` or equivalent count for the query language/engine |
| Min/max timestamp | Earliest and latest UTC instants |
| Sentinels | Several known tag/field combinations and values |
| Retention | RP duration, bucket retention, or database/table retention |
| Metadata | Schema/tables, measurements, buckets/orgs, and app-required config |
| Backup | Timestamp, version, edition, engine, node/cluster ID, checksum/manifest |

After restore, run the exact same queries and compare:

- Point counts and sentinel values;
- Min/max timestamps and tag sets;
- Measurements/tables/schemas;
- Retention policies / database retention still intact;
- Reader queries and writer writes still respect scopes;
- Application/Telegraf can reconnect using credentials issued for the test target.

A restore is marked PASS only when both data read-back and metadata verification succeed. If a backup omits partial state (such as WAL/cache skipped in v1, or secrets outside object storage), document that gap and evaluate its RPO impact.

### 7.4. Measuring RPO and RTO

- **Actual RPO:** compare the newest source timestamp confirmed durably written prior to backup against the newest timestamp recovered. Report delta in seconds/minutes.
- **Actual RTO:** measure from restore start until the test instance is ready to serve queries and sentinel queries succeed.
- Measure retention enforcement/compaction waits separately; do not include physical deletion waits in restore RTO if business recovery requires only queryable data.
- Repeat at least once at the same data volume and deployment topology to detect high variance.

Never infer RPO from the backup file's timestamp; verify actual persisted data points after restore. In v1, backup utilities skip WAL and in-memory caches, so know which data was flushed. In v3 Core, copying object storage under heavy load risks inconsistent backups; prefer downtime or low load and strict copy ordering. <sup>[6], [15]</sup>

## 8. Interpreting Retention Differences Across Generations

| Generation | Managed Unit | When Data Stops Being Queryable | When Files/Shards Are Physically Deleted | Ability to Change Retention |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x | Retention policy inside database | After shard group expires and retention enforcement runs | Per shard-group lifecycle | Can `ALTER RETENTION POLICY` |
| InfluxDB 2.x | Bucket retention | When shard group expires and retention service drops it | Per retention service cycle; data may stay queryable until then | Can update bucket retention |
| InfluxDB 3 Core | Database retention | Filtered at query time once past retention | Retention enforcement deletes storage later | Set only at database creation |
| InfluxDB 3 Enterprise | Database and table retention | Filtered at query time; table policy overrides DB policy | Retention enforcement/compaction deletes files later | Can update DB retention; table retention immutable after creation |

### 8.1. Do Not Use One Assertion Across All Engines

In v1/v2, the retention service operates on shard groups. Old points can continue appearing until the entire shard group ages out and is dropped. Assertions should check state before and after enforcement runs, not merely watch the wall clock pass the exact cutoff.

In v3, query-time retention filtering guarantees expired points do not appear in query results even while physical files remain in object storage. Thus:

- Query excludes expired points: PASS for enforcement logic.
- Files/objects still exist right after cutoff: insufficient evidence for FAIL.
- Files/objects removed after retention enforcement/compaction: PASS for physical cleanup.

Specifically, `0d` in v1/v2 means infinite retention; `0h`/`0d` in v3 causes data to be filtered immediately at query time. Avoid zero durations in routine tests; test this semantic only inside disposable test databases. <sup>[5], [7], [9], [14], [17]</sup>

## 9. Evidence, Teardown, and Completion Criteria

### 9.1. Evidence Package

For every run, archive:

- Test run ID, UTC timestamp, operator, and test script commit/version;
- Server version, edition, storage engine, auth/retention configs, and topology;
- Redacted commands/API requests, response codes/bodies, and relevant server logs;
- User/role/token names and permission scopes (never raw secrets);
- Backup manifest/checksum, restore status, RPO/RTO, and verification queries;
- PASS/FAIL/N/A test matrix, root causes, and tracking issues.

Never store raw tokens, passwords, private keys, license keys, or secret-bearing responses in CI artifacts. If proving token identity, store token name/ID and permission metadata—never the token string.

### 9.2. Safe Teardown

Clean up resources only after:

1. All required evidence and backup artifacts are archived;
2. The active endpoint is confirmed to be the test instance;
3. Database/bucket/table names are confirmed to carry the test prefix;
4. Test tokens/users are revoked so permissions do not outlive the test;
5. Test databases/buckets and object-store prefixes are cleaned up per the generation's runbook.

Never delete baseline backups until reviewers confirm the restore drill is complete. On v3 Core/Enterprise, never manually delete object-store prefixes while nodes are running or before confirming exact node ID / cluster ID.

### 9.3. Overall PASS Criteria

A test cycle completes when:

- Authentication is enabled and unauthenticated requests are rejected.
- Readers/writers/admins or tokens/roles hold exact generation-specific permissions.
- Negative authorization tests fail to read/write/administer out of scope.
- Retention boundaries are verified per query-time or shard-group semantics.
- Physical cleanup is observed or enforcement wait periods are documented.
- Backups pass integrity checks and restore cleanly into an isolated environment.
- Post-restore sentinel data, metadata, retention, and access controls match baseline.
- RPO/RTO are measured and meet test targets.
- Raw secrets are absent from logs and artifacts; test resources are safely revoked/cleaned up.

### Official References

1. [InfluxDB 1.x authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): default auth, admins, and per-database `READ`/`WRITE` grants.
2. [InfluxDB OSS 2.x manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/): operator, All Access, and bucket-scoped Read/Write tokens; token hashing.
3. [InfluxDB 3 Enterprise RBAC](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/): Admin, Auditor, Member, and access limits.
4. [Manage users and authentication in InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/): RBAC 3.12, basic/OAuth, and JWT.
5. [InfluxDB 1.x retention policy management](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/): `CREATE`/`ALTER`/`DROP RETENTION POLICY`, duration, and shard groups.
6. [InfluxDB 1.x backup and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy formats, RPC, WAL/cache caveats, and restore.
7. [InfluxDB OSS 2.x bucket retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/): bucket retention and shard-group deletion.
8. [InfluxDB 2.x create authorization token](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/auth/create/): read/write bucket permissions.
9. [InfluxDB 2.x delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/): delete predicates and time ranges.
10. [InfluxDB 2.x delete API](https://docs.influxdata.com/influxdb/v2/api/delete/): `DELETE` endpoint and predicates.
11. [InfluxDB 2.x backup](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): backing up data/metadata and 2.9+ token hashing.
12. [InfluxDB 2.x restore](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): full restore, operator token, and new-bucket behavior.
13. [InfluxDB 3 Core admin tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/): operator/admin tokens and auth.
14. [InfluxDB 3 Core retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): query-time filtering, durations, and retention immutability.
15. [InfluxDB 3 Core backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual object-storage backup/restore ordering.
16. [InfluxDB 3 Enterprise resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/): database token read/write scopes.
17. [InfluxDB 3 Enterprise retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/): database/table retention, precedence, and physical cleanup.
18. [InfluxDB 3 Enterprise backup/restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): upgraded storage engine, compactor node, and admin token.
19. [InfluxDB 3 Enterprise backup and restore guide](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine and legacy Parquet procedures.
20. [InfluxDB 3 Core authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, token subject, action, permission, and resource.

**Key Takeaway:** Authorization testing requires both positive and negative cases; retention testing must separate when data is filtered from queries from when shards/files are physically deleted; restores succeed only after data, metadata, permissions, and RPO/RTO are verified in an isolated environment.
