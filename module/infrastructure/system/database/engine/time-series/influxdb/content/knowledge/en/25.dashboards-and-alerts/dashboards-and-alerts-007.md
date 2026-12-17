# Alerting with Grafana or External Components for InfluxDB 3

> **Chapter:** Dashboards and Alerts  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Building alerts for InfluxDB 3 using Grafana Alerting or external components. This lesson focuses on InfluxDB 3 Core, SQL queries, threshold rules, alert states, notification routing, and the Processing Engine; it does not assume InfluxDB 2.x Tasks/Checks exist verbatim in InfluxDB 3.

## 1. Why Do You Need an External Alerting System?

InfluxDB stores and queries time-series data. An alerting system also needs to handle many other responsibilities:

- Evaluating conditions periodically or when data changes.
- Tracking Normal, Pending, Firing, and Resolved states.
- Distinguishing missing data from a measured value of 0.
- Preventing alert flapping when a single sample briefly crosses a threshold.
- Grouping multiple alerts sharing a common cause.
- Routing alerts to the right on-call operations team.
- Sending notifications via email, Slack, webhook, or incident management systems.
- Tracking delivery history, retries, and maintenance windows.

With InfluxDB 3, Grafana is a popular choice because Grafana's InfluxDB datasource supports SQL/InfluxQL queries and Grafana Alerting provides a rule evaluator, contact points, notification policies, silences, and mute timings.

InfluxDB 3 Core also includes a Processing Engine to run Python plugins on write events, schedules, or HTTP requests. Plugins can check thresholds, write logs, call external services, or generate derived data. This is an in-database automation extension; if full escalation, on-call schedules, recipient groups, and notification history management are needed, let Grafana or an external alerting platform handle them.

A typical flow:

~~~mermaid
flowchart LR
    A["Telegraf / application / sensors"] --> B["InfluxDB 3 Core"]
    B --> C["SQL query"]
    C --> D["Grafana Alerting"]
    D --> E["Alert rules and states"]
    E --> F["Notification policies"]
    F --> G["Email / Slack / Webhook / PagerDuty"]
    B -. "Scheduled plugin or WAL trigger" .-> H["Processing Engine"]
    H --> I["Log / Webhook / alert service"]
~~~

Do not stand up an extra alerting system if dashboards are only for manual observation. Add an alert evaluator when proactive incident detection and notification are needed.

## 2. Distinguishing InfluxDB, Grafana, and Alertmanager

Three components hold distinct responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| InfluxDB 3 Core | Stores and queries time-series data; provides Processing Engine | SQL query on `sensor_readings` table |
| Grafana Alerting | Evaluates queries, maintains alert states, tracks pending duration | Average temperature exceeds 80°C continuously for 5 minutes |
| Alertmanager or notification service | Groups, routes, silences, and delivers notifications | Routes critical alerts to the on-call team |

Grafana has a built-in Alertmanager to manage notification resources. If using an external Alertmanager such as Prometheus Alertmanager, another component must evaluate conditions and push alerts into Alertmanager. Alertmanager mainly handles routing/notifications; it does not query InfluxDB 3 SQL on its own to compute thresholds.

In the Grafana-managed alert model, Grafana queries InfluxDB, evaluates conditions, and forwards alerts to contact points or notification policies. You do not need to deploy Prometheus solely to send emails or webhooks if Grafana already meets your needs.

## 3. Versions and Query Languages to Use

InfluxDB 3 does not support Flux. With InfluxDB 3 Core, choose SQL for new deployments; InfluxQL can still be used in compatibility scenarios.

| Product | Appropriate Query Language | Notes |
| --- | --- | --- |
| InfluxDB 1.x | InfluxQL | Flux is available in some newer 1.x releases |
| InfluxDB 2.x | Flux or InfluxQL | InfluxQL requires DBRP mapping when querying buckets via the compatibility API |
| InfluxDB 3 Core | SQL or InfluxQL | Do not use Flux |
| InfluxDB 3 Enterprise | SQL or InfluxQL | Check features by edition/version |

This lesson uses SQL and InfluxDB 3 Core APIs. Do not copy Flux `from(bucket: ...)` queries from InfluxDB 2.x docs into an InfluxDB 3 SQL datasource.

### 3.1. Grafana Version

Current InfluxDB 3 Core docs specify Grafana 12.2 or later with the `newInfluxDSConfigPageDesign` feature flag to enable the new InfluxDB datasource configuration page. The new standalone InfluxDB datasource requires Grafana 12.3 or later; from Grafana 13.2, the plugin is bundled using the standalone model.

