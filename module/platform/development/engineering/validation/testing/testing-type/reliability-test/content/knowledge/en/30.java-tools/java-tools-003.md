# Toxiproxy or Equivalent Proxy for Simulating Connection Faults

A dependency can be healthy when checked directly yet still cause failures for the application when the link between the two services suffers latency, disconnection, or bandwidth throttling. Stopping a dependency simulates only part of network failures; real systems also encounter mid-stream connection resets, responses arriving after deadlines, truncated payloads, or open connections that stop transmitting data.

Toxiproxy is a TCP proxy that can be placed between an application and a dependency to create controlled network conditions. The test harness adds or removes toxics such as latency, bandwidth, timeout, slow close, slicer, limit data, or reset peer. The application connects to the proxy; the proxy forwards to the real dependency and applies faults to the data stream. This allows testing timeouts, retries, connection pools, circuit breakers, backpressure, and recovery without modifying dependency code.

Toxiproxy simulates faults at the TCP connection layer. It does not by itself simulate DNS failures, HTTP 429, CPU exhaustion, disk failures, or database leader elections. A trustworthy conclusion requires verifying that the fault is active on the right path, the workload meets requirements, telemetry is complete, and the fault is cleanly removed. This lesson covers topology, toxics, Java/JUnit integration, SLIs/SLOs, and recovery evidence.

## 1. What Problem Does Toxiproxy Solve?

In a service architecture, applications commonly call databases, caches, message brokers, or other HTTP services over the network. When a dependency fails to respond on time, the caller can hold threads, connections, and memory; retries amplify request counts; queues grow; and failures cascade into other features.

Toxiproxy provides an intermediary point to control TCP streams:

~~~text
Order Service
     |
     | TCP connection to proxy listener
     v
Toxiproxy
     |
     | TCP connection to upstream
     v
Inventory Service
~~~

The application configures its endpoint to the proxy address. The proxy forwards data to the real upstream. When the test adds a toxic, the proxy applies fault conditions to the connection stream in the chosen direction.

Commonly simulated scenarios:
- Adding latency and jitter so a dependency responds slowly or erratically.
- Limiting bandwidth to induce slow data transmission.
- Stopping data flow or closing connections.
- Truncating a stream after a certain number of bytes.
- Splitting data into small chunks and delaying them.
- Slowing down connection closure.
- Resetting the TCP peer to test connection resets.
- Removing the fault and observing reconnection, retries, and backlog drain.

## 2. Distinguishing Connection Faults from Application Errors

Toxiproxy operates at the TCP layer. Distinguish clearly:

| Fault Type | Example | Suitable for Toxiproxy? |
|---|---|---|
| Data transmission latency | TCP response arrives slowly | Yes |
| Low bandwidth | Data stream is rate-limited | Yes |
| Connection reset | TCP connection is reset | Yes, depending on toxic and direction |
| Stream cut mid-flight | Connection closes after a byte count | Yes |
| DNS lookup failure | Hostname fails to resolve | Not directly |
| Expired TLS certificate | Handshake or certificate validation fails | Does not simulate certificate content |
| HTTP 429 or 503 | Application returns status per contract | Not directly |
| Database deadlock | Transaction lock conflict | No |
| CPU or heap exhaustion | Process runs out of resources | No |
| Primary database failover | Role change and replication | Not directly |
| Multi-layer network packet loss | Real packet drops on the network | Does not replace kernel/router network impairment |

Toxiproxy does not decrypt or modify HTTP content. With TLS pass-through, the proxy forwards encrypted bytes; it can slow down or reset the connection, but it cannot deliberately craft an HTTP 429. If you need DNS failures, TLS identity errors, HTTP status codes, or business errors, use tools at the corresponding layer.

## 3. Placing the Proxy Correctly on the Application Path

A test is meaningful only if traffic actually traverses the proxy. If the application still has a direct endpoint to the dependency, it can bypass the fault and the test creates false confidence.

~~~text
Test Harness
  | inject/remove toxic
  v
Toxiproxy Admin API

Order Service
  | inventory.test:8666
  v
Toxiproxy
  | inventory:8080
  v
Inventory Service
~~~

Topology requirements:
- The application's dependency URL points to the proxy listener.
- The proxy's upstream points to the real dependency in the test environment.
- The Admin API is accessible only to the test harness or authorized operators.
- Verify whether both health checks and business requests traverse the proxy.
- Prevent the application from automatically falling back to a direct endpoint outside the scenario.
- Use distinct proxy names, ports, and run IDs to avoid collisions.
- Ensure network routes exist between proxy and upstream.
- Verify connectivity from the application process to the proxy and from the proxy to upstream.

