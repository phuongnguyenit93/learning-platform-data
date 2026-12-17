# Using Testcontainers or Dedicated Containers by Support Tier

> **Chapter: System Testing.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, focusing on organizing and querying time-series data in InfluxDB for metrics, sensors, and events. It walks through running real InfluxDB inside dedicated test containers, connecting applications via dynamic hosts/ports, verifying writes, queries, and auth across generations, and choosing the right container type based on Testcontainers support. The primary scope is Testcontainers for Java, official InfluxData Docker images, and extending setups into multi-service stacks with Telegraf.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish unit tests, integration tests, and system tests when an application depends on InfluxDB.
2. Explain the benefits and limitations of ephemeral containers in testing.
3. Choose specialized `InfluxDBContainer` or `GenericContainer` according to the InfluxDB version.
4. Identify the support scope of the InfluxDB module in Testcontainers for Java.
5. Configure Testcontainers and InfluxDB client dependencies independently.
6. Use pinned image tags and dynamic port mapping to eliminate host environment dependencies.
7. Wait for InfluxDB readiness using the appropriate health endpoint for each generation.
8. Test writes/reads, query languages, timestamps, authentication, and malformed data.
9. Integrate Telegraf or real applications onto the same Docker network.
10. Choose Docker Compose or Kubernetes environments when testing multi-container or clustered setups.
11. Keep test data isolated, repeatable, and easy to diagnose when CI fails.
12. Distinguish functional testing from performance benchmarking and production HA testing.

## 2. Why Real InfluxDB Is Needed in Testing

A repository accessing InfluxDB can pass unit tests using mocks yet still fail against a real server. Mocks rarely emulate:

- API and authentication differences across InfluxDB 1.x, 2.x, and 3.x.
- How the server parses line protocol, escapes tags/fields, and handles timestamp precision.
- Field data type rules, duplicate points, and batch writes.
- Syntax, results, and limits of InfluxQL, Flux, or SQL.
- Database/retention policy configuration in v1, organization/bucket in v2, and databases in v3.
- Read/write permissions, invalid tokens, missing databases, or request errors.
- Startup behavior, health endpoints, and actual Docker image configuration.

An InfluxDB container lets tests run against a real server with a deterministic version and configuration. Each run can spin up a fresh environment, load fixture data, execute application flows, and tear down cleanly.

### 2.1. Distinguishing Three Testing Layers

| Layer | Components Under Test | Real InfluxDB Required? |
|---|---|---|
| Unit test | Domain object conversion, validation, line protocol mapping, calculations | Usually no; mock interfaces at boundaries |
| Integration test | Repository/client, writes, queries, auth, and schema against real server | Yes; a single InfluxDB container suffices |
| System test | Application, configuration, Telegraf, HTTP/APIs, and dependent services working together | Yes; one or more containers, sometimes Compose/Kubernetes |

Do not turn every unit test into a Docker-launching test. Container startup and image pulls incur cost; use containers only when verifying real interactions with the server or system components.

### 2.2. What Does Testcontainers Do?

Testcontainers is a testing library that controls Docker-compatible container runtimes from test code. For Java, it provides:

- Specialized containers for popular products.
- `GenericContainer` to run any containerized image.
- Dynamic port mapping to avoid fixed host port collisions.
- Wait strategies to determine when a service is ready.
- Docker networks, volumes, file copying, and log streaming.
- Container lifecycle integration with JUnit Jupiter.

