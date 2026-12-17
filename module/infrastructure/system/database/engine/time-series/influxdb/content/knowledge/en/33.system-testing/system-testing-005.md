# Integration Testing with a Pinned InfluxDB Version

> **Chapter:** System Testing. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides building integration tests running against the exact InfluxDB version the application is expected to deploy. Focus areas include pinning images by patch release, verifying actual server versions, launching dedicated test instances, creating deterministic data, verifying writes/queries/auth/schemas, and making results reproducible across developer workstations and CI.

A test only proves the contract against the database version it actually runs on. If CI uses floating tags, a test running InfluxDB 2.x today may silently switch to InfluxDB 3 Core tomorrow. Version pinning is therefore part of test design, not an incidental Docker detail.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish unit tests, integration tests, component tests, and system tests backed by real InfluxDB.
2. Select the right InfluxDB product and version to test.
3. Pin Docker images by patch tag and digest, alongside pinning client/driver/Testcontainers versions.
4. Launch InfluxDB 1.x, 2.x, and 3 Core using Docker Compose or Testcontainers.
5. Wait for readiness on each generation's exact endpoint rather than merely waiting for the container to run.
6. Verify the actual server version/build during test setup.
7. Provision dedicated databases, retention policies, organizations, buckets, and tokens for tests.
8. Load line protocol fixtures with deterministic timestamps and precision.
9. Verify writes, queries, types, tags, fields, time ranges, auth, and retention.
10. Handle differences between InfluxQL, Flux, and SQL in test contracts.
11. Isolate data across test cases, test classes, and CI jobs.
12. Design compatibility matrices covering current patches and planned upgrade candidates.
13. Collect logs, request/response records, and version metadata on test failure.
14. Avoid flaky failures caused by clocks, startup races, shared buckets, retries, and leftover data.

## 2. What Does Integration Testing Mean for InfluxDB?

### 2.1. Unit Tests Do Not Replace a Real Database

Unit tests are well suited to checking:
- Logic constructing measurements, tags, and fields.
- Unit conversion rules.
- Line protocol generation and character escaping.
- Mapping domain objects to points.
- Selecting buckets/databases by tenant or environment.
- Building queries from parameters.

These tests can mock clients or use fake repositories. They run fast, but cannot verify InfluxDB's parser, API, auth, type validation, retention, or query engine behavior.

### 2.2. Integration Tests Use a Real Server

Integration tests start a real InfluxDB instance, connect using the same client library or HTTP API as the application, and verify the persistence-layer contract.

Example:
1. The application receives a sensor reading.
2. The repository creates a point with measurement, tags, fields, and timestamp.
3. The client writes the point to InfluxDB.
4. The query service reads the data back.
5. The test verifies timestamp, tags, field types, and values.
6. The test checks error handling for under-privileged tokens or invalid schemas.

Testcontainers or Docker Compose provides isolated databases with known versions, independent of any database already running on a developer's machine. Testcontainers describes this benefit as instances starting from a known clean state without pollution from prior runs. https://java.testcontainers.org/modules/databases/

### 2.3. System Tests Verify Multiple Components

System tests wire multiple components together simultaneously, such as:
- Application API.
- Telegraf or collector.
- InfluxDB.
- Message broker or MQTT.
- Dashboard/query service.
- Alert worker.

At this level, you verify the end-to-end data flow from source to storage and querying. Do not turn every test into a full system test; only flows with significant integration risk need full-stack execution.

### 2.4. Distinguishing Version Tests from Migration Tests

- **Version-pinned integration test:** verifies the application works properly against a chosen patch version.
- **Compatibility test:** verifies the application works across multiple supported versions.
- **Upgrade regression test:** compares behavior between the current version and a candidate version.
- **Migration test:** verifies data/configuration after moving from another generation or engine.

A test suite passing on InfluxDB 2.x does not automatically prove compatibility with InfluxDB 3 Core. Data models, query languages, APIs, and auth can differ.

## 3. Locking the Version Contract Before Writing Tests

### 3.1. Identify the Exact Product

Record explicitly in the test plan:
- InfluxDB OSS 1.x or Enterprise 1.x.
- InfluxDB OSS 2.x or Cloud TSM.
- InfluxDB 3 Core, Enterprise, Clustered, Cloud Serverless, or Cloud Dedicated.
- Exact patch version.
- Storage engine, if the edition supports multiple options.
- Client libraries, plugins, and protocols used by the application.

Do not simply write “InfluxDB 2” or “InfluxDB 3.” Editions within the same major version can differ in APIs, auth, storage, retention, and operational behavior.

### 3.2. Choose a Fixed Patch Version

Examples of patch images in current InfluxData documentation:

| Generation | Example Pinned Image Tag | Default Port |
| --- | --- | ---: |
| InfluxDB 1 OSS | `influxdb:1.13.2` | 8086 |
| InfluxDB OSS 2 | `influxdb:2.7.12` | 8086 |
| InfluxDB 3 Core | `influxdb:3.12.3-core` | 8181 |

These are examples of image pinning; in production tests, substitute the exact patch version approved by operations. v1 Docker docs illustrate image `1.13.2`; OSS v2 version identification docs illustrate `2.7.12`; Core installation docs illustrate patch tag `3.12.3-core`. https://docs.influxdata.com/influxdb/v1/introduction/install/docker/ https://docs.influxdata.com/platform/identify-version/ https://docs.influxdata.com/influxdb3/core/install/

### 3.3. Avoid Floating Tags

Avoid these tags in integration tests requiring reproducibility:

- `latest`: can jump across major generations.
- `influxdb:2`: pins major version but not patch.
- `influxdb:3-core`: pins product line but not patch.
- `influxdb:2.7`: can pick up new patches within the minor series.

