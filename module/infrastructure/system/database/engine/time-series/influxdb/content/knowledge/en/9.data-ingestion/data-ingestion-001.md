# Choosing HTTP API, CLI, SDK, or Telegraf for the Write Path

> **Chapter:** Data Ingestion. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson helps you choose the right tool to ingest metrics, sensors, and events into InfluxDB: **HTTP API** when you need control over the protocol and responses; **CLI** for manual operations, imports, and backfills; **SDK** when the application generates data itself; and **Telegraf** when you need a continuous collection and forwarding agent. Each option is compared across InfluxDB 1.x, OSS 2.x, and 3 Core, along with requirements for batching, timestamps, retries, authentication, and post-write verification.

## 1. Objective: choosing a tool based on where data originates

A time-series system typically has multiple sources: sensors sending data over MQTT, backend applications emitting events, servers producing CPU/RAM metrics, a job migrating historical CSV data, and a service that needs to write directly within the request-handling path. You should not use a single write method for every source just because it worked the first time.

After this lesson, learners should be able to:

1. Describe the flow from producer to InfluxDB and identify which component is responsible for formatting, buffering, retrying, authentication, and monitoring.
2. Choose HTTP API, CLI, SDK, or Telegraf based on producer type, frequency, volume, latency, deployment model, and operational capability.
3. Call the right endpoint and authenticate properly for each product: InfluxDB 1.x, OSS 2.x, or 3 Core.
4. Use line protocol or client `Point` objects, batch multiple points, choose the appropriate precision, and avoid confusing a request acknowledgment with proof that the data is queryable and accurate.
5. Handle write errors, partial writes, retries, queueing/backpressure, token security, and readback verification.

**Scope:** This lesson focuses on **selecting and operating the write path**. In-depth tag/field design, missing/null analysis, downsampling, long-term retention, and alerting are covered in separate topics; here we only mention aspects that directly affect writing data correctly.

## 2. Data ingestion flow map

~~~mermaid
flowchart LR
  A["Sources: sensor, app, OS, file, event"] --> B{"Integration method"}
  B --> C["HTTP API"]
  B --> D["CLI / import"]
  B --> E["In-app SDK"]
  B --> F["Telegraf agent"]
  C --> G["Line protocol + auth + precision"]
  D --> G
  E --> H["Point / serializer + client buffer"]
  F --> I["Input / processor / aggregator / output"]
  G --> J["InfluxDB write endpoint"]
  H --> J
  I --> J
  J --> K["Validate / ingest / acknowledge"]
  K --> L["Readback + metrics + log + alert"]
  L -. "controlled retry or error handling" .-> B
~~~

**The write path is not just a POST command.** It includes:

- **Producer:** generates measurements/events and timestamps.
- **Adapter:** converts source data into line protocol or `Point` objects.
- **Transport:** HTTP, client library, or agent.
- **Buffer/batch:** groups data to reduce request count.
- **Retry and queue:** protects data during transient network or server failures.
- **Server:** validates permissions, syntax, types, and limits.
- **Readback/observability:** confirms data landed in the right place at the right time and tracks errors.

If a layer lacks a clear owner, data can be lost while the application believes the write succeeded.

## 3. Quick selection matrix

| Criterion | HTTP API | CLI | SDK | Telegraf |
| --- | --- | --- | --- | --- |
| Typical producer | Any service capable of making HTTP calls | Operators, import scripts, migrations | Go/Python/Java/Node/C# applications | Hosts, VMs, containers, agents, plugin-supported sources |
| Frequency | Low to high if batched well | Low/medium, large batch imports | Medium/high, with client buffer | Continuous periodic collection |
| Request/response control | Highest | Medium, via CLI | Via client API and callbacks | Via plugin configuration/logs |
| Business code integration | Custom HTTP implementation | Not suitable in the request path | Natural, `Point` objects and more type-safe | Minimal application code needed |
| Buffer/retry | Built by the application | Depends on command and script | Client provides mechanisms depending on version | Agent manages batching, buffering, and retries per plugin |
| Backfill/file ingestion | Possible, but must read and split batches manually | Very suitable | Suitable when transformation logic is needed | Suitable for sources with file/input plugins |
| Requires continuous service | Not mandatory | No | Can run inside the application service | Yes, runs as an agent |
| Main drawbacks | Easy to misimplement retry, batching, timeouts | Hard to embed in app logic and handle immediate events | Dependent on SDK version, buffer/close configuration | Dependent on plugins, config, and agent lifecycle |

**Selection rules:**