Testcontainers does not replace the InfluxDB client. The container module provides the server for testing; the client library must still be added as a separate dependency. See [Testcontainers for Java](https://java.testcontainers.org/).

## 3. Selecting Containers by InfluxDB Generation

This is the most critical decision in this lesson. Not every InfluxDB generation has a specialized container class in Testcontainers Java.

| Target Version | How to Provision Container | Default Port | Suitable Test Scope |
|---|---|---:|---|
| InfluxDB OSS 1.x | Specialized `InfluxDBContainer` or official image via `GenericContainer` | 8086 | Databases, retention policies, InfluxQL, HTTP v1 |
| InfluxDB OSS 2.x | Specialized `InfluxDBContainer` | 8086 | Organizations, buckets, tokens, Flux, InfluxQL compatibility |
| InfluxDB 3 Core | `GenericContainer` with `influxdb:3-core` or pinned tag | 8181 | Databases, tokens, SQL, InfluxQL, v1/v2-compatible APIs |
| InfluxDB 3 Enterprise | Enterprise container image/edition per org license and config; typically `GenericContainer` or Compose | 8181 | Enterprise features, read replicas, node behaviors |
| InfluxDB Clustered | Kubernetes/cluster environment matching product config | 8181 | Topology, routing, object stores, node failure, and HA |

### 3.1. How Far Does the Testcontainers InfluxDB Module Go?

Testcontainers for Java documentation currently publishes the InfluxDB module with examples for:

- InfluxDB 1.x: creating containers via `InfluxDBContainer`, configuring database, username, and password.
- InfluxDB 2.x: creating containers via `InfluxDBContainer`, configuring username, password, organization, bucket, and admin token.

The module page currently specifies dependency `org.testcontainers:testcontainers-influxdb:2.0.5`. Specialized container APIs are not listed in module docs for InfluxDB 3. For InfluxDB 3 Core, use `GenericContainer` and configure the server/API via commands, token files, and appropriate image tags. Do not invoke the v1/v2 container class assuming it will configure v3 databases, tokens, or startup flags.

Testcontainers 2.x moved module classes into module-named packages. For the InfluxDB module, import `org.testcontainers.influxdb.InfluxDBContainer`. If your project uses Testcontainers 1.x, verify exact package names and dependencies for your major version before modifying code.

### 3.2. Image Tags Must Match the Real Server

Never use `latest` in system tests. A floating tag can alter test behavior even when source code has not changed.

Specific tag examples from InfluxData docs:

- InfluxDB 1.x: `influxdb:1.13.2`.
- InfluxDB 2.x: pick the patch version supported by your app, e.g., `influxdb:2.10.1`.
- InfluxDB 3 Core: specific patch tag, e.g., `influxdb:3.12.3-core`.

InfluxData docs note that `influxdb:3-core` always points to the latest 3.x release. Use explicit version tags for reproducible results. Double-check tags on Docker Hub and release notes whenever updating your test matrix.

### 3.3. Pick the Right Product, Not Just the Right Port

InfluxDB 1.x/2.x typically listen on port 8086; InfluxDB 3 Core/Enterprise typically listen on port 8181. Port numbers alone do not prove which product is running. In your test matrix, record the image, tag, edition, and version HTTP header/output. Do not use an InfluxDB 3 image to conclude an application is compatible with Flux on InfluxDB 2.x.

## 4. Configuring Dependencies in a Java Project

Maven example for Testcontainers 2.0.5 and JUnit Jupiter:

```xml
<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-influxdb</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>

    <!-- Java client for InfluxDB 2.x -->
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>${influxdb.client.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`influxdb.client.version` must be set to the client version used by the application or one compatible with the target server. If testing InfluxDB 1.x, add the v1 Java client separately:

```xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
        <version>${influxdb.v1.client.version}</version>
    <scope>test</scope>
</dependency>
```

Notes:

- The Testcontainers module does not automatically bring in an InfluxDB Java client.
- The v1 client `org.influxdb:influxdb-java` and v2 client `com.influxdb:influxdb-client-java` have different APIs.
- Do not use the v2 client to assume all v1 behavior matches; if the application uses the v1 client, test that client directly.
- Use matching Testcontainers versions for the InfluxDB module and JUnit Jupiter to avoid dependency mismatches.
- If the project already manages versions via the Testcontainers BOM, declare the BOM once and omit repeated versions per dependency.

## 5. Container Lifecycle and Connection Addresses

### 5.1. Ephemeral Containers Bound to Test Lifecycles

With JUnit Jupiter:

- `@Testcontainers` enables lifecycle integration.
- `@Container` marks containers managed by the extension.
- `static` containers start once per test class.
- Instance containers start per test method.

Example:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class InfluxRepositoryIT {

    @Container
    static final InfluxDBContainer<?> influx =
        new InfluxDBContainer<>(
            DockerImageName.parse("influxdb:2.10.1")
        );

    @Test
    void applicationCanConnect() {
        // Use influx.getUrl() and container credentials.
    }
}
```

In real tests, configure the container with the appropriate organization, bucket, username/password, or token. Test classes must use the values returned by the container instead of hard-coding server addresses.

### 5.2. Never Hard-Code localhost and Ports

Testcontainers maps container ports to available host ports dynamically. Therefore:

- With specialized modules, obtain the URL via `getUrl()`.
- With `GenericContainer`, obtain host via `getHost()` and port via `getMappedPort(8181)` or the relevant port.
- Never assume the server is always at `localhost:8086` or `localhost:8181`.
- If the application runs on the same Docker network as InfluxDB, connect via the network alias and internal container port, not the host-mapped port.

This allows tests to run concurrently across developer machines, CI agents, and varied Docker environments.

### 5.3. Isolating Data Between Tests

If a static container serves multiple test methods, those methods share databases/buckets and data. Three approaches:

1. Create a dedicated database/bucket per test.
2. Use unique measurement/table names and fixed time ranges.
3. Delete test data afterward when APIs and permissions permit.

For tests verifying retention or persistence across restarts, attach a dedicated volume for that test and remove it afterward. Never mount a shared data directory across parallel tests.

## 6. Testing InfluxDB 1.x with Specialized Containers

InfluxDB 1.x uses databases, retention policies, and InfluxQL. The HTTP API normally listens on port 8086; `/ping` returns 204 when running unless `verbose` is enabled.

### 6.1. Creating the Container

```java
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

static final InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(
        DockerImageName.parse("influxdb:1.13.2")
    )
    .withDatabase("itdb")
    .withUsername("it-user")
    .withPassword("it-password");
```

The Testcontainers InfluxDB module lets you configure database, username, and password. When testing authentication, configure credentials explicitly and verify auth is actually enabled on the server; do not accidentally run with auth disabled.

### 6.2. Connecting with the v1 Java Client

```java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void writesAndQueriesInfluxDbV1() {
    InfluxDB client = InfluxDBFactory.connect(
        influx.getUrl(),
        influx.getUsername(),
        influx.getPassword()
    );

    try {
        client.setDatabase(influx.getDatabase());

        Point point = Point.measurement("temperature")
            .addTag("site", "lab")
            .addField("celsius", 22.5)
            .time(1_700_000_000L, TimeUnit.SECONDS)
            .build();

        client.write(point);

        QueryResult result = client.query(
            new Query("SELECT celsius FROM temperature", influx.getDatabase())
        );

        assertFalse(result.hasError());
        assertFalse(result.getResults().isEmpty());
    } finally {
        client.close();
    }
}
```

This tests a basic write-query flow. In application tests, replace direct `Point` and `Query` calls with your actual service/repository to verify both configuration and domain mapping.

### 6.3. What to Verify on v1

- Were the database and retention policy created properly?
- Can a least-privilege user write/read only the granted database?
- Do InfluxQL queries return the right series, tags, and fields?
- Does the client's timestamp precision match what was sent?
- When writing the same measurement/tag set/timestamp, does the outcome follow point semantics?
- Are requests with bad credentials rejected when auth is enabled?
- Does `GET /ping` return the expected status; if using `verbose`, check the configured status code.

The InfluxDB v1 image supports `.sh` and `.iql` init scripts placed in `/docker-entrypoint-initdb.d`. Scripts run only when the data directory is empty and execute in filename order. This is a clean way to provision databases, users, and retention policies for an isolated v1 container. Do not expect scripts to rerun on pre-populated volumes.

## 7. Testing InfluxDB 2.x with Specialized Containers

InfluxDB 2.x uses organizations, buckets, and tokens; the HTTP API typically runs on port 8086. Queries normally use Flux; InfluxQL can be used via the compatibility API when DBRP mappings are configured.

### 7.1. Creating the Container with Deterministic Configuration

```java
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

static final String ORG = "it-org";
static final String BUCKET = "it-bucket";

static final InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(
        DockerImageName.parse("influxdb:2.10.1")
    )
    .withUsername("test-user")
    .withPassword("test-password")
    .withOrganization(ORG)
    .withBucket(BUCKET);
```

The Testcontainers InfluxDB module sets defaults for user, password, organization, bucket, and retention; override them so tests match application configuration. If your app requires an admin token, configure it explicitly via `withAdminToken(...)` and keep the token strictly within test scope.

### 7.2. Connecting with the InfluxDB v2 Java Client

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.query.FluxTable;

import java.time.Instant;
import java.util.List;
import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void writesAndQueriesInfluxDbV2() {
    InfluxDBClientOptions options = InfluxDBClientOptions.builder()
        .url(influx.getUrl())
        .authenticate(
            influx.getUsername(),
            influx.getPassword().toCharArray()
        )
        .org(influx.getOrganization())
        .bucket(influx.getBucket())
        .build();

    try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
        Point point = Point.measurement("temperature")
            .addTag("site", "lab")
            .addField("celsius", 22.5)
            .time(Instant.now(), WritePrecision.NS);

        client.getWriteApiBlocking().writePoint(point);

        String flux = "from(bucket: \"" + BUCKET + "\") "
            + "|> range(start: -1h) "
            + "|> filter(fn: (r) => r._measurement == \"temperature\")";

        List<FluxTable> tables = client.getQueryApi().query(flux);
        assertFalse(tables.isEmpty());
    }
}
```

The example uses blocking writes for deterministic ordering: the write completes before the query runs. If the application uses asynchronous `WriteApi`, tests must flush/close the writer properly before querying; otherwise the query may run before the batch is transmitted.

### 7.3. What to Verify on v2

- Setup mode created the expected user, organization, bucket, and operator token.
- Client sends the `Authorization: Token` header properly.
- Writes to permitted buckets succeed.
- Flux queries filter measurements, fields, tags, and time ranges accurately.
- Read-only tokens cannot write; write-only tokens cannot query data.
- Bucket retention and tasks are configured properly if used by the application.
- `GET /health` returns 200 when healthy; response bodies may be redacted based on permissions.

The v2 Docker Compose image supports initialization via `DOCKER_INFLUXDB_INIT_MODE=setup` and can read username/password/token from Docker secrets. This suits tests that need to closely mirror deployment configuration rather than relying solely on container module defaults.

## 8. Testing InfluxDB 3 Core with GenericContainer

Testcontainers Java documentation currently lists the InfluxDB module for v1.x and v2.x, without a specialized `InfluxDBContainer` for InfluxDB 3. For Core, use `GenericContainer` with the official image and `influxdb3 serve` startup options.

### 8.1. Choosing Image and Object Store

Use a pinned version image tag, for example:

```text
influxdb:3.12.3-core
```

For functional tests that do not test persistence, the `memory` object store keeps data scoped to the container lifetime. For tests verifying restarts/persistence, use `file` with a dedicated volume and a stable node ID. Never use the `memory` object store to conclude data is durably persisted.

### 8.2. Generating an Offline Admin Token

InfluxDB 3 Core enables token authorization by default. For automated tests, the safest approach is generating an offline admin token file before server startup and mounting it into the container.

Example generating a test token file using the target image itself:

```bash
docker run --rm \
  --volume "$PWD/target:/out" \
  --entrypoint influxdb3 \
  influxdb:3.12.3-core \
  create token \
  --admin \
  --name integration-test \
  --expiry 1d \
  --offline \
  --output-file /out/influxdb3-admin-token.json
