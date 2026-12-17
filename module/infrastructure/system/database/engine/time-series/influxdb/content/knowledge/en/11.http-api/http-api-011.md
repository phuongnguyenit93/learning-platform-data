# Role of Arrow Flight and Flight SQL When Supported by Product and SDK

> **Chapter:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Understanding Arrow Flight as a columnar data transfer protocol over RPC, Flight SQL as an extension for SQL databases, and how InfluxDB 3 and its SDKs use these protocols to query data. This lesson clearly separates them from InfluxDB 1.x/2.x HTTP APIs and does not assume every product or client supports Flight.

## 1. The Problem: Querying Large Volumes Without Converting Row-by-Row JSON

An analytics service needs to read millions of telemetry points to compute per-device averages, build reports, or load data into Pandas/Arrow. HTTP APIs returning JSON or CSV are convenient for web apps and scripts, yet when result sets grow large, clients can end up parsing text, instantiating per-row objects, and then converting them into columnar arrays for analytics. That pipeline adds serialization, memory allocation, and type-conversion overhead.

**Apache Arrow** defines an in-memory *columnar format*. **Arrow Flight** transports Arrow data over an RPC protocol built on gRPC. **Arrow Flight SQL** extends Flight with SQL-database operations such as executing SQL statements, retrieving metadata, and working with prepared statements depending on server support.

In InfluxDB, their role depends on the product generation:

- Standard InfluxDB 1.x and 2.x use their respective HTTP APIs/client libraries. Do not assume they expose Flight endpoints just because an app installed Apache Arrow.
- InfluxDB 3 Core exposes IOx-specific Flight RPC interfaces and supports Flight SQL for SQL queries. InfluxDB 3 SDKs wrap Flight clients to query data; the write path of InfluxDB 3 libraries uses HTTP APIs.
- InfluxDB 3 Enterprise, Cloud Serverless, Cloud Dedicated, and Clustered have separate documentation and endpoints. Always verify the exact product, deployment region, version, and client.

```mermaid
flowchart LR
    A["App / notebook / BI"] --> C{"Choose client by product"}
    C --> H["HTTP API"]
    C --> F["Arrow Flight RPC"]
    C --> S["Arrow Flight SQL"]
    H --> W["Write API / Query API"]
    F --> R["InfluxDB 3 IOx Flight"]
    S --> Q["InfluxDB 3 Flight SQL service"]
    W --> D["InfluxDB"]
    R --> D
    Q --> D
    R --> A
    Q --> A
```

**Learning Objectives:** after this lesson, learners can distinguish Flight from Flight SQL; explain Arrow record batches, `FlightInfo`, tickets, and `DoGet`; pick the right API/SDK per InfluxDB generation; run a Flight SQL query on InfluxDB 3 Core; and recognize network, permission, memory, metadata, and compatibility constraints.

## 2. Three Concepts Not to Equate

### 2.1. Apache Arrow: In-Memory Columnar Format

Arrow standardizes how tabular data is laid out in memory:

- **Schema** describes column names, data types, and metadata.
- **Array/Vector** stores values of a single column typed appropriately.
- **RecordBatch** is a group of rows sharing a schema, stored column-wise.
- **Table** can combine multiple record batches with the same schema.

Example query result:

| time | device_id | temperature_c | healthy |
|---|---|---:|---|
| 2026-12-07T08:00:00Z | s07 | 28.5 | true |
| 2026-12-07T08:00:10Z | s07 | 28.7 | true |
| 2026-12-07T08:00:20Z | s08 | 29.1 | false |

Arrow represents each column as a typed buffer rather than forcing a separate object per row. Consequently, vectorized analytics engines can operate over columns and share unified schemas across languages. Arrow is neither a database management system nor a SQL engine.

### 2.2. Arrow Flight: RPC Protocol Streaming Arrow Data

Flight is a client-server protocol built on **gRPC**, using Arrow IPC to transfer data. Server and client exchange data descriptors, tickets, and record-batch streams.

Common RPCs in the Flight ecosystem:

| RPC | General Role |
|---|---|
| `GetFlightInfo` | Fetches metadata and endpoint/ticket list for a data request |
| `GetSchema` | Fetches the schema of described data |
| `DoGet` | Fetches data using a ticket, typically returning an Arrow stream |
| `DoPut` | Streams data up to the server if implemented by the server |
| `ListFlights` | Lists published flights/datasets |
| `DoAction` | Invokes a custom server-implemented action |