- Choose **Telegraf** if data comes from multiple systems with built-in input plugins, requires periodic collection, and agent management via configuration is preferred.
- Choose **SDK** if the application itself knows an event just occurred and needs to write it immediately while managing data types and buffering in code.
- Choose **HTTP API** if you need language-agnostic integration, are sending from a service/serverless function, or want explicit control over status codes, batches, and headers.
- Choose **CLI** for testing, imports, migrations, validating a batch, or supervised operations; do not use it as the write path for individual application requests.

You can combine multiple methods: Telegraf for CPU/RAM, SDK for application events, and CLI for backfills. What must remain consistent are the **target database/bucket, schema, timestamps, permissions, and verification method**.

## 4. Common contract of a write request

Regardless of the tool, InfluxDB needs to receive a properly structured point. Line protocol example:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200
~~~

In this example:

- The measurement/table is **weather**.
- The tags are **site=hn-01**, **sensor=th-07**.
- The fields are two numeric values **temperature_c**, **humidity_pct**.
- The timestamp is Unix **seconds**; the example value corresponds to 2024-01-01T00:00:00Z.

This old timestamp only illustrates the format. When practicing with short retention periods, use a time close to the present. The API/CLI must be configured with **precision=s** for this example; if the server interprets the timestamp as `ns`, the point will land at the wrong time.

Before choosing a transport, lock down four pieces of information:

| Information | What you need to know | Example |
| --- | --- | --- |
| Write target | 1.x database/RP; 2.x org/bucket; 3 Core database | factory/raw_7d; training/iot_raw; iot_raw |
| Endpoint | URL and write path for the specific product | /write; /api/v2/write; /api/v3/write_lp |
| Credentials | User/password or token with write permission to the target | write-only token for iot_raw |
| Timestamp precision | Timestamp unit in the payload | s, ms, us, or ns |

Line protocol is the common format of the HTTP write APIs and many CLIs/SDKs. When using an SDK, the library usually generates line protocol from `Point` objects; when using Telegraf, the output plugin sends the metric after inputs/processors produce it.

## 5. HTTP API: when you need request and response control

The HTTP API fits backends, services, functions, scripts, or integration systems that can issue HTTP requests. The application controls the URL, headers, payload, compression, timeouts, and status code handling. In return, the application is responsible for batching, retries, buffering, and logging.

### 5.1. InfluxDB 1.x — POST /write

Assume the **factory** database already exists, the 1.x server is at `http://localhost:8086`, and the user has write permissions. Using Bash/cURL:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=factory&precision=s" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

The v1 API uses **database** and can specify **rp** if you want to write to a retention policy other than the default. Timestamps default to **nanoseconds** if precision is not passed; for this example, `precision=s` is required. Authentication can use Basic Auth or user/password depending on server configuration; do not put real passwords in shared scripts.

A **204 No Content** response means the write succeeded according to the API. Common errors: 400 for line protocol/type errors, 401 for auth errors, 404 when the database does not exist, 413 for payload too large, and 500 for server/RP errors. Use **--data-binary** to preserve newlines when sending multiple lines.

### 5.2. InfluxDB OSS 2.x — POST /api/v2/write

Assume organization **training**, bucket **iot_raw**, a token with write access to the bucket, and the server at `http://localhost:8086`:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Accept: application/json" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

Required parameters are **org**, **bucket**, and a line protocol body; precision defaults to `ns` if unspecified. The token is passed in the `Authorization` header using the **Token** scheme. When all points are written successfully, OSS 2.x returns **204 No Content**. Some Cloud services process writes via queuing/eventual consistency, so the time when data becomes queryable may lag behind the response; do not assume Cloud behavior matches self-hosted OSS.

### 5.3. InfluxDB 3 Core — POST /api/v3/write_lp

For new workloads, 3 Core documentation recommends the native endpoint **/api/v3/write_lp**. Assume database **iot_raw**, a token with write permission to the database, and the server at `http://localhost:8181`:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=iot_raw&precision=second&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Accept: application/json" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1704067200'
~~~

The native endpoint uses **db** and supports **auto**, **nanosecond**, **microsecond**, **millisecond**, and **second** precision. `auto` precision is the default and infers precision from timestamp magnitude; for critical systems, specify it explicitly to avoid misinterpreting an epoch value.

Two parameters you must understand:

- **accept_partial=true** is the default for the native v3 endpoint: valid lines can be written while invalid lines are rejected; the server may return **400** with partial write details. If you need an all-or-nothing batch, set **accept_partial=false** to reject the entire batch when any line fails.
- **no_sync=false** is the default, where the server waits for data to flush from the WAL under the default mechanism before acknowledging. **no_sync=true** responds earlier but increases the risk of data loss if the server crashes before the WAL is persisted; only consider this when prioritizing latency over durability.

