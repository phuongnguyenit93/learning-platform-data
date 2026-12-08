# Distinguishing Mocked Tests from Real Server Behavior

A test can verify that a service called `increment(key)` without proving that Redis accepts the bytes stored in that key. It can also instruct a mock to return a successful transaction even when the actual command sequence is invalid. To draw sound conclusions, you must know which part of the system is actually executed in each kind of test.

Doubles and mocks are useful for verifying application decisions: does a cache miss call the data source, is an error retried per policy, or is a business result acknowledged after processing? A real Redis server is required when the question involves command semantics, data types, TTL, transactions, Lua, protocol behavior, and how the client interacts with the server.

This lesson distinguishes those scopes, provides a Java integration example using Testcontainers, and explains why a standalone Redis in a container still does not represent all deployment conditions.

## 1. "Mocking" Covers Several Distinct Test Doubles

| Test Double | Characteristic | Example of What Can Be Tested |
|---|---|---|
| Stub | Returns a predetermined result | Cache miss makes the service call the repository |
| Mock | Allows setting expectations and verifying interactions | Message is not acknowledged when the handler fails |
| Fake | Provides a simpler implementation than the real system | A Map-backed store for CRUD operations needed in unit tests |
| Server emulator | Attempts to simulate the protocol or a subset of Redis commands | Client can send commands within the emulator's supported feature set |
| Real Redis server | Runs the real Redis engine and protocol | `WRONGTYPE`, TTL, Lua, `WATCH`, and actual commands |

These categories are not equivalent in terms of evidence. A fake backed by a synchronized Map does not automatically simulate Redis expiration mechanics, integer bounds, transactions, and networking.

You should also distinguish packaging from the underlying server engine. A tool named "embedded Redis" might launch a real Redis binary as a child process, or it might simulate behavior with other code. To classify it, you must know which engine, version, and configuration it executes.

A real Redis running without persistence is still a real Redis server; it simply does not provide the durability configuration of another environment. Conversely, a fake labeled "in-memory Redis" does not become the Redis engine just because it also uses memory.

## 2. Choose the Test Type Based on the Question

A good question defines the behavior to prove upfront:

| Question | Appropriate Testing Approach |
|---|---|
| When the cache has a value, does the service skip the database? | Unit test with stub/mock may suffice |
| When Redis errors, does the service use an allowed fallback? | Unit test for policy and integration test for real error types |
| Does the serializer produce the expected sample payload? | Byte contract test; server not necessarily required |
| Can that payload be used with `INCR`? | Run against real Redis |
| Does a transaction roll back when one command has the wrong type? | Run against real Redis and inspect each side effect |
| Does Lua run and return the expected result type? | Run the real script through a real client |
| Does the Cluster client handle redirects properly? | Real Cluster topology or equivalent environment |
| Does failover preserve data guarantees? | Dedicated topology, persistence, and fault testing |

Not every test needs real Redis. Nor is a single test using real Redis sufficient for every question. The chosen scope must match the conclusion you want to draw.

## 3. A Mock Can Produce Circular Evidence

Suppose `values` is a mock of `ValueOperations`:

```java
when(values.increment("counter")).thenReturn(42L);
when(values.get("counter")).thenReturn("42");

assertThat(values.increment("counter")).isEqualTo(42L);
assertThat(values.get("counter")).isEqualTo("42");
```

The Mockito and AssertJ calls here only illustrate the problem. The test defined the return values itself and then asserted those exact values. It does not prove real `INCR` increments from 41 to 42, nor does it prove the serializer produces valid integer bytes.

A mock-based test is far more valuable when verifying application-level behavior:

```text
given: cache read fails with a specified transient error type
when: service receives a read request
then: service calls the source of truth once, returns the result, and records a fallback metric
```

Or:

```text
given: business processing throws before commit
when: consumer processes a message
then: application does not call XACK for that message
```

These conclusions do not require the mock to be Redis. They verify code decisions upon receiving a defined input signal.

Do not use a mock whose `save` and `get` are implemented synchronously with each other to infer that a Redis transaction is atomic. The fake implementation itself may be providing guarantees that the real system lacks.

## 4. Redis Behaviors That Doubles Easily Miss

### 4.1. Bytes and Data Types

Redis distinguishes String, Hash, List, Set, Sorted Set, and Stream per key. Calling `GET` on a Hash fails with a type error; a fake might simply look up an object in a Map and return it without checking.

A Java `Long` serialized with native serialization is not automatically an integer string accepted by Redis `INCR`. A mock inspecting only Java arguments cannot verify the byte contract.

### 4.2. TTL and Observation Timing

