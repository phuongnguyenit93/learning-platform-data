# Connecting Grafana with the Appropriate Query Language and Authentication Method

> **Chapter:** Dashboards and Alerts. **Scope:** configuring the InfluxDB data source in Grafana; selecting the right query language and authentication credentials for InfluxDB 1.x, 2.x, or 3.x; testing the connection, writing time-series queries, and deploying repeatable datasource configurations. Examples use the **telemetry** database/bucket, **env_sensor** measurement/table, **site** and **device_id** tags, and **temperature_c** field.

Grafana connects to InfluxDB through the **InfluxDB data source**. The data source stores the server address, query language, database or bucket, and credentials; dashboard panels, Explore, and Grafana Alerting use that data source to send queries. Selecting the right query language is the first prerequisite: InfluxDB 1.x primarily uses InfluxQL, InfluxDB 2.x typically uses Flux, while InfluxDB 3.x supports SQL and InfluxQL but does not support Flux.

The authentication method also depends on the version and query language. InfluxDB 1.x typically uses username/password; InfluxDB 2.x uses an API token, organization, and bucket for Flux; InfluxDB 3.x uses a token with database read permissions. A misconfigured language or sending a token in the wrong header format can cause Save & test to fail even when the server is running.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Create an InfluxDB data source in Grafana and understand the roles of URL, product, query language, and database settings.
2. Choose InfluxQL, Flux, or SQL according to the InfluxDB generation.
3. Configure username/password, API token, Authorization header, and TLS depending on the scenario.
4. Understand the differences between database, bucket, organization, and DBRP mapping.
5. Connect to InfluxDB 3 Core using a compatible Grafana version and understand SQL's HTTP/2 requirement.
6. Write sample queries with time filters for InfluxQL, Flux, and SQL.
7. Use the Time series format properly and return the time column so Grafana can render graphs.
8. Provision a datasource with YAML, storing credentials in secureJsonData and environment variables.
9. Diagnose network, URL, TLS, 401, 403, wrong query language, and DBRP errors.
10. Restrict datasource permissions to the minimum required read access and avoid leaking tokens.
11. Verify the datasource in Explore before attaching it to dashboards or alert rules.

## 2. How the Grafana InfluxDB Data Source Works

Grafana has a built-in InfluxDB data source plugin included in Grafana OSS and Grafana Enterprise distributions. Typically, no separate plugin installation is required. The plugin is packaged independently and can be updated according to Grafana's plugin lifecycle.

A data source is a shared connection configuration. A dashboard can have multiple panels using the same data source; a panel can also query multiple data sources if combining data is needed. Each data source should have a descriptive name indicating its environment and purpose, for example:

- `InfluxDB-Prod-SQL`: InfluxDB 3 production, SQL queries.
- `InfluxDB-Stage-Flux`: InfluxDB 2 staging, Flux queries.
- `InfluxDB-Legacy-InfluxQL`: maintained 1.x system.

Grafana does not provision an InfluxDB server on its own. You must have a running InfluxDB instance reachable from the Grafana server or Grafana Cloud over an appropriate network connection.

### 2.1 Query Path

```mermaid
flowchart LR
    A["Dashboard panel / Explore / Alert rule"] --> B["Grafana InfluxDB data source"]
    B --> C["Query language + URL + credentials"]
    C --> D["InfluxDB API"]
    D --> E["Database / bucket"]
    E --> D
    D --> B
    B --> F["Data frame"]
    F --> G["Visualization / alert evaluation"]
```

Grafana substitutes macros such as time range and interval based on the dashboard context before sending the query. InfluxDB executes the query and returns results; Grafana converts the results into data frames to render charts, tables, or evaluate alert conditions.

### 2.2 Where Is the Connection Made From?

For a datasource running in backend/proxy mode, the Grafana server is the party connecting to InfluxDB. The URL must be reachable from the environment running Grafana, not necessarily reachable from the user's browser.

If Grafana runs in Docker and InfluxDB is in another container, `http://localhost:8086` usually points to the Grafana container itself. Use a DNS service name or hostname/IP that the Grafana container can resolve, such as `http://influxdb:8086`.