Not every Flight server implements every RPC or behaves identically. Flight is a protocol foundation; each application defines supported descriptors, tickets, authentication, queries, and RPCs.

### 2.3. Flight SQL: SQL Protocol Layered Over Flight

Flight SQL uses Flight RPC while defining standard messages and operations for SQL databases, such as:

- Executing SQL statements and receiving result metadata.
- Querying catalog/schema/table metadata and SQL server info.
- Creating, executing, and closing prepared statements if supported by the server.
- Retrieving result data via tickets and Arrow streams.
- Some update/ingest or session operations are specified in the protocol, yet **never assume every server implements them**.

Flight SQL is not a new SQL dialect. It is a **transport and orchestration protocol for SQL operations**. SQL syntax, functions, data types, and limits remain governed by the database server.

### 2.4. Quick Comparison

| Criterion | Arrow | Arrow Flight | Arrow Flight SQL |
|---|---|---|---|
| Nature | In-memory columnar format | RPC protocol for transferring Arrow | Flight extension for SQL databases |
| Has SQL? | No | Not required; descriptors defined by server | Has SQL execution messages |
| Data transfer | Schema, arrays, record batches | Arrow IPC over gRPC streams | Arrow IPC over Flight with SQL metadata/queries |
| Server support needed? | Systems must understand format | Server must implement Flight | Server must implement Flight SQL |
| Common use cases | DataFrames, vectorized analytics | High-throughput data queries/exchange | JDBC/ODBC/SQL tooling, SQL queries and metadata |

**Remember:** installing `pyarrow` does not automatically turn an HTTP endpoint into a Flight server. Clients must speak the exact protocol the server implements.

## 3. Where Flight Fits Across InfluxDB Generations

| Product | Standard API/Client Commonly Used | Flight/Flight SQL |
|---|---|---|
| **InfluxDB 1.x OSS** | HTTP v1 API (`/write`, `/query`), InfluxQL | Do not assume native Flight endpoints exist in OSS 1.x API |
| **InfluxDB 2.x OSS (TSM)** | HTTP `/api/v2/write`, `/api/v2/query`, v2 clients, Flux | Not a standard Flight interface in OSS 2.x |
| **InfluxDB 3 Core** | HTTP APIs for writes; SQL/InfluxQL queries via supported clients/APIs | Has IOx-specific Flight RPC and Flight SQL for queries |
| **InfluxDB 3 Enterprise / Cloud / Clustered** | Depends on product, topology, and endpoints | Documented Flight/Flight SQL per product; verify specific configuration |

InfluxData's client library docs clearly separate generations: v1 clients use the 1.7 API, v2 clients use `/api/v2` endpoints, while InfluxDB 3 clients use HTTP APIs for writes and Flight clients to execute SQL/InfluxQL queries. This avoids a common design mistake: grabbing a generic Flight library and assuming InfluxDB 2.x will accept its requests.

### 3.1. InfluxDB 3 IOx-Specific Flight RPC vs. Standard Flight SQL

InfluxDB 3 Core documents two query paths:

1. **InfluxDB 3 IOx-specific Flight RPC:** client sends a `DoGet()` request with a ticket containing database/namespace info, query text, and query type. This custom protocol supports **SQL or InfluxQL**.
2. **Flight SQL:** client uses the standard Flight SQL protocol to query a database using **SQL**. A Flight SQL client cannot be used to send InfluxQL over this protocol.

Both paths return Arrow record batches, yet they do not share request structures or semantics. You cannot rename a `FlightClient` to `FlightSQLClient` and expect the server to guess the protocol.

### 3.2. When Must You Verify the Product Edition?

InfluxDB 3 docs maintain separate pages for Core, Enterprise, Cloud Serverless, Cloud Dedicated, and Clustered. Endpoint host/port, TLS, auth, database identifiers, and proxy routing can differ. For instance, `localhost:8181` appears in local Core guides; managed services use provider-supplied hostnames and TLS ports.

Before writing code, verify:

- Is the product Core, Enterprise, Cloud Serverless, Cloud Dedicated, or Clustered?
- Which server version is running?
- Are Flight RPC, Flight SQL, or both enabled/exposed?
- What is the actual Flight host/port? Is TLS active?
- Does the token hold **read** permission on the target database/bucket?
- Does the SDK have the right driver/protocol for that product?

