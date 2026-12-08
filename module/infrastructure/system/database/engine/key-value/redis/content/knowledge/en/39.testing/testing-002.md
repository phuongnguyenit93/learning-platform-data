# Integration Testing with Real Redis and Testcontainers

## 1. Test the Redis Contract, Not Just Mock Calls

A unit test can confirm that a service called `cache.put(id, value)`. It does not prove that the serializer produces compatible bytes, that the command attaches a TTL, that a script runs on the Redis version in use, or that the connection factory actually points to the right endpoint.

**Integration testing with real Redis** runs the code under test against a Redis server to verify those boundaries. Testcontainers creates ephemeral container dependencies, retrieves the runtime host/port, and manages lifecycle per test.

"Real Redis" here means a Redis server executing the real protocol and commands, not a Java Map fake. A standalone Redis in a container still does not represent all characteristics of Cluster, Sentinel, multi-zone networking, or production persistence; test scope must be stated clearly.

After this lesson, learners can:

- Spin up a Redis container with a pinned image/version and dynamically allocated host port.
- Connect Lettuce or Spring to the container instead of a locally pre-installed Redis.
- Verify round-trips, TTLs, conditional writes, and concurrency using meaningful assertions.
- Isolate data between tests and manage client/container lifecycles properly.
- Run on CI and distinguish environment failures from application contract bugs.

## 2. Test Each Concern at the Right Layer

| Test Type | Appropriate Target | What It Still Does Not Prove |
| --- | --- | --- |
| Unit test with fake/mock | Business decisions, fallback branches, retry policy | Real commands and bytes on Redis |
| Adapter integration test | Keys, serializers, TTL, commands/scripts, and results | Full Spring configuration or HTTP path |
| Spring integration test | Beans, properties, cache manager, proxies, and drivers | Behavior across all production topologies |
| Topology/fault test | Discovery, redirects, timeouts, reconnect, failover | SLAs on every real-world infrastructure |
| Dedicated load test | Capacity, latency, and saturation | Business correctness if assertions are too weak |

There is no need to write tests just to prove Redis has `SET` and `GET`. Use real commands to verify the contract defined by **the application**: key names, bytes, TTL attachment, missing-data behavior, and race conditions.

Mocks remain useful for hard-to-reproduce errors or pure logic. Avoid building a near-complete fake Redis in unit tests and treating its output as proof of Redis semantics.

## 3. Preparing the Environment and Versions

You need an appropriate JVM/test framework, a container runtime supported by Testcontainers, and permission to create/run test dependencies. On many Windows machines, Linux Redis images run via Docker Desktop's Linux containers environment or an equivalent runtime.

