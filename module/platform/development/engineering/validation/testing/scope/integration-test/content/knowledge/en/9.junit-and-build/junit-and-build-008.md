# Passing Endpoints, System Properties, and JVM Arguments

## 1. The Problem: Which Configuration Actually Reaches Integration Tests?

Integration tests differ from unit tests because they must connect to real or realistic components: HTTP APIs, PostgreSQL, Kafka, HTTP stubs, and sometimes services deployed in staging. Addresses and ports of these components vary across developer machines, CI runners, containers, and pipelines.

A very common mistake is passing `-Dit.base-url=http://localhost:9000` to a Gradle command, yet inside JUnit `System.getProperty("it.base-url")` still returns `null`. Why: **the Gradle process and the JVM running the tests are not necessarily the same process**. Another mistake is typing `localhost:5432` into tests when PostgreSQL Testcontainers maps a dynamic port.

This lesson belongs to the **JUnit and Build** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module's goal is designing integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

After this lesson, learners can:

1. Distinguish **endpoints**, **environment variables**, **Java system properties**, **JVM arguments**, **application arguments**, and **Gradle/Maven build properties**.
2. Pass configuration accurately to the **JUnit test JVM**, not merely to the build process.
3. Configure dynamic endpoints for PostgreSQL/Kafka/HTTP stubs through Spring TestContext and Testcontainers.
4. Distinguish when to pass the URL of the **application under test** vs. URLs of **dependencies called by the application**.
5. Diagnose configuration mistakes and write pipelines free of hardcoded ports, secret leaks, or accidental calls to production.

## 2. Diagramming Processes and Configuration Boundaries

Before picking a `-D` syntax, understand what runs where.

~~~mermaid
flowchart TD
    U["Shell / IDE / CI job"] --> B["Gradle or Maven build process"]
    B --> J["Forked JVM: JUnit + Spring TestContext"]
    J --> S["Spring Boot app started inside test"]
    J --> C["Testcontainers: PostgreSQL / Kafka"]
    J --> W["HTTP stub: WireMock"]
    S --> C
    S --> W
    B -. "Build config; does not automatically become test worker config" .-> J
    R["External staging environment"] -. "Remote HTTP test: it.base-url" .-> J
~~~

In this diagram:

- **Shell/CI** defines environment variables and invokes the build command.
- **Build process** reads Gradle/Maven parameters, configures tasks/plugins, and can spawn separate JVMs to execute tests.
- **Test JVM** hosts JUnit, Spring TestContext, and **its own** system properties.
- **Spring app started via `@SpringBootTest`** can live in the same test JVM while serving HTTP requests on another thread; Spring has its own property resolution rules.
- **PostgreSQL/Kafka containers** or HTTP stubs have their own endpoints, usually assigned dynamically.
- **Externally deployed apps** have a different endpoint from test dependencies.

Most "I passed the property but the test doesn't see it" errors come from **confusing process boundaries**. Most "CI connects to the wrong port" errors come from **confusing network boundaries**.

## 3. Comparing Configuration Channels

| Channel | Example | Who Reads It? | Key Reminder |
| --- | --- | --- | --- |
| **Environment variable** | `IT_BASE_URL=http://test-api:8080` | Process receiving env vars and child processes if inherited/forwarded | Suits CI config and tokens/credentials via secret stores |
| **Java system property** | `-Dit.base-url=http://test-api:8080` | The JVM receiving the flag; read via `System.getProperty` | **Per-JVM** state; must reach the actual test JVM |
| **JVM argument** | `-Xmx768m`, `-ea`, `--add-opens=...` | The JVM at startup | Tunes runtime behavior, not regular business parameters |
| **Application argument** | `--server.port=9090` after `-jar` | `main(String[] args)`, Spring Boot when passed to the app | Does not automatically reach JUnit or other processes |
| **Gradle project property** | `-PitBaseUrl=http://test-api:8080` | Gradle build script | Must be mapped via `systemProperty(...)` or `environment(...)` to the `Test` task |
| **Gradle JVM system property** | `./gradlew -Dit.base-url=... test` | Gradle JVM/daemon per configuration | **Do not assume** it forwards automatically to forked Test JVMs |
| **Maven user property** | `mvn -Dit.base-url=... verify` | Maven build/plugins | Explicitly configure Surefire/Failsafe to forward values to the test JVM |
| **Spring property** | `spring.datasource.url`, `clients.email.base-url` | Spring `Environment` in application context | Can originate from files, env vars, system properties, test annotations, or dynamic sources |
| **JUnit Platform configuration** | `junit.jupiter.execution.parallel.enabled=false` | JUnit Platform/Jupiter | Controls the test engine; does not replace Spring business properties |