## 4. Flight SQL and the Lifecycle of a Query

A Flight SQL query typically follows these steps:

```mermaid
sequenceDiagram
    participant App as Application
    participant Driver as Flight SQL client
    participant Server as InfluxDB Flight service
    participant Store as Query engine / storage
    App->>Driver: SQL + database + credential
    Driver->>Server: Execute SQL (Flight RPC)
    Server->>Store: Plan and execute query
    Store-->>Server: Arrow RecordBatch
    Server-->>Driver: FlightInfo + endpoints + tickets
    Driver->>Server: DoGet(ticket)
    Server-->>Driver: Arrow stream (multiple RecordBatches)
    Driver-->>App: RecordBatch / Arrow Table
```

### 4.1. `FlightInfo` and Tickets

`FlightInfo` is metadata telling the client where and how to fetch query results. It can contain:

- Result schema.
- List of endpoints.
- A ticket per endpoint.
- Finite size or total record/byte estimates if provided by the server.

Tickets are opaque to the client: preserve them verbatim and send them back to `DoGet()`. Never decode tickets, alter their contents, or cache tickets long-term to reuse across different queries unless server documentation permits it.

### 4.2. Streams Consisting of Multiple Record Batches

Large results are not necessarily returned in a single array. The server can stream multiple Arrow record batches. The client reads sequentially and processes batch by batch:

- Obtain the schema once or validate schema across the stream.
- Process record batches in groups of rows.
- Write results out to files/DataFrames/warehouses batch by batch.
- Release resources upon completion or query cancellation.

For small results, `read_all()` conveniently builds one `pyarrow.Table`. For millions of rows, loading everything into RAM creates memory pressure; use `read_chunk()` or the driver's streaming API to process incrementally.

### 4.3. Arrow Does Not Automatically Make the Query Engine Faster

Flight reduces data-transfer and format-conversion overhead in certain workloads, yet overall query time still depends on:

- Whether SQL/InfluxQL picks tight time ranges and filters.
- How much data the query engine must scan and what aggregations it computes.
- Cardinality/schema and data layout.
- Number of record batches, batch size, and network bandwidth.
- Server and client CPU/memory.
- Proxies, TLS, and concurrency limits.

If a SQL query scans years of raw data, transferring results over Flight will still take a long time. Optimize queries and limit columns/time ranges before evaluating transport protocols.

## 5. InfluxDB 3 Core: Choosing Flight RPC or Flight SQL?

| Need | Suitable Choice | Reason |
|---|---|---|
| InfluxDB 3 app using SQL or InfluxQL, preferring official SDK | InfluxDB 3 client library | SDK wraps Flight and exposes product-aligned APIs |
| App wanting InfluxQL via InfluxDB's custom Flight protocol | IOx-specific Flight RPC | Supports `query_type: "influxql"` or `"sql"` per Core docs |
| App using SQL, wanting a standard driver and DB API/SQLAlchemy | Flight SQL client | Flight SQL standardizes SQL operations and metadata |
| Python notebook needing Arrow/Pandas | InfluxDB 3 Python client or PyArrow Flight | Depends on whether InfluxDB integration or raw Flight access is wanted |
| Only writing line protocol | HTTP write API or InfluxDB 3 client library | InfluxDB 3 client write paths use HTTP APIs |
| Server is only InfluxDB 2.x OSS | HTTP API/v2 client | No standard Flight endpoint for Flight clients to connect to |

InfluxData recommends **InfluxDB 3 client libraries** for InfluxDB 3 application integrations. These libraries wrap Flight clients and expose write, query, and data-handling methods; when generic Flight SQL or SQLAlchemy integration is needed, a Flight SQL driver may fit better.

## 6. Hands-On Flight SQL in Python with InfluxDB 3 Core

Example following `flightsql-dbapi` documentation for InfluxDB 3 Core. Lab prerequisites:

- An InfluxDB 3 Core database already populated with data.
- A database token with read permission on that database.
- Flight SQL service/port reachable from the Python host.
- Compatible Python and `flightsql-dbapi` package.

### 6.1. Install the Driver

```bash
python -m pip install flightsql-dbapi
```