Check the actual test execution environment, not just a personal terminal: the IDE, build daemon, and CI runner must all reach the runtime and required registries. Requirements are documented at [Testcontainers: container runtime requirements](https://java.testcontainers.org/supported_docker_environment/).

A fixture should specify:

```text
JDK and test framework
Testcontainers version
Redis image version, preferring a specific tag or digest
Java client version matching the application under test
Redis configuration relevant to the scenario
```

Do not use `redis:latest` for a reproducible test. If production runs Redis 7.4, testing only on a newer branch can miss the application accidentally using a command not yet supported in production.

The examples below use `redis:7.4.12-alpine` as a concrete fixture; this is a tag verified in the official image list at the time of writing. Re-select the image/digest based on your deployment version and project dependency policy, rather than taking the lesson's fixture as a recommendation to upgrade/downgrade production Redis. See the [Docker Official Images list for Redis](https://raw.githubusercontent.com/docker-library/official-images/master/library/redis).

## 4. Dependencies for Standalone Java Examples

The Gradle example below illustrates a dependency set for Java 17, JUnit Jupiter, and Testcontainers 2.x. If a project already uses a Spring Boot BOM or centrally managed versions, keep them compatible; do not force-upgrade Testcontainers or the client alone without checking the full set.

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'io.lettuce:lettuce-core:7.9.0.RELEASE'

    testImplementation platform('org.junit:junit-bom:5.13.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'

    testImplementation platform('org.testcontainers:testcontainers-bom:2.0.5')
    testImplementation 'org.testcontainers:testcontainers'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'

    testImplementation 'org.awaitility:awaitility:4.3.0'
}

test {
    useJUnitPlatform()
}
```

These versions are example baselines, not claims that they are always the latest. Testcontainers 2.x uses the `testcontainers-junit-jupiter` artifact; many 1.x guides use a different artifact name. Do not mix artifact names from one generation with the BOM of another. See [Testcontainers JUnit quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/).

JUnit 5.13.4 is a specific release used as an example baseline; release details are at [JUnit 5.13.4](https://github.com/junit-team/junit-framework/releases/tag/r5.13.4). When integrating into an existing project with JUnit, avoid pulling conflicting engine/platform versions.

`GenericContainer` is sufficient to run the Redis image for this lesson. Dedicated Redis modules may offer conveniences, but installing an extra module is not required just to start a standalone Redis and expose a port.

## 5. A Small Adapter with a Real Contract

Suppose the application caches product names by ID. The contract is a namespaced key, UTF-8 value, TTL on every write, and write-if-absent without overwriting an existing entry.

File `ProductNameCache.java` in the appropriate application package:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public final class ProductNameCache {
    private final RedisCommands<String, String> commands;
    private final String prefix;
    private final long ttlMillis;

    public ProductNameCache(
            RedisCommands<String, String> commands,
            String prefix,
            Duration ttl) {
        this.commands = Objects.requireNonNull(commands);
        this.prefix = Objects.requireNonNull(prefix);
        this.ttlMillis = Objects.requireNonNull(ttl).toMillis();
        if (prefix.isBlank() || ttlMillis <= 0) {
            throw new IllegalArgumentException("Prefix and positive TTL required");
        }
    }

    public void put(String productId, String name) {
        commands.set(key(productId), Objects.requireNonNull(name),
            SetArgs.Builder.px(ttlMillis));
    }

    public boolean putIfAbsent(String productId, String name) {
        String reply = commands.set(key(productId), Objects.requireNonNull(name),
            SetArgs.Builder.nx().px(ttlMillis));
        return "OK".equals(reply);
    }

    public Optional<String> find(String productId) {
        return Optional.ofNullable(commands.get(key(productId)));
    }

    private String key(String productId) {
        if (productId == null || !productId.matches("[0-9]+")) {
            throw new IllegalArgumentException("Numeric productId required");
        }
        return prefix + productId;
    }
}
```

The example code does not create or close the client because the adapter borrows a command interface managed by another component. Connection errors propagate, distinct from a missing key represented as `Optional.empty()`.

`SET` with TTL and the `NX` option is a single request. Do not replace it with "check existence then write" or "write then set TTL" if the contract needs to avoid interleaving/crash windows between commands.

## 6. JUnit Fixture with a Redis Container and Dynamic Port

Test file placed in the same package as the adapter:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.UUID;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    )
        .withExposedPorts(6379)
        .waitingFor(Wait.forListeningPort())
        .withStartupTimeout(Duration.ofSeconds(60));

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;
    private ProductNameCache cache;
    private String prefix;

    @BeforeEach
    void setUp() {
        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build();
        client = RedisClient.create(uri);
        connection = client.connect();
        commands = connection.sync();
        assertEquals("PONG", commands.ping());

        prefix = "it:" + UUID.randomUUID() + ":product-name:";
        cache = new ProductNameCache(commands, prefix, Duration.ofSeconds(30));
    }

    @AfterEach
    void tearDown() {
        try {
            if (connection != null) {
                connection.close();
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }

    @Test
    void roundTripsUtf8AndKeepsProductsSeparate() {
        assertTrue(cache.find("42").isEmpty());

        cache.put("42", "Cà phê rang mộc ☕");
        cache.put("43", "Trà sen");

        assertEquals("Cà phê rang mộc ☕", cache.find("42").orElseThrow());
        assertEquals("Trà sen", cache.find("43").orElseThrow());
        assertEquals("Cà phê rang mộc ☕", commands.get(prefix + "42"));
        assertEquals("string", commands.type(prefix + "42"));
    }

    @Test
    void putIfAbsentPreservesFirstValueAndAttachesTtl() {
        assertTrue(cache.putIfAbsent("42", "first"));
        assertFalse(cache.putIfAbsent("42", "second"));
        assertEquals("first", cache.find("42").orElseThrow());

        long remaining = commands.pttl(prefix + "42");
        assertTrue(remaining > 0 && remaining <= 30_000,
            "Expected a positive remaining TTL, got " + remaining);
    }

    @Test
    void writtenEntryEventuallyExpires() {
        ProductNameCache shortLived = new ProductNameCache(
            commands, prefix, Duration.ofSeconds(2)
        );
        shortLived.put("42", "temporary");
        assertEquals("temporary", shortLived.find("42").orElseThrow());

        await()
            .pollInterval(Duration.ofMillis(100))
            .atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> assertTrue(shortLived.find("42").isEmpty()));
    }
}
```

This is a standalone adapter test suite that does not need to boot the full Spring context. Beyond checking return values, the tests verify the actual key, data type, and TTL of the conditional write path.

`getMappedPort(6379)` is only valid once the container has started; in the example, the extension handles that before `@BeforeEach`. Use `getHost()` rather than assuming the host is always localhost. Port mapping is described at [Testcontainers networking](https://java.testcontainers.org/features/networking/).

Port 6379 is the port **inside** the Redis container. The host port assigned by Testcontainers can differ on each run, so avoid pinning host port 6379, which causes concurrent builds to contend or accidentally connect to a pre-installed Redis.

## 7. Startup, Readiness, and Protocol Checks

A running process does not mean it is ready to serve the application contract. A wait strategy defines the readiness condition Testcontainers waits for, while startup timeout bounds how long the fixture is allowed to wait.

The example waits for a listening port and then runs `PING` through the client after connecting. For more complex setups, a healthcheck or log/protocol readiness condition may be needed. Never just call `Thread.sleep(5000)` after start and hope every machine is fast enough. Wait/startup mechanisms are documented at [Waiting for containers](https://java.testcontainers.org/features/startup_and_waits/).

A successful `PING` only confirms basic communication; it does not prove ACLs for scripts/Streams, TLS, serializers, or the cache manager are configured properly. Those require separate scenario-specific assertions.

If the application uses passwords/ACLs/TLS, a test without them is still useful for the adapter, but it must not be considered a verification of connection security configuration. Create an appropriate fixture or a separate test group for that requirement.

## 8. TTL: Verify Eventual State with a Wait Budget

Three distinct questions require distinct evidence:

1. The entry was written successfully and is readable within a reasonable window.
2. The key has a positive expiration rather than being persistent.
3. After time passes, reading no longer finds the entry.

An expiration test that only waits until `GET` misses can pass immediately if the adapter never wrote anything. Therefore, the example confirms data presence before waiting for absence. Asserting an exact 2,000 ms TTL is brittle because time elapses between write and read; use meaningful ranges/bounds instead of exact equality.

Awaitility polls the condition until it holds or the deadline expires. It does not change Redis time or guarantee the system acts at an exact millisecond. Usage of `atMost`, polling, and assertions is covered in [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

When CI is stalled by scheduling delays for too long, even an "immediately readable" assertion can fail with a very short TTL. Choose a duration suited to the environment and separate TTL-attachment tests from expiration tests when needed; do not inflate all TTLs to minutes and slow down the entire suite.

Do not wait for an `expired` notification right when TTL hits 0 to prove read semantics. Expiration events are emitted depending on cleanup timing, and subscribers can drop messages. Testing read/key deadlines and testing notifications are two different problems.

Do not apply broad `ignoreExceptions()` inside an await loop: prolonged network failures must not be treated as an unmet condition or a valid cache miss.

## 9. Isolating Data Between Tests

The static container in the example is shared across the methods of one class. Each test gets its own UUID namespace so it does not depend on what previous tests wrote.

Available strategies:

| Strategy | Benefits | Trade-offs |
| --- | --- | --- |
| New container per test method | Strong process/data isolation | Repeated startups, slow suite |
| One container per class, separate keys per method | Good speed for many adapter contracts | Must manage namespaces and shared resources |
| Container shared across multiple classes | Reduces startup overhead further | More complex lifecycle/context/isolation |
| Separate logical database | Can be convenient in standalone mode | Does not represent Cluster, does not isolate RAM/CPU |

With `@Container`, a `static` field is shared across the class scope; an instance field has a per-test-method lifecycle. Testcontainers' JUnit extension must be used according to your version's support; the documentation notes limitations with parallel test execution. The example explicitly sets sequential mode. See [Testcontainers JUnit integration](https://github.com/testcontainers/testcontainers-java/blob/main/docs/test_framework_integration/junit_5.md).

Avoid `FLUSHALL`/`FLUSHDB` to clean data when other tests use the same Redis. Separate namespaces cannot save another test if one test wipes the whole database.

With a completely dedicated fixture and a verified endpoint, wiping the entire database can be a controlled option, but it must be part of the fixture's contract rather than a default cleanup command carried into every environment.

Small test suites can let the end-of-class container release all data. Long-lived shared suites should clean up created keys or namespaces using bounded mechanisms; do not rely on TTL to immediately reclaim all RAM.

## 10. Testing Concurrency with a Coordinated Starting Gate

A sequential test is insufficient to prove a write-if-absent pattern guards against two simultaneous callers. You can add the following test to the class, using a task group with latches instead of sleeps to create contention:

```java
@Test
void onlyOneCallerCreatesAnAbsentEntry() throws Exception {
    int contenders = 8;
    var executor = java.util.concurrent.Executors.newFixedThreadPool(contenders);
    var ready = new java.util.concurrent.CountDownLatch(contenders);
    var start = new java.util.concurrent.CountDownLatch(1);
    var futures = new java.util.ArrayList<java.util.concurrent.Future<Boolean>>();

    try {
        for (int i = 0; i < contenders; i++) {
            String candidate = "candidate-" + i;
            futures.add(executor.submit(() -> {
                ready.countDown();
                if (!start.await(5, java.util.concurrent.TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start signal not received");
                }
                return cache.putIfAbsent("42", candidate);
            }));
        }

        assertTrue(ready.await(5, java.util.concurrent.TimeUnit.SECONDS));
        start.countDown();

        int winners = 0;
        for (var future : futures) {
            if (future.get(5, java.util.concurrent.TimeUnit.SECONDS)) {
                winners++;
            }
        }
        assertEquals(1, winners);
        assertTrue(cache.find("42").orElseThrow().startsWith("candidate-"));
    } finally {
        start.countDown();
        executor.shutdownNow();
        assertTrue(executor.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS));
    }
}
```

Regular commands can share a Lettuce connection as shown in this model. Do not carry that assumption over to raw Jedis connections or shared `MULTI`/blocking commands.

The assertion checks the total count of accepted callers rather than forcing a specific thread to win. This is a controlled contention scenario, not proof covering every execution schedule or a capacity benchmark.

The test must complete all futures before tearing down the connection/container. A task still running after the test can write to Redis once the next test has started or cause hard-to-reproduce errors.

## 11. Spring Integration: Supplying Dynamic Endpoints to Real Beans

When you want to test `StringRedisTemplate`, template serializers, or cache managers/proxies, start the Spring context with the container's endpoint. For Spring Boot using `spring.data.redis.*` properties, a test fragment might look like:

```java
@SpringBootTest
@ActiveProfiles("redis-it")
@Testcontainers
class ProductCacheSpringIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    ).withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.database", () -> 0);
    }

    @Autowired
    StringRedisTemplate redis;

    @Test
    void configuredTemplateUsesRedis() {
        String key = "it:" + UUID.randomUUID() + ":spring-check";
        redis.opsForValue().set(key, "ready", Duration.ofSeconds(30));
        try {
            assertEquals("ready", redis.opsForValue().get(key));
            Long ttl = redis.getExpire(key, java.util.concurrent.TimeUnit.MILLISECONDS);
            assertNotNull(ttl);
            assertTrue(ttl > 0 && ttl <= 30_000);
        } finally {
            redis.delete(key);
        }
    }
}
```

This is a fragment for a project with a Spring Boot application and corresponding Spring test imports/dependencies. `@DynamicPropertySource` is a static method taking a registry; suppliers provide values when properties are resolved. The mechanism is described at [Spring Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html).

The test profile must eliminate conflicting configurations such as Redis URLs, Sentinel, Cluster, TLS, or production credentials if the fixture does not supply them. Changing host/port alone is not enough if another URL/topology property takes precedence in the application. Never let tests silently fall back to local Redis when Docker fails.

If the application manually builds a client from custom properties, provide the exact properties that the bean actually reads. Changing `spring.data.redis.port` has no effect on a client constructed manually from `REDIS_URI` if application code ignores Spring properties.

## 12. Service Connections and Spring Context Lifecycle

Another option in supported Boot versions is to expose the container as a test bean and use a service connection:

```java
@TestConfiguration(proxyBeanMethods = false)
class RedisTestInfrastructure {
    @Bean
    @ServiceConnection(name = "redis")
    GenericContainer<?> redisContainer() {
        return new GenericContainer<>(
            DockerImageName.parse("redis:7.4.12-alpine")
        ).withExposedPorts(6379);
    }
}
```

Import this configuration into appropriate Spring tests and use the `spring-boot-testcontainers` dependency per your project's BOM. In this pattern, Spring Boot manages the container bean; do not simultaneously attach another JUnit lifecycle to the same resource and stop it under two owners.

`name = "redis"` hints to Boot how to identify the service when the bean type is `GenericContainer`; internal mirror repository names might not be auto-detected. The mechanism and conditions are covered in [Spring Boot Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html).

A critical point with context caching:

```text
Spring context stays alive -> connection factory/client still uses old endpoint
Container managed by one test class has stopped -> endpoint no longer serves
Subsequent test class reuses the context -> connection errors even though source configs look identical
```

Do not pair a static container that stops at the end of a class with a context cached longer without evaluating lifecycles. You can choose a container bean scoped to the context, an explicitly designed shared lifecycle, or proactively refresh the context at appropriate boundaries. Do not scatter `@DirtiesContext` everywhere to mask resource ownership issues without understanding the cost.

## 13. Testing Serializers and Data Structures Deliberately

Beyond simple String tests, expand according to the application contract:

| Contract | Meaningful Assertions |
| --- | --- |
| JSON cache | DTO round-trip; fields/versions accurate; raw bytes compatible with other readers |
| Hash | Correct key, fields/values; `putAll` has expected merge semantics |
| Counter | Increments lose no updates; actual value is numeric in a format Redis handles |
| Set | Duplicate members do not increase count under serialized representation |
| Sorted Set | Score update on same member; rank/range queries match expected thresholds |
| Streams | IDs, group reads, ACK/PEL, and recovery per contract |
| Lua | Accept/reject branches; final state on invalid inputs |

Round-tripping with the current serializer alone does not prove backward compatibility with data from prior versions. Use historical byte fixtures or a writer–reader matrix if data survives across deployments.

For monetary amounts, timestamps, large IDs, or enums, verify semantic values rather than just that the parser ran without error. Keys with differing Unicode forms/formatting can also cause a client to read a different key even when logs look nearly identical.

Checking `TYPE` or raw bytes at a few critical boundaries is valuable, but do not force every test to know every internal detail of the adapter. Assertions should bind to the contract being upheld, not mirror each implementation line one-for-one.

## 14. Fault Tests Need Clear States and Deadlines

Stopping a container mid-suite can test a disconnection path, but it also breaks the fixture for remaining tests if the container is shared. Isolate disruptive tests into a separate class/fixture or provide a verified recovery procedure.

Failures to distinguish:

- **Connection refused:** endpoint is not serving when opening the connection.
- **Hung network or slow response:** differs from immediate connection failure.
- **Server returns Redis error:** wrong type, permissions, script, or out-of-memory error.
- **Lost response after write:** outcome may be unknown; do not assume the command did not execute.
- **Client/pool exhausted:** application resources saturated even while Redis is healthy.

Choose fault injection tools to match the goal. A suitable network proxy can inject latency/disconnects; a real ACL configuration tests `NOPERM`; an actual memory limit tests write failures. Do not replace everything with `throw new RuntimeException()` and call it a network integration test.

Each scenario must define the trigger point, expected outcome, deadline, and responsibility for leftover data. For retries, verify side effects and execution counts, not merely whether the final call returned successfully.

## 15. Server Configuration Must Match the Hypothesis Under Test

A default container may suffice for basic keys/TTLs, but it does not automatically test persistence, eviction, or replication. Other hypotheses require dedicated fixtures:

| Hypothesis | Required Fixture |
| --- | --- |
| AOF protects data across restarts per policy | Explicit persistence config and storage/process lifecycle |
| Behavior when `maxmemory` is full | Controlled memory budget and eviction policy |
| ACL and TLS | Corresponding users, permissions, certificates, and endpoints |
| Sentinel failover | Multiple Redis/Sentinel nodes with reachable announced addresses |
| Cluster redirects/cross-slot | Real Redis Cluster and network paths to announced nodes |
| Stale replica reads | Replication topology and role-appropriate read points |

Do not treat restarting a container without the required persistent storage as a durable data recovery test. Likewise, do not attach an accidentally reused volume that leaks test data into the next run.

For Cluster, dynamic ports and node-announced addresses must be handled for both client–node and node–node communication. A standalone Redis does not emit `MOVED`/`ASK`/slot constraints, so such a test cannot confirm a Cluster client is configured properly.

## 16. CI: Reproduce the Environment and Keep Failures Diagnosable

A pipeline needs sufficient resources for the runtime, image pulls, fixture startup, and JVM. Startup timeouts should account for CI machine variance, but do not use massive timeouts to hide a broken image or wrong endpoint.

Useful diagnostics on failure include:

- Test case and step in progress.
- Redis image/tag or digest.
- Client/Testcontainers/JDK versions.
- Container logs and exit code if available.
- Mapped endpoint, with secrets masked.
- Full exception and startup/connect/command timestamps.

Categorize image pull failures, registry rate limits, unreachable runtimes, and business assertion failures. Re-running a broken assertion until CI turns green does not produce valid evidence.

If tests strictly require Redis, do not silently skip all of them when Docker is absent and report the build as integration-verified. You may have opt-in test groups for specific workflows, but reporting must clearly indicate which groups ran and which did not.

Container reuse across runs differs from a static container shared within one class. Testcontainers explicitly notes reuse is experimental and unsuitable as a CI default; it preserves containers across runs, requiring careful evaluation of data and cleanup. See [Reusable Containers](https://java.testcontainers.org/features/reuse/).

## 17. Suite Speed and Reliability

You can reduce runtime by sharing one container across compatible tests, keeping setup minimal, and starting a Spring context only when real bean wiring needs verification. Not every adapter test needs `@SpringBootTest`.

Keep these principles:

- Each test creates the data it needs and does not rely on execution order.
- Do not let clocks, UUIDs, randomness, or thread scheduling unintentionally dictate an expected fixed outcome.
- When multiple orderings are valid, assert the true invariant rather than enforcing an arbitrary order.
- Every future/task is awaited with a deadline and finishes before teardown.
- Clients/connections/executors created by a test are closed according to ownership.
- Test-level retries must not mask flaky failures without identifying root causes.

A functional integration test is not a benchmark. Completing 1,000 commands in some duration on a laptop does not extrapolate to production capacity. Performance testing requires dedicated load models, environments, statistics, and criteria.

## 18. Extended Practice Exercises

Starting from the adapter example, perform these steps in order in a sandbox project:

1. Run the tests from your IDE and build tool without a local Redis installed on port 6379.
2. Intentionally change the adapter to `SET` without TTL and confirm the test catches the contract violation.
3. Intentionally split write-if-absent into "GET then SET"; observe why a concurrency test is needed and why not every thread schedule exposes the race immediately.
4. Add a Vietnamese-text byte fixture and a historical payload to test the serializer.
5. Add a Hash numeric field or Sorted Set test matching your application's needs.
6. Create a Spring test class that verifies the actual cache manager/prefix, not only template reads.
7. Separate a dedicated fixture to test connection errors and unknown outcomes of a write command.
8. Document what the standalone tests proved and what requires a dedicated topology test suite.

The intentional breakage steps are solely for exercises/experimental branches to evaluate assertion quality; do not keep broken implementations in application code afterward.

## 19. Self-Check Questions

1. Which byte/TTL contracts does mocking `RedisTemplate` fail to verify?
2. Why must you use `getHost()` and `getMappedPort()` instead of hardcoding `localhost:6379`?
3. How does a static `@Container` differ in lifecycle from an instance `@Container`?
4. Under what circumstances can a test that only waits until a key is missing produce a false PASS?
5. Why does a dedicated namespace still fail to prevent another test's `FLUSHDB` from corrupting data?
6. What error can occur if a Spring context is cached longer than a test class's container?
7. Are stopping the Redis container and causing a response timeout after a write command the same failure scenario?
8. Does a standalone Redis in Testcontainers prove Sentinel/Cluster failover logic is correct?

A useful integration test suite verifies application contracts against a real server inside a fixture with explicit versions, lifecycles, and data. Testcontainers provides reproducible dependencies; the trustworthiness of the evidence still comes from accurate assertions, reasonable wait bounds, and well-defined test scope.