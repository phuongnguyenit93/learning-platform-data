# Database, Table, and Partial Deletion Capabilities in InfluxDB 3 by Product

> **Chapter:** Retention and Deletion  
> **Scope:** Deletion operations in InfluxDB 3 Core, Enterprise, and Cloud: deleting databases, deleting tables/measurements, deleting all data while preserving schema and resources, and deleting rows by time range/tag predicate. This lesson distinguishes CLI, HTTP API, soft delete/hard delete, required permissions, and product differences.
>
> **Target outcomes:** Choose the right deletion level for the goal; know which operations exist in Core, Enterprise, or Cloud; write CLI/API commands with clear scope; understand asynchronous row deletion in Enterprise; and verify results before considering data deleted.

## 1. Distinguishing Four Deletion Levels

In InfluxDB 3, "deleting data" can refer to one of several operations. Choosing the wrong level can wipe out schemas, tokens, triggers, or caches when the goal was only to remove a subset of data.

| Level | Target Removed | Schema and Resources | Example Purpose |
| --- | --- | --- | --- |
| Delete database | Entire database and its data | Database becomes inactive; attached resources are deleted per operation | Decommission an entire telemetry environment |
| Delete table | One table/measurement and its data | Table removed from query scope; can be hard-deleted later | Retire an old or miscreated measurement |
| Data-only delete | Data inside a database or table | Preserves schema and certain related resources | Purge data to re-ingest with the same structure |
| Conditional row delete | Rows matching time range and tag predicate | Preserves database/table and non-matching rows | Remove bad data for one device over an interval |

In InfluxDB 3, "table" and "measurement" refer to the same data object. Database/table administrative operations are performed via CLI commands or HTTP API; never assume relational SQL `DELETE FROM` or `DROP TABLE` statements are supported across all InfluxDB 3 products.

~~~mermaid
flowchart TD
    A["Determine scope to delete"] --> B{"Entire database?"}
    B -->|"Yes"| C["Delete database"]
    B -->|"No"| D{"Entire table?"}
    D -->|"Yes"| E["Delete table"]
    D -->|"No"| F{"Keep schema, delete all data?"}
    F -->|"Yes"| G["Data-only delete"]
    F -->|"No"| H{"Have time range and tag predicate?"}
    H -->|"Yes"| I["Row-level delete - Enterprise"]
    H -->|"No"| J["Narrow requirements and verify scope"]
~~~

Before executing, clearly define:
- Target: which database, which table, or which rows match conditions.
- Time range: UTC start/end, inclusive or exclusive.
- Resources to preserve: schema, tokens, triggers, LVC/DVC.
- Completion mechanism: soft delete, hard delete, or asynchronous row deletion.
- Product and version: Core, Enterprise, or Cloud; active storage engine.

---

## 2. Capability Matrix by InfluxDB 3 Product

InfluxData documentation separates resource deletion, data-only deletion, and row-level deletion. Never assume Enterprise capabilities apply by default to Core or Cloud.

| Capability | InfluxDB 3 Core | InfluxDB 3 Enterprise | InfluxDB 3 Cloud |
| --- | --- | --- | --- |
| Delete database | Yes, CLI/API/Explorer | Yes, CLI/API/Explorer | Yes, CLI/API |
| Delete table | Yes, CLI/API | Yes, CLI/API | Yes, CLI/API |
| Soft delete and hard delete | Yes | Yes | Yes |
| Data-only delete at database/table | Core API reference lists query params, but CLI guide does not publish them; verify per build | Yes, CLI/API | Yes, CLI |
| Delete rows by time range and tag predicate | No row-delete workflow in Core docs | Yes, requires upgraded storage engine | Do not infer from Enterprise docs; verify exact service/plan |
| Monitor row-delete requests | No row-delete workflow in Core | Yes, `system.row_deletes` and status API | Not applicable if service lacks row deletion |

### 2.1. Core

Core supports deleting databases and tables via CLI or HTTP API. Default is soft delete; immediate or scheduled hard delete can be requested.

Core CLI docs list `hard-delete` options for databases/tables but do not list `data-only` flags. Release notes introduce data-only deletion as an Enterprise feature. Meanwhile, the Core API reference currently describes `data_only` and `remove_tables` query parameters. Because product and CLI documentation are not fully aligned here, do not rely on those parameters on Core without verifying the API contract of your exact running server version.

Core has no `influxdb3 delete rows` workflow in product documentation. If you need to delete a subset of rows by tag/time predicate, do not assume SQL `DELETE` can substitute.