This package provides a DB API 2 interface and SQLAlchemy dialect for Flight SQL, and installs `pyarrow` for handling Arrow data. For InfluxDB-specific apps, consider `influxdb3-python` as recommended by InfluxData; `flightsql-dbapi` fits when a generic Flight SQL/DB API interface is needed.

### 6.2. Configure Credentials Safely

Set environment variables matching your runtime environment:

```bash
# Bash example; fetch token from secret manager, never hard-code in source code.
export INFLUX_FLIGHT_HOST='localhost:8181'
export INFLUX_DATABASE='factory'
export INFLUX_TOKEN='REPLACE_WITH_READ_TOKEN'
```

`INFLUX_FLIGHT_HOST` must be the deployment's actual Flight SQL host/port. `localhost:8181` is the local example in Core docs; managed services or reverse proxies may use another TLS host/port. Do not take an HTTP API URL and assume it is automatically the gRPC Flight address.

### 6.3. Execute SQL and Receive an Arrow Stream

```python
import os
from flightsql import FlightSQLClient

host = os.environ["INFLUX_FLIGHT_HOST"]
database = os.environ["INFLUX_DATABASE"]
token = os.environ["INFLUX_TOKEN"]

client = FlightSQLClient(
    host=host,
    token=token,
    metadata={"database": database},
    features={"metadata-reflection": "true"},
)

info = client.execute(
    "SELECT time, room, temp FROM home ORDER BY time DESC LIMIT 100"
)

# FlightInfo may contain multiple endpoints; take the endpoint's ticket.
ticket = info.endpoints[0].ticket
reader = client.do_get(ticket)

# Small result example: materialize stream into an Arrow Table.
table = reader.read_all()
print(table.schema)
print(table.to_pandas().head())
```

Key components:

- `host`: Flight SQL server address, not the HTTP query endpoint URL.
- `token`: database token with read permission; the driver sends credentials using the bearer mechanism expected by the server.
- `metadata={"database": database}`: selects the InfluxDB 3 Core database.
- `features`: enables metadata reflection per driver example; use only features supported by both server and client.
- `execute()`: sends the SQL statement and returns `FlightInfo`.
- `do_get(ticket)`: fetches the Arrow stream for the ticket.
- `read_all()`: reads the entire stream into an Arrow Table, convenient for small results.

Table/field names in SQL must match the database schema. `home`, `room`, and `temp` are sample datasets from InfluxDB docs; replace them with real tables/fields. The token only needs read permission on the selected database, never system-wide admin rights.

### 6.4. Reading Chunk by Chunk for Large Results

For large results, avoid `read_all()` since every record batch sits in memory. Read sequentially instead:

```python
from flightsql import FlightSQLClient
import os

client = FlightSQLClient(
    host=os.environ["INFLUX_FLIGHT_HOST"],
    token=os.environ["INFLUX_TOKEN"],
    metadata={"database": os.environ["INFLUX_DATABASE"]},
)

info = client.execute(
    "SELECT time, device_id, temperature_c "
    "FROM environment "
    "WHERE time >= now() - INTERVAL '1 day'"
)

reader = client.do_get(info.endpoints[0].ticket)

while True:
    chunk = reader.read_chunk()
    if chunk.data is None:
        break

    record_batch = chunk.data
    # Process current batch then release references before the next batch.
    process_record_batch(record_batch)
```

`process_record_batch()` is your application function—computing statistics, writing Parquet, or feeding a processing pipeline. Measure memory under large batches and handle mid-stream termination errors. When a server returns multiple endpoints, the application may need to read from every endpoint/ticket; do not assume the first endpoint always holds the entire result across all servers.

### 6.5. Metadata and Prepared Statements

Flight SQL defines operations to fetch catalog, schema, table, and type metadata as well as prepared statement operations. These help when exploring schemas or integrating with SQL tooling.

However, **the Flight SQL standard supporting an operation does not mean the InfluxDB server implements it**. For InfluxDB 3 Core, check client/server documentation and test each capability; never assume every RPC in the Apache spec is implemented. If the driver supports `metadata-reflection`, enable it per driver instructions and verify results on the target database.

## 7. InfluxDB-Specific Flight RPC: SQL or InfluxQL via Ticket

InfluxDB 3 Core's custom Flight RPC uses a ticket carrying query details. Python example following documented patterns:

```python
import json
import os
from pyarrow.flight import FlightClient, Ticket, FlightCallOptions

database = os.environ["INFLUX_DATABASE"]
token = os.environ["INFLUX_TOKEN"]
flight_uri = os.environ["INFLUX_FLIGHT_URI"]

sql = """
SELECT room, AVG(temp) AS avg_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
"""

ticket = Ticket(json.dumps({
    "namespace_name": database,
    "sql_query": sql,
    "query_type": "sql",
}))

options = FlightCallOptions(headers=[
    (b"authorization", f"Bearer {token}".encode("utf-8"))
])

client = FlightClient(flight_uri)
reader = client.do_get(ticket, options)

# Small result; for large results, read chunk by chunk.
arrow_table = reader.read_all()
print(arrow_table.schema)
print(arrow_table.to_pandas().head())
```

In this snippet:

- `namespace_name` is the InfluxDB 3 Core database name.
- `sql_query` is the query string.
- `query_type` is `sql` or `influxql` depending on the query language.
- Header `authorization` carries the bearer database token.
- `flight_uri` is the gRPC+TLS address provided by the deployment, e.g., `grpc+tls://<flight-host>:<flight-port>`; do not guess port or scheme from the HTTP API.

For InfluxQL, replace the query text with InfluxQL syntax and set `query_type` to `influxql`. Do not send InfluxQL through a Flight SQL client: Flight SQL only supports SQL on InfluxDB 3 Core.

**Choosing an SDK:** if your app integrates exclusively with InfluxDB 3, prefer the official InfluxDB 3 library when appropriate. Use PyArrow Flight directly when you need explicit ticket/stream control or tight Arrow ecosystem integration. Use Flight SQL DBAPI when you want a generic SQL driver, DB API 2, or SQLAlchemy.

## 8. Flight SQL over gRPC: HTTP/2, TLS, and Proxies

Flight SQL runs over gRPC, which requires **HTTP/2**. Consequently, a working HTTP endpoint does not guarantee Flight SQL works through the same proxy.

When placing InfluxDB behind HAProxy, Nginx, ingress, or a load balancer:

- The proxy must support and preserve HTTP/2 end-to-end for the gRPC route; never downgrade it to regular HTTP/1.1.
- TLS termination and SNI/certificates must match the hostname used by clients.
- Idle timeouts, maximum stream duration, keepalives, and connection limits must accommodate long-running queries.
- Firewalls/network policies must allow the Flight port, not solely the HTTP API port.
- Prevent proxies from buffering or terminating gRPC streams like regular HTTP responses.

### 8.1. Distinguishing HTTP and Flight Ports

InfluxDB 3 Core typically uses an HTTP endpoint for APIs alongside dedicated Flight client guides. Local default ports used in doc examples can differ from public ports on managed services. Always take Flight host/port from product docs or deployment configs. Do not conclude Flight is disabled just because HTTP `/health` returns 200; HTTP health and gRPC connections are separate paths.

### 8.2. TLS and Certificates

Flight over TLS protects data and credentials in transit. Clients must trust the server CA/certificate, verify hostnames, and use proper gRPC+TLS settings. Never disable certificate verification to bypass connection errors. For private CAs, install the CA certificate into the trust store or supply a trust bundle to the client.

### 8.3. Authentication and Database Scope

In InfluxDB 3 Core examples, Flight/Flight SQL uses a database token with read permission on the database and bearer credentials. Database info travels in metadata/headers or tickets depending on client protocol. Scope tokens to exact databases and needed actions; never embed admin tokens in dashboard query apps.

Because Flight SQL is a general standard, other servers may transmit auth differently. Always follow the auth mechanism documented for the exact InfluxDB product and driver; do not assume all Flight SQL servers share InfluxDB's header conventions.

## 9. Performance: When Does Arrow Flight Pay Off?

Flight tends to fit workloads where:

- Queries return many columns/rows and clients process data column-wise.
- Python, Java, Go, or .NET apps need Arrow-native integration.
- Large analytics, ETL, notebooks, or pipelines pass Arrow batches directly to downstream libraries.
- Applications want a standard SQL driver via Flight SQL.
- You want to cut row-oriented JSON/CSV-to-columnar conversion overhead.

Flight may offer little noticeable difference when:

- Queries return a handful of small rows.
- Apps merely render a few numbers in a browser.
- Network bandwidth is the bottleneck or gRPC is throttled by proxies.
- The application environment lacks a compatible Flight driver.
- Most runtime is spent scanning/aggregating on the server rather than transferring results.