Starting 2026-09-15, the InfluxDB Docker `latest` tag switches to InfluxDB 3 Core. A pipeline previously running InfluxDB 1.x or 2.x could silently switch products if it keeps using `latest`. https://docs.influxdata.com/influxdb/v2/tags/upgrade/

### 3.4. Pin Digests for Image-Level Reproducibility

Patch tags are human-readable, while digests identify the exact pulled image manifest/content. For pipelines requiring high reproducibility:
1. Pull the chosen patch tag.
2. Extract the `RepoDigest` from registry/image metadata.
3. Record the digest in CI lockfiles/configs.
4. Review the digest during intentional patch upgrades.
5. Keep the version label so readers know which release the digest represents.

Example fetching the digest after pulling:

~~~bash
docker pull influxdb:2.7.12

docker image inspect \
  --format='{{index .RepoDigests 0}}' \
  influxdb:2.7.12
~~~

Never copy a digest from an online example without verifying it against your registry. Digests also depend on platform/manifest; confirm CI uses the expected CPU architecture.

### 3.5. Pin Both Clients and Test Frameworks

The server version is only part of the test environment. Also pin:
- InfluxDB client libraries.
- Testcontainers and corresponding modules.
- JUnit/test frameworks.
- Docker Compose version if the pipeline depends on Compose features.
- Telegraf image if testing collector flows.
- Test runner runtime/JDK, Go, Python, or Node versions.

A new client version can change retries, serialization, default precision, or query APIs even when the server image is unchanged. When tests fail, you need both exact server and client versions.

## 4. Choosing a Tool to Launch the Database

### 4.1. Docker Compose

Compose fits best when:
- You need to run the app, Telegraf, or a broker alongside InfluxDB.
- You want readable topology kept in the repository.
- Developers need a single command to spin up the stack.
- You want to mirror CI or staging environments closely.

Example InfluxDB OSS 2 service with a pinned patch tag:

~~~yaml
services:
  influxdb:
    image: influxdb:2.7.12
    ports:
      - "127.0.0.1:18086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME: it-user
      DOCKER_INFLUXDB_INIT_PASSWORD: it-password-only
      DOCKER_INFLUXDB_INIT_ORG: it-org
      DOCKER_INFLUXDB_INIT_BUCKET: it-bucket
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN: it-token-for-tests
    volumes:
      - influx-it-data:/var/lib/influxdb2
      - influx-it-config:/etc/influxdb2

volumes:
  influx-it-data:
  influx-it-config:
~~~

This example uses volumes for convenient repeated local runs. For CI jobs needing completely fresh data, use job-scoped volumes or remove the job's stack/volumes afterward. Never share volumes between parallel jobs.

InfluxDB OSS v2 docs describe `DOCKER_INFLUXDB_INIT_MODE=setup` along with username, password, org, bucket, and token variables for initializing the Docker instance. https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/

### 4.2. Testcontainers

Testcontainers fits automated test suites well because tests programmatically start containers, wait for readiness, read mapped ports, and stop containers on completion.

The Testcontainers Java InfluxDB module currently documents `InfluxDBContainer` for InfluxDB 1.x and 2.x. The documentation does not list InfluxDB 3 Core in this module; for v3 Core, use `GenericContainer` and configure commands and readiness checks yourself. https://java.testcontainers.org/modules/databases/influxdb/

### 4.3. Choosing Container Lifecycle

| Lifecycle | When to Use | Pros | Risks |
| --- | --- | --- | --- |
| Container per test | Schema/auth tests with distinct state | High isolation | Slow, resource-heavy |
| Container per test class | Multiple tests sharing setup | Balances speed and isolation | Must isolate namespaces per test |
| Container per test suite | Small suite, shared fixtures | Minimal startup overhead | Data pollution if cleanup fails |
| Shared Compose services | Multi-service system tests | Mirrors topology | Must manage volumes, ports, startup order |

Do not share a mutable bucket/database across concurrent tests without explicit namespacing and cleanup.

## 5. Readiness: Wait for the Server to Be Ready, Not Just Running

### 5.1. Endpoints by Generation

| Product | Readiness Endpoint | Result / Meaning |
| --- | --- | --- |
| InfluxDB 1.x | `GET /ping` | 204 No Content by default; headers contain version |
| InfluxDB OSS 2.x | `GET /health` | JSON with status, checks, and version; 200 healthy, 503 unhealthy |
| InfluxDB 3 Core | `GET /health` | 200 if service is running; requires token by default |
| InfluxDB 3 Core | `GET /ping` | Returns version/build/revision; requires token by default |

InfluxDB 1.x `/ping` returns 204 by default; v2 `/health` returns health status; v3 Core `/health` requires authentication by default and `/ping` must use `GET`, as `HEAD` returns 404. https://docs.influxdata.com/influxdb/v1/api/system-information/ https://docs.influxdata.com/influxdb/v2/api/health/ https://docs.influxdata.com/influxdb3/core/api/server-information/

### 5.2. Do Not Share One Health Check Across All Versions

Common mistakes:
- Polling `/health` on InfluxDB 1.x.
- Expecting `/ping` to return 200 on InfluxDB 1.x in default mode.
- Calling v3 `/ping` without a token and treating 401 as server-not-started.
- Using `HEAD /ping` for InfluxDB 3 Core.

Health checks must know which image is running. If calling an authenticated endpoint, supply a test token or query an explicitly configured unauthenticated endpoint in the test environment.

### 5.3. Verify Version After Readiness

