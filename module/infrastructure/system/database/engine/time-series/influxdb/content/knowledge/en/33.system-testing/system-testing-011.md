# Automating Compatibility Checks When Upgrading Server or Client

> **Chapter:** System Testing. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson builds automated test suites to verify that applications, client libraries, Telegraf, and APIs continue working properly when upgrading an InfluxDB server or client library. Scope spans InfluxDB 1.x, InfluxDB OSS 2.x, and InfluxDB 3 Core/Enterprise; Cloud services must be tested specifically per product and plan.

Compatibility testing must verify actual runtime behavior across the **server version + client version + API/query language** tuple. Connecting successfully or receiving HTTP 204 does not prove data was stored accurately, queries return expected outputs, or legacy semantics still hold.

## 1. Objectives and Scope

After this lesson, learners can:

1. Build a matrix covering server versions, editions, client libraries, Telegraf, and protocols.
2. Identify the running server via endpoints and HTTP headers.
3. Spin up isolated InfluxDB instances automatically for integration tests.
4. Test write APIs, queries, authentication, timestamp precision, and error handling.
5. Distinguish write compatibility from query compatibility.
6. Detect semantic shifts between v1/v2 TSM engines and InfluxDB 3.
7. Test older client libraries against upgraded servers, and newer clients against older deployed servers.
8. Wire compatibility suites into CI, canaries, and release gates.

**Version and product scope:**

- InfluxDB 1.x: InfluxQL, HTTP `/write` and `/query`, v1 clients.
- InfluxDB OSS 2.x / Cloud TSM: Flux and InfluxQL; `/api/v2/*` APIs; includes v1 compatibility endpoints.
- InfluxDB 3 Core/Enterprise: native v3 APIs, SQL/InfluxQL, and Apache Arrow Flight; includes v1/v2-compatible write APIs plus v1 InfluxQL query API.
- InfluxDB Cloud Serverless, Cloud Dedicated, and managed offerings: do not assume feature parity with OSS Core/Enterprise. Record exact product, region/plan, and exposed APIs in your test matrix.

There is no single table saying “every client works with every server.” Exact capabilities depend on which API a library calls, server version, edition, and query language. Always check documentation for the exact client package and server build.

## 2. Distinguishing Server, Client, and API Compatibility

### 2.1. API Map by Generation

| Server | Writing Data | Querying Data | Primary Languages |
| --- | --- | --- | --- |
| InfluxDB 1.x | `POST /write` | `GET/POST /query` | InfluxQL |
| InfluxDB 1.8+ (when matching compatibility features enabled) | `/write`, `/api/v2/write` | `/query`, `/api/v2/query` depending on config and query support | InfluxQL, Flux |
| InfluxDB OSS 2.x | `POST /api/v2/write`; v1 compatibility `/write` | `/api/v2/query`; v1 compatibility `/query` | Flux, InfluxQL via compatibility endpoint |
| InfluxDB 3 Core/Enterprise | `/api/v3/write_lp`; compatible `/write`, `/api/v2/write` | `/api/v3/query_sql`, `/api/v3/query_influxql`, Flight; v1-compatible `/query` | SQL, InfluxQL |

Critical checkpoint when targeting InfluxDB 3:

- `/write` accepts line protocol via the v1-compatible protocol.
- `/api/v2/write` accepts line protocol via the v2-compatible protocol.
- `/query` supports InfluxQL via the v1-compatible API.
- `/api/v2/query` and v2 client query helpers do not query InfluxDB 3 Core data.
- New queries should use v3 APIs or v3 clients; v3 clients use HTTP APIs for writes and Flight for SQL/InfluxQL queries.

Consequently, a passing “v2 client writes to v3” test must never substitute for a “v2 client queries v3” test. Those are distinct capabilities.

### 2.2. Client Compatibility Matrix

| Client / API Family | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| v1 Client | Uses v1 API; v1 client docs target API 1.7 and note 1.5+ server compatibility | Uses v1 compatibility API where matching endpoints and auth are supported | Can use `/write`; queries InfluxQL via `/query`, subject to feature parity checks |
| v2 Client | Compatible with InfluxDB 1.8+ via v2 compatibility API within supported scope | Uses native `/api/v2/*` | Uses `/api/v2/write` for writes; cannot use `/api/v2/query` to query v3 |
| v3 Client | Not a drop-in replacement for v1 API | Not a drop-in replacement for v2 API | Uses v3 API for writes and Flight for SQL/InfluxQL queries |
| Telegraf v1 | `outputs.influxdb` | `outputs.influxdb_v2` or matching compatible plugin | Can use `outputs.influxdb`/`outputs.influxdb_v2` for legacy workloads; new workloads use `outputs.influxdb_v3` |

