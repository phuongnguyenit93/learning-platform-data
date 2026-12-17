# Mapping 1.x Database-Retention Policies to 2.x Buckets

When migrating from InfluxDB 1.x to InfluxDB 2.x, the storage model change that requires the most careful handling is that InfluxDB 2.x replaces the **database + retention policy** pair with a **bucket**. If you merely create buckets and copy data in without configuring the proper mappings, applications still sending requests via the 1.x API or InfluxQL queries may read from the wrong place, see no data, or write into an unintended bucket.

This lesson focuses on InfluxDB OSS 1.x and 2.x. The example commands use the 2.x `influx` CLI; the automated migration section references the `influxd upgrade` process described in the InfluxDB OSS 2.10 documentation. InfluxDB 3 has its own database model and compatibility behavior, so do not mechanically apply the DBRP rules in this lesson to InfluxDB 3.

## 1. Understanding the Source Model: Databases and Retention Policies in 1.x

In InfluxDB 1.x, a database is a logical container holding measurements. Each database can have multiple retention policies (RPs). A retention policy defines how long data is kept and several other storage properties. One RP in a database is marked as the default.

For example, the `telemetry` database might have three RPs:

| Database | Retention policy | DURATION | Default | Purpose |
|---|---|---:|---|---|
| `telemetry` | `autogen` | `INF` | Yes | Store raw data indefinitely |
| `telemetry` | `30d` | `30d` | No | Retain detailed operational data for 30 days |
| `telemetry` | `downsampled` | `365d` | No | Retain aggregated data for one year |

The RP name and the retention duration are two separate pieces of information. In the example, `30d` happens to be both the RP name chosen by the administrator and the 30-day duration; InfluxDB does not require the RP name to represent its duration. An RP named `recent` can still have `DURATION 30d`.

You can inventory RPs using InfluxQL on the 1.x server:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
```

The `SHOW RETENTION POLICIES` output provides important columns such as `name`, `duration`, `shardGroupDuration`, `replicaN`, and `default`. You must save the name, duration, and `default` flag; recording only the list of databases is insufficient to design target buckets.

When creating a database, InfluxDB 1.x typically auto-creates an `autogen` RP with infinite duration and sets it as default. Server configuration can disable this auto-creation behavior, so do not assume every database has `autogen`. Rely on actual inventory results.

## 2. Target Model: Buckets and DBRP Mappings in 2.x

In InfluxDB 2.x, a bucket is where time-series data is stored. A bucket belongs to an organization and has its own retention period. Databases and retention policies are no longer two separate physical storage tiers as in 1.x.

To allow 1.x clients and InfluxQL queries to continue using the legacy conventions, InfluxDB 2.x provides **database and retention policy mappings**, commonly abbreviated as **DBRP mappings**. A mapping associates three values:

- The database name under 1.x conventions.
- The retention policy name under 1.x conventions.
- The ID of the target bucket in 2.x.

This relationship can be illustrated as follows:

```text
InfluxDB 1.x                         InfluxDB 2.x
database = telemetry
  RP = autogen  ------------------>  bucket = telemetry/autogen
  RP = 30d      ------------------>  bucket = telemetry/30d
  RP = downsampled ------------->  bucket = telemetry/downsampled
```

Logically, **each DBRP combination identifies a target bucket**. Therefore, a database with three RPs needs three mappings if you want to preserve three independent data streams and retention policies. InfluxData documentation recommends creating a bucket for each unique database and retention policy combination when performing a manual migration.

A DBRP mapping is neither a copy of a database nor a data migration operation. It is routing metadata: when a 1.x-compatible request sends a database and RP, InfluxDB 2.x looks up the mapping to know which bucket to read or write. Creating buckets, setting retention, migrating data, and creating mappings are related but distinct tasks.

### 2.1. The Role of the Default RP

In 1.x, a database can have multiple RPs, but only one default RP. If a query or write request does not specify an RP, InfluxDB uses the database's default RP.

In 2.x, mappings need to preserve this rule. When creating a mapping via CLI, pass `--default` for the RP that should serve as the database's default:

```bash
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id <bucket-id-autogen> \
  --default
```

Remaining RPs are mapped without setting `--default`:

```bash
influx v1 dbrp create \
  --db telemetry \
  --rp 30d \
  --bucket-id <bucket-id-30d>