If using the new configuration UI on a Grafana version requiring the feature flag, add to `grafana.ini`:

~~~ini
[feature_toggles]
enable = newInfluxDSConfigPageDesign
~~~

Restart Grafana after the change. Product menu labels in the UI may vary across plugin releases; verify against docs for your exact version and confirm with **Save & test** before creating alert rules.

## 4. Connecting Grafana to InfluxDB 3 Core

### 4.1. Preparing Endpoint and Token

InfluxDB 3 Core typically listens for HTTP API traffic on port 8181. Internal endpoint example:

~~~text
https://influxdb.example.internal:8181
~~~

Use a token with read permission on the databases Grafana needs to query. Do not use a write token or broader admin token just to draw charts. If your environment only provides an admin token, restrict access to that secret to the Grafana server and never share it with dashboard viewers.

The Grafana server connects to InfluxDB using server-side datasource access. Dashboard users do not need to know the token or send tokens directly from their browsers.

### 4.2. Adding the InfluxDB Datasource

In Grafana:

1. Open **Connections → Data sources**.
2. Click **Add data source** and search for **InfluxDB**.
3. Give the datasource an identifiable name, e.g., `InfluxDB3-Core`.
4. Enter the InfluxDB 3 Core URL.
5. Select query language **SQL**.
6. Enter the database name, e.g., `telemetry`.
7. Configure the database read token in the authentication section.
8. Save with **Save & test**.

Key fields:

| Field | Example Value | Meaning |
| --- | --- | --- |
| URL | `https://influxdb.example.internal:8181` | InfluxDB 3 Core endpoint |
| Query language | SQL | Query language |
| Database | `telemetry` | Database containing data |
| Token | Token with Read permission | Datasource authentication |
| Output format | Time series | Used for graphs and alert queries |

In InfluxDB 3 Core configuration docs, the new UI may not display a Product option named Core yet; current guidance specifies selecting Enterprise 3.x in some versions of that UI. This is a datasource menu difference, not a prompt to change the server edition. Confirm the endpoint and permissions with Save & test, then run a small SQL query in Explore.

### 4.3. SQL Uses Flight SQL and Requires HTTP/2

For SQL queries, Grafana uses Flight SQL over gRPC. Therefore:

- Direct connections to InfluxDB must support HTTP/2.
- If passing through HAProxy, nginx, ingress, or a load balancer, the proxy must forward HTTP/2/gRPC properly.
- If TLS is not yet configured, the datasource offers an Insecure Connection option for test environments; production should use valid TLS.
- InfluxQL uses HTTP/1.1, so it is not subject to Flight SQL's HTTP/2 requirement.

A proxy that only forwards HTTP/1.1 can cause SQL queries to fail even when the InfluxDB HTTP endpoint is reachable via curl.

## 5. Verifying Data Before Creating Alerts

Suppose the `telemetry` database has a `sensor_readings` table with columns:

| Column | Meaning | Example |
| --- | --- | --- |
| `time` | Measurement timestamp | `2026-12-07T08:15:00Z` |
| `site` | Location tag | `plant-a` |
| `sensor_id` | Device tag | `sensor-17` |
| `temperature_c` | Temperature field | `28.4` |
| `humidity_pct` | Humidity field | `61.2` |

In Grafana Explore, select datasource `InfluxDB3-Core` and run a check query:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 100
~~~

Verify:
- The query returns data in the expected time range.
- `time` is a timestamp column and is returned in the result.
- Table/column names match the actual schema.
- Field values are numeric, not strings.
- Timestamps record event time, not when the dashboard received data.
- The token has read access to the right database.

Grafana needs a time column to build a time series. When a query only returns a summary table without a timestamp column, choose Table output if appropriate; time-series alerts usually need a timestamp and one or more numeric columns.

## 6. Writing Suitable SQL Queries for Alerts

Alert queries should be lightweight, time-bounded, and return data Grafana can evaluate. With the InfluxDB 3 SQL datasource, Grafana supports `$__timeFilter(time)` and `$__dateBin(time)`.

Example calculating per-minute average temperature for each sensor:

~~~sql
SELECT
    $__dateBin(time) AS time,
    sensor_id,
    AVG(temperature_c) AS avg_temp_c
FROM sensor_readings
WHERE $__timeFilter(time)
  AND site = 'plant-a'