“Compatible” in the matrix means a documented communication path exists—not that every library feature behaves identically. For instance, a v1 client may call the compatible write endpoint while a complex InfluxQL query relies on a feature not yet implemented in InfluxDB 3.

### 2.3. Protocol Compatibility Does Not Guarantee Data Compatibility

An API can accept identical line protocol syntax while enforcing different storage rules:

- InfluxDB 3 requires tag columns in a table to stay consistent/immutable.
- A tag and a field cannot share the same name within an InfluxDB 3 table.
- InfluxDB 3 compatibility endpoints `/write` and `/api/v2/write` handle batches all-or-nothing: one invalid line rejects the entire batch.
- Native `/api/v3/write_lp` enables partial writes by default; disable via `accept_partial=false`.
- Accepted timestamp precisions and parameters differ across v1, v2, and v3 endpoints.

Compatibility suites must test these semantics rather than checking HTTP status codes alone.

## 3. Designing the Test Matrix

### 3.1. Dimensions to Lock

Every test run must record at minimum:

| Dimension | Values to Archive |
| --- | --- |
| Server | Product, edition, version, build/revision, image tag/digest |
| Client | Package name, exact version, runtime/language version |
| API | Endpoint, HTTP method, headers, content type |
| Query | InfluxQL, Flux, SQL, or Flight |
| Auth | Token scheme, token permissions, auth enabled/disabled state |
| Telegraf | Version, input/processor/aggregator/output plugins |
| Data | Fixture ID, measurement/table, tag/field schema, precision |
| OS | Image architecture, OS, and runtime |
| Result | Pass/fail, responses, duration, server logs, and artifacts |

Never run release-gate tests against `latest` images. Floating tags can shift between runs and break reproducibility. Use pinned version tags; when stricter reproducibility is needed, pin image digests as well.

### 3.2. Tiering the Matrix by Risk

Not every server × client × OS combination has to run on every pull request. Split into three tiers:

| Tier | Trigger | Scope |
| --- | --- | --- |
| PR smoke | Every pull request | Primary target server, current production client, core APIs, auth, and round trip |
| Compatibility matrix | Nightly or pre-release | Supported server versions, current and candidate clients, relevant Telegraf plugins |
| Upgrade acceptance | Release candidate / canary | Representative data, backup/restore or migration, restarts, query regressions, latency, and rollback |

Base the matrix on vendor-supported version pairs. Never label an untested combination “unsupported” merely because CI has not included it yet.

### 3.3. Bidirectional Upgrade Verification

Isolate the two change axes:

1. **Upgrade server, hold client constant:** verifies deployed clients continue writing, querying, and handling errors.
2. **Upgrade client, hold server constant:** verifies new clients still target the expected endpoints, auth, query languages, and payloads of older servers during staggered rollouts.

Bumping both server and client in a single commit makes root-causing failures difficult. In CI, run both branches independently before testing the combined pair.

## 4. Identifying the Server and Readiness Before Testing

### 4.1. Using `GET /ping` for Product Identification

InfluxDB 1.x and 2.x commonly use port `8086` when self-hosted; InfluxDB 3 Core/Enterprise commonly use port `8181`. Ports are only a first hint, never a substitute for version detection.

~~~bash
# InfluxDB 1.x / 2.x
curl -i http://localhost:8086/ping

# InfluxDB 3 Core / Enterprise
curl -i http://localhost:8181/ping
~~~

Inspect HTTP headers:

| Header | Meaning |
| --- | --- |
| `x-influxdb-version: 1.x` + build `OSS` | InfluxDB OSS 1.x |
| `x-influxdb-version: 1.x` + build `Enterprise` | InfluxDB Enterprise 1.x |
| `x-influxdb-version: 2.x` + build `OSS` | InfluxDB OSS 2.x |
| `x-influxdb-version: 3.x` + build `Core` | InfluxDB 3 Core |
| `x-influxdb-version: 3.x` + build `Enterprise` | InfluxDB 3 Enterprise |

For InfluxDB 3, use **`GET` `/ping`**. `HEAD /ping` returns `404` per current docs; probing health with `HEAD` creates false negatives. InfluxDB 3 returns version, revision, and process ID in the response body alongside version/build headers. Depending on product and authorization config, endpoints may require tokens; fixtures must apply the auth mechanism matching the edition under test.

### 4.2. Distinguishing Liveness and Readiness

- InfluxDB 1.x: `/ping` returns `204` when responsive; `verbose` mode can return `200`.
- InfluxDB OSS 2.x: `/health` returns JSON with `pass`/`fail` status and version; newer versions add `/ready` for readiness checks.
- InfluxDB 3 Core/Enterprise: `/health` checks service health; `/ping` returns version. InfluxDB 3 Cloud may not expose `/health`, so use `/ping` per product documentation.