### 5.4. Compatibility APIs when migrating legacy workloads to 3 Core

3 Core also provides compatibility endpoints:

| Legacy workload | Compatibility endpoint | Target parameter |
| --- | --- | --- |
| InfluxDB 1.x Client/Telegraf | POST /write | db=database |
| InfluxDB 2.x Client/Telegraf | POST /api/v2/write | bucket=database (compatibility parameter name) |
| New workload on 3 Core | POST /api/v3/write_lp | db=database |

When moving v1/v2 clients to 3 Core, compatibility endpoints reduce integration changes, but that does not mean every feature or semantic of the older version is identical. In particular, the native v3 endpoint has **accept_partial**; the v2-compatible endpoint does not support partial writes the same way and rejects the entire batch if one line fails. For new development, prefer the native v3 API/client.

Documentation: [InfluxDB 1.x Write API](https://docs.influxdata.com/influxdb/v1/api/write/), [InfluxDB OSS 2.x Write API](https://docs.influxdata.com/influxdb/v2/api/write/), [InfluxDB 3 Core Write APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/).

## 6. CLI: when operators or import jobs actively write data

The CLI is well suited for one-off operations, file-based data, migrations, payload testing, and backfills. The CLI is easy to integrate into shell scripts/CI, but you should not spawn a CLI process for every application event.

### 6.1. InfluxDB 1.x — interactive shell and import

In the v1 CLI, select the database and use the **INSERT** command with line protocol:

~~~sql
USE factory
INSERT weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2
~~~

The CLI attaches the current timestamp if no timestamp is provided. You can specify a retention policy with the appropriate `INSERT` syntax or use the import tool to load historical files. When importing, check the precision flag and import rate; do not feed a file with `ms` timestamps into an environment defaulting to `ns`.

### 6.2. InfluxDB OSS 2.x — influx write

The 2.x CLI provides the **influx write** command, accepting line protocol from a string, stdin, or file. Example of importing a file:

~~~bash
influx write \
  --host http://localhost:8086 \
  --org training \
  --bucket iot_raw \
  --precision s \
  --format lp \
  --file ./weather.lp
~~~

The CLI uses the token from the logged-in configuration or the **INFLUX_TOKEN** environment variable. This command also supports annotated CSV, rate limits, and compressed files depending on CLI version. It is a convenient option for supervised backfills and file conversions; for large jobs, you still must chunk into batches, save error logs, and reconcile the number of rows written.

### 6.3. InfluxDB 3 Core — influxdb3 write

The 3 Core CLI uses **influxdb3 write**; data can be a string, file, or stdin:

~~~bash
influxdb3 write \
  --host http://localhost:8181 \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --precision s \
  --file ./weather.lp
~~~

Or via pipe:

~~~bash
cat ./weather.lp | influxdb3 write \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --precision s
~~~

The CLI has **--accept-partial** and **--no-sync** options. Only enable `no-sync` when you understand the durability trade-off; for critical data, keep the default that waits for WAL sync. For loading large files, the CLI is convenient for testing and operational tasks; documentation recommends the HTTP API, client libraries, or Telegraf for high-throughput write workloads.

Documentation: [InfluxDB 1.x CLI](https://docs.influxdata.com/influxdb/v1/tools/influx-cli/), [InfluxDB 2.x influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/), [InfluxDB 3 Core influxdb3 write](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/).

## 7. SDK: when the application is the data source

An SDK is suitable when the application already knows the events/values to write, wants to construct `Point` objects from native language types, and needs to integrate the writer into the service lifecycle. Clients usually provide serializers, batching, flushing, callbacks, and retries; however, **not all SDKs share the same defaults or compatibility across generations**.

### 7.1. Python client for InfluxDB OSS 2.x

Install the **influxdb-client** package. The example below uses **SYNCHRONOUS** mode to clearly demonstrate when the write completes; suitable for small scripts and tests:

~~~python
import os
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

url = os.environ["INFLUX_URL"]
token = os.environ["INFLUX_TOKEN"]
org = os.environ["INFLUX_ORG"]
bucket = os.environ["INFLUX_BUCKET"]

point = (
    Point("weather")
    .tag("site", "hn-01")
    .tag("sensor", "th-07")
    .field("temperature_c", 26.7)
    .field("humidity_pct", 74.2)
)

with InfluxDBClient(url=url, token=token, org=org) as client:
    with client.write_api(write_options=SYNCHRONOUS) as writer:
        writer.write(bucket=bucket, org=org, record=point)
~~~

For high-throughput services, use the **batching WriteApi** instead of one HTTP round trip per point. The Python 2.x client supports batching by default; you must close the writer/client properly in the lifecycle or use a context manager to flush buffered data when the application shuts down. If the process is killed abruptly, unflushed buffer data can be lost; when high durability is required, use an external durable queue.

### 7.2. Native Python client for InfluxDB 3 Core

Install the **influxdb3-python** package. Example using line protocol and **InfluxDBClient3**:

~~~python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host=os.environ["INFLUX_HOST"],
    database=os.environ["INFLUX_DATABASE"],
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
)

record = (
    "weather,site=hn-01,sensor=th-07 "
    "temperature_c=26.7,humidity_pct=74.2 1704067200"
)

try:
    client.write(record=record, write_precision="s")
finally:
    client.close()
~~~

The v3 client writes **synchronously** by default if write options are not configured; this mode makes immediate error checking easy, but each write may wait for a response. For large workloads, configure batch options, retries, and callbacks according to the v3 client documentation. Do not copy a v2 SDK example verbatim onto 3 Core and assume identical query/write behavior; use the native v3 client for new integrations.

### 7.3. JavaScript client for OSS 2.x

The Node.js SDK **@influxdata/influxdb-client** creates `Point` objects and buffers points before sending:

~~~javascript
import { InfluxDB, Point } from "@influxdata/influxdb-client";

const client = new InfluxDB({
  url: process.env.INFLUX_URL,
  token: process.env.INFLUX_TOKEN
});

const writeApi = client.getWriteApi(
  process.env.INFLUX_ORG,
  process.env.INFLUX_BUCKET
);

const point = new Point("weather")
  .tag("site", "hn-01")
  .tag("sensor", "th-07")
  .floatField("temperature_c", 26.7)
  .floatField("humidity_pct", 74.2);

writeApi.writePoint(point);

try {
  await writeApi.close();
  console.log("Write buffer flushed");
} catch (error) {
  console.error("Write failed", error);
  throw error;
}
~~~

**writePoint()** places the point into the writer buffer; **close()** flushes pending points and closes the writer. Do not exit the process immediately after `writePoint()` without waiting for the flush. In long-running services, create a shared writer matching the service lifecycle instead of creating a new client for every event.

### 7.4. When is an SDK not a good choice?

- If the application only forwards CPU/RAM or multiple system sources, Telegraf usually requires less code and is easier to manage.
- If you only import a file once, the CLI can be simpler and easier to audit than writing a program.
- If your runtime lacks a suitable SDK or you need direct control over headers/partial writes, the HTTP API gives clearer control.
- If you choose an SDK, verify the **library version, server version, batching, close/flush, and retry semantics** before deploying.

Documentation: [Python client OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/), [JavaScript client OSS 2.x](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/nodejs/write/), [InfluxDB 3 Python client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/), [InfluxDB 3 client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/).

## 8. Telegraf: when you need a continuous collection and forwarding agent

Telegraf is a plugin-driven agent. A typical configuration includes:

- **Input:** collects metrics from CPU, memory, disk, MQTT, HTTP, SNMP, databases, or listeners.
- **Processor:** renames, filters, converts fields/tags, and normalizes metrics.
- **Aggregator:** aggregates metrics over windows or appropriate functions.
- **Output:** writes to InfluxDB or another destination system.

Telegraf fits hosts/VMs/containers and sources with existing plugins. It runs as a continuous service and manages configuration, buffering, flushing, and retries. Telegraf **does not replace application business event logic**; an order or payment event should usually be emitted from the application/queue via SDK/API to preserve semantics and handle errors where they originate.

### 8.1. Telegraf writing to InfluxDB 1.x

Example with CPU input and v1 output:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "ops_metrics"
  username = "$INFLUX_USER"
  password = "$INFLUX_PASSWORD"
~~~

The v1 output plugin is **outputs.influxdb**, using `database` and optionally a retention policy. In TLS-enabled environments, use HTTPS and verify certificates. Do not use a database admin account for an agent that only needs write access.

### 8.2. Telegraf writing to InfluxDB OSS 2.x

Simply switch the output to **influxdb_v2**, while specifying org/bucket:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "ops_metrics"
  content_encoding = "gzip"
~~~

The token should only have write permission to the **ops_metrics** bucket. Setting **content_encoding = "gzip"** can reduce bandwidth when payloads are large enough; measure before and after because compression also consumes CPU.

### 8.3. Telegraf writing to InfluxDB 3 Core

The **outputs.influxdb_v3** plugin requires **Telegraf 1.38.0 or later** and uses the native 3 Core API:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "ops_metrics"
~~~

With older Telegraf versions or existing v1/v2 configurations, you can use **outputs.influxdb** or **outputs.influxdb_v2** through 3 Core's compatibility APIs if appropriate. For new deployments, prefer the native v3 plugin and verify version/plugin support before rollout.

### 8.4. Testing the agent before running continuously

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

- **--test:** runs inputs to print test metrics to stdout; does not send data through outputs.
- **--once:** executes one pass of inputs and outputs, useful for verifying the write path.
- **Normal service run:** keeps Telegraf running continuously via a service manager/container orchestrator while monitoring logs, buffers, and write errors.

If `--test` produces no metrics, investigate the source input/plugin/credentials first. If `--test` outputs metrics but `--once` does not write, investigate the output, endpoint, token, permissions, bucket/database, and HTTP errors. Do not treat a running Telegraf process as proof that data has reached InfluxDB.

Documentation: [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/), [Telegraf writing to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/), [Configure v3 output](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

## 9. Batching, precision, and compression: three decisions affecting performance

### 9.1. Batch multiple points instead of one request per point

Every request incurs HTTP, auth, parsing, and network overhead. Whenever possible, group multiple line protocol lines into a single batch:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7 1704067200
weather,site=hn-01,sensor=th-08 temperature_c=27.1 1704067200
weather,site=hn-01,sensor=th-07 temperature_c=26.8 1704067210
weather,site=hn-01,sensor=th-08 temperature_c=27.0 1704067210
~~~

Each line is one point; newlines separate points. Documentation recommendations:

| Product | Reference batch | Notes |
| --- | --- | --- |
| InfluxDB 1.x/OSS 2.x | Around **5,000 lines** as an optimal reference batch | Split batches and benchmark against payload size, latency, and server capacity. |
| InfluxDB 3 Core | **10,000 lines or 10 MB**, flushing whichever threshold is reached first | This is 3 Core's write optimization guideline; larger payloads require checking request limits. |

There is no single size suitable for all systems. Batches that are too small increase overhead; batches that are too large increase memory usage, latency, timeout risk, and the blast radius when a line fails. Size batches by both **line count and byte size**, not just object record count.

### 9.2. Choose the coarsest precision that meets business requirements

If a sensor only measures once per second, there is no need to send nanosecond timestamps. Using precision **s** reduces timestamp size and avoids misinterpretation:

| API | Common precision values |
| --- | --- |
| 1.x /write | ns default; s, ms, u, m, h depending on endpoint |
| 2.x /api/v2/write | ns default; s, ms, us, ns |
| 3 Core /api/v3/write_lp | auto default; second, millisecond, microsecond, nanosecond |
| 3 Core CLI | ns, us, ms, s |

In 3 Core, auto precision guesses based on timestamp magnitude; it is convenient in CLI usage but does not replace an explicit timestamp contract between producer and server. For long-term integrations, set precision explicitly.

### 9.3. Gzip and tag ordering

The HTTP API can compress the body with gzip and send the **Content-Encoding: gzip** header. Telegraf and client libraries also provide compression options. Compression helps when payloads are large and the network is the bottleneck; measure actual compression CPU and latency.

For TSM 1.x/2.x, write optimization documentation recommends sorting tag keys lexicographically. For **InfluxDB 3 Core**, the first write determines the physical column order of the table; sort tags by **query priority order** before the first write, because column order cannot be changed by resending data. This is 3 Core-specific behavior and does not apply directly to 1.x/2.x.

Documentation: [Optimize writes OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/), [Optimize writes 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).

## 10. Retries, partial writes, and delivery guarantees

Not every write error should be retried. Classify by root cause:

| Condition | Appropriate action | Why |
| --- | --- | --- |
| Timeout/connection drop | Bounded retry with exponential backoff and jitter; keep batch in queue | The request may have reached the server while the response was lost; resending must account for duplicate points. |
| HTTP 429 or temporary overload | Reduce rate, respect `Retry-After` if present, backoff | Aggressive retries worsen congestion. |
| HTTP 5xx | Bounded retry, log, and monitor queue | May be a transient server error. |
| HTTP 400 due to syntax/type | Do not retry the exact payload; fix or quarantine failing lines | Resending the same invalid data will not make the error disappear. |
| HTTP 401/403 | Fix token, permissions, or auth | Continuous retries only generate load and noise in logs. |
| HTTP 404 | Check database/bucket, URL, and mapping | May be writing to the wrong target or a nonexistent target. |
| HTTP 413 | Split into smaller batches or reduce payload | Request exceeds size limit. |
| HTTP 422 on 3 Core | Check schema limits such as number of databases/tables/columns/tags/fields | Shrinking the batch will not fix a reached schema limit. |

### 10.1. Partial writes require endpoint-specific handling

On **InfluxDB 3 Core native /api/v3/write_lp**, **accept_partial=true** is the default: valid lines may be written while invalid lines are rejected; a 400 response may list the failed lines. If the application simply retries the whole batch, already-succeeded lines will be re-sent. Parse the body and handle only rejected lines, or set **accept_partial=false** when you want the batch accepted or rejected as a whole.

On **InfluxDB 3 Core /api/v2/write compatibility endpoint**, partial writes are not supported the same way: a single invalid line can cause the entire batch to be rejected. Do not assume two endpoints share identical semantics just because both accept line protocol.

With OSS 1.x/2.x, if a batch errors, inspect the response body/status to find failing lines; do not loop endlessly on an invalid batch. For strict audit requirements, retain the original payload, response, and list of processed lines for reconciliation.

### 10.2. Timeout does not mean the write failed

A request may have been received and written by the server before the client lost connection prior to receiving the response. Therefore, retries must follow **idempotency rules**:

- For periodic metrics, keep the exact same timestamp, tags, and fields when retrying the same measurement; do not generate a new timestamp on each attempt.
- For events, define an event identifier and appropriate deduplication policy. InfluxDB identifies points by measurement/table, tag set, and timestamp; two events with the same identity may be merged into one point.
- Do not assume the HTTP API or SDK automatically provides business-level exactly-once semantics. If durable event reconciliation is needed, use a stateful queue/outbox and idempotency keys at the producer layer.

**On 3 Core**, when writing duplicate identities with conflicting field values, do not rely on a last-write-wins assumption. Avoid retry designs that generate two different contents for the same point.

### 10.3. Queue, backpressure, and shutdown

For continuous streams, define:

1. Where the buffer lives: SDK memory, Telegraf memory buffer, an intermediary's disk queue, or a message broker.
2. Maximum capacity and overflow behavior: block producer, drop oldest/newest, spill to disk, or fail fast.
3. Max retries, batch retention time, dead-letter queue, or storage location for failed payloads.
4. On shutdown, whether the writer flushes and whether the service waits for close/flush to finish before exiting.

Telegraf and SDKs have their own buffer/retry mechanisms, but they do not replace a durable queue if near-zero data loss is required when a host/process terminates abruptly.

### 10.4. Notes on no_sync in 3 Core

By default, the native 3 Core write API waits for the WAL to persist under default behavior before acknowledging. **no_sync=true** reduces response latency by not waiting for WAL sync completion; this increases the risk of data loss if the process/server crashes before data is persisted. Do not enable it merely for fast benchmark numbers. Measure throughput, latency, and data durability across restarts.

Documentation: [Troubleshoot writes 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/), [v3 write partial behavior](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).

## 11. Securing the write path

| Control | How to apply | What to avoid |
| --- | --- | --- |
| Token/permissions | Create tokens with write-only access to required buckets/databases | Using admin tokens for every Telegraf instance or application |
| Secret storage | Secret manager, environment variables, or Telegraf/SDK secret store | Committing tokens into Git, logs, notebooks, or sample files |
| TLS | Use HTTPS and verify certificates over the network | Disabling TLS verification in production to bypass certificate errors |
| Network segmentation | Expose write endpoints only to authorized sources | Public unrestricted endpoints without rate limits |
| Rotation | Schedule token rotation and update agents/clients safely | Waiting for a token leak to rotate, or overwriting secrets without a rollout plan |
| Audit | Log producer, target, version, status, and point count; omit secrets | Logging full `Authorization` headers or tokens |

A **write-only token** is usually sufficient for Telegraf/sensors. Producers do not need permission to query historical data or alter retention just to write. If readback verification is needed, grant separate read permissions to the verification component rather than expanding the write token.

## 12. Post-write verification: a successful response is not the entire test

A proper write workflow requires three layers of evidence:

1. **Transport acknowledgment:** HTTP 204 / CLI exit code / SDK callback confirming the request was accepted under the endpoint's semantics.
2. **Ingest evidence:** response body reports no partial write, logs show no failing batches, and queues are not growing continuously.
3. **Data readback:** query the exact database/bucket, measurement/table, tags, fields, and time range to see the newly sent points.

Readback checklist example:

| Question | How to verify |
| --- | --- |
| Written to the right target? | Confirm database/RP (1.x), org/bucket (2.x), database (3 Core). |
| Correct timestamp? | Query a narrow window around event time and verify precision/timezone. |
| All points present? | Compare lines sent, lines accepted, rejected lines, and readback count. |
| Correct field types? | Query raw data and check that numeric/string/boolean types did not change. |
| Any duplicates? | Cross-check measurement + tag set + timestamp identity and source event IDs. |
| Any bottlenecks? | Monitor write latency, retry count, buffer/queue depth, and errors by status code. |

**Differences in acknowledgment:** Self-hosted OSS 2.x processes writes synchronously and returns 2xx when points are written; some InfluxDB Cloud offerings use queuing and eventual consistency. The native v3 API waits for WAL persistence by default under endpoint mechanics; `no_sync` changes this. Therefore, run readback according to a product-appropriate policy and do not assume failure simply because Cloud does not show data immediately after the response.

## 13. Choosing a method across five scenarios

| Scenario | Preferred choice | Rationale and accompanying design |
| --- | --- | --- |
| Collecting CPU/RAM/disk from 300 VMs every 10 seconds | **Telegraf** | Built-in input plugins, periodic agent execution, output batching and buffering. |
| Backend emitting payment or order status events | **SDK or HTTP API from outbox/worker** | Attach event time and source ID; handle retries/reconciliation in the business flow. |
| Serverless function receiving webhooks and writing a small event | **HTTP API** | No agent installation needed; use minimal-privilege token, timeouts, bounded retry, and producer idempotency key. |
| Loading millions of lines of historical CSV/line protocol | **CLI or batched SDK/API program** | Easy file chunking, rate limiting, error logging, and imported row verification. |
| Sensor gateway exposing only MQTT/Modbus/HTTP metrics | **Telegraf if a suitable plugin exists** | Reduces adapter code; validate input/output quality and monitor the agent. |

### 13.1. Decision tree

~~~mermaid
flowchart TD
  A["You need to write data to InfluxDB"] --> B{"Is the source a host/service needing periodic collection?"}
  B -- "Yes" --> C{"Does Telegraf have a suitable input plugin?"}
  C -- "Yes" --> T["Telegraf"]
  C -- "No" --> D{"Does the application generate events itself?"}
  B -- "No" --> D
  D -- "Yes" --> E{"Is there an SDK matching the server version?"}
  E -- "Yes" --> S["SDK + batch/close/retry"]
  E -- "No" --> H["HTTP API + queue/retry"]
  D -- "No, import/backfill" --> K["CLI or batch importer"]
  T --> V["Readback and monitoring"]
  S --> V
  H --> V
  K --> V
~~~

You do not have to pick only one option. An architecture can use Telegraf for host metrics, an SDK for application events, HTTP API for gateways, and CLI for backfills; what matters is that each write path has an **owner, token, buffer, retry policy, and readback**.

## 14. Lab: sending the same payload across multiple methods

The lab objective is to prove that **the same payload, same target, and same precision** can be sent using different tools. Use a dedicated test environment, database/bucket **ingest_lab**, a write-only token, and timestamps close to the present. Do not run against a production database.

### Step 1. Prepare line protocol

Create file **weather.lp** with two lines:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644810
~~~

The timestamps above are only Unix second examples; replace them with two timestamps near the lab execution time if retention is short. Do not change timestamps between test runs, otherwise point count comparisons will be inaccurate. Select **precision=s** across all commands.

### Step 2. Write with the OSS 2.x CLI

~~~bash
influx write \
  --org training \
  --bucket ingest_lab \
  --precision s \
  --format lp \
  --file ./weather.lp
~~~

Verify the token/host configured for the CLI; if the command errors, save the status and message before retrying.

### Step 3. Write with the 2.x HTTP API

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=ingest_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @weather.lp
~~~

If both step 2 and step 3 write into the same bucket with identical timestamps/tags/measurements, this is an **identical-identity overwrite/duplicate write**, not two independent copies to count. To compare each method cleanly, use a separate lab bucket per test or safely clear/recreate the lab environment; do not draw conclusions from `COUNT` after repeated sends.

### Step 4. Run Telegraf once

With a CPU input and v2 output configured to bucket **ingest_lab**, run:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

Record the metrics printed by `--test` and confirm `--once` creates data in the right bucket. This tests the agent, not the `weather.lp` payload; compare each method's intended role rather than expecting Telegraf to read `weather.lp` without configuring a matching file input.

### Step 5. Readback and verification

On OSS 2.x, use Flux to read lab data within the time range containing the two points:

~~~flux
from(bucket: "ingest_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "weather" and
    r._field == "temperature_c"
  )
  |> keep(columns: ["_time", "site", "sensor", "_value"])
  |> sort(columns: ["_time"])
~~~

Expect two temperature rows `26.7` and `27.1`, with matching sensors and timestamps. If Telegraf also wrote CPU metrics into the same bucket, they will appear under a different measurement; the `weather` filter above isolates the lab payload.

### Step 6. Controlled error testing

In another lab bucket/measurement, send a line with a conflicting field type or an under-privileged token; record the response and classify it:

- 400: invalid payload/schema; read the body and fix the failing line.
- 401/403: credential or permission issue.
- 413: batch too large; reduce batch size.
- Timeout: unknown whether the server received it; verify via readback/idempotency before retrying.

Do not test error payloads against tables used in production, and do not use an admin token for permissions labs.

## 15. Quick symptom-based diagnostics

| Symptom | First place to check | Next action |
| --- | --- | --- |
| 204 but empty query | Database/bucket, time precision, retention, time range | Query raw data near write time, verify org/database. |
| 400 | Body and rejected line | Fix line protocol/type; for native v3, check for partial writes. |
| 401/403 | Token, auth scheme, permissions | Use the proper `Token`/`Bearer`/`Basic` scheme for the endpoint and grant least privilege. |
| 404 | Database/bucket/endpoint | Verify the resource exists and the URL matches the version. |
| 413 | Request size | Split into smaller batches, use gzip if appropriate. |
| 422 on 3 Core | Schema limits | Check database/table/column/tag/field counts and configured limits. |
| Telegraf `--test` has metrics but DB has none | Output plugin, URL, token, org/bucket/database | Run `--once`, check logs and write errors. |
| Queue/buffer growing continuously | Ingest rate, network, server latency, retry storm | Throttle rate, tune batch size reasonably, handle backpressure; do not merely expand buffers indefinitely. |
| Duplicate or missing events | Timestamp, tag set, retries, identity | Check idempotency and producer event ID policy. |
| Very slow writes | Batching, compression, precision, network, server capacity | Measure latency/throughput, increase batch size in a controlled way, benchmark again. |

## 16. Checklist for selecting and deploying a write path to production

- [ ] Identified the producer and selected HTTP API, CLI, SDK, or Telegraf according to its role.
- [ ] Identified the exact InfluxDB product/version and corresponding endpoint.
- [ ] Target database/RP or organization/bucket/database is correct with appropriate retention.
- [ ] Token/user has least-privilege write permission; secrets are absent from source/logs.
- [ ] Timestamps reflect valid event time, UTC timezone, and explicit precision.
- [ ] Line protocol payloads or `Point` objects are validated for data types and newline/escaping.
- [ ] Configured suitable batch size, flush interval, request byte limits, and compression.
- [ ] Configured timeouts, retry/backoff/jitter, queues, backpressure, and queue-full policies.
- [ ] Implemented distinct handling for 400/401/403/404/413/422/429/5xx; no blind retries of bad payloads.
- [ ] Understood 3 Core endpoint partial writes and `no_sync` trade-offs.
- [ ] Implemented readback, actual vs. expected counts, rejected row logs, and write-path metrics.
- [ ] On shutdown, SDK/Telegraf flushes and closes cleanly according to its lifecycle.
- [ ] Tested network drops, invalid tokens, malformed payloads, timeouts, and recovery in a lab environment.

## 17. Version-specific reference documentation

- [InfluxDB 1.x Write API](https://docs.influxdata.com/influxdb/v1/api/write/): `/write` endpoint, database, retention policy, precision, and response codes.
- [InfluxDB OSS 2.x Write API](https://docs.influxdata.com/influxdb/v2/api/write/): `/api/v2/write` endpoint, org, bucket, token, and responses.
- [InfluxDB OSS 2.x influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/): writing line protocol/CSV via CLI and file/stdin.
- [InfluxDB OSS 2.x Python client](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/python/): `Point`, `WriteApi`, synchronous and batching modes.
- [InfluxDB 3 Core choose write API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/): when to use native v3 vs. v1/v2 compatibility endpoints.
- [InfluxDB 3 Core v3 write_lp](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): precision, `accept_partial`, `no_sync`, and responses.
- [InfluxDB 3 Core CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): writing from string/file/stdin.
- [InfluxDB 3 Core Python client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/): native client, synchronous, and batch options.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/output-plugins/): `outputs.influxdb`, `influxdb_v2`, and `influxdb_v3`.
- [Telegraf with InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): Telegraf 1.38+ requirement for native v3 output and compatibility plugins.

**Lesson takeaway:** learners can select the write path suited to their producer, identify the endpoint/SDK/plugin for the running version, establish clear batching and error handling, and prove data landed in the right place via readback. A successful response is a necessary signal; a production write pipeline also needs queuing, retries, security, and monitoring so data is never silently lost.
