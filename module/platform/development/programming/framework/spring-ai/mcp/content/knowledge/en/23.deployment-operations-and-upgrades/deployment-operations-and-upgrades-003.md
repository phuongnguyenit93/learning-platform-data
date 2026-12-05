# Designing Health Checks and Readiness by Transport

## 1. Why Can a "Running" MCP Server Still Be Unready?

In the **SPRING_AI_MCP** module, Spring AI helps applications build **MCP Servers and Clients** so AI can access tools, resources, and prompts through a unified contract. Applications can connect to MCP Servers via **STDIO**, **Streamable HTTP**, or other compatible transports, and then use `ChatClient` to execute tool calls chosen by the model.

When deploying into a live environment, a crucial question arises: **how do we know a process is alive, its endpoint accepts connections, and its capabilities are genuinely ready to serve users?**

For example:

- A Spring Boot JVM is running and returns `HTTP 200` on its health endpoint, yet **the MCP Client has not finished initializing**, so `tools/call` cannot run yet.
- An MCP Server over Streamable HTTP serves `/actuator/health`, but a misconfigured proxy breaks the `/mcp` route and returns `404` for every tool call.
- An STDIO MCP Server has a valid OS PID, yet **stdout is polluted with logs**, preventing the Host from parsing JSON-RPC.
- An MCP Host connects to three servers: orders is required, weather is optional. If the weather server fails, should the entire Host turn `NOT_READY`?
- Kubernetes restarts a Pod every time the database slows down because a developer placed the database connection inside the **liveness check**, triggering a restart storm instead of recovery.
- A new MCP Server starts in the Ready state, yet existing SSE streams are severed during a rolling update because no drain or session resumption policy exists.

These cases demonstrate that **process liveness**, **readiness for traffic**, and **correct MCP request handling** are distinct signals. Probe design must match **the process's role**, **transport**, **required vs. optional dependencies**, and **business risk level**.

This lesson belongs to the **Deployment, Operations, and Upgrades** chapter and focuses on **"Designing Health Checks and Readiness by Transport"** across Spring Boot Actuator, Kubernetes, MCP HTTP/STDIO, monitoring, testing, and real incident handling.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **startup**, **liveness**, **readiness**, and MCP functional testing.
2. Select appropriate probes for **Streamable HTTP**, **STDIO**, and legacy HTTP+SSE systems.
3. Configure Spring Boot Actuator and Kubernetes probes without turning transient dependency blips into restart loops.
4. Determine when an MCP Host must mark itself `NOT_READY` because a required server is disconnected.
5. Verify MCP health through handshakes, capability discovery, and read-only tools without side effects.
6. Build custom readiness indicators that are safe regarding latency, permissions, and consistency.
7. Separate authentication, TLS, network, session, and business errors when troubleshooting failed probes.
8. Design shutdown/draining, rolling updates, and tests verifying readiness accurately reflects serving capability.

## 2. Four Health Questions to Keep Separate

### 2.1. Startup: Has the Application Finished Initializing?

A **startup probe** answers: has the application cleared initialization enough to begin normal health checks? A JVM/Spring Boot app may need time to load classes, warm model clients, prepare connection pools, or initialize MCP transports.

In Kubernetes, `startupProbe` prevents `livenessProbe` from firing too early while the application is still booting. While `startupProbe` is configured and has not yet succeeded, liveness and readiness probes stay paused per Kubernetes rules; if startup fails within the allowed threshold, the container may be restarted.

**Never use a startup probe as proof that business MCP tools execute properly.** It only protects the startup window within a configured timeout.

### 2.2. Liveness: Does the Process Need to Be Restarted?

**Liveness** answers: can the process continue functioning, or is it deadlocked/stuck in a state where **a restart can recover it**?

Liveness should be lightweight and generally must not depend on:

- Another organization's database.
- A remote MCP Server across the network.
- A model provider.
- A long-running AI task.
- A payment API or vector store.

If liveness demands a database reply within 200 ms, a brief network flicker can cause Kubernetes to **repeatedly restart healthy applications**. That is a probe-induced operational outage, not effective self-healing.

`liveness=UP` **does not** prove tools work, users are authenticated, or `ChatClient` can produce answers.

### 2.3. Readiness: Should New Requests Be Routed to This Instance?

**Readiness** answers: is this instance capable of **serving the traffic it is expected to receive**?

For an HTTP MCP Server, conditions may include:

- Application startup has completed.
- The main HTTP listener/route is serving requests.
- Infrastructure or databases **required** by core tools are usable at the defined level.
- The service is not draining for shutdown.
- Critical schema/config initialization is ready.

For an MCP Host, readiness may also depend on **required MCP Servers**, though not necessarily on optional servers that the system can skip or report as degraded.

When readiness fails, Kubernetes normally **removes the Pod from Service endpoints receiving traffic**, rather than restarting it solely due to `readinessProbe` failure. The application can still finish in-flight work and recover on its own.

### 2.4. Functional Health: Is MCP Actually Handling Protocol and Capabilities?

**MCP functional testing** observes steps such as:

1. Establishing the proper connection, auth, and transport.
2. `initialize` and version/capability negotiation.
3. `tools/list` or corresponding capability discovery.
4. `tools/call` against a **dedicated read-only check tool**, if one exists.
5. Validating `CallToolResult`, `isError`, schemas, and permissions.
6. For a Client/Host, exercising a `ChatClient` round-trip when needed, without using a real LLM as liveness.

A simple `TCP connect` probe does not fully verify MCP. Yet running every E2E step—especially calling a real LLM—inside a Kubernetes readiness endpoint every few seconds is equally inappropriate due to latency, cost, and overload risks.

### 2.5. Summary Table

| Signal | Question | Must Be Fast & Stable? | Typical Response |
|---|---|---|---|
| Startup | Has initialization reached minimum readiness? | Yes, with a longer window than liveness | Wait; restart if threshold exceeded |
| Liveness | Would restarting fix the process state? | **Strictly yes** | Restart instance on repeated failures |
| Readiness | Should new requests be sent to this instance? | **Yes**, clear policy | Remove instance from routing |
| MCP synthetic check | Are transport and capabilities actually working? | Rate-limited frequency | Alert, degrade, update readiness snapshot |
| ChatClient E2E with real model | Does the model pick tools and synthesize accurately? | Expensive/non-deterministic | Scheduled smoke/regression tests; **never high-frequency probes** |

## 3. Selecting Probes for Each MCP Transport

### 3.1. Operational Map

```mermaid
flowchart TD
    D{Which MCP transport does the app use?}
    D -->|Streamable HTTP| H[MCP Server with HTTP listener]
    D -->|STDIO| S[Host manages child MCP Server process]
    D -->|Legacy HTTP + SSE| L[May split SSE GET + POST message routes]
    H --> H1[Actuator startup/liveness/readiness]
    H1 --> H2[Background initialize/discovery/functional checks]
    S --> S1[Process/Pipe/EOF and handshake]
    S1 --> S2[Bounded timeouts and restarts]
    L --> L1[HTTP Actuator + test both actual GET and POST routes]
    L1 --> L2[Test streaming and connectivity]
```

Transport determines **where checks happen**, without altering authorization rules: any probe touching sensitive data needs authentication, scoping, and a zero-side-effect policy.

### 3.2. Streamable HTTP Server

