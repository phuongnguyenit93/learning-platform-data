# Designing Sample Data, Key Names, and Post-Test Cleanup

## Objectives and Scope

In the **Testing** chapter, this lesson covers how to create understandable Redis fixtures, isolate key names, and finish tests without leaving stale data that affects subsequent runs. These three tasks are directly linked: if you do not know which keys a test owns, it is very difficult to initialize properly and clean up within the right scope.

After this lesson, you can:

- Choose sample data to verify behavior instead of copying a large database.
- Create separate namespaces per run/test while keeping reproducible business values.
- Design targeted hash tags when testing Redis Cluster.
- Clean up using an owned key list or `SCAN` scoped by ownership.
- Handle TTL, asynchronous work, and parallel test execution.
- Write a Java fixture that manages data and resources with a clear lifecycle.

The Java examples use Java 17 or later, Lettuce, and JUnit Jupiter. The container examples use Testcontainers' `GenericContainer`/JUnit Jupiter API; choose a dependency set compatible with your project. The lesson provides code examples for learning and application, and does not require running data cleanup commands against a real Redis instance.

## 1. A Fixture Is the Input State of a Behavior

A **fixture** is not just a JSON file. With Redis, the input state may include:

```text
keys and data types
serialized payloads
TTL or no TTL
Set/Sorted Set members and scores
Stream entries, groups, consumers, and pending entries
synchronization locks, indexes, deduplication markers
client/topology configuration required for the test
```

For example, "reading cache when data is present" differs from "reading cache when key is missing", "invalid payload schema", or "key exists with the wrong type". If all tests share a single key `user:1`, results easily depend on whichever test ran earlier.

An independent test should describe:

```text
Given: Redis state owned by the test
When: invoke the behavior under test
Then: verify the result and key invariants
Finally: stop data-producing sources and release test-owned state
```

Do not use test execution order as an implicit seeding procedure. Test B should not rely on Test A creating data beforehand, unless they are explicitly designed as a single scenario with sequential steps.

## 2. Choose an Appropriate Isolation Level

| Isolation Level | Benefits | What Still Needs Management |
|---|---|---|
| Dedicated Redis/container per test | State is completely separated | Startup cost, lifecycle, and CI resources |
| One dedicated container per test class/suite | Fewer startups | Per-test namespaces, cleanup, and parallel execution |
| Shared test Redis across multiple workers | Less infrastructure | Ownership, ACLs, contention load, and explicit cleanup |
| A different logical database in the same Redis | Partially separates standalone keyspace | Still shares server/resources; does not replace a dedicated environment |