If using Grafana Cloud to access an InfluxDB instance inside a private network, configure Private Data Source Connect (PDC). Do not use `localhost` or `127.0.0.1` as the InfluxDB address over PDC because loopback does not point to the database server in the private network.

## 3. Choosing the Right Query Language for the Version

The Grafana InfluxDB data source supports three languages: InfluxQL, Flux, and SQL. Not every language is available on every product.

| InfluxDB Product | Appropriate Query Language | Notes |
|---|---|---|
| OSS/Enterprise 1.x | InfluxQL | Flux can be used starting in InfluxDB 1.8 when enabled; InfluxQL remains the primary choice |
| OSS/Cloud 2.x | Flux or InfluxQL | InfluxQL uses the v1 compatibility API and requires DBRP mapping |
| OSS/Enterprise 3.x | SQL or InfluxQL | Flux is not supported |
| Cloud Serverless | SQL, InfluxQL, and Flux depending on product configuration | Check the current product matrix |
| Cloud Dedicated / Clustered | SQL or InfluxQL | SQL is the recommended choice for new deployments |

### 3.1 InfluxDB 1.x: Prefer InfluxQL

InfluxDB 1.x is organized around database, retention policy, measurement, tag, field, and timestamp. InfluxQL is the primary query language, with familiar syntax:

```sql
SELECT mean("temperature_c")
FROM "env_sensor"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY time(1m), "device_id"
fill(null)
```

If running InfluxDB 1.8 with Flux enabled, Grafana can use Flux. However, do not choose Flux merely because a sample dashboard found online uses Flux; verify first that the server supports Flux and the corresponding endpoint.

### 3.2 InfluxDB 2.x: Flux or InfluxQL

Flux is commonly used with InfluxDB 2.x. The data source requires:

- The InfluxDB 2.x URL.
- Organization.
- Default Bucket.
- An API token with read access to the bucket being queried.

Flux example:

```flux
from(bucket: v.defaultBucket)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r["_measurement"] == "env_sensor")
  |> filter(fn: (r) => r["_field"] == "temperature_c")
  |> filter(fn: (r) => r["site"] == "hcm")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> yield(name: "mean")
```

InfluxQL can still be used with InfluxDB 2.x via the v1 compatibility API. In that case, the database/retention policy must be mapped to a bucket using DBRP mapping. The data source sends the token in the HTTP header `Authorization: Token <token>`; do not configure InfluxQL as if it uses Flux organization/bucket settings.

### 3.3 InfluxDB 3.x: SQL Is Recommended

InfluxDB 3.x supports SQL and InfluxQL. SQL is the recommended choice for new deployments and when you need JOINs, subqueries, or SQL capabilities supported by the engine. InfluxQL is useful when maintaining legacy queries during a migration.

Flux is not supported on InfluxDB 3.x. If you select Flux in Grafana for a 3.x server, the health check and panel queries will fail because the datasource sends requests to an incompatible API.