Do not trust the image tag alone. Once healthy, inspect the server-reported version:
- v1: `GET /ping`, inspect `X-Influxdb-Version`.
- v2: `GET /health`, inspect the `version` field; optionally also check `/ping`.
- v3 Core/Enterprise: `GET /ping`, inspect `x-influxdb-version`, `x-influxdb-build`, and JSON `version`, `revision`.

InfluxData also recommends `/ping` for product/build identification. SQL `version()` in InfluxDB 3 returns the DataFusion query engine version, not the InfluxDB product version. https://docs.influxdata.com/platform/identify-version/

## 6. Launching InfluxDB 1.x in Integration Tests

### 6.1. Using the Testcontainers Java Module

Add the module dependency in test scope:

~~~xml
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>testcontainers-influxdb</artifactId>
  <version>2.0.5</version>
  <scope>test</scope>
</dependency>
~~~

This module does not bundle an InfluxDB Java client; declare the matching driver/client separately and pin its version too.

Example launching a 1.x image:

~~~java
DockerImageName image =
    DockerImageName.parse("influxdb:1.13.2");

InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(image)
        .withDatabase("it_metrics")
        .withUsername("it_user")
        .withPassword("it_password");

influx.start();

String baseUrl = influx.getUrl();
~~~

The Testcontainers module exposes database, username, and password setup for InfluxDB 1.x. When verifying real auth behavior, keep auth enabled and use the container-configured credentials. https://java.testcontainers.org/modules/databases/influxdb/

### 6.2. Health Check and Version Assertion

Example request from a test runner:

~~~bash
curl -i http://localhost:8086/ping
~~~

With Testcontainers, use the host and mapped port returned by the container rather than hard-coding `localhost:8086`. Accept 204 under default v1 behavior and read the version header. If `verbose=true` is enabled, the endpoint returns 200; tests must align with the configured health check mode.

### 6.3. Seeding Data and Querying with InfluxQL

Create the database if the image has not initialized it automatically:

~~~bash
curl --request POST \
  "http://localhost:8086/query" \
  --data-urlencode "q=CREATE DATABASE it_metrics"
~~~

Write a line protocol fixture with fixed timestamps:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=it_metrics&precision=ns" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

Query back:

~~~bash
curl --get \
  "http://localhost:8086/query" \
  --data-urlencode "db=it_metrics" \
  --data-urlencode "q=SELECT \"value\",\"quality\" FROM \"temperature\" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z'"
~~~

Assert:
- Measurement matches.
- `site` and `sensor` tags match.
- `value` field is float.
- `quality` field is integer.
- Timestamp matches fixture.
- Query returns only records within the time window.

When auth is enabled, pass credentials via the active auth scheme; never disable auth inside tests meant to verify permissions.

## 7. Launching InfluxDB OSS 2.x in Integration Tests

### 7.1. Using the Testcontainers Java Module

Example with pinned patch image `2.7.12`:

~~~java
DockerImageName image =
    DockerImageName.parse("influxdb:2.7.12");

InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(image)
        .withUsername("it_user")
        .withPassword("it_password")
        .withOrganization("it_org")
        .withBucket("it_bucket")
        .withAdminToken("it_token_for_tests");

influx.start();

String baseUrl = influx.getUrl();
~~~

The module API sets username, password, organization, bucket, and admin token. Verify actual setup values after startup and never put production tokens into tests. https://java.testcontainers.org/modules/databases/influxdb/

### 7.2. Health and Version

InfluxDB OSS 2.x exposes:

~~~bash
curl --request GET \
  "http://localhost:8086/health" \
  --header "Authorization: Token it_token_for_tests"
~~~

The health response includes `status`, `checks`, `message`, `version`, and `commit` depending on caller permissions. Under hardening/auth modes, bodies may be redacted for callers lacking operator permissions. Version tests should use an appropriately scoped token. https://docs.influxdata.com/influxdb/v2/api/health/

### 7.3. Writing Data via the v2 Write API

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=it_org&bucket=it_bucket&precision=ns" \
  --header "Authorization: Token it_token_for_tests" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

`/api/v2/write` takes `org`, `bucket`, `precision`, and a token; default precision is nanoseconds if omitted. In tests, always pass precision explicitly so fixtures do not depend on defaults. https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/

### 7.4. Querying with Flux

Example query over the same time window:

~~~flux
from(bucket: "it_bucket")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "value")
    |> filter(fn: (r) => r.site == "plant-01")
    |> sort(columns: ["_time"])
~~~

Assert row count, `_time`, `_value`, `_field`, and tags. Flux `range()` uses inclusive start and exclusive stop; fixed boundaries prevent tests from depending on current wall-clock time.

### 7.5. Creating a Separate Bucket per Test

By default, Testcontainers may create a bucket with infinite retention. To prevent stale test data:
- Create a dedicated bucket per test case when testing distinct retention or schemas.
- Or create a bucket per test class with unique measurement prefixes.
- Clean up data after tests using the appropriate API/CLI.
- Never share one bucket across parallel CI jobs.

Infinite retention is convenient for historical fixed-timestamp fixtures, but requires cleanup or ephemeral containers to prevent accumulation.

## 8. Launching InfluxDB 3 Core in Integration Tests

### 8.1. Do Not Assume the Java InfluxDBContainer Module Supports v3

Testcontainers Java's InfluxDB module currently documents v1.x and v2.x examples. For InfluxDB 3 Core, use `GenericContainer` or Docker Compose and configure explicitly:
- Patch image tag.
- `influxdb3 serve` command.
- Node ID.
- Object store.
- Auth mode.
- Exposed port.
- Readiness strategy.

Do not pass a v3 image into `InfluxDBContainer` assuming the module configures v3 CLI flags, tokens, and endpoints properly.

### 8.2. GenericContainer for Auth-Free Semantic Tests