### 2.2. Enterprise

Enterprise supports:
- Deleting databases/tables.
- Data-only deletion preserving schemas/resources.
- Deleting rows by time range and tag predicate.
- Monitoring and canceling a pending row-delete request before the compactor applies it.

Row-level deletion requires the upgraded storage engine. On new Enterprise clusters at 3.11+, the upgraded engine is the default. Clusters initialized on 3.10 or earlier must undergo a storage engine upgrade before using row deletion.

### 2.3. Cloud

Cloud CLI documentation includes database/table deletion, soft/hard deletion, and data-only (`--data-only` and `--remove-tables` flags). Row-level deletion is explicitly documented in the Enterprise product; do not infer that Cloud shares the same workflow merely because it uses the `influxdb3` command name. Check the documentation, API contract, and permissions of your exact Cloud service/plan before designing a row-deletion workflow.

---

## 3. Soft Delete and Hard Delete

### 3.1. Soft Delete

Soft delete puts a database or table into a scheduled-for-deletion state and makes the object unavailable to normal queries. This is the default behavior when no hard-delete time is specified.

For databases, the list API has a `show_deleted=true` parameter to include soft-deleted databases in results. By default, the list returns only active databases.

For tables, soft delete renames the table to:

~~~text
<TABLE_NAME>-<DELETED_AT_TIMESTAMP>
~~~

The renamed table can still appear in `SHOW TABLES` and `information_schema.tables` until hard delete completes. When counting tables or auditing the catalog, recognize names carrying the deletion timestamp suffix so you do not mistake them for active tables.

Calling delete again on an already deleted table may return `409 Conflict`. API docs state there is no separate endpoint to immediately delete a renamed entry; use scheduled hard deletion or `hard_delete_at=now`.

Soft delete does not replace backup. Before hard deleting, verify data, tokens, applications, and dependencies. Do not rely on a database/table still showing up in `show_deleted` lists as a guarantee that a single restore command can bring it back.

### 3.2. Hard Delete

Hard delete permanently removes the selected data and resource. Once hard delete completes, data cannot be recovered through a normal undelete operation.

`hard_delete_at` values described in API documentation:

| Value | Meaning |
| --- | --- |
| `never` | Soft delete only; do not schedule hard delete |
| `now` | Hard delete immediately |
| `default` | Use system's default hard-delete time |
| ISO 8601 timestamp | Schedule hard delete at a specific timestamp |

Timestamps must include an explicit timezone, typically UTC with suffix `Z`.

Never use `hard-delete now` for dry runs. Verify resource names and scope first; use soft delete or a future hard-delete time if your workflow needs a verification window.

### 3.3. Deleting a Database via CLI

Basic syntax:

~~~bash
influxdb3 delete database telemetry_archive
~~~

The CLI prompts for confirmation. Tokens can be passed via options or environment variables per client configuration.

Immediate hard delete:

~~~bash
influxdb3 delete database \
  --hard-delete now \
  telemetry_archive
~~~

Schedule hard delete:

~~~bash
influxdb3 delete database \
  --hard-delete "2026-12-31T23:59:59Z" \
  telemetry_archive
~~~

By default, omitting `--hard-delete` performs a soft delete. Both Core and Enterprise document CLI `--hard-delete` options supporting `never`, `now`, `default`, or a timestamp.

### 3.4. Deleting a Database via HTTP API

Send `DELETE` to `/api/v3/configure/database`:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_archive" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Schedule hard delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_archive&hard_delete_at=2026-12-31T23:59:59Z" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

The API accepts:
- `db`: database name.
- `hard_delete_at`: optional, ISO 8601 timestamp or supported special value.

The API returns HTTP `200` on success. API success confirms only that the request was accepted; you still need to check the database list and soft/hard delete status appropriately.

### 3.5. Inspecting Soft-Deleted Databases

The database list API supports `show_deleted=true`:

~~~bash
curl --get \
  "http://localhost:8181/api/v3/configure/database" \
  --data-urlencode "format=json" \
  --data-urlencode "show_deleted=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Compare the list of active databases against the list including deleted databases. Do not route ingest back into a soft-deleted database merely because its old name still appears in administrative output.

---

## 4. Deleting a Table/Measurement

### 4.1. Deleting a Table via CLI

A table in InfluxDB 3 corresponds to a measurement. Syntax:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  http_requests
~~~