Two easily confused concepts:

- `-Dname=value` is a **JVM launch option creating a Java system property**. It is also syntax recognized by Gradle/Maven on the command line, yet which process receives it depends on how the build tool handles it.
- `-Xmx768m` is a **JVM argument** setting max heap. `System.getProperty("Xmx")` is not how you read heap size. Use `Runtime.getRuntime().maxMemory()` to check actual max memory.

### Example: JVM Arguments Before, Application Arguments After

~~~bash
java -Xms128m -Xmx768m -Dspring.profiles.active=it \
  -jar order-service.jar --server.port=9090
~~~

In a shell supporting the line continuation above, `-Xms`, `-Xmx`, and `-Dspring.profiles.active` apply to the JVM launching the app; `--server.port` is an application argument parsed by Spring Boot. When running JUnit via Gradle, do not paste `--server.port` into `jvmArgs` expecting JUnit to parse it.

> On PowerShell/Windows, line continuation differs from Bash. Use a single line or line-continuation syntax matching your shell.

## 4. Identifying Which Endpoint to Pass

A test can involve **three distinct endpoints**:

1. **SUT endpoint** (system under test): address called by the test, such as `https://orders-staging.example.test` when testing an already deployed service.
2. **Dependency endpoint**: PostgreSQL datasource URL, Kafka bootstrap servers, or Email API stub called outbound by the app under test.
3. **Test harness auxiliary endpoint**: WireMock admin/request journal, test-only broker consumer, metrics/test coordination.

| Situation | What to Pass | What Not to Do |
| --- | --- | --- |
| `@SpringBootTest(RANDOM_PORT)` | Spring picks an HTTP port; test uses `TestRestTemplate` or `@LocalServerPort` | Hardcode `http://localhost:8080` for SUT |
| API already running in staging | Pass `it.base-url` so JUnit knows the SUT address | Default to a production URL when property is missing |
| PostgreSQL Testcontainers | Use `postgres.getJdbcUrl()`, username, password via dynamic properties | Assume the container always binds `localhost:5432` |
| Kafka Testcontainers | Pass container's bootstrap servers to Spring Kafka | Hardcode `localhost:9092` in CI |
| Email/Payment HTTP stub | Pass stub URL into Spring outbound client config | Leave real client hitting external service due to missing override |
| SUT runs inside a Docker network | Pick hostname/alias reachable **from the SUT inside that network** | Use host `localhost` to point to another container without mapping |

**Rule:** any passed endpoint must be the address **as seen by the consuming process**. `localhost` inside one container is not `localhost` on the CI host, nor is it automatically another PostgreSQL container's address.

## 5. Gradle: Passing Properties to the Right JUnit JVM

Gradle normally runs tests in one or more **forked test JVMs**. Thus, values present in the Gradle daemon are not automatically present in `System.getProperty` inside JUnit tests.

### 5.1. Example with an Existing `integrationTest` Task