If the dependency client opens a connection pool at application startup, create the proxy before starting the application context, or update configuration and safely recreate the pool. Toxic effects on already-open connections must be verified for your version; for highly repeatable tests, open fresh connections after installing the fault.

## 4. Core Components and Ports

A Toxiproxy setup typically consists of:
- **Toxiproxy server:** the process managing proxies and toxics.
- **Admin API:** REST API for creating proxies, adding/deleting toxics, and reading state.
- **Proxy:** TCP listener accepting client connections and forwarding to upstream.
- **Toxic:** a rule applying an effect to the data stream.
- **Client:** the application or test harness connecting through the proxy.
- **Upstream:** the target dependency.

The Admin API typically uses port `8474`; proxy listeners use user-configured ports, such as `8666`. Values can vary depending on how the server is run. Put ports in environment configuration and verify actual endpoints rather than hardcoding them across tests.

Never expose the Admin API to the public Internet or untrusted networks. Anyone with access to the API can alter traffic paths and disrupt dependencies. Restrict bind addresses, firewalls, and access permissions. Prefer stubbed dependencies or isolated staging; never target production endpoints without explicit approval and blast-radius controls.

## 5. Creating a Proxy via the REST API

A proxy requires a name, listen address, and upstream. Example:

~~~http
POST http://127.0.0.1:8474/proxies
Content-Type: application/json

{
  "name": "inventory",
  "listen": "0.0.0.0:8666",
  "upstream": "inventory:8080"
}
~~~

In this example:
- `inventory` is the proxy name.
- `0.0.0.0:8666` is the listener in the test network.
- `inventory:8080` is the upstream service.

The listen address must suit where the application runs. If the app is outside the container, publish the port or use an appropriate host address. If the app is on the same network, use internal service DNS.

After creation, verify the proxy appears in the list and is enabled. Check connectivity through the proxy with no toxics to establish a baseline. Never start a fault scenario before verifying the proxy forwards traffic normally.

## 6. Adding and Removing Toxics

Toxics are attached to a specific proxy. Example of downstream latency:

~~~http
POST http://127.0.0.1:8474/proxies/inventory/toxics
Content-Type: application/json

{
  "name": "inventory-latency",
  "type": "latency",
  "stream": "downstream",
  "toxicity": 1.0,
  "attributes": {
    "latency": 800,
    "jitter": 100
  }
}
~~~

Properties:
- `name`: toxic name for querying or deleting.
- `type`: toxic type.
- `stream`: direction of data affected.
- `toxicity`: probability of application per Toxiproxy semantics.
- `attributes`: toxic-specific parameters.

Remove a toxic via `DELETE` to the corresponding resource:

~~~http
DELETE http://127.0.0.1:8474/proxies/inventory/toxics/inventory-latency
~~~

API endpoints and response codes may vary by version. Check the API docs for the running server and verify create, list, and delete operations. A successful `POST` only confirms the rule was created; you still need to verify target, direction, and observable impact.

## 7. Understanding Upstream and Downstream Properly

A toxic can act in one direction:
- **Upstream:** data flowing from client to server/upstream.
- **Downstream:** data returning from server/upstream to client.

For HTTP requests, the request body typically travels upstream and the response body typically travels downstream. Direction names can be confusing depending on whether you view them from the application or the proxy. Before using them in a scenario, verify the running version's semantics with a probe: send identifiable data, add the toxic, and check which side is delayed or interrupted.

For gRPC streaming or custom TCP protocols, both directions may carry business data. Choose direction based on actual data flow rather than client/server labels alone.

## 8. Commonly Used Toxics

| Toxic | Effect | Suitable Hypothesis |
|---|---|---|
| `latency` | Adds delay | Caller respects deadlines |
| `bandwidth` | Caps transfer rate | Backpressure and bounded buffers |
| `timeout` | Stops forwarding data or closes connection per config | Timeouts, retries, and breakers operate |
| `reset_peer` | Resets TCP connection | Client reconnects without duplicates |
| `limit_data` | Caps bytes before cutting connection | Parser rejects truncated payloads |
| `slicer` | Splits stream into small chunks with delay | Parser handles byte streams properly |
| `slow_close` | Delays connection closing | Shutdown and pool eviction are bounded |

