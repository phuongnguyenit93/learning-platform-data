# Simulating Disconnections, Timeouts, and Lost Responses

## Objectives and Scope

In the **Testing** chapter, this lesson covers how to inject controlled failures between a Java client and Redis, observe the actual state on the server, and verify application recovery behavior.

The following three scenarios are distinct:

```text
Cannot connect -> command was never sent over that connection
Sent command but no timely reply -> outcome may be undetermined
Redis executed but response was lost -> retry may repeat the side effect
```

If a test only asserts "an exception was thrown", all three can look identical. A valuable test verifies where the fault was injected, what the caller knows, and whether the final business side effect is correct.

After this lesson, you can:

- Design a matrix of disconnections, latency, and lost responses by phase.
- Use a TCP proxy to separate request and response directions.
- Build an independent observation path to prove a write actually executed.
- Test timeouts, reconnects, replays, retries, and resource limits as distinct mechanisms.
- Clean up fault state and verify recovery without contaminating subsequent suites.

Java examples use Java 17 or later and Lettuce. The Testcontainers/Toxiproxy snippets illustrate the Testcontainers 1.21.3 API; other library generations may alter artifact names or APIs. This is a simulation on a dedicated test Redis environment, not instructions for injecting faults into a shared Redis instance.

## 1. A Command Has Multiple Points Where Information Can Be Lost

```mermaid
sequenceDiagram
    participant A as Java Application
    participant P as Test Proxy
    participant R as Redis
    A->>P: INCR key
    P->>R: Forward request
    R->>R: Execute counter increment
    R-->>P: Return new result
    P--xA: Drop or delay response
    A->>A: Command timeout, outcome UNKNOWN
```

Redis may have completed execution while the client has received no confirmation. Distinguish carefully:

| Outcome Observed by Caller | What Can Be Concluded |
|---|---|
| Valid success reply | Command confirmed per its semantics |
| Proven rejection before dispatch | That attempt was not sent over the evaluated path |
| Connection reset after sending | Cannot tell whether the server executed it |
| Command timeout | Cannot tell whether a write took effect |
| HTTP request to app expires | Does not cancel an in-flight Redis command |
| Client cancel / connection close | Does not roll back server-side mutations already executed |

An **UNKNOWN** state must be preserved as unknown rather than converted into "definitely failed" or "assumed succeeded".

## 2. Choose the Test Based on the Question

| Test | Fault Injected | What to Verify |
|---|---|---|
| Unable to open connection | Endpoint unavailable/refused | Failure latency, fallback, and retry bounds |
| Blackhole before request | Block client→server on known path | Caller timeout; whether side effect happened requires separate proof |
| Slow response | Add server→client latency | Command deadline, late responses, and correctness post-timeout |
| Lost response after execution | Allow request through, block reply | `UNKNOWN` state and retry/idempotency behavior |
| Drop active connection | Reset or shut down proxy | Reconnect, in-flight requests, and queuing |
| Redis stop/restart | Stop test container | Connectivity, data per persistence config, and recovery |
| Primary role change | Test topology with failover | Routing, data, and recovery duration |
| Prolonged failure | Block for seconds under bounded load | Backpressure, heap, in-flight count, and retry storms |

Do not use a single "stop Redis" action to represent every failure. It simultaneously affects connections, process lifetime, persistence, and topology discovery, making it hard to isolate the effects of a lost response.

### Which Layer Do Mock Exceptions Serve?

A mock throwing a timeout tests service-level control flow: which error is returned, whether fallback runs, or whether metrics are recorded. It does not prove a real request reached Redis, whether the driver replays it, or whether connections recover afterward.

You need unit tests for policies and integration tests using a real client/proxy for I/O semantics. The two layers complement each other.

## 3. Test Topology with an Independent Observation Path

```text
Application under test -> TCP proxy -> Test Redis
                                         ^
Test observer ---------------------------|

Proxy control API: toggle toxics without passing through the faulted path
```