```

The generated JSON file contains the token, name, and expiry. Read the token from this file for HTTP `Authorization` headers, and mount the file into the container at a fixed path. The token is test-only, short-lived, and must never be committed as a production credential.

Never expose the server port to external networks before the initial admin token exists. Before the first admin token is created, the admin token bootstrap endpoint can accept unauthenticated requests; in automated setups, supply an offline token file right at startup.

### 8.3. Launching GenericContainer

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

import java.time.Duration;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

// Place this field in a @Testcontainers class.
@Container
static final GenericContainer<?> influx3 =
    new GenericContainer<>(
        DockerImageName.parse("influxdb:3.12.3-core")
    )
    .withExposedPorts(8181)
    .withCopyFileToContainer(
        MountableFile.forHostPath("target/influxdb3-admin-token.json"),
        "/run/secrets/admin-token.json"
    )
    .withCommand(
        "influxdb3", "serve",
        "--node-id=it-node",
        "--object-store=memory",
        "--admin-token-file=/run/secrets/admin-token.json"
    )
    .waitingFor(
        Wait.forListeningPort()
            .withStartupTimeout(Duration.ofSeconds(90))
    );
```

The container listens on port 8181. Obtain the address after startup:

```java
String baseUrl = "http://" + influx3.getHost()
    + ":" + influx3.getMappedPort(8181);
```