Select the appropriate toxic from the hypothesis. A toxic name resembling the target fault does not by itself prove the semantics match.

## 9. Latency and Jitter

The `latency` toxic adds waiting time to data forwarded through the proxy. Common attributes:
- `latency`: added delay in milliseconds.
- `jitter`: additional variation around the delay.

For example, `100` ms simulates mild network slowness; `800` ms can push requests close to or past client timeouts. Jitter creates a variable response-time distribution instead of making every request equally slow.

Scenario:
1. Measure baseline latency without toxics.
2. Add latency with the defined values.
3. Confirm requests through the proxy slow down accordingly.
4. Run a workload with controlled concurrency.
5. Measure p50, p95, p99, timeouts, and in-flight requests.
6. Verify retries, circuit breakers, and deadlines.
7. Remove the toxic.
8. Confirm latency returns to baseline within the recovery window.

Do not treat the configured delay as the actual observed latency. Proxy scheduling, networking, and workload can cause observed latency to differ from the toxic value. Use histograms and traces to verify impact.

## 10. Bandwidth

The `bandwidth` toxic limits data transfer rate according to the tool's semantics. It is useful for testing large response payloads, data synchronization, file transfers, large-payload consumers, client timeouts, backpressure, and queue growth.

Use payloads of known size; measure transfer time, throughput, timeouts, buffer memory, and open connection counts. Do not confuse a bandwidth limit with packet loss. Low bandwidth makes data arrive slowly; it does not necessarily drop bytes. To test truncated payloads or mid-flight disconnections, use another suitable toxic.

## 11. Timeout and reset_peer

The `timeout` toxic can stop data forwarding or close the connection depending on configuration. Exact timeout values and semantics must be verified for your version. The client may observe a read timeout, socket timeout, or connection reset depending on protocol and client library.

Use `timeout` to verify:
- Client timeouts trigger on schedule.
- Request threads are released.
- Retries are bounded.
- Circuit breakers transition state properly.
- Connection pools evict faulty connections.
- Whether server-side requests keep running after client timeouts.
- When the toxic is removed, the client reconnects successfully.

`reset_peer` simulates a TCP connection reset. Test cases include resetting before the request is fully sent, after the request reaches upstream but before the response, during response transmission, or on long-lived pooled connections.

A proxy alone cannot guarantee a reset occurs at a specific business boundary using generic toxics. To test cases where the server committed but the response was lost, combine business markers, server-side hooks, or application-layer fault points. After a reset, check transaction status by command ID or idempotency key before retrying.

## 12. Limit Data and Slicer

The `limit_data` toxic limits the amount of data transferred before the connection closes or the toxic stops forwarding per version semantics. It is useful for testing truncated large JSON responses, incomplete binary messages, aborted file downloads, and incomplete protocol frames.

Pass criteria:
- The client does not parse an incomplete payload as valid data.
- Business state is not marked complete when the payload is incomplete.
- Retries occur only if the operation and protocol permit.
- Buffers are released after connection close.
- New requests succeed after the toxic is removed.

`slicer` splits a stream into small chunks. Common attributes include `average_size`, `size_variation`, and `delay`. It exposes false assumptions that a single read always returns an entire message or one write corresponds to one read. TCP is a byte stream; packet or write boundaries are not business message boundaries.

Use a payload of known size and checksum, add `slicer`, verify the parser reassembles all bytes, and compare checksums. `slicer` is especially useful for custom TCP protocols and streaming; for standard HTTP clients, focus on timeouts, buffering, and incomplete responses.

## 13. Slow Close and Toxicity

The `slow_close` toxic delays closing a connection. It can test client shutdown, pool eviction, server draining during deploys, held threads/connections, and graceful shutdown when a dependency is slow to close sockets. Monitor connection counts, pending pool requests, thread states, and shutdown duration.

`toxicity` generally represents the probability that the toxic is applied per Toxiproxy semantics. A value of `1.0` is used for reproducible acceptance tests; lower values produce uneven impact. Record `toxicity` and toxic attributes in the report. If using a lower probability, ensure enough samples and multiple independent invocations. `toxicity` is not a general network packet-loss rate.

## 14. Docker, Testcontainers, and Network Topology

Toxiproxy can run as a standalone process, container, or service in the test environment. Testcontainers provides a Toxiproxy module in certain versions; verify the actual API and dependency for your version.