MCP over Streamable HTTP typically uses an HTTP endpoint such as `/mcp`; clients send JSON-RPC via POST and may receive JSON responses or SSE. Depending on version and capabilities, GET/DELETE may participate in event streams or session management.

A sound design:

- Spring Boot Actuator exposes `/actuator/health/liveness` and `/actuator/health/readiness`.
- Kubernetes probes **do not call `GET /mcp` directly expecting `200`**; the endpoint may require session/auth headers or reject bare GET probes.
- A separate **synthetic MCP client** checks `initialize`, discovery, and a read-only tool at low frequency/budget.
- If the HTTP listener sits behind a reverse proxy, an **external ingress check** verifies TLS, hostname, routing, headers, and proxy streaming.
- Readiness can incorporate **truly required** dependency states, without turning every readiness call into a fresh MCP session.

### 3.3. STDIO MCP Server

With STDIO, the MCP Host spawns a child process and communicates over stdin/stdout. A pure STDIO process **has no mandatory HTTP endpoint**; Kubernetes/Docker `HTTP GET /health` does not magically appear just because Spring Boot/Java is running.

Appropriate signals:

- The Host manages the PID/process lifecycle, detecting process exit, EOF, and broken pipes.
- Verify startup and `initialize` complete within a timeout.
- Optionally check `ping`/capabilities per **supported SDK and protocol**, never sending side-effecting calls.
- When needed, monitor the process via a supervisor/sidecar or Host-aggregated connection status.
- Reserve stdout exclusively for JSON-RPC frames; route logs/diagnostics to stderr.
- The Host tracks connection state and marks itself `DEGRADED`/`NOT_READY` if a required MCP Server drops.

An STDIO process with an active PID whose stdout is corrupted **is not healthy**. Conversely, do not bolt an extra HTTP server onto an STDIO process solely "to have health checks" if unneeded: it introduces extra ports, security configuration, and new failure modes.

### 3.4. Legacy MCP HTTP+SSE

Older deployments separate an **SSE endpoint** from an **HTTP POST message endpoint**, differing from modern Streamable HTTP.

If your system uses this transport:

1. Confirm URLs for both the SSE stream and POST endpoint.
2. Check reverse proxy buffering, idle timeouts, and long-lived connections.
3. Do not treat an open SSE stream as sufficient if the POST endpoint is broken.
4. Check request routing, auth, and session ownership.
5. Do not assume legacy SSE supports Streamable HTTP features like `Last-Event-ID` or resumption.

Avoid confusing the two transports simply because both mention "SSE". Exact features and headers depend on your project's MCP Java SDK/transport version.

### 3.5. One-Page Comparison

| Aspect | Streamable HTTP | STDIO | Legacy HTTP+SSE |
|---|---|---|---|
| Default health surface | Can expose web Actuator | **No HTTP by default** if non-web app | Can expose web Actuator |
| Startup check | JVM + HTTP listener | Process start + initialize | JVM + SSE/POST routes |
| Readiness check | Actuator + dependency snapshot | Host evaluates process + handshake | Actuator + both HTTP paths |
| Protocol probe | `initialize`, `tools/list`, ping if supported | JSON-RPC over pipes, initialize | Full SSE/POST flow |
| Disconnection | HTTP/SSE timeout, proxy close | EOF, broken pipe, process exit | SSE reconnect/POST errors |
| Liveness | Lightweight in-process probe | Process supervision | Lightweight in-process probe |
| Anti-pattern | Bare `GET /mcp` as full probe | Printing logs to stdout | Checking SSE GET while ignoring POST |

## 4. Defining Readiness Around Serving Purpose

### 4.1. Should Any Failed Dependency Cause Not Ready?

No. Ask: "If this dependency fails, **can this instance still serve core contract traffic?**"

Example of an MCP Host connected to three servers:

| MCP Server | Purpose | Criticality | When Server Fails |
|---|---|---|---|
| `orders-mcp` | Order status lookup, core business | **Required** | Host cannot fulfill primary promise → may turn Not Ready |
| `knowledge-mcp` | Support policy docs | Required if all answers need citations; optional otherwise | Depends on product contract |
| `weather-mcp` | Supplemental weather forecast | **Optional** | Record Degraded; can remain Ready |
| Model provider | AI answer generation | Required if no valid fallback exists | May turn Not Ready or switch to controlled fallback |
| Audit storage | Mandatory logging for write tools | Required for write operations | Reject write tools; read-only paths may still work |

No default Spring AI policy table knows these business rules automatically. **The engineering team must define minimum service levels** and map readiness conditions accordingly.

### 4.2. Tiered Serving States

An internal state model:

```text
SERVING
  - core capabilities usable
  - required dependencies healthy

DEGRADED
  - core remains usable
  - optional capabilities disabled or unavailable

NOT_READY
  - core cannot serve new requests safely

STARTING
  - still initializing / handshaking

DRAINING
  - refuse new work; finish or reconcile in-flight operations
```

Both `SERVING` and `DEGRADED` can map to HTTP readiness **UP**, provided the core service contract holds. `NOT_READY`/`DRAINING` map to readiness **OUT_OF_SERVICE**. Internal classification must carry timestamps/freshness and never rely on a single network check.

### 4.3. Avoiding Two Classic Probe Mistakes

**False positive:** readiness reports UP because the web server returns 200, yet the MCP route is wrong, a required database migration is missing, or the MCP client has not handshaken.

**False negative:** readiness turns DOWN because an optional server/LLM provider blips, even though the instance can still serve core functions. The orchestrator pulls every Pod out of rotation, turning a minor hiccup into a full outage.

Good design keeps probes **fast, evidence-based, and properly scoped**, while heavier functional health checks run periodically off the request hot path.

### 4.4. Fail Closed for Security; Never Fail Open for Probes

If the backend cannot verify authorization for a write tool, **never permit the operation** just because health says UP. Conversely, never hand out broad bearer tokens or admin credentials to health checks just to "make probes green".

Readiness is a **routing** decision, not authentication or object authorization. Requests routed to a Ready instance must still pass independent authorization checks.

## 5. Spring Boot Actuator: HTTP Liveness and Readiness

### 5.1. Required Dependency

For an HTTP Spring Boot MCP application, add Actuator aligned with your dependency/BOM versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Spring Boot Actuator provides health endpoints and application availability tracking. In Boot versions supporting probes, liveness and readiness groups can also be enabled outside Kubernetes.

**Do not assume** adding Actuator automatically turns every MCP tool into a health indicator. Spring AI/MCP Java SDK may offer observations/metrics depending on version, but health status must reflect explicitly designed and tested dependencies.

### 5.2. Configuring HTTP Probes on the Same Application Port

Example for an HTTP MCP Server on port 8080:

```yaml
server:
  address: 0.0.0.0
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Inside a container, `0.0.0.0` may be needed so the Service/ingress can reach the Pod. That does not mean exposing the port directly to the Internet: apply internal Services, NetworkPolicies, firewalls, ingress/auth, and TLS per architecture.

With appropriate configuration, typical paths are:

- `GET /actuator/health/liveness`
- `GET /actuator/health/readiness`

Depending on Spring Boot version and environment, the aggregate health endpoint may include different indicators. **Never rely on `GET /actuator/health` as a single signal for both liveness and readiness.** Check the specific groups configured for your application.

### 5.3. Why Probe on the Same Port Serving Traffic?

If Actuator listens on a **separate management port from the application port**, management health may report UP while the main application port is deadlocked or failing connections. That produces false-green readiness.

Supported Spring Boot versions offer an option to expose secondary probe paths on the main application port:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

When supported, `/livez` and `/readyz` become available on the **main server port**, reducing the chance that only the management port stays alive. Verify the exact mappings on your Spring Boot version. When main and management share the same port, `/actuator/health/liveness` and `/actuator/health/readiness` already target that port directly.

**Warning:** health paths do not authenticate business operations; they exist for infrastructure probes. Never expose all actuator endpoints, `env`, `heapdump`, or sensitive metrics to the Internet just so Kubernetes can check readiness.

### 5.4. Statuses and HTTP Codes

Under common defaults:

| Health Status | Meaning | Typical HTTP Status |
|---|---|---|
| `UP` | Satisfies health group criteria | 200 |
| `DOWN` | Fails health criteria | 503 |
| `OUT_OF_SERVICE` | Not ready to receive traffic | 503 |
| `UNKNOWN` | Insufficient indicator information | Depends on mapping; do not assume 200/503 if customized |

Spring Boot allows customizing `StatusAggregator` and `HttpCodeStatusMapper`. Therefore, **test both HTTP status codes and status payloads**; do not assume a fixed HTTP code from the name `UNKNOWN` if custom mappings exist. With liveness/readiness groups, component and group statuses may also differ from aggregate health.

### 5.5. What Must Stay Out of Liveness

Never configure `management.endpoint.health.group.liveness.include: db,redis,mcpClient,modelProvider` if those dependencies can experience transient outages while the JVM remains healthy. Slow connections or temporary upstream outages should affect **readiness, degraded state, or alerts**, never trigger a restart storm.

For readiness, include only dependencies **strictly required to serve the core workload**, backed by background-updated snapshots rather than synchronous network calls on every kubelet probe.

## 6. Custom Readiness When a Spring AI MCP Host Requires a Mandatory Server

### 6.1. Why Not Call Remote MCP Directly Inside `HealthIndicator`?

Suppose a Host can only answer order inquiries when `orders-mcp` is available. A naive implementation:

```java
// ANTI-EXAMPLE — never call remote MCP on every health request.
@Override
public Health health() {
    var response = mcpClient.listTools(); // May block or timeout.
    return response != null
            ? Health.up().build()
            : Health.down().build();
}
```

If each Pod receives a readiness probe every 5 seconds, multiple replicas constantly trigger `initialize`/`tools/list` or contend over a shared connection. Those calls can require auth, time out, create sessions, exhaust threads, or flip readiness on a momentary network blip.

A better pattern is **polling from a bounded background worker**, storing **the latest timestamped snapshot**, and having `HealthIndicator` read that snapshot **with zero network I/O**. Also never assume every client/server SDK version supports MCP `ping`; select probes matching real capabilities and versions.

### 6.2. Storing an Independent Request-Free Snapshot

The Java 17 / Spring Boot snippet below creates a small state holder inside the Host process:

```java
package dev.example.mcphost;

import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

@Component
public class McpProbeState {

    public record Snapshot(
            boolean usable,
            Instant checkedAt,
            String failureCategory
    ) {}

    private final AtomicReference<Snapshot> current =
            new AtomicReference<>(
                    new Snapshot(false, Instant.EPOCH, "not_checked"));

    public Snapshot read() {
        return current.get();
    }

    public void success(Instant at) {
        current.set(new Snapshot(true, at, "none"));
    }

    public void failure(Instant at, String category) {
        current.set(new Snapshot(false, at, category));
    }
}
```

`AtomicReference` prevents concurrent readers from seeing torn fields. At startup, the default state is **not ready** because no evidence yet proves the required MCP Server is reachable.

`failureCategory` is a normalized classification code such as `timeout`, `auth`, `transport`, or `protocol`—**never** a raw exception containing bearer tokens, sensitive internal URLs, or stack traces.

### 6.3. Periodic Probing Through a Timeout-Bounded Adapter

Avoid coupling the example directly to unverified `McpSyncClient.ping()` or `listTools()` signatures across SDK versions. Instead, define a clean application boundary:

```java
package dev.example.mcphost;

public interface McpConnectivityProbe {

    // Implementation must enforce timeouts and minimal credentials.
    // Pick initialize/ping/listTools matching actual transport + SDK.
    // Throw if required connection or capabilities are unavailable.
    void verifyConnectionAndCapabilities();
}
```

A scheduler updates the state:

```java
package dev.example.mcphost;

import java.time.Clock;
import java.time.Instant;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class McpProbeScheduler {

    private final McpConnectivityProbe probe;
    private final McpProbeState state;
    private final Clock clock;

    public McpProbeScheduler(
            McpConnectivityProbe probe,
            McpProbeState state,
            Clock clock) {
        this.probe = probe;
        this.state = state;
        this.clock = clock;
    }

    @Scheduled(
        fixedDelayString = "${app.mcp.probe.interval-ms:15000}",
        initialDelayString = "${app.mcp.probe.initial-delay-ms:1000}")
    public void verify() {
        Instant checkedAt = clock.instant();

        try {
            // Must finish within its configured deadline inside the
            // implementation; @Scheduled does not enforce a timeout itself.
            probe.verifyConnectionAndCapabilities();
            state.success(clock.instant());
        } catch (Exception ex) {
            // Record full exception safely in permitted observability sinks.
            state.failure(checkedAt, "connection_or_protocol");
        }
    }
}
```

Supporting configuration:

```java
package dev.example.mcphost;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class McpProbeConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

**Production completion requirements:**

1. `McpConnectivityProbe` must be implemented for the **actual running transport and MCP SDK**, with authentication and bounded connect/read timeouts. This is an **application-defined interface**, not a built-in MCP SDK API.
2. If the probe **blocks indefinitely**, `@Scheduled(fixedDelay)` will not cancel it. Enforce deadlines in the HTTP client/transport, timeouts, concurrency budgets, and cancellation.
3. This sample flips state down on a single failure. Production systems may use **consecutive failure thresholds**, hysteresis, and recovery thresholds to prevent readiness flapping; policies must be tested and never hide prolonged outages.
4. If `verifyConnectionAndCapabilities()` re-runs `initialize` on an active client, it can cause session side effects or races. Prefer an SDK-supported health/check method or a dedicated quota-bounded probe connection when architecture permits.
5. Never use admin accounts or write tools to test health; if a client identity is needed, issue a minimal-privilege probe credential.
6. Across many Pods, the scheduler runs on every instance unless centralized probing is chosen. Account for MCP Server load, jitter, and rate limits.

### 6.4. `HealthIndicator` Reads Only Bounded-Age Snapshots

```java
package dev.example.mcphost;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("ordersMcpHealthIndicator")
public class OrdersMcpHealthIndicator
        implements HealthIndicator {

    private static final Duration MAX_AGE =
            Duration.ofSeconds(45);

    private final McpProbeState state;
    private final Clock clock;

    public OrdersMcpHealthIndicator(
            McpProbeState state,
            Clock clock) {
        this.state = state;
        this.clock = clock;
    }

    @Override
    public Health health() {
        McpProbeState.Snapshot snapshot = state.read();
        Instant now = clock.instant();

        if (snapshot.checkedAt().equals(Instant.EPOCH)) {
            return Health.down()
                    .withDetail("reason", "not_checked")
                    .build();
        }

        Duration age = Duration.between(
                snapshot.checkedAt(), now);

        if (!snapshot.usable()
                || age.isNegative()
                || age.compareTo(MAX_AGE) > 0) {
            return Health.down()
                    .withDetail("reason", "unavailable_or_stale")
                    .build();
        }

        return Health.up().build();
    }
}
```