Never treat an open TCP port as proof the server is ready to accept writes and queries. Test fixtures must wait for readiness, create test databases/buckets and tokens, and only then run contract tests. Do not hard-code a single status code across all generations when endpoint contracts differ.

### 4.3. Recording the Actual Build

Each run should record:

- Output of `influxd version` or `influxdb3 --version` where CLI access exists.
- Headers and JSON body from `/ping`.
- Docker image tag/digest.
- Server startup logs.

Never use SQL `version()` to identify the InfluxDB 3 product version: that function returns the DataFusion query engine version, not the InfluxDB product version.

## 5. Provisioning Isolated Test Environments

### 5.1. Fixture Principles

A good fixture must:

1. Start the server at a pinned version.
2. Bind dynamic ports or loopback-only ports to avoid collisions.
3. Create dedicated test databases/buckets and tokens.
4. Use fixed timestamps for comparable results.
5. Seed data via the exact API used by the real application.
6. Wait until data is queryable before asserting.
7. Collect logs on failure.
8. Stop containers and clean up temporary data afterward.

Never use production databases or production tokens in integration tests. Test tokens must hold minimum required scopes and be minted fresh per environment.

### 5.2. Testcontainers for InfluxDB 1.x and 2.x

Testcontainers for Java provides the InfluxDB module with `InfluxDBContainer` for 1.x and 2.x servers. Example using JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

class InfluxServerCompatibilityIT {
    static final String IMAGE = System.getProperty(
        "influx.image", "influxdb:2.7.12"
    );

    @Test
    void containerStartsWithPinnedServerImage() {
        try (InfluxDBContainer<?> influx = new InfluxDBContainer<>(
                DockerImageName.parse(IMAGE))) {
            influx.start();

            String baseUrl = influx.getUrl();
            String org = influx.getOrganization();
            String bucket = influx.getBucket();

            // Initialize client adapter with URL, org, bucket, and
            // credentials provided by the container fixture.
            // Run write/query contract tests here.
        }
    }
}
~~~

Current dependency documented by Testcontainers:

~~~gradle
testImplementation("org.testcontainers:testcontainers-influxdb:2.0.5")
~~~

Image versions in examples are illustrative. In real CI, substitute server tags supported by your organization and wire them into your matrix. This Testcontainers module currently documents v1.x and v2.x examples; do not assume it wraps InfluxDB 3 out of the box.

### 5.3. Generic Testcontainers or Docker for InfluxDB 3

For InfluxDB 3 Core, use a generic container or Docker Compose with a pinned image version, e.g., `influxdb:3.12.3-core`. Never use floating `3-core` tags in release gates.

~~~bash
docker run --rm --detach \
  --name influxdb3-compat-test \
  --publish 127.0.0.1:18181:8181 \
  influxdb:3.12.3-core \
  influxdb3 serve \
    --node-id compat-test \
    --object-store memory \
    --http-bind 0.0.0.0:8181
~~~

`memory` fits short-lived fixtures needing fast startup; persistence/restore tests must use `file` object store or real object storage matching production. In automated tests, provision an admin token via an offline token file or `/api/v3/configure/token/admin` bootstrap, storing the token in a job secret. Never expose test ports externally.

With `GenericContainer`, wait for port `8181` and poll `GET /ping` with retries; run tests only after token, database, and permission bootstrapping finish. You can use an HTTP wait strategy if endpoints and auth are pre-configured.

## 6. Building Contract Tests for Write APIs

### 6.1. Fixed Line Protocol Fixtures

Example fixture:

~~~text
cpu,host=ci-host,env=test usage_user=12.5,active=true 1700000000000000000
cpu,host=ci-host,env=test usage_user=13.0,active=false 1700000001000000000
~~~

These two points feature:

- Measurement/table `cpu`.
- Tags `host` and `env`.
- Fields `usage_user` and `active`.
- Explicit nanosecond timestamps.

This fixture verifies field types, tag filtering, timestamp ordering, and read-back integrity. Avoid current timestamps in golden test data because results vary across runs.

### 6.2. Testing Each Target Endpoint

Example writing via v2 compatibility API to InfluxDB 3:

~~~bash
curl -i -X POST \
  "http://localhost:8181/api/v2/write?bucket=compat_db&precision=ns" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,host=ci-host usage_user=12.5 1700000000000000000'
~~~

Testing native v3 write:

~~~bash
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=compat_db&precision=nanosecond" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: text/plain" \
  --data-binary 'cpu,host=ci-host usage_user=12.5 1700000000000000000'
~~~

For InfluxDB 1.x, test `/write?db=...&precision=ns`. For InfluxDB 2.x, test `/api/v2/write?bucket=...&precision=ns` with token auth. Do not reuse a single URL or query parameter across all servers.