Integration model:
1. Start the dependency container.
2. Start Toxiproxy on the same network.
3. Create a proxy pointing to the dependency.
4. Configure the application or test client to use the proxy endpoint.
5. Run a baseline.
6. Add the toxic, run the scenario, and collect evidence.
7. Remove the toxic and verify recovery.
8. Delete the proxy and close containers and networks.

If the app and Toxiproxy share a Docker network, the app typically calls the proxy by service name and internal port. If the test runs from the host, retrieve the runtime-mapped port. Do not assume fixed hostnames or ports.

## 15. Java Integration via the REST Admin API

The Admin API can be called using Java `HttpClient`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class ToxiproxyAdmin {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
    private final String baseUrl;

    ToxiproxyAdmin(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    HttpResponse<String> postJson(String path, String json)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + path))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString());
    }

    HttpResponse<String> delete(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + path))
            .timeout(Duration.ofSeconds(5))
            .DELETE()
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Example creating a proxy and a toxic:

~~~java
String createProxy = """
{
  "name": "inventory",
  "listen": "0.0.0.0:8666",
  "upstream": "inventory:8080"
}
""";

String addLatency = """
{
  "name": "inventory-latency",
  "type": "latency",
  "stream": "downstream",
  "toxicity": 1.0,
  "attributes": {
    "latency": 800,
    "jitter": 100
  }
}
""";

ToxiproxyAdmin admin =
    new ToxiproxyAdmin("http://127.0.0.1:8474");

var created = admin.postJson("/proxies", createProxy);
if (created.statusCode() < 200 || created.statusCode() >= 300) {
    throw new IllegalStateException(
        "Proxy creation failed: " + created.statusCode());
}

var toxic = admin.postJson(
    "/proxies/inventory/toxics", addLatency);
if (toxic.statusCode() < 200 || toxic.statusCode() >= 300) {
    throw new IllegalStateException(
        "Toxic creation failed: " + toxic.statusCode());
}
~~~

Status codes and endpoints may differ by version or wrapper. Adapters should check API docs, handle timeouts/response bodies, and verify the toxic exists with the expected configuration.

## 16. Java Client Library and Abstraction

You can use a Toxiproxy Java client library instead of raw REST calls. Choose a version compatible with your server/JDK, verify the actual packages/APIs, and pin the version in your build.

Whether using a client library or REST, define an internal abstraction:
- `createProxy(name, listen, upstream)`
- `addLatency(proxy, direction, latency, jitter)`
- `addBandwidth(proxy, direction, rate)`
- `addReset(proxy, direction)`
- `addTimeout(proxy, direction, timeout)`
- `listToxics(proxy)`
- `removeToxic(proxy, toxicName)`
- `deleteProxy(proxy)`
- `verifyProxyHealthy(proxy)`

An abstraction keeps tests focused on the hypothesis rather than HTTP details. Do not obscure the toxic name, direction, and attributes in logs.

## 17. Orchestrating Dependency Faults in JUnit

A JUnit test should have these phases:
1. Create the proxy and configure the application endpoint.
2. Verify baseline behavior with no toxics.
3. Add a toxic with a unique name.
4. Confirm the toxic exists and affects the intended target.
5. Run the workload.
6. Collect observations from the app, dependency, and metrics.
7. Assert behavior during the fault window.
8. Remove the toxic in `finally`.
9. Await recovery and verify business state.
10. Delete the proxy and release resources.

Example with a project-specific fixture:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InventoryNetworkReliabilityTest {

    @Test
    void inventoryLatencyDoesNotCreateUnboundedRetries() {
        try (NetworkFaultScenario scenario =
                 NetworkFaultScenario.openIsolated()) {

            scenario.createProxy("inventory", "inventory:8080");
            scenario.routeApplicationThroughProxy("inventory");

            Baseline baseline = scenario.captureBaseline();
            ToxicHandle toxic = scenario.addLatency(
                "inventory", "downstream", 800, 100);

            try {
                assertTrue(scenario.toxicIsActive(toxic));
                ScenarioObservation result =
                    scenario.runOrderWorkload();

                assertAll(
                    () -> assertTrue(result.generatorReachedTarget()),
                    () -> assertTrue(result.retryBudgetRespected()),
                    () -> assertTrue(result.requestDeadlineRespected()),
                    () -> assertEquals(0, result.duplicateOrders())
                );
            } finally {
                scenario.removeToxicAndVerify(toxic);
            }

            RecoveryObservation recovery = scenario.awaitRecovery();
            assertAll(
                () -> assertTrue(recovery.inventoryReachable()),
                () -> assertTrue(recovery.orderJourneySucceeded()),
                () -> assertTrue(recovery.retryRateReturnedToBaseline()),
                () -> assertTrue(recovery.noActiveToxics())
            );
        }
    }
}
~~~