influx v1 dbrp create \
  --db telemetry \
  --rp downsampled \
  --bucket-id <bucket-id-downsampled>
```

`--rp` accepts the **retention policy name**, not the data retention duration. The duration is configured on the bucket. Do not pass `--rp 30d` thinking the command will set the bucket's retention to 30 days; it only declares the RP name in the mapping.

If `--default` is omitted, requests that do not specify an RP may fail to reach the bucket the legacy system previously used. If the wrong default RP is chosen, applications may still write successfully, but data will land in an unintended bucket. Therefore, verify the `default` column on the source against the target mapping.

### 2.2. Bucket Naming Conventions and Virtual DBRP Mappings

In InfluxDB OSS 2.10, when creating a bucket, the system automatically creates a virtual DBRP mapping based on the bucket name:

- A bucket named in the form `database/retention-policy`, such as `telemetry/autogen`, creates a virtual mapping with the part before `/` as the database and the part after as the RP. If the database does not yet have a default RP, the RP parsed from the bucket name is set as default.
- A bucket without a `/`, such as `telemetry`, creates a virtual mapping with database `telemetry` and RP `autogen`; `autogen` is set as default.

Virtual mappings are created automatically by InfluxDB and are read-only. If you need routing different from the convention inferred from the bucket name, create an explicit mapping. Explicit mappings can override virtual mappings.

The `database/retention-policy` naming convention helps operators recognize a bucket's origin by its name. However, bucket names do not replace verifying mappings. When a system has multiple organizations, verify both bucket IDs and active organizations; two buckets can have easily confused names across different environments.

## 3. Designing a Mapping Table Before Migration

Before running commands, build a crosswalk table from your 1.x inventory results. For example:

| Source 1.x (DBRP) | Source retention | Default | Target 2.x bucket | Expected bucket retention |
|---|---:|---|---|---:|
| `telemetry / autogen` | Infinite | Yes | `telemetry/autogen` | Infinite (`0`) |
| `telemetry / 30d` | 30 days | No | `telemetry/30d` | 30 days |
| `telemetry / downsampled` | 365 days | No | `telemetry/downsampled` | 365 days |

This table serves as the migration contract between source and target. It answers upfront: where each RP goes, which retention must be preserved, which RP is default, and which bucket holds the corresponding data. If you intentionally consolidate multiple DBRPs into a single bucket, document that decision explicitly and confirm that the data streams can share retention and access permissions. The safe, easily verifiable default is to keep one bucket per DBRP.

When designing buckets, distinguish the following attributes:

| 1.x Attribute | Role | Handling when moving to 2.x |
|---|---|---|
| Database name | Logical namespace for data | Stored in the `database` field of the DBRP mapping |
| RP name | Policy identifier within the database | Stored in the `retention_policy` field of the DBRP mapping |
| RP `DURATION` | Data retention duration | Configured as the bucket's retention period |
| RP `DEFAULT` | RP used when client omits RP | Set `--default` on the corresponding mapping |
| RP `SHARD DURATION` | Time span covered by each shard group | Evaluate and configure shard group duration separately if needed |
| RP `REPLICATION` | Replica count in deployments supporting replication | Not carried over by DBRP mapping alone; evaluate target system topology separately |

A bucket retention of `0` means retaining data indefinitely. The bucket creation CLI supports durations like `30d`, `365d`, or `0`; the minimum finite retention is one hour. If a source RP has a custom shard group duration, evaluate it separately because 2.x buckets have their own shard group duration mechanics. InfluxDB 2.x can automatically determine shard group duration based on the retention period; InfluxDB OSS allows setting it explicitly with `--shard-group-duration` when creating a bucket.

Retention is a critical operational decision. Setting a shorter duration than the source can cause older data to be deleted; setting a longer duration can increase storage consumption. In 2.x, retention enforcement deletes a shard group when the entire time range of that shard group exceeds the retention period, rather than deleting individual points at their exact expiration time. Therefore, data may remain queryable for an additional period depending on shard group duration and the enforcement cycle.

## 4. Migration Approach 1: Automated In-Place Upgrade via `influxd upgrade`

If an in-place upgrade process is feasible, InfluxDB OSS 2.x provides the `influxd upgrade` command. This is a subcommand of the 2.x `influxd` binary; the 2.10 documentation requires using a 2.10 binary that includes this command.

According to InfluxData documentation, the automated upgrade process performs these key tasks:

1. Reads the 1.x configuration and generates corresponding configuration for 2.x.
2. Migrates metadata and storage engine paths to 2.x locations.
3. Writes existing data and write-ahead logs (WAL) into 2.x buckets.
4. Creates the necessary DBRP mappings to query data using InfluxQL.
5. Reads user metadata and migrates non-admin users along with their permissions into the 1.x compatibility authorization store.

High-level execution flow:

```text
InfluxDB 1.x running
        |
        v