The example below uses an in-memory object store so data disappears when the container stops. `--without-auth` is suitable only for isolated test containers, never exposed on untrusted networks:

~~~java
@Testcontainers
class InfluxDB3CoreIT {

    @Container
    static final GenericContainer<?> influx =
        new GenericContainer<>(
            DockerImageName.parse("influxdb:3.12.3-core")
        )
        .withExposedPorts(8181)
        .withCommand(
            "influxdb3", "serve",
            "--node-id", "it-node",
            "--object-store", "memory",
            "--without-auth"
        )
        .waitingFor(
            Wait.forHttp("/ping")
                .forStatusCode(200)
        );

    @Test
    void startsPinnedCoreVersion() {
        String host = influx.getHost();
        Integer port = influx.getMappedPort(8181);

        // GET /ping, assert x-influxdb-version and x-influxdb-build.
        // Create database, write line protocol, query SQL and assert.
    }
}
~~~

`--object-store memory` keeps data in RAM and does not persist across shutdowns; suitable for fast tests, unsuitable for restart/recovery tests. `--without-auth` disables authentication for all server actions, so never use this container to assert production auth/token behavior. InfluxData describes the memory object store as a testing/development option. https://docs.influxdata.com/influxdb3/core/get-started/setup/ https://docs.influxdata.com/influxdb3/core/reference/config-options/

### 8.3. Checking Core Version/Build

Once ready:

~~~bash
curl --request GET \
  "http://localhost:8181/ping"
~~~

Assert:
- HTTP status 200.
- `x-influxdb-version` header matches exact patch version.
- `x-influxdb-build` header is `Core`.
- JSON body contains `version` and `revision`.

InfluxDB 3 requires `GET` for `/ping`; `HEAD` returns 404. When auth is enabled by default, the request needs a token with ping permission. https://docs.influxdata.com/influxdb3/core/api/server-information/

### 8.4. Creating a Database and Writing Fixtures

Create the database via CLI inside the container:

~~~bash
influxdb3 create database itdb
~~~

With Testcontainers, `execInContainer` can run this after startup and assert exit code 0.

Write fixtures via the v3 write API:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=itdb&precision=nanosecond&accept_partial=false" \
  --header "Content-Type: text/plain" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000'
~~~

Set `accept_partial=false` so tests verify whole-batch outcomes: if one line is invalid, no partial batch is written. The v3 `write_lp` API defaults to `accept_partial=true`, meaning valid lines may persist even when the response reports partial errors. Tests should pin this behavior to avoid false assertions. https://docs.influxdata.com/influxdb3/core/api/write-data/

### 8.5. Querying with SQL

Example SQL query over HTTP:

~~~bash
curl --get \
  "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=itdb" \
  --data-urlencode "q=SELECT time, site, sensor, value FROM temperature WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' ORDER BY time"
~~~

Assert row count, column names, types, timestamps, and values. If the app uses InfluxQL instead of SQL, run contract tests against the exact endpoint/query language used by the app. InfluxDB 3 Core supports SQL and InfluxQL over its HTTP API. https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/

### 8.6. Testing Auth Separately

To test auth, run Core with a preconfigured admin token file or provision tokens after startup:
- Generate random test tokens, never real ones.
- Grant least privilege for the test database.
- Send requests without a token and assert 401.
- Send under-privileged tokens and assert 403 where the endpoint returns it.
- Send properly scoped tokens and assert writes/queries succeed.
- Never enable `--without-auth` in auth suites.

InfluxDB 3 Core supports offline admin token files via `--admin-token-file`, ideal for automated deployment/CI. Protect token files; never commit secrets to repositories. https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/

## 9. Designing Deterministic and Repeatable Fixtures

### 9.1. Do Not Use Current Time in Fixtures

If tests write points without timestamps, InfluxDB uses the server's current time, making tests dependent on clocks, timezones, and execution order. Use fixed timestamps:

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000
temperature,site=plant-01,sensor=s-002 value=25.1,quality=1i 1735689660000000000
temperature,site=plant-02,sensor=s-003 value=19.8,quality=0i 1735689720000000000
~~~

These timestamps correspond to a fixed interval; tests query the UTC window containing the points. Clock synchronization remains necessary when testing flows receiving timestamps from real systems.

### 9.2. Keep Fixtures Small Yet Meaningful

A good fixture includes:
- Multiple tag sets to verify filtering/grouping.
- Multiple timestamps to verify ordering and time ranges.
- Float, integer, boolean, and string fields if used by the application.
- A measurement with no records in one window to test empty results.
- A sample whose tag value contains characters requiring escaping if the application handles them.

Do not load millions of points into standard integration tests. Large datasets belong in separate performance/load tests.

### 9.3. Precision Must Be Consistent

Line protocol uses Unix timestamps; write APIs accept explicit precision. If the fixture uses nanoseconds, set `precision=ns` or `precision=nanosecond` per the API. If testing milliseconds, supply millisecond timestamps and matching precision.

InfluxDB 3 has distinct precision tables for v1, v2, and v3 APIs:
- v1 `/write`: `s`, `ms`, `u/µ`, `ns`, plus `m`, `h`.
- v2 `/api/v2/write`: `s`, `ms`, `us`, `ns`.
- v3 `/api/v3/write_lp`: `second`, `millisecond`, `microsecond`, `nanosecond`, and `auto`.

Never send nanosecond timestamps while declaring seconds; tests must catch this time-shift bug. https://docs.influxdata.com/influxdb3/core/api/write-data/

### 9.4. Point Identity and Duplicates