Assume the project already defines a Gradle `Test` task named `integrationTest`. In `build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    // Read Gradle project properties and forward them to the test JVM.
    val baseUrl = providers.gradleProperty("itBaseUrl").orNull
    if (!baseUrl.isNullOrBlank()) {
        systemProperty("it.base-url", baseUrl)
    }

    val timeoutMs = providers.gradleProperty("itConnectTimeoutMs").orNull
    if (!timeoutMs.isNullOrBlank()) {
        systemProperty("it.connect-timeout-ms", timeoutMs)
    }

    // Tune the JVM executing JUnit itself:
    minHeapSize = "128m"
    maxHeapSize = "768m"
    jvmArgs("-ea")
}
~~~

Run command:

~~~bash
./gradlew integrationTest \
  -PitBaseUrl=http://127.0.0.1:9080 \
  -PitConnectTimeoutMs=5000 \
  --tests "com.example.it.OrderApiIT"
~~~

With this configuration:

- `-PitBaseUrl=...` is read by Gradle, then `systemProperty("it.base-url", baseUrl)` passes it into the **test JVM**.
- `System.getProperty("it.base-url")` inside JUnit receives the passed URL.
- `-PitConnectTimeoutMs=5000` maps to `it.connect-timeout-ms`.
- `minHeapSize`, `maxHeapSize`, and `jvmArgs` configure the test task's JVM, not business properties of the API.

**Precondition:** `tasks.named<Test>("integrationTest")` is valid only if that task **is already registered**. If the project only has `test`, use `tasks.named<Test>("test")` and target classes in its source set. Creating a new source set and `integrationTest` task is separate build setup; never assume it exists by default.

### 5.2. Forwarding Gradle `-D` Properties Intentionally

If project convention uses:

~~~bash
./gradlew integrationTest -Dit.base-url=http://127.0.0.1:9080
~~~

Explicitly map the **Gradle process system property** into the task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    val fromGradleJvm = providers.systemProperty("it.base-url").orNull
    if (!fromGradleJvm.isNullOrBlank()) {
        systemProperty("it.base-url", fromGradleJvm)
    }
}
~~~

Without this mapping or an explicit forwarding mechanism, passing `-D` to Gradle **does not guarantee** the JUnit test worker received the property.

### 5.3. Distinguishing Gradle Configuration Scopes

| Syntax / Property | Primary Target | When Used |
| --- | --- | --- |
| `-Pname=value` / `providers.gradleProperty(...)` | Build project configuration | Caller picks environment; build script forwards values |
| `-Dname=value` / `providers.systemProperty(...)` | System property of Gradle's JVM | Build logic reads property or forwards intentionally |
| `systemProperty("name", value)` in `Test` task | JVM running JUnit | Tests/Spring need a specific property |
| `environment("NAME", value)` in `Test` task | Environment of JVM running JUnit | Tests need a specific environment variable |
| `jvmArgs(...)` / `maxHeapSize` in `Test` task | Test worker JVM flags | Heap, module opens, or JVM flags |
| `org.gradle.jvmargs` | Gradle daemon JVM | Tunes build daemon heap/flags, **does not replace `Test.jvmArgs`** |
| `--tests "package.ClassName"` | Test method/class filter | Runs a JUnit subset, **not a JVM arg** |

If a Spring test profile must be activated, either pass `spring.profiles.active` via `systemProperty(...)` on the test task or use `@ActiveProfiles("it")` when the profile is fixed per test class. Avoid doing both in ways that conflict.

### 5.4. Keep Credentials Out of Command Lines When Better Options Exist

URLs carrying tokens, passwords, or API keys should not appear on command lines or in CI logs. When secrets are needed, use your CI secret store to provide **environment variables** (or restricted credential files) to the test process:

~~~kotlin
tasks.named<Test>("integrationTest") {
    val token = providers.environmentVariable("IT_API_TOKEN").orNull
    if (!token.isNullOrBlank()) {
        environment("IT_API_TOKEN", token)
    }
}
~~~

Test code should consume tokens via secure application config without printing raw values in assertion failures, query strings, or logs. Never commit secrets into `application-it.yml`.

## 6. Maven: Configuring Surefire/Failsafe and System Properties

In Maven, unit tests typically run through Surefire, while integration tests go through Failsafe in `integration-test` and `verify`. Crucially, **declare the system properties the test JVM should receive** inside plugin configuration instead of assuming every build parameter propagates automatically.

Example `pom.xml` snippet when Failsafe plugin versions are already managed:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <it.base-url>${it.base-url}</it.base-url>
      <it.connect-timeout-ms>${it.connect-timeout-ms}</it.connect-timeout-ms>
    </systemPropertyVariables>
    <argLine>-Xmx768m</argLine>
  </configuration>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Example command:

~~~bash
mvn verify \
  -Dit.base-url=http://127.0.0.1:9080 \
  -Dit.connect-timeout-ms=5000
~~~

- Maven captures user properties and the plugin maps them via `systemPropertyVariables`.
- `argLine` sets JVM options for forked test execution (when forking is active). If the project uses instrumentation tools like JaCoCo, integrate `argLine` with that tool's config rather than overwriting it carelessly.
- Integration test verdicts normally require running through `verify` so Failsafe evaluates outcomes per lifecycle.
- In this example, both properties must be supplied with valid values; when omitted, never fall back to an unintended URL. Real configs should validate and fail fast.

If using Surefire for tests in the `test` task/phase, configure `maven-surefire-plugin` similarly. Follow your project's actual class-selection rules, `*IT` filenames, and build profiles; do not assume every Maven project runs integration tests by default.

## 7. Spring TestContext: Property Sources and Precedence

Build-provided settings only take effect when Spring reads the right property names.

Common sources in integration tests:

- `application.yml` and `application-it.yml`: profile defaults suitable for stable, non-sensitive config.
- `@ActiveProfiles("it")`: declares active profiles for a Spring test class.
- `@SpringBootTest(properties = "...")` or `@TestPropertySource(properties = "...")`: static test-specific overrides.
- `@DynamicPropertySource`: supplies **dynamic values** from containers, stubs, or runtime resources into Spring's `Environment`.
- Environment variables and JVM system properties: supplied by CI or build tasks.
- Spring Boot application arguments: apply to apps started with those arguments; not automatically arguments of Gradle tasks.

### Example: One Property with Multiple Sources

Suppose `clients.email.base-url` appears in `application-it.yml` while a test also defines it via `@DynamicPropertySource`. In Spring TestContext, dynamic properties take high precedence over common test config sources, so the stub's URL wins when the HTTP client bean is constructed.

Do not rely on memorizing precedence rules to patch overlapping configs: **assign one authoritative source per endpoint for each test type**, then assert or log *a safely redacted source name and host* when debugging. Avoid scattering the same endpoint across Gradle, profiles, env vars, and annotations where nobody knows which one wins.

**Important:** Spring beans reading properties during context startup may store the URL in a field or constructor. Calling `System.setProperty(...)` after the context has booted **does not guarantee** the live endpoint updates. Furthermore, `System.setProperty` is JVM-global state that causes races under parallel JUnit runs. Pass properties **before** context creation, or use overrides managed by TestContext.

## 8. Testcontainers: Prefer Dynamic Endpoints Over Hardcoded Ports

### 8.1. PostgreSQL Testcontainers with `@DynamicPropertySource`

The example below verifies Spring Boot HTTP → service → PostgreSQL. Testcontainers supplies the database endpoint at runtime; JUnit never hardcodes `jdbc:postgresql://localhost:5432/...`.

