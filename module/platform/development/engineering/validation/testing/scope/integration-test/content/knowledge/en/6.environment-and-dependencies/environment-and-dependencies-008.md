# Managing Proxies, DNS, TLS, and Inter-Container Connectivity

## 1. Why Must Test Environment Connectivity Be Designed?

An integration suite can run smoothly on a local laptop yet fail continuously in CI with `UnknownHostException`, `Connection refused`, `SSLHandshakeException`, or timeouts. These failures do not necessarily lie in business logic: the application may be calling the wrong network address, routing through an unintended proxy, trusting the wrong TLS certificate, or starting before a dependency is ready.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, the goal is learning to design integration tests verifying real interactions among **APIs, services, databases, messaging, and external dependencies**. We practice with **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixtures, transactions, and data isolation toward stable CI suites. This lesson in the **Environment and Dependencies** chapter focuses on connectivity: **proxies, DNS, TLS, and container-to-container networking**.

After this lesson, you will be able to:

- Determine the exact address when test code runs on the host, inside a container, or when a container calls back to a stub on the host.
- Distinguish **container port**, **mapped host port**, **network alias**, and **broker-advertised client address**.
- Configure proxies and internal bypass rules without violating environment network policies.
- Test TLS trust chains, hostname verification, and mTLS reproducibly.
- Use Testcontainers, Spring TestContext, and JUnit to verify real HTTP/DNS instead of hiding problems behind mocks.
- Build a diagnostic workflow and test matrix to reduce spurious CI failures.

**Core rule:** before writing any URL, answer the question **"Where does the client actually execute, and how are DNS and ports resolved from that location?"**.

## 2. Network Map of an Integration Test

Suppose we have an Order application, PostgreSQL, Kafka, and an Inventory API. In tests, PostgreSQL/Kafka/Inventory can run in Testcontainers; the JVM hosting JUnit and Spring Boot can run directly on the host or inside another container. These two setups **do not share the same set of hostnames**.

```mermaid
flowchart TB
    subgraph Host["Host running JUnit / CI runner"]
        JT["JUnit + Spring Boot JVM"]
        PT["Random mapped ports"]
    end
    subgraph Net["Docker network: integration-net"]
        APP["App container (if any)"]
        DB[("postgres:5432")]
        K["Kafka broker"]
        INV["inventory:8080"]
    end
    JT -->|"localhost / Docker host + mapped port"| PT
    PT --> DB
    PT --> K
    PT --> INV
    APP -->|"postgres:5432"| DB
    APP -->|"inventory:8080"| INV
    APP -->|"Kafka internal listener"| K
```

| Where Does the Client Run? | Target to Call | How to Obtain the Right Address | Why? |
| --- | --- | --- | --- |
| JUnit/Spring JVM on host | PostgreSQL Testcontainer | `postgres.getJdbcUrl()` | Testcontainers returns hostname and **mapped host port** for the JVM |
| JVM on host | Inventory HTTP container | `http://` + `inventory.getHost()` + `:` + `inventory.getMappedPort(8080)` | Container port is published to host on a dynamic port |
| App in container on same Docker network | PostgreSQL container | `jdbc:postgresql://postgres:5432/orders` | Containers use **network alias** and **container port** |
| App in container on same Docker network | Inventory container | `http://inventory:8080` | Internal Docker DNS resolves aliases within the same network |
| Container calling HTTP stub running on host | WireMock on host | `http://host.testcontainers.internal:<port>` after exposing host port | `localhost` inside a container is that container itself |
| JVM on host | Kafka Testcontainer | Bootstrap from `kafka.getBootstrapServers()` | Requires broker address advertised properly for host clients |
| App container | Kafka container | Properly configured and advertised internal listener | Kafka returns metadata with broker addresses, not just initial bootstrap |

Examples `postgres`, `inventory`, and `orders` in the table are illustrative aliases/databases, not default hostnames for every Testcontainer. For each dependency, check how its network, alias, exposed ports, and client protocol are configured.

### 2.1. Two Completely Different Meanings of Localhost

`localhost` or `127.0.0.1` represents **the loopback of wherever the program runs**:

- Spring Boot running in a JVM on the host: `localhost` points to the host.
- Spring Boot running inside container `orders-app`: `localhost` points to `orders-app` **itself**, not the PostgreSQL or Inventory container.
- A sidecar or helper container calling `localhost:8080` connects to itself; to reach `inventory`, it needs hostname/alias `inventory` and Inventory's internal port.

Never take a specific container IP from `docker inspect` as permanent configuration. IPs change when containers recreate and may be unreachable under remote Docker setups.

### 2.2. Container Port vs. Mapped Host Port

Suppose an HTTP container listens on port `8080` and Testcontainers maps it to port `32781` on the Docker host:

```text
From JVM on host:                 http://<docker-host>:32781
From container on same network:   http://inventory:8080
```

`32781` is just an example. Always call `getMappedPort(8080)` **after the container starts**; `getHost()` supplies the host address matching Testcontainers' active Docker runtime. Never assume the Docker host is always `localhost` in CI.

