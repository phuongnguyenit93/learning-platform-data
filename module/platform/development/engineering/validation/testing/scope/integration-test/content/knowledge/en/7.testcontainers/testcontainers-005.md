# Dynamic Ports, Network Aliases, and Container-to-Container Communication

> **Chapter:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Design integration tests to verify real interactions between APIs, services, databases, messaging, and external dependencies. Apply JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **container internal port**, **host mapped port**, **host address**, and **network alias**.
2. Use `withExposedPorts`, `getHost`, `getMappedPort`, and specialized accessors like `getJdbcUrl` when the test JVM calls a container.
3. Create an isolated Docker network via `Network.newNetwork()`, assign aliases with `withNetworkAliases`, and connect containers using **alias + internal port**.
4. Distinguish configuration when Spring Boot runs in the test JVM versus when the application runs inside a container.
5. Control readiness, container/network lifecycles, Kafka advertised listeners, and data isolation when running in CI.
6. Diagnose `Connection refused`, `UnknownHostException`, wrong mapped ports, and cross-network communication errors.

## 1. Three Addresses That Cannot Be Used Interchangeably

PostgreSQL in a container typically listens on **port 5432 inside the container**. When that port is published, Docker forwards from **a dynamically assigned host port** to container port 5432. Another container on the **same Docker network** can call PostgreSQL via its **network alias and internal port**, without needing to know the host port.

Suppose Testcontainers starts PostgreSQL and Docker happens to assign host port `32781` (just an example; the actual number changes per run).

| Where is the client? | Suitable endpoint | Explanation |
|---|---|---|
| JUnit JVM on the host | `db.getHost()` + `db.getMappedPort(5432)` | Goes through the Docker-published port; never assume the address is always `localhost` |
| Spring Boot running in the JUnit JVM | `db.getJdbcUrl()` | `PostgreSQLContainer` accessor constructs a JDBC URL usable from the host |
| App in a container on the same Docker network | `orders-db:5432` | `orders-db` is the DNS alias; 5432 is the internal port |
| Container on another network, not attached | Cannot call `orders-db:5432` by default | Aliases only resolve within the attached network |
| PostgreSQL process inside the DB container | `localhost:5432` | `localhost` refers to the DB container itself |

```mermaid
flowchart LR
    J["JUnit/Spring on host"] -->|"host + mappedPort"| H["Docker host"]
    H -->|"forward"| PG[("PostgreSQL :5432")]
    subgraph N["Dedicated Docker network"]
      APP["Orders app container"] -->|"orders-db:5432"| PG
    end
```

**Core rule:** from **host to container**, use **host address + mapped port**. From **container to container on the same network**, use **network alias + internal port**. Container A's `localhost` never automatically points to Container B.

## 2. Dynamic Ports in Testcontainers

With `GenericContainer`, `withExposedPorts(80)` requests publishing **internal port 80** to the host on a dynamic port. After the container starts, `getMappedPort(80)` returns the host port; `getHost()` returns the address Testcontainers determined for JVM access.

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;
import java.net.URI;
import static org.assertj.core.api.Assertions.assertThat;

class MappedPortIT {
    @Test
    void hostJvmUsesActualMappedPort() {
        try (GenericContainer<?> web = new GenericContainer<>(
                DockerImageName.parse("nginx:1.27-alpine"))
                .withExposedPorts(80)
                .waitingFor(Wait.forHttp("/").forPort(80))) {

            web.start();
            String host = web.getHost();
            int mappedPort = web.getMappedPort(80);
            URI endpoint = URI.create("http://" + host + ":" + mappedPort);

            assertThat(mappedPort).isPositive();
            assertThat(endpoint.getScheme()).isEqualTo("http");
            // Send an HTTP request to endpoint when verifying the application.
        }
    }
}
```

This **illustrative snippet** requires JUnit 5, AssertJ, Testcontainers, and a container runtime. It demonstrates how to retrieve the endpoint; checking HTTP payload behavior requires adding an HTTP client and business assertions.

Common mistakes:

```java
// Wrong: 80 is the container's internal port, not necessarily the host port.
String wrongUrl = "http://localhost:80/";