A fake might delete keys via a simple timer or check expiration only on read. Redis has its own expiration mechanisms and expiration notifications. Received events do not fire like an exact timer at the theoretical TTL instant.

Tests must distinguish between a key no longer being readable and a listener having received an event. These are two separate observations.

### 4.3. Transactions and Lua

Redis transactions do not generally roll back previously executed commands when another command fails at runtime. Lua also does not automatically undo writes made prior to a runtime error. A fake backed by Map transactions or snapshot rollback can mask this difference.

Lua also has specific return-type mappings, execution limits, and real key declaration requirements. Merely verifying that a script string was passed to a mock does not prove the script runs.

### 4.4. Streams and Incomplete Work

A fake queue with pop-and-delete semantics does not fully simulate consumer groups, the Pending Entries List, claiming, `XACK`, and trimmed payloads. Behavior when a consumer dies must be verified on the actual delivery model being used.

### 4.5. Network Errors and Ambiguous Outcomes

A mock that throws an exception before performing side effects usually models a very clean failure mode. Real networks can drop responses after Redis has already committed a write. If tests only model "exception means not executed", retry policies can cause duplicate writes in production.

## 5. Separate Serializer Contract Tests from Engine Tests

Serializers can be verified with byte fixtures without a server:

```text
DTO -> serializer -> expected bytes
bytes from older writer -> newer reader -> expected DTO
invalid payload -> error or result per contract
```

These tests are valuable because the byte format is the actual output of the component under test. However, they do not prove the endpoint is right, ACLs are right, or server commands accept that payload.

A complementary integration test can write using the real serializer, execute a relevant Redis command, and read back. For example, if the application intends to use `INCR` on a value, verify that the written bytes are genuinely an integer representation supported by Redis.

Round-tripping a new writer with a new reader also does not test compatibility with older data. Fixtures from all supported versions are needed rather than serializing and deserializing solely with the current configuration.

## 6. Spin Up a Real Redis with a Pinned Version

Testcontainers can start Redis in a container and expose its actual host/port to the test. Do not hardcode host port 6379, because CI machines or parallel tests may already be using that port.

An illustrative dependency configuration for a Java project already using JUnit Jupiter, AssertJ, and managed Lettuce versions:

```kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:1.19.8"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("io.lettuce:lettuce-core")
}
```

These versions are illustrative baselines, not automatic defaults for every project. Use the compatible locked versions in your project and a Redis image matching the target environment you need to verify.

Containers require a compatible runtime and the ability to pull or use prepared images. If CI lacks those conditions, integration tests are missing infrastructure; replacing them with mocks and still claiming real Redis was verified is a false conclusion.

## 7. Java Example Verifying Server Semantics