### 6.3. Timestamp Precision

Test values corresponding to seconds, milliseconds, microseconds, and nanoseconds:

| Endpoint | Common Precision Values |
| --- | --- |
| InfluxDB v1 `/write` | `s`, `ms`, `u/µ`, `ns`, plus `m`, `h` |
| InfluxDB v2 `/api/v2/write` | `s`, `ms`, `us`, `ns` |
| InfluxDB 3 `/api/v3/write_lp` | `second`, `millisecond`, `microsecond`, `nanosecond`, `auto` |
| InfluxDB 3 compatibility `/write` | v1 precisions; no auto-detection |
| InfluxDB 3 compatibility `/api/v2/write` | v2 precisions; no auto-detection |

InfluxDB 3 native writes auto-detect timestamp precision by magnitude by default. Never let tests rely silently on this heuristic: pass explicit precision and assert read-back timestamps. If the application intentionally relies on auto-detection, write dedicated tests covering each magnitude tier and threshold boundary.

### 6.4. Batches, Gzip, and Malformed Data

Test scenarios:

- Single valid point.
- Multiple points in one batch.
- Gzipped payload with `Content-Encoding: gzip`.
- Inconsistent field types.
- Measurement/tag/field escaping.
- Wrong timestamp precision.
- One invalid line embedded inside a valid batch.
- Missing database/bucket or token.

Key distinction on InfluxDB 3:

| Write API | Batch with Invalid Line |
| --- | --- |
| v1-compatible `/write` | Rejects entire batch |
| v2-compatible `/api/v2/write` | Rejects entire batch; `accept_partial` ignored |
| Native `/api/v3/write_lp` | Partial write by default; set `accept_partial=false` to reject whole batch |

Tests must assert both HTTP status and actually persisted data. Under partial writes, HTTP `400` can accompany persisted valid lines; checking status alone misreads outcomes. Under all-or-nothing compatibility endpoints, verify zero lines were stored when one line fails.

### 6.5. Schemas and Point Identity

Add contract tests for:

- Distinct tag sets creating distinct series/point identities.
- Rewriting the same measurement, tag set, and timestamp following engine merge/overwrite rules.
- Tags and fields not sharing identical names within the same InfluxDB 3 table.
- Tag columns in InfluxDB 3 not changing type/role like legacy schema updates.
- Field types remaining consistent across integer, float, string, and boolean.

Never assume duplicate write semantics match between TSM and InfluxDB 3. In InfluxDB 3, duplicate points with the same table, tag set, and timestamp merge field sets; if two writes set the same field, the final retained value is not guaranteed. Under TSM, duplicate field values follow last-write-wins. If the application relies on this behavior, write targeted regression tests per server family.

## 7. Contract Tests for Query APIs and Query Languages

### 7.1. Splitting Query Suites by Language

| Server | Query Suite to Run |
| --- | --- |
| InfluxDB 1.x | InfluxQL via `/query`; Flux only if runtime/feature enabled |
| InfluxDB 2.x | Flux via `/api/v2/query`; InfluxQL via v1 compatibility endpoint if app uses it |
| InfluxDB 3 Core/Enterprise | SQL via `/api/v3/query_sql` or Flight; InfluxQL via `/api/v3/query_influxql`, Flight, or v1-compatible `/query` |

Never run a Flux query suite against InfluxDB 3 Core/Enterprise and call it a server bug: Flux is unsupported in these products. On InfluxDB 3, InfluxQL is being re-architected atop the new storage engine and some features may remain unimplemented. Catalog the exact queries your app runs and verify feature support on the target release.

### 7.2. Query Round Trip

For each written fixture, test:

1. Querying by measurement/table.
2. Filtering by tags and fields.
3. Inclusive/exclusive time range bounds.
4. Aggregations and `GROUP BY`.
5. Sorting by timestamp.
6. Row limits and pagination/chunking if used by clients.
7. Empty results.
8. Malformed queries or unauthorized database access.

SQL example on InfluxDB 3:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=compat_db" \
  --data-urlencode "q=SELECT host, usage_user, time FROM cpu ORDER BY time"
~~~

InfluxQL example via v1-compatible API on InfluxDB 3:

~~~bash
curl --get "http://localhost:8181/query" \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=compat_db" \
  --data-urlencode "q=SELECT mean(usage_user) FROM cpu WHERE time > now() - 1h GROUP BY time(5m), host"
~~~

In native v3 tests, prefer SQL or InfluxQL over v3 APIs. Use `/query` when testing v1 client compatibility.

### 7.3. Compare Normalized Rows, Not Raw JSON

APIs may return JSON series, JSON rows, CSV, or Arrow Flight/Arrow record batches. Build an adapter normalizing results into an internal test model:

~~~text
NormalizedRow {
  measurement_or_table
  tags
  fields
  timestamp_ns
}
~~~

Then compare:

- Row set and row count.
- Timestamps normalized to nanoseconds.
- Tag keys/values.
- Field names, field types, and values.
- Ordering only when the query includes `ORDER BY` or the client contract mandates it.

Never compare raw JSON strings when key ordering, timestamp formatting, or response envelopes differ across APIs.

### 7.4. Testing InfluxQL Feature Limits

Inventory the application's actual queries: selectors, aggregates, `GROUP BY time()`, `fill`, subqueries, regexes, nested queries, retention policies, continuous queries, or specialized functions. Document each query with:

- Query ID and owner.
- Target server family/version.
- Expected output.
- Feature dependencies.
- Query latency baseline.
- Fallback/rewrite if a feature is missing in the new target.

Never let one simple `SELECT *` represent full InfluxQL compatibility.

## 8. Testing Client Libraries and Applications

### 8.1. Building Adapters per API Family

Applications should isolate client creation and read/write calls behind an interface. Example:

~~~java
interface MetricsStore {
    void writeCpu(String host, double usage, Instant time);
    List<CpuSample> queryCpu(Instant start, Instant stop);
}
~~~

Implement dedicated adapters for:

- v1 client + InfluxQL/HTTP.
- v2 client + Flux/HTTP v2 API.
- v3 client + HTTP writes and Flight queries.

Contract tests run the same fixture across each adapter without forcing clients with incompatible APIs to share internal query syntax. The goal is one consistent business contract and identical normalized results.

### 8.2. v1 and v2 Clients Targeting InfluxDB 3

Tests for v1/v2 clients writing to v3 must check:

- Target URL and endpoint path.
- `db`/`bucket` and `precision` query parameters.
- Token scheme or username/password compatibility.
- `Content-Type` and gzip.
- Batch error semantics.
- Read-back verification via v3 APIs.

Never use the v2 client's query API to read back from InfluxDB 3 Core. Read back using v3 SQL/InfluxQL APIs or the Flight client, then compare against the expected fixture. That cleanly isolates and verifies write compatibility.

### 8.3. v3 Clients

v3 clients can use HTTP APIs to write line protocol and Flight to execute SQL/InfluxQL. Tests must verify:

- Flight/gRPC connectivity, TLS, and token handling.
- Batch writers, retries, flushes, and close/shutdown.
- Query timeouts, cancellations, and Arrow result mapping.
- Timestamps, nulls, integer/float values, and returned data types.
- Network interruptions and reconnects.

Do not assume feature parity across client languages; InfluxData docs state functionality varies across libraries and many clients are community-maintained. Inspect the exact package repository and pin versions in lockfiles.

### 8.4. Testing the Telegraf Pipeline

Telegraf provides two common testing modes:

~~~bash
# Gather once, print metrics to stdout.
telegraf --config telegraf.conf --test

# Run full pipeline once, including outputs.
telegraf --config telegraf.conf --once
~~~

`--test` runs inputs, processors, and aggregators without running outputs, so it does not prove InfluxDB connectivity. `--once` runs outputs too and can write real data to the test server. For service inputs needing time to receive events, use `--test-wait` or a dedicated harness so Telegraf does not exit before receiving data.

To inspect payloads before hitting the server, add `outputs.file` writing to stdout or a temp file. Then run the pipeline end-to-end with the InfluxDB output. The matrix should pin both Telegraf version and output plugin (`outputs.influxdb`, `outputs.influxdb_v2`, `outputs.influxdb_v3`).

## 9. Testing Server Upgrades on Existing Data

### 9.1. Do Not Test New Servers Only on Empty Databases

Upgrades can affect how existing metadata, retention, auth, schemas, and historical data are read. Build a representative fixture snapshot:

- Databases/buckets with multiple measurements/tables.
- Both low and high tag cardinality.
- Integer, float, string, and boolean field types.
- Historical and recent timestamps.
- Retention policies or retention periods.
- Tokens/permissions and client configs.
- Queries/rollups actively used by dashboards or apps.

Save the pre-upgrade snapshot, clone it into the test environment, and keep the original read-only for reference.

### 9.2. Upgrade Acceptance Steps

1. Record source version/build and server config.
2. Seed or restore snapshot onto the source server.
3. Run the baseline contract suite and archive results.
4. Upgrade following the vendor-supported upgrade path/version.
5. Verify the new version/build via `/ping`.
6. Run health/readiness checks and verify auth.
7. Re-run the write/query suite with the exact same client version.
8. Compare historical data, timestamps, tags/fields, and query outputs.
9. Check restarts, logs, and recovery time.
10. Run candidate client versions too if client bumps are part of the release.