## 3. Choose a Stable Topology Before Writing Code

Three common layouts:

| Test Style | Where Does the App Run? | Where Are Dependencies? | When to Use? |
| --- | --- | --- | --- |
| Spring test on host | JUnit's JVM | Testcontainers, HTTP stubs | Persistence, API/service, JVM Kafka client tests |
| Entire app in container | Container on same Docker network | Other containers | Verifying container config, internal DNS, TLS, and deployment-like runtime paths |
| Mixed container and host stub | App in container | Some dependencies in containers, an HTTP stub on host | Testing container client calling simulated servers, fault injection, or debugging |

Prefer the **simplest topology that still verifies the boundary under study**. If the goal is SQL mapping, JVM + PostgreSQL Testcontainers usually suffices; if verifying service-name DNS or proxy config of an app container, the **client must run inside a container**.

Document the topology explicitly in the test class or infrastructure fixture. A test named `ContainerToContainerDnsIT` must actually issue requests **from a container**; calling HTTP from host JUnit does not prove hostname `inventory` resolves inside the Docker network.

## 4. Docker Networks, Aliases, and Service Discovery

Containers sharing a **user-defined Docker network** can reach one another by aliases registered on that network. In Testcontainers Java, create a `Network`, attach containers via `withNetwork(network)`, and name them via `withNetworkAliases("inventory")`.

### 4.1. JUnit Test Proving One Container Really Calls Another

The example below uses WireMock as the Inventory server and Alpine as a client testing DNS/HTTP. Images/tags are examples whose versions must be managed in your project build; JUnit, AssertJ, and Testcontainers imports are omitted:

```java
@Test
void givenSharedDockerNetwork_whenCallingInventoryAlias_thenHttpSucceeds()
        throws Exception {
    try (Network network = Network.newNetwork();
         GenericContainer<?> inventory =
             new GenericContainer<>(
                 DockerImageName.parse("wiremock/wiremock:3.10.0")
             )
                 .withNetwork(network)
                 .withNetworkAliases("inventory")
                 .withExposedPorts(8080)
                 .waitingFor(
                     Wait.forHttp("/__admin/mappings")
                         .forPort(8080)
                         .forStatusCode(200)
                 );
         GenericContainer<?> probe =
             new GenericContainer<>(
                 DockerImageName.parse("alpine:3.20")
             )
                 .withNetwork(network)
                 .withCommand("sh", "-c", "sleep 3600")) {

        inventory.start();
        probe.start();

        var response = probe.execInContainer(
            "wget", "-q", "-O", "-",
            "http://inventory:8080/__admin/mappings"
        );

        assertThat(response.getExitCode()).isZero();
        assertThat(response.getStdout()).contains("mappings");
    }
}
```

A PASS proves the client container can resolve `inventory`, establish a TCP connection to port `8080`, and fetch an HTTP response from another container on the **same network**. The test does not by itself prove HTTPS, proxies, or that the Order app is configured properly—those need separate tests.

`try-with-resources` stops client and server before closing the network. In larger suites, you can share a network/container across a class lifecycle instead of restarting per method; if so, isolate data and stub state and prevent parallel tests from contending over resources.

### 4.2. How Does a Host JVM Call That Same Container?

Once `inventory.start()` succeeds, an HTTP client in the host JVM uses:

```java
String baseUrl = "http://" + inventory.getHost()
    + ":" + inventory.getMappedPort(8080);

String mappingsUrl = baseUrl + "/__admin/mappings";
// Call via RestClient, HttpClient, or test client.
```

This address is valid **from the host JVM**. Never copy `baseUrl` directly into an application container's configuration expecting it to work; an app container needs an endpoint reachable from its own network.

### 4.3. Docker Compose Service Names

When using Compose with services `order-app`, `postgres`, and `inventory` on the same Compose-managed network, services normally resolve by service name. Illustrative example:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: integration
      POSTGRES_PASSWORD: integration-only
  inventory:
    image: wiremock/wiremock:3.10.0
  order-app:
    image: orders-app:integration-test
    environment:
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/orders
      INVENTORY_BASE_URL: http://inventory:8080
```

This is a topology example assuming image `orders-app:integration-test` has been built. Real setups must add healthchecks/readiness, test-appropriate credentials, and app configuration. **Container creation order does not prove dependencies accept connections yet.** Use proper service wait strategies/healthchecks and bounded startup retries.

### 4.4. Calling a Host Service from Inside a Container

If the HTTP stub runs in the JUnit JVM while the app runs in a container, Testcontainers supports:

```java
// WireMockServer stub is started and listening on a port.
int stubPort = inventoryStub.port();

// Call before starting containers that need the host address.
Testcontainers.exposeHostPorts(stubPort);

String containerSideUrl =
    "http://host.testcontainers.internal:" + stubPort;

