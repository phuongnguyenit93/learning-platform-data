# Distinct Value Cache for Assisted Tag Value Discovery

> **Chapter:** InfluxDB 3 Engine  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Understand and operate the Distinct Value Cache (DVC) in InfluxDB 3 to rapidly return lists of tag values and selected string columns. This lesson focuses on the cache model, creating/managing via CLI and HTTP API, querying with SQL, hierarchical column ordering, cardinality/TTL limits, completeness after restarts, and integration into dashboard filters.

## 1. Which Value-Discovery Problem Does DVC Solve?

A factory monitoring dashboard often has filters:

- Site: `plant-a`, `plant-b`, `plant-c`.
- Area: `boiler`, `compressor`, `warehouse`.
- Device type: `thermometer`, `pressure_sensor`, `flow_meter`.
- Firmware version: `2.4.1`, `2.4.2`, `2.5.0`.

When a user opens the dashboard, the application needs to query existing values to populate dropdowns or template variables. If opening the dashboard triggers `SELECT DISTINCT` over a massive telemetry table every time, the query may have to read a large volume of data just to build a choice list. On long-retention tables with many points, this metadata discovery scan can cost I/O and CPU disproportionate to the small output row count.

**Distinct Value Cache (DVC)** is an in-memory cache in InfluxDB 3 that stores distinct values for one or more selected columns in a table. DVC enables faster queries for tag/field value lists without rescanning all time-series data every time a user opens a filter.

DVC is commonly useful for:

- Filter dropdowns by `site`, `host`, `region`, `device type`, or `service`.
- Cascading Grafana template variables, such as `country → county → city`.
- Internal APIs returning lists of active values.
- Data exploration pages suggesting tag values to users.

DVC does not store full points, replace telemetry tables, or cache arbitrary query results. It retains only value combinations of configured columns within set cardinality and age limits.

## 2. Which Versions and Products Include DVC?

DVC is documented for both InfluxDB 3 Core and InfluxDB 3 Enterprise. Caches can be created manually via CLI or HTTP API and then queried with SQL. InfluxDB 3 Enterprise adds per-node cluster management capabilities and options to automatically create DVCs for certain tag-discovery query paths.

| Product/capability | Manual DVC | Automatic capability |
|---|---|---|
| InfluxDB 3 Core | Yes: CLI, HTTP API, and SQL `distinct_cache()` | Do not assume Enterprise auto-DVC exists |
| InfluxDB 3 Enterprise | Yes: CLI, HTTP API, SQL, and node specification | Can enable auto-DVC depending on storage engine/version |
| InfluxDB OSS 1.x/2.x (TSM) | Does not have InfluxDB 3's DVC | Uses query/metadata mechanisms of that generation |

Key milestones to note when reading documentation:

- InfluxDB 3 Core v3.8.2 added the SQL table function `tag_values()` to query tag values.
- InfluxDB 3 Enterprise v3.9.0 introduced auto-DVC for `SHOW TAG VALUES` and `tag_values()` in the performance-upgrade preview line.
- Current Enterprise storage engine configuration docs use `--enable-auto-dvc`, `--auto-dvc-max-cardinality`, and `--auto-dvc-refresh-interval`. The older `--pt-enable-auto-dvc` name belonged to the preview phase; starting in InfluxDB 3.11, the `pt-` prefix on storage engine options was removed.

Therefore, verify the actual version, edition, and storage engine before copying auto-DVC flags. The main walkthrough of this lesson uses manual DVC on InfluxDB 3 Core; Enterprise notes are called out separately.

## 3. What Does DVC Store?

### 3.1. A Cache Is Bound to a Table

A DVC is always bound to a specific database and table. At creation time, operators choose which columns to track. A single table can have multiple DVCs with distinct names, column sets, limits, and purposes.

Example `environment` table schema:

| Column | Role | Examples |
|---|---|---|
| `site` | Tag | `plant-a`, `plant-b` |
| `room` | Tag | `boiler`, `warehouse` |
| `device_type` | Tag | `thermometer`, `flow_meter` |
| `sensor_id` | Tag | `s07`, `s08` |
| `temp_c` | Float field | `25.4`, `81.2` |
| `firmware_version` | String field | `2.4.1`, `2.5.0` |

DVCs are typically created for tags because tags are labels used to filter and group data. InfluxDB 3 docs also allow caching string-typed field columns; do not assume every numeric field type suits tag-value discovery.