Never hard-code `localhost:8181`. `getHost()` and `getMappedPort(8181)` reflect the actual host/port assigned by Testcontainers.

### 8.4. Waiting for Authenticated Health

The wait strategy above only waits for the TCP port to listen. It neither proves the API is ready nor validates the token.

After the container starts, send `GET /health` with `Authorization: Bearer <token>` and wait for HTTP 200 before running tests. Use bounded retries; on timeout, print container logs for diagnosis. InfluxDB 3 Core requires auth on `/health` by default.

### 8.5. Testing Writes and SQL Queries via HTTP API v3

Example test flow:

```java
// httpClient, adminToken, and baseUrl initialized in @BeforeAll.
String auth = "Bearer " + adminToken;

HttpRequest createDb = HttpRequest.newBuilder()
    .uri(URI.create(baseUrl + "/api/v3/configure/database"))
    .header("Authorization", auth)
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString("{\"db\":\"itdb\"}"))
    .build();

HttpResponse<String> createResponse = httpClient.send(
    createDb, HttpResponse.BodyHandlers.ofString()
);
assertTrue(createResponse.statusCode() >= 200
    && createResponse.statusCode() < 300);

String lineProtocol =
    "temperature,site=lab celsius=22.5 1767225600000000000";

HttpRequest write = HttpRequest.newBuilder()
    .uri(URI.create(
        baseUrl + "/api/v3/write_lp?db=itdb&precision=nanosecond"
    ))
    .header("Authorization", auth)
    .header("Content-Type", "text/plain; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofString(lineProtocol))
    .build();

HttpResponse<String> writeResponse = httpClient.send(
    write, HttpResponse.BodyHandlers.ofString()
);
assertEquals(204, writeResponse.statusCode());

String sql = "SELECT celsius FROM temperature WHERE site = 'lab'";
String encodedSql = URLEncoder.encode(sql, StandardCharsets.UTF_8);

HttpRequest query = HttpRequest.newBuilder()
    .uri(URI.create(
        baseUrl + "/api/v3/query_sql?db=itdb&q=" + encodedSql
    ))
    .header("Authorization", auth)
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> queryResponse = httpClient.send(
    query, HttpResponse.BodyHandlers.ofString()
);
assertEquals(200, queryResponse.statusCode());
assertTrue(queryResponse.body().contains("22.5"));
```