Stop service and back up data
        |
        v
Run InfluxDB 2.x binary: influxd upgrade
        |
        v
Set up initial user, organization, and bucket
        |
        v
Upgrade data/WAL and create DBRP mappings
        |
        v
Start InfluxDB 2.x, verify mappings and queries
```

Before upgrading, back up the 1.x data directory and stop the 1.x instance according to the vendor's instructions. Check the binary version with `influxd version` to avoid accidentally running the wrong binary. After the upgrade, the first 2.x startup may need to rebuild the time-series index (TSI), with wait time depending on data volume.

Basic command when the 1.x config file is in the default location:

```bash
influxd version
influxd upgrade
```

If the 1.x config file is located elsewhere, pass its path via `--config-file`. Inspect the upgrade logs if you need to investigate results. Even though the tool creates mappings automatically, you must still inspect the DBRP list and test queries after upgrading; command completion does not prove all dashboards or clients work properly.

One limitation to keep in mind: the 1.x `_internal` database is not migrated by `influxd upgrade` in this process. If you need to continue collecting internal metrics, design a scraper to pull data from the 2.x `/metrics` endpoint and write it into an appropriate bucket.

## 5. Migration Approach 2: Creating Buckets and DBRP Mappings Manually

Manual migration is suitable when you need per-bucket control, want to change naming, adjust retention, or migrate data in waves. In this approach, creating mappings and migrating time-series data are two separate steps.

### Step 1: Inventory All Source DBRPs

On InfluxDB 1.x, list databases and retention policies for each database:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
```

Repeat the second command for each database to migrate. Record RP name, `duration`, `shardGroupDuration`, and `default`. Do not fabricate an `autogen` row in your migration sheet if the source does not actually have that RP.

### Step 2: Create Buckets in the Target Organization

Assume the target organization is `observability`. You can name buckets using the `database/retention-policy` convention:

```bash
# RP autogen has DURATION INF: bucket retention 0 means infinite.
influx bucket create \
  --name telemetry/autogen \
  --org observability \
  --retention 0

# RP 30d: retain data for 30 days.
influx bucket create \
  --name telemetry/30d \
  --org observability \
  --retention 30d

# RP downsampled: retain data for 365 days.
influx bucket create \
  --name telemetry/downsampled \
  --org observability \
  --retention 365d
```

These commands assume the CLI is already configured with host, organization, and API token, or that authentication details are passed via the corresponding flags. You can check buckets after creation with:

```bash
influx bucket list
```

If you prefer custom bucket names, such as `telemetry-hot`, `telemetry-30d`, and `telemetry-archive`, create those buckets with the corresponding retentions from your design table; in that case, explicit DBRP mappings pointing to the actual bucket IDs are required. Retrieve IDs from the `influx bucket list` output—do not pass a bucket name instead of its ID in the mapping creation command.

### Step 3: Create Explicit DBRP Mappings

When using `database/retention-policy` bucket names as in the example above, InfluxDB 2.x may already have created corresponding virtual mappings. If the virtual mappings point to the right buckets and the right default RP, simply verify with `influx v1 dbrp list`; no additional explicit mapping is needed. The `influx v1 dbrp create` commands below illustrate cases where explicit mappings are required, such as when using custom bucket names `telemetry-hot`, `telemetry-30d`, and `telemetry-archive`.

```bash
# Default RP of the telemetry database.
influx v1 dbrp create \
  --db telemetry \
  --rp autogen \
  --bucket-id <bucket-id-telemetry-hot> \
  --default

# Remaining RPs of the same database.
influx v1 dbrp create \
  --db telemetry \
  --rp 30d \
  --bucket-id <bucket-id-telemetry-30d>

influx v1 dbrp create \
  --db telemetry \
  --rp downsampled \
  --bucket-id <bucket-id-telemetry-archive>
```