Immediate hard delete:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --hard-delete now \
  http_requests
~~~

Schedule hard delete:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --hard-delete "2026-12-31T23:59:59Z" \
  http_requests
~~~

Both database name and table name must be specified accurately. A table with the same name in another database is a different resource.

### 4.2. Deleting a Table via HTTP API

Soft delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Immediate hard delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests&hard_delete_at=now" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Scheduled hard delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests&hard_delete_at=2026-12-31T23:59:59Z" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

The API returns HTTP `200` on success; `404` if the table is not found, and `409` if the table is already in a deleted state per current API docs.

### 4.3. Verifying Table Deletion

Before deleting, you can list tables:

~~~sql
SHOW TABLES;
~~~

After soft delete:
- The original table is no longer used as an active table.
- The renamed entry with the timestamp suffix can still appear in `SHOW TABLES` and `information_schema.tables`.
- Only after hard delete is the renamed entry completely removed.

Do not check only for the original table name. When auditing the catalog, look for entries carrying the deleted timestamp suffix as well.

---

## 5. Data-Only Deletion: Deleting Data While Preserving Structure

Data-only fits scenarios where you want to wipe data and re-ingest into the same schema. This differs from deleting the resource.

### 5.1. Deleting Data in a Table

In Enterprise and Cloud, the CLI supports:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --data-only \
  sensor_temperature
~~~

This deletes data inside the table while preserving:
- Table schema.
- Column definitions and data types.
- Last Value Cache (LVC) and Distinct Value Cache (DVC) attached to the table.

The HTTP API uses `data_only=true`:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=sensor_temperature&data_only=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

After purging, the table retains its schema to accept new writes. Associated caches are preserved per product docs; verify query/cache behavior for your exact release after re-ingesting.

### 5.2. Deleting All Database Data While Preserving Schema and Resources

Enterprise and Cloud support:

~~~bash
influxdb3 delete database \
  --data-only \
  telemetry_hot
~~~

Components preserved per Enterprise/Cloud docs:
- Database schema, including table and column definitions.
- Database-scoped authentication tokens.
- Processing engine configurations and triggers.
- LVC and DVC.

HTTP API:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_hot&data_only=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

### 5.3. Deleting Data and Table Schemas While Preserving Database-Level Resources

If you want to delete all data and table schemas yet keep database-level tokens, triggers, and processing engine configurations, add `--remove-tables`:

~~~bash
influxdb3 delete database \
  --data-only \
  --remove-tables \
  telemetry_hot
~~~

HTTP API:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_hot&data_only=true&remove_tables=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Outcome per Enterprise docs:
- Deleted: all data, table schemas, and table-level caches.
- Preserved: database-level authentication tokens, processing engine triggers, and configurations.

This is stronger than standard data-only because table schemas are removed as well. When writing data afterward, tables/columns must be recreated or allowed to auto-create under the appropriate schema mode.

### 5.4. Core Documentation Limitations

Core CLI documentation describes deleting databases/tables and soft/hard deletes, without listing `--data-only`/`--remove-tables` flags. The Core API reference includes query parameters with those names, whereas release notes introduce data-only deletion as an Enterprise feature. Therefore:
- On Core, do not copy Enterprise/Cloud data-only commands assuming they are supported.
- Check CLI `--help-all`, the API contract, and your running server version.
- If your Core build does not clearly confirm support, use the database/table delete operations documented for Core or switch to a product with a published data-only workflow.

---

## 6. Conditional Row Deletion in InfluxDB 3 Enterprise

### 6.1. Product and Storage Engine Requirements

Row-level deletion is an InfluxDB 3 Enterprise feature, not a universal workflow across all InfluxDB 3 editions.

Requirements:
- Enterprise with the upgraded storage engine.
- New clusters on Enterprise 3.11+ use this storage engine by default.
- Clusters initialized on 3.10 or earlier must perform a storage engine upgrade before using row deletion.
- Row deletion is not documented as a Core feature.

Do not confuse row deletion with deleting a table or data-only deletion. Row deletion targets only matching rows within a time range and tag predicate.

### 6.2. Mandatory Time Scope

Every row-delete request must specify an explicit time scope:
- `--min-time`: start of interval, inclusive.
- `--max-time`: end of interval, exclusive.
- `--all-time`: applies across all time.

The standard interval is half-open `[min-time, max-time)`. For example, from the start of day 6 to the start of day 7 UTC:

~~~text
--min-time = 2026-12-06T00:00:00Z
--max-time = 2026-12-07T00:00:00Z
~~~

Points at exactly `2026-12-06T00:00:00Z` are included; points at `2026-12-07T00:00:00Z` are excluded. This ensures consecutive delete requests do not overlap at boundaries.

### 6.3. Predicates Support Only Restricted Tag Conditions

Row deletion allows predicates on tags:
- Comparing a tag against a string literal, e.g., `region = "us-west"`.
- Combining multiple conditions with `AND`.

Unsupported:
- `OR`, `NOT`, `IN`.
- Conditions on fields.
- Arbitrary predicates like a general SQL `WHERE` expression.

Valid predicate example:

~~~text
region = "ap-southeast" AND host = "edge-01"
~~~

This predicate selects rows matching both tags. Never use field conditions like `temperature_c > 80` as a row-delete condition; documentation supports tag equality only.

### 6.4. CLI Example Deleting Rows by Time and Tags

Command structure example:

~~~bash
influxdb3 delete rows \
  --database telemetry_hot \
  --min-time "2026-12-06T00:00:00Z" \
  --max-time "2026-12-07T00:00:00Z" \
  --predicate 'region = "ap-southeast" AND host = "edge-01"'
~~~

This is an Enterprise command. Before running, inspect `influxdb3 delete rows --help` on your exact release to verify supported options and predicate syntax. Use a token with delete permission on the target database.

Do not use `--all-time` if the actual requirement is only one period. With multi-year datasets, `--all-time` can select a far larger scope than intended.

### 6.5. Row Deletion Permissions

Deleting rows in a database requires the token permission:

~~~text
db:<DATABASE_NAME>:delete
~~~

For example, on database `telemetry_hot`:

~~~text
db:telemetry_hot:delete
~~~

For the `_internal` database, documentation requires an admin token. Standard read/write permissions do not substitute for delete permission.

---

## 7. Row Deletion Is Asynchronous

### 7.1. Why Command Return Does Not Mean Rows Have Vanished

When running `influxdb3 delete rows`, Enterprise:
1. Records the delete request.
2. Persists the request to object storage.
3. Waits for the compactor to process it while rewriting affected run sets.
4. Applies the deletion condition during compaction.

Consequently, rows remain queryable after the command returns. By default, deletes may remain unapplied for up to 24 hours; the server parameter `row-delete-min-age` adjusts this waiting period.

Never write automation assuming CLI exit code `0` means queries immediately omit those rows. Monitor request status and check data after the compactor processes it.

### 7.2. Canceling a Pending Request

Use the command:

~~~bash
influxdb3 cancel row-delete <DELETE_REQUEST_ID>
~~~

Pending requests can be canceled only before the compactor applies them. Once a delete has been processed by the compactor, do not view cancel as a data recovery operation.

Enterprise permits up to 1,000 pending row-delete requests cluster-wide. If pending requests pile up, check the compactor, rewrite schedule, and request submission rate before creating more.

### 7.3. Monitoring Status

You can query the system table:

~~~sql
SELECT *
FROM system.row_deletes;
~~~

Enterprise also emits compactor metrics prefixed with `influxdb3_compactor_row_delete_` to observe row deletion activity.

A documented known issue exists: querying `system.row_deletes` after an all-time command with no tag predicate may return HTTP `500`. In that situation, use the API:

~~~http
GET /api/v3/row_delete_requests
Authorization: Bearer <ADMIN_TOKEN>
~~~

Do not treat an error reading the system table as proof that the delete request was never created; check the status API and actual data.

### 7.4. Ghost Rows and Post-Compaction Verification

Enterprise docs note cases where rows in the un-compacted ingest tail remain visible even after the delete request reports `completed`.

If encountered:
1. Confirm the request reached completed status.
2. Check whether remaining rows sit in the un-compacted ingest tail.
3. Wait for the relevant data to compact.
4. Re-submit the delete request with the exact time range/tag predicate if needed.
5. Re-query and reconcile row counts.

Never widen predicates just to mask a verification failure. Retain the delete request ID, execution time, conditions, and pre/post row counts for auditing.

### 7.5. Backup and Restore Notes

Enterprise release notes currently note that beta backups do not capture row-delete state files in object storage; thus, row-delete requests can persist across a restore.

If using beta backup/restore:
- Include row deletion status in recovery checklists.
- After restoring, inspect request states and data results.
- Do not assume restore clears or forgets pending row-delete state.
- Check release notes for your exact version before deploying compliance workflows.