For v1 → v2, follow InfluxDB's upgrade/migration procedure and verify databases/retention policies map to buckets. For v2 → v3, do not assume an in-place binary upgrade: use the supported migration/restore/import path for v3 and validate data post-migration.

On InfluxDB OSS 2.x, add tests across the `2.9.0` boundary if legacy tokens exist. API token hashing is enabled by default starting in `2.9.0`; old plaintext tokens are hashed on startup and can no longer be extracted from the database file. Back up needed tokens in a secure secret store prior to upgrading, verify token/client auth afterward, and maintain a rotation plan if old tokens are lost.

### 9.3. Testing Rollback

Rollback tests must use a separate data copy or snapshot:

- Determine whether the older server version can reopen the data directory or requires restoring a backup.
- Check backward compatibility of metadata/catalog and storage formats.
- Identify data written after cutover that may be lost on rollback.
- Verify tokens, client configs, and endpoint routing after reverting.
- Never launch an older binary directly against an upgraded data directory unless version documentation explicitly permits it.

One clean restart does not prove rollback safety.

## 10. Negative and Regression Test Suite

| Group | Test Case | Outcome to Verify |
| --- | --- | --- |
| Authentication | Missing, invalid, expired token | `401`/`403` or API-defined auth error |
| Authorization | Read-only token calling write | Rejected, zero new points |
| Request | Wrong `Content-Type`, empty payload | Clear error, no unintended writes |
| Line protocol | Bad escaping, field type conflict | Batch/line handling matches endpoint |
| Precision | Nanosecond timestamps declared as `s` | Assertions detect timestamp shift |
| Batch | One bad line inside batch | All-or-nothing or partial write per endpoint |
| v3 Schema | Same-named tag/field or changing tag role | Server rejects/enforces schema per contract |
| Query | Flux sent to v3 Core | Flagged as unsupported, not data loss |
| Query | InfluxQL using unimplemented v3 feature | Error classified and tied to query ID |
| Network | Connection drop mid-batch write | Client retry creates no unintended duplicates |
| Restart | Restart server after write | Durability-acknowledged data remains readable |
| Client lifecycle | Writer not flushed/closed | Test catches dropped unflushed batch |

Every negative test must check side effects. For example, an invalid request returning `400` yet persisting valid lines can be intentional native v3 partial-write behavior; never conclude “zero data written” solely from the status code.

## 11. Pytest Example for Compatibility APIs

The example below illustrates a v2-compatible write on InfluxDB 3 read back via the v3 SQL API. In CI, `INFLUX_URL`, `INFLUX_TOKEN`, and database must come from an isolated container fixture:

~~~python
import os
import requests

BASE = os.environ["INFLUX_URL"].rstrip("/")
TOKEN = os.environ["INFLUX_TOKEN"]
DB = os.environ["INFLUX_DATABASE"]

def test_v2_compatible_write_is_queryable_with_v3_sql():
    line = "cpu,host=ci-host usage_user=12.5 1700000000000000000"

    write = requests.post(
        f"{BASE}/api/v2/write",
        params={"bucket": DB, "precision": "ns"},
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "text/plain; charset=utf-8",
        },
        data=line,
        timeout=10,
    )
    assert write.status_code == 204, write.text

    query = requests.get(
        f"{BASE}/api/v3/query_sql",
        params={
            "db": DB,
            "q": (
                "SELECT host, usage_user, time FROM cpu "
                "WHERE host = 'ci-host' "
                "AND time >= '2023-11-14T22:13:20Z' "
                "AND time < '2023-11-14T22:13:21Z'"
            ),
        },
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/json",
        },
        timeout=10,
    )
    assert query.status_code == 200, query.text
    payload = query.json()
    series = payload["results"][0]["series"][0]
    columns = series["columns"]
    row = series["values"][0]
    assert row[columns.index("host")] == "ci-host"
    assert abs(row[columns.index("usage_user")] - 12.5) < 1e-9
    assert row[columns.index("time")].startswith("2023-11-14T22:13:20")
~~~

In a full test suite, add adapters reading JSON/CSV/Arrow per API and assert each column; this snippet focuses on the boundary between v2 write compatibility and v3 queries. Anchor fixture timestamps in UTC and verify timestamps normalized to nanoseconds.

## 12. CI Organization and Release Gates

### 12.1. Pipeline Structure

~~~mermaid
flowchart TD
    A[Pull request] --> B[Build client and lock dependencies]
    B --> C[Start pinned InfluxDB image]
    C --> D[Wait for readiness and identify build]
    D --> E[Create test database and token]
    E --> F[Run API and client contract tests]
    F --> G[Run Telegraf pipeline test]
    G --> H[Compare normalized query results]
    H --> I{All required checks pass?}
    I -->|No| J[Publish logs and fail gate]
    I -->|Yes| K[Store compatibility report]
    K --> L[Nightly full matrix / upgrade acceptance]