- **The application path** must genuinely route through the proxy; seeding directly does not prove application requests traverse the proxy.
- **The observer** connects directly to the same primary Redis to inspect state, unaffected by toxics on the application path.
- **The control plane** manages the proxy independently so debugging remains possible when the data plane is blocked.

The observer is a test verification tool. It does not imply production applications get a "side channel" to bypass failure policies. In real systems, reconciliation paths must be intentionally designed into the architecture.

### Use Exclusively Owned Data

Create keys of the form:

```text
t:redis-learning:<test-token>:counter
```

Only this test writes to that key. If a shared counter has multiple writers, a value of `1` cannot identify which request ran.

Before injecting faults, verify both the observer path and the proxy path work. If the baseline already fails, do not count a fault-injection test as passing simply because subsequent operations also throw exceptions.

## 4. What Does Toxiproxy Simulate?

Toxiproxy is a TCP proxy with a control API for adding/removing fault conditions. It can inject latency, limit bandwidth, close connections, or block byte streams by direction. Testcontainers provides a module to run this proxy in test environments. See [Testcontainers Toxiproxy](https://java.testcontainers.org/modules/toxiproxy/).

### 4.1. Call the Two Directions Correctly

| Toxiproxy Direction | Byte Stream |
|---|---|
| `UPSTREAM` | Client → server |
| `DOWNSTREAM` | Server → client |

To test "server wrote but caller never received the reply", block `DOWNSTREAM` while leaving `UPSTREAM` open. Blocking both directions before sending does not create the same condition.

A latency toxic delays bytes, whereas timeout/reset toxics have distinct semantics. Do not treat a delayed response as permanently dropped if it can still arrive later. Refer to directions and toxic types at [Toxiproxy](https://github.com/Shopify/toxiproxy).

### 4.2. It Is a Byte Proxy, Not a Redis Transaction Coordinator

One TCP write or proxy chunk does not always correspond to one Redis command. Pipelining, buffering, and framing can pack multiple commands into the same byte stream.

Do not choose "cut after N bytes" and assume you cut cleanly after the third command without matching protocol framing and evidence. With TLS passthrough, the proxy can still delay/drop TCP traffic without understanding encrypted command contents.

### 4.3. Deterministic First, Randomized Later

Start with fixed latency, a clear direction, and a single isolated request. Only after you have a reproducible test should you add jitter or probabilistic faults to explore broader conditions.

Randomized fault tests should log seeds/parameters whenever possible alongside diagnostic data. A red test that cannot be reproduced is hard to distinguish from environment noise or test bugs.

## 5. Setting Up the Proxy in Testcontainers

### 5.1. Dependency and Infrastructure Baseline

At the Testcontainers 1.21.3 baseline, typical modules include core, `junit-jupiter`, and `toxiproxy`, together with compatible Lettuce/JUnit versions. Do not mix artifact names from generation 2.x into a 1.x BOM without cross-checking.

Images should be pinned for your project's test suite. Examples below use `redis:7.4.2` and `ghcr.io/shopify/toxiproxy:2.5.0` as illustrative pins, not recommendations for the latest operational versions.

### 5.2. Resource Creation Snippet

```java
Network network = Network.newNetwork();

GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.2"))
    .withNetwork(network)
    .withNetworkAliases("redis-under-test")
    .withExposedPorts(6379);

ToxiproxyContainer toxiproxy = new ToxiproxyContainer(
        DockerImageName.parse("ghcr.io/shopify/toxiproxy:2.5.0"))
    .withNetwork(network);

redis.start();
toxiproxy.start();

ToxiproxyClient control = new ToxiproxyClient(
    toxiproxy.getHost(), toxiproxy.getControlPort());

Proxy redisProxy = control.createProxy(
    "redis-test",
    "0.0.0.0:8666",
    "redis-under-test:6379"
);

String applicationHost = toxiproxy.getHost();
int applicationPort = toxiproxy.getMappedPort(8666);
String observerHost = redis.getHost();
int observerPort = redis.getMappedPort(6379);
```

These types belong to `org.testcontainers.containers`, `org.testcontainers.utility.DockerImageName`, plus `eu.rekawek.toxiproxy.Proxy` and `ToxiproxyClient` at this API baseline. The snippet shows fixture setup, not a complete JUnit class; place it inside a lifecycle that cleans up if any initialization step fails.

The proxy listens on port 8666 inside the container; the Java application on the host uses the mapped port. Upstream `redis-under-test:6379` resolves inside the Docker network, not as a hostname on the host JVM.

Proxy creation and mapped ports are demonstrated in [Testcontainers Toxiproxy source/test 1.21.3](https://raw.githubusercontent.com/testcontainers/testcontainers-java/1.21.3/modules/toxiproxy/src/test/java/org/testcontainers/containers/ToxiproxyTest.java).

### 5.3. Tear Down by Ownership

After the test: stop request sources, close created connections/clients, remove fixture-owned proxies/toxics if needed, stop containers, and close the fixture-owned network. If a fixture shares containers, do not stop them inside one method's teardown while another method runs.

Create a dedicated network/container for this test. Never point this example's control API at a proxy serving other tests without clear ownership.

## 6. Primary Scenario: Counter Incremented, Response Lost

### 6.1. Goal and Preconditions

The goal is to observe simultaneously:

```text
caller: timeout
Redis: counter transitioned from 0 to 1
application: no business retry yet
driver: no reconnect-driven replay in this isolated test
```

To isolate lost responses from driver replay, you can temporarily disable auto-reconnect on the test-specific client. This is an experimental isolation setup, not a conclusion that production apps should always disable reconnect.

Establish the connection and complete `PING` before enabling the toxic. Enabling response blocking from the start can cause the client to time out during handshake/`HELLO`/`AUTH` before ever sending `INCR`, turning the test into a different phase altogether.

### 6.2. Verification Method Using a Ready Connection

The snippet below uses a prepared fixture:

- `application`: Lettuce connection routed through the proxy, with a 300 ms command timeout, no business retries, and auto-reconnect disabled for this test.
- `observer`: sync connection directly to the same Redis, bypassing the proxy.
- `redisProxy`: newly created proxy with no other active toxics.
- `key`: unique test-owned key.

```java
import eu.rekawek.toxiproxy.Proxy;
import eu.rekawek.toxiproxy.model.ToxicDirection;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

static void verifyAppliedWriteWithoutReply(
        Proxy redisProxy,
        StatefulRedisConnection<String, String> application,
        RedisCommands<String, String> observer,
        String key) throws Exception {
    observer.set(key, "0", SetArgs.Builder.ex(300));
    assertEquals("PONG", application.sync().ping());
    assertEquals("0", observer.get(key));

    var blockedReplies = redisProxy.toxics().timeout(
        "block-write-reply", ToxicDirection.DOWNSTREAM, 0);

    try {
        assertThrows(RedisCommandTimeoutException.class,
            () -> application.sync().incr(key));

        await("INCR reached Redis despite lost reply")
            .pollInterval(Duration.ofMillis(25))
            .atMost(Duration.ofSeconds(3))
            .until(() -> "1".equals(observer.get(key)));

        assertEquals("1", observer.get(key));
    } finally {
        try {
            // Do not reuse this test connection after the fault.
            application.close();
        } finally {
            try {
                blockedReplies.remove();
            } finally {
                observer.unlink(key);
            }
        }
    }
}
```

A `timeout` toxic with value `0` blocks data in the chosen direction for as long as it remains active. Do not assume buffered bytes will cleanly flush after removal; the fixture closes the test connection before removing the toxic. Check toxic details against the exact proxy/client versions in use.

Awaitility here only observes state over the direct path. It does not swallow network errors as success. If the observer never sees `1`, the test failed to establish the "write applied" condition and must fail/report that setup condition was not met.

### 6.3. Client Configuration for the Isolated Test

Example client setup before opening the connection:

```java
RedisURI uri = RedisURI.Builder.redis(applicationHost, applicationPort)
    .withTimeout(Duration.ofMillis(300))
    .build();

RedisClient applicationClient = RedisClient.create(uri);
applicationClient.setOptions(ClientOptions.builder()
    .autoReconnect(false)
    .requestQueueSize(16)
    .timeoutOptions(TimeoutOptions.enabled(Duration.ofMillis(300)))
    .build());

StatefulRedisConnection<String, String> application =
    applicationClient.connect();
```

Import the corresponding `io.lettuce.core` types and shut down `applicationClient` in teardown outside the verification method. The observer maintains its own client/lifecycle. The 300 ms timeout is illustrative; pick a value comfortable for baseline latency while shorter than the injected fault.

Client options are inherited by connections at creation time and do not retroactively change already-open connections. See [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

### 6.4. This Probe Does Not Yet Test the Entire Application

This provides baseline evidence: a timeout can accompany an already-applied write. It does not prove the service's `UNKNOWN` policy, HTTP responses, idempotency, persistence, or failover are right.

After the baseline probe, route requests through the actual service under test while keeping the proxy and observer path, then assert business state and responses per contract.

## 7. Delayed Response and Late Response Variants

You can inject fixed `DOWNSTREAM` latency:

```java
var latency = redisProxy.toxics().latency(
    "slow-reply", ToxicDirection.DOWNSTREAM, 1_500);
```

With a 300 ms command timeout, the caller times out before the reply arrives. This is a delayed response, not necessarily bytes dropped forever.

Verify:

- Timeouts propagate to the caller with the right error classification.
- A late response is never recorded by the application as a second success.
- Callbacks and resources of expired requests are managed properly.
- Subsequent requests on a shared connection behave according to driver semantics.

In narrow unit-like fault tests, closing the connection after failure avoids mixing late replies with new attempts. In production-like tests, keep shared connection configurations intact to observe real behavior; never silently close shared connections after every timeout to mask bugs.

## 8. Disconnecting an Active Connection and Recovery

### 8.1. Severing the Path Differs from Stopping Redis

Shutting down the proxy or resetting TCP breaks the application's path while Redis and the observer stay healthy. That is useful for testing reconnect without simultaneously altering server state.

A phased test looks like:

```text
healthy baseline
    -> send several identified requests
    -> sever proxy
    -> observe errors/queuing per policy
    -> restore proxy
    -> observe connectivity and new operations
    -> reconcile earlier request states
```

Never assert only that "`GET` works again after recovery". Inspect how many times in-flight or queued commands actually executed during the outage.

### 8.2. Reconnect, Replay, and Retry Are Three Separate Mechanisms

| Mechanism | Responsibility |
|---|---|
| Reconnect | Re-establishes the network connection |
| Driver replay | Resends unfinished commands per client policy |
| Business retry | Issues a new attempt for a service/request intent |

Lettuce documents its command execution semantics and limits across disconnects; commands can execute more than once depending on the configured mode. Client command state lives primarily within the logical connection/JVM lifecycle, not a durable outbox. See [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

A test disabling auto-reconnect to isolate lost replies does not replace dedicated tests using the application's real replay settings. Also, never assume disabling retries in service code eliminates all re-sending by the driver or framework.

### 8.3. New Requests While Disconnected

Verify the application's chosen strategy: fail fast, wait in a bounded queue, or another mechanism. When a queue is full, rejection errors must not automatically trigger an immediate unbounded retry loop.

Hold the fault long enough to observe resource limits, then check burst load upon recovery. Never inject a 20 ms blip and conclude the system survives a multi-minute outage.

## 9. Testing UNKNOWN Outcomes and Service Idempotency

### 9.1. A Counter Without a Request ID Is Not Business-Safe

`INCR` increments on every execution. If a reply is lost and `INCR` is called again, the counter increments again. That follows Redis semantics rather than being a server bug. See [INCR](https://redis.io/docs/latest/commands/incr/).

For an intent that must take effect once, the application needs a stable identifier and somewhere to keep outcome evidence. Contract pattern:

```text
apply(requestId, payload)
    -> already completed: return same result per contract
    -> not yet completed: apply via appropriate atomic mechanism
    -> same ID with different payload: reject / handle conflict
```

If effects live entirely in Redis, a script/Function storing a marker and changes within an appropriate scope with designed error paths may work. If side effects live in another database or external service, you need an inbox/transaction/idempotency mechanism at that destination. A separate Redis marker does not create cross-system atomicity.

### 9.2. End-to-End Test Scenario

1. Send an intent with `requestId=r-42` through the faulted path.
2. Block the response while verifying via the observer/authoritative source that the first effect committed.
3. Verify the service does not report "definitely not executed" without evidence.
4. Remove the fault and retry with the same `requestId=r-42`.
5. Confirm total accepted side effects remain one and the returned result matches contract.
6. Retry with the same ID and a different payload; confirm it is not treated as a valid duplicate.

Asserting call counts on a mock repository is insufficient here. Verify both state and deduplication evidence coexist per contract.

### 9.3. Do Not Query a Slow Replica for UNKNOWN and Assume Not Executed

If the observer or application queries a replica, a missing marker might simply be replication lag. For lost-response tests, start against the same primary over an independent path.

If the real architecture reconciles against replicas, define a freshness contract or fallback so a stale miss never triggers a brand-new side effect.

## 10. Do Not Inject Faults at the Wrong Layer and Draw Conclusions About Another

### 10.1. CLIENT KILL

Redis provides `CLIENT KILL` to disconnect clients matching a filter. When used in tests, target only the exact connection ID owned by the fixture from a separate control path.

Never use a broad filter that kills all clients and accidentally disconnects the observer, health checks, or other tests. Killing a connection also does not prove whether a specific command executed before the disconnect. See [CLIENT KILL](https://redis.io/docs/latest/commands/client-kill/).

### 10.2. CLIENT PAUSE

`CLIENT PAUSE` suspends command processing per server mode and duration. It can be useful in specialized single-tenant Redis tests, but it is not the same as dropping one client's reply.

Running `PAUSE` on a shared server can also stall control and observer paths depending on mode semantics. Do not treat it as a side-effect-free replacement for a per-path proxy. See [CLIENT PAUSE](https://redis.io/docs/latest/commands/client-pause/).

### 10.3. Stopping the Container

Stopping/restarting a container tests process survivability and persistence configuration. If a restarted container starts with an empty dataset, distinguish data loss due to disabled persistence from a command lost on the network.

A `GET` returning `null` after restart does not prove the earlier write never executed. It may have executed and been lost during the crash.

### 10.4. TCP Packet Loss Differs from Selective RESP Reply Loss

TCP includes retransmission and stream ordering. A byte/socket-level fault does not always mirror packet loss across every infrastructure layer. Document the exact fault model tested; do not call every latency/reset or dropped stream "packet loss".

## 11. Measure Timeouts and Resource Limits Together

Deadlines may span connect, command, future wait, request, and total test duration. Distinguish which layer expired and log timestamps by phase.

A test should record:

```text
fault activation confirmed
command dispatched
observer saw effect
caller received timeout/error
fault removed
client recovery observed
business reconciliation completed
```

Use a monotonic clock to measure elapsed intervals in tests. Do not assert "timeout equals exactly 300 ms": scheduling, queuing, and transport jitter exist. Choose meaningful bounds to catch unbounded waits or over-budget retries, and log actual timings on failure.

During the outage, track:

- Logical requests versus actual execution attempts.
- In-flight commands/futures and queue depth.
- Reconnects, rejected requests, and unfinished callbacks.
- Heap, threads/executors, and pool wait times.
- `UNKNOWN` counts and reconciliation completion times.
- Post-recovery throughput/latency, not just pre-fault baselines.

A caller timing out quickly while leaving unbounded background tasks running is not healthy recovery. A circuit breaker stopping new calls also does not resolve in-flight writes whose outcomes remain unknown.

## 12. Cluster, Sentinel, and Bypassed Proxy Paths

A cluster-aware client can connect to a bootstrap endpoint and then discover real node addresses. If only the bootstrap endpoint is proxied while topology returns direct node addresses, subsequent commands can bypass the proxy.

With Sentinel, the control endpoint and data endpoint are distinct paths. Blocking Sentinel is not blocking the primary; blocking an old primary does not automatically block the newly promoted primary after failover.

Draw the real topology map:

```text
JVM -> bootstrap/control endpoint
JVM -> each shard's primary
JVM -> replicas if ReadFrom applies
JVM -> new primary after topology refresh
```

Every path relevant to the fault model must be routed or observed properly. Verify the actual addresses the client connects to, not just the initial URI string in the test.

Start lost-response tests on standalone Redis to minimize variables. Dedicated topology tests require per-shard/per-role proxy mappings and observers.

## 13. Cleanup and Preventing Contamination of Later Tests

### 13.1. Shutdown Sequence

A reference order:

1. Stop submitting new requests and shut down test retries/schedulers.
2. Identify in-flight futures/tasks and await or cancel them per policy.
3. Close test connections you do not intend to reuse, especially when responses were held/dropped.
4. Remove toxics or delete fixture-owned proxies via the control plane.
5. Reconcile final state and delete owned keys via a clean path.
6. Close fixture-owned observers, clients, containers, and networks.

If a test specifically verifies reconnect on the same connection, keep it open for that purpose, but ensure final teardown prevents background replays from recreating keys after cleanup.

### 13.2. Cleanup Failures Must Also Be Reported

Use `finally` or lifecycle hooks to remove toxics even when assertions fail. If removing a toxic, closing a connection, or deleting keys also errors, never suppress the original test exception.

Do not issue a global reset on a proxy server serving other tests. Proxy/toxic names and containers should be scoped or coordinated via class lifecycles. Parallel execution is unsafe if multiple tests toggle a single shared proxy without isolation.

### 13.3. Require a Baseline Check for the Next Test

A subsequent test should never double as the recovery verification of an earlier test. Every fault test must prove its own baseline, active fault, and recovery or cleanup. Leftover failures must surface in the test that caused them.

## 14. Outcome Matrix and Practice Exercises

| Scenario | Caller Assertion | Data Assertion | Recovery Assertion |
|---|---|---|---|
| Initial connection refused | Errors within budget | Do not assume side effect if unsent | New connections work once endpoint is up |
| Delayed `GET` response | Timeout/error per policy | Data unchanged | New requests are not stuck indefinitely |
| Reply lost after `INCR` | `UNKNOWN` or right-layer exception | Counter incremented per observer | No blind retry creating extra increments |
| Replay enabled | Errors/completes per contract | Count actual side effects | Idempotency or duplicate policy upheld |
| Idempotent write with same request ID | Result retrievable | Single accepted side effect | Retry returns matching result |
| Prolonged outage under bounded load | Bounded rejections/waits | No out-of-scope writes | Queue/heap and recovery burst controlled |

Practice exercises in an isolated environment:

1. Start Redis and the proxy; verify the application traverses the proxy while the observer connects directly.
2. Write a fixed `DOWNSTREAM` latency test for `GET`; measure caller failure within reasonable bounds.
3. Implement the `INCR` lost-response scenario and prove `caller timeout / server counter=1`.
4. Re-enable your application's real reconnect/replay settings in a separate test; reconcile actual side-effect counts.
5. Add a service with request ID/idempotency and retry the same intent after failure.
6. Sever connections longer under bounded request load; observe queuing and recovery.
7. Intentionally fail an assertion to verify the fixture still removes toxics and closes resources.
8. If using Cluster/Sentinel, map post-discovery paths before expanding fault tests.

A fault-test profile must document the fault model, trigger point, timeouts, replay/retry policy, observation routes, data invariants, and cleanup. The value of fault injection lies in proving the application upholds its contract when information is lost—not merely making a Java call throw an exception.