With InfluxDB 3, a bucket corresponds to a database; a measurement corresponds to a table; tags, fields, and time appear as columns in SQL results. Example:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time
```

### 3.4 Choosing the Language in the Datasource Is a Configuration Decision

The query language does not just change the syntax in the editor. It determines:

- The API endpoint Grafana calls.
- Which fields are required in Database settings.
- How Grafana authenticates.
- Macros and time range handling.
- The response format expected by the query editor.

Therefore, when migrating dashboards across InfluxDB generations, you must review both the datasource and every panel's query. Changing the URL to a new server while keeping the old language is not a complete migration.

## 4. Authentication Matrix by Version and Language

| InfluxDB and Language | Datasource Fields | Credentials |
|---|---|---|
| 1.x + InfluxQL | Database, User, Password | Username/password; Basic authentication when server auth is enabled |
| 1.8+ + Flux | Organization (compatibility value), Default Bucket, Token | When auth is enabled, token in `username:password` format |
| 2.x + Flux | Organization, Default Bucket, Token | API token with read permission on the bucket |
| 2.x + InfluxQL | Database, HTTP header Authorization | `Token <API_TOKEN>` and DBRP mapping |
| 3.x + SQL | Database, Token | Token with read permission on the database |
| 3.x + InfluxQL | Database, User, Password | User is a non-empty string; Password is the database token |

### 4.1 Distinguishing Grafana Credentials from InfluxDB Credentials

There are two separate permission systems:

- Grafana accounts govern who can create datasources, edit dashboards, and view panels.
- InfluxDB credentials determine whether the datasource is allowed to read a database/bucket.

Users with permission to view a dashboard in Grafana do not automatically have permission to query InfluxDB directly. With a datasource using backend/proxy mode, Grafana executes queries using the credentials stored in the datasource; read permissions on InfluxDB are still enforced against that token or username/password.

### 4.2 Least Privilege Principle

Create credentials that only have read access to the databases/buckets the dashboard needs. Do not use an admin token for every datasource, do not use a Telegraf ingest token when only read access is needed, and do not reuse production tokens in development environments.

Separating credentials by environment and workload helps limit blast radius if a token is exposed. If Grafana only reads telemetry, the token does not need write or database admin permissions.

## 5. Creating a Datasource in the Grafana UI

### 5.1 Prerequisites Before Configuration

Prepare in advance:

1. An InfluxDB server that is running and whose endpoint is reachable from Grafana.
2. The InfluxDB product/edition and version identified.
3. The database or bucket to query.
4. A query language compatible with the server.
5. Credentials with read permissions on the data.
6. CA certificate or client certificate if the server uses internal TLS/mTLS.
7. For InfluxDB 2.x + InfluxQL, DBRP mapping already created.

The operator needs Administrator privileges in Grafana to create a datasource.

### 5.2 Steps in the UI

1. Open Grafana.
2. Navigate to **Connections → Data sources** or **Connections → Add new connection** depending on the UI version.
3. Search for and select **InfluxDB**.
4. Click **Add new data source**.
5. Give it an identifiable name, e.g., `InfluxDB-Prod-SQL`.
6. Enter the full URL, including protocol, hostname, and port.
7. Select the Product matching the generation/edition.
8. Select the appropriate Query language.
9. Fill in the Database settings fields that appear based on the chosen language.
10. Expand Auth and TLS/SSL Settings if Basic auth, a CA cert, or a client certificate is needed.
11. Click **Save & test**.
12. After the test succeeds, open **Explore**, select the datasource, and run a query with a short time range.

Do not rename the datasource before saving the configuration for the first time if the URL is still empty. Grafana may validate the entire configuration and return an error because the datasource has no URL yet.

### 5.3 URL and Port

The URL must include the protocol:

- InfluxDB 1.x/2.x commonly uses `http://<host>:8086` or HTTPS.
- InfluxDB 3 Core commonly uses `http://<host>:8181` or HTTPS depending on server configuration.
- InfluxDB Cloud uses the regional URL provided by the vendor; do not replace it with a localhost address.

The common default API port for InfluxDB 1.x/2.x is 8086. InfluxDB 3 Core commonly uses 8181. Do not copy the port from examples if your deployment changed the port or placed a reverse proxy in front.

## 6. Configuring Grafana with InfluxDB 3 Core

InfluxDB 3 Core has a specific note regarding the Grafana UI. Current InfluxData documentation requires Grafana **12.2 or later** and enabling the feature flag `newInfluxDSConfigPageDesign` to use the new datasource configuration page with SQL support.

On self-hosted Grafana, configure the feature flag in `grafana.ini`:

```ini
[feature_toggles]
enable = newInfluxDSConfigPageDesign
```

Restart Grafana after changing the configuration if required by your deployment. On Windows, the file is typically in Grafana's `conf` directory; Linux packages typically use `/etc/grafana/grafana.ini`.

### 6.1 Product Selection

In the current UI, the Product list may not have a dedicated InfluxDB 3 Core entry yet. According to InfluxData documentation, select **InfluxDB Enterprise 3.x** to configure the datasource for Core, then choose SQL or InfluxQL.