The following example uses JUnit 5, Testcontainers, Lettuce, and AssertJ. The Redis image is explicitly pinned so results do not silently drift with a moving tag.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandExecutionException;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class RedisServerBehaviorTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;

    @BeforeEach
    void connect() {
        RedisURI uri = RedisURI.Builder
                .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
                .withTimeout(Duration.ofSeconds(2))
                .build();
        client = RedisClient.create(uri);
        connection = client.connect();
    }

    @AfterEach
    void close() {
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
    void incrementChangesTheValueStoredByRedis() {
        String key = "test:server:" + UUID.randomUUID();
        var commands = connection.sync();
        try {
            commands.set(key, "41");

            Long result = commands.incr(key);

            assertThat(result).isEqualTo(42L);
            assertThat(commands.get(key)).isEqualTo("42");
        } finally {
            commands.del(key);
        }
    }

    @Test
    void hashCommandRejectsAStringKey() {
        String key = "test:server:" + UUID.randomUUID();
        var commands = connection.sync();
        try {
            commands.set(key, "plain-text");

            RedisCommandExecutionException error = assertThrows(
                    RedisCommandExecutionException.class,
                    () -> commands.hget(key, "field"));

            assertThat(error.getMessage()).contains("WRONGTYPE");
            assertThat(commands.get(key)).isEqualTo("plain-text");
        } finally {
            commands.del(key);
        }
    }
}
```

The first test does not stub a `42` response. It writes the real value `41`, calls real `INCR`, and checks both the return value and the read-back state. The second test verifies the data-type error and confirms the String data was not mutated by the invalid Hash command.

The tests use dedicated keys and clean up in `finally`, avoiding `FLUSHDB` on a Redis instance that might be shared across tests. The container has a class-level lifecycle in this example; other setups must keep endpoint lifecycles compatible with clients and application contexts.

These two tests still do not verify DTO serializers, Spring wiring, TLS, ACLs, persistence, or Cluster. The accurate conclusion is that the stated behaviors work with the client and server in this test configuration.

## 8. TTLs Must Be Checked Within a Bounded Wait Window

An easily flaky test is:

```text
write key with 2-second TTL
sleep for exactly 2 seconds
assert key expired at that exact mark
```

Schedulers, networking, and CI environments can cause observation timing to diverge from expectations. TTL checks should rely on a condition with a deadline rather than demanding an unnecessary exact timestamp.

Conceptual example using Awaitility on the lesson's connection:

```java
String key = "test:ttl:" + UUID.randomUUID();
var commands = connection.sync();
try {
    commands.psetex(key, 2000, "temporary");

    await().atMost(Duration.ofSeconds(10))
            .until(() -> commands.get(key) == null);

    assertThat(commands.pttl(key)).isEqualTo(-2L);
} finally {
    commands.del(key);
}
```

`await` is a static method from Awaitility and requires the corresponding test dependency. The deadline must suit the test objective and environment; do not use unbounded waits that hide hung systems.

The example verifies the key is no longer readable within the allowed window. It does not verify expiration events reaching a listener, Repository index cleanup, or whether TTL gets reset on updates. Those questions need separate tests with the corresponding listener configuration and update actions.

Do not demand that `PTTL` read back immediately after write equals exactly 2000: time has already elapsed between the two commands.

## 9. Transactions Must Check Side Effects After Errors

A fake-based test might claim all commands roll back when one fails. On real Redis, you must verify the actual semantics.

A scenario:

```redis
SET test:tx:type text
MULTI
HSET test:tx:type field value
SET test:tx:other completed
EXEC
```

`HSET` fails with a type error at execution time. The write `SET test:tx:other completed` can still succeed. Tests should inspect individual command results and final state, not merely that the client threw an exception or `EXEC` returned a reply.

If you want to test `WATCH`, use two real connections with explicit coordination order:

```text
A watches and reads key
B modifies key
A starts MULTI, queues changes, and calls EXEC
verify EXEC was aborted per protocol/client
```

Use a latch or barrier to enforce ordering. Simply spawning two threads with arbitrary sleeps may never hit the contention window you need to test.

A successful transaction inside a container also does not prove atomicity with an external database. That is a different boundary that must be designed and tested with appropriate failure scenarios.

## 10. Lua Scripts Need Real Execution Through the Real Client Path

Unit tests can verify the application selects the right script and passes the right keys/arguments. However, these aspects require Redis execution:

- Script syntax and internal command calls.
- Existing key types and `WRONGTYPE` errors.
- Decoding result types back into Java.
- Atomicity relative to other clients for the duration of the script.
- Runtime errors occurring after partial modifications.
- `EVALSHA`, `NOSCRIPT` cases, and fallback behavior.

`NOSCRIPT` fallback tests must distinguish the clear error "script missing from cache" from a timeout where whether the script ran is unknown. Retrying a mutating script after a timeout can apply side effects a second time.

If a script touches multiple keys, testing on standalone does not prove it works on Cluster with keys in different slots. You must test the key structure and topology the application actually relies on.

## 11. Failure Simulation Must Model Both Pre- and Post-Side-Effect Failures

Two situations produce the same client-side exception with different meanings:

```text
A. Not yet sent to Redis -> connection error -> no side effect occurred
B. Redis already wrote -> response lost -> client timeout -> side effect may already exist
```

Unit tests should model both patterns if the retry policy must handle them. A fake can deliberately record state before throwing an "unknown outcome" error to test application idempotency logic.

However, that fake still does not prove the client, socket, and reconnect layer produce the same signals. Some network-fault integration tests require a proxy or connection-control mechanism with well-defined failure boundaries.

Do not rely solely on stopping the container to claim you accurately simulated "lost response after commit". Stopping the server can hit multiple different failure windows. You need independent evidence that the side effect occurred before triggering the failure if that is what the test intends to check.

For non-idempotent operations, tests must inspect the final business state, not just retry counts. Two successful `INCR` calls after a lost response can yield the wrong value even though the retry policy obeyed its configured attempt limit.

## 12. Real Redis in a Container Still Has Environmental Limits

A default standalone container does not represent:

| Deployment Condition | Why Additional Scope Is Needed |
|---|---|
| TLS and ACLs | Unauthenticated connections do not test trust stores or key permissions |
| Sentinel failover | Standalone lacks master discovery and primary promotion |
| Redis Cluster | Does not verify slots, redirects, and multi-node topology |
| Asynchronous replication | A single node cannot exhibit replica lag |
| AOF/RDB and recovery | A container without durability configuration does not prove RPO |
| Memory limits/eviction | Small tests do not create realistic memory pressure |
| Deployment network | Local loopback lacks production latency and intermediate infrastructure |
| Managed Redis services | May differ in allowed configuration commands and provided features |

Maintain a baseline close to the server version and production configuration you must support. Topology or durability tests should be selected based on real commitments rather than necessarily running on every unit-test cycle.

Never claim "tested with real Redis so failover is guaranteed to work". Evidence must state both the configuration and the exact faults induced.

## 13. Test the Actual Spring Path in Use

A direct Lettuce test checks the client and server, not the beans injected into Spring services. If the application uses `RedisTemplate`, `RedisCacheManager`, or Repositories, add corresponding integration tests exercising those abstractions.

Things to verify:

- The container's host and mapped port are bound to the right Boot property keys.
- The test profile does not still point to local Redis or an unintended environment.
- Templates and cache managers use the expected serializers and prefixes.
- Required caching or transaction proxies actually intercept the calls.
- Container lifecycle is not shorter than the application context holding the endpoint.

With `@DynamicPropertySource`, register host/port dynamically from the container rather than hardcoding a random port Docker happened to map. If a context is reused after a container has stopped or changed ports, subsequent errors may stem from test lifecycle bugs rather than application logic.

A `@Cacheable` test must invoke the bean through the Spring proxy, not instantiate the service with `new` and expect interceptors to run. A serializer test must not be confused with a Repository Hash mapping test or a cache manager serialization pair test.

## 14. Isolation and Test Data

Real tests are easily polluted by leftover data if ownership scope is unclear:

- Use separate namespaces or IDs per test when sharing a server.
- Clean up only the keys owned by the test.
- Avoid assuming tests run in a fixed order.
- Do not call `FLUSHALL` or `FLUSHDB` on shared endpoints outside controlled test scope.
- Account for Repository auxiliary keys, Stream groups, indexes, and shadow copies during cleanup.
- Bound wait times for connections, commands, latches, and asynchronous conditions.

A different database number can help on standalone Redis, but it is not an isolation mechanism that carries over to Redis Cluster, which uses database 0. Intentional prefixes or separate test servers generally provide clearer boundaries.

Fixtures need minimal data to establish the scenario. Never copy sensitive production data just to get a "realistic" payload. You can capture structural and boundary cases in synthetic or properly sanitized data.

## 15. Do Not Confuse Test Infrastructure Failures with Product Bugs

A red test may result from:

- Container runtime not running.
- Image pull failing.
- Incorrect port or DNS resolution from the test process.
- Insufficient CI resources or overly tight deadlines.
- Client version incompatibility versus expectations.
- The application violating real Redis behavior.

Keep sufficient startup logs and client errors to classify failures. Do not increase timeouts indefinitely or remove assertions until tests turn green without knowing why.

Conversely, a green test where mocks returned expected values is not replacement evidence when integration tests fail to run. Reporting should distinguish executed, skipped due to missing prerequisites, and failed.

If a test is mandatory to protect critical semantics, the CI environment should make missing infrastructure explicit. Never let it skip silently and then treat the whole suite as having covered real Redis.

## 16. Organize the Test Suite by Responsibility

A possible structure includes:

| Group | Core Focus | Value |
|---|---|---|
| Unit | Business branches, fallbacks, retry conditions, processing/ack order | Fast and pinpoints application logic |
| Byte contract | Keys, JSON, numeric representations, legacy version fixtures | Keeps data contracts explicit |
| Redis Integration | Commands, TTL, Lua, transactions, serializers against server | Verifies real semantics and interactions |
| Spring Integration | Beans, property binding, proxies, cache manager, Repositories | Verifies actual framework wiring |
| Topology & fault | Cluster, failover, lost responses, recovery | Verifies guarantees under failure |

There is no need to re-test the exact same pure-Java branch at every layer. Broader layers should focus on what narrower layers cannot prove.

When a production bug is found, place the regression test at the lowest layer that faithfully reproduces the root cause. If the bug was JSON double-encoding, a contract test preserves the lesson. If the bug was `CROSSSLOT` or non-rollback in a transaction, pure mocks cannot provide equivalent evidence.

## 17. State Precise Conclusions After Every Test

Test results should be phrased together with their scope:

```text
Verified via unit test that the service does not ack when the handler throws.
Verified via Lettuce and the specified Redis image that INCR mutates String bytes.
Verified that the newer reader decodes fixtures from the older writer.
Failover and persistence were not tested in those suites.
```

Statements like these help reviewers see what is proven and where another kind of test is needed. They are far more accurate than "Redis is fully mocked" or "everything runs in a container so it matches production".

Mocks verify how the application reacts in modeled situations. Real Redis verifies engine behavior and client interactions in the constructed configuration. When both forms of evidence are used within their proper scope, the test suite stays fast for logic while remaining realistic where data-system correctness is decided.