Points are identified by measurement, tag set, and timestamp; rewriting the same key may merge or overwrite fields depending on engine semantics. Therefore:
- Do not rerun fixtures with different field values under the same key unless explicitly testing overwrites.
- Generate distinct timestamps for independent test cases.
- Or use isolated database/bucket/measurement namespaces.
- Check sample values after retries, not just counts.

### 9.5. Do Not Rely on Default Ordering

When assertions depend on order:
- Sort results in the query (`ORDER BY time` or `sort()`).
- Or sort in test code before comparison.
- Never assume stable response order when the query omits sorting.

## 10. Recommended Contract Test Suite

### 10.1. Write/Read Round Trip

1. Create database/bucket.
2. Write 2–3 points with fixed timestamps.
3. Wait for write completion.
4. Query the exact time window.
5. Assert measurement/table, tags, fields, types, and timestamps.

This is the foundational test and must run on the exact patch version the application deploys.

### 10.2. Query Filters and Aggregates

Verify:
- Measurement/table filtering.
- Tag filtering.
- Field filtering.
- Inclusive start / exclusive stop time ranges.
- Tag grouping.
- Min/max/mean/count aggregates.
- Empty results.
- Sorting and limits.

In v1/v2 TSM, `COUNT(field)` counts field values. In InfluxDB 3 SQL, `COUNT(*)` counts rows. Do not reuse the same expected count if two queries count different units.

### 10.3. Types and Schemas

Write all field types used by the application:
- Float for sensor readings.
- Integer for counters.
- Boolean for states.
- String for error codes or labels.

Test type conflicts, missing fields, missing tags, case-sensitive names, and escaped characters. For InfluxDB 3, also test tag/field naming and schema limits the app might encounter.

### 10.4. Authentication and Authorization

Include at least these scenarios:
- Valid token with read and write permissions.
- Read-only token cannot write.
- Write-only token cannot query unless granted read permission.
- Invalid/revoked token rejected.
- Other databases/buckets inaccessible.

Do not test only happy paths using an operator/admin token. Production applications typically run with narrower token scopes.

### 10.5. Retention and Lifecycle

Test retention configuration:
- Bucket/database created with expected retention.
- Metadata/API reports accurate retention.
- Points outside retention are not assumed permanent.
- Actual expiry behavior belongs in a dedicated test with controlled waits.

Do not make default integration suites wait multiple days to verify retention. Validate retention configuration in fast integration suites; run expiry behavior in dedicated suites with short retention and bounded polling.

### 10.6. Error Handling and Retries

Verify:
- HTTP 400 on malformed line protocol.
- HTTP 401/403 on bad auth.
- HTTP 413 if batch exceeds request limits.
- Timeouts/connection resets.
- Retries with backoff.
- No unintended data duplication on retry.
- Partial write behavior on v3 with `accept_partial=true`.
- All-or-nothing behavior with `accept_partial=false`.

Retry tests must verify final persisted data, not merely assert that the client invoked a retry method.

## 11. JUnit 5 Examples with Testcontainers

### 11.1. InfluxDB 2.x

Example test skeleton using a class-scoped container. Client imports are omitted; client dependencies must be pinned separately:

~~~java
@Testcontainers
class TemperatureRepositoryIT {

    @Container
    static final InfluxDBContainer<?> influx =
        new InfluxDBContainer<>(
            DockerImageName.parse("influxdb:2.7.12")
        )
        .withUsername("it_user")
        .withPassword("it_password")
        .withOrganization("it_org")
        .withBucket("it_bucket")
        .withAdminToken("it_token_for_tests");

    @Test
    void writesAndReadsTemperaturePoint() {
        String url = influx.getUrl();

        // Create client using container URL, token, organization, and bucket.
        // Write fixture with fixed timestamps.
        // Query exact time range and assert tags/fields/values.
    }
}
~~~

This is an integration skeleton; add application repository client calls and assertions. Never replace `2.7.12` with `latest` or `2` in baseline tests.

### 11.2. InfluxDB 3 Core

Example container skeleton for v3:

~~~java
@Testcontainers
class InfluxDB3CoreIT {

    @Container
    static final GenericContainer<?> influx =
        new GenericContainer<>(
            DockerImageName.parse("influxdb:3.12.3-core")
        )
        .withExposedPorts(8181)
        .withCommand(
            "influxdb3", "serve",
            "--node-id", "it-node",
            "--object-store", "memory",
            "--without-auth"
        )
        .waitingFor(
            Wait.forHttp("/ping")
                .forStatusCode(200)
        );

    @Test
    void startsPinnedCoreVersion() {
        String host = influx.getHost();
        Integer port = influx.getMappedPort(8181);

        // GET /ping, assert x-influxdb-version and x-influxdb-build.
        // Create database, write line protocol, query SQL, and assert.
    }
}
~~~

This test intentionally uses `--without-auth` to focus on write/query semantics inside an ephemeral container. Create a separate suite with an admin token file to verify auth. To verify restarts/persistence, use a `file` object store and a dedicated temporary directory instead of `memory`.

## 12. Verifying Readiness and Version in Test Code

### 12.1. Common Setup Pseudocode

~~~text
startContainer(imagePinned)
waitUntil(productSpecificReadinessEndpoint)
actualVersion = readServerVersion()
assert actualVersion == expectedVersion
createTestDatabaseOrBucket()
runIntegrationTests()
collectLogsIfFailure()
stopContainer()
~~~

Each step needs an explicit timeout. Never retry infinitely; on readiness timeout, save container logs to distinguish slow image pulls, bad auth, bad configs, or server crashes.

### 12.2. Assert Product/Build, Not Just Major Version

For instance, a server returning `3.12.3` is insufficient if the test expects Core while the image is actually Enterprise. Check:
- Patch version.
- Build/edition.
- Endpoint/port.
- Active query language.
- Storage mode if tests rely on that behavior.