This indicator receives ID `ordersMcp` under standard Spring Boot naming conventions because the `ordersMcpHealthIndicator` bean has the `HealthIndicator` suffix. When using a different bean name/ID or Boot version, verify the live endpoint before configuring health groups.

**Never keep snapshots valid indefinitely:** if the scheduler stalls while its last recorded state was `UP`, an unexpiring snapshot would falsely report readiness green forever. `MAX_AGE` should exceed normal check intervals plus timeout/jitter margins, without masking real outages.

Because the indicator uses `Clock`, unit tests can inject a fixed clock to test stale snapshots without sleeping.

### 6.5. Include an Indicator in Readiness Only When Truly Required

Example application readiness group:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersMcp
```

`readinessState` reflects Spring Boot's application availability lifecycle; `ordersMcp` reflects the example dependency's readiness. **Do not** add `ordersMcp` to `liveness`.

If `weather-mcp` is optional, emit separate metrics/status observations for it, but **keep it out of the mandatory readiness group**. When overriding `readiness.include`, remember to retain `readinessState` and any genuinely core indicators.

When multiple servers are all required, a composite policy can replace listing individual indicators directly, enforcing clear semantics like `ALL_REQUIRED_UP` or a designed quorum. Never use an "at least one connection alive" rule when core operations require multiple servers simultaneously.

### 6.6. Never Equate Connection Status with Tool Permissions

An MCP Client might succeed at `initialize`, yet the user's token may lack permission to call `orders_get_status`, or the backend may deny object access. **Readiness UP does not replace authorization.** The Host must distinguish:

- MCP Server and catalog availability.
- Authenticated actor.
- Tool allowlisted for that actor.
- Tenant/object permissions at the backend.
- `CallToolResult` succeeding and matching its contract.

Readiness governs whether an instance **accepts new work at the defined service level**, not who gets access to data.

## 7. Probing HTTP MCP Functionality Without Side Effects

### 7.1. Three Tiers—Never Confuse Them

| Tier | Action | Catches | Limitations |
|---|---|---|---|
| **Port tier** | TCP/TLS/HTTP listener check | Closed port, bad TLS/hostname | Does not prove MCP works |
| **Protocol tier** | MCP initialize, ping, or discovery per SDK | JSON-RPC/transport mismatch, missing catalog | Does not prove business logic |
| **Capability tier** | Invoke a **read-only test tool** in a restricted sandbox/identity | Verifies tool callback and backend path | Can be slower, adds load, requires credentials |

Reserve higher tiers for **periodic synthetic checks**, not necessarily direct Kubernetes liveness/readiness requests. Liveness must always remain a **restart decision signal**, not an end-to-end test suite.

### 7.2. Why `curl /mcp` Is Insufficient

Example command:

```bash
curl -v http://127.0.0.1:8080/mcp
```

If the endpoint only handles POST or requires an MCP session/auth, HTTP `405`, `400`, or `401` may be completely normal. Conversely, an HTTP `200` from a reverse proxy default page **does not prove** the MCP Server is ready.

For MCP, use an **MCP Client matching the real transport and protocol version**, run `initialize`, and verify capabilities plus `tools/list` or `ping` when both sides support it. Never fire an unhandshaken JSON-RPC request and conclude the server is broken.

### 7.3. MCP Methods to Probe According to Capabilities

A synthetic test should verify:

1. **Connectivity and TLS:** trust chain, hostname, endpoint/routing.
2. **Authorization:** token matches resource server/audience; probe credential has minimal scope.
3. **Initialize:** protocol version and capabilities negotiated.
4. **List or ping:** catalog availability, latency, and expected tools.
5. **Read-only tool** if needed: `CallToolResult.isError` is false and output matches schema.
6. **Cleanup:** close sessions/transports properly without leaving dangling SSE/HTTP connections.

`ping` is a protocol request defined in MCP, though **actual availability and exact Java method signatures** depend on your SDK/client/server versions; never assume a fixed `ping()` method exists in every version.

### 7.4. Prevent Probes from Mutating Data

**Never invoke** `create_order`, `issue_refund`, `cancel_order`, or `orders_apply_change` just to "check if the server is alive". Even with dummy arguments, routing or config mistakes can produce real side effects.

A dedicated check tool should:

- Be strictly read-only with zero business writes.
- Use synthetic fixture data containing zero PII.
- Have narrow scope and low quotas.
- Return stable outputs matching an approved schema.
- Enforce short deadlines with no infinite retries.
- Never leak private tool catalogs or unauthorized data.

A separate synthetic tool may not even be necessary if `initialize`/`tools/list` already provides sufficient observability evidence. **Do not add product capabilities solely for probing if unneeded.**

### 7.5. Probe from the Right Vantage Point

- Probe **inside the Pod**: sees the app and container port.
- Probe **inside the namespace/cluster**: exercises Service, DNS, and NetworkPolicy.
- Probe **through the ingress**: verifies TLS termination, proxy routes, hostnames, and timeouts.
- Probe **from the MCP Host**: tests credentials, transport/session handling, and real server invocation.
- Probe **end-to-end with a real model**: evaluates tool selection and synthesis; run only on a separate schedule.

An in-Pod liveness check cannot detect a broken public load balancer path. An ingress check can pass through the proxy yet fail to verify per-actor tool authorization.

## 8. Kubernetes Startup, Liveness, and Readiness for HTTP MCP

### 8.1. Illustrative Deployment YAML

Example Spring Boot app serving Actuator health endpoints and the MCP route on port 8080:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-mcp
  template:
    metadata:
      labels:
        app: orders-mcp
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-mcp
          image: example.invalid/orders-mcp:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
            successThreshold: 1
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-mcp
spec:
  type: ClusterIP
  selector:
    app: orders-mcp
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The `example.invalid` image name is a **placeholder**, not a pullable image. This manifest illustrates probes only and **omits** resource requests/limits, service accounts, NetworkPolicies, PodSecurity, auth/TLS, secrets, config maps, rollout policies, and full observability.

The numbers `5`, `10`, `24`, and `3` are examples only. The `startupProbe` above allows roughly a 120-second failure window based on period × threshold; exact timing depends on kubelet execution. Tune values to real startup times, GC, load, and SLOs rather than copying blindly.

### 8.2. What Happens When Readiness Fails?

In a standard deployment:

```mermaid
sequenceDiagram
    autonumber
    participant K as Kubelet
    participant P as MCP Server Pod
    participant E as Service Endpoints
    participant C as MCP Client
    K->>P: GET /actuator/health/readiness
    P-->>K: 503 OUT_OF_SERVICE
    K->>E: Pod NotReady / stops receiving new traffic
    C->>E: New connection to Service
    E-->>C: Routes to another Ready Pod if available
    Note over P: Pod is NOT restarted merely for readiness failure
    P->>P: Self-recovers dependency
    K->>P: GET /actuator/health/readiness
    P-->>K: 200 UP
    K->>E: Pod becomes Ready again