// Wrong: the mapped port does not exist before the container starts.
int beforeStartup = web.getMappedPort(80);
```

`getMappedPort` is only valid after the container has started. With remote Docker, WSL, Docker Desktop, or CI runners, `getHost()` may not be `localhost`. Never construct URLs by guessing addresses.

### Distinguishing Dockerfile EXPOSE, Exposed Ports, and Networks

- `EXPOSE 5432` in a Dockerfile documents the expected port; it does not allocate a fixed host port.
- `withExposedPorts(5432)` tells Testcontainers to publish that container port to the host on a mapped port.
- `withNetwork(network)` attaches the container to a Docker network.
- `withNetworkAliases("orders-db")` assigns a DNS name inside the network. This name **does not automatically become a hostname resolvable by the host JVM**.

If two containers only need to talk **within the same network**, the receiving container **does not need to publish its port to the host** for the peer container to call its listening internal port.

### Why Not Pick a “Free Port” Yourself?

```java
// Do not use this pattern to reserve a port for another server.
try (ServerSocket socket = new ServerSocket(0)) {
    int candidate = socket.getLocalPort();
    // After closing the socket, another process can claim candidate.
}
```

This creates a race between checking and using the port (*time of check to time of use*). Let **the server itself** bind port 0, or let Testcontainers assign a dynamic mapped port and read the result.

## 3. Network Aliases: Connecting Containers on the Same Network

`Network.newNetwork()` creates a scoped Docker network. Containers that wish to join must call `withNetwork(network)`. DNS aliases can be assigned using `withNetworkAliases("orders-db")`.

```mermaid
flowchart LR
  subgraph N["Integration suite network"]
    API["orders-api"] -->|"jdbc:postgresql://orders-db:5432/orders_it"| DB[("PostgreSQL")]
    API -->|"http://inventory-mock:8080"| HTTP["Inventory stub"]
    API -->|"matching internal listener"| K[("Kafka")]
  end
  TEST["Test JVM on host"] -->|"API host + mappedPort"| API
```

| Address | Where used | Condition |
|---|---|---|
| `orders-db:5432` | API container | DB has alias `orders-db` and listens on 5432 |
| `inventory-mock:8080` | API container | Stub has alias and listens on 8080 |
| `app.getHost():app.getMappedPort(8080)` | Test JVM | API container published port 8080 to host |
| `kafka:9092` | Kafka client inside network | Broker must advertise a listener reachable from the network |

A network alias is valid within the attached network. Two suites using **two separate networks** can both use the alias `orders-db` without DNS collisions. Avoid assigning the same alias to multiple containers **within the same network** when tests need to reach one specific dependency.

Do not use dynamic container names or Docker IDs as substitutes for explicitly configured aliases. A dedicated network separates **names and network paths**, yet it does not automatically isolate data if multiple suites still connect to a shared database or Kafka broker.

## 4. Hands-On Code: Two Containers Talking via Alias

An Nginx container serves HTTP on internal port 80; an Alpine container uses `wget` to call it. Nginx is published to the host to illustrate both directions. Alpine publishes no ports because it acts only as a client inside the network.

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.Container;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.assertThat;

class ContainerNetworkIT {
    @Test
    void resolvesAliasOverSharedNetwork() throws Exception {
        Network network = Network.newNetwork();

        GenericContainer<?> web = new GenericContainer<>(
                DockerImageName.parse("nginx:1.27-alpine"))
            .withNetwork(network)
            .withNetworkAliases("web")
            .withExposedPorts(80)
            .waitingFor(Wait.forHttp("/").forPort(80));

        GenericContainer<?> client = new GenericContainer<>(
                DockerImageName.parse("alpine:3.20"))
            .withNetwork(network)
            .withCommand("sh", "-c", "sleep 3600");

        try {
            web.start();
            client.start();

            // From host JVM: host address + mapped host port.
            String hostUrl =
                "http://" + web.getHost() + ":" + web.getMappedPort(80);
            assertThat(hostUrl).startsWith("http://");

            // From Alpine container: alias + Nginx internal port.
            Container.ExecResult result = client.execInContainer(
                "sh", "-c", "wget -qO- http://web:80/");

            assertThat(result.getExitCode()).isZero();
            assertThat(result.getStdout()).contains("Welcome to nginx!");
        } finally {
            client.stop();
            web.stop();
            network.close();
        }
    }
}
```

A PASS proves that **DNS alias `web` and HTTP over the internal port** work between the two containers. The host port may vary between runs without affecting the `web:80` connection. This snippet relies on `wget` included in Alpine and Nginx's default page; when swapping images, adjust endpoints, tools, and readiness checks accordingly.