### 3.2. DVC Keeps Column Combinations, Not Just Isolated Lists

Suppose a cache is created with columns in the order:

`country, county, city`

DVC stores the valid combinations observed in data:

| country | county | city |
|---|---|---|
| Austria | Salzburg | Salzburg |
| Austria | Vienna | Vienna |
| Belgium | Antwerp | Antwerp |
| Belgium | West Flanders | Bruges |
| Denmark | Capital Region | Copenhagen |

The configured column order defines the cache's hierarchy. For hierarchical data, place parent columns first and dependent columns afterward—e.g., `country → county → city`, or `site → room → device_type`.

This lets queries filter child values by parent value. Reversing the order to `city,country,county` misaligns the hierarchy with how dashboards drill down from country to city.

### 3.3. Repeated Values in Multi-Column Outputs

When querying a single column, DVC does not return duplicate values for that column. When querying multiple columns, a value can appear multiple times if paired with different values in other columns.

Example:

| country | county | city |
|---|---|---|
| Estonia | Ida-Viru County | Kohtla-Järve |
| Estonia | Ida-Viru County | Narva |

`Ida-Viru County` appears in two rows because it pairs with two different cities. This is not an erroneous duplicate; each row is a distinct combination. If only the list of counties is needed, querying `county` alone returns unique values.

### 3.4. NULL Is Also a Cached Value

If a column exists in the schema but some points omit a value for it, DVC can store `NULL` as a distinct value. When querying multiple columns, a row can contain `NULL` in the missing column position.

Applications must decide how to display `NULL`: show "Unassigned," filter it out of dropdowns, or keep it as a separate option. Do not silently convert `NULL` into an empty string if the two states carry different meanings in data.

## 4. How Does DVC Differ from `SELECT DISTINCT` and Other Caches?

### 4.1. `SELECT DISTINCT` on the Source Table

Standard queries can fetch distinct tag values:

```sql
SELECT DISTINCT site
FROM environment
WHERE time >= now() - INTERVAL '7 days'
  AND time <= now()
ORDER BY site;
```

This retrieves values within the filtered time range. Omitting time bounds on a large telemetry table can force a massive scan just to build the distinct list. Time bounds also mean values absent over the past 7 days will not be returned even if they existed earlier.

### 4.2. Querying DVC

After creating a cache on `site`, the equivalent query reads directly from DVC:

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

The query reads values currently held in cache; no time predicate on the telemetry table is needed. DVC's TTL and cardinality cap govern which values remain retained.

### 4.3. Comparing Ways to Discover Tag Values

| Method | Data source | Time range? | Characteristics |
|---|---|---|---|
| `SELECT DISTINCT column FROM table` | Raw data table | Usually needed to bound scan | Flexible, but expensive on large tables |
| SQL `distinct_cache()` | Configured DVC | No time bound on raw table needed | Fast return of values still in cache |
| SQL `tag_values()` | Tag-discovery table function | Per function/version semantics | Available from Core v3.8.2; not synonymous with operator-created DVC |
| InfluxQL `SHOW TAG VALUES` | InfluxQL metadata query API | Can include `WHERE` predicate | Enterprise auto-DVC can accelerate when enabled and supported |

`distinct_cache()` is a table function for reading created DVCs. `tag_values()` is a separate table function for tag-value discovery. On InfluxDB 3 Enterprise, auto-DVC can be configured to accelerate `SHOW TAG VALUES` and `tag_values()`; do not confuse this automatic feature with manual DVCs on Core.

### 4.4. DVC Is Not the Last Value Cache

| Criterion | Distinct Value Cache (DVC) | Last Value Cache (LVC) |
|---|---|---|
| Purpose | List of distinct column values | Latest field values per series |
| Example | Lists of `site`, `room`, `device_type` | Latest temperature for each `sensor_id` |
| Output | Column value combinations | Rows containing latest field values |
| SQL function | `distinct_cache()` | `last_cache()` |
| Question answered | "Which tag values exist?" | "What is the latest value for a device?" |

DVC is also neither the Parquet file cache, a query result cache, nor a general index for arbitrary SQL predicates. Each mechanism solves a distinct access pattern.

## 5. Creating a DVC with the `influxdb3` CLI

### 5.1. Prerequisites Before Creation

Before creating a DVC, ensure:

1. The target database exists.
2. The table exists in the database.
3. Columns to cache already exist or are recognized by the engine.
4. You have a token permitted to administer caches on the database.
5. You have decided on discovery columns, hierarchical order, and cardinality/age limits.

Example creating a cache for `site`, `room`, and `device_type`:

```bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  --columns site,room,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  environment_filters
```

In this example:

- `--database`: database containing the table.
- `--table`: table to cache.
- `--columns`: comma-separated list of distinct columns.
- `--max-cardinality`: maximum column combinations cached.
- `--max-age`: maximum duration a value is kept, using duration strings such as `24h`, `30d`.
- `environment_filters`: DVC name; if omitted, the CLI may auto-generate a name.

The token is passed via environment variable to avoid putting secrets in scripts or command history. Substitute your actual database, table, column names, and token.

### 5.2. Cardinality Is the Number of Column Combinations

For a `site,room,device_type` cache, cardinality is the number of unique three-column combinations, not the sum of unique values in each column individually.

For example, given:

- 3 sites.
- 10 rooms per site.
- 4 device types per room.

The theoretical full-product maximum is 3 × 10 × 4 = 120. If only 80 combinations actually appear in data, DVC stores 80 combinations and does not fabricate the 40 unseen ones.

### 5.3. Default Limits and How to Choose Them

Current InfluxDB 3 Core docs specify:

| Parameter | Default | Meaning |
|---|---:|---|
| `max-cardinality` | `100000` | Up to 100,000 value combinations in cache |
| `max-age` | `24h` | Values kept for up to 24 hours |

Each value has its age refreshed whenever it is written again. When the cardinality cap is exceeded, oldest values can be evicted to make room for new ones. Thus, a bounded DVC is a list of recent values per cache policy, not a permanent historical catalog.

Do not pick an overly large `max-cardinality` blindly. Estimate real combination counts, observe memory and query latency, and raise limits only with supporting measurements.

## 6. Creating a DVC via HTTP API

If an administrative application automates cache creation, use endpoint:

`POST /api/v3/configure/distinct_cache`

JSON request example:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/distinct_cache" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "telemetry",
    "table": "environment",
    "name": "environment_filters",
    "columns": ["site", "room", "device_type"],
    "max_cardinality": 10000,
    "max_age": 86400
  }'
```

The API uses a JSON array for `columns`, while the CLI uses a comma-separated string. The API takes `max_age` in seconds; `86400` corresponds to 24 hours. The CLI takes human-friendly durations such as `24h`.

Key fields:

| JSON field | Required? | Meaning |
|---|---|---|
| `db` | Yes | Database |
| `table` | Yes | Table |
| `columns` | Yes | List of cached columns |
| `name` | No | Cache name |
| `max_cardinality` | No | Maximum combinations |
| `max_age` | No | Maximum age, in seconds |

The API returns success when the cache is created. If an identical cache configuration already exists, the response may indicate no additional cache was created; check exact status codes in your server version's API docs. Do not treat every non-2xx response as "created."

DVC affects server memory. Grant cache creation/deletion only to appropriate administrative tokens; regular dashboard apps only need query permissions.

## 7. Querying DVC with SQL

### 7.1. Retrieving All Combinations

```sql
SELECT *
FROM distinct_cache('environment', 'environment_filters');
```

This query returns value combinations held in the cache. There are no point timestamps because DVC is not a raw time-series table.

### 7.2. Retrieving a Single-Column List

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

Used for the `site` dropdown. A single selected column does not repeat values in DVC output.

### 7.3. Filtering Child Values by Parent Value

Get rooms in a site:

```sql
SELECT room
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room;
```

Get device types in a room:

```sql
SELECT device_type
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
  AND room = 'boiler'