`--db` and `--rp` preserve the logical names from 1.x. `--bucket-id` is the bucket ID in the target organization. `--default` marks the corresponding RP as default for the database. Commands must be run with an organization and API token authorized to create mappings and access the buckets.

If you chose the `database/retention-policy` bucket naming convention, InfluxDB 2.x may already have created virtual mappings. Check with the list command before creating explicit mappings. Virtual mappings are read-only; create explicit mappings when you need explicit control or want to override virtual mappings. Avoid needlessly recreating identical mappings.

### Step 4: Verify Mappings

List the mappings for the database:

```bash
influx v1 dbrp list --db telemetry
```

Cross-check each row against the design table. Confirm:

- All DBRPs to keep are present.
- Each DBRP points to the correct bucket ID.
- The default RP in 1.x remains the default in 2.x.
- Buckets belong to the right organization and have the designed retention periods.
- No stale mappings point to a different bucket and cause confusion.

A unique DBRP combination can only map to one bucket at a time. If you create a mapping for the same database and RP pointing to a different bucket, the existing mapping is overwritten. This is a routing change, not an operation that merges data between two buckets.

### Step 5: Migrate Data into Corresponding Buckets

In a manual migration, creating a DBRP mapping does not copy data automatically. InfluxData documentation instructs exporting each DBRP combination to line protocol using `influx_inspect export`, then writing the file to the corresponding bucket with `influx write`.

Example migrating data for `telemetry.autogen`:

```bash
# Run the export tool from the InfluxDB 1.x toolkit.
influx_inspect export \
  -database telemetry \
  -retention autogen \
  -out telemetry_autogen.lp \
  -lponly

# Run the InfluxDB 2.x CLI to write to the target bucket.
influx write \
  --bucket telemetry/autogen \
  --file telemetry_autogen.lp
```

Repeat the process for each RP, substituting the corresponding RP name, output file, and bucket. Exporting each DBRP separately reduces the risk of writing data into a bucket with a different retention. The `-lponly` flag instructs the export file to contain only line protocol, omitting comments and DDL from the output.

If data was already migrated via another pipeline, still ensure that the target bucket in the mapping is the bucket containing that data. A valid mapping pointing to an empty bucket will cause compatibility queries to return no data.

## 6. Verifying Behavior After Migration

Checking configuration is only the first step. You must verify routing, data, and how clients use the default RP.

### 6.1. Verify Mappings and Retention

```bash
influx v1 dbrp list --db telemetry
influx bucket list
```

Compare bucket IDs in the mappings against the bucket list. Check each bucket's retention period against `duration` from the source `SHOW RETENTION POLICIES` output. For an infinite RP, the bucket must have retention `0`; for a 30-day RP, the bucket should have retention `30d` if the goal is to preserve the legacy policy.

### 6.2. Verify 1.x-Compatible InfluxQL Queries

DBRP mappings are used by the 1.x compatibility API, covering read and write flows that specify database and retention policy. For InfluxQL queries, the specified database and RP determine the target bucket. When RP is omitted, the database uses the default RP's mapping.

Example in a compatible InfluxQL shell:

```sql
SELECT LAST("value")
FROM "telemetry"."autogen"."temperature"
WHERE time > now() - 1h
```

To test the default RP, use the fully-qualified form with the database but leaving RP blank:

```sql
SELECT LAST("value")
FROM "telemetry".."temperature"
WHERE time > now() - 1h
```

Test at least one query on the default RP and one query on a non-default RP. If clients send write requests using the 1.x API, also perform test writes to each DBRP and confirm points appear in the right bucket.

### 6.3. Verify Direct Flux Queries Against Buckets

Flux in 2.x accesses buckets directly without needing DBRP mappings:

```flux
from(bucket: "telemetry/30d")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "temperature")
  |> last()
```

This difference helps isolate issues. If a direct Flux query returns data while a compatible InfluxQL query returns nothing, check the DBRP mapping, default RP, and the database/RP values sent by the client. If both return no data, check the import step, measurement, time range, and target bucket.

### 6.4. Verify by Application Flow