Redis Cluster only supports database 0 under the standard model and does not use `SELECT` to split tests into multiple logical databases. Even in standalone mode, picking database 15 does not prove it is an empty area reserved only for tests. See [SELECT](https://redis.io/docs/latest/commands/select/).

A prefix does not prevent a test from slowing down another server workload due to large scripts, eviction configuration, or administrative operations. For load tests, failover, persistence, `CONFIG` changes, or stress scripts, use a dedicated environment tailored to the test objective.

### Endpoints Must Have a Clear Origin

Tests should obtain host/port from the container fixture or managed test configuration. Do not default to connecting to `localhost:6379` and assume it is a temporary test Redis: another service might be using that port.

With Testcontainers, use `getHost()` and `getMappedPort(6379)` after the container has started. The host port may be dynamically assigned and differ from the container port. See [Testcontainers networking](https://java.testcontainers.org/features/networking/).

Do not silently fall back from an unstarted container to a developer's local Redis. If the environment cannot satisfy integration tests, report the proper error or skip status according to the project's CI policy, rather than accidentally running against a different data store.

## 3. Key Names Must Carry Ownership Scope

### 3.1. An Easy-to-Use Structure

You can design:

```text
t:<project>:<run-or-test-token>:<domain>:<entity>:<purpose>
```

Example:

```text
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:data
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:lock
t:redis-learning:7ef031ad2dfb4c17b1593c02cce0ce8e:profile:42:index
```

A unique token isolates the test. The business portion still uses fixed IDs for readability and verification. These are two distinct goals:

- **Unique physical name:** prevents collisions with other runs/workers.
- **Stable logical content:** helps reproduce bugs, compare expected values, and understand the fixture.

There is no need to randomize every field just to isolate a test. A UUID in the namespace is usually sufficient to avoid collisions in examples; data like `user-42`, locale `vi`, or score `100` can remain fixed.

### 3.2. Choose a Narrow Character Set for the Token

A fixture-generated hex token simplifies `MATCH` and logging. Do not put arbitrary test names, branch names, or inputs containing `*`, `?`, `[`, or backslashes directly into a `SCAN` pattern.

`MATCH` uses glob patterns rather than pure prefix matching. If you must include special characters in a prefix, escape them according to Redis rules and still verify ownership on returned keys. It is easier to generate the token from a restricted alphabet and keep the test name in separate metadata/logs.

### 3.3. Share the Key Builder with the Write Path

The application under test must receive the namespace or key strategy from the fixture. If seeding uses a prefix while the service still writes `profile:42`, the fixture's cleanup will not cover the data created by the service.

Every generated key must be considered:

```text
primary data keys
email/tag indexes
locks or leases
idempotency markers
retry/DLQ or Stream keys
statistics counters of the tested flow
```

Do not treat the namespace as just a string the test prepends during seeding. It is a boundary passed throughout all components that may write data during the test.

### 3.4. A Namespace Is Not an Authorization Boundary

Choosing prefixes carefully helps clean up properly and avoid collisions, but a client with `FLUSHALL` privileges can still delete outside the prefix. Environments, credentials, and ACLs must match the desired isolation level. Cleanup code should not accept a production endpoint as a valid default.

## 4. Hash Tags When Testing Redis Cluster

If multiple keys must share the same slot, place the token/aggregate deliberately inside the hash tag:

```text
t:redis-learning:<token>:{<token>:cart-42}:items
t:redis-learning:<token>:{<token>:cart-42}:status
```

Two keys with the same tag map to the same slot according to cluster rules. If two aggregates are independent, use different tags so distribution can be tested:

```text
t:redis-learning:<token>:{<token>:cart-43}:items
```

If every key in the suite has the tag `{test}`, tests may accidentally test only a single slot and mask cross-slot flaws in the real design. When testing scripts/transactions on the same aggregate, keep slot grouping aligned with the contract. See [Redis Cluster hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Slots are computed over raw key bytes. If the application uses a key serializer other than UTF-8 String, the fixture must produce the exact same bytes or use the same serializer; strings that look identical in Java are not necessarily identical physical keys.

Tests running on standalone Redis can verify basic command semantics, but they do not prove Cluster routing is correct. A test suite targeting cross-slot behavior needs the corresponding real Cluster topology.

## 5. Small, Purposeful Sample Data with Boundary Cases

### 5.1. Choose Test Cases by Data Structure

| Structure | Useful Fixture | What to Verify |
|---|---|---|
| String | Key present, key missing, empty string, Unicode, wrong schema version payload | Distinguish miss, empty value, and deserialization error |
| Hash | All fields present, missing required field, extra field from newer version | Mapper and schema compatibility |
| Set | Empty set per API, single/multiple members, existing member | Membership and idempotency |
| Sorted Set | Distinct scores, equal scores, member score update | Rank/range per contract |
| Stream | With/without entries, existing group, unacknowledged pending entries | Read position, redelivery, and ownership |
| TTL | Expiring, non-expiring, expired | Persistence and timing policy |

This is a catalog to select from by behavior, not a requirement that every test seed all structures.

Redis generally does not keep an empty collection after its last element is removed under the data type's semantics. If you need to test "no elements", describe the expected API result rather than fabricating an empty existing key if real commands do not produce that state.

### 5.2. Do Not Rely on Unguaranteed Ordering

- For Sets, compare the set of members or membership; do not compare arbitrary iteration order.
- For Hashes, compare fields/values by name; do not compare returned field order as a business-ordered list.
- For Sorted Sets, clearly define scores, ranges, and tie-breaking behavior according to Redis semantics.
- For Streams using auto-generated IDs, capture the ID returned by the server; do not guess that the current milliseconds will produce a specific ID.

Command references: [HGETALL](https://redis.io/docs/latest/commands/hgetall/), [ZRANGE](https://redis.io/docs/latest/commands/zrange/). Ordered output data must be chosen to distinguish a valid result from a test that accidentally depends on an implementation detail.

### 5.3. Seed the Minimum Quantity That Exposes Bugs

A pagination test may need 5–7 elements across page boundaries, not millions of keys. Only load or complexity tests require representative scale.

Example for Sorted Set pagination:

```text
member a score 10
member b score 20
member c score 20
member d score 30
```

Tied scores force the test author to account for tie semantics. If business logic requires secondary ordering different from Redis, verify that transformation layer instead of changing the expected output to make the test pass.

### 5.4. Sensitive Data and Large Data

Use synthetic data. Never copy real session IDs, access tokens, real emails, or production payloads just to have a "realistic" fixture. A small fixture with Vietnamese text, multi-byte characters, missing fields, and schema versions usually tests formatting better than a poorly understood dump.

Payload size limits should also be tested using data generated from a fixed seed, not with a secret file or a personal photo.

## 6. Reproducibility: Time, Randomness, and Configuration

### 6.1. Seeded Random Values Differ from Random Namespaces

You can use a fixed random seed to generate varied payloads while using a fresh token for the namespace. When a test fails, log the seed to reproduce the logical data.

Example run profile:

```text
testCase: profile-migration-v1-to-v2
namespace: t:redis-learning:<token>:
payloadSeed: 104729
redisImage: pinned image/tag or digest
clientVersion: dependency set of the run
```

Do not log secrets or full sensitive payloads. For keys containing secret identifiers, apply an appropriate logging policy.

### 6.2. The Application Clock Does Not Change the Redis Clock

If business logic accepts a `Clock`, time calculations can be tested with a fixed clock. However, Redis TTLs still rely on the server. Advancing the Java clock does not make Redis expire keys immediately.

To test expiration:

- Verify that the write command set a TTL within a reasonable range.
- For actual expiration behavior, poll the condition with a deadline and an appropriate poll interval.
- Do not demand an exact absolute TTL value after multiple network round trips.
- Do not use an arbitrarily long sleep to mask a race condition.

`PTTL` returns remaining time in milliseconds, `-1` if the key has no expiration, and `-2` if the key does not exist according to command semantics. See [PTTL](https://redis.io/docs/latest/commands/pttl/).

### 6.3. Safety-Net TTL Differs from the TTL Under Test

A 5–10 minute TTL can act as a safety net for test data if the JVM crashes before teardown. It does not replace cleanup after each test.

If the goal is to verify "key has no TTL", do not attach a safety-net TTL to that key and claim no-expiration was tested. Use a dedicated container or another cleanup mechanism instead. Never alter the property under verification solely for cleanup convenience.

## 7. Cleanup Starts by Stopping Write Sources

The proper lifecycle at the design level:

```mermaid
flowchart TD
    A[Create namespace and fixture] --> B[Execute behavior]
    B --> C[Assert results]
    C --> D[Stop test producers, schedulers, and callbacks]
    D --> E[Await in-flight work or identify unfinished tasks]
    E --> F[Delete only test-owned keys]
    F --> G[Reconcile remaining keys]
    G --> H[Close test-owned subscriptions, connections, and resources]
```

An async callback still running after teardown can recreate keys that were just deleted. Scanning multiple times will not fix a test that failed to stop its write sources.

You must manage threads, executors, scheduled tasks, Pub/Sub subscriptions, and blocking workers. A clean keyspace does not prove there are no leaked threads; closing a connection does not automatically guarantee all tasks have finished per contract.

If a test fails, cleanup must still run in `finally` or the corresponding lifecycle hook. If cleanup also fails, preserve the original test failure information and report the cleanup error; never turn a failed cleanup into a PASS.

## 8. Prefer Deleting a Known Key List

### 8.1. Register Ownership Before Creation Operations

```text
register key in ownedKeys
    -> execute command that may create key
    -> run test
    -> teardown deletes each ownedKey
```

Pre-registration ensures the key is still tracked for cleanup even if the write occurred before a response failure or a later setup error. Using a `Set` keeps repeated registrations of the same key easy to manage.

An in-memory list has limits: it does not survive a JVM crash and does not automatically know every key generated by libraries. Therefore, you still need a proper key strategy, a namespace covering derived keys, and TTL/container lifecycle as backup layers when appropriate.

### 8.2. DEL or UNLINK?

| Command | Important Semantics |
|---|---|
| `DEL` | Deletes keys and incurs object reclamation cost depending on type/size |
| `UNLINK` | Unlinks keys from the keyspace; memory reclamation runs asynchronously per server mechanism |

`UNLINK` is useful when cleaning up large objects and wanting to reduce main-thread blocking time. It does not mean "wait a while before the key disappears" under key-access contracts; RAM reclamation may happen later. See [DEL](https://redis.io/docs/latest/commands/del/) and [UNLINK](https://redis.io/docs/latest/commands/unlink/).

Do not assert an immediate drop in RAM after `UNLINK` as proof of successful key cleanup. Verify that the key is no longer accessible and observe resource usage according to its own test goal.

### 8.3. Deleting Multiple Keys in Cluster

A multi-key command may run into slot constraints or client distribution behavior. For small fixtures, deleting keys one by one is a simple way to keep semantics clear. For large batches, group by slot or use appropriate cluster-aware capabilities and test them separately.

Do not simply change `unlink(key)` to `unlink(allKeys...)` and assume every topology supports it identically.

## 9. Namespace SCAN When a Complete List Is Unavailable

### 9.1. The Algorithm Must Exhaust the Cursor

Pseudocode:

```text
assert prefix matches fixture format and ends with a delimiter
assert test write sources have stopped
cursor = 0

do:
    page = SCAN cursor MATCH (prefix + '*') COUNT 200
    cursor = page.nextCursor

    for key in page.keys:
        assert key actually starts with owned prefix
        delete key per policy and topology constraints
while cursor != 0

reconcile scope when needed
```

`COUNT` is a work hint, not a guarantee that every page has exactly or at most 200 keys. A page may be empty while the cursor has not finished. `SCAN` may return duplicate elements; cleanup must tolerate deleting a key that no longer exists.

`SCAN` does not provide a point-in-time snapshot of the entire database while data is changing. Guarantees of a scan iteration depend on whether a key remains present throughout the scan interval. See [SCAN](https://redis.io/docs/latest/commands/scan/).

### 9.2. Narrow Pattern and Per-Key Re-Verification

The prefix `t:redis-learning:<32-hex>:` produces a `MATCH` pattern free of metacharacters from arbitrary input. Re-checking `startsWith(prefix)` is an ownership verification layer, not a substitute for an escaping algorithm if the prefix contains glob special characters.

Do not build a `*<test-name>*` pattern and delete every key found. It could match another key simply because it shares a substring in the middle.

### 9.3. Cluster Scanning Needs the Right Node Scope

A `SCAN` on one node does not automatically scan all primaries in a Cluster. You need a cluster-aware scan API or execution across the appropriate nodes per client/topology.

At the same time, the total cost of a `SCAN` pass still depends on the size of the scanned keyspace. A narrow `MATCH` does not mean every version and topology jumps straight to that prefix with negligible cost.

### 9.4. Bounded Cleanup Must Report Incomplete Runs

You can set a deadline or key-count limit to prevent cleanup from running indefinitely on failure. If the limit is hit before the cursor finishes or keys still remain, the outcome is incomplete cleanup, not clean success.

In dedicated environments, container/namespace details may be retained for investigation within an appropriate retention window. Do not keep every failed container or dataset indefinitely on CI; define an explicit policy.

## 10. Why Not Use FLUSHALL or FLUSHDB for Every Test?

`FLUSHALL` deletes keys across all databases on the server; `FLUSHDB` deletes keys in the selected database according to command scope. They have no awareness of test prefixes or ownership. See [FLUSHALL](https://redis.io/docs/latest/commands/flushall/) and [FLUSHDB](https://redis.io/docs/latest/commands/flushdb/).

If an entire temporary server/database truly belongs to a single fixture and policy allows it, a full reset can be an option. However, on a shared Redis or a container shared among parallel tests, it can wipe out another test's data and cause flaky failures.

Running `KEYS *` and deleting does not improve ownership boundaries either. `KEYS` can perform a large amount of work across the keyspace in a single command; see [KEYS](https://redis.io/docs/latest/commands/keys/). Choose a properly scoped `SCAN` or a known key list when namespace-based cleanup is needed.

An environment named "test" is not sufficient authorization to wipe everything. You must know the exact endpoint, database, and owner for the actual run.

## 11. Java Fixture Example with Explicit Key Ownership

The example below uses one Redis container shared per class, while each test gets its own namespace and cleans up registered keys. The `redis:7.4.2` image is an illustrative pin; projects must select a tag/digest approved for their test suite rather than treating this example as an operational patching recommendation.

Test dependencies should include JUnit Jupiter, Lettuce, and compatible Testcontainers/JUnit integration. If the project already uses a framework BOM, prefer its managed versions; Testcontainers artifacts may vary by library generation.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class RedisFixtureTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.2")
    ).withExposedPorts(6379);

    private final Set<String> ownedKeys = new LinkedHashSet<>();
    private String prefix;
    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;

    @BeforeEach
    void setUp() {
        String token = UUID.randomUUID().toString().replace("-", "");
        prefix = "t:redis-learning:" + token + ":";

        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build();
        client = RedisClient.create(uri);
        connection = client.connect();
        commands = connection.sync();
    }

    private String ownKey(String suffix) {
        if (!suffix.matches("[a-z0-9:_-]+")) {
            throw new IllegalArgumentException("Invalid fixture suffix");
        }
        String key = prefix + suffix;
        ownedKeys.add(key); // register before data can be created
        return key;
    }

    @Test
    void keepsUtf8ValueAndExpirationPolicy() {
        String key = ownKey("profile:42:name");
        commands.set(key, "Nguyễn An", SetArgs.Builder.ex(300));

        assertEquals("Nguyễn An", commands.get(key));
        long ttlMillis = commands.pttl(key);
        assertTrue(ttlMillis > 0 && ttlMillis <= 300_000);
    }

    @Test
    void distinguishesMissingKeyFromEmptyValue() {
        String missing = ownKey("profile:43:name");
        String empty = ownKey("profile:44:name");
        commands.set(empty, "", SetArgs.Builder.ex(300));

        assertNull(commands.get(missing));
        assertEquals("", commands.get(empty));
    }

    @AfterEach
    void tearDown() {
        try {
            if (connection != null) {
                try {
                    if (prefix == null
                            || !prefix.matches("t:redis-learning:[0-9a-f]{32}:")) {
                        throw new IllegalStateException("Invalid cleanup scope");
                    }
                    for (String key : ownedKeys) {
                        if (!key.startsWith(prefix)) {
                            throw new IllegalStateException("Foreign fixture key");
                        }
                        commands.unlink(key);
                    }
                    for (String key : ownedKeys) {
                        assertEquals(0L, commands.exists(key).longValue());
                    }
                } finally {
                    connection.close();
                }
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }
}
```

Design notes:

- The static container is managed at class lifecycle by the extension in this example model; the namespace still changes on each test.
- Tests are marked to run on the same thread so they do not depend on the extension's parallel support; if a project requires parallel execution, lifecycle and resources must be designed accordingly.
- The fixture deletes only its own key list rather than scanning/wiping the database globally.
- Created keys carry a safety-net TTL in tests that are not verifying no-TTL.
- Teardown closes the connection and client even if cleanup throws an error.
- There are no asynchronous workers in this example, so no write source continues after assertions.

Static/instance container models and parallel execution notes are described in [Testcontainers JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/). Lifecycle annotations and assertions belong to the [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/).

This example verifies the fixture and some data semantics; it does not test failover, Cluster, object serializers, or cache-aside logic of a specific service. When bringing a service into tests, pass the namespace/key strategy directly to the service's write path.

## 12. Cleaning Up Non-Key State and Framework-Generated Data

### 12.1. Streams and Consumer Groups

If a test owns the entire Stream key, deleting that key differs from sharing a Stream and owning only a group. `XGROUP DESTROY` removes a group per command semantics and does not delete entries the test appended. See [XGROUP DESTROY](https://redis.io/docs/latest/commands/xgroup-destroy/).

It is better to create a dedicated namespaced Stream for integration tests that write and claim entries. When sharing a Stream is unavoidable, define an ownership contract for entries, groups, consumers, and workers; do not wipe the entire Stream.

### 12.2. Pub/Sub and Blocking Workers

Pub/Sub channels are not keys that can be cleaned up with `DEL`. Tests must unsubscribe/close connections and wait for listeners to stop per lifecycle. Blocking workers need a wait timeout or stop mechanism; do not just delete the queue and leave threads blocking forever.

### 12.3. Spring Cache, Session, and Repository

Abstractions can generate their own prefixes, indexes, or auxiliary keys. The fixture must configure the namespace on the right component and inspect the actual structure used by the current version.

Do not merely change a seed key in a test and assume `RedisCacheManager` or Spring Session automatically uses that prefix. If the goal is to test framework cleanup, assert public behavior and relevant state appropriately; do not manually delete half of an internal structure and treat that as a valid state.

### 12.4. Reused Containers Retain State

A container kept alive may retain keys, configuration, and cached scripts from previous runs. A fresh namespace avoids data collisions but does not reset `CONFIG`, eviction policies, or background load.

Testcontainers has an experimental reusable-container feature with specific conditions. Do not assume it recreates a blank environment for every test run; see [Reusable Containers](https://java.testcontainers.org/features/reuse/). Tests that mutate global server state need a verified reset strategy or a dedicated container.

## 13. Parallel Execution and CI

Sources of collision are not limited to two methods in the same JVM:

```text
multiple modules on the same CI worker
multiple forked JVMs
multiple CI jobs sharing a test Redis
previous killed runs leaving data behind
a developer running a single test while the suite is running
```

A per-test/per-run token establishes a broader boundary than thread index. If an entire suite shares a container, establish proper per-test ownership and do not make suite cleanup run `FLUSHDB` while child tests are still active.

Data cleanup must not delete by a broad prefix such as `t:project:*` when multiple jobs share it. A parent layer may own the container while child layers own namespaces; cleanup boundaries must mirror that hierarchy.

Limiting test suite concurrency is also part of the design. An overloaded shared Redis environment can cause TTL/network tests to fail intermittently even when keys are isolated.

## 14. Verifying the Fixture and Cleanup Itself

A single passing test does not prove cleanup never deletes the wrong data. You can verify the mechanism with meaningful cases:

| Case | Expectation |
|---|---|
| Two namespaces coexist | Cleaning namespace A leaves namespace B's data intact |
| Setup fails after the first write | Already written keys remain inside cleanup scope |
| Key expires via TTL before teardown | Re-deleting does not cause false failure reports |
| Empty `SCAN` page with non-zero cursor | Continue scanning |
| `SCAN` returns the same key multiple times | Cleanup tolerates repeated deletion |
| Writer still active | Fixture does not claim clean state while keys keep appearing |
| Cleanup fails to connect | Report incomplete cleanup and preserve diagnostic details |
| Key contains Unicode or special bytes | Serializer/manifest matches actual key bytes without relying on shell word splitting |

Do not pass a key list through a whitespace-split shell pipeline as deletion arguments. Redis keys can contain bytes/characters that such splitting does not preserve. Use a client API that properly handles raw key bytes or the application's String contract.

### Minimal Fixture Checklist

```text
Where do the endpoint/topology originate?
Does the test own the server, database, namespace, or individual keys?
Which components receive the token and key builder?
Which logical data, random seeds, clocks, and schemas are pinned?
Which TTLs are behavioral requirements, and which are cleanup safety nets?
Who creates auxiliary keys, workers, subscriptions, and background tasks?
When are writers stopped, when are keys deleted, and when are clients closed?
How is reconciliation performed and how are incomplete cleanups reported?
```

A good fixture makes a bug reproducible with clear inputs. A good namespace makes ownership boundaries testable. Good cleanup releases exactly that scope even when the behavior under test fails, without hiding an active writer or a leaked resource.