### 12.3. Logs to Capture on Setup Failure

When startup or version assertions fail, save:
- Docker image ref and digest.
- Server version/build headers.
- Container logs.
- Testcontainers version.
- Client library version.
- Environment variables with secrets redacted.
- Health response and status code.
- OS/architecture and Docker engine version.

Never write tokens/passwords into CI logs or artifacts.

## 13. Testing Telegraf and Ingest Pipelines

### 13.1. Pin Telegraf Versions

If the application uses Telegraf to collect metrics, pin the Telegraf image/version separately from InfluxDB. Tests should record:
- Input plugins.
- Processors/aggregators.
- Output plugins.
- Flush interval and batch size.
- Token/bucket/database.
- Timestamp precision.

### 13.2. Testing Flow from Collector to Database

A system test can:
1. Start a pinned InfluxDB version.
2. Start Telegraf with a test config file.
3. Emit deterministic input metrics.
4. Wait for flush.
5. Query InfluxDB.
6. Assert measurement, tags, fields, and timestamps.

Do not check only that the Telegraf process is running; that does not prove outputs are writing successfully.

### 13.3. Separate Plugin Tests from Server Tests

- Test processors/aggregators with independent fixtures where possible.
- Test output plugins against real InfluxDB to verify auth, URLs, buckets, and protocols.
- Keep full end-to-end pipeline tests smaller in count.
- Verify retries and dropped metrics when InfluxDB temporarily stops accepting requests.

## 14. CI Pipelines and Reproducibility

### 14.1. Intentional Version Matrix

Example matrix:

| Job | InfluxDB Image | Purpose |
| --- | --- | --- |
| Baseline | `influxdb:2.7.12` | Patch currently pinned in production |
| Candidate | `influxdb:2.7.12` and approved new patch | Regression comparison before upgrade |
| Legacy compatibility | `influxdb:1.13.2` | Only while app still supports v1 |
| v3 contract | `influxdb:3.12.3-core` | Dedicated v3 client/query/API verification |

No need to run every major version on every pull request. Run baseline on PRs; run full matrices on schedule or on client/query/schema changes. Never automatically shift baseline to `latest`.

### 14.2. Pipeline Logic Example

~~~yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run InfluxDB integration tests
        run: ./gradlew integrationTest
        env:
          INFLUXDB_IMAGE: influxdb:2.7.12
          TEST_PROFILE: influxdb-v2
~~~

This illustrates passing a pinned version into tests. In real CI, pin action/toolchain versions per repository policy, use image digests where strict reproducibility is required, and never put real credentials into test jobs.

### 14.3. Do Not Hard-Code Host Ports

Two parallel jobs might both try to bind port 8086. Use random ports allocated by Testcontainers or project-scoped port mappings in Compose. Test applications must read runtime endpoints from the container rather than assuming `localhost:8086`.

### 14.4. Ownership-Based Cleanup

After tests:
- Close client connections.
- Stop containers.
- Delete volumes/Compose projects created by the job.
- Archive necessary logs and reports.
- Never delete volumes belonging to developers or other jobs.

Testcontainers handles lifecycle cleanup when tests finish cleanly. If a test is hard-killed or a CI runner drops, use job labels and runner policies to sweep orphaned containers/volumes.

### 14.5. Cache Images Without Version Drift

You can cache images to reduce pull times, but the cache key must include the version/digest. Never use a cache key of just `influxdb` or `latest`; otherwise tests may silently run an old image while reports claim a new version.

## 15. Compatibility Testing and Controlled Upgrades

### 15.1. Baseline and Candidate

Maintain two groups:
- **Baseline:** patch currently running in production.
- **Candidate:** new patch or target upgrade version.

Run identical fixtures and test contracts on both groups. Record:
- Version/build.
- Request/response records.
- Query results.
- Schema snapshots.
- Smoke-level latency.
- Approved known differences.

### 15.2. Do Not Force One Query Language Across Generations

| Generation | Common Write API | Common Query Language / API |
| --- | --- | --- |
| InfluxDB 1.x | `/write` | InfluxQL via `/query` |
| InfluxDB 2.x | `/api/v2/write` | Flux via `/api/v2/query`; InfluxQL with matching DBRP mapping |
| InfluxDB 3 Core | `/api/v3/write_lp`, `/api/v2/write`, `/write` compatibility | SQL/InfluxQL via v3 query APIs |

Test contracts must match the app's actual API and query language. A Flux test for v2 does not prove SQL works on v3; maintain separate suites or adapter contracts.

### 15.3. Behavioral Changes Require Explicit Tests

When upgrading patch or major versions:
- Compare field type handling.
- Compare precision and time boundaries.
- Verify auth/permissions.
- Verify retention and downsampling.
- Verify query function/window behavior.
- Verify batch errors/partial writes.
- Verify client retries and timeouts.
- Verify API response formats parsed by application code.

Do not approve an upgrade solely because the server starts and one simple query returns rows.

## 16. Common Causes of Flaky Integration Tests