### 9.1. Comparing with HTTP CSV/JSON

| Criterion | HTTP JSON/CSV | Arrow Flight |
|---|---|---|
| Easy debugging with curl/browser | High | Lower; requires gRPC/Flight client |
| Data format | Text JSON/CSV | Arrow columnar record batches |
| Streaming | Response streaming per API | Flight streams are the core model |
| SQL semantics | Product endpoints/query languages | Flight SQL supplies a SQL protocol |
| Tooling | Broad, ubiquitous | Requires Arrow/Flight-aware clients |
| Proxy/network | Standard HTTP routing | Requires gRPC/HTTP2 support |
| Best suited for | Web apps, small scripts, HTTP integrations | Analytics, Arrow ecosystem, large result sets |

You cannot assume Flight is always faster than CSV. Benchmark with the exact same query, time range, result set, network, and client. Compare latency, throughput, CPU, memory, transferred bytes, and deserialization overhead.

### 9.2. Optimize the Query Before Optimizing Transport

- Bound time ranges to minimize scanned data.
- Select only needed columns instead of `SELECT *`.
- Filter tags/fields appropriately for the workload.
- Aggregate on the server if the application only needs summaries.
- Split huge result sets across time windows.
- Read record batches sequentially and process/persist them early.

Flight transfers results efficiently; it is no substitute for sound schema design, query tuning, and data volume control.

### 9.3. Memory and Arrow Lifecycles

Arrow manages memory via buffers and allocators; clients must manage object/allocator/stream lifecycles according to language APIs. Java Arrow in particular requires closing allocators, streams, and clients to free native memory. Python `read_all()` can build huge tables in RAM; use `read_chunk()` for large results. Go readers must check errors after iteration and release records per library conventions.

Do not accumulate all record batches in a list when the pipeline can process batch by batch. When converting Arrow to Pandas, note that type/nullability conversions and copies can increase memory; Arrow-native processing can avoid extra conversions.

## 10. Choosing Clients and SDKs

| Language | Option | Role |
|---|---|---|
| Python | `influxdb3-python` | Recommended InfluxDB 3 client for app integration; wraps Flight for queries |
| Python | `pyarrow.flight` | Low-level Flight client, custom tickets/`DoGet` |
| Python | `flightsql-dbapi` | Flight SQL, DB API 2, and SQLAlchemy dialect |
| Go | `influxdb3-go` | Official InfluxDB 3 client; wraps Flight for queries |
| Go | Apache Arrow Go Flight SQL | Direct Flight SQL connections |
| Java | `influxdb3-java` | InfluxDB 3 client for Java apps |
| Java | Apache Arrow Flight SQL Java | Flight SQL driver for SQL/RPC |
| C#/.NET | `influxdb3-csharp` | InfluxDB 3 client |
| JavaScript | `influxdb3-js` | InfluxDB 3 client |
| Rust | `influxdb3-rust` | InfluxDB 3 client |

Library lists and features evolve by release. Check release notes, compatibility matrices, and product-specific examples. For InfluxDB-specific apps, official SDKs simplify auth, endpoints, queries, and data handling. For apps targeting multiple Flight SQL-capable databases, standard drivers reduce vendor-specific API lock-in.

### 10.1. SDK Selection Process

1. Identify the product/edition and exposed Flight endpoints.
2. Identify the query language: SQL or InfluxQL.
3. Pick an InfluxDB 3 client library when integrating both writes and queries with the product.
4. Pick a Flight SQL driver when SQL DB API/SQLAlchemy or a standard interface is needed.
5. Pick raw Flight RPC when IOx-specific protocol features and ticket control are needed.
6. Verify TLS, auth metadata, database name, and read permissions.
7. Test a small query, then large batched queries; measure memory and throughput.
8. Verify error handling, timeouts, cancellation, reconnects, and resource cleanup.

## 11. Troubleshooting Flight/Flight SQL Errors