**Limitation:** `Welcome to nginx!` does not verify order business logic, database transactions, or Kafka. In real systems, replace Nginx with the API image under test and assert observable business states.

## 5. Spring Boot Running in the Test JVM: Using PostgreSQLContainer

When JUnit and Spring Boot run on the host, configure the datasource using accessors from the PostgreSQL container. Never use a network alias as a hostname inside the host JVM.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderPersistsInPostgres() {
        String requestId = UUID.randomUUID().toString();
        var request = Map.of("requestId", requestId,
                             "sku", "BOOK-001", "quantity", 2);
        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId);
        assertThat(count).isEqualTo(1);
    }
}
```

**Code is for illustration:** the application needs `POST /orders`, schema/migrations, valid SKU fixtures, JUnit/Spring/JDBC/AssertJ/Testcontainers dependencies, and a container runtime. If the app calls an Inventory HTTP provider, a corresponding stub must be set up. This tests HTTP → Spring → real PostgreSQL, and does not yet verify Kafka or email.

Spring TestContext obtains `db.getJdbcUrl()` from the container to connect through the **mapped host port**. `RANDOM_PORT` lets the HTTP server also use a dynamic host port; `TestRestTemplate` targets the right server automatically. Never hardcode `localhost:5432` or `localhost:8080`.

### Transactions and Isolated Data

When HTTP requests run on a server thread, business transactions can commit independently. `@Transactional` on the test method does not automatically roll back data committed by the HTTP server. Generate a unique `requestId`, query by exact keys, and perform scoped cleanup. To prove rollback of an order/outbox, induce an error **before commit inside the same database transaction** and inspect state after the request; do not induce a Kafka publish error after commit and expect DB rollback.

## 6. When the Application Also Runs Inside a Container

If Orders API runs as a container sharing a network with PostgreSQL, the API container's datasource must use **network alias + internal port**:

```text
Network: testNetwork
PostgreSQL alias: orders-db
PostgreSQL internal port: 5432
Database: orders_it

SPRING_DATASOURCE_URL=jdbc:postgresql://orders-db:5432/orders_it
SPRING_DATASOURCE_USERNAME=it
SPRING_DATASOURCE_PASSWORD=it
```

A configuration snippet with Testcontainers:

```java
Network network = Network.newNetwork();

PostgreSQLContainer<?> db =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withNetwork(network)
        .withNetworkAliases("orders-db")
        .withDatabaseName("orders_it")
        .withUsername("it")
        .withPassword("it");

// app: GenericContainer of the Orders API image provided by the project.
app.withNetwork(network)
   .withExposedPorts(8080)
   .withEnv("SPRING_DATASOURCE_URL",
       "jdbc:postgresql://orders-db:5432/orders_it")
   .withEnv("SPRING_DATASOURCE_USERNAME", "it")
   .withEnv("SPRING_DATASOURCE_PASSWORD", "it");

db.start();
app.start(); // Include a Wait strategy for real app readiness.
```

This is a **configuration fragment**, not a standalone runnable class: `app` must be initialized with the project's actual image; after tests, stop app and DB and close the network even on failure. The `it` credential is solely for test examples.

Distinguish both directions:

- **Test JVM → API container:** `app.getHost()` + `app.getMappedPort(8080)`.
- **API container → DB container:** `orders-db:5432`.

Do not pass the host-side `db.getJdbcUrl()` into the API container when the API shares a Docker network with the DB. That URL contains host port mappings meant for a different network vantage point.

## 7. HTTP Stub Containers and Services Running on the Host

### HTTP Stub Also Inside the Docker Network

Suppose the Orders API container must call the Inventory API. You can replace Inventory with an HTTP stub container aliased `inventory-mock`. The application uses the endpoint:

```text
INVENTORY_BASE_URL=http://inventory-mock:8080
```

The prerequisite is that **the Inventory stub listens on port 8080 inside its container** and joins the same network as Orders API. If the test JVM needs to register stub responses over HTTP, publish the stub's admin port to the host and use `getHost()` + `getMappedPort(internalPort)`.

**Dynamic ports only solve socket collisions.** If tests share a single HTTP stub instance, mappings, request journals, and scenario states can still cross-contaminate. Use dedicated stubs or proper reset/coordination mechanisms, and assert requests by correlation ID.

### Container Needing to Call a Service on the Host

This is the reverse direction: a container needs to call an HTTP stub/server **running inside the JVM or on the host machine**. `localhost` inside a container is not the host's localhost; depending on platform, `host.docker.internal` also varies in availability.

In supported Testcontainers Java setups, you can expose host ports to containers:

```java
// hostStub is already started and bound to a dynamic host port.
int hostPort = hostStub.port();
Testcontainers.exposeHostPorts(hostPort);