GROUP BY $__dateBin(time), sensor_id
ORDER BY time
~~~

Explanation:

- `$__timeFilter(time)` bounds the query to the alert rule's evaluation time range.
- `$__dateBin(time)` bins timestamps into uniform intervals based on query interval settings.
- `AVG(temperature_c)` smooths brief fluctuations.
- `sensor_id` provides a dimension so Grafana can create an alert instance per sensor.
- `time` must appear in the result for Grafana to interpret data as time series.

If you only need to check maximum temperature, use `MAX(temperature_c)`. If detecting a sustained condition, choose an appropriate aggregation and pending period instead of testing an arbitrary single point.

### 6.1. High CPU Alert Example

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    AVG(usage_system) AS avg_cpu
FROM system_cpu
WHERE $__timeFilter(time)
GROUP BY $__dateBin(time), host
ORDER BY time
~~~

Condition example: host average CPU exceeds 90% over a 5-minute pending period. Exact table and field names depend on your Telegraf or ingestion pipeline configuration.

### 6.2. Do Not Use Dashboard Template Variables in Alert Queries

Grafana evaluates alert rules on the backend without a viewer's dashboard context. Template variables such as sensor, site, or region are not resolved inside alert queries.

If a dashboard uses variables to pick devices, build a dedicated alert query with fixed filters or return multiple series and use tags/columns as dimensions for individual alert instances.

## 7. Creating a Grafana-Managed Alert Rule

In Grafana:

1. Open **Alerting → Alert rules**.
2. Click **New alert rule**.
3. Give it a name clearly describing the subject and condition, e.g., `PlantA_SensorTemperature_High`.
4. Select the InfluxDB datasource.
5. Enter the SQL query verified in Explore.
6. Set output format to Time series.
7. Add a Reduce expression to convert each series into a single scalar value for evaluation.
8. Add a Threshold condition, e.g., `avg_temp_c IS ABOVE 80`.
9. Set evaluation interval, e.g., 1 minute.
10. Set pending period, e.g., 5 minutes.
11. Add labels and annotations.
12. Select a direct contact point or notification policy.
13. Save the rule and verify its evaluation state.

Logic configuration example:

| Component | Example Value |
| --- | --- |
| Query A | SQL per-minute average temperature |
| Reduce | Last to grab the latest bucket |
| Condition | `A IS ABOVE 80` |
| Evaluation interval | `1m` |
| Pending period | `5m` |
| Severity label | `warning` |
| Service label | `sensor-platform` |
| Site label | `plant-a` |

If needing immediate alerts when any single sample crosses a limit, use `Max` aggregation or a corresponding query. If detecting sustained high heat, use a windowed average and pending period. Choose semantics fitting the cost of late detection versus over-sensitivity.

## 8. Understanding Alert States and Pending Conditions

An alert can transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Pending: Condition exceeds threshold
    Pending --> Normal: Condition clears before pending period
    Pending --> Firing: Condition holds long enough
    Firing --> Normal: Value recovers
    Normal --> NoData: No data samples
    Firing --> NoData: Data lost while alerting
    NoData --> Normal: Data returns
~~~

Pending period prevents sending alerts for brief spikes. For example, a sensor hits 82°C for 10 seconds before returning to normal; a 5-minute pending period prevents an unnecessary alert.

Do not set a pending period longer than the operations team can tolerate for detecting incidents. For critical safety conditions, a separate instant rule may be needed alongside trend rules.

## 9. Distinguishing No Data, Error, and Zero

These three cases carry different meanings:

| State | Meaning | Example |
| --- | --- | --- |
| Value 0 | Data sample exists and measurement is 0 | Equipment power equals 0 |
| No Data | Query returns zero rows in the evaluation range | Sensor stopped sending |
| Error | Query fails to run or datasource errors | Timeout, HTTP 401, proxy lacks HTTP/2 support |

Do not convert No Data into 0 by default. If a sensor disconnects, displaying 0°C can mask the failure.

Maintain two independent rule groups:

- **Threshold alert:** checks measured values crossing thresholds.
- **Deadman/no-data alert:** checks whether a sensor or host stops sending data within an expected timeframe.

In Grafana, configure No data and error handling explicitly. For transient query errors, selecting Keep Last State prevents a single timeout from flipping many alerts falsely. However, monitor datasource/query errors separately; Keep Last State does not mean errors can be ignored.