| Symptom | Common Cause | How to Fix |
|---|---|---|
| HTTP API works yet Flight connect fails | Wrong Flight host/port or Flight service not exposed | Verify gRPC endpoint per product deployment |
| `UNAVAILABLE` / connection refused | Firewall, port, server, or proxy unreachable | Check routes, listeners, network policies, and server logs |
| HTTP/2 protocol error | Proxy downgrades gRPC to HTTP/1.1 or lacks HTTP/2 | Configure proxy for end-to-end gRPC/HTTP2 |
| TLS handshake/certificate error | Mismatched CA, SNI, hostname, or trust store | Install proper CA, verify hostname/certificate |
| `UNAUTHENTICATED` | Invalid/expired token or missing Bearer metadata | Use valid database token, pass auth per driver |
| `PERMISSION_DENIED` | Token lacks read permission on database | Grant read permission on target database |
| Database not found | Wrong database metadata/header or namespace in ticket | Verify database name and spelling |
| SQL query error | SQL dialect/function/column unsupported by engine | Test a minimal query in a query tool targeting the same engine |
| InfluxQL fails over Flight SQL | Wrong protocol; Flight SQL only accepts SQL | Use IOx-specific Flight RPC with `query_type=influxql` or proper client |
| `FlightInfo` has multiple endpoints | Query split into multiple partitions/result streams | Retrieve tickets and read all endpoints per client contract |
| Missing/empty results | Wrong query/time range/filter or database | Verify SQL and data using a client/API targeting the same database |
| Client memory spikes | `read_all()` on large result set or retaining batches | Read chunk by chunk, process, and release |
| Long queries severed | Proxy idle/stream timeout or client deadline | Tune timeouts/keepalives per SLA and logs |
| Metadata reflection fails | Feature unsupported or disabled on server/client | Check feature/command support for your version |
| Flight SQL prepared statement fails | Server has not implemented that command | Check supported Flight SQL commands for the server |

During investigations, record sanitized hostname/port, RPC method, timestamp, database, query ID if available, gRPC status, and message. Never write tokens, sensitive tickets, or entire returned datasets into shared logs.

## 12. Practice Lab: Comparing HTTP SQL vs. Flight SQL on InfluxDB 3 Core

### 12.1. Prerequisites

- Running InfluxDB 3 Core instance.
- Example database `factory` with table `environment` containing columns `time`, `site`, `device_id`, `temperature_c`.
- Read token for the database.
- Reachable HTTP query endpoint and Flight SQL endpoint.

### 12.2. Equivalent SQL Query