---

## 8. Safety Procedure Before Deletion

Data deletion is an administrative action that may be irreversible. Before invoking CLI/API commands, follow this procedure.

### Step 1 — Confirm Exact Product and Version

Record:
- Core, Enterprise, or Cloud.
- Server version and CLI version.
- Active storage engine if using Enterprise row deletion.
- API/CLI options supported by the exact binary.

Do not run Enterprise commands on Core. Do not assume Cloud supports every option merely because both use `influxdb3`.

### Step 2 — Identify the Exact Target

For databases, list databases and verify the full name. For tables, run:

~~~sql
SHOW TABLES;
~~~

Cross-check databases, tables, and soft-deleted names. Never rely solely on dashboard names or application display labels.

### Step 3 — Verify Scope Before Deleting Rows

Run `SELECT` with the exact time range and tag predicate before sending the delete request. Example:

~~~sql
SELECT
    time,
    host,
    region,
    temperature_c
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
    AND region = 'ap-southeast'
    AND host = 'edge-01';
~~~

Reconcile:
- Expected row count.
- Minimum/maximum timestamp span.
- Tag values.
- Database and table.
- Timestamp timezone.

The verification query is only a confirmation step; row-delete predicates remain restricted by Enterprise's tag-equality rules.

### Step 4 — Choose the Smallest Deletion Level Meeting Requirements

- Remove a subset of rows: Enterprise row deletion.
- Wipe a table's data while preserving schema: data-only table.
- Wipe multiple tables' data while preserving schemas and database resources: data-only database.
- Remove a table and its schema: delete table.
- Decommission an entire database: delete database.

### Step 5 — Check Backups and Dependencies

Before hard delete or data-only:
- Check latest backup and restore capability.
- Check Telegraf, writer apps, dashboards, tasks, and triggers using the database/table.
- Stop or redirect writers if you do not want the table/database recreated or ingesting new data.
- Record which tokens, triggers, caches, and schemas will need recreation.
- Confirm retention, storage obligations, and audit requirements.

### Step 6 — Execute and Verify

After the operation:
- Check HTTP response/CLI exit status.
- Re-list databases/tables.
- For soft delete, verify deleted status and renamed table entries.
- For data-only, confirm schemas/resources remain intact and data queries return empty.
- For row deletion, monitor requests until the compactor processes them, then re-run `SELECT`.
- Save an audit log containing operator, timestamp, product/version, database, table, time bounds, and predicate.

---

## 9. Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `401 Unauthorized` | Token lacks permissions or invalid token | Check admin token or `db:<db>:delete` permission |
| `404 Database/Table not found` | Misspelled name or resource belongs to another database | Re-list databases/tables and verify spelling |
| `409 Conflict` when deleting table | Table already soft-deleted | Check entry with deleted timestamp suffix; use documented hard delete if needed |
| Core rejects `--data-only` | Core CLI does not publish this option | Check Core CLI/API contract for exact release; avoid Enterprise commands |
| Row delete doesn't make rows vanish immediately | Request is asynchronous; compactor hasn't rewritten yet | Monitor `system.row_deletes` or status API |
| Predicate rejected | Used field, `OR`, `NOT`, or `IN` | Use tag equality joined by `AND` only |
| Rows remain after `completed` status | May reside in un-compacted ingest tail | Wait for compaction, re-submit delete with same scope, and verify |
| Cannot inspect status in `system.row_deletes` | All-time without predicate can hit HTTP `500` | Use `GET /api/v3/row_delete_requests` |
| Data-only deleted more than expected | Confused data-only with row predicate | Data-only deletes all data in database/table scope; use row delete for filtering |
| Data reappears after deletion | Writers/Telegraf kept sending data | Check and redirect writers before deleting |
| Restored yet delete requests still affect data | Beta backup may not capture row-delete state | Check request state post-restore and check release notes |

---

## 10. Scenario-Based Operation Selection Examples

### Scenario A — Retiring an Old Measurement

Measurement `legacy_sensor` is no longer written to and schema retention is unnecessary.

Choose `delete table`:

~~~bash
influxdb3 delete table \
  --database factory \
  --token <ADMIN_TOKEN> \
  legacy_sensor
~~~

Use soft delete first if a verification window is desired; schedule or execute hard delete after confirming no dependencies remain.

### Scenario B — Purging a Table to Re-run Tests

Table `sensor_temperature_test` needs to preserve its schema and caches to re-ingest test data.