// Pass containerSideUrl into the app container's Inventory client config.
```

`host.testcontainers.internal` is the path Testcontainers provides when exposing host ports to containers; do not equate it with `host.docker.internal`, which varies by Docker environment and OS. If the app runs directly on the host, just use `inventoryStub.baseUrl()`—the container → host path is unnecessary.

## 5. Internal DNS: Catching Errors Where They Happen

**DNS is a property of the client and its network namespace.** The host OS may not know `inventory`, while containers on the same network resolve it cleanly. Conversely, a container may fail to resolve an enterprise internal service name due to DNS or proxy policies.

Common errors:

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| `UnknownHostException: inventory` in host JVM | Alias `inventory` exists only on the Docker network | Confirm whether app runs on host or container; use mapped host address |
| Container cannot resolve `inventory` | Different networks, wrong alias, target container not attached | Check network membership and aliases |
| Container resolves name yet TCP is refused | Wrong internal port or process not listening | Check `container port`, bind address, readiness |
| Container resolves external name yet times out | Network path, firewall, proxy, unresponsive service | Trace path from inside that client container |
| Host reaches HTTPS yet container reports DNS failure | Resolver/config differs between host and Docker | Run DNS probe in the same network as the app |

### 5.1. Testing DNS and HTTP from a Diagnostic Container

The commands below are examples for a **utility container** attached to the same network as the app, without requiring production images to bundle `curl`/`nslookup`:

```sh
nslookup inventory
nslookup postgres
wget -S -O - http://inventory:8080/__admin/mappings
```

If an image lacks those tools, attach a small debug container to the same network; do not modify production images just for diagnostic commands. Observe both DNS lookup and TCP/HTTP connection outcomes, since a passing `nslookup` **does not prove** the port or service is ready.

### 5.2. Aliases, Localhost, and Names Used in TLS

If an internal URL is `https://inventory:8443`, the server certificate must include DNS name `inventory` in its **Subject Alternative Name (SAN)** or match the actual hostname used. Succeeding DNS resolution with a hostname missing from SAN still fails the TLS handshake. Never bypass missing certificates by disabling hostname verification.

### 5.3. DNS Caching and Recreated Services

Containers or services can recreate and receive new IPs. Clients must connect via stable hostnames/aliases; DNS caches and connection pools must behave sensibly when endpoints change. When debugging intermittent failures, check connection pools holding stale sockets, runtime/client DNS TTLs, and post-restart readiness instead of hardcoding new IPs as a quick fix.

## 6. Proxy Management: Who Uses a Proxy and When?

In enterprise environments, proxies commonly handle outbound traffic. Yet integration test dependencies live on Docker networks or localhost; if proxy config lacks bypasses, requests to `http://inventory:8080` may be sent to an external proxy that cannot resolve internal hostname `inventory`.

Distinguish **three separate configuration layers**:

1. **Docker daemon/engine or container runtime:** may use a proxy for image pulls, registries, and daemon calls. This is separate from the application's proxy.
2. **Container process:** environment variables `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (or lowercase) can affect tools/clients **that honor them**.
3. **Java HTTP client in the app:** never assume every JDK, Apache HttpClient, OkHttp, Reactor Netty, or RestClient automatically honors `NO_PROXY`. Verify how the library and request factory configure proxies.

Example environment variables for a **container that needs a proxy for internet access** while calling test-network dependencies directly:

```yaml
environment:
  HTTP_PROXY: http://proxy.example.test:3128
  HTTPS_PROXY: http://proxy.example.test:3128
  NO_PROXY: localhost,127.0.0.1,postgres,inventory,host.testcontainers.internal
```

The proxy hostname above is illustrative. Libraries vary in support for wildcards, CIDRs, casing, or reading `NO_PROXY`; verify against your real client. Never store proxy credentials in repositories or test logs. If an integration test environment needs no proxy, use an isolated network and configure the app without unnecessary proxy settings.

### 6.1. Java Proxy Bypass Differs from NO_PROXY

Some HTTP clients rely on Java system properties such as:

```text
-Dhttp.proxyHost=proxy.example.test
-Dhttp.proxyPort=3128
-Dhttps.proxyHost=proxy.example.test
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|postgres|inventory
```

This configuration is **conditional on the Java client**; `http.nonProxyHosts` uses `|` delimiters and not all HTTP libraries honor system properties. For Reactor Netty or HTTP clients with custom `ProxySelector`s, configure via the corresponding API. Never just set `NO_PROXY` and assume the app bypasses the proxy.

Add a test: place an HTTP proxy stub with a request journal, call `inventory`, and verify **the request hits Inventory directly** without appearing at the proxy. If the app must use a proxy for an external domain, write a separate test confirming the proxy receives that request. Both paths must be configured and verified independently.

### 6.2. Proxy Error Scenarios

| Scenario | What to Distinguish |
| --- | --- |
| HTTP 407 Proxy Authentication Required | Authentication failure with the proxy, not Inventory returning 407 |
| HTTP 502/504 from proxy | Error along proxy or upstream path; identify which component generated the response |
| Proxy cannot resolve `inventory` | Internal request routed wrongly, even though Docker DNS works |
| TLS-inspecting proxy | Proxy-signed certificate differs from origin server CA; requires explicit trust policy |
| Proxy rejects CONNECT | Cannot establish HTTPS tunnel; not an Inventory HTTP 503 |

Logs/traces should show target URL, whether a proxy was used, redacted proxy endpoint, HTTP status, and exception class. Never include usernames/passwords, `Proxy-Authorization`, or access tokens in CI reports.

## 7. TLS: Encryption, Trust, and Hostnames

Calling `https://inventory:8443` involves more than checking socket connectivity. TLS has multiple steps:

1. DNS resolves `inventory` to an endpoint.
2. TCP connects to the port.
3. Server presents its certificate chain; client validates the chain to a **trusted CA**.
4. Client checks that the **URL hostname** matches the server certificate's SAN.
5. Client and server negotiate a compatible protocol/cipher.
6. With **mutual TLS (mTLS)**, the server also requires the client to prove identity with a client certificate.
7. Only after a valid handshake does the HTTP request occur.

Each step should be recognized distinctly in integration tests: `SSLHandshakeException` from a missing CA differs from a hostname mismatch, and both differ from HTTP 401/403 after a valid TLS handshake.

### 7.1. Test CA, Truststore, and Keystore

In test environments, create a **test Certificate Authority (CA)**, issue a server certificate with SAN `inventory`, and place the CA into the client's truststore. When mTLS is required, the client also uses a keystore containing a client certificate and private key signed by a test CA accepted by the server.

Distinguish clearly:

| Component | Purpose | Used By |
| --- | --- | --- |
| Server certificate + private key | Proves server identity; enables HTTPS | Inventory container |
| CA certificate / truststore | Verifies server certificate chain | App calling Inventory |
| Client certificate + private key | Proves client identity in mTLS | App calling Inventory |
| Server truststore for client CA | Verifies client certificates in mTLS | Inventory container |

Example JVM/system properties when HTTP clients use default JSSE:

```text
-Djavax.net.ssl.trustStore=/app/certs/it-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<test-secret>
```

`<test-secret>` is merely a placeholder. Keep real secrets out of code, logs, and repo docs. For clients configuring custom SSL contexts, inject trust material through client configuration instead of assuming every library reads JVM default truststores. For mTLS, also configure client keystores/key passwords per the library in use.

### 7.2. Hostname Verification in a Docker Network

Suppose a certificate only lists SAN `localhost`. The app container calls `https://inventory:8443`: DNS succeeds, yet TLS fails because the hostname is `inventory`. Proper remedies:

- Issue a test certificate containing SAN `DNS:inventory` for container → container traffic.
- If the host JVM uses a mapped endpoint with a different hostname (such as Docker host or `localhost`), the certificate must also cover that hostname, or run a dedicated endpoint/certificate for host → container traffic.
- Use actual hostnames in URLs; never swap URLs to raw IPs to dodge DNS, as certificate SANs may omit those IPs.

**Never use** `trustAll`, `InsecureTrustManagerFactory`, a `HostnameVerifier` returning `true`, or disabled TLS verification just to make tests pass. Those mask the exact issues this lesson aims to catch.

### 7.3. TLS Test Matrix

| Case | Condition | Expectation |
| --- | --- | --- |
| `TLS01` | Trusted CA, valid SAN | Handshake and HTTP succeed |
| `TLS02` | CA absent from truststore | Client rejects certificate chain |
| `TLS03` | Certificate lacks URL hostname SAN | Client rejects due to hostname mismatch |
| `TLS04` | Expired or not-yet-valid certificate | Client rejects; test time controlled |
| `TLS05` | Server requires mTLS, client has no cert | Handshake fails per server config |
| `TLS06` | Server requires mTLS, client has valid cert | Handshake and request accepted |
| `TLS07` | Client cert from CA untrusted by server | Server rejects client |

Not every suite needs all seven cases. If the system uses one-way HTTPS, focus on `TLS01`–`TLS03`; add mTLS tests only when that is a real contract. Use certificate fixtures with managed lifetimes or generate test certs reproducibly so CI does not unexpectedly turn red on cert expiration.

### 7.4. Difference Between TLS, HTTP Authentication, and Authorization

A successful TLS handshake proves encrypted transport and valid endpoint identity under trust policy; it **does not prove** bearer tokens, API keys, or business permissions are valid. Conversely, HTTP 401/403 can occur right after a completely valid TLS session. Name tests after their exact boundary: `rejectsUntrustedServerCertificate` differs from `returns401ForMissingToken`.

## 8. Kafka and Protocols That Use More Than One URL

With Kafka, connecting to the **bootstrap server** is not enough. Kafka clients receive broker metadata and then open connections to addresses the broker **advertises**. If bootstrap maps to the host yet metadata advertises `kafka:9092` (resolvable only inside Docker network), host-based clients can fail **after initial bootstrap**.

Rules:

- For Spring producers/consumers running in a host JVM: use `kafka.getBootstrapServers()` supplied by Testcontainers for supported Kafka containers/versions.
- For applications running in another container: configure an **internal listener** advertised with a hostname/port reachable from the app container; never copy the host bootstrap URL into a container.
- For multi-listener brokers, map each listener to its matching client type (host vs. internal). Listener APIs and Kafka images can vary across Testcontainers/broker versions; apply configuration matching your exact libraries.
- Verify producer **send/ACK** and consumer **receive/process** against a real broker; do not merely assert TCP connection to bootstrap.

Illustration of both sides:

```text
JVM/JUnit on host:
    spring.kafka.bootstrap-servers = <kafka.getBootstrapServers()>

App inside Docker network:
    spring.kafka.bootstrap-servers = <internal advertised listener>
```

Similarly, other protocols may return additional endpoints after initial handshake or require valid TLS SNI. When testing proxies/DNS, monitor **every connection initiated by the client**, not just the first socket.

## 9. Spring TestContext: Wiring Endpoints at the Right Time

With Spring Boot running in the test JVM, `@DynamicPropertySource` registers Testcontainers URLs and credentials once containers are created:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> inventory =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "inventory.base-url",
            () -> "http://" + inventory.getHost()
                + ":" + inventory.getMappedPort(8080)
        );
    }
}
```

This snippet assumes Spring Boot, JUnit Jupiter, Spring TestContext, Testcontainers PostgreSQL, and GenericContainer dependencies. The app must actually bind `inventory.base-url` into its Inventory HTTP client; if unused, the test could silently hit another default URL.

If your Spring Boot version supports `@ServiceConnection` for the needed container types, it can reduce boilerplate. However, `inventory.base-url` is an app-specific property that still requires explicit wiring. Pick one consistent convention so old config does not silently override new settings.

### 9.1. Beware of the Spring Context Cache

Spring TestContext caches contexts with equivalent configurations. If multiple classes share a context while `@DynamicPropertySource` supplies **new endpoints** per class, the cached context may retain beans initialized with the previous class's container URL. When infrastructure differs across classes:

- Use shared fixtures whose lifetime matches the context lifecycle, or make context configurations explicitly distinct.
- Use `@DirtiesContext` when a context genuinely cannot be reused safely, knowing it increases runtime.
- Never mutate global Java system properties/proxies/truststores across parallel tests without isolating contexts or JVMs.
- Never retain URLs of stopped containers inside live singleton beans.

**Isolation is not just database data:** dynamic endpoints, DNS, SSL contexts, proxy selectors, and connection pools are also state that can leak across tests.

## 10. Readiness Does Not Mean Container Started

`container.start()` guarantees readiness only up to Testcontainers' wait strategy. Yet a process may have opened a port while still unready for business work: PostgreSQL applying migrations, Kafka lacking topics, HTTP service still loading data, or consumers not yet subscribed.

Define three distinct milestones:

1. **Container running:** process/container has started.
2. **Dependency ready:** port/service health/readiness meets chosen criteria.
3. **Workflow ready:** application has loaded schema, connected to broker, subscribed to topics, or prepared required data.

Example waiting on an HTTP health endpoint in Testcontainers:

```java
GenericContainer<?> inventory =
    new GenericContainer<>(
        DockerImageName.parse("wiremock/wiremock:3.10.0")
    )
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp("/__admin/mappings")
                .forPort(8080)
                .forStatusCode(200)
        );
```

With real applications, replace this with meaningful readiness endpoints/behaviors. Never swap readiness checks for `Thread.sleep(5000)`: CI latency fluctuates with CPU, image cache, disk, and network. With Kafka, a ready broker does not prove consumers joined the group; observe consumer readiness or subscription/assignment before publishing events that could be missed.

For databases, preferably run actual production migrations (Flyway/Liquibase) against PostgreSQL containers. Never treat `SELECT 1` as proof that the schema is upgraded.

## 11. Designing Test Cases for Proxies, DNS, TLS, and Internal Connectivity

Build a matrix by **failure point**, **where the client runs**, and **expected behavior**. Each case should vary one primary condition to keep diagnostics sharp.

| Code | Checkpoint | Setup | PASS Evidence |
| --- | --- | --- | --- |
| `NET01` | Host JVM → container | HTTP stub exposing random port | Call via `getHost()/getMappedPort()` succeeds |
| `NET02` | Container → container | Same network, alias `inventory` | DNS and HTTP to `inventory:8080` succeed |
| `NET03` | Container → host | Stub on host, `exposeHostPorts()` | Call to `host.testcontainers.internal` succeeds |
| `NET04` | Wrong network/alias | Client not attached to shared network | Connection refused/unresolved per failure policy; never hits wrong endpoint |
| `NET05` | Dependency unready | Service has not opened readiness | Test waits boundedly without random race failure |
| `DNS01` | Valid/invalid alias | Registered or intentionally bad hostname | Distinguishes DNS failure from TCP failure |
| `PROXY01` | Internal bypass | App has proxy configured, calls `inventory` | Stub receives request directly; proxy journal sees nothing |
| `PROXY02` | Proxied traffic | Call test endpoint outside internal network | Proxy receives request per policy |
| `PROXY03` | Unauthenticated proxy | Proxy returns 407 | App classifies as proxy error, does not blame Inventory |
| `TLS01` | Valid HTTPS | Test CA trusted, SAN matches | TLS handshake + HTTP succeed |
| `TLS02` | Untrusted CA | Truststore missing test CA | Handshake fails; verification not bypassed |
| `TLS03` | Wrong hostname | URL uses alias absent from SAN | Hostname verification rejects |
| `TLS04` | mTLS | Missing/bad/valid client cert | Server accepts valid client cert, rejects invalid ones |
| `KAFKA01` | Broker metadata | Host or container app uses matching listener | Publish + consume succeed after bootstrap |
| `FAULT01` | Inter-container network fault | Proxy/fault injection drops connection | Retries/timeouts and DB state match contract |

**Distinguish infrastructure tests from business integration tests:** `NET02` proves the network path works; `FAULT01` proves the application handles network failures properly. Both are valuable and neither replaces the other.

### Given–When–Then Template for Proxy Bypass

- **Given:** Order application container, Inventory container, and a configured test HTTP proxy; client has a bypass rule for `inventory`.
- **When:** application calls `POST http://inventory:8080/reservations` using its real HTTP client.
- **Then:** Inventory stub records the request with expected path/body/idempotency key; proxy request journal has no matching request; order state updates per response and persists in test PostgreSQL.