Assume the app has `POST /orders` and migrations creating `products(sku, price, stock)`, `orders(id, request_key, total_amount, ...)`, and outbox tables. `app.outbox.publisher.enabled=false` here is a **hypothetical test switch**, not a standard Spring Boot property; it pauses the publisher so database transactions can be verified in isolation.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @Test
    void createsOrderUsingDynamicallyMappedDatabase() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Fixture is committed; avoids uncommitted test transactions
        // hiding data from the server thread.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 5
        );

        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );

        assertThat(count).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("250000.00");
    }
}
~~~

**What this example proves:**

1. `PostgreSQLContainer` owns the test database with a dynamically mapped port; `@DynamicPropertySource` passes URL, username, and password into the **application's Spring context**.
2. `TestRestTemplate` calls the HTTP server started by Spring Boot on `RANDOM_PORT`; `it.base-url` is not needed for the **embedded SUT in this test**.
3. SQL assertions actually query PostgreSQL after the request instead of checking mock invocations.
4. `@DirtiesContext(AFTER_CLASS)` prevents cached contexts from pointing to a stopped class-scoped container. Suites sharing containers across the JVM can choose a different context lifecycle.
5. The test does not verify Kafka/email or demonstrate full schema cleanup. In large/parallel suites, clean fixtures by request key or isolate databases/schemas.