### 9.1. Deadman Query

You can check the last time each sensor sent data:

~~~sql
SELECT
    sensor_id,
    MAX(time) AS last_seen
FROM sensor_readings
GROUP BY sensor_id
~~~

An external evaluator can compare `last_seen` against the current time and a data-age threshold. In Grafana, configure a No Data rule with an appropriate time range or write a query returning a numeric series representing lag since the last sample. Never use a dashboard variable to select a sensor inside an alert rule.

## 10. Choosing Thresholds, Windows, and Alert Latency

Alert thresholds should reflect system behavior and operational impact rather than arbitrary numbers.

| Evaluation Approach | When Appropriate | Risk |
| --- | --- | --- |
| Current value | Immediate detection, e.g., dangerous pressure | Sensitive to spikes |
| Max in window | Must not miss any threshold breach | A single outlier can trigger |
| Average in window | Tracking sustained conditions | Can delay alert detection |
| Percentile | Tracking latency/tail behavior | Needs sufficient samples and suitable query |
| Rate of change | Detecting sudden jumps/drops | Sensitive to irregular timestamps |
| No data | Detecting silent sources | Requires knowing expected send cadence |

Example for a sensor sending every 10 seconds:
- Evaluation interval: 1 minute.
- Query window: 5 minutes.
- Pending period: 2 minutes.
- No-data threshold: 3 minutes since last sample.

These values are illustrative only. Tune them based on write frequency, fault tolerance, and detection SLA. If a device only sends every 15 minutes, a 3-minute no-data threshold will produce false alerts.

## 11. Contact Points and Notification Policies

Alert rules define conditions. Contact points define notification destinations. Notification policies decide how alerts are routed.

### 11.1. Contact Points

Grafana supports notification targets such as email, Slack, webhook, PagerDuty, or built-in integrations depending on Grafana version and edition.

Create contact points under **Alerting → Notification configuration → Contact points**. Configure credentials and target URLs in secure fields; never place API keys inside labels or annotations.

After creating a contact point, use Test to confirm delivery before attaching it to alert rules.

### 11.2. Notification Policies

Use labels for routing:

| Label | Example | Purpose |
| --- | --- | --- |
| `severity` | `critical`, `warning`, `info` | Priority level |
| `service` | `sensor-platform` | Owning team |
| `site` | `plant-a` | Operational zone |
| `team` | `industrial-ops` | Notification recipient group |

Example:
- `severity=critical` routes to PagerDuty/on-call.
- `severity=warning` routes to the operations Slack channel.
- `site=plant-a` routes to the plant A team.
- Alerts sharing `service` and `site` can be grouped into one notification.

Notification policies form a tree and use label matchers for routing. Design stable labels; do not put per-sample timestamps or event IDs into labels, as that defeats grouping.

## 12. Reducing Alert Noise with Grouping, Silences, and Mute Timings

A good alerting system not only catches incidents but also avoids overwhelming responders.

- **Grouping:** merges multiple alerts sharing `service`/`site`/`severity` into a single notification.
- **Group wait:** waits briefly to collect related alerts before dispatching the first notification.
- **Repeat interval:** caps resend frequency while an alert remains firing.
- **Silence:** temporarily suppresses notifications for a set of alerts over a specific timeframe.
- **Mute timing:** defines recurring quiet hours when notifications are suppressed, e.g., outside business hours for non-urgent alerts.
- **Inhibition:** suppresses secondary alerts when a root-cause alert is firing, e.g., avoiding dozens of child device alerts when an entire site loses network connectivity.

Silences and mute timings only affect notification delivery; they do not pause queries or erase alert rule evaluation state.

Do not mute critical safety alerts merely because a dashboard is under maintenance. Create silences with narrow matchers, explicit expiration times, assigned owners, and automated expiry verification.

## 13. Handling Query Errors and Timeouts

Grafana evaluates alerts periodically. If a query fails due to slow InfluxDB, network issues, or proxy misconfiguration, the alert rule can transition to Error. Distinguish datasource errors from genuine threshold violations.

Check in order:

1. Does Datasource Save & test still pass?
2. Does the SQL query run in Explore?
3. Does the query include a time filter bounding data?
4. Do results return both a timestamp column and numeric columns?
5. Does the proxy support HTTP/2/gRPC if using Flight SQL?
6. Does the token still have Read database permission?
7. Is the datasource timeout sufficient for the query?
8. Is the query scanning too many tables or too wide a time range?