// The client container is started after exposing the host port.
String urlForContainer =
    "http://host.testcontainers.internal:" + hostPort;
```

This is an illustrative snippet: `hostStub` is a test-managed HTTP server; requires importing `org.testcontainers.Testcontainers`. Ensure the host service is already listening and host-port exposure is supported by the Docker/CI environment before the client container uses the URL. Do not use this approach if both server and client can already communicate directly over a shared Docker network.

### Connection Matrix by Client Location

| Client | Server | Endpoint to use |
|---|---|---|
| Test JVM on host | PostgreSQL container | `db.getJdbcUrl()` |
| Test JVM on host | API/HTTP stub container | `getHost()` + `getMappedPort(...)` |
| API container | PostgreSQL container on same network | `orders-db:5432` |
| API container | Inventory stub container on same network | `inventory-mock:8080` |
| API container | HTTP stub running on host | Configured host-port exposure mechanism |
| Test JVM on host | Spring Boot server in same JVM | `TestRestTemplate` or actual port via `@LocalServerPort` |

When a connection fails, **first identify where the client is running**, then select the hostname and port. A single URL cannot apply across all connection directions.

## 8. Kafka: Network Alias Alone Does Not Solve Advertised Listeners

A Kafka client connects to a **bootstrap server** to fetch broker metadata. That metadata contains the address the client uses for subsequent connections. If the broker advertises a hostname only resolvable **inside the Docker network** while the client runs **on the host**, or vice versa, the client can connect to bootstrap initially and then fail when accessing brokers.

```mermaid
sequenceDiagram
    participant C as Kafka client
    participant B as Bootstrap listener
    participant M as Broker via advertised address
    C->>B: Connect to bootstrap
    B-->>C: Metadata: broker hostname/port
    C->>M: Connect per metadata
    Note over C,M: Advertised address must be reachable from client location
```

Therefore:

- **Spring Boot running on host:** use the bootstrap URL returned by Testcontainers' Kafka class, e.g., the `getBootstrapServers()` accessor appropriate to the module/version; never hardcode `localhost:9092`.
- **Application inside a Docker network:** needs a listener/advertised listener reachable by the app container. The alias `kafka` does not automatically rewrite metadata advertised by the broker.
- **Both host and containers are clients:** design listeners/configurations for both network vantage points, or use built-in support from the appropriate Testcontainers module.
- **Messaging tests:** a valid connection path still does not prove the consumer processed events; verify topics, serializers, consumer groups, offsets, retries, and final side effects.

When seeing `UnknownHostException` on a Kafka broker hostname even though the bootstrap URL looks right, inspect **advertised listeners and actual client location** before simply increasing timeouts.

## 9. Readiness and Dependency Startup Order

A container being `running` does not necessarily mean the application inside is ready: PostgreSQL may still be initializing or migrations haven't run; an HTTP service may not have bound its socket; Kafka topics/listeners may not be ready.

Testcontainers supports **wait strategies**. For an HTTP image with a `/` endpoint:

```java
GenericContainer<?> web = new GenericContainer<>(
        DockerImageName.parse("nginx:1.27-alpine"))
    .withExposedPorts(80)
    .waitingFor(Wait.forHttp("/").forPort(80));