| Symptom | Root Cause | Resolution |
| --- | --- | --- |
| Flaky startup failures | Waiting only for container running | Wait for generation-specific readiness endpoint |
| Query misses just-written point | Async flush/visibility or wrong query window | Wait for write response, use fixed timestamps and exact time range |
| Tests break after Docker image update | Using `latest` or minor tag | Pin patch tag and digest |
| v1 health check returns 204 while test expects 200 | `/ping` returns 204 by default | Assert 204 or use `verbose=true` |
| v2 returns 503 during startup | Health checks not yet passing | Wait for `/health` pass and log on timeout |
| v3 `/ping` returns 401 | Auth enabled by default | Supply test token or use `--without-auth` only in non-auth suites |
| v3 `HEAD /ping` returns 404 | Endpoint requires `GET` | Use `GET` |
| v3 write does partial write | `accept_partial=true` by default | Set `accept_partial=false` for all-or-nothing tests |
| Query returns shifted timestamps | Precision mismatch | Declare precision explicitly and assert timestamps |
| Parallel tests overwrite each other | Shared database/measurement/timestamp | Dedicated data namespaces or separate containers |
| Unstable retention tests | Fixed wait sleeps | Poll with deadline; separate config tests from expiry tests |
| Token leaked in artifacts | Logging full environment/requests | Redact secrets before saving reports |
| v3 test fails with v2 container helper | Wrong Testcontainers module used | Use `GenericContainer` and v3 CLI/APIs |
| CI runs out of disk | Leftover volumes/caches/containers | Clean up by job ownership and bound caches |
| Query order fails randomly | No sort specified | Use `ORDER BY time` or sort in assertions |

## 17. Lab: Testing Writes/Queries on a Pinned InfluxDB OSS 2.x

### 17.1. Objectives

- Launch `influxdb:2.7.12`.
- Create test organization, bucket, and token.
- Write two points with fixed timestamps.
- Query using Flux.
- Verify version and data.

### 17.2. Start Container

Use the Testcontainers Java module or Compose per Sections 4 and 7. Wait for `/health` to return 200 with status `pass`. Read version and assert `2.7.12`.

### 17.3. Write Fixture

~~~text
temperature,site=plant-01,sensor=s-001 value=24.7,quality=1i 1735689600000000000
temperature,site=plant-01,sensor=s-002 value=25.1,quality=1i 1735689660000000000
~~~

Send both lines in one write request with `precision=ns`.

### 17.4. Query and Assert

Flux query:

~~~flux
from(bucket: "it_bucket")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "value")
    |> filter(fn: (r) => r.site == "plant-01")
    |> sort(columns: ["_time"])
~~~

Expected:
- Two records.
- Sensors `s-001`, `s-002` in order.
- Values `24.7`, `25.1` in order.
- Timestamps match fixture.
- No records outside the time window.

### 17.5. Negative Tests

- Use an invalid token and verify unauthorized response.
- Write an invalid field type and verify error response.
- Query a non-existent bucket and verify API behavior.
- Send timestamps with wrong precision in a dedicated test and prove assertions catch the time shift.

## 18. Lab: Testing InfluxDB 3 Core

### 18.1. Objectives

- Launch `influxdb:3.12.3-core` via `GenericContainer`.
- Use `memory` object store and auth-disabled mode for the semantics suite.
- Wait for `GET /ping`.
- Assert version/build.
- Create database, write line protocol, and query SQL.

### 18.2. Create Database

~~~bash
influxdb3 create database it_db
~~~

Verify successful exit code. In the auth suite, create the database with an admin token provided via secret/token file rather than `--without-auth`.

### 18.3. Write

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=it_db&precision=nanosecond&accept_partial=false" \
  --header "Content-Type: text/plain" \
  --data-binary 'temperature,site=plant-01,sensor=s-001 value=24.7 1735689600000000000'
~~~

Assert status 204. With invalid data, assert the whole batch is rejected when `accept_partial=false`.

### 18.4. Query SQL

~~~bash
curl --get \
  "http://localhost:8181/api/v3/query_sql" \
  --data-urlencode "db=it_db" \
  --data-urlencode "q=SELECT time, site, sensor, value FROM temperature WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' ORDER BY time"
~~~

Assert one row with matching sensor, value, and timestamp. Afterward, run a separate auth suite using a preconfigured admin token to confirm 401 when missing a token and success with a valid token.

## 19. Integration Test Acceptance Checklist

### Version and Environment

- [ ] Locked product/edition/patch version.
- [ ] Image uses a pinned patch tag.
- [ ] Digest recorded where high reproducibility is required.
- [ ] Client, driver, Testcontainers, Telegraf, and runtime pinned.
- [ ] CI architecture/platform verified.
- [ ] Runtime version/build asserted after startup.

### Lifecycle and Isolation

- [ ] Container has an explicit lifecycle.
- [ ] Readiness checks use the generation-appropriate endpoint.
- [ ] Dynamic or project-specific port mapping used.
- [ ] Dedicated database/bucket per test.
- [ ] Fixtures do not depend on current wall-clock time.
- [ ] Parallel tests do not overwrite identical point keys.
- [ ] Containers/volumes cleaned up by ownership.

### Data Contract

- [ ] Write round trip succeeds.
- [ ] Measurement/table, tags, fields, and types are accurate.
- [ ] Timestamp precision is accurate.
- [ ] Query filters and time windows are accurate.
- [ ] Aggregate/count semantics match the engine.
- [ ] Schema conflicts and partial writes are tested.
- [ ] Retention tested at config level and in a dedicated expiry suite.

### Security and CI

- [ ] Test-only tokens used.
- [ ] Auth success and failures tested.
- [ ] Logs/artifacts contain no secrets.
- [ ] Image cache keys include version/digest.
- [ ] CI saves logs and version metadata on failure.
- [ ] Baseline and candidate upgrades run separately.
- [ ] Test reports state product, patch, and client versions clearly.

## 20. Self-Check Exercises

### Exercise 1 — Version Pinning

Why is `influxdb:latest` unsuitable for integration testing?

**Answer:** The tag can change contents or major generations. In 2026, the InfluxDB Docker `latest` tag switches to InfluxDB 3 Core; tests could switch products without any code changes.

### Exercise 2 — Patch Tag vs Digest

How does a patch tag differ from a digest?