```

**Existing** connections may still require a separate drain/close policy. Readiness failure does not automatically roll back in-flight tool calls or close every SSE stream immediately.

### 8.3. Preventing Restart Storms

Never put shared databases or remote MCP dependencies into `liveness` so Kubernetes restarts every replica when an upstream dependency blips. When the upstream recovers, simultaneous cold starts create a thundering herd.

Use readiness, timeouts, circuit breakers, connection backoff, and alerts. Restart only when the process is wedged or stuck in an **internal** failure state that restarting can genuinely fix.

### 8.4. Checking the Main Endpoint vs. Management Port

If Actuator is configured on a separate management port:

```yaml
management:
  server:
    port: 9090
```

Kubelet probing port `9090` may see green health even when main port `8080` can no longer serve requests. Consider Spring Boot's additional health paths on the main port or a separate TCP/HTTP route check depending on risk. **Never** treat HTTP management `UP` as proof that every MCP route works.

When sharing port 8080, configure security on health endpoints so **kubelet can reach them** while restricting access to the operations network. Never expose all Actuator endpoints to external clients.

### 8.5. Readiness Across Multiple Replicas and MCP Sessions

An MCP Server may store **session state, SSE event history, or connection affinity** in RAM. With multiple replicas, subsequent requests can land on another Pod, causing clients to lose sessions or fail resumption.

Verify:

- Whether the transport maintains stateful sessions.
- Where session IDs and resumption data are stored.
- Whether the load balancer enforces sticky routing when required.
- If not sticky, whether an SDK-supported shared/distributed session/event store exists.
- During rolling updates, whether reconnecting clients must re-initialize a new session and recover operation status.
- Whether write tools enforce idempotency/operation ledgers to avoid duplicates on lost responses.

**Do not assume Spring AI MCP Server starters automatically replicate sessions across replicas.** Readiness UP on two Pods does not prove clients can jump between them seamlessly.

## 9. STDIO MCP Server: Host-Side Supervision Instead of HTTP Health

### 9.1. Host-Managed Process Lifecycle

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> STARTING: Host launches process
    STARTING --> INITIALIZING: stdin/stdout connected
    INITIALIZING --> READY: MCP initialize succeeds
    INITIALIZING --> FAILED: timeout / protocol error
    READY --> DEGRADED: ping/list fails per policy
    READY --> FAILED: EOF / process exit / broken pipe
    DEGRADED --> READY: re-check succeeds
    DEGRADED --> FAILED: connection lost
    FAILED --> BACKOFF: bounded restart decision
    BACKOFF --> STARTING: retry permitted
    READY --> STOPPED: normal shutdown
```

In STDIO, a `broken pipe` after dispatching a **write tool** must be treated as an **UNKNOWN outcome**; restarting the process does not guarantee the command never executed. The Host must retain an operation ID/idempotency key and reconcile via a durable service/ledger whenever possible.

### 9.2. Non-Web Application Configuration

When deploying **STDIO-only**, Spring Boot can be configured as:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
```

This is a sample setting when the STDIO starter runs in non-web mode; check your actual Spring AI/MCP SDK version. Do not add a web server just to expose HTTP Actuator.

### 9.3. Never Contaminate JSON-RPC stdout

Spring Boot/JVM logging or `System.out.println` will break framing if written to stdout alongside STDIO MCP messages. An **illustrative** Logback configuration writing logs to stderr:

```xml
<configuration>
    <appender name="STDERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level %logger - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
```

This example assumes Logback. It does not stop third-party libraries or code from calling `System.out.print`; test that stdout emits strictly valid JSON-RPC frames. **Never** return sensitive logs or stack traces directly inside MCP responses.

### 9.4. What Is Health for STDIO?

From the Host's perspective:

| Signal | Means | Does NOT Prove |
|---|---|---|
| PID alive | Process has not exited | Valid JSON-RPC or working tools |
| stdin/stdout pipes open | OS pipes exist | Parser is free of log contamination |
| `initialize` succeeds | Both sides negotiated MCP | Business tools/ACLs work |
| `tools/list` succeeds | Catalog is accessible | Every tool call will succeed |
| `ping` when supported | Channel responds at protocol level | Database or backend is healthy |
| Synthetic read tool succeeds | One tested capability works | All tools work or all users are authorized |

The Host can aggregate these signals into the **Host's own readiness**, if that server is a required dependency. Do not use a child PID as the Host's liveness signal unless the Host itself cannot function and a Host restart is designed to recover cleanly.

### 9.5. Restarting Child Processes with Backoff

When a child process dies:

1. Close pipes, mark the connection unavailable, and update the readiness snapshot.
2. Classify in-flight tool calls: read-only calls may retry within limits; write tools may be `UNKNOWN`.
3. Investigate the cause: wrong JAR path, missing Java runtime, permission denied, stdout contamination, crash, resource exhaustion.
4. Restart using bounded exponential backoff with jitter to avoid tight spawn loops.
5. After restart, re-initialize and re-discover capabilities.
6. Return the connection to usable status only after verification passes.
7. For write tools whose responses were lost, reconcile operation status instead of blindly retrying.

**Never** attach an HTTP probe to every STDIO process and try to use Kubernetes container restarts to manage hundreds of child processes: the Host/launcher is the proper lifecycle owner per connection.

## 10. Securing Health Endpoints and Synthetic Probes

### 10.1. Health Endpoints and MCP Endpoints Are Separate Surfaces

Never open `/mcp` to anonymous access just because Kubernetes needs `/health`. Health endpoints may permit restricted kubelet access, while `tools/list`, `tools/call`, and `resources/read` still enforce contract auth and authorization.

Conversely, you do not need end-user credentials to call `/actuator/health/readiness`. Use internal management paths, network policies, or infrastructure authentication. Limit response payloads so database topologies, private tool catalogs, or secrets never leak.

### 10.2. Avoid Exposing Health Details

Spring Boot example:

```yaml
management:
  endpoint:
    health:
      show-details: never
      show-components: never
```

Use `show-details: never` or an equivalent policy so public probes omit detailed `reason` strings, endpoint URLs, exception messages, or tenant identifiers. Diagnostic details belong in **access-controlled logs and metrics**, not in health responses visible to external clients.

Even a public `UP`/`DOWN` indicator can leak operational signals to attackers, so restrict network reachability. Health endpoints should never be exposed accidentally through a shared public ingress.

### 10.3. Synthetic MCP Clients Need Restricted Identities

If a synthetic probe calls an MCP Server over HTTP:

- Credentials must target the exact server **audience** with minimal scopes.
- Never use a system-wide admin token.
- Never probe against real tenant data.
- Never put bearer tokens in query strings, logs, metric labels, or responses.
- If TLS uses mTLS or an internal CA, verify certificates and hostnames; **never disable verification** just to turn probes green.
- Cap request rates, session counts, and durations.
- Isolate probe credentials/data from real users to keep audit logs clean.

### 10.4. Origin Checks and Probes Should Not Weaken Browser Policies

An HTTP MCP Server may check `Origin` headers to defend against unwanted browser requests or DNS rebinding. Machine-to-machine probes typically **omit Origin**, and handling missing Origin headers depends on policy. Never spoof an `Origin` header to bypass a filter or treat it as authentication. Probes must use authenticated channels and policies tailored for non-browser clients.

A malicious browser page could attempt requests against localhost in certain attack scenarios; health endpoints must never expose unauthenticated tool-invocation paths.

### 10.5. When a Probe Tool Result Is an Error

A synthetic MCP call may receive a JSON-RPC `result` with `CallToolResult.isError=true`, or a JSON-RPC `error`/transport exception. Distinguish:

- `isError=true`: tool execution error.
- `error` in the JSON-RPC envelope: protocol/request error.
- HTTP 401/403: auth/permission issue.
- Timeout/EOF: incomplete response.
- Business `NOT_AVAILABLE`: may be a valid response for an unauthorized object, not a liveness failure.

Never treat every `isError=true` as "JVM is dead" and trigger a liveness restart. Functional probe failures should drive capability readiness and business impact rules.

## 11. Readiness During Rolling Updates, Shutdown, and Upgrades

### 11.1. Startup Is More Than an Open Port

An MCP Server application can open its HTTP listener before:

- Database or schema migrations finish.
- MCP callbacks and transport initialization complete.
- Trust stores and authentication configs take effect.
- Core dependencies pass verification.
- Warm-up tasks are classified as **required** vs. **optional**.

In Spring Boot, application availability tracks the transition from **refusing traffic → accepting traffic**. Never flip readiness to UP on a fixed timer before prerequisites complete.

If a dependency is unavailable at startup, operational options include:

1. **Fail startup** if configuration is invalid and the app cannot serve.
2. **Start NotReady** if the app can reconnect without restarting.
3. **Ready but Degraded** if the dependency is optional and core workloads still function.

Policies must be tested under real failure conditions, not guessed from dependency names.

### 11.2. Graceful Shutdown in Spring Boot

For HTTP Spring Boot, reference configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s
```