Common effective fixes:
- Narrow the time range.
- Filter by the required `site`, `host`, or `sensor`.
- Enlarge time bucket size modestly.
- Return fewer columns and fewer series.
- Use aggregated queries instead of returning millions of raw samples.
- Separate complex dashboard queries from lean alert queries.

Do not increase timeouts indefinitely to mask inefficient queries. Alert queries should reliably complete well before the next evaluation cycle.

## 14. Using the Processing Engine in InfluxDB 3 Core

InfluxDB 3 Core has an embedded Python Processing Engine. Triggers can execute on data writes, on schedules, or on HTTP requests.

| Trigger | When Executed | Alerting Usage |
| --- | --- | --- |
| `table:TABLE_NAME` | When data is written to a specific table and processed via WAL trigger | Immediate check of arriving values |
| `all_tables` | When data is written to any table | General integration; filter table early |
| `every:DURATION` | Periodically | 5-minute window checks, deadman, or aggregations |
| `cron:EXPRESSION` | On a 6-field cron schedule | Hourly reports or checks |
| `request:PATH` | On an HTTP request | On-demand check or action endpoint |

The Processing Engine must be enabled with a configured plugin directory according to your InfluxDB 3 Core installation method. Docker and DEB/RPM typically enable it with a default plugin directory; binary/source builds require `--plugin-dir` or `INFLUXDB3_PLUGIN_DIR`.

Plugins can:
- Query SQL via `influxdb3_local.query()`.
- Write logs via `info()`, `warn()`, or `error()`.
- Write derived data using `LineBuilder`.
- Use in-memory cache across invocations.
- Call external systems or APIs if environment and plugin dependencies permit.

The Processing Engine executes code inside the InfluxDB process. Never perform slow HTTP calls or infinite loops inside plugins; do not let alerting logic block data ingestion. If complex network retries, escalations, and on-call management are needed, offload delivery to a dedicated service.

## 15. Processing Engine Example: Scheduled Threshold Check

The plugin below checks the maximum temperature per sensor over the last 5 minutes. It logs only when state transitions from normal to breached or vice versa.

File `temperature_alert.py`:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "80"))

    rows = influxdb3_local.query("""
        SELECT
            sensor_id,
            MAX(temperature_c) AS max_temp_c
        FROM sensor_readings
        WHERE time >= now() - INTERVAL '5 minutes'
        GROUP BY sensor_id
    """)

    for row in rows:
        sensor_id = str(row.get("sensor_id", "unknown"))
        value = row.get("max_temp_c")

        if value is None:
            continue

        cache_key = f"temperature-alert:{sensor_id}"
        was_firing = bool(
            influxdb3_local.cache.get(cache_key, False)
        )
        is_firing = float(value) > threshold

        if is_firing and not was_firing:
            influxdb3_local.warn(
                "TEMP_HIGH",
                sensor_id,
                "max_temp_c=",
                value,
                "threshold_c=",
                threshold
            )
        elif was_firing and not is_firing:
            influxdb3_local.info(
                "TEMP_RECOVERED",
                sensor_id,
                "max_temp_c=",
                value
            )

        influxdb3_local.cache.put(
            cache_key,
            is_firing,
            ttl=86400
        )
~~~

Create a trigger running every minute:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:1m" \
  --path "temperature_alert.py" \
  --trigger-arguments threshold_c=80 \
  --database telemetry \
  temperature_alert
~~~

Understand the limitations of this example:

- `influxdb3_local.query()` returns a list of dictionaries; SQL `NULL` columns are represented as `None`.
- `schedule_time` is passed to the plugin as a naive datetime in the server's local timezone truncated to seconds. This example does not use it for timestamp comparisons.
- The Processing Engine cache is an in-memory cache cleared on server restart. It reduces duplicate logs in this example but is not durable incident state storage.
- When cache TTL expires or the server restarts, an active alert may be logged again.
- `warn()` writes to `system.processing_engine_logs`; a log collector or log monitoring system can watch for `TEMP_HIGH` and `TEMP_RECOVERED` events.
- If webhooks must be sent, forward events to an authenticated relay with retries; never embed production tokens in source code or trigger arguments.

For immediate per-write alerts, use `table:sensor_readings` and `process_writes()`. For multi-minute window conditions or missing-data detection, scheduled triggers are generally easier to reason about.

## 16. Using the HTTP SQL API with an External Alert Evaluator