This snippet illustrates the steps and should live inside a test method with proper exception/timeout handling. When using fixed timestamps, ensure query and write precisions match. The v3 API supports `/api/v3/write_lp` for new line protocol writes and `/api/v3/query_sql` for SQL. If legacy apps use v1/v2 compatibility APIs, test those endpoints directly instead of testing only v3 endpoints.

## 9. Using Docker Compose When Testing Multiple Containers

A single InfluxDB container suffices for repository integration tests. When verifying the application, Telegraf, network aliases, and startup ordering together, use Compose or multiple `GenericContainer` instances on a shared Docker network.

### 9.1. Example Stack with InfluxDB and Telegraf

Condensed example for InfluxDB OSS 2.x:

```yaml
services:
  influxdb:
    image: influxdb:2.10.1
    ports:
      - "8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME: test-user
      DOCKER_INFLUXDB_INIT_PASSWORD: test-password
      DOCKER_INFLUXDB_INIT_ORG: it-org
      DOCKER_INFLUXDB_INIT_BUCKET: it-bucket
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN: test-only-token
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8086/health"]
      interval: 2s
      timeout: 2s
      retries: 30

  telegraf:
    image: telegraf:1.36
    depends_on:
      influxdb:
        condition: service_healthy
    volumes:
      - ./telegraf-test.conf:/etc/telegraf/telegraf.conf:ro
```

This is an illustrative test configuration; pin the exact Telegraf version matching the plugins under test and never reuse test tokens elsewhere. Healthchecks must match the image and permissions; if an image lacks `curl`, use an alternative probe or custom healthcheck image.

Telegraf config must point to the Compose service hostname `influxdb`, not `localhost` inside the Telegraf container. Once Telegraf runs, query the bucket to confirm metrics were collected and written successfully.

### 9.2. Testcontainers ComposeContainer

Testcontainers offers a Compose module to orchestrate multi-service Compose files. When using Compose:

- Expose the services under test and fetch dynamic endpoints from the Compose container.
- Wait for health/readiness of dependent services, not just running container state.
- Ensure the application and Telegraf share the same network alias.
- Collect logs from every service on test failure.
- Keep fixture configs inside test resources.
- Tear down the full stack afterward so prior state does not leak into the next run.

If only one InfluxDB instance is needed, `InfluxDBContainer` or `GenericContainer` is typically simpler than Compose.

### 9.3. When Is Kubernetes Needed?

Use a Kubernetes test environment when goals include:

- InfluxDB Clustered or multi-node Enterprise.
- StatefulSets, service discovery, and rolling updates.
- External object stores such as S3-compatible services.
- Network policies, ingress, TLS, or mounted secrets.
- Failover and node replacement.

A single InfluxDB container cannot test cluster behavior. Do not start multiple independent InfluxDB 3 Core instances and call it an HA test; Core is single-node. Cluster tests must use the exact edition, topology, and object-store semantics intended for deployment.

## 10. Readiness: Container Running Does Not Mean Database Ready

Testcontainers distinguishes startup strategies from wait strategies. Startup strategies check whether the container entered the running state. Wait strategies check whether the service can handle requests under defined conditions.

By default, Testcontainers often waits for the first mapped port to listen with a 60-second timeout. You can increase the timeout or use HTTP, Docker healthchecks, log messages, or custom wait strategies.

### 10.1. Health Endpoints by Version

| Version | Endpoint | Typical Result | Notes |
|---|---|---|---|
| InfluxDB 1.x | `GET /ping` | 204 No Content | `verbose=true` returns 200 |
| InfluxDB 1.x | `GET /health` | 200 or 503 | Checks health status, not just process |
| InfluxDB 2.x | `GET /health` | 200 | Response may be redacted by permission |
| InfluxDB 3 Core/Enterprise | `GET /health` | 200 | Auth enabled by default; send Bearer token |
| InfluxDB 3 Cloud | `GET /ping` | 200 | Do not extrapolate Core endpoints to Cloud |