On Enterprise/Cloud:

~~~bash
influxdb3 delete table \
  --database factory_test \
  --token <ADMIN_TOKEN> \
  --data-only \
  sensor_temperature_test
~~~

Do not run this command on Core unless your running Core build's CLI/API confirms data-only support.

### Scenario C — Purging a Database While Keeping Tokens and Triggers

On Enterprise/Cloud:

~~~bash
influxdb3 delete database \
  --data-only \
  factory_staging
~~~

To also remove table schemas and table-level caches while preserving database-level tokens/triggers:

~~~bash
influxdb3 delete database \
  --data-only \
  --remove-tables \
  factory_staging
~~~

### Scenario D — Deleting Bad Data for One Host Over One Day

On Enterprise with the upgraded storage engine, use row deletion by time range and tag predicate. Select only verified tags; never use fields as predicates.

~~~bash
influxdb3 delete rows \
  --database factory \
  --min-time "2026-12-06T00:00:00Z" \
  --max-time "2026-12-07T00:00:00Z" \
  --predicate 'host = "edge-01" AND region = "ap-southeast"'
~~~

Once the request is created, monitor the compactor and re-query. Do not treat the initial CLI response as confirmation that rows are gone.

### Scenario E — Decommissioning an Unused Database

First stop writers and verify backups. Then soft delete:

~~~bash
influxdb3 delete database factory_legacy
~~~

If policy requires immediate permanent deletion and approval is granted, use hard delete:

~~~bash
influxdb3 delete database \
  --hard-delete now \
  factory_legacy
~~~

Hard delete is not for routine cleanup; use it only after confirming the exact database and completing verification steps.

---

## 11. Production and Audit Checklist

### Product and Permissions

- [ ] Confirmed Core, Enterprise, or Cloud.
- [ ] Confirmed CLI/server version and storage engine.
- [ ] Token has appropriate delete permissions.
- [ ] Row deletion used only on Enterprise with upgraded storage engine.
- [ ] Never copied `--data-only` options across products without confirming support.

### Deletion Scope

- [ ] Exact database and table.
- [ ] Identified whether deleting resource, data-only, or rows.
- [ ] Time range has explicit timezone.
- [ ] Min time inclusive, max time exclusive.
- [ ] Predicate uses tag equality and `AND` only if row deletion.
- [ ] Ran `SELECT` to verify target row set.

### Recoverability and State

- [ ] Verified backups and restore capability.
- [ ] Identified schemas/caches/tokens/triggers to preserve.
- [ ] Understood soft delete vs. hard delete.
- [ ] Did not use `hard delete now` for dry runs.
- [ ] Recorded request ID and tracked asynchronous row deletion.
- [ ] Verified data after compaction, not solely from request status.
- [ ] Checked whether writers continued sending data post-deletion.

**Takeaway:** Deleting a database/table removes resources; data-only preserves structure for reuse; row deletion deletes only rows matching conditions. Core, Enterprise, and Cloud have different feature matrices. In particular, row-level deletion is an Enterprise workflow requiring the upgraded storage engine and completes through the compactor. Always verify product, scope, permissions, and post-delete state.

## Official References

1. [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/) — deleting databases via CLI, HTTP API, and Explorer.
2. [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/) — soft delete, hard delete, and deleting tables.
3. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/) — `show_deleted`, `data_only`, `remove_tables`, and `hard_delete_at`.
4. [InfluxDB 3 Core — Table API](https://docs.influxdata.com/influxdb3/core/api/table/) — deleted table state, deleted timestamp suffix, and query parameters.
5. [InfluxDB 3 Enterprise — Delete a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/delete/) — data-only database deletion, `remove-tables`, and preserved resources.
6. [InfluxDB 3 Enterprise — Delete a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/delete/) — data-only table deletion and preserved caches.
7. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/) — row deletion, time bounds, tag predicates, permissions, compactor, and monitoring.
8. [InfluxDB 3 Enterprise — Delete rows CLI](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/delete/rows/) — row deletion CLI syntax.
9. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — storage engine upgrade, row-delete changes, and release known limitations.
10. [InfluxDB 3 Cloud — Delete database CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/delete/database/) — database delete, `data-only`, `remove-tables`, and `hard-delete` options.
11. [InfluxDB 3 Cloud — Delete table CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/delete/table/) — table delete, `data-only`, and `hard-delete` options.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — delete behavior changes and feature differences between Core and Enterprise.