```

If a real Spring Boot application image exposes a health endpoint:

```java
// Valid only if the application serves /actuator/health on port 8080.
app.waitingFor(Wait.forHttp("/actuator/health").forPort(8080));
```

Pick a health endpoint meaningful to the application; never grab an arbitrary URL and assume it signals readiness. `PostgreSQLContainer` includes DB-specific startup checks, yet **application-applied migrations** may take extra time before business requests can be served.

### Sensible Order for DB + App

1. Create `Network` and configure containers, aliases, and environment variables.
2. Start PostgreSQL; confirm readiness.
3. Start the Orders API container configured with `orders-db:5432`; wait for API readiness.
4. From the test JVM, read `app.getHost()` and `app.getMappedPort(8080)` and send real HTTP requests.
5. Assert the HTTP response and DB/event state at the boundary under test.
6. Stop the app first, DB second; close the network inside cleanup that runs even if tests fail.

**Independent** dependencies can start in parallel to shorten CI, provided readiness is confirmed before use. Do not overuse `Thread.sleep(5000)` because local laptops and CI runners have different speeds.

### For Asynchronous Outcomes

A publisher may emit an event after the HTTP response returns. Use bounded-timeout polling, such as Awaitility:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

The snippet above assumes Kafka, listeners, repositories, and matching fixtures exist. `15` seconds is an illustrative bound; calibrate to CI and system policies. On timeout, fail clearly with event/correlation IDs for diagnosis. To prove duplicate-delivery protection, ensure **redelivery is actually processed or rejected** before verifying side effects do not increase.

## 10. Network Isolation Differs from Data Isolation

Two integration suites can use **two separate Docker networks** with the same alias `orders-db`; DNS will not collide. However, they can still connect to **the same external service or shared database**, so data contention can still happen.

| Resource | Isolation method | What to avoid |
|---|---|---|
| Docker network | `Network.newNetwork()` per class/suite | Duplicate aliases within the same network unintentionally |
| Host port | Dynamic mapped port | Fixed host ports in parallel CI runs |
| PostgreSQL | Dedicated container/schema or rows keyed by `requestId` | `TRUNCATE` on shared tables during parallel runs |
| HTTP stub | Dedicated stub instance or coordinated reset | Resetting mappings while another test sends requests |
| Kafka | Per-suite topic/group when needed; unique `eventId` | Sharing groups across independent tests |
| Local files | JUnit `@TempDir` | Hardcoding `/tmp/...` or `C:\temp\...` |
| Redis/object storage | Dedicated prefix or namespace | `FLUSHALL` or wiping an entire shared bucket |

When testing idempotency, **two requests in the same scenario** must reuse the same key; **different scenarios** need distinct keys. When testing Kafka redelivery, the same event keeps the same `eventId`, while independent events need distinct IDs.

### Spring TestContext Cache and Testcontainers Lifecycle

A `static @Container` in JUnit Testcontainers normally lives for the test class; Spring TestContext may **cache application contexts** across multiple classes. If an old context still holds a datasource URL to a stopped container, the next test can fail with `Connection refused`.

Align container lifecycles with contexts/suites, or ensure contexts are not reused once their dependencies have stopped. `@DirtiesContext` can close contexts in specific cases, but putting it on every class inflates startup times. When changing networks/ports across classes, verify whether Spring actually creates a context with the new configuration.

### Test Transactions Do Not Clean Up All Data

`@Transactional` on a test method can roll back repository actions on the **test thread**. However, HTTP requests sent to a server on another thread can commit their own transactions. Rolling back the test thread **does not delete data committed by the server**. For HTTP integration tests, use unique correlation IDs, key-based cleanup, or destroy dedicated schemas/containers after the suite.

## 11. Diagnostic Table When Containers Cannot Connect

| Symptom | Common cause | Resolution |
|---|---|---|
| `getMappedPort` fails before startup | Container has not started | Read ports only after `start()` |
| Host JVM calling `orders-db:5432` gets unknown host | Docker alias does not resolve on host | Use `db.getJdbcUrl()` or mapped host address |
| App container calling `localhost:5432` gets refused | `localhost` is the app container itself | Use `orders-db:5432` and a shared network |
| App container calling alias gets unknown host | Wrong alias, not joined to network, or DNS scope mismatch | Check `withNetwork`, `withNetworkAliases` |
| Host calling `localhost:5432` misses Testcontainers DB | Host port is not 5432 | Use container accessor |
| Kafka bootstrap connects but broker metadata fails | Advertised listener unreachable from client | Check listeners for host vs. container location |
| DB connection succeeds but query fails | Migration/fixture not ready | Wait for initialization and schema readiness |
| Passes alone, fails in parallel | Fixed port, shared topic/group, broad cleanup | Dedicated namespaces, dynamic ports, unique keys |
| CI/Windows differs from local | Different Docker host, file paths, runtime policies | Use `getHost()`, mapped ports, and environment logs instead of guessing |

### Seven-Step Debugging Workflow

1. **Where is the client?** Host JVM, Orders app container, worker container, or external service?
2. **Where is the server?** Host, container on the same network, or external dependency?
3. **Which layer does the port belong to?** Host mapped port or internal port?
4. **Which DNS does the name belong to?** Testcontainers host address or Docker network alias?
5. **Is the dependency ready?** Socket, health, migrations, listeners, schema/topics.
6. **Is the protocol/contract right?** HTTP auth, URL, TLS, Kafka listener, request mapping.
7. **Is the data independent?** Correlation keys, topics/groups, transactions/cleanup, and parallel tests.

On failure, log hostname, mapped/internal port, alias, shortened container ID, and request/event ID. Never log passwords, tokens, or secrets. These are diagnostic observations for root-causing failures, not a requirement to create extra metadata files.

## 12. Practice: Designing a Topology for Orders API

**Context:** an ordering test suite includes an Orders API container, PostgreSQL container, Inventory HTTP stub container, and Kafka container. The test JVM sends `POST /orders` to Orders API. The API persists order/outbox; a publisher emits `OrderCreated`, and a consumer creates a notification record.

### Tasks

1. Draw the connection paths **JVM → API container** and **API container → PostgreSQL/Inventory**. Label each arrow as mapped port or alias/internal port.
2. Create an isolated Docker network, setting `orders-db` and `inventory-mock` for those two dependencies. Explain why the JVM cannot use `orders-db:5432` by default.
3. Add Kafka and identify the bootstrap URL for the host JVM and the internal listener for the app container. Explain why `withNetworkAliases("kafka")` alone does not solve all advertised-listener issues.
4. Define startup/readiness, cleanup order (containers before network), and log collection on failure.
5. Run two scenarios in parallel with distinct `requestId`/`eventId`. In the idempotency scenario, keep the same ID across retries; never share IDs across different scenarios.
6. Analyze three failures: app using `localhost:5432`, JVM using a Docker alias, and Kafka returning unreachable metadata. State symptoms and fixes.

### Reference Connection Table

| Source | Target | Endpoint | Observable evidence |
|---|---|---|---|
| Host JVM | Orders API container | `app.getHost()` + `app.getMappedPort(8080)` | HTTP response per contract |
| Orders API container | PostgreSQL | `orders-db:5432` | Order/outbox rows after commit |
| Orders API container | Inventory stub | `inventory-mock:8080` | Stub receives matching request |
| Host JVM | PostgreSQL container | `db.getJdbcUrl()` | Scenario state query |
| App container | Kafka container | Properly advertised internal listener | Event published with valid schema |
| Host JVM | Kafka container | Bootstrap URL provided by Testcontainers | Host-side test producer connects properly |

**Passing criteria:** endpoints are chosen by **actual client location**, readiness and lifecycles are clearly explained, and assertions verify business outcomes with isolated data. Swapping one fixed port for another fixed port does not count as an isolation mechanism.

## 13. Checklist Before Bringing Testcontainers Networking into CI

- [ ] Identified which clients/servers run on the host and which containers run in Docker.
- [ ] Host-side clients use `getHost()`/`getMappedPort()` or specialized container accessors.
- [ ] Container-to-container clients use alias + internal port on a shared network.
- [ ] Networks and aliases are explicitly declared; no unintended duplicate names.
- [ ] Mapped ports are read only after containers have started.
- [ ] Spring Boot inside the JVM uses `db.getJdbcUrl()`; containerized apps use alias-based JDBC URLs.
- [ ] Kafka bootstrap and advertised listeners match **each client's location**.
- [ ] Startup order and readiness are controlled; no reliance on fixed sleeps.
- [ ] Fixtures, rows, topics/groups, and request/event IDs are isolated for parallel execution.
- [ ] Spring context caching does not reuse endpoints of stopped containers.
- [ ] Stop containers before closing networks even when assertions fail; cleanup touches only owned data.
- [ ] Logs capture enough connection/correlation info for diagnosis without exposing secrets.
- [ ] Tests assert real side effects at the target boundary rather than merely asserting containers are running.

**Key Takeaway:** **Dynamic ports** handle **host ↔ container** connections; **network aliases** support **container ↔ container** connections within the same Docker network. With Testcontainers, pick endpoints based on where the client runs, wait until dependencies are genuinely ready, and isolate data per scenario. Those practices keep tests verifying real API, database, messaging, and external infrastructure interactions while remaining reliable in CI.