For v1, HTTP waits must accept status 204 when calling default `/ping`. If a Testcontainers wait only accepts 200, use `/ping?verbose=true` or a custom status matcher. For v3, readiness requests must supply a valid token.

### 10.2. Layered Readiness Checking

A reliable sequence:

1. Container is running.
2. Database port is listening.
3. Health endpoint returns success status.
4. Authentication works.
5. Database/bucket is created.
6. A sample write succeeds.
7. A sample query reads back the written point.

Never use `Thread.sleep(5000)` as a readiness check. Fixed sleeps are slow on fast machines and still insufficient on slow CI runners. Use deadline-bounded polling with short backoff and descriptive failure messages.

## 11. Functional Test Suite Checklist

### 11.1. Initialization and Configuration

- Server starts with the exact image/version.
- Database/bucket/organization configuration takes effect.
- Dynamic port and base URL are injected properly into the application.
- Volumes and permissions are valid if testing persistence.
- TLS or HTTP settings match the test profile.

### 11.2. Writing Line Protocol

Verify:

- Measurement/table and tag sets are accurate.
- Field types are accurate, without unintended string/float coercion.
- Spaces, commas, and equals signs in tags/fields are escaped.
- Timestamps and precision are accurate.
- Multi-line batches write accurately.
- Out-of-order data is handled as required.
- Duplicate points merge/overwrite according to InfluxDB semantics.
- Field type conflicts are caught and handled properly by the application.

### 11.3. Queries and Results

- Queries filter by time range.
- Queries filter by tags and fields.
- Aggregates/windows/group-bys return accurate results.
- Queries matching no data return properly formatted empty results.
- Queries use version-appropriate syntax: InfluxQL, Flux, or SQL.
- Query timeouts are handled cleanly.
- Pagination/limit/sort do not drop data if used by the application.

### 11.4. Authentication and Authorization

| Scenario | Expected Outcome |
|---|---|
| Valid token, sufficient permissions | Write/query succeeds |
| Invalid token | HTTP 401 or equivalent auth error |
| Token lacking write permission | Write rejected |
| Token lacking read permission | Query rejected |
| Non-existent database/bucket | Appropriate error; do not assume all APIs auto-create resources |
| Expired/revoked token | Subsequent requests rejected |

Do not use an admin token for every flow. Create read-only and write-only tokens if the app enforces permission separation. Store test tokens in CI secrets/env vars; never print tokens in logs when assertions fail.

### 11.5. Retention, Restarts, and Persistence

Distinguish two test categories:

- **Ephemeral tests:** use `memory` object store or containers without volumes; verify APIs and queries within container lifetime.
- **Persistence tests:** use durable file/object storage and dedicated volumes; write points, stop/restart the container with the same data path and node identity, then query back.

Never infer persistence from tests running with a `memory` object store. On InfluxDB 3 Core with a `file` object store, keep the same node ID across restarts on the same data directory; never mount the same data directory into multiple processes simultaneously.

## 12. Compatibility Testing Across a Version Matrix

A project may support multiple InfluxDB generations or be undergoing migration. Build a CI matrix covering the versions the product commits to supporting.

| Job | Image | Client / Query Under Test |
|---|---|---|
| v1 compatibility | InfluxDB 1.13.2 | v1 Java client, InfluxQL, `/write`, `/query` |
| v2 current | InfluxDB 2.10.1 | v2 Java client, Flux, `/api/v2/write`, `/health` |
| v3 Core | InfluxDB 3.12.3 Core | Native v3 write/query SQL, token auth |
| v3 compatibility | InfluxDB 3.12.3 Core | `/write` or `/api/v2/write` if app uses legacy clients |

Do not run all versions inside one test method by swapping image tags randomly. Each job should pin a single version, produce separate logs, and clearly report the image tag. When bumping versions in CI, run the matrix on both old and new patches to catch breaking changes.

### 12.1. Testing Migration and Compatibility APIs

When migrating workloads from v1/v2 to v3:

- Test v1 clients against `/write` if the app still uses them.
- Test v2 clients against `/api/v2/write` if the app still uses them.
- Test native v3 against `/api/v3/write_lp`.
- Port Flux queries to SQL or InfluxQL; never assume Flux runs on v3.
- Verify database/bucket mapping to v3 databases.
- Check timestamp precision, as compatibility APIs and native v3 obey different rules.

A working compatibility endpoint does not prove every legacy client feature is supported.

## 13. Integrating a Real Application onto a Docker Network

Repository-level integration tests can run the application outside Docker connecting to host-mapped ports. System tests can run the application itself inside a container to exercise real DNS, networking, and configuration.

When containers share a network:

- InfluxDB gets a network alias such as `influxdb`.
- The app connects to `http://influxdb:8086` for v1/v2 or `http://influxdb:8181` for v3.
- Never use host-mapped ports between two containers on the same network.
- Configure health dependencies so the app starts only after InfluxDB is ready.
- Pass tokens via secret mounts or protected environment variables.

If the application runs directly on the host, use the host and mapped port provided by Testcontainers. The two connection modes are not arbitrarily interchangeable.

## 14. Fixture Data and Repeatability

A good test defines inputs and expected outputs upfront.

Example fixture:

```text
temperature,site=lab,device=sensor-01 celsius=22.5,humidity=61.2 1767225600000000000
temperature,site=lab,device=sensor-02 celsius=23.0,humidity=59.8 1767225601000000000
temperature,site=plant,device=sensor-03 celsius=28.1,humidity=52.0 1767225602000000000
```

Fixed timestamps keep query assertions far more stable than calling `now()` everywhere. When relative time logic must be tested, inject a `Clock` into the application to control write timestamps.

Principles:

- Each test knows its exact database/bucket/measurement/table.
- Never depend on data created by an earlier test.
- Never query `last 5m` if CI can run slower than expected; choose controlled time ranges.
- Write the same point multiple times to verify idempotency under real engine semantics.
- Assert both row counts and values, not just HTTP 2xx status.
- Clean up data or containers afterward; never share volumes across builds.

## 15. CI Integration

### 15.1. Prerequisites

Test runners require:

- A JDK compatible with the project.
- Docker Engine or a Docker-compatible runtime supported by Testcontainers.
- Access permissions to the Docker socket/daemon.
- Ability to pull images or access a registry mirror/cache.
- Sufficient CPU, RAM, and disk to run database containers.

Testcontainers manages containers directly; no InfluxDB server needs to be pre-installed on CI runners. However, CI must provide a functioning container runtime.

### 15.2. Optimizing Pipeline Runtime

- Use class-level static containers where test data can be isolated.
- Cache Docker images by pinned tags.
- Run unit tests first to fail fast.
- Run integration/system tests in a dedicated stage.
- Split matrices by version so failures are localized.
- Bound parallelism so containers do not contend for disk/CPU.
- Set startup timeouts based on CI telemetry, not overly tight values.
- Enable reusable containers only when the team understands state-leakage risks; default to clean containers.

### 15.3. Collecting Evidence on Failure

When tests fail, save:

- Image name and tag.
- Container logs.
- Exit code and health state.
- Host and mapped port.
- Startup command/flags used, with secrets removed.
- HTTP status and response body with tokens redacted.
- Request line protocol or query with sensitive data removed.
- Startup duration and write/query timings.

Testcontainers provides APIs to stream/fetch container logs. Use log outputs to separate image startup, configuration, permission, auth, and query failures—rather than printing only application stack traces.

## 16. Common Pitfalls

| Symptom | Root Cause | Fix |
|---|---|---|
| Connection refused even though container is running | Server not ready yet or wrong mapped port | Wait for health and obtain URL/port from container |
| Passes locally, fails in CI | Runtime, Docker permissions, resources, or image pull | Check Docker runtime, logs, and startup timeouts |
| Port 8086/8181 already in use | Hard-coded host port | Use dynamic port mapping |
| InfluxDB 3 returns 401 on `/health` | Health endpoint requires token | Send Bearer token in readiness check |
| v3 fails at startup | Missing node ID, object store, or admin token file | Check serve options and token fixture |
| Data vanishes after restart | Used `memory` object store or missed volume mount | Use file/object store and dedicated volume for persistence tests |
| Query returns empty result | Wrong database/bucket, time range, or timestamp precision | Check fixture, database, and precision |
| Tests interfere with each other | Shared bucket/measurement/volume | Use separate data namespaces or dedicated containers |
| Tests run too slowly | Fixed sleeps or recreating containers constantly | Use wait strategies, sensible static containers, and image caching |
| Flux queries fail on v3 | Flux is unsupported on InfluxDB 3 | Use SQL/InfluxQL or run Flux tests on v2 |
| Specialized container rejects newer image tag | Module only supports setup/APIs within a defined scope | Switch to `GenericContainer` after verifying the image |
| Compose app cannot find InfluxDB | Used `localhost` inside app container | Use service name/network alias and internal port |

## 17. Limitations of Container-Based System Tests

Container tests are valuable but do not replace every form of testing.

- A single InfluxDB container cannot test cluster HA.
- A `memory` object store does not test durability.
- Small fixtures do not represent production cardinality and throughput.
- Local Docker networks do not replicate production DNS, TLS, latency, or packet loss.
- A specialized Testcontainers module does not guarantee support for all versions/editions.

Use staging environments with production-equivalent topologies for load tests, chaos tests, rolling upgrades, failover, backup/restore, and HA. Container tests focus on integration correctness and API contracts.