Do not put `@Transactional` on the test method expecting HTTP requests to roll back: `RANDOM_PORT` runs requests on another thread/transaction. With ephemeral Testcontainers, you can drop the DB after the class, yet tests within the same class must still isolate data.

### 8.2. Kafka Testcontainers and Bootstrap Addresses

To test publishers or consumers against real Kafka, pass the **bootstrap servers reported by the Kafka container** into Spring config:

~~~java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafkaContainer::getBootstrapServers
    );
}
~~~

This assumes `kafkaContainer` is started with an appropriate lifecycle by the test harness. Specific Kafka container classes and packages depend on Testcontainers version; choose compatible dependencies and never drop an uninitialized variable into real code.

If JUnit runs on the host while the application runs **inside another container**, the broker address visible from the host is not necessarily the address usable by the app inside the Docker network. Configure network aliases/advertised listeners and endpoints from the SUT's network perspective instead of blindly copying `localhost`.

### 8.3. HTTP Stubs on Random Ports

With WireMock binding a dynamic port, the test harness must pass the stub URL to the **outbound client**:

~~~java
// Assumes emailStub is created and started before Spring context uses it.
@DynamicPropertySource
static void outboundProperties(DynamicPropertyRegistry registry) {
    registry.add("clients.email.base-url", emailStub::baseUrl);
}
~~~

`clients.email.base-url` is a **hypothetical app property**, not a built-in Spring Boot key. Ensure the stub starts so `baseUrl()` is valid before Spring builds the HTTP client. Stop the stub only after async tasks and the application context no longer use it; if the cached context outlives the stub, the next test class can retain the stale URL.

Modern Spring Boot setups can wire compatible containers via service connections. Whether using service connections or `@DynamicPropertySource`, the principle remains: **runtime produces endpoints, Spring receives them, tests verify the real path**.

## 9. When Should the Build Pass the SUT Endpoint?

When testing an API **already deployed** in a staging/preview environment, JUnit normally does not boot an embedded Spring Boot app. Instead, the test receives the URL from the runner, such as `it.base-url`. Do not use `@SpringBootTest(RANDOM_PORT)` for tests meant to call a remote deployment: it would start a second local app inside the test JVM.

JUnit example using the standard Java HTTP client:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;

class RemoteApiSmokeIT {

    @Test
    void remoteServiceRespondsToHealthCheck() throws Exception {
        String baseUrl = System.getProperty("it.base-url");

        assertThat(baseUrl)
            .as("Must pass it.base-url to test JVM; never fall back to production")
            .isNotBlank();

        URI health = URI.create(
            baseUrl.replaceAll("/+$", "") + "/actuator/health"
        );

        var client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        var request = HttpRequest.newBuilder(health)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        var response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        assertThat(response.statusCode()).isBetween(200, 299);
    }
}
~~~

**Java version note:** JDK 17's `HttpClient` does not implement `AutoCloseable`, so the snippet omits `try-with-resources`. For long-lived reused clients, manage lifecycles and executors according to your JDK version. The core point is **validating the required URL before making the call**.