ORDER BY device_type;
```

This structures cascading dropdowns. When a user switches site, the app re-queries rooms; when the user switches room, the app re-queries device types.

### 7.4. Multiple Caches on the Same Table

One table can have multiple DVCs. For example:

- `environment_filters`: `site,room,device_type`.
- `environment_firmware`: `site,firmware_version`.
- `environment_owners`: `site,owner_team`.

When a table has multiple DVCs, explicitly specify the cache name in `distinct_cache('table','cache_name')` so queries read the right column set. Do not assume the first or newest cache is picked automatically as desired.

### 7.5. DVC Can Only Be Queried with SQL

`distinct_cache()` must appear in the `FROM` clause of a SQL `SELECT`. InfluxQL does not support this function.

Valid example:

```sql
SELECT city
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Spain';
```

Do not write:

```sql
SHOW TAG VALUES FROM distinct_cache('wind_data', 'wind_locations');
```

If an application uses InfluxQL exclusively, use `SHOW TAG VALUES` syntax per edition/version support. For manual DVCs, SQL is the documented direct query path.

## 8. Integration with Grafana and Filter UIs

### 8.1. Dependent Template Variables

An EU wind dashboard may have three variables:

1. `country`: list of countries.
2. `county`: counties in the selected country.
3. `city`: cities in the selected country and county.

Variable queries:

```sql
-- country variable
SELECT country
FROM distinct_cache('wind_data', 'wind_locations')
ORDER BY country;
```

```sql
-- county variable
SELECT county
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Austria'
ORDER BY county;
```

```sql
-- city variable
SELECT city
FROM distinct_cache('wind_data', 'wind_locations')
WHERE country = 'Austria'
  AND county = 'Vienna'
ORDER BY city;
```

In Grafana, replace sample values with selected variables, use Grafana's proper quoting formats, and test multi-select/All options. Never concatenate arbitrary user input directly into SQL; rely on Grafana's variable escaping/formatting.

Once `country`/`county`/`city` are selected, the actual data query still reads the time-series table:

```sql
SELECT time, city, wind_speed
FROM wind_data
WHERE time >= now() - INTERVAL '1 hour'
  AND time <= now()
  AND country = 'Austria'
  AND county = 'Vienna'
  AND city = 'Vienna'
ORDER BY time DESC
LIMIT 1000;
```

DVC only supplies choices for the UI; it does not replace panel data queries.

### 8.2. InfluxDB 3 Explorer

DVCs can be managed in Explorer:

1. Open Configure → Caches.
2. Select the Distinct Value Caches tab.
3. Choose a database to view caches bound to that database.
4. Create a cache with name, database, table, columns, max cardinality, and max age.
5. Go to Query Data → Data Explorer and open a table with the DVC badge.
6. Choose the cache name or column so Explorer generates a SQL query reading the DVC.

How Explorer is installed depends on the server: Enterprise from v3.11 can bundle WASM-based Explorer; Core and older Enterprise require deploying Explorer per corresponding installation instructions. Do not assume every InfluxDB 3 server has the same Explorer UI built in and enabled.

### 8.3. Auto-DVC in InfluxDB 3 Enterprise

Auto-DVC is an Enterprise-specific option that automatically creates caches for tag-discovery query paths such as InfluxQL `SHOW TAG VALUES` and SQL `tag_values()` when supported by version/storage engine.

In current Enterprise storage engine config docs:

| Option | Default | Meaning |
|---|---:|---|
| `--enable-auto-dvc` | Disabled | Enable automatic DVC creation |
| `--auto-dvc-max-cardinality` | `100000` | Cardinality cap for auto-created caches |
| `--auto-dvc-refresh-interval` | `10m` | Background refresh interval; minimum `1s` |

These options belong to the storage engine documented in current Enterprise guides. Older names prefixed with `--pt-` belonged to the performance-upgrade preview phase; from v3.11, that prefix was removed. Do not apply these flags to InfluxDB 3 Core or another Enterprise release without checking `influxdb3 serve --help-all` and exact-version documentation.

Auto-DVC fits scenarios where you want the system to automatically optimize `SHOW TAG VALUES`/`tag_values()`. Manual DVC fits scenarios where operations teams want explicit control over exact tables, columns, cache names, TTLs, and caps.

## 9. Monitoring, Refreshing, and Deleting DVCs

### 9.1. Listing Existing Caches

Use the `distinct_caches` system table:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
```

The system table confirms registered caches, linked tables, and configuration reported by the server. Use it to verify post-deployment state or investigate wrong cache names.

### 9.2. New Data Flowing into the Cache

When a new point is written to a table with a DVC, values in cached columns update the DVC. If new values form an unseen combination, cardinality grows. If existing values are written again, their age is refreshed per TTL mechanics.

DVC does not turn expired-TTL values into permanent history. If a complete catalog spanning months or years is required, store the master catalog in a reference table or master-data service; do not use a short-lived cache as the sole source of truth.

### 9.3. DVC Is an In-Memory Cache