## 18. Hands-On Exercise: Testing a Temperature Write and Query Flow

### 18.1. Objectives

A service ingests sensor readings, writes them to InfluxDB, and exposes an endpoint querying average temperature by site. Verify:

1. The service connects to the expected server version.
2. Line protocol preserves the `site` tag and `celsius` field.
3. Data is written with expected timestamp precision.
4. Queries return accurate data points within the time range.
5. Under-privileged tokens are rejected.
6. Tests run on CI without pre-installed InfluxDB on the runner.

### 18.2. Choosing the Test Version

- If the service uses the v2 Java client and Flux: use the Testcontainers InfluxDB module with a pinned v2 image.
- If the service uses the v1 InfluxQL client: use the specialized module with a pinned v1 image.
- If the service uses v3/SQL APIs: use `GenericContainer` with InfluxDB 3 Core, an offline admin token file, and a pinned patch image.

Do not swap images across v1/v2/v3 while keeping the same query test untouched. Each generation needs its own test contract.

### 18.3. Running and Verifying

1. Start the container.
2. Wait for the readiness endpoint with proper authentication.
3. Create the database or bucket.
4. Write three fixture points with fixed timestamps.
5. Execute queries through the real service/repository.
6. Assert row count, tags, fields, and average value.
7. Attempt a write with a read-only token and assert rejection.
8. Close clients and let Testcontainers clean up the container.
9. Run the test a second time to prove independence from prior state.

### 18.4. Completion Criteria

| Check | Expected Outcome |
|---|---|
| Container startup | Ready within timeout |
| Database/bucket setup | Matching name and permissions |
| Write fixture | Succeeds with no partial errors |
| Query | Accurate site and time range |
| Data assertions | Accurate point count and values |
| Authorization | Under-privileged token rejected |
| Isolation | Fresh run reads no prior-run data |
| Cleanup | Test container/volume cleaned up per lifecycle |

## 19. Pre-Merge Checklist

### Container Selection

- [ ] Clearly identified InfluxDB version and edition.
- [ ] Verified whether the Testcontainers module supports that generation.
- [ ] Used `GenericContainer` when no matching specialized module applies.
- [ ] Used Compose/Kubernetes when multiple services or clustering are required.
- [ ] Image tag pinned to a specific version.

### Connectivity and Data

- [ ] URL/host/port retrieved dynamically from the container.
- [ ] Readiness verified via the appropriate endpoint.
- [ ] Authentication enabled and tested with test tokens/users.
- [ ] Database/bucket created explicitly.
- [ ] Timestamp precision and fixtures are deterministic.
- [ ] Queries match the server version's supported language.

### CI and Cleanup

- [ ] CI runner has a Docker-compatible runtime.
- [ ] Tests enforce finite timeouts and diagnostic logging.
- [ ] Tests do not share unintended state.
- [ ] Containers/volumes cleaned up after tests.
- [ ] Test secrets excluded from logs and commits.
- [ ] Load/HA tests separated from single-node container integration tests.

## 20. Official References

1. Testcontainers for Java — InfluxDB Module, API and examples for InfluxDB 1.x/2.x: https://java.testcontainers.org/modules/databases/influxdb/
2. Testcontainers for Java — Waiting for containers to start or be ready: https://java.testcontainers.org/features/startup_and_waits/
3. Testcontainers for Java — Docker Compose Module: https://java.testcontainers.org/modules/docker_compose/
4. Testcontainers for Java — Releases and 2.x package changes: https://github.com/testcontainers/testcontainers-java/releases
5. InfluxDB 1 OSS — Install and run InfluxDB using Docker: https://docs.influxdata.com/influxdb/v1/introduction/install/docker/
6. InfluxDB 1 OSS — System Information API and `/ping`: https://docs.influxdata.com/influxdb/v1/api/system-information/
7. InfluxDB 2 OSS — Install using Docker Compose: https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/
8. InfluxDB 2 OSS — Health API: https://docs.influxdata.com/influxdb/v2/api/health/
9. InfluxDB 3 Core — Install and Docker image tags: https://docs.influxdata.com/influxdb3/core/install/
10. InfluxDB 3 Core — Set up, authorization and preconfigured token: https://docs.influxdata.com/influxdb3/core/get-started/setup/
11. InfluxDB 3 Core — Preconfigured admin token file: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/
12. InfluxDB 3 Core — HTTP API write data: https://docs.influxdata.com/influxdb3/core/write-data/http-api/
13. InfluxDB 3 Core — SQL query API: https://docs.influxdata.com/influxdb3/core/api/query-data/
14. InfluxDB 3 Core — Server information and health: https://docs.influxdata.com/influxdb3/core/api/server-information/