An external service can run on a schedule, call InfluxDB 3 Core's SQL HTTP API, inspect results, and send alerts to webhooks, Alertmanager, or incident platforms.

SQL endpoint:

~~~text
POST http://localhost:8181/api/v3/query_sql
~~~

Example curl call:

~~~bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "q": "SELECT sensor_id, MAX(temperature_c) AS max_temp_c FROM sensor_readings WHERE time >= now() - INTERVAL '\''5 minutes'\'' GROUP BY sensor_id",
    "format": "jsonl"
  }'
~~~

In production shell scripts, watch shell quoting when constructing JSON; use a JSON encoder or payload file for complex SQL statements. `jsonl` fits streaming results; `json` can be more convenient for small result sets.

An external evaluator service should perform these steps:

1. Run the query on a defined cadence.
2. Parse results per `sensor_id`.
3. Compare `max_temp_c` against the threshold.
4. Persist firing/resolved state in durable storage or inside an alert engine.
5. Construct alerts with a stable fingerprint based on rule and sensor.
6. Dispatch firing or resolved states to a webhook/Alertmanager.
7. Retry network errors with backoff and prevent duplicate sends.
8. Log query latency, series count, alert count, and delivery failures.

If using Prometheus Alertmanager, the evaluator still computes conditions and pushes alerts via the Alertmanager API. Alertmanager handles routing/grouping/silencing; it does not replace the SQL evaluator.

### 16.1. When to Choose an HTTP Poller?

Suitable when:
- You already have a service scheduler or workflow engine.
- You want to isolate query load from the InfluxDB process.
- You need integration with internal alerting platforms.
- You want control over retries, deduplication, and incident state in a dedicated database.
- You need one alert engine across multiple data sources.

Do not poll much more frequently than data resolution. For example, if sensors write every 10 seconds, polling every second adds little detection value while generating redundant query load and alert evaluations.

## 17. Comparing the Three Options

| Criterion | Grafana Alerting | Processing Engine | HTTP Poller / External Evaluator |
| --- | --- | --- | --- |
| Data querying | SQL/InfluxQL datasource | SQL via plugin API | SQL HTTP API or client |
| Rule lifecycle | Built-in alert, pending, resolved states | Managed by plugin | Managed by evaluator or external alert engine |
| Notification routing | Contact points and notification policies | Plugin calls relay or writes logs | Per integrated platform |
| Deduplication | Built-in alert instance/fingerprint and grouping | Must be designed manually | Must be designed manually or delegated to Alertmanager |
| Operations | Grafana server/Cloud | Runs inside InfluxDB process | Additional service/scheduler |
| Best suited for | Centralized dashboards and alerting | Write/schedule checks close to the database | Shared alerting platforms or custom workflows |

Practical recommendations:

- Choose Grafana when you need visual rule creation, contact points, grouping, and silences.
- Choose Processing Engine when conditions tie tightly to incoming writes or require simple scheduled checks directly inside InfluxDB 3 Core.
- Choose an external evaluator when the organization already has an alert platform or needs custom retry/escalation/durable state logic.

Do not deploy all three simultaneously for the exact same condition without an explicit reason; multiple independent evaluators easily generate duplicate alerts.

## 18. Designing Noise-Free Alerts

### 18.1. An Alert Must Answer Operational Questions

A good alert tells recipients:
- What is failing?
- Which resource is affected?
- What are the current value and threshold?
- When did it start?
- What is the severity?
- Which dashboard or runbook should be checked?

Example annotation:

~~~text
Summary:
Temperature threshold exceeded at sensor-17

Description:
Current average temperature is 82 °C.
Alert threshold: 80 °C.
Site: plant-a.
Inspect cooling supply and sensor status.

Runbook:
https://runbooks.example.internal/sensors/high-temperature
~~~

Template variable names in notifications depend on the alert rule's query and expression structure; test preview before enabling in production. Never put API tokens or credentials into annotations.

### 18.2. Choosing Severity Levels

| Level | Meaning | Example |
| --- | --- | --- |
| `info` | Informational, no urgent action needed | Device just reconnected |
| `warning` | Degrading trend, needs investigation | Average CPU exceeds 80% for 5 minutes |
| `critical` | Risk of service or safety impact | Temperature persistently exceeds safety threshold |
| `resolved` | Condition has recovered | Temperature drops below threshold |

Severity should reflect impact and required response time, not just raw numeric magnitude.

### 18.3. Hysteresis and Recovery Thresholds