`NetworkFaultScenario`, `ToxicHandle`, and the observation classes are illustrative abstractions. In real tests, save the baseline and compare against it; define deadlines for each phase and verify cleanup.

## 18. Latency and Timeout Scenarios

Suppose the Order service has a 1-second deadline for Inventory. The test aims to verify that a slow dependency does not hang requests indefinitely and retries do not exceed budget.

Design:
- Baseline: run a representative load with no toxics.
- Fault: add downstream latency higher than the deadline.
- Workload: send requests with distinct command IDs.
- Observation: client timeouts, server processing, in-flight requests, retry count, pending pool entries, and SLIs.
- Recovery: remove the toxic, run new synthetic requests, and monitor the backlog.

Pass criteria:
- Fault is confirmed on the right proxy and direction.
- Requests complete or fail within the deadline.
- Retry attempts do not exceed policy.
- Workers and connections are released within the deadline.
- Zero duplicate side effects are created.
- After removing the fault, new requests succeed and SLIs return to objectives.

Verify whether the server continues processing old requests after a client timeout.

## 19. Reset and Idempotency Scenarios

A reset can occur after the server receives the request but before the client receives the response. The caller does not know whether the operation committed.

Scenario:
9. Await recovery and verify business state.
10. Delete the proxy and release resources.

Example with a project-specific fixture:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InventoryNetworkReliabilityTest {

    @Test
    void inventoryLatencyDoesNotCreateUnboundedRetries() {
        try (NetworkFaultScenario scenario =
                 NetworkFaultScenario.openIsolated()) {

            scenario.createProxy("inventory", "inventory:8080");
            scenario.routeApplicationThroughProxy("inventory");

            Baseline baseline = scenario.captureBaseline();
            ToxicHandle toxic = scenario.addLatency(
                "inventory", "downstream", 800, 100);

            try {
                assertTrue(scenario.toxicIsActive(toxic));
                ScenarioObservation result =
                    scenario.runOrderWorkload();

                assertAll(
                    () -> assertTrue(result.generatorReachedTarget()),
                    () -> assertTrue(result.retryBudgetRespected()),
                    () -> assertTrue(result.requestDeadlineRespected()),
                    () -> assertEquals(0, result.duplicateOrders())
                );
            } finally {
                scenario.removeToxicAndVerify(toxic);
            }

            RecoveryObservation recovery = scenario.awaitRecovery();
            assertAll(
                () -> assertTrue(recovery.inventoryReachable()),
                () -> assertTrue(recovery.orderJourneySucceeded()),
                () -> assertTrue(recovery.retryRateReturnedToBaseline()),
                () -> assertTrue(recovery.noActiveToxics())
            );
        }
    }
}
~~~

`NetworkFaultScenario`, `ToxicHandle`, and the observation classes are illustrative abstractions. In real tests, save the baseline and compare against it; define deadlines for each phase and verify cleanup.

## 18. Latency and Timeout Scenarios

Suppose the Order service has a 1-second deadline for Inventory. The test aims to verify that a slow dependency does not hang requests indefinitely and retries do not exceed budget.

Design:
- Baseline: run a representative load with no toxics.
- Fault: add downstream latency higher than the deadline.
- Workload: send requests with distinct command IDs.
- Observation: client timeouts, server processing, in-flight requests, retry count, pending pool entries, and SLIs.
- Recovery: remove the toxic, run new synthetic requests, and monitor the backlog.

Pass criteria:
- Fault is confirmed on the right proxy and direction.
- Requests complete or fail within the deadline.
- Retry attempts do not exceed policy.
- Workers and connections are released within the deadline.
- Zero duplicate side effects are created.
- After removing the fault, new requests succeed and SLIs return to objectives.

Verify whether the server continues processing old requests after a client timeout.

## 19. Reset and Idempotency Scenarios

A reset can occur after the server receives the request but before the client receives the response. The caller does not know whether the operation committed.