### Given–When–Then Template for TLS Hostname Mismatch

- **Given:** HTTPS server has a certificate signed by a trusted test CA whose SAN only lists `inventory.example.test`, while client calls `https://inventory:8443`.
- **When:** client attempts to establish an HTTPS connection.
- **Then:** request is rejected by hostname verification before the HTTP layer; test records the expected TLS error category and writes no success state to the database.

Avoid asserting exact exception message strings, which vary across JDKs, HTTP clients, and OSes. Prefer exception classes/cause chains or application-normalized error categories.

## 12. Simulating Connection Failures at the Right Layer

Different network failures require different simulation techniques:

| What to Test | Appropriate Simulation | Do Not Confuse With |
| --- | --- | --- |
| HTTP 503 | WireMock returns 503 response | Connection refused or DNS failure |
| Slow response | HTTP stub `withFixedDelay` | TCP connect timeout |
| TCP connection reset | Toxiproxy/fault proxy or server closing socket | Valid HTTP 502 |
| DNS not found | Nonexistent alias/domain in controlled resolver | HTTP 404 from service |
| TLS handshake failure | Intentionally wrong test cert/truststore/SAN | 401/403 after TLS |
| Container unready | Readiness endpoint not yet PASS | Container not created |

A proxy like **Toxiproxy** can sit between the app container and Inventory to inject latency, drop connections, or sever links. On internal networks, the app must point to the **proxy endpoint** (proxy alias and port), which forwards to Inventory. If the app still calls `inventory:8080` directly, fault injection has no effect.

```mermaid
flowchart LR
    A["Order app container"] -->|"http://inventory-proxy:8666"| PX["Fault proxy"]
    PX -->|"http://inventory:8080"| I["Inventory HTTP stub"]
    A -->|"persist state"| DB[("PostgreSQL")]
```

Ensure every retry of a scenario traverses the same controlled network path. If the system retries, maintain a stable idempotency key and verify side effects; network timeouts can occur **after** the server already processed the request.

## 13. DNS, Proxies, and TLS in CI

To keep suites reproducible, pipelines must manage environment settings explicitly:

| Item | CI Rule |
| --- | --- |
| Docker runtime | Runner permits Testcontainers to use a Docker-compatible runtime; check permissions and network policy |
| Images | Pin appropriate versions or digests; avoid silently drifting `latest` tags |
| Ports | Use dynamic exposed/mapped ports; never hardcode host ports |
| Networks | Create per-suite networks with short, stable aliases |
| Credentials | Use CI secrets/credentials only when truly needed; never commit into test fixtures |
| Proxies | Distinguish daemon proxy from app proxy; test internal bypasses |
| DNS | Verify resolution from inside the client container, not just from the runner |
| TLS | Appropriate test CA/truststore, accurate SANs; manage certificate lifecycles |
| Spring context | Never reuse stopped endpoints or leaked SSL/proxy state from other classes |
| Container health | Conditional wait strategies/readiness; observe timeouts |
| Test data | Dedicated IDs, topics/groups, and controlled cleanup |
| Artifacts | Save logs, reports, traces, and key state on failure |

### 13.1. Remote Docker, Docker Desktop, and Linux Runners

On a laptop, `inventory.getHost()` may return `localhost`. Yet with a remote Docker daemon or CI running inside containers, hosts/IPs and mapped port reachability can differ. **Never assert that hostname equals `localhost`**; verify reachability against the endpoint Testcontainers supplies.