If an alert fires above 80°C and resolves immediately below 80°C, values hovering around 80°C can toggle states repeatedly.

You can use two thresholds:
- Firing when `temperature > 80`.
- Resolved when `temperature < 77`.

Grafana rules or external evaluators must express suitable recovery/hysteresis logic. For rules supporting only a single threshold, use pending period, evaluation interval, and keep-firing behavior to reduce flapping; do not assume every version supports identical options.

## 19. Security and Access Control

- Create Read-only database tokens for Grafana datasources.
- Use separate tokens per environment and datasource.
- Enable TLS between Grafana and InfluxDB across untrusted networks.
- Restrict who can edit alert rules and contact points.
- Store webhook URLs, API keys, and passwords in a secret store.
- Never place tokens in SQL queries, labels, annotations, or dashboard variables.
- Never allow dashboard viewers to edit datasource credentials.
- If using the Processing Engine, control who can upload plugins and create triggers because plugins execute Python inside the InfluxDB process.
- Restrict outbound network access of plugins and external evaluators per organizational policy.

Grafana datasource server-side access keeps credentials on the server. Protected fields on contact points must also be restricted to authorized roles to prevent redirecting notifications to untrusted endpoints.

## 20. Testing and Alert Drills

Do not verify only that queries return data. Verify the entire path from condition to recipient.

Testing checklist:

1. Run the query in Explore across a normal data window.
2. Verify results when samples exceed the threshold.
3. Verify behavior when no data samples exist.
4. Test query timeouts and datasource unavailability.
5. Confirm Reduce expressions return a single scalar per series.
6. Verify the pending period suppresses premature alerts.
7. Test contact points.
8. Verify notification policies select the intended contact points.
9. Verify grouping does not merge two distinct sites unintentionally.
10. Create a timed silence and confirm it expires properly.
11. Verify resolved notifications when data recovers.
12. Drill expired tokens or revoked Read permissions in staging.

Use test databases and test contact points. Do not intentionally trigger critical production alerts to test email delivery without an approved drill window.

## 21. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Save & test fails | Wrong URL/port, token lacks permission, TLS error | Verify endpoint, Read permissions, and certificates |
| SQL query fails through proxy | Proxy does not forward HTTP/2/gRPC | Configure HTTP/2 for Flight SQL or use InfluxQL over HTTP/1.1 when suitable |
| Query returns data but panel fails to plot | Missing `time` column or wrong output format | Return timestamp and select Time series |
| Alert rule ignores template variable | Alert evaluator lacks dashboard context | Build a dedicated alert query with fixed filters |
| Rule reports No Data | No samples in time range or wrong time filter | Check ingest, timestamps, and query window |
| Rule reports Error | Query timeout, permissions, or datasource error | Rerun query in Explore and check datasource health |
| Alert fires continuously | Threshold too sensitive, pending too short, wrong grouping | Inspect data history and tune window/threshold |
| Alert sends no notification | Contact point/policy mismatch or integration error | Check notification preview and delivery history |
| Duplicate alerts | Grafana, Processing Engine, and poller all evaluate the same condition | Designate one primary evaluator or share a fingerprint |
| Plugin re-alerts after restart | Processing Engine cache cleared on server restart | Persist incident state durably or accept controlled re-notifications |
| Alert misses silent sensors | Only threshold rules exist; no no-data/deadman rule | Add a rule tracking `last_seen` or No Data |

## 22. Practice Exercises with Answers

**Exercise 1 — Choosing a Query Language.** A system runs InfluxDB 3 Core. Should you use Flux or SQL in Grafana?

**Answer:** Use SQL or InfluxQL; InfluxDB 3 does not support Flux. For new deployments, SQL is the recommended choice.

**Exercise 2 — Connecting Grafana.** An SQL datasource connects to InfluxDB 3 through a proxy, but queries fail with gRPC errors. What do you check first?

**Answer:** Check whether the proxy/load balancer supports HTTP/2 for Flight SQL.

**Exercise 3 — Time Column.** Why must an SQL query for a time-series panel return a `time` column?

**Answer:** Grafana needs timestamps to bind numeric values onto a time axis and construct time-series frames.

**Exercise 4 — Pending Period.** A sensor spikes above threshold for 2 seconds. What does a 5-minute pending period do?

**Answer:** The condition must hold for a full 5 minutes before firing; brief spikes return to Normal before triggering notifications.