Scenario:
1. Create a test transaction with a unique command ID/idempotency key.
2. Record baseline and confirm traffic passes through the proxy.
3. Add a reset toxic in the appropriate direction.
4. Send a write request and record the connection error.
5. Query transaction state at the authoritative source.
6. Retry with the same idempotency key if the contract permits.
7. Reconcile side effect counts.
8. Remove the toxic and run new requests.

Pass criteria:
- One command ID does not create multiple side effects.
- `UNKNOWN` outcomes are queried rather than assumed failed.
- Retries use the same idempotency key.
- Connection pools evict faulty connections and reconnect.
- Recovery does not trigger a retry storm.

Toxiproxy does not guarantee that the reset occurs after commit. To test the exact post-commit window, combine hooks in the server/database.

## 20. Low Bandwidth and Truncated Payloads

When bandwidth drops, measure throughput, transfer time, concurrent connections, buffer memory, queues, read timeouts, and cancellations. Pass criteria can include bounded memory growth, bounded queues, proper client timeouts, rejection of incomplete payloads, and backlog drain after recovery.

Use `limit_data` or an appropriate toxic to cut the connection before the payload finishes. Verify:
- The parser reports an error and does not return a bogus valid object.
- Temporary files are not marked complete.
- The database does not record completion state when the payload is incomplete.
- Retries are bounded and occur only when the operation is idempotent.
- Buffers are released.
- New requests succeed after removing the toxic.

Use payloads of known size, checksums, content length, or framing to verify integrity.

## 21. Recovery After Removing Toxics

Removing a toxic does not mean all existing connections automatically recover. Pools may hold broken connections; retry queues or circuit breakers may need time to transition state.

After removal:
- Confirm the toxic is no longer present in the Admin API.
- Probe the proxy and upstream.
- Open new connections if the pool needs to reconnect.
- Send synthetic transactions.
- Monitor error rate, latency, circuit breakers, and retry rate.
- Monitor in-flight requests and oldest queue age.
- Reconcile unknown transactions.
- Verify no unintended faults remain.

Use an explicit recovery deadline. If the service still does not recover, investigate connection pools, DNS caches, client retry state, upstream health, and circuit breakers.

## 22. Measuring SLIs/SLOs and Retry Amplification Factor

Toxiproxy generates the stimulus; SLIs/SLOs must be measured from user journeys or service contracts.

Metrics:
- Success rate by endpoint or business journey.
- p50, p95, and p99 latency.
- Timeout and connection reset counts.
- In-flight requests and queue depth.
- Connection pool active, idle, pending, and evicted counts.
- Retry attempts per original request.
- Retry ratio and retry budget exhaustion.
- Circuit breaker transitions.
- Dependency availability and latency.
- Recovery time after toxic removal.
- Business duplicate, unknown, and failed transactions.

Amplification factor at a dependency:

\[
A = \frac{\text{Attempts sent to dependency}}{\text{Related original requests}}
\]

For example, if 500 original requests generate 900 attempts to Inventory, the factor is 1.8. Count over the same time window and the same request population. Do not mix health checks or background traffic into the denominator if they are not part of the scenario.

If the generator fails to reach the offered rate or telemetry is missing, the test must be `INCONCLUSIVE`.

## 23. Ensuring Toxiproxy Does Not Become a Bottleneck

A proxy adds a hop and consumes CPU, memory, file descriptors, sockets, and network bandwidth. Under heavy load, Toxiproxy itself can saturate before the application.

To distinguish:
- Measure proxy CPU, memory, network, and open connections.
- Track active connections and errors.
- Run a baseline through the proxy with no toxics.
- Compare against the direct path in a controlled run if needed.
- Set capacity and load limits for the proxy.
- Separate proxy instances per dependency when appropriate.
- Do not run too many parallel tests over the same proxy.

If the proxy saturates, you cannot conclude that the dependency or application is the bottleneck. Record generator health and proxy health as prerequisites.

## 24. Limitations and Common Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Application bypasses proxy | Fault does not affect requests | Verify endpoints and trace/network path |
| Wrong toxic direction | Affects request instead of response | Probe direction before the scenario |
| Proxy not ready | Test fails on setup | Wait for Admin API and listener readiness |
| Leftover toxics | Subsequent tests are polluted | Clean up by toxic ID and verify list |
| Shared proxy names | Collisions across tests | Namespace by run ID |
| Low toxicity with small sample size | Fault does not occur | Use `1.0` for acceptance or sufficient samples |
| Connection pool reuses old sockets | Hard-to-reproduce results | Verify behavior on existing connections |
| Overloaded proxy | Proxy bottleneck mistaken for SUT bug | Monitor proxy and achieved load |
| Checking Admin API only | Does not prove fault impact | Verify via probes/metrics/traces |
| Toxic not removed when test fails | Environment left in broken state | `finally`, lease TTL, and watchdog |
| Claiming Toxiproxy simulates DNS or HTTP status | Wrong technical scope | Use tools at the proper fault layer |
| No side-effect reconciliation after reset | Duplicate transactions missed | Idempotency keys and authoritative queries |