This health check only confirms the endpoint returns `2xx` per contract; it **does not prove order creation business logic works** or that dependencies are healthy unless the endpoint checks them. Write behavioral integration tests covering HTTP → database → Kafka when that is the goal.

### Fail-Fast Instead of Silent Skips

A dangerous CI anti-pattern:

~~~java
String url = System.getProperty(
    "it.base-url",
    "https://production.example.com"
);
~~~

If an operator omits the property, tests can hit production. Likewise, do not default to `Assumptions.assumeTrue(url != null)` turning integration jobs into `SKIPPED` while reporting a green pipeline, unless skip policy is explicit and monitored.

Make `it.base-url` **mandatory** for remote tests, validate allowed schemes/hostnames/domains, and fail fast with a clear message when missing. Never print URLs containing credentials, tokens, or sensitive query strings into logs.

## 10. JVM Arguments: Right Purpose, Right Process

### 10.1. Common Categories of JVM Flags

| Category | Examples | Meaning |
| --- | --- | --- |
| Heap | `-Xms128m`, `-Xmx768m` | Initial/max heap size of the test JVM |
| Java assertions | `-ea` | Enables Java `assert` keyword; does not replace JUnit/AssertJ assertions |
| Java modules | `--add-opens=java.base/java.time=ALL-UNNAMED` | Opens packages for reflection when genuinely required |
| Encoding/locale | `-Dfile.encoding=UTF-8`, `-Duser.timezone=UTC` | Affects JDK runtime behavior; align across runs if tests depend on it |
| System properties | `-Dit.base-url=...`, `-Dspring.profiles.active=it` | Passes config properties to the JVM receiving the flag |
| Diagnostics | `-XX:+HeapDumpOnOutOfMemoryError` | Aids memory debugging, though artifacts with sensitive data must be secured |

Some flags depend on JDK version. Never copy `--add-opens` or internal JVM flags blindly "to make tests pass" without understanding which reflection call, version, or library requires them.

### 10.2. Gradle Daemon JVM vs. Test Worker JVM