During shutdown, the application stops accepting **new work** and gets a grace window to finish in-flight requests. However, graceful HTTP shutdown **does not guarantee** that every tool, SSE stream, background task, or external API call finishes and delivers its response to the client.

```mermaid
sequenceDiagram
    autonumber
    participant K as Kubernetes
    participant S as MCP Server
    participant C as MCP Client
    participant B as Backend
    K->>S: SIGTERM
    S->>S: Mark DRAINING and NotReady
    S->>C: Close/transition connections per transport policy
    C->>C: Record response status and operation key
    S->>B: Complete or safely abort work
    B-->>S: Result/commit if any
    S->>S: Close listener and resources
```

An in-flight request can still be severed when a Pod terminates. For **write tools**, never assume "lost response equals rollback". Persist operation IDs and idempotency keys, and reconcile after reconnecting.

### 11.3. When to Mark `DRAINING`

An application can lower readiness when:

- Receiving a shutdown/maintenance signal from a trusted control plane.
- Preparing for an incompatible transport/protocol upgrade.
- Performing intentional load shedding so the instance stops accepting new work.
- Shifting traffic to another version during infrastructure or release changes.

Removing a Pod from Service endpoints is not instantaneous. During that propagation delay, new requests can still arrive: the server must reject safely or fulfill per contract, never silently starting side effects it cannot finish or reconcile.

### 11.4. SSE Streams and MCP Sessions Across Replicas

With Streamable HTTP using SSE, rolling updates can break long-lived connections. Verify:

- Whether the transport maintains stateful MCP sessions.
- Where session IDs, event IDs, and replay state live.
- Whether the load balancer requires sticky routing.
- If traffic shifts to another Pod, whether an SDK-compatible shared session/event store exists.
- Whether the client supports resumption under the negotiated protocol/version.
- If resumption is unsupported, ensure clients re-initialize, query `operation status`, and avoid duplicating write tools.

**Do not assume** Spring AI MCP Server starters automatically store distributed sessions or support `Last-Event-ID` in every release. A Ready Pod does not prove cross-Pod session handoff is safe.

### 11.5. Upgrading Catalogs, SDKs, and Transports

A new release can change `tools/list` names/schemas, MCP paths, `CallToolResult` serialization, `structuredContent`, authentication flows, or session lifecycles. Green readiness **does not prove** older MCP Clients remain compatible.

Before rolling out:

1. Run MCP contract tests across supported client/server versions.
2. Verify `initialize` and capability negotiation.
3. Verify `tools/list`, `tools/call`, `isError`, schemas, and tool permissions.
4. Run synthetic probes through the ingress, not only inside the Pod.
5. Canary the release and watch errors, latency, and session disconnects.
6. Confirm rollback paths and in-flight write reconciliation.

A canary reporting readiness UP while `tools/call` error rates climb may still require rollback. **Health is one signal among several**, never the sole release gate.

## 12. Health and Readiness Incident Runbook by Transport

### 12.1. Troubleshooting Matrix

| Symptom | Possible Cause | Check | Action |
|---|---|---|---|
| Liveness 503 | JVM/app wedged, wrong status mapper | Logs, CPU/GC, endpoint | Restart only per policy |
| Liveness UP, readiness DOWN | Required dependency down, startup/drain | Readiness indicators/snapshot | Restore dependency |
| Health UP, `/mcp` 404 | Wrong endpoint/ingress route | Path/proxy/MCP Client | Fix route; run contract test |
| Health UP, MCP 401/403 | Wrong token/audience/scope | Auth and identity provider | Fix credential; never `permitAll` |
| External TLS fails | Cert, hostname, CA at ingress | External synthetic check | Fix TLS chain |
| MCP initialize fails | SDK/protocol/transport mismatch | Versions, handshake | Verify compatibility |
| `tools/list` fails | Discovery/callback/auth | MCP logs, SDK contract | Fix catalog/permissions |
| `tools/call` returns `isError=true` | Business service or tool handler | Error taxonomy | Inspect business path |
| SSE drops frequently | Proxy buffering/timeout, overload | Ingress/session logs | Tune timeouts/streaming |
| STDIO PID alive but unresponsive | Deadlock/stdout contamination | Pipes, stderr, initialize | Fix process/protocol |
| STDIO crashes repeatedly | Command/JRE/permissions/OOM | Exit code, stderr | Bounded restart/backoff |
| Readiness flapping | Over-sensitive probe, transient blips | History, timeouts, freshness | Tune/add tested hysteresis |
| All Pods NotReady | Shared dependency outage | Cluster + backend | Avoid restart storm |
| Client cut off after write tool | Side effect may have committed | Ledger/provider status | Reconcile; no blind retries |
| Only management port healthy | Main port deadlocked | Main-port probe | Use main-port additional paths/routes |
| Sessions lost on rolling update | Local state, bad stickiness | Session affinity/SDK | Test resume/distributed state |

### 12.2. Do Not Fix at the Wrong Layer

A readiness HTTP `503` means the instance **should not receive new traffic** per policy. It does not prove a write tool failed. A JSON-RPC `error` differs from `CallToolResult.isError=true`; a timeout after sending may still be an **UNKNOWN outcome** with no definitive result.

Before deciding to restart, scale, or retry, determine:

1. Is the failure in the process, network, proxy, MCP transport, authorization, or backend?
2. Does it affect one instance, one named connection, one tool, or everything?
3. Is the failing dependency required or optional?
4. Are there in-flight unreconciled write tools?
5. Could any recovery action trigger duplicate side effects?

### 12.3. Minimum Observability Data

An **illustrative** log entry:

```text
event=mcp.health.probe
connection=orders-mcp
transport=streamable-http
status=down
reason=handshake_timeout
duration_ms=1900
instance=host-pod-2
trace_id=health-82f
```

Never log bearer tokens, secrets, raw tool arguments containing PII, or sensitive stack traces into public logs or Actuator responses. Avoid tenant/user/order IDs as high-cardinality metric labels. Diagnostics require access controls and retention limits.

### 12.4. When Only the Model Provider Fails