~~~

### 12.2. PR Gate

At minimum, PR gates should:

- Boot the pinned target server version.
- Verify version/build and readiness.
- Write fixtures via the app's primary client.
- Query and compare normalized results.
- Verify auth and at least one invalid payload case.
- Validate Telegraf configs when input/output plugins change.

### 12.3. Nightly Matrix

Nightly runs should cover supported server versions, current production clients, candidate clients, and matching Telegraf versions. Add combinations only with explicit compatibility justification; avoid bloated matrices disconnected from real deployments.

### 12.4. Release Gate

Before releasing a server or client:

- Zero regressions across critical query IDs.
- Zero unexpected timestamp or schema shifts.
- Zero loss of durability-acknowledged data.
- Auth and least-privilege checks pass.
- Retries produce no unintended business duplicates.
- Report documents exact server version/build and client packages.
- Verified canary and rollback plans are in place.

### 12.5. Artifacts on Test Failure

Archive these artifacts:

- Test reports and logs per server/client pair.
- Server version/build/revision and image digest.
- Client dependency lockfile.
- Sanitized request/response metadata.
- Server logs and Telegraf logs.
- Fixture ID, query ID, and normalized diffs.
- Test duration and runtime environment.

Mask tokens, passwords, private endpoints, and sensitive data before archiving artifacts. Never log raw `Authorization` headers.

## 13. Troubleshooting Compatibility Suites

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Container started yet tests get connection refused | Waited only for process/port, not API readiness | Wait/retry against `/ping` |
| Misidentified server version | Inferred from port or image name | Read `x-influxdb-version`, `x-influxdb-build`, and revision |
| v2 client writes succeed while queries fail on v3 | v3 supports v2-compatible writes, not `/api/v2/query` | Query via v3 client/API |
| v1 query on v3 fails on legacy function | InfluxQL feature not yet implemented on new engine | Check feature support and rewrite query |
| Timestamps off by 1,000× or 1,000,000× | Wrong `precision` parameter | Pass precision explicitly and assert nanoseconds |
| Invalid batch still writes some points | Default native v3 partial writes | Assert rejected lines and stored valid lines; pass `accept_partial=false` for all-or-nothing |
| Entire batch rejected on v2 compatibility endpoint | One bad line invalidates the whole batch | Fix payload or use native v3 endpoint if partial writes are desired |
| Client times out yet data appears | Response dropped after commit; client retried | Design idempotent retries and check point identity |
| `telegraf --test` writes nothing to InfluxDB | `--test` skips output plugins | Use `--once` against test server or end-to-end harness |
| Testcontainers v3 fails to start | Specialized module lacks v3 support or command differs | Use `GenericContainer`/Compose with proper v3 serve command |
| Passes locally, fails in CI | Floating image tags, architecture, or runtime drift | Pin image digest, OS/runtime, and client lockfile |

## 14. Lab: Automating an Upgrade Verification Cycle

### Step 1. Pick Version Pairs

Select a current server version and a candidate; hold the production client version fixed. Record product/edition and image digests.

### Step 2. Boot Fixtures

Use Testcontainers for InfluxDB 1.x/2.x or `GenericContainer`/Docker Compose for InfluxDB 3. Wait for readiness, create dedicated databases/buckets and tokens.

### Step 3. Seed Canonical Data

Write a CPU fixture with fixed `ns` timestamps, two hosts, two field types, and one boundary-value point. Save the fixture ID.

### Step 4. Run Client Contract Suite

Run write, query, auth, batch, precision, and invalid-payload tests through the production client. Save normalized outputs.

### Step 5. Run Candidate Client

Bump only the client library version while keeping server and fixture constant. Compare outputs, errors, and latencies.

### Step 6. Upgrade Server on a Separate Snapshot

Restore the fixture/snapshot onto the candidate server following the supported upgrade path. Re-run the contract suite and query regressions.

### Step 7. Test Telegraf

Run `telegraf --test` to inspect metric outputs, then `telegraf --once` to confirm the output plugin writes to the test server. Query back via the target server's native API.

### Step 8. Generate Release Report

Document tested server/client pairs, APIs/query languages, pass/fail outcomes, feature exceptions, schema/timestamp diffs, and rollback readiness.

**Lab completion criteria:**

- Server/client version and endpoint matrix documented.
- Explicit-timestamp reproducible fixtures defined.
- Write/read round-trip tests per active API family.
- Negative tests for auth, malformed payloads, and unsupported queries.
- Both `telegraf --test` and `--once` verified.
- Comparison report between current and candidate clients.
- Upgrade results executed on an isolated snapshot.
- Logs, version/build, and image digests archived for reproduction.