## 25. Safety and Environment Isolation

Every scenario requires a target allowlist, dedicated environment or isolated namespace, run ID, owner, distinct proxy/toxic names, maximum fault duration, kill switch, cleanup, concurrency limits, and Admin API access control.

Never expose the Admin API on public addresses. Never let tests arbitrarily pick upstreams from untrusted input; validate hostnames, ports, and target allowlists before creating proxies.

If the test runner dies, `finally` cleanup will not execute. Use a watchdog outside the test JVM process or harness TTL/leases to remove toxics and isolate proxies. Save final state and report cleanup failure if removal cannot be confirmed.

## 26. Recommended Test Matrix

| Scenario | Stimulus | Main Assertions | Recovery Evidence |
|---|---|---|---|
| Latency exceeds deadline | `latency` + `jitter` | Timely timeouts, retry budget kept | Synthetic requests succeed |
| TCP reset | `reset_peer` | Client reconnects, no duplicates | Connection pool healthy |
| Truncated response | `limit_data` | Parser rejects incomplete payloads | New requests read full checksum |
| Low bandwidth | `bandwidth` | Backpressure, bounded memory and queues | Throughput returns to baseline |
| Chunked stream | `slicer` | Parser handles byte stream properly | Payload checksum matches |
| Slow connection close | `slow_close` | Shutdown/drain within deadline | Connection count drops |
| Unresponsive dependency | `timeout` | Circuit breaker/fallback accurate | Breaker recovers, SLIs met |
| Fault under load | `latency`/`reset` | p99, error rate, and blast radius within thresholds | Backlog drains, business state accurate |

On initial runs, vary only one toxic type at a time to establish causality. Only afterward combine a fault with load or a second fault if you have a specific hypothesis.

## 27. Reliability Test Execution Workflow

1. **Define the hypothesis:** journey, dependency, fault, workload, and expected behavior.
2. **Define thresholds:** SLIs/SLOs, retry budget, deadlines, RTO/RPO, and abort conditions.
3. **Prepare topology:** application routes through proxy and proxy reaches the right upstream.
4. **Verify baseline:** run requests with no toxics.
5. **Create fault:** add toxic with defined name, direction, attributes, and toxicity.
6. **Confirm fault:** read toxic status and probe impact at the target.
7. **Run workload:** record offered/achieved rate, request IDs, and run ID.
8. **Collect observations:** metrics, logs, traces, proxy status, and business state.
9. **Evaluate:** compare against predefined acceptance criteria.
10. **Remove fault:** delete toxic by ID and verify no rules remain.
11. **Verify recovery:** run synthetic transactions, measure SLIs, and check backlog.
12. **Reconcile:** check duplicate, missing, and unknown transactions and data.
13. **Cleanup:** delete proxies, stop generators, and release leases.
14. **Report:** record toxic configuration, timestamps, results, artifacts, and measurement limits.

If the fault is not confirmed, the generator fails to reach load, or the proxy saturates, classify as `INCONCLUSIVE` rather than `PASS`. If the system violates acceptance criteria under valid test conditions, classify as `FAIL`. If a safety guard halts the test, record `ABORTED`.

## 28. Example: Order Service When Inventory Is Slow

Suppose the Order service calls Inventory through a proxy. The order-creation journey SLO specifies success rate and p99 under an approved workload. The Inventory client has a deadline and retry budget.

Scenario:
1. Create the Inventory proxy and configure the Order service to call its listener.
2. Run a baseline to measure p99, success rate, and request rate.
3. Add downstream latency higher than the client's deadline.
4. Confirm the latency toxic is active and requests actually traverse the proxy.
5. Send a workload with distinct command IDs.
6. Count attempts at Order and Inventory; monitor pending pool items and threads.
7. Query order state to detect duplicate side effects.
8. Remove the toxic and verify no rules remain on the proxy.
9. Send new synthetic orders and monitor SLIs.
10. Reconcile commands with `UNKNOWN` outcomes.