### 6.2 SQL Connection

Settings:

| Field | Value |
|---|---|
| URL | InfluxDB 3 Core URL, e.g., HTTPS on port 8181 |
| Product | InfluxDB Enterprise 3.x |
| Query language | SQL |
| Database | InfluxDB 3 database name |
| Token | Token with database read permission; current InfluxDB 3 Core guides use an admin token with read access to the database |

Grafana's SQL mode uses Flight SQL over gRPC. With InfluxDB 3 Core, this protocol requires HTTP/2. If Grafana connects through HAProxy, nginx, or a load balancer, the proxy must support end-to-end HTTP/2 for the gRPC path.

If the server does not have TLS enabled, open Advanced Database Settings and enable **Insecure Connection** per the datasource guide to allow non-TLS gRPC. This setting is for unencrypted connections; do not confuse it with the Skip TLS verify option.

### 6.3 InfluxQL Connection

If choosing InfluxQL:

- Database: database name.
- User: a non-empty string; with Core, an arbitrary identifying value can be used.
- Password: a database token with read permission on the database.
- HTTP Method: POST is recommended; GET can be used when appropriate.

InfluxQL uses HTTP/1.1, so it does not depend on Flight SQL's HTTP/2 requirement. This can be a compatible option when an existing reverse proxy does not yet support gRPC/HTTP2, though you should weigh InfluxQL's query capabilities before choosing it.

## 7. Auth, TLS, and Securing the Connection

### 7.1 No Authentication

No authentication is only suitable for local or isolated test environments. Grafana recommends configuring an authentication method for datasources. Never leave an InfluxDB endpoint reachable over untrusted networks without authentication.

### 7.2 Basic Authentication

Basic auth uses a username and password. It is appropriate for InfluxDB 1.x when server authentication is enabled. Do not enter an InfluxDB 2.x or 3.x token into the Basic auth password field unless that version's API/compatibility mode explicitly specifies it.

### 7.3 API Token

Tokens are entered in the Token field when the datasource language/product supports tokens directly, for example:

- InfluxDB 2.x + Flux.
- InfluxDB 3.x + SQL.

For InfluxDB 2.x + InfluxQL, Grafana provisioning typically sets the header name to `Authorization` and the header value to `Token <API_TOKEN>`. This is the header required by the v1 compatibility API.

For InfluxDB 3 Core + InfluxQL, the password is the database token; the user only needs a non-empty string. Do not swap token rules across Flux, InfluxQL, and SQL.

### 7.4 CA Certificate and TLS Client Authentication

When InfluxDB uses a certificate signed by an internal CA, configure the CA certificate under Auth and TLS/SSL Settings so Grafana can verify the server. If InfluxDB requires mutual TLS, enable TLS client auth and provide:

- Server name.
- Client certificate.
- Client key.

Grafana encrypts and stores TLS certificates in Grafana's database. Only use client certificates issued specifically for the Grafana workload.

### 7.5 Skip TLS Verify

Skip TLS verify bypasses server certificate verification. It can help quickly diagnose a test environment using a self-signed certificate, but it weakens protection against man-in-the-middle attacks. Do not use this option as a production solution; install the CA certificate properly.

## 8. Queries and Macros by Language

Grafana replaces macros with the current time range, interval, and dashboard selections. Always bound queries by the time range being viewed; avoid querying the entire retention period in a panel displaying a small chart.

### 8.1 InfluxQL in Dashboards

Example fetching average temperature per device:

```sql
SELECT mean("temperature_c")
FROM "env_sensor"
WHERE $timeFilter
  AND "site" = 'hcm'
GROUP BY time($__interval), "device_id"
fill(null)
```

In raw query mode, `WHERE $timeFilter` is required. When grouping by time, use an appropriate aggregation and `GROUP BY time($__interval)` to reduce the number of points returned. Omitting the time filter or grouping time over a large range can cause InfluxDB to return too many points, slowing down the browser or panel.

With multi-value dashboard variables in InfluxQL, Grafana can interpolate the list into a regular expression. Use the `=~` operator and matching regex syntax instead of comparing with `=` against a single string.