Query:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 1000;
```

Run the query over HTTP API per InfluxDB 3 Core docs, then use the Flight SQL client from section 6 to send **the exact same SQL**. Keep database, time range, token permissions, and result limit identical between both runs.

### 12.3. Recording Measurements

| Metric | HTTP API | Flight SQL |
|---|---:|---:|
| Connection setup time |  |  |
| Time to first record |  |  |
| Total query/transfer time |  |  |
| Rows received |  |  |
| Response bytes |  |  |
| Client CPU |  |  |
| Client peak memory |  |  |
| Returned data representation | JSON/CSV per API | Arrow schema/record batches |
| Do results match? |  |  |

Never fill in fabricated numbers. Run multiple iterations to distinguish cold connections from connection reuse; note client/server versions, host, TLS, proxy, and network configuration. Flight often excels on large result sets and Arrow-native consumers, while HTTP can be simpler for small results.

### 12.4. Decision Criteria

Adopt Flight SQL only when:

- Server edition/version supports Flight SQL.
- Proxies/networks permit gRPC HTTP/2.
- SDKs/drivers are compatible with the protocol and TLS/auth.
- Arrow output cuts conversion cost or streamlines integration.
- Memory/stream lifecycles are managed and benchmarks meet targets.

If any criterion is unmet, use the product's HTTP API or recommended InfluxDB 3 SDK until Flight infrastructure is ready.

## 13. Exercises and Solutions

### Exercise 1 — InfluxDB 2.x App Wants to Use Flight SQL

An app currently connects to InfluxDB OSS 2.x via `/api/v2/query` and wants to swap in `FlightSQLClient`.

**Solution:** You cannot merely swap client classes. Standard InfluxDB OSS 2.x uses the v2 HTTP API/client libraries; Flight SQL requires a Flight SQL server. While on 2.x, continue using HTTP API/Flux clients. If migrating to InfluxDB 3, verify Flight endpoints, SQL compatibility, and application migration steps.

### Exercise 2 — InfluxQL Needed on InfluxDB 3

A legacy app has InfluxQL queries and wants Arrow results.

**Solution:** Use InfluxDB 3 IOx-specific Flight RPC with ticket `query_type` set to `influxql`, or use an InfluxDB 3 client supporting InfluxQL. Flight SQL clients only execute SQL and cannot send InfluxQL.

### Exercise 3 — SQL Query Returns Millions of Records

A Python app calls `reader.read_all()` and experiences sudden RAM spikes.

**Solution:** Switch to reading sequentially with `read_chunk()`, processing the current record batch and writing/aggregating batch by batch. Reduce selected columns/time ranges or aggregate on the server if raw points are unnecessary.

### Exercise 4 — HTTP API Queries Work, Flight SQL Fails Behind Proxy

An app receives `UNAVAILABLE` or HTTP/2 protocol errors.

**Solution:** Inspect the gRPC route, end-to-end HTTP/2, TLS/SNI, idle timeouts, and the Flight port. Working HTTP APIs do not prove the proxy forwards Flight RPC properly.

### Exercise 5 — Should Every Query Move to Flight?

One dashboard fetches 5 summary metrics and one analytics pipeline reads millions of rows.

**Solution:** The small dashboard can typically stay on the HTTP API for simplicity and broad compatibility. The large analytics pipeline can benefit from Arrow Flight/Flight SQL when supported by server and SDK. Base decisions on benchmarks and integration needs, not protocol buzzwords.

### Self-Check Questions

1. **Is Arrow Flight a database or a format?** Neither; it is an RPC protocol for transporting Arrow data.
2. **Is Flight SQL a SQL engine?** No; it is a SQL protocol over Flight, while the engine belongs to the database.
3. **Does Flight SQL run InfluxQL on InfluxDB 3 Core?** No; Flight SQL uses SQL. IOx-specific Flight RPC supports both SQL and InfluxQL.
4. **Can InfluxDB 2.x OSS connect via Flight by default?** No; use the v2 HTTP API/clients unless a separate product/gateway explicitly exposes Flight.
5. **What do InfluxDB 3 client libraries use Flight for?** SQL/InfluxQL queries; the write path uses HTTP APIs.
6. **What does `FlightInfo` contain?** Result metadata, endpoints, and tickets for the client to fetch streams.
7. **What does `DoGet()` do?** Retrieves an Arrow stream using a ticket.
8. **Why avoid `read_all()` everywhere?** Large result sets can consume excessive RAM.
9. **Which transport does Flight SQL require?** gRPC over HTTP/2; proxies must support HTTP/2.
10. **Is installing `pyarrow` enough to query Flight?** No; a Flight service, the right endpoint, and matching client/auth are required.
11. **Must a Flight SQL server implement every command in the spec?** No; check the subset supported by your product.
12. **Is Flight always faster than HTTP CSV?** No; benchmark identical workloads across query, transfer, CPU, and memory costs.

## 14. Official Documentation

- [Apache Arrow Flight RPC — architecture and RPC methods](https://arrow.apache.org/docs/format/Flight.html).
- [Apache Arrow Flight SQL — SQL protocol, metadata, and query execution](https://arrow.apache.org/docs/format/FlightSql.html).
- [InfluxDB 3 Core — Apache Arrow Flight RPC clients](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/).
- [InfluxDB 3 Core — InfluxDB API client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/).
- [InfluxDB 3 Core — Python Flight client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/python-flight/).
- [InfluxDB 3 Core — Python Flight SQL DBAPI client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/python-flightsql-dbapi/).
- [InfluxDB 3 Core — Go Flight client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/go-flight/).
- [InfluxDB 3 Core — Java Flight SQL package](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/).
- [InfluxDB 3 Enterprise — Arrow Flight RPC and Flight SQL clients](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/flight-sql/).
- [InfluxDB Clustered — Arrow Flight SQL implementation and supported commands](https://docs.influxdata.com/influxdb3/clustered/reference/internals/arrow-flightsql/).

**Key Takeaway:** Arrow is a columnar format; Flight is an RPC protocol transporting Arrow; Flight SQL is an extension for SQL databases. In InfluxDB 3 Core, IOx-specific Flight RPC queries SQL or InfluxQL, while Flight SQL uses SQL only; InfluxDB 3 SDKs use HTTP APIs to write and Flight clients to query. Standard InfluxDB 1.x/2.x continue using their generation's APIs/clients. Adopt Flight only when server, edition, endpoint, HTTP/2, TLS, tokens, and SDKs all align; for large result sets, stream record batches incrementally and benchmark rather than loading everything into RAM.