If the JUnit runner itself runs inside a container, understand that reaching the Docker daemon and reaching mapped ports of sibling containers are **two separate paths**. Mounting the Docker socket or setting `DOCKER_HOST` lets you control the daemon, yet does not automatically guarantee the runner can reach every published port. Network setup must match the execution platform.

### 13.2. When Suites Run in Parallel

- Scope network/alias names properly and let Testcontainers manage lifecycles; avoid alias collisions on the same network.
- Use unique `it-<UUID>` business keys per test case; never wipe shared tables while other tests run.
- With Kafka, use independent topics/consumer groups when needed; prevent old tests from consuming new tests' messages.
- If sharing WireMock/proxies, reset scenarios, request journals, and fault states per test; avoid one test's injected latency spilling into another.
- Never alter JVM-wide `javax.net.ssl.*` or proxy system properties across parallel tests needing different settings. Use client instances with isolated SSL/proxy contexts, or run separate suites/JVMs.
- When stopping containers, ensure no background worker is still calling a vanishing endpoint; enforce ordered cleanup/teardown.

### 13.3. Sufficient Observability to Pinpoint the Failing Layer

A DNS or TLS bug cannot be fixed by raising Awaitility timeouts. Logs should answer:

1. Is the app/client running in the host JVM, runner container, or app container?
2. What is the effective URL, and where did its port come from?
3. Did the request traverse a proxy? If so, which proxy?
4. What did DNS return, and did TCP connect?
5. Did TLS verify the CA and hostname successfully?
6. What was the HTTP status/body (with sensitive data stripped)?
7. After failure, what state did transactions or message processing persist?

For async steps, correlate `orderId`, `eventId`, and correlation ID from API → outbox → Kafka → HTTP. On timeout, attach snapshots of DB state and request journals rather than surfacing only `ConditionTimeoutException`.

## 14. Diagnostic Workflow for a Connectivity Failure in Integration Tests

Follow a bottom-up order to avoid fixing the wrong layer:

```mermaid
flowchart TD
    A["Identify where the client is running"] --> B["Inspect URL / hostname / port"]
    B --> C{"Does DNS resolve?"}
    C -->|No| D["Check network, aliases, resolver"]
    C -->|Yes| E{"Does TCP connect?"}
    E -->|No| F["Check port, bind, readiness, proxy/firewall"]
    E -->|Yes| G{"Is TLS enabled?"}
    G -->|Yes| H["Check CA, SAN, SNI, mTLS"]
    G -->|No| I["Check HTTP and business contract"]
    H --> I
    I --> J["Cross-check DB / message / retry state"]
```

### Scenario A: Works on Laptop, CI Reports UnknownHostException

The CI test app runs in the host JVM, yet uses `http://inventory:8080`, whose DNS alias exists only inside the Docker network.

**Solution:** use `inventory.getHost()` and `getMappedPort(8080)` for host JVMs. If the app is meant to run in a container, attach it to the same network and use alias `inventory`.

### Scenario B: Container Calling localhost:5432 Gets Connection Refused

Inside the app container, `localhost` is the app container itself. PostgreSQL lives in another container.

**Solution:** place both containers on a shared network, configure `jdbc:postgresql://postgres:5432/orders`, and verify PostgreSQL is listening/ready. If host JUnit JVM also queries the DB, use its separate mapped port.

### Scenario C: DNS and TCP Succeed Yet TLS Reports PKIX Path Building Failed

The app reached the server yet could not build a trust path from the certificate chain to a valid CA.

**Solution:** verify the server presents the right certificate chain, the truststore actually used by the HTTP client, CA presence, and cert validity period. Never disable verification to make tests pass. For **hostname mismatch**, fix SAN/hostname; adding a CA cannot fix a mismatched hostname.

### Scenario D: Proxy Returns 502 When Calling Internal Hostname

The client is routing requests through a corporate proxy because `NO_PROXY` or Java proxy bypass had no effect; the external proxy cannot reach Docker hostname `inventory`.

**Solution:** verify the real HTTP client honors bypasses, configure `inventory`/service names properly, then use both proxy journal and Inventory stub journal to prove traffic took the direct path.

### Scenario E: Kafka Bootstraps Yet Consumer Receives No Events

The client reached the bootstrap port, yet broker metadata advertised an unreachable address or the consumer had not subscribed. Topic/group/offset mismatches can also cause this.

**Solution:** read broker/client metadata/logs, inspect advertised listeners, topics, and consumer assignments. Use real Testcontainers producers/consumers and wait on outcome conditions via Awaitility; never treat TCP bootstrap connect as end-to-end Kafka PASS.

## 15. Designing Tests from Connectivity Up to Business Behavior

An integration suite can grow in layers to stay cheap and easy to diagnose:

| Test Layer | Goal | Meaningful Assertion |
| --- | --- | --- |
| **Network smoke** | Containers resolve aliases/connect sockets | DNS lookup + HTTP request succeeds |
| **HTTP adapter IT** | Spring HTTP client uses right proxy/TLS/base URL | Request reaches stub; TLS succeeds/fails by exact class |
| **Persistence IT** | PostgreSQL Testcontainers, schema, transactions | Data written/read accurately after flush/commit |
| **Messaging IT** | Kafka listener/producer with topology-matched listeners | Event published, consumed, and side effect persisted |
| **Failure IT** | Controlled faults in proxy, DNS, TLS, or network | Faults classified; retries/idempotency and DB state valid |
| **Full-flow IT** | API → DB/outbox → Kafka → HTTP → DB | Final business state matches across boundaries |

For example, if ordering calls Inventory, a network smoke test can pass while the business flow still fails due to wrong JSON contract, timeout policy, or transaction bugs. Hence **network testing is necessary, not sufficient** to certify integration flows.

### Transaction and Network Timeout Scenario

If an app calls Inventory inside an open PostgreSQL transaction, HTTP timeouts can hold DB connections/locks open for long durations. A test should verify:

- HTTP client wait duration and retry cap.
- Order state, outbox, and retry metadata committed/rolled back properly after failure.
- No duplicate inventory reservations when connection drops after the provider succeeded.
- HTTP/server/Kafka tests running on non-JUnit threads are not rolled back automatically by `@Transactional` on the test method.

When uncertain whether the provider completed a request, use a **stable idempotency key** or reconciliation per contract. Never treat a timeout as proof that "the request never reached the server."

## 16. Practice Exercise and Completion Criteria

### Practice Exercise

Design a test suite for Order calling Inventory over HTTPS and PostgreSQL via Testcontainers:

1. Start PostgreSQL and an Inventory HTTP stub in an isolated environment; create one JVM-host → mapped-port test and one container → container alias `inventory` test.
2. Add an HTTP stub running on the host, using `Testcontainers.exposeHostPorts()` so the app container calls `host.testcontainers.internal`.
3. Configure test proxies: an internal endpoint must bypass the proxy while another endpoint intentionally routes through it. Verify request journals on both sides.
4. Issue a valid test certificate for hostname `inventory`; verify successful HTTPS, then test untrusted CA and hostname mismatch without disabling TLS verification.
5. Add a Kafka Testcontainers test: host JVM uses `getBootstrapServers()`; if adding an app container, ensure the internal listener advertises its reachable address.
6. Use JUnit/Awaitility to assert post-commit business state when Inventory drops connections, keeping the idempotency key constant across retries.
7. Rerun the suite in CI with dynamic ports, unique IDs, and diagnostic logs, tracing failures by DNS, TCP, TLS, HTTP, or business contract.

### Self-Check Questions

1. Why does `http://inventory:8080` work inside an app container yet fail to resolve in a host JUnit JVM?
2. What is the difference between `container.getMappedPort(8080)` and `8080` inside the Docker network?
3. Why does `NO_PROXY=inventory` not guarantee every Java HTTP client bypasses the proxy?
4. When TLS reports an untrusted certificate chain, how does fixing the truststore differ from fixing certificate SANs?
5. Why can a Kafka producer succeed at bootstrap yet fail during publish?
6. When CI uses a remote Docker host, why should mapped ports never hardcode `localhost`?
7. When WireMock returns `503`, are you testing connection refused or DNS failure? Why or why not?
8. If a JUnit method has `@Transactional`, why can HTTP/consumer threads still commit data that the test does not roll back?

### Evaluation Checklist

- [ ] Every URL is written for **where the client actually runs**.
- [ ] Containers on the same network use aliases/container ports; host JVMs use addresses/mapped ports from Testcontainers.
- [ ] Never hardcode container IPs or dynamically assigned host ports.
- [ ] Container → host calls use supported mechanisms configured before the consuming container starts.
- [ ] DNS is verified from the right container/network, not only from the runner.
- [ ] Docker daemon proxy, container process proxy, and Java HTTP client proxy are distinguished clearly.
- [ ] Internal bypasses and intentionally proxied external endpoints are both tested.
- [ ] TLS certificate chains, SAN/hostnames, and mTLS are tested without disabling verification.
- [ ] For Kafka, metadata/advertised listeners match host/container client placement.
- [ ] Appropriate wait strategies/readiness probes exist; no fixed sleeps replacing readiness checks.
- [ ] Fixtures, networks, stubs, proxies, and SSL client state have isolated lifecycles in CI.
- [ ] On failure, logs show whether the error happened at DNS, TCP, proxy, TLS, HTTP, or business logic.
- [ ] Business assertions verify committed data, retry/idempotency, and final multi-component outcomes.

## 17. Summary

Managing proxies, DNS, TLS, and internal connectivity is foundational to reliable integration tests: **for the same dependency, the right address changes depending on where the client runs**. Testcontainers provides containers, network aliases, mapped ports, and resource lifecycles; Spring TestContext wires dynamic endpoints into beans; JUnit/Awaitility verifies outcomes. Check connectivity layer by layer before blaming business logic, keep proxy/TLS policies properly configured and tested, and follow through with transaction, messaging, and end-state assertions. Doing so turns elusive environment bugs into deliberate, repeatable, diagnosable CI tests.