### 8.2 Flux in Dashboards

Example for InfluxDB 2.x:

```flux
from(bucket: v.defaultBucket)
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) => r["_measurement"] == "env_sensor")
  |> filter(fn: (r) => r["_field"] == "temperature_c")
  |> filter(fn: (r) => r["site"] == "hcm")
  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)
  |> yield(name: "mean")
```

Key variables:

| Variable | Meaning |
|---|---|
| `v.timeRangeStart` | Start timestamp of the selected time range |
| `v.timeRangeStop` | End timestamp of the time range |
| `v.windowPeriod` | Aggregation interval Grafana computes from the time range and panel width |
| `v.defaultBucket` | Default Bucket in the datasource |
| `v.organization` | Organization in the datasource |

Flux is only for products that support Flux. Do not use this query with InfluxDB 3 Core, OSS 3.x, or Enterprise 3.x.

### 8.3 SQL in InfluxDB 3 Dashboards

Example aggregating by the interval computed by Grafana:

```sql
SELECT
  $__dateBin(time) AS time,
  site,
  mean(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE $__timeFilter(time)
  AND site = 'hcm'
GROUP BY $__dateBin(time), site
ORDER BY time
```

Common macros:

| Macro | Effect |
|---|---|
| `$__timeFrom` | Start of the current time range |
| `$__timeTo` | End of the current time range |
| `$__timeFilter(time)` | Generates a time range filter condition on the time column |
| `$__interval` | Time interval computed by Grafana |
| `$__dateBin(time)` | Groups timestamps by the current interval using date_bin |
| `$__timeGroup(time)` | Groups by time interval |

To render as Time series, the SELECT must return a timestamp column. With InfluxDB 3, explicitly select the `time` column in the query; Grafana relies on this column to place points on the time axis.

### 8.4 Result Format

The SQL editor has two primary formats:

- **Time series:** used for time-based charts; results must include a timestamp column.
- **Table:** used for tabular results, summary reports, or lists that do not need a time axis.

With InfluxQL, the query editor supports Time series, Table, or Logs. Check the Format setting if a query succeeds but the panel does not render as expected.

## 9. Save & test and Verifying in Explore

After entering the URL, language, database/bucket, and credentials, click **Save & test**.

The success message depends on the language:

| Language | Common Success Message |
|---|---|
| Flux | `datasource is working. X buckets found` |
| InfluxQL | `datasource is working. X measurements found` |
| SQL | `OK` |

After Save & test succeeds:

1. Open **Explore**.
2. Select the newly created datasource.
3. Choose a short time range, e.g., Last 15 minutes.
4. Run a simple query with a time filter.
5. Verify that the result contains the expected timestamp, field, and tags.
6. Switch Format to Time series and verify the graph.
7. Open Query inspector to view the query after Grafana substitutes macros if the result differs from expectations.

Save & test confirms partial configuration and reachability. It does not prove that every dashboard query matches the schema, has permissions for every table, or performs well over large time ranges.

## 10. Provisioning Datasources with YAML

Provisioning is suitable when Grafana is deployed with Docker, Kubernetes, Helm, or infrastructure as code. YAML files help create the exact same datasource across development, staging, and production.

Grafana recommends specifying the database name in `jsonData.dbName`; the legacy `database` provisioning field is deprecated. Put sensitive credentials in `secureJsonData`; never put tokens in `jsonData`.

### 10.1 InfluxDB 3.x with SQL

SQL datasource example:

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Prod-SQL
    type: influxdb
    access: proxy
    url: https://influxdb.example.internal:8181
    jsonData:
      version: SQL
      dbName: telemetry
      httpMode: POST
      insecureGrpc: false
    secureJsonData:
      token: $INFLUXDB_GRAFANA_READ_TOKEN
```

The `INFLUXDB_GRAFANA_READ_TOKEN` variable must be supplied to the Grafana process via a secret manager or deployment environment. Never write real tokens into committed files. When the server has no TLS, only enable insecure gRPC in accordance with approved network policy and configuration.

### 10.2 InfluxDB 2.x with Flux

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Stage-Flux
    type: influxdb
    access: proxy
    url: https://influxdb-stage.example.internal:8086
    jsonData:
      version: Flux
      organization: operations
      defaultBucket: telemetry
    secureJsonData:
      token: $INFLUXDB_STAGE_READ_TOKEN
```