## 15. Pre-Upgrade Checklist

- [ ] Identified exact server product, edition, version, and build.
- [ ] Pinned server image tag/digest and client package versions.
- [ ] Listed every API endpoint the application actually invokes.
- [ ] Identified query languages and critical query catalog.
- [ ] Separated write compatibility from query compatibility.
- [ ] Verified v1/v2/v3 clients against their exact endpoints.
- [ ] Checked Telegraf version and output plugins.
- [ ] Built fixtures with fixed timestamps and field types.
- [ ] Tested precision, escaping, gzip, and batch semantics.
- [ ] Tested auth, authorization, and token scopes.
- [ ] Tested tag/field schemas and duplicate point semantics.
- [ ] Ran query regressions and compared normalized outputs.
- [ ] Verified readiness, restarts, and persistence.
- [ ] Ran migration/upgrade against an isolated snapshot.
- [ ] Tested rollback and cutover-window data handling.
- [ ] Archived test reports, logs, and image digests.
- [ ] Defined canary gates and obtained owner sign-off.

## 16. Self-Assessment Questions

1. **Why is HTTP 204 insufficient proof of compatibility?** Because data must be read back to verify schema, timestamps, field values, and query behavior.
2. **Where does InfluxDB 3 support v2 clients?** It supports v2-compatible `/api/v2/write`, not `/api/v2/query` for querying v3 Core.
3. **What does the v3 client use to query?** Flight for SQL/InfluxQL; v3 HTTP APIs also provide query endpoints.
4. **Why use `GET /ping` when detecting v3?** The endpoint returns version/build; `HEAD /ping` returns `404`.
5. **What is the key batch difference between compatibility APIs and native v3 writes?** Compatibility `/write` and `/api/v2/write` are all-or-nothing; `/api/v3/write_lp` defaults to partial writes.
6. **Why pin image tags?** To keep tests reproducible and prevent silent server changes between runs.
7. **Does `telegraf --test` verify InfluxDB output?** No; it skips output plugins. Use `--once` for full pipeline runs.
8. **Why normalize query results?** JSON, CSV, and Arrow serialize differently yet must compare identical business rows.
9. **Should server and client be upgraded together in diagnostic tests?** No; isolate changes to pinpoint the source of any regression.
10. **Why run upgrade tests on snapshots?** To surface bugs that appear only with existing data, metadata, and auth state.

## 17. Official References

- [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/): version detection via `/ping`, headers, product, and port.
- [InfluxDB 3 — Migrate from InfluxDB v1 or v2](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/): API compatibility when migrating v1/v2 workloads to v3.
- [InfluxDB 3 — Compatibility APIs and client libraries](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): `/write`, `/api/v2/write`, auth, and compatibility semantics.
- [InfluxDB 3 — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): timestamp precision, partial writes, and write endpoints.
- [InfluxDB 3 — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, timestamps, and line protocol schema.
- [InfluxDB 3 — API client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/): v1/v2/v3 clients and Flight.
- [InfluxDB 3 — v2 client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/): `/api/v2/query` limitations on InfluxDB 3.
- [InfluxDB 3 — v1 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/): InfluxQL compatibility and feature support.
- [InfluxDB 3 Core — Setup](https://docs.influxdata.com/influxdb3/core/get-started/setup/): Docker, port binding, and test environments.
- [InfluxDB 3 Core — Create admin token](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/create/): bootstrapping tokens for tests.
- [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/): health, metrics, and ping endpoints.
- [InfluxDB OSS 1.x — System information](https://docs.influxdata.com/influxdb/v1/api/system-information/): `/ping`, `/health`, and server status.
- [InfluxDB OSS 2.x — HTTP API](https://docs.influxdata.com/influxdb/v2/api/): endpoints, authentication, and API specs.
- [InfluxDB OSS 2.x — Token hashing](https://docs.influxdata.com/influxdb/v2/admin/tokens/): default token hashing from 2.9.0 and upgrade notes.
- [Testcontainers for Java — InfluxDB module](https://java.testcontainers.org/modules/databases/influxdb/): fixture containers for InfluxDB 1.x and 2.x.
- [Telegraf — Commands and flags](https://docs.influxdata.com/telegraf/v1/commands/): `--test`, `--once`, `--test-wait`, and plugin filters.
- [Telegraf — Troubleshoot](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): verifying configs, inputs, and output pipelines.

**Key Takeaway:** Compatibility tests must bind to an exact server/client pair and an exact API/query language. InfluxDB 3 accepts writes from v1/v2 clients, but that does not make the v2 query API work on v3. Pin versions, identify servers via `/ping`, write fixed-timestamp fixtures, inspect both batch and error side effects, compare normalized outputs, and run upgrade tests on isolated snapshots before opening release gates.