An MCP Server can be completely healthy while `ChatClient` cannot reach the model provider. MCP Server liveness **must not turn DOWN**. Host readiness depends on product requirements: if AI answers are mandatory with no fallback, it may turn NotReady; if direct lookup channels remain usable, it can stay Degraded.

Never use provider 429/rate-limit errors to restart healthy MCP Servers. Handle quotas, backoff, and alerts at the proper layer.

## 13. Java Testing: Readiness Indicators, Snapshots, and Transports

### 13.1. Unit Tests with a Fixed `Clock`

JUnit 5 example for `OrdersMcpHealthIndicator` and `McpProbeState` from Section 6:

```java
package dev.example.mcphost;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Status;

class OrdersMcpHealthIndicatorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-28T10:00:00Z");

    private static Clock at(Instant instant) {
        return Clock.fixed(instant, ZoneOffset.UTC);
    }

    @Test
    void noCheckIsDown() {
        McpProbeState state = new McpProbeState();
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }

    @Test
    void freshSuccessIsUp() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(5));
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.UP, indicator.health().getStatus());
    }

    @Test
    void staleSuccessIsDown() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(60));
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }

    @Test
    void latestFailureOverridesSuccess() {
        McpProbeState state = new McpProbeState();
        state.success(NOW.minusSeconds(10));
        state.failure(NOW, "timeout");
        var indicator =
                new OrdersMcpHealthIndicator(state, at(NOW));

        assertEquals(
                Status.DOWN, indicator.health().getStatus());
    }
}
```

These are **unit tests of the health rule**, not proof that an MCP Client initialized or called `tools/list`. When testing `McpConnectivityProbe`, use a real test MCP Server/SDK to catch transport differences.

### 13.2. HTTP Actuator Integration Test

With Spring Boot Web/Actuator/Spring Test and proper security setup, you can test:

```java
package dev.example.mcphost;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoint.health.probes.enabled=true",
    "management.endpoint.health.group.readiness.include="
        + "readinessState,ordersMcp"
})
@AutoConfigureMockMvc
class ActuatorReadinessIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    McpProbeState state;

    @Test
    void requiredMcpFailureMakesReadinessDown()
            throws Exception {
        state.failure(
                Instant.now(), "simulated_timeout");

        mvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isServiceUnavailable());
    }
}
```

**Requirements to run:** the project needs a Spring Boot web test context, Actuator, the readiness indicator bean, security rules allowing the health path, and appropriate `readinessState` status. `MockMvc` does not prove the network listener, TLS, or ingress work; supplement with `RANDOM_PORT`/in-container HTTP tests. If tests share an application context, reset snapshots between tests so execution order cannot affect outcomes.

### 13.3. Streamable HTTP Test Scenarios

1. Start the Spring Boot MCP Server with its real transport and verify Actuator liveness/readiness.
2. Have the MCP Client call `initialize` and `tools/list` using the real URL/auth.
3. Disconnect the required backend: readiness drops per policy while liveness stays UP.
4. Restore the backend: fresh snapshot restores readiness.
5. Misconfigure the `/mcp` path at the proxy: Pod health may stay UP, but the external synthetic check must fail.
6. Break the CA/hostname: synthetic TLS fails without disabling certificate verification.
7. Invoke the read-only test tool and validate `CallToolResult` and schema.
8. Trigger graceful shutdown and inspect active SSE connections and in-flight results.
9. With multiple replicas, test session/reconnect behavior during rolling updates.

### 13.4. STDIO Test Scenarios

1. Host launches the Java process over STDIO and completes `initialize`.
2. Before `initialize`, connection is not Ready.
3. Inject a log line onto stdout **only inside a test fixture**; verify the parser/Host detects the error.
4. Route logs to stderr; verify stdout carries strictly JSON-RPC.
5. Kill the child process in the lab; observe EOF and unavailable status.
6. Host restarts with bounded backoff without an infinite spawn loop.
7. After restart, re-initialize and update connection readiness.
8. If a write tool request was sent before the crash, Host marks UNKNOWN, queries status, and avoids blind retries.

### 13.5. Fault-Injection Matrix

| ID | Scenario | Liveness | Readiness or Response |
|---|---|---|---|
| H01 | JVM alive, HTTP MCP route wrong | UP | Caught by external synthetic check |
| H02 | Required DB transiently down | UP | DOWN if core cannot serve |
| H03 | Optional MCP Server down | UP | UP/DEGRADED per policy |
| H04 | Required MCP not yet initialized | UP | DOWN |
| H05 | Only management port healthy | Potential false UP | Check main port |
| H06 | STDIO child dies | Host may stay UP | DOWN if child is required |
| H07 | STDIO stdout polluted by logs | Host UP | DOWN if protocol broken |
| H08 | SSE drops during rolling update | Depends on shutdown | Drain/reconnect/reconcile |
| H09 | Ingress TLS expired | Pod UP | External synthetic reports error |
| H10 | Probe token expired | App UP | Fix auth; never relax permissions |
| H11 | Model provider rate-limited | Host UP | Depends on core SLA/fallback |
| H12 | Write tool commits then times out | Server may be UP | UNKNOWN/operation status |
| H13 | Health scheduler hangs | UP | DOWN once snapshot goes stale |
| H14 | Single transient network blip | UP | Hysteresis per policy |
| H15 | Local sessions across two replicas | UP | Test sticky/shared state |

Outcomes above are **design expectations**, not measured telemetry. For each case, record Pod status, transport logs, recovery time, and impact on in-flight work.

## 14. Metrics, SLIs/SLOs, and Load Generated by Health Probes

### 14.1. Useful Operational Metrics

| Suggested Metric | Purpose |
|---|---|
| `mcp_connection_usable` | Count of required named connections currently usable |
| `mcp_probe_success_total` / `mcp_probe_failure_total` | Synthetic check pass/fail rates |
| `mcp_probe_duration_seconds` | Latency of initialize/ping/discovery |
| `mcp_initialize_failures_total` | Handshake/capability failures |
| `mcp_tool_call_total` | Tool call volume |
| `mcp_tool_errors_total` | Tool execution errors |
| `mcp_transport_disconnect_total` | HTTP/SSE/STDIO disconnects |
| `mcp_tool_call_duration_seconds` | Latency by tool name/group |
| `mcp_inflight_operations` | Active in-flight operations |
| `mcp_unknown_outcome_total` | Unreconciled writes after dropped responses |
| `mcp_readiness_flaps_total` | Frequency of readiness flapping |
| `mcp_session_active` | Active sessions if server is stateful |

These names are **application-definable metrics**, not guaranteed built-in Spring AI/MCP SDK defaults. You can use Micrometer/Actuator/your observability stack, verifying the exact observation names and structures exposed by your version.

### 14.2. SLIs Are Not Readiness

**Readiness** is a point-in-time routing signal. An **SLI** measures user experience—for example, the percentage of `tools/call` operations completing on time with valid business outcomes. A Ready server can still suffer a high rate of `CallToolResult.isError=true`; conversely, a brief false-negative readiness dip does not show total system impact.

When designing SLIs, clarify:

- Is success measured at JSON-RPC, `CallToolResult`, or business outcome?
- Which errors stem from client input/auth vs. server/backend failures?
- Do read tools and write tools share the same SLA?
- Is sample volume high enough for meaningful P95/P99?
- Can metrics group by MCP connection/transport without leaking sensitive data?

### 14.3. Avoid High-Cardinality Metric Labels