Flux requires Organization, Default Bucket, and token. The token must have read permission on the corresponding bucket.

### 10.3 InfluxDB 2.x with InfluxQL

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Stage-InfluxQL
    type: influxdb
    access: proxy
    url: https://influxdb-stage.example.internal:8086
    jsonData:
      dbName: telemetry
      httpHeaderName1: Authorization
    secureJsonData:
      httpHeaderValue1: Token $INFLUXDB_STAGE_READ_TOKEN
```

Ensure the DBRP mapping points the corresponding database/retention policy to the bucket to be read. Without a valid DBRP mapping, InfluxQL queries may find no data even though Flux still works.

### 10.4 InfluxDB 1.x with InfluxQL

```yaml
apiVersion: 1

datasources:
  - name: InfluxDB-Legacy
    type: influxdb
    access: proxy
    url: https://influxdb-legacy.example.internal:8086
    user: grafana_reader
    jsonData:
      dbName: telemetry
      httpMode: POST
    secureJsonData:
      password: $INFLUXDB_V1_READER_PASSWORD
```

Use a username/password with read permission on the database. If InfluxDB 1.x has authentication disabled, credentials may not be needed, but you should not expose an unauthenticated datasource on a production network.

## 11. Protecting Data and Datasource Permission Scope

### 11.1 Database Setting Is Not a Security Boundary

The database name in the datasource selects the default database for queries; it does not automatically forbid queries from accessing other databases. Some InfluxQL syntax can specify another database directly within the query. Therefore, you must rely on token/user permissions in InfluxDB to protect data.

### 11.2 Separating Datasources by Permissions

Useful patterns:

- Operational dashboard datasource: read-only token for the telemetry database.
- Application dashboard datasource: read-only token for the application metrics database.
- Admin datasource: granted only to administrators, not used in general dashboards.
- Staging datasource: separate credentials, never reusing production tokens.

Do not use a datasource with write/admin permissions just to render dashboards.

### 11.3 Storing Secrets

- In the UI, enter the token into the Token field or the corresponding Secure JSON field.
- In provisioning, place credentials under `secureJsonData`.
- Use a secret manager or environment variables during deployment.
- Do not put tokens in URLs, queries, dashboard variables, annotations, or logs.
- Rotate tokens and update the datasource according to procedure when credentials are revoked.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Plugin health check failed | Datasource is missing required fields or Grafana cannot reach the server | Check URL, protocol, port, and Grafana logs |
| Failed to connect | DNS, firewall, InfluxDB stopped, or wrong URL | Test connectivity directly from the Grafana server/container |
| URL not configured | URL is empty or was cleared | Enter full URL including http/https and port |
| 401 Unauthorized | Wrong, missing, or expired token/password | Check credentials and rotation; verify the token is the right type for the language |
| 403 Forbidden | Credentials are valid but lack read permission | Grant database/bucket read access; check organization and DBRP if using InfluxQL v2 |
| Unknown influx version | Wrong query language or product selected | Cross-check the product matrix, reselect Flux/InfluxQL/SQL |
| InfluxQL v2 finds no measurements | Missing or incorrect DBRP mapping | Check the mapping of database/retention policy to bucket |
| x509 certificate signed by unknown authority | Grafana does not trust InfluxDB's CA | Install the CA certificate; only use Skip TLS verify for short-term diagnostics |
| context deadline exceeded | Query too heavy, slow network, or overloaded server | Shorten time range, reduce cardinality/result set, increase timeout with control |
| InfluxDB 3 SQL query fails through proxy | Proxy does not forward HTTP/2/gRPC | Configure end-to-end HTTP/2 or use InfluxQL when appropriate |
| SQL test OK but panel is empty | Query missing time range, wrong table/field, or wrong database | Open Explore, check schema and query inspector |
| SQL panel has no time axis | Result is missing the time column or has wrong format | SELECT time and set Format = Time series |
| Dashboard loads too slowly | Raw query returns too many points | Use time filter, aggregation, appropriate group/window, and LIMIT |

### 12.1 Distinguishing 401 and 403

- **401:** the server rejects the credentials or the request lacks credentials. Check token, password, header, and expiration.
- **403:** credentials are recognized but lack permission on the resource. Check database/bucket read permissions and organization.

Do not immediately create a new admin token when seeing a 401. First confirm the URL, language, and credential type; configuration errors are usually not solved by escalating privileges.

### 12.2 TLS Errors

If using a self-signed certificate or internal CA, install the CA certificate in the datasource. If the server requires a client certificate, configure TLS client auth. Skip TLS verify disables server identity verification and is unsuitable for production.

### 12.3 Timeout Errors

Timeouts can result from queries without time filters, querying too many series, or a loaded database. Before increasing the timeout, inspect the query inspector, narrow the time range, select fewer columns, aggregate by interval, and check server load. Alert evaluation also uses the datasource timeout; changing the timeout can affect both dashboards and alert rules.

## 13. Using the Datasource for Dashboards and Alert Rules

Once the datasource is properly configured, the same connection can be used in:

- Dashboard panels.
- Explore.
- Template variables.
- Annotations.
- Grafana-managed alert rules.

Alert queries must return time-series data that Grafana can evaluate. With InfluxQL, use aggregation and `GROUP BY time`; with Flux, use `aggregateWindow()`; with SQL, use `$__timeFilter` and `$__dateBin` to produce evenly spaced time points.

Do not choose a different language solely to build alerts. An alert's query language must be compatible with the datasource and server just like panel queries. Grafana-managed alert rules are evaluated on the backend without dashboard context; therefore, alert queries cannot use template variables such as `$site` or `$region`. If a dashboard query uses variables, create a separate query for the alert with fixed conditions or design the rule across series/tag dimensions.

## 14. Safe Datasource Deployment Workflow

A repeatable deployment workflow:

1. Record the InfluxDB product, edition, and version.
2. Select the query language per the support matrix.
3. Create read-only credentials or credentials with minimal scope.
4. Verify the URL and port from Grafana's network namespace.
5. Install CA/client certificates if required.
6. Configure the datasource in staging first.
7. Click Save & test and record the test output.
8. Run a sample query in Explore with a short time range.
9. Verify SQL has a time column and Time series format; verify InfluxQL/Flux has a time filter.
10. Provision with YAML for stable deployment environments.
11. Verify dashboards, alert rules, and folder/datasource permissions.
12. Monitor 401/403 errors, timeouts, latency, and query volume after release.
13. Document the owner, datasource purpose, allowed readable databases, and token rotation procedure.

If Grafana Cloud needs to reach a private InfluxDB instance, include PDC in the network plan before creating the datasource. Do not expose InfluxDB publicly just for Grafana Cloud access when a private connection can be used.

## 15. Self-Check Exercises

### Exercise A — Choosing a Query Language

You are connecting to InfluxDB OSS 2.x and want to use buckets with Flux. Which language should you select and which fields must be filled in?

**Answer:** Select Flux; fill in URL, Organization, Default Bucket, and an API token with read permission on the bucket.

### Exercise B — InfluxQL with InfluxDB 2.x

An InfluxQL datasource on InfluxDB 2.x returns 0 measurements while a Flux query has data. What should you check?

**Answer:** Check the DBRP mapping, the configured database/retention policy, and the `Authorization` header in `Token <token>` format with a valid token.

### Exercise C — InfluxDB 3 Core

Why might a Grafana SQL query through nginx fail even though Save & test with InfluxQL succeeds?

**Answer:** SQL uses Flight SQL/gRPC and requires HTTP/2; the proxy may only forward HTTP/1.1. InfluxQL uses HTTP/1.1 so it does not encounter the same requirement.

### Exercise D — Authentication

A datasource receives 403 with a valid token. Should you immediately replace it with an admin token?

**Answer:** No. 403 usually indicates missing permissions on the database/bucket or a wrong organization/DBRP. Grant the proper read permissions and check the resource first.

### Exercise E — Flux and InfluxDB 3

Can an old Flux query from InfluxDB 2 be used on InfluxDB 3?

**Answer:** No. InfluxDB 3 does not support Flux. Rewrite the query in SQL or compatible InfluxQL.

### Exercise F — SQL Time Series

An SQL query returns data, but Grafana cannot plot a time axis. What should you check?

**Answer:** The query must SELECT a `time` column and Format must be set to Time series. You can use `$__timeFilter(time)` to bound the time range.

### Exercise G — Credentials in Provisioning

Why are tokens placed in `secureJsonData` instead of `jsonData`?

**Answer:** `secureJsonData` is for sensitive data and is stored by Grafana as a secure field. `jsonData` is for non-secret configuration such as language, database, and organization.

## 16. Grafana Connection Completion Checklist

- [ ] Accurately identified the InfluxDB version, edition, and product.
- [ ] Selected a query language listed in the support matrix.
- [ ] Flux is selected only when the server supports Flux.
- [ ] InfluxQL with InfluxDB 2.x has a valid DBRP mapping.
- [ ] URL includes protocol, hostname, and port reachable by the Grafana server.
- [ ] Product and query language match.
- [ ] Database or bucket is selected correctly.
- [ ] Credentials have read access to the right resource.
- [ ] InfluxDB 1.x uses username/password matching server configuration.
- [ ] InfluxDB 2.x Flux uses organization, bucket, and token.
- [ ] InfluxDB 2.x InfluxQL uses Authorization Token header and DBRP.
- [ ] InfluxDB 3.x SQL uses database and read token; proxy supports HTTP/2.
- [ ] TLS CA/client certificates are configured when needed.
- [ ] Skip TLS verify is not used in production.
- [ ] Token is stored in secureJsonData or a secret manager.
- [ ] Save & test succeeds.
- [ ] Explore runs sample queries cleanly.
- [ ] SQL time-series queries include the `time` column and proper format.
- [ ] Queries have appropriate time filters and aggregations.
- [ ] Dashboards and alert rules use the same compatible language.
- [ ] A plan is in place for token rotation and datasource error monitoring.

## 17. Conclusion

Connecting Grafana to InfluxDB requires getting three elements right simultaneously: a reachable endpoint, a query language supported by the server, and credentials matching the API in use. InfluxDB 1.x mainly uses InfluxQL with username/password; InfluxDB 2.x typically uses Flux with organization, bucket, and token, or InfluxQL via the v1 compatibility API with DBRP mapping; InfluxDB 3.x uses SQL or InfluxQL, never Flux.

With InfluxDB 3 Core, pay attention to the Grafana version, datasource UI feature flag, Product selection in the UI, and Flight SQL's HTTP/2 requirement when passing through a proxy. After Save & test, verify with Explore and a time-bounded query before using the datasource in dashboards or alert rules. Store tokens in secure fields, grant minimal read permissions, verify TLS, and monitor 401/403 errors, timeouts, and latency to keep the datasource running reliably.

### Official Documentation

- [Grafana — InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/).
- [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/).
- [Grafana — InfluxDB query editor](https://grafana.com/docs/grafana/latest/datasources/influxdb/query-editor/).
- [Grafana — Troubleshoot InfluxDB data source issues](https://grafana.com/docs/grafana/latest/datasources/influxdb/troubleshooting/).
- [Grafana — InfluxDB template variables](https://grafana.com/docs/grafana/latest/datasources/influxdb/template-variables/).
- [Grafana — InfluxDB alerting](https://grafana.com/docs/grafana/latest/datasources/influxdb/alerting/).
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [InfluxDB 3 Core — Use Grafana to visualize data](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/).
- [InfluxDB 1.x — Use Grafana](https://docs.influxdata.com/influxdb/v1/tools/grafana/).
- [InfluxDB Cloud TSM — Use Grafana](https://docs.influxdata.com/influxdb/cloud/tools/grafana/).