DVC consumes node memory. Larger caches need more RAM; high cardinality increases memory footprint and can impact query performance. When the server stops, the DVC is flushed because it lives in memory. Core documentation notes that caches load historical data on creation and reload on restart, while warning there can be a window where some values do not reappear until new data is written.

Therefore, after a restart:

- Do not assume dropdowns immediately contain the complete list.
- Check cache state and query results on the actual node.
- Monitor data loading/new writes before marking the cache warm.
- If lists must be complete immediately on boot, maintain an independent canonical catalog or a warm-up/reconciliation workflow.

In Enterprise clusters, `node-spec` can restrict which nodes load historical data. Excluded nodes can still serve the cache and receive new writes, yet results on those nodes may only include values written since cache creation or node restart. Restrict nodes only when temporary incompleteness is acceptable and a warm-up plan exists.

### 9.4. Deleting an Unused DVC

CLI:

```bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  environment_filters
```

The HTTP API uses `DELETE /api/v3/configure/distinct_cache` with query parameters `db`, `table`, and `name`. Deleting a DVC does not delete points in the source table; it only removes the selected cache/configuration.

Before deleting, verify which dashboards, Grafana variables, apps, or scripts still reference that cache name. To change column sets or caps, create a new configuration with a planned consumer cutover, verify results, and then delete the old cache.

## 10. Designing DVCs to Avoid Missing Values or Excessive RAM Usage

### 10.1. Choose Columns Useful for Filters

Prioritize columns users genuinely select or filter on:

- `site`, `region`, `environment`, `device_type`, `service`, `host`.
- Hierarchical columns like `country`, `county`, `city`.
- String fields useful for discovery, such as `firmware_version` or `status_label`.

Do not cache every tag just because you can. Each column adds breadth and expands combinations the cache must track.

### 10.2. Avoid Extremely High-Cardinality Columns

Columns generally unsuitable for dropdown distinct caches:

- UUIDs or request IDs fresh on almost every point.
- Timestamps, sequence numbers, or trace IDs.
- Random per-event values.
- Identifiers generated per retry.

If nearly every row has a unique value, the DVC can grow close to the row count, consuming RAM and hurting cache efficiency. DVC targets selectable value lists, not an exhaustive per-event directory.

### 10.3. Order Columns Hierarchically

When one column depends on another, put parent columns first:

| Model | Recommended order |
|---|---|
| Geography | `country,county,city` |
| Infrastructure | `region,site,rack,host` |
| Factory | `plant,area,line,machine` |
| Services | `environment,namespace,service,instance_type` |

Configuration order sets cache hierarchy and governs how filtered queries leverage data. Design around how users navigate filters rather than arbitrary alphabetical order.

### 10.4. Choose TTL Based on Business Needs

| Value type | Design-level TTL reference |
|---|---|
| Slowly changing site/region lists | May need longer TTL |
| Ephemeral hosts/instances created and destroyed often | Shorter TTL to drop stale values |
| Deployment/firmware status | Match rollout cadence |
| Temporary event labels | Short TTL and tight cardinality cap |

These are design suggestions, not product defaults. Current product default is 24 hours; final choices depend on churn rate and dropdown accuracy requirements.

### 10.5. Cardinality Caps and Accepting Incompleteness

When `max-cardinality` is exceeded, oldest values can be evicted to make room for new ones. This protects memory but can drop rarely appearing values from dropdowns.

If the business requirement is "every site that ever existed must remain selectable," a TTL/cap-bounded DVC is insufficient as a canonical catalog. Use a dimension/reference table or inventory service as the complete source, while using DVC to accelerate discovery of recent values.

### 10.6. Monitor Instead of Guessing

Track at least:

- Number of DVCs per database/table.
- Columns and column order for each cache.
- `max_cardinality`, `max_age`, and expected combination counts.
- Node memory and DVC query latency.
- Frequency of values disappearing from dropdowns due to TTL/caps.
- Cache status after restarts and warm-up progress.
- Consistency across Enterprise nodes if `node-spec` is used.

When signs of oversized caches appear, trim column counts, split caches by purpose, or lower TTL/cardinality before blindly adding RAM.

## 11. Common Troubleshooting