Pass criteria:
- Fault is active on the right Inventory proxy.
- Generator achieves offered load.
- Requests time out or degrade per contract.
- Retries stay within budget and cause no retry storm.
- Threads/connections are released within deadline.
- Zero duplicate orders or inventory reservations.
- After recovery, synthetic orders succeed and SLIs return to objective.

If the latency toxic is added but the Order service still connects directly to Inventory, the test is invalid. If the proxy saturates, the result likewise does not prove the limits of the Order service.

## 29. Example: Reset and Unknown Transaction Outcome

Suppose the Payment service calls a provider through a TCP proxy. The client may lose the response after the provider has already recorded the transaction.

Scenario:
1. Create a payment request with a stable idempotency key.
2. Record transaction markers and baseline.
3. Add a reset toxic in the appropriate direction.
4. Send the request and record the connection error.
5. Query the provider sandbox or payment ledger by transaction reference.
6. If the status is already succeeded, do not send a new charge command with a different key.
7. Retry with the same key per contract or reconciliation.
8. Remove the toxic and verify new connections work.
9. Reconcile charge counts and payment status.

Toxiproxy only creates the disconnection condition; it does not guarantee the reset occurs after commit. To test the exact post-commit window, combine hooks in the provider sandbox or a test service with a defined fault point.

## 30. Evidence, Outcomes, and Checklist

Reports must contain run ID, scenario ID, target, Toxiproxy version, proxy name/listen/upstream, toxic name/type/stream/toxicity/attributes, create/active/remove timestamps, application/dependency versions, offered/achieved load, proxy health, SLIs/SLOs, retry/timeout/reset metrics, trace/log references, transaction markers, recovery duration, and cleanup outcome.

Distinguish:
- **Requested:** test sent the create-toxic command.
- **Configured:** Admin API confirms the toxic exists.
- **Confirmed:** probes/metrics prove the fault is affecting the right target.
- **Observed:** application exhibited recorded behavior.
- **Removed:** toxic was deleted or disabled.
- **Recovered:** journey and data have recovered.
- **Clean:** no faults, proxies, or leases belonging to the run remain.

**PASS** when proxy/upstream are right, the fault is confirmed, workload and telemetry are valid, behavior meets criteria, data invariants hold, recovery meets objective, and cleanup is clean.

**FAIL** when test conditions are valid but SLIs/SLOs or business contracts are violated, retries exceed budget, side effects are duplicated/lost, recovery is late, or resources are held unboundedly.

**INCONCLUSIVE** when traffic bypasses the proxy, the toxic is inactive/wrong direction, the generator fails to reach load, the proxy saturates, telemetry is missing, or transaction state after reset cannot be determined.

**ABORTED** when a safety guard or operator halts the scenario. Record whether toxics remain active, which upstream is in use, and remaining cleanup.

Checklist:
- [ ] Hypothesis states dependency, journey, and expected behavior.
- [ ] Application actually routes through the proxy, with no bypass paths.
- [ ] Proxy listener and upstream are verified.
- [ ] Admin API is restricted to the test environment.
- [ ] Toxic type, stream, toxicity, and attributes are recorded.
- [ ] Upstream/downstream direction is verified via probes.
- [ ] Baseline through the proxy passes before adding toxics.
- [ ] Active fault is confirmed on the right target.
- [ ] Generator achieves target workload without saturating.
- [ ] SLI/SLO, retry, timeout, and pool metrics are collected.
- [ ] Transactions and idempotency are reconciled after resets/timeouts.
- [ ] Recovery is measured via synthetic transactions and business state.
- [ ] Toxics are removed in `finally` with watchdog/TTL backup.
- [ ] No proxies, faults, or leases from the run remain after cleanup.
- [ ] Results distinguish `PASS`, `FAIL`, `INCONCLUSIVE`, and `ABORTED`.
- [ ] Report includes artifact references and limitations of the fault model.

Toxiproxy enables creating controlled TCP connection faults to test how an application responds to latency, jitter, low bandwidth, timeouts, resets, and incomplete data streams. Its value depends on traffic genuinely traversing the proxy, toxics being confirmed on the right target and direction, reliable workload and telemetry, and business state being reconciled after removing faults. When these conditions are turned into repeatable hypotheses and assertions, teams can evaluate timeouts, retries, connection pools, circuit breakers, and recovery with concrete evidence without over-extrapolating beyond the simulated TCP fault layer.