Once mappings are correct, test with Telegraf, dashboards, and applications using 1.x clients. Verify database configuration, retention policy, endpoint, credentials, and read/write permissions. DBRP mappings only solve data routing; they do not automatically ensure legacy users, passwords, or authorizations have sufficient permissions in 2.x.

Compare operationally meaningful metrics: measurement counts, oldest and newest data timestamps, point counts in a representative time window, and results of several critical dashboard queries. Do not check only that a query returns a row; confirm that data comes from the right RP and the right time range.

## 7. Common Mapping Mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| InfluxQL returns empty while bucket has data | DBRP mapping points to a different bucket or wrong database/RP | Run `influx v1 dbrp list`, match bucket ID, and re-query |
| Writes omitting RP go to wrong bucket | Missing or incorrect `default` mapping | Compare default RP on source and pass `--default` for the right mapping |
| Older data disappears prematurely | Bucket retention is shorter than source RP | Check `duration` on source and update bucket retention accordingly |
| Older data persists longer than expected | Bucket retention is longer than source or shard group has not expired yet | Check retention period, shard group duration, and retention enforcement cycle |
| Mapping created but no data appears | Mapping does not migrate data | Perform export/import or verify `influxd upgrade` migrated the data |
| Creating a new mapping changes query results | Same DBRP mapped to a new bucket and old mapping was overwritten | Confirm target bucket before updating; re-check data and mappings |
| RP `autogen` not found | Source disabled auto-creation of `autogen` or database uses another RP | Use `SHOW RETENTION POLICIES` output; do not infer RP names |

The two most easily confused errors are **wrong mapping** and **missing data**. A mapping specifies where to read/write; it does not copy or synchronize points. Therefore, independently verify that the referenced bucket both has the right retention and contains the migrated data.

## 8. A Repeatable Practice Workflow

For each source database, proceed in the following order:

1. Run `SHOW RETENTION POLICIES ON "<database>"` and save RP names, durations, shard group durations, and defaults.
2. Select a target bucket for each DBRP to retain; record bucket name, bucket ID, and expected retention.
3. Create buckets in the right organization; configure retention before loading data.
4. Create or verify DBRP mappings; specify the correct default RP.
5. Migrate data for each DBRP into the corresponding bucket if the upgrade process has not already done so.
6. Re-list mappings and buckets, verify retention, and test queries using both compatible InfluxQL and Flux.
7. Cut over applications one by one to the target endpoints and credentials; monitor write errors, queries, and dashboards before concluding the migration.

Do not delete source data simply because mappings or buckets have been created. Consider migration complete only after data is verified, critical read/write flows work, and target retention policies are confirmed.

## 9. Key Takeaways

- In 1.x, a database can contain multiple RPs, with one RP selected as default.
- In 2.x, a bucket is the storage container; DBRP mappings connect legacy database and RP names to new buckets to maintain 1.x compatibility.
- Mappings hold routing and default metadata; they do not automatically set bucket retention or transfer points.
- Each DBRP points to only one bucket at a time. Check before modifying mappings because a new mapping can overwrite an existing one.
- `influxd upgrade` can automatically migrate data/WAL and create DBRP mappings; manual migration requires creating buckets, mappings, and migrating data per DBRP.
- Always verify results with `influx v1 dbrp list`, `influx bucket list`, compatible InfluxQL queries, and direct Flux queries.

## References

- [InfluxDB OSS v1 — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — retention policies, duration, and default RP.
- [InfluxDB OSS v1 — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/) — `SHOW RETENTION POLICIES` and how to read results.
- [InfluxDB OSS v2 — Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — creating DBRP mappings, bucket naming conventions, and line protocol export/import.
- [InfluxDB OSS v2 — Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — `influxd upgrade` behavior and post-upgrade notes.
- [InfluxDB OSS v2 — Database and retention policy mapping](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/dbrp/) — default RP, virtual mappings, and compatibility routing.
- [InfluxDB OSS v2 — Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — creating, listing, updating, and deleting DBRP mappings via CLI/API.
- [InfluxDB OSS v2 — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — InfluxQL queries through the shell and 1.x compatibility API.
- [InfluxDB OSS v2 — Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — retention periods and `influx bucket create`.
- [InfluxDB OSS v2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — retention periods, shard group duration, and when data is actually deleted.