| Symptom | Possible cause | Check/remediation |
|---|---|---|
| `distinct_cache()` reports cache not found | Wrong database, table, or cache name | Inspect `distinct_caches` system table and names passed to SQL |
| Cannot create cache | Table/column does not exist yet or token lacks permissions | Check schema, database, token, and API response |
| DVC query omits new values | Write missed table, cache missed write, or node warming up | Verify write, query raw table, and inspect cache state |
| Dropdown missing older values | TTL expired or `max-cardinality` exceeded | Inspect `max-age`/`max-cardinality`; use reference table for full history |
| DVC returns multiple rows with the same county | Querying multiple columns where county pairs with multiple cities | `SELECT county` alone or filter by `country` |
| `NULL` appears in results | Some rows lack values in the cached column | Handle `NULL` in UI per business rules |
| Cache consumes high RAM | Caching too many columns or high cardinality | Drop dynamic ID columns, lower cap, split caches by purpose |
| InfluxQL reports `distinct_cache()` unsupported | Used a SQL table function in InfluxQL | Run query as SQL; InfluxQL does not support this function |
| Results differ across Enterprise nodes | Only some nodes loaded historical data per node specification | Inspect `node-spec`, warm-up, and serving query node |
| Auto-DVC does not activate | Enterprise option disabled or wrong flag for version/storage engine | Check edition, version, `serve --help-all`, and current flag names |

Never troubleshoot by repeatedly creating new caches with random names. That consumes more resources, confuses consumers, and masks the real cause.

## 12. Hands-On Exercise: Building Site/Room/Device Filters

### 12.1. Scenario

Database `telemetry` has table `environment` with tags `site`, `room`, `device_type`, `sensor_id`; float field `temp_c` and string field `firmware_version`. The dashboard needs three cascading dropdowns: `site → room → device type`.

Objectives:

1. Create a DVC for the three tags.
2. Retrieve the list of sites.
3. Retrieve rooms for a chosen site.
4. Retrieve device types for a chosen site and room.
5. Inspect cache metadata and clean up the cache afterward.

### 12.2. Create the Cache

```bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  --columns site,room,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  environment_filters
```

### 12.3. Query the Site Dropdown

```sql
SELECT site
FROM distinct_cache('environment', 'environment_filters')
ORDER BY site;
```

Record the returned sites. If the list is empty, check that the table has data and the cache matches the right database/table.

### 12.4. Query Rooms by Site

```sql
SELECT room
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room;
```

Replace `plant-a` with an actual site value. Output should show rooms present in combinations with the chosen site.

### 12.5. Query Device Types by Site and Room

```sql
SELECT device_type
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
  AND room = 'boiler'
ORDER BY device_type;
```

Output shows device types observed in room `boiler` at `plant-a`.

### 12.6. Inspect All Combinations

```sql
SELECT *
FROM distinct_cache('environment', 'environment_filters')
WHERE site = 'plant-a'
ORDER BY room, device_type;
```

Cross-check room/device-type combinations against source data. If a device is missing during the cache's active window, its TTL may have expired or it may never have been written to the table.

### 12.7. Inspect Metadata and Clean Up

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
```

After confirming the cache name and config, delete the lab cache if no longer needed:

```bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table environment \
  environment_filters