In `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx2g
~~~

This configures the **Gradle daemon's** memory, not the JUnit test worker's heap. To allocate heap to the test task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxHeapSize = "768m"
    jvmArgs("-ea")
}
~~~

If you raise daemon heap yet tests still throw `OutOfMemoryError`, inspect `Test.maxHeapSize`, `maxParallelForks`, concurrent container count, and CI runner memory limits. Do not crank up every limit simultaneously while ignoring state leaks or excessive forks.

### 10.3. Application Arguments vs. JVM Arguments

For an app launched via `java -jar`:

~~~bash
java -Xmx768m -Dspring.profiles.active=it \
  -jar order-service.jar --server.port=9090
~~~

When running JUnit via a `Test` task, flags like `--server.port` are neither Gradle `--tests` filters nor test worker JVM options. To override ports for a Spring Boot test context, use Spring properties (e.g., `@SpringBootTest(properties=...)`) or `RANDOM_PORT`; never stuff CLI app arguments into `jvmArgs`.

## 11. Reproducible and Safe CI Configuration

A sound workflow **generates endpoints per environment**, **forwards to the right process**, **fails fast when missing**, and **retains enough evidence for diagnostics**.

~~~mermaid
flowchart TD
    A["CI prepares JDK / Docker / secrets"] --> B{"Test style?"}
    B -->|"Embedded Spring Boot + Testcontainers"| C["Start containers and dynamic ports"]
    C --> D["@DynamicPropertySource / service connection"]
    B -->|"Remote staging API"| E["CI supplies it.base-url"]
    E --> F["Gradle/Maven forwards property to test JVM"]
    D --> G["JUnit + Spring TestContext"]
    F --> G
    G --> H["Validate required properties/endpoints"]
    H --> I["Run API / DB / Kafka / HTTP stub"]
    I --> J["Assertions + cleanup"]
~~~

### Where Should Each Configuration Value Live?

| Configuration Item | Recommended Source | Why |
| --- | --- | --- |
| Testcontainers PostgreSQL URL | `@DynamicPropertySource` / service connection | Dynamic port changes every run |
| Kafka bootstrap servers | Testcontainers runtime config | Avoids hardcoded brokers |
| Email API stub URL | Test harness dynamic property | Prevents hitting real external services |
| Staging/preview SUT URL | CI variable forwarded to test JVM | Varies by deployment |
| Test API token | CI secret → env var / credential source | Avoids leaking tokens in commands or repo |
| JUnit JVM heap/flags | Gradle `Test` task or Maven test plugin | Targets the actual test worker |
| Test timeout / JUnit parallel mode | `junit-platform.properties` or test config | Consistent test engine policy |
| Business rules / expected values | Fixtures and assertions | Keeps expectations separate from endpoint wiring |

### JUnit Platform Configuration

JUnit 5 reads `junit-platform.properties` on the test classpath, for example:

~~~properties
junit.jupiter.execution.parallel.enabled=false
junit.jupiter.execution.timeout.default=30 s
~~~

This configures JUnit Platform/Jupiter behavior; it never generates PostgreSQL URLs or forwards Email API URLs. In suites with Kafka, shared stubs, or shared databases, enabling parallel mode requires matching fixture/correlation ID and resource isolation strategies. Global JUnit timeouts also do not replace HTTP client, JDBC, Kafka, or Awaitility timeouts.

## 12. Debugging Misrouted Properties

When a test passes locally yet fails in CI, check in order:

1. **Task/process:** are you sure the right Gradle `test`/`integrationTest` or Maven Surefire/Failsafe profile ran?
2. **Property name:** `it.base-url` differs from `it.baseUrl` and from env var `IT_BASE_URL` unless bound properly.
3. **Forwarding:** did the build script/plugin pass the value to the JUnit JVM or read it only in the daemon?
4. **Spring startup timing:** was the property supplied **before** the context/HTTP client bean initialized?
5. **Endpoint from the process's perspective:** is the test JVM on the host, in a container network, or a CI service container?
6. **Dynamic ports:** did the container start; are you using `getJdbcUrl()` or `getBootstrapServers()`?
7. **Spring property precedence:** did a profile, annotation, or dynamic source override another setting?
8. **Security:** are tokens or URLs with credentials leaking into logs/exceptions?
9. **Readiness and timeouts:** is the endpoint right while the dependency isn't ready yet or waits are too short?
10. **State/caching:** does a cached `ApplicationContext` still hold a stopped container's URL or a previous class's HTTP stub?

### Troubleshooting Matrix

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `System.getProperty("it.base-url") == null` | Passed `-P` or `-D` to Gradle without forwarding | Add `systemProperty(...)` in `Test` task |
| `NoSuchBeanDefinition` / wrong profile bean | Spring profile not active in test context | Use `@ActiveProfiles` or forward `spring.profiles.active` before context |
| `Connection refused localhost:5432` | DB container uses mapped port or lives on another network | Use `getJdbcUrl()` and `@DynamicPropertySource` |
| Kafka consumer fails to reach broker | Bootstrap servers wrong from SUT's perspective | Check advertised listeners, container network, dynamic endpoint |
| Test hits real Email API | Stub URL failed to override client config | Separate outbound property, use HTTP stub, fail fast |
| Passes standalone, fails in suite | Spring context cache holds stale container/stub endpoint | Align context/dependency lifecycles; `@DirtiesContext` when needed |
| Test heap OOM despite 2 GB daemon | `org.gradle.jvmargs` does not tune test worker | Set `Test.maxHeapSize`, review forks/containers |
| HTTP health 200 yet business flow fails | Smoke endpoint does not exercise transactions/brokers | Write behavioral integration tests checking DB/messages |
| CI skips tests due to missing endpoint | Assumption hides config error | Fail fast when remote tests are required |
| Secret appears in build logs | Token passed on CLI or dumped from env | Use CI secret binding, redact logs, avoid query-string secrets |

### Selective Diagnostic Logging

Assert the **presence** of properties and **non-sensitive** metadata:

~~~java
String target = System.getProperty("it.base-url");
assertThat(target)
    .as("Missing it.base-url in test JVM")
    .isNotBlank();

// On failure: you may log property name and allowed hostname,
// but never print tokens, passwords, cookies, or full sensitive URLs.
~~~

Never dump `System.getProperties()` or the entire `Environment` into CI logs. Real systems often hold DB passwords, tokens, or connection secrets there.

## 13. Practice Exercise

**Problem:** a pipeline must run two integration test groups:

- Group A boots Spring Boot via `@SpringBootTest(RANDOM_PORT)` using PostgreSQL Testcontainers, Kafka Testcontainers, and WireMock.
- Group B calls a preview deployment whose URL changes per run, such as `https://preview-123.example.test`.