**Answer:** A patch tag is readable and names a release; a digest identifies the exact pulled image manifest/content. For high-reproducibility CI, record the digest alongside the patch label.

### Exercise 3 — Readiness

Why is `container.isRunning()` insufficient?

**Answer:** The container process may be running before InfluxDB completes initialization or is ready to accept writes/queries. Always wait for the proper readiness endpoint.

### Exercise 4 — InfluxDB 1.x

What status code does `GET /ping` return by default?

**Answer:** `204 No Content`; pass `verbose=true` to receive `200`.

### Exercise 5 — InfluxDB 2.x

Which endpoint checks health/readiness on OSS v2?

**Answer:** `GET /health`, returning JSON status/checks and version when the caller has appropriate permissions.

### Exercise 6 — InfluxDB 3 Core

Why is probing `/ping` with `HEAD` wrong?

**Answer:** InfluxDB 3 `/ping` requires `GET`; `HEAD` returns 404.

### Exercise 7 — Testcontainers

Which generations does the Testcontainers Java InfluxDB module currently document examples for?

**Answer:** InfluxDB 1.x and 2.x. For InfluxDB 3 Core, use `GenericContainer` or Compose and configure CLI/readiness yourself.

### Exercise 8 — Fixtures

Why use fixed timestamps?

**Answer:** So tests do not depend on clocks, timezones, ingest lag, or execution time.

### Exercise 9 — Precision

What risk arises if a fixture has nanosecond timestamps while the request declares milliseconds?

**Answer:** The server misinterprets the timestamp unit, placing data far from the intended time.

### Exercise 10 — v3 Partial Writes

Why should invalid-batch tests set `accept_partial=false`?

**Answer:** The v3 `write_lp` API defaults to writing valid lines and returning a partial-write error. Setting `false` lets tests verify the entire batch is rejected.

### Exercise 11 — Isolation

Why should two parallel tests not share the same measurement/tag/timestamp?

**Answer:** Identical point keys can merge or overwrite fields; tests could read each other's data or produce non-deterministic results.

### Exercise 12 — Compatibility

Does a Flux query passing on InfluxDB 2.x prove the app is compatible with InfluxDB 3 Core?

**Answer:** No. v3 uses SQL/InfluxQL and has different API/query behavior; a dedicated contract suite is needed for v3 targets.

## 21. Key Takeaways

- Integration tests must run real InfluxDB with pinned versions, never relying on mocks to verify parsers, APIs, auth, or query engines.
- Pin patch tags; use digests when exact image content determinism is needed.
- Never use `latest`; this Docker tag transitions to InfluxDB 3 Core in 2026.
- Testcontainers Java's InfluxDB module has examples for v1/v2; v3 Core requires `GenericContainer` or Compose.
- Readiness varies by generation: v1 `/ping`, v2 `/health`, v3 `/health` or `GET /ping` with proper auth.
- Verify server version/build after startup rather than trusting the image tag alone.
- Use small fixtures, fixed timestamps, explicit precision, and isolated databases/buckets.
- Test write/query/type/auth/retention/schema/partial-write behavior per target API and engine.
- InfluxDB 1.x uses InfluxQL, v2 typically uses Flux, v3 Core uses SQL/InfluxQL; do not share one query suite across all generations.
- Isolate containers, ports, volumes, and data so CI runs reliably in parallel.
- Keep baseline patches and upgrade candidates separate; every version bump requires review and regression runs.

## Official References

1. [InfluxDB 1 OSS — Run InfluxDB using Docker, patch image tags](https://docs.influxdata.com/influxdb/v1/introduction/install/docker/)
2. [InfluxDB OSS v2 — Install and run using Docker Compose](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/)
3. [InfluxDB 3 Core — Install, pin a version-specific Docker tag](https://docs.influxdata.com/influxdb3/core/install/)
4. [InfluxDB 3 Core — Set up Core with Docker, memory object store and auth](https://docs.influxdata.com/influxdb3/core/get-started/setup/)
5. [InfluxDB Docker image latest tag change notice](https://docs.influxdata.com/influxdb/v2/tags/upgrade/)
6. [Testcontainers for Java — InfluxDB module for v1.x and v2.x](https://java.testcontainers.org/modules/databases/influxdb/)
7. [Testcontainers for Java — Database containers and isolation](https://java.testcontainers.org/modules/databases/)
8. [InfluxDB 1 OSS — /ping system information](https://docs.influxdata.com/influxdb/v1/api/system-information/)
9. [InfluxDB OSS v2 — /health API](https://docs.influxdata.com/influxdb/v2/api/health/)
10. [InfluxDB 3 Core — Server information, /health and /ping](https://docs.influxdata.com/influxdb3/core/api/server-information/)
11. [InfluxData Platform — Identify product and version from HTTP headers](https://docs.influxdata.com/platform/identify-version/)
12. [InfluxDB OSS v2 — Write data with the API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/)
13. [InfluxDB 3 Core — Write data and timestamp precision across APIs](https://docs.influxdata.com/influxdb3/core/api/write-data/)
14. [InfluxDB 3 Core — Execute SQL and InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/)
15. [InfluxDB 3 Core — Preconfigured admin token for CI/CD](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/)
16. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
17. [Docker Compose — Service health checks and dependency readiness](https://docs.docker.com/compose/gettingstarted/)

*The patch versions in these examples are illustrative values cross-checked against official documentation at the time of writing. When applying to a project, select the exact patch version matching your production contract and pin the digest from your active registry. InfluxDB 3 Core tests using memory object store and `--without-auth` solely illustrate isolated semantic testing; auth/persistence suites must be configured separately. Content has not yet undergone STEP 6 NEW technical QA review.*