Never place raw `userId`, `tenantId`, `orderId`, JSON-RPC request IDs, or raw tool arguments in metric labels. Use transport, bounded tool catalog names, error categories, and deployment versions instead.

Detailed audits belong in access-controlled stores with retention limits. Never dump tool results or user identities into health responses just for debugging convenience.

### 14.4. Probes Must Not Cause Overload

Health endpoints should read internal state and return rapidly. Synthetic network checks must enforce:

- Connect/read timeouts and an overall deadline.
- Reasonable intervals, jitter, and failure backoff.
- Bounded concurrent connections/sessions.
- No repeatedly calling `initialize` to spawn unclosed sessions.
- Minimal-privilege credentials and synthetic test data.
- Zero side-effecting tool calls.
- No unbounded retries when the service is already overloaded.

If a hundred Pods all call `tools/list` every second, probing itself can become **the cause of an outage**. Measure real load and choose per-instance snapshots or quota-bounded centralized monitoring.

## 15. Lab: Designing Readiness for HTTP and STDIO

### 15.1. Lab Environment

Set up a test environment:

- **Orders MCP Server:** Spring Boot + Streamable HTTP + Actuator, with read-only `get_order_status` backed by fixture data.
- **MCP Host:** Spring Boot + MCP Client + `ChatClient`, treating Orders MCP Server as a required dependency.
- **Optional MCP Server:** a read-only weather/knowledge server toggled on/off to test degraded states.
- **STDIO MCP Server:** a test process to verify initialize, stdout/stderr isolation, and process crashes.
- **Kubernetes test cluster** if available, or HTTP integration tests on live local ports.

Use compatible Java, Spring Boot, Spring AI, and MCP Java SDK versions. Never use production secrets, real customer records, or externally side-effecting write tools.

### 15.2. Execution Steps

1. Add `spring-boot-starter-actuator` and enable probes on the HTTP MCP Server.
2. Verify the actual liveness/readiness endpoints for your Spring Boot version.
3. Configure two named connections: one **required**, one **optional**.
4. Implement `McpProbeState`, `McpConnectivityProbe`, and `OrdersMcpHealthIndicator` following the pattern.
5. Schedule probes with strict deadlines; avoid direct network calls inside the health endpoint.
6. Add `ordersMcp` to the readiness group, **not** to liveness.
7. Run unit tests covering pre-first-check, fresh success, failure, and stale snapshots.
8. Run a real synthetic MCP Client calling `initialize`/`tools/list` and the read-only tool.
9. Stop Orders MCP Server: Host readiness drops while Host liveness remains UP if the process is healthy.
10. Restore Orders MCP Server: Host readiness recovers once a fresh snapshot succeeds.
11. Stop the optional server: Host stays Ready when core service policy holds.
12. Break the `/mcp` path on the proxy: external synthetic probe must fail even while Actuator reports UP.
13. Test a mismatched TLS hostname/CA: client rejects without disabling verification.
14. Configure startup/liveness/readiness probes in a test manifest and observe Pod endpoints and restarts.
15. Launch the STDIO process: verify Host stays unready until handshake completes.
16. Inject stdout log pollution in a test: protocol test fails, then move logging to stderr.
17. Kill the STDIO process in the sandbox: Host detects EOF, applies bounded restart, and re-initializes.
18. Test graceful shutdown/rolling updates disconnecting SSE; client reconciles write tools on lost responses.
19. Verify health endpoints leak zero secrets and the MCP endpoint rejects anonymous calls.
20. Record startup durations, probe states, restart counts, transport errors, and recovery times.

### 15.3. Completion Criteria

| Criterion | Evidence |
|---|---|
| Startup/liveness/readiness separated | Distinct policies and endpoints per purpose |
| Liveness independent of remote MCP | Dependency outages never trigger restart storms |
| Readiness reflects core service | Required MCP down → NotReady per policy |
| Optional outage does not sink core | Enters Degraded while remaining Ready when valid |
| Main port verified | Probes do not inspect only the management listener |
| Protocol verified independently | Real MCP Client runs initialize/discovery |
| STDIO health matches model | Process/pipes/handshake checked; no forced HTTP server |
| Clean stdout | Zero logs mixed into JSON-RPC frames |
| Bounded probes | Timeouts/cadence/backoff and minimal credentials enforced |
| TLS/auth never bypassed | Safe synthetic checks; MCP tools still enforce authorization |
| Graceful shutdown reconciled | In-flight operations never blindly assumed failed |
| Fault tests documented | Fault injection, metrics, and clear runbooks |
| Restricted health payloads | No internal endpoints, secrets, or PII leaked |

## 16. Common Misconceptions

- **"A live PID means the MCP Server is ready."** False: STDIO pipes or the protocol may be broken.
- **"`GET /mcp` not returning 200 means the process is dead."** False: it may require POST/session/auth or disallow bare GET.
- **"Actuator health UP proves all tools work."** False: MCP protocol and capabilities must be verified separately.
- **"Liveness and readiness are the same."** False: one drives restarts; the other drives routing.
- **"A temporary database outage should turn liveness DOWN."** Not by default; that causes restart storms.
- **"Readiness DOWN restarts the Pod."** Not the primary mechanism; it pulls the Pod from new traffic.
- **"Losing an optional server must make the Host NotReady."** Incorrect if core workloads still function.
- **"Readiness UP replaces user authentication."** False: tool/object permissions must still be checked independently.
- **"STDIO requires adding an HTTP health endpoint."** False: the Host manages process and protocol health.
- **"Logs on STDIO stdout don't matter."** False: they corrupt the JSON-RPC stream.
- **"Healthy management port proves the main port is healthy."** Not when they bind separate listeners.
- **"Kubernetes probes should call a real LLM every few seconds."** False: high cost, latency, and variance.
- **"Every readiness check should initialize a new MCP session."** Risks overload and session leaks.
- **"A successful ping proves the database is ready."** False: ping only tests one layer.
- **"All SSE-based transports support identical resumability."** False: depends on SDK/version.
- **"A lost response during a rolling update means the write never ran."** False: reconciliation is required.
- **"Two Ready replicas mean sessions migrate across Pods automatically."** Not guaranteed: requires affinity or shared state.
- **"Using an admin token makes probes more accurate."** False: widens blast radius and masks ACL bugs.
- **"Health endpoints should print stack traces to speed up debugging."** False: diagnostics must be access-controlled.
- **"Checking readiness once after deploy is enough."** False: failure and recovery must also be tested.

## 17. Summary

With **Spring AI MCP**, health and readiness design must align with **transport and actual responsibilities**:

1. **Streamable HTTP:** combine fast Actuator startup/liveness/readiness probes with bounded synthetic MCP Client checks for protocol, TLS, routes, and capabilities.
2. **STDIO:** the Host supervises processes, pipes, initialization, timeouts, and bounded restarts while keeping stdout strictly JSON-RPC.
3. **Legacy HTTP+SSE:** verify both SSE and POST paths without assuming Streamable HTTP capabilities.

Readiness should depend only on components **strictly required to serve the core workload**; liveness must stay independent of external services prone to transient blips. During rolling updates, validate sessions/reconnection, graceful shutdown, and reconciliation of in-flight write operations.

Above all, distinguish **process health**, **transport connectivity**, **MCP protocol readiness**, **tool execution**, **business outcomes**, and **`ChatClient`/model behavior**. When each layer is measured and tested properly, probes enable self-healing rather than causing outages.