```

Do not delete caches actively used by dashboards or services.

## 13. Exercises and Solutions

### Exercise 1 — Choosing Columns for a DVC

A dashboard filters by `region`, `cluster`, `namespace`, and `pod_uid`. Which columns belong in a DVC?

**Answer:** `region`, `cluster`, and `namespace` are typically useful for cascading dropdowns. `pod_uid` usually has high cardinality and constant churn; cache it only if selecting individual pods is truly necessary and you have sized combinations, TTL, and memory.

### Exercise 2 — Combination Cardinality

A cache has 4 sites, 5 rooms/site, and 3 device types/room. Assume every combination exists. What is the maximum cardinality?

**Answer:** 4 × 5 × 3 = 60 combinations. If only 42 combinations appear in data, the cache only needs to store those 42 actual combinations.

### Exercise 3 — Why Does `county` Repeat?

`SELECT country, county, city FROM distinct_cache(...)` shows `county` appearing twice.

**Answer:** The same county is paired with two different cities, so the two rows are two valid combinations. Querying a single column `SELECT county ...` returns a unique list of counties.

### Exercise 4 — Why Did an Old Value Vanish from the Cache?

A value used to appear in the dropdown but disappeared after several days with no new points.

**Answer:** Either the value exceeded `max-age` or was evicted when the cache hit `max-cardinality`. DVC is not a permanent historical catalog; use a reference table if every historical value must be kept.

### Exercise 5 — Why Can't InfluxQL Query DVC?

An application sends `SELECT * FROM distinct_cache(...)` to the InfluxQL endpoint.

**Answer:** `distinct_cache()` is a SQL table function. InfluxQL does not support it; execute the query via the SQL query API or SQL CLI query.

### Exercise 6 — Why Does DVC Contain NULL?

Some rows lack the `room` column even though it exists in the schema.

**Answer:** `NULL` is treated as a value and can be cached. Applications must decide whether to display it, filter it out, or label it "Unassigned."

### Exercise 7 — Enterprise Cluster Returns Inconsistent Results

A cache was configured so only two nodes load historical data. Queries hitting another node return only values written after cache creation.

**Answer:** Nodes excluded from `node-spec` do not load historical values. Those nodes still serve the cache and accept new writes, so results may temporarily miss history. Expand `node-spec` or manage/wait for warm-up per cluster architecture.

### Exercise 8 — Should `request_id` Be Cached?

Every request generates a unique UUID and the dashboard never filters by request ID.

**Answer:** No. Cardinality approaches request count, bloating the cache and wasting RAM without helping tag discovery. Cache only columns actually used by filters.

### Self-Check Questions

1. **What is DVC?** An in-memory cache of distinct values for one or more selected columns in an InfluxDB 3 table.
2. **What is DVC commonly used for?** Populating dropdowns, Grafana variables, and tag-value discovery.
3. **Can one table have multiple DVCs?** Yes.
4. **Does DVC store full points?** No; it stores configured column value combinations.
5. **Does DVC usually cache tags or fields?** Usually tags; string fields can also be cached.
6. **What does configured column order determine?** The cache hierarchy; parent columns should precede child columns.
7. **How is DVC cardinality calculated?** The number of unique value combinations across cached columns.
8. **Can a value repeat in multi-column results?** Yes, when paired with different values in other columns.
9. **Are NULLs cached?** Yes, NULL is treated as a value.
10. **How long does DVC retain values by default?** `max-age` defaults to 24 hours.
11. **What is the default cardinality limit?** `max-cardinality` defaults to 100,000 combinations.
12. **How do CLI and HTTP API differ in `max-age` format?** CLI uses durations such as `24h`; API uses seconds such as `86400`.
13. **Which SQL function reads a DVC?** `distinct_cache('table','cache')`.
14. **Does InfluxQL support `distinct_cache()`?** No.
15. **How does DVC differ from LVC?** DVC returns distinct column value lists; LVC returns latest field values per series.
16. **Is DVC a permanent catalog source?** No; TTL, cardinality, and restarts affect cached data.
17. **Does InfluxDB Core support manual DVC creation?** Yes, via CLI or HTTP API.
18. **What is Auto-DVC?** An Enterprise option that automatically creates DVCs for certain tag-discovery queries when supported by version/storage engine and enabled.
19. **What should be used if every historical value ever seen is needed?** Use a reference table or inventory as the canonical source; do not rely on TTL/cap-bounded caches.
20. **After deleting a DVC, are points in the source table lost?** No; only the cache is deleted.

## 14. Official Reference Documentation

- [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/).
- [InfluxDB 3 Core — Create a Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/create/).
- [InfluxDB 3 Core — Cache distinct values HTTP API](https://docs.influxdata.com/influxdb3/core/api/cache-distinct-values/).
- [InfluxDB 3 Core — SQL cache functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/cache/).
- [InfluxDB 3 Core — influxdb3 create distinct_cache CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/distinct_cache/).
- [InfluxDB 3 Enterprise — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/distinct-value-cache/).
- [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
- [InfluxDB 3 Explorer — Manage Distinct Value Caches](https://docs.influxdata.com/influxdb3/explorer/manage-caches/distinct-value-caches/).
- [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/).
- [InfluxData — Query distinct tag values with DVC](https://www.influxdata.com/blog/query-distinct-tag-values-influxdb/).

**Remember:** DVC is an in-memory cache of column value combinations needed for discovery, typically tags. Create caches matching the exact table and column hierarchy, bound cardinality/TTL to your needs, and query using SQL `distinct_cache()`. DVC accelerates dropdowns and dashboards without replacing source tables or canonical historical catalogs; monitor memory, TTL, cache warm-up, and differences between Core and Enterprise options.