**Exercise 5 — No Data.** A sensor stops sending and the query returns zero rows. Should the value be treated as 0°C?

**Answer:** No. That is No Data; a separate deadman rule is needed to detect telemetry loss.

**Exercise 6 — Template Variables.** An alert rule reuses a `sensor` variable copied from a dashboard. Why does it fail?

**Answer:** The alert evaluator runs on the backend without dashboard context. Create a dedicated alert query with fixed filters or return multiple series per sensor.

**Exercise 7 — Processing Engine.** To check maximum temperature every 5 minutes using a plugin, which trigger should be used?

**Answer:** A scheduled trigger, e.g., `every:1m` querying a 5-minute data window; actual frequency should fit your SLA.

**Exercise 8 — Contact Points.** How does a contact point differ from a notification policy?

**Answer:** A contact point defines the delivery destination; a notification policy routes alerts to contact points based on labels, grouping, and timing.

**Exercise 9 — Duplicate Notifications.** Grafana and an external poller both evaluate the same threshold. What can happen?

**Answer:** The same incident can trigger two notifications. Pick one primary evaluator or share a fingerprint/deduplication strategy.

**Exercise 10 — SQL API.** An external poller needs to query InfluxDB 3 Core. Which SQL endpoint is used?

**Answer:** `POST /api/v3/query_sql` or `GET`; supply the database, SQL statement, and token in the `Authorization` header.

## 23. Production Deployment Checklist

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Version | Is the server InfluxDB 3 Core or another edition? | Selected SQL/InfluxQL matching version |
| Grafana | Does the version/plugin support the SQL datasource? | UI and feature flags configured |
| Network | Does the proxy support HTTP/2 for Flight SQL? | Save & test and queries succeed |
| Authentication | Does the token have Read database permission? | No broader permissions than required |
| Query | Does it include time and dimension filters? | Query is fast with bounded results |
| Time column | Does the query return a timestamp? | Valid time-series frame |
| Reduce | Is there a single numeric scalar per alert instance? | Reduce/threshold operates cleanly |
| Evaluation | Are evaluation interval and pending period appropriate? | Meets detection SLA |
| No Data | Is No Data distinguished from 0? | Deadman alert is designed |
| Error | Are query timeouts/datasource errors handled? | No mass false alerts |
| Labels | Do labels use stable dimensions? | Accurate routing/grouping |
| Contact point | Have email/webhook/Slack been tested? | Verified delivery success |
| Notification policy | Routed by severity/service/site? | Reaches the right on-call team |
| Noise | Configured grouping, repeat interval, silences? | Duplicate notifications minimized |
| Processing Engine | Plugin engine enabled and plugins governed? | Triggers run cleanly without blocking ingest |
| External poller | Has retries, dedup, and durable state? | No uncontrolled repeat sends |
| Security | Tokens and webhook secrets protected? | No leaked credentials |
| Recovery | Resolved notifications and runbooks ready? | Responders know remediation steps |
| Testing | Drilled firing, no-data, error, and recovery? | Full path verified |

## 24. Official Reference Documentation

1. [InfluxDB 3 Core — Use Grafana to visualize data](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/) — datasource setup, SQL/InfluxQL, Grafana versions, and HTTP/2 requirements.
2. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — InfluxDB versions, query languages, database, and token.
3. [Grafana — InfluxDB alerting](https://grafana.com/docs/grafana/latest/datasources/influxdb/alerting/) — SQL macros, query examples, alert rules, pending periods, and error handling.
4. [Grafana — Introduction to Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/fundamentals/) — alert rules, contact points, notification policies, grouping, silences, and mute timings.
5. [Grafana — Configure alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/) — Grafana-managed alert rules and rule configuration.
6. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `date_bin`, `date_trunc`, and time-window aggregation.
7. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — `/api/v3/query_sql`, GET/POST, database, token, and response formats.
8. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — write/scheduled/HTTP triggers and alerting examples.
9. [InfluxDB 3 Core — Processing Engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — `influxdb3_local.query()`, logs, cache, and trigger signatures.
10. [Grafana — Configure contact points](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/) — email, Slack, webhook, protected fields, and test notifications.

> **Operational Principle:** InfluxDB 3 Core provides data storage and automation capabilities; Grafana or an external alert evaluator is responsible for evaluating rules and dispatching notifications. Design queries with time filters, distinguish No Data from 0, set sensible pending periods, protect tokens, and test both firing and recovery before putting alerts into on-call production.