Design configuration passing for both groups.

### Requirements

1. For Group A, explain why you should not pass PostgreSQL/Kafka ports and outbound stub URLs manually; select an appropriate runtime injection mechanism.
2. For Group B, identify the mandatory property and how Gradle/Maven passes it to the test JVM.
3. Show how to give the **test worker** 768 MB heap instead of only configuring the Gradle daemon.
4. Describe what happens when Group B's URL property is missing and how to prevent accidentally calling production.
5. Explain why calling `System.setProperty(...)` between methods can be flaky when Spring contexts are cached or parallel mode is enabled.

### Suggested Answers

| Item | Answer Guidance |
| --- | --- |
| 1 | Use dynamic properties/service connections for PostgreSQL/Kafka; use dynamic stub URLs mapped into HTTP client config |
| 2 | Mandatory `it.base-url`; Gradle `-PitBaseUrl` → `systemProperty` or Maven `-Dit.base-url` → `systemPropertyVariables` |
| 3 | `maxHeapSize = "768m"` on Gradle `Test` or `argLine` on Maven test plugin |
| 4 | Fail fast with missing-config message; never fall back to production or silently skip |
| 5 | Global system properties are JVM-wide; cached beans may already hold the old URL, and parallel runs race |

Extension: split a suite into two parallel CI jobs. Design namespaces, Kafka group IDs, request keys, and HTTP stub URLs so neither job touches the other's state or endpoints.

## 14. Pre-CI Checklist

- [ ] Distinguished SUT endpoints, dependency endpoints, and test harness endpoints.
- [ ] Identified which process reads each property: Gradle/Maven, test JVM, or Spring application.
- [ ] In Gradle, `-P`/`-D` properties needed by JUnit are explicitly forwarded to the `Test` task.
- [ ] In Maven, Surefire/Failsafe receive system properties and JVM args via plugin config.
- [ ] JVM heap/module flags target test workers rather than only the Gradle daemon.
- [ ] Testcontainers DB/Kafka endpoints come dynamically from runtime, never hardcoded host ports.
- [ ] HTTP stub URLs are provided before Spring creates outbound clients.
- [ ] `@SpringBootTest(RANDOM_PORT)` does not mistakenly use `it.base-url` meant for remote deployments.
- [ ] Remote API tests fail fast when required URLs/credentials are missing.
- [ ] Never print secrets, JDBC passwords, full system properties, or tokenized URLs.
- [ ] Spring profiles, property sources, and context lifecycles do not conflict.
- [ ] Tests pass standalone and in suites, even when container ports and CI hosts change.
- [ ] Timeouts, readiness, transactions, and cleanup are enforced at the right boundaries.
- [ ] CI tests never accidentally call production services or cause unintended side effects.

**Core principle:** configuring integration tests is more than appending `-D...` to a command line. Identify **which process consumes the property**, **the endpoint as seen from that process**, and **when Spring/JUnit initializes**. When Gradle/Maven forwards explicitly, Testcontainers provides dynamic endpoints, and JUnit/Spring TestContext manages lifecycles, suites stay reproducible and stable in CI.
