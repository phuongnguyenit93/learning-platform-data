# Testing Failover and Session Data

In a Java web system running on **Apache Tomcat**, placing two or more instances behind a load balancer does not automatically guarantee users keep their sessions when a node fails. A request may route successfully to a healthy node yet lose the shopping cart, log the user out, or execute a `POST` twice because the client did not know whether the prior request committed.

This lesson belongs to the **Testing** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. Within the scope of learning Apache Tomcat architecture and operations—from Connectors, Servlet lifecycles, classloaders, and WAR deployment to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting—its goal is to **design and run failover tests that verify `HttpSession` data correctness**, rather than merely checking whether a surviving backend still returns HTTP 200.

Exercises focus on scenarios safely testable in **isolated staging**: graceful failover, sudden crashes, backup loss, membership changes, network partitions, session expiration or invalidation, dual-version WAR deployments, concurrent requests, and failover under load. All process stops, network cuts, and load generation must target authorized infrastructure only; never test with real customer accounts or production data.

## 1. What Does Successful Failover Mean?

A typical event sequence:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    U->>LB: POST /orders/cart
    LB->>A: Request + JSESSIONID
    A->>A: Mutate session state
    A-->>B: Replicate state if configured
    A-->>U: HTTP response
    Note over A: A stops or fails
    U->>LB: GET /orders/cart
    LB->>B: Route to B
    B->>B: Read/restore session
    B-->>U: Status + cart data
~~~

Seeing B return HTTP 200 **does not prove** failover passed. B could have silently created a brand-new session, returned default empty data, or triggered a silent re-login unnoticed by a naive test.

Tests must verify simultaneously:

1. **Routing:** Requests genuinely leave node A and reach node B (or another healthy node).
2. **Session identity:** The same cookie jar is sent; no unexpected new session is silently created.
3. **State continuity:** Session attributes confirmed before the fault remain accurate after the fault.
4. **Correctness:** Durable business outcomes are neither lost nor duplicated.
5. **Availability:** HTTP error rates, tail latency, and recovery time stay within agreed thresholds.
6. **Recovery:** Cluster membership, session replicas, and resources stabilize after the failed node returns.

### 1.1. RTO and RPO for Sessions

- **RTO (Recovery Time Objective):** Maximum tolerable time for service/session recovery after a failure.
- **RPO (Recovery Point Objective):** Maximum acceptable loss of recent session or data updates on failover.

Deliberate test example:

~~~text
T0  POST on A updates probe version=7
T1  A fails
T2  GET on B returns probe version=6
T3  Subsequent GET still returns version=6
~~~

Here **routing failover succeeded**, yet **session state lost the latest confirmed update**. Tests must classify this explicitly rather than marking PASS just because the final GET returned 200.

Never assume RPO = 0 for Tomcat session replication across all send modes. The latest update may not yet have reached the backup or peers when A disappeared.

### 1.2. Distinguish Three Truths

| Target | Test Question |
|---|---|
| HTTP availability | Does a healthy backend answer requests? |
| `HttpSession` continuity | Are session attributes before/after failure still accurate? |
| Business data correctness | Are DB orders, payments, inventory, and transactions accurate without duplicates? |

A request can **commit to the database** and lose the HTTP response before reaching the client. Retrying then can create duplicates even with perfect `HttpSession` replication. Critical business data must be protected by database transactions and idempotency keys, never solely by sessions.

## 2. Understand the Exact Scope of `HttpSession`

`HttpSession` represents server-side HTTP session state, usually referenced by browsers via the **`JSESSIONID`** cookie or URL rewriting when configured.

It is **not**:

- A TCP connection.
- A WebSocket connection.
- A global user identity across the whole system.
- A JDBC transaction.
- A committed database record.
- JVM caches or static fields.

Example:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartKey", "cart-123");
~~~

Tomcat 10.1+ uses **`jakarta.servlet.http.HttpSession`**; Tomcat 9 uses **`javax.servlet.http.HttpSession`**. The namespace must match the running Tomcat/Servlet API version.

### 2.1. Session ID and Attributes Are Two Verification Layers

- The **`JSESSIONID`** cookie routes requests to the matching session per Session Manager rules.
- The **session attributes** hold the actual state tests must verify after failover.

A client may retain the same cookie yet get a fresh empty session if the target node cannot locate the record; conversely, the route suffix inside the cookie may legitimately change on failover. Therefore, verify **semantic state**, not solely rigid string equality on the cookie.

### 2.2. Session State Is Only One Slice of System State

| State Type | Automatically Carried by Tomcat Session Replication? |
|---|---|
| Replication-compatible `HttpSession` attributes | Possibly, when Manager, config, and serialization are valid |
| PostgreSQL / MySQL rows | No; requires DB HA and transactions |
| Uploaded files on local disk | No |
| Borrowed JDBC connections | No |
| WebSocket TCP connections | No |
| Application static `ConcurrentHashMap` | No |
| `ThreadLocal` or executor tasks | No |
| Unacknowledged queue messages | No |
| Out-of-session auth tokens/keys | Depends on external store |

When designing tests, separate **session data to preserve**, **durable business data**, and **connection state that must reconnect**.

## 3. Match the Test Topology to Production

Scenarios mean completely different things depending on session management architecture:

| Topology | Where Do Sessions Live? | Expectation When A Fails |
|---|---|---|
| Single Tomcat with local `StandardManager` | In JVM memory (or local persistence if configured) | No peer node for failover |
| Two Tomcats with sticky routing, local sessions | Only on the creating node | B usually lacks state; re-login required |
| `SimpleTcpCluster` + `DeltaManager` | Replicated across cluster peers | B can recover if replica is valid and updates arrived |
| `SimpleTcpCluster` + `BackupManager` | Primary + one backup per session | Depends on backup placement and recovery |
| Shared session store | External store shared by app nodes | Other nodes fetch state per store semantics |
| Stateless token-based API | No server-side `HttpSession` for those flows | No session replication needed; auth/retry correctness still needed |

**Sticky sessions are not session replication.** Affinity merely steers a client back to the same node while that node remains healthy.

### 3.1. `DeltaManager`

`DeltaManager` typically performs **all-to-all session replication** across cluster members. In small clusters, every peer can hold a replica of each session. However, network fan-out, serialization overhead, and memory footprint grow with cluster size.

Cases to test:

- Attribute mutations via `setAttribute`.
- New node join and initial state transfer.
- Node A crashing right before/after replication.
- Class definition mismatches across WAR versions.
- Concurrent mutations on the same session.

Never infer from healthy cluster membership alone that every replica is strictly synchronized.

### 3.2. `BackupManager`

`BackupManager` uses a **primary + one backup** model instead of replicating every session to all nodes. When A fails, test both failover to the backup-holding node and failover to a third node that does not hold a local replica.

Additional cases to test:

- Backup B dies before primary A.
- Member join/leave triggers backup reassignment.
- Primary and backup fail together.
- LB routes a request to C instead of B.
- Replication backlog during membership changes.

Never claim `BackupManager` is universally better than `DeltaManager`; trade-offs depend on topology, node count, session size, and continuity goals.

### 3.3. External Session Stores

When using an external shared store (such as a framework providing session persistence over Redis), tests must cover store availability, consistency, TTL, serialization, and network dependencies.

If the shared store goes down, all Tomcat nodes can lose session access simultaneously. The store therefore needs its own HA and monitoring; swapping Managers does not eliminate fault tolerance concerns.

### 3.4. Never Add Clustering Only in Test for a Local-Session App

If production uses local sessions and accepts re-login on node failure, tests must record that expectation honestly. Never enable `DeltaManager` solely in tests and report production as session-HA ready.

## 4. Recommended Staging Architecture

A three-node staging topology exercises richer routing paths than two nodes:

~~~mermaid
flowchart TD
    Client["Load generator + cookie jar"]
    LB["Reverse proxy / LB"]
    A["Tomcat A<br/>jvmRoute=node-a"]
    B["Tomcat B<br/>jvmRoute=node-b"]
    C["Tomcat C<br/>jvmRoute=node-c"]
    Channel["Tribes cluster or shared session store"]
    DB["Synthetic database"]
    Observe["Metrics / logs / traces"]

    Client --> LB
    LB --> A
    LB --> B
    LB --> C
    A <--> Channel
    B <--> Channel
    C <--> Channel
    A --> DB
    B --> DB
    C --> DB
    A --> Observe
    B --> Observe
    C --> Observe
    LB --> Observe
~~~

Key points:

- Each node has a unique **node label** so tests know which backend handled each request.
- All nodes share the exact Context path and compatible WAR artifacts.
- Use a real load balancer supporting health checks and failover routing.
- Read session state via an authenticated test-only endpoint, never public diagnostics.
- Have permission to stop/restart staging nodes and watch live traffic.
- Capture synchronized timelines for all membership and traffic events.

### 4.1. `jvmRoute` and Cookie Route Suffixes

Tomcat's Engine can configure `jvmRoute`:

~~~xml
<!-- Tomcat A: inside server.xml, illustrative snippet -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-a">
    <!-- Host / Context -->
</Engine>
~~~

Some load balancers use the route suffix in `JSESSIONID` for sticky routing; this affinity must also be configured in the LB. **Setting `jvmRoute` on Engine does not automatically enable session affinity in every load balancer.**

During failover, the session route may be rewritten by mechanisms such as `JvmRouteBinderValve`. Therefore, do not require the entire `JSESSIONID` string to stay immutable; assert **logical session continuity and cookie security contracts**.

### 4.2. WAR and Classpath Compatibility

- Matching Context path: e.g. `/orders`.
- Matching or compatible Java and Servlet API versions.
- Compatible serialization schemas for session DTOs.
- Compatible Manager and cluster configs across Tomcat nodes.
- Aligned credentials, keys, and auth policies.
- Consistent database schemas and downstream configs.
- Working network replication or shared-store connectivity between nodes.

Clustering does not distribute WARs, `web.xml`, JNDI resources, or database schemas across nodes.

## 5. Define PASS Criteria Before Injecting Faults

**Illustrative** quality gates (tune to real SLOs):

| Gate | Sample Target | How Measured |
|---|---|---|
| Reroute after losing A | Next request served by healthy node | Node label / trace |
| Session marker preserved | Post-fault probe matches RPO | Read-only GET |
| Update loss | At most 1 recent update if policy permits | Sequence number |
| RTO | Within 15 seconds | Timestamps to first valid compatible response |
| HTTP errors | Within test error budget | LB / client logs |
| Business correctness | Zero duplicate synthetic transactions | DB lookup by idempotency key |
| Recovery | Cluster members/backups restabilize | JMX / Tribes / store telemetry |

Figures like 1 update and 15 seconds **are not guarantees of Tomcat capabilities**. They illustrate how to formalize measurable gates rather than serving as universal benchmarks.

### 5.1. From Which Timestamp Is RTO Measured?

Agree on the root event, e.g.:

- Process A is force-stopped at `T0`.
- First healthy response returning contract-compliant session state arrives at `T1`.
- Measured `RTO = T1 - T0`.

Do not record the moment an operator typed a command as `T0` if execution lagged behind. When an LB retries, ensure timestamps are granular enough to separate failure detection, rerouting, and application recovery.

### 5.2. Measure RPO by Sequence Version Instead of Guessing

Increment a sequence number in the session on every successful test `POST`. Before failure you know which version was confirmed; after failover `GET` reports the surviving version.

Example:

~~~text
before failure: version=42
after failover: version=41
lost confirmed updates: 1
~~~

**Caution:** If `POST` returned 200 before asynchronous replication finished, version 42 was confirmed on A yet absent on B. That race is precisely what to measure; do not mislabel it DB data loss if only the in-memory session marker lagged.

### 5.3. PASS, FAIL, and INCONCLUSIVE

- **PASS:** Full evidence collected and every defined gate passes.
- **FAIL:** Evidence shows at least one gate violated.
- **INCONCLUSIVE:** The test failed to trigger the intended fault, lost logs, used the wrong cookie jar, failed to generate target traffic, or failed to confirm target nodes.

Never convert missing evidence into PASS.

## 6. Preflight Before Failover Testing

### 6.1. Verify Ownership and Scope

- Approved test plan and isolated staging environment.
- Zero impact on production tenants, accounts, or data.
- Named owner, re-enable/rollback commands, and kill switch.
- Read access to logs/metrics and permission to restart instances.
- Test window avoids real migrations or scheduled background jobs.
- Rate caps sized to environment capacity.

### 6.2. Verify Versions and Configuration

Record an inventory:

~~~text
Java/JDK version:
Tomcat version and module patch:
Application WAR checksum/version:
Context path:
Servlet API javax/jakarta:
Session Manager type/config:
Cluster membership / channel mode:
jvmRoute of each node:
Load balancer sticky/health policy:
Proxy idle/request timeouts:
Session timeout/TTL:
JDBC/JNDI resources:
External session store version if any:
~~~

### 6.3. Verify `<distributable/>` and Serialization

For webapps using Tomcat cluster replication, mark **`<distributable/>`** when the app fits the contract:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <distributable/>
</web-app>
~~~

This targets Tomcat 10.1 / Servlet 6.0. Tomcat 9 uses a different `web.xml` namespace/version. Adding `<distributable/>` alone **does not enable** network replication or make arbitrary objects `Serializable`.

Session attributes must support serialization where required by the Manager/store; avoid storing JDBC `Connection`s, `Socket`s, `Thread`s, `ServletRequest`s, live ORM sessions, or huge object graphs inside `HttpSession`.

### 6.4. Confirm All Nodes Actually Serve the Context

On every node:

1. Context **`/orders`** is started.
2. Readiness endpoint reflects real app health.
3. Same WAR/classes (or intentionally tested mixed versions).
4. Compatible Session Manager, classloaders, and authentication config.
5. Database and required dependencies reachable.
6. Cluster membership or shared store healthy.
7. Never use Tomcat's ROOT splash page as `/orders`'s health check.

## 7. Defining Observable Test Data

Never rely on username or session ID alone as proof. Use a **session probe marker** with explicit fields:

| Field | Purpose |
|---|---|
| `marker` | Random ID identifying one synthetic session |
| `sequence` | Monotonically incremented on each deliberate mutation |
| `payload` | Small, non-sensitive test value |
| `lastOperation` | Label identifying the test mutation |
| `node` label in response/log | Verifies which node handled the request |
| `request ID` | Links logs/traces across steps |

State should be a **small `Serializable` DTO**, holding no live resources and independent of JVM object identity.

### 7.1. Why Must `GET` Be Read-Only?

If `GET` calls `request.getSession()` and creates a brand-new probe when none exists, a lost session after failover looks falsely recovered.

Design the probe as:

- **`POST /internal/session-probe`:** Explicitly creates or updates test state.
- **`GET /internal/session-probe`:** Reads existing state; if missing, returns **`SESSION_MISSING`**.
- Never auto-repair state on `GET`.
- Never echo `JSESSIONID`, credentials, or full object graphs.

### 7.2. Each Client Must Have Its Own Cookie Jar

Use a dedicated cookie jar and identity per logical session. Sharing one cookie jar across virtual users mixes state and invalidates session-replication results.

### 7.3. Test Multiple Session Sizes

Alongside tiny markers, test realistic medium-sized DTOs in bounded quantities to measure serialization throughput. Avoid stuffing several megabytes into every session unless production actually does so, as that distorts results.

## 8. Code Sample: `Serializable` Session DTO

Example for Tomcat 10.1+ with Jakarta Servlet. Uses an immutable DTO with a sequence number and marker:

~~~java
package com.example.testing;

import java.io.Serializable;

public final class ProbeState implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String marker;
    private final long sequence;
    private final String lastOperation;

    public ProbeState(
            String marker,
            long sequence,
            String lastOperation) {
        this.marker = marker;
        this.sequence = sequence;
        this.lastOperation = lastOperation;
    }

    public String getMarker() {
        return marker;
    }

    public long getSequence() {
        return sequence;
    }

    public String getLastOperation() {
        return lastOperation;
    }
}
~~~

### 8.1. Immutable State Helps Dirty Tracking

Mutating an object retrieved from the session in place may not notify Tomcat's Manager to trigger delta replication. Replacing it with a new object via **`setAttribute`** on every mutation avoids missed dirty tracking.

This design simplifies testing, though it does not by itself guard against **two concurrent requests** reading the same sequence and overwriting each other; concurrency is tested separately.

### 8.2. `serialVersionUID` Is No Migration Panacea

Matching `serialVersionUID` does not guarantee compatibility across field changes, nested object graphs, or library upgrades. Rolling deployments require cross-version deserialization tests between WAR versions.

## 9. Code Sample: Servlet Creating, Updating, and Reading the Session

For **internal staging** on Tomcat 10.1+ using `jakarta.servlet`. Protect the endpoint with authentication and network restrictions; never expose a test session-creation endpoint publicly in production.

~~~java
package com.example.testing;

import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

@WebServlet("/internal/session-probe")
public final class SessionProbeServlet extends HttpServlet {
    private static final String KEY = "test.session.probe";

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String operation = request.getParameter("operation");
        if (operation == null || !operation.matches("[a-zA-Z0-9_-]{1,32}")) {
            response.sendError(400, "Invalid operation");
            return;
        }

        HttpSession session = request.getSession(true);
        ProbeState current = (ProbeState) session.getAttribute(KEY);

        ProbeState next = new ProbeState(
                current == null ? UUID.randomUUID().toString()
                                : current.getMarker(),
                current == null ? 1 : current.getSequence() + 1,
                operation
        );

        // Set attribute explicitly so the Manager tracks the change.
        session.setAttribute(KEY, next);
        write(response, next);
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // Emit node label even on missing session to diagnose failover routing.
        response.setHeader("Cache-Control", "no-store");
        response.setHeader(
                "X-Test-Node",
                System.getProperty("test.node.label", "unknown")
        );

        // Do not create a new session when reading after failover.
        HttpSession session = request.getSession(false);
        ProbeState state = session == null
                ? null
                : (ProbeState) session.getAttribute(KEY);

        if (state == null) {
            response.setStatus(409);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("SESSION_MISSING");
            return;
        }

        write(response, state);
    }

    private static void write(
            HttpServletResponse response,
            ProbeState state) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setHeader(
                "X-Test-Node",
                System.getProperty("test.node.label", "unknown")
        );
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "marker=%s;sequence=%d;operation=%s",
                state.getMarker(),
                state.getSequence(),
                state.getLastOperation()
        );
    }
}
~~~

### 9.1. Intentional Probe Boundaries

- Use **one sequential client** for updates; do not use this Servlet to prove atomic increments under concurrency.
- Return **non-sensitive markers**, never session IDs or auth tokens.
- `409` is a test convention signaling missing probe state, not a built-in Tomcat HTTP code for session loss.
- Set the node label per JVM; never infer it from remote IP behind a proxy.
- Never expose this test endpoint to real users.
- Real test harnesses may add auditing, correlation IDs, and authorization checks without altering the core pattern.

### 9.2. Why `no-store`?

The GET probe reflects instantaneous session state, never cacheable content. `no-store` prevents proxies, CDNs, or browsers from returning stale pre-failover responses.

### 9.3. Why Must `GET` Never Auto-Create State?

If `GET` called `getSession(true)` when missing, the failover node would create a fresh session and falsely pass. Read-only reads make recovery failures unmistakable.

## 10. Preparing a Test Client with a Cookie Jar

Example targeting an **authorized staging** environment:

~~~bash
BASE="https://staging.example.com/orders"

curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  --data-urlencode "operation=init" \
  "$BASE/internal/session-probe"

curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  "$BASE/internal/session-probe"
~~~

The first call is a POST (due to `--data-urlencode`); the second is a GET. Output should show the same **`marker`** and **`sequence=1`**, plus the expected node header matching LB policy.

### 10.1. Cookie Jars Hold Credentials

In many apps, `JSESSIONID` grants access to an authenticated session. Treat cookie jar files like credentials: never commit them to Git, never dump them to shared logs, and delete them securely after tests.

Never use real user session cookies.

### 10.2. Verifying Routing

Test scripts should record:

- `X-Test-Node` response header.
- Timestamp and operation.
- Marker and sequence.
- Status code.
- Request correlation ID.
- Separate cookie jar per client.

Never infer which node served a request from a generic HTTP 200 or an edge `Host` header.

### 10.3. `curl` Option Differences Across Versions

`--fail-with-body` requires a recent `curl` release. On older versions, use compatible options and **inspect status codes explicitly** rather than silently discarding error bodies.

In legacy Windows PowerShell, distinguish the `curl` alias from real `curl.exe`. The example above targets a Bash-compatible shell.

## 11. Baseline: Stable Sessions Before Injecting Faults

Before fault injection, prove sessions work **with zero faults**. If cookies are dropped or sessions reset continuously, failover tests are meaningless.

### 11.1. Baseline Steps

1. POST `operation=init` and record `marker`, `sequence=1`, and `X-Test-Node`.
2. GET with the same cookie jar; `marker` and `sequence` must match.
3. POST `operation=step2`; `sequence` must advance to 2.
4. GET again; `sequence` must remain 2.
5. Observe actual routing per request and session timeout.
6. Inspect replication/serialization logs and cluster membership.
7. Record `JSESSIONID` cookie policy without saving cookie values in reports.

Example:

~~~text
POST -> node-a; marker=abc123; sequence=1
GET  -> node-a; marker=abc123; sequence=1
POST -> node-a; marker=abc123; sequence=2
GET  -> node-a; marker=abc123; sequence=2
~~~

If every request hits A due to sticky affinity, that proves **local sessions and stickiness work**, not yet that B holds a replica.

### 11.2. Common Baseline Failures

| Symptom | Likely Cause |
|---|---|
| `sequence` keeps resetting to 1 | Cookie not sent back or new session created |
| GET returns 409 | Session/probe missing or never initialized |
| 302 to login | Test authentication/authorization misconfigured |
| Duplicate markers across users | Shared cookie jar or response caching |
| `X-Test-Node` always `unknown` | Node label property unset on JVM |
| HTTPS differs from HTTP | `Secure` cookie, `Domain`, `Path`, or proxy forwarding |
| All requests hit one node | LB sticky policy; not proof of replication |

If the baseline fails, do not proceed to crash tests.

## 12. Graceful Failover: Drain Then Stop

**Graceful failover** simulates rolling updates or scale-in where operators have time to remove an instance from traffic cleanly.

### 12.1. Steps

1. Confirm A, B, and C are healthy with headroom once A leaves.
2. Create a probe session on A; record `marker` and `sequence`.
3. Send sequential mutations and record outcomes.
4. Inspect replication/store metrics as supported.
5. Mark A **`DRAINING`** and deregister A from the upstream pool.
6. Wait the measured LB/service-discovery propagation window.
7. Confirm new requests to the public staging URL no longer route to A.
8. Allow in-flight HTTP/async/background work to finish within deadline.
9. Issue a graceful stop to A via its runtime owner.
10. Send GET through the LB using the **same cookie jar**; record `X-Test-Node`, `marker`, and `sequence`.
11. Compute RTO/RPO and HTTP/business error rates.
12. Restart A and wait for cluster membership and state transfer to stabilize.

### 12.2. Pass Criteria

- No new traffic hits A after the defined propagation window.
- In-flight requests complete or abort cleanly per contract.
- B/C hold session state within RPO.
- No unexpected logouts or session recreation.
- 5xx, p95, and business correctness stay within quality gates.
- A leaves and rejoins the cluster within deadline.

### 12.3. Drain vs. Session Migration

Stopping new traffic to A does not automatically move local `HttpSession`s to B. With sticky-only local sessions, users may have to log in again after failover. Judge results against product requirements rather than assuming "drain" migrates state.

## 13. Crash Failover: Primary Vanishes Abruptly

A node can lose power, crash its JVM, OOM, or be killed suddenly, bypassing shutdown hooks and final replication flushes.

### 13.1. Safe Staging Design

1. Identify the **exact** authorized test JVM/container A.
2. Never run against shared production services or real data.
3. Create a session and confirm the latest version returned by POST.
4. Record the actual fault-injection timestamp.
5. Force-stop only instance A using authorized test tooling.
6. Send GET through the LB with the old cookie within the RTO budget.
7. Record HTTP errors, serving node, and recovered sequence.
8. Verify business transaction IDs, not just the session marker.
9. Restore A and check membership/backup recovery.
10. Compare results against graceful failover on the same topology.

### 13.2. Illustrating Loss of the Latest Update

~~~text
T0 POST step4 on A -> 200; sequence=4
T1 A crashes before delta reaches backup
T2 GET on B -> sequence=3
T3 Next GET -> sequence=3
~~~

The test must record **1 lost confirmed session update**. That is FAIL if RPO requires zero lost confirmed updates, or within tolerance if policy permits.

### 13.3. Never Confuse Crash with Graceful Shutdown

A rollout using `SIGTERM`/`systemctl stop` does not simulate power loss. Conversely, killing immediately does not test graceful draining. Maintain **two separate test cases**.

## 14. Race Between HTTP Response and Replication

In asynchronous replication modes, A can return HTTP 200 before peers apply the session delta.

### 14.1. Trial Loop

~~~text
Repeat with bounded count:
  POST mutation sequence=N
  Record T_http_200
  Inject crash after planned delay
  GET through LB from peer
  Record recovered sequence
  Gap = N - recovered sequence
  Restore cluster and reset fixture
~~~

**Illustrative** data only:

| Delay After POST | Confirmed | After Failover | Gap |
|---:|---:|---:|---:|
| 0 ms | 10 | 9 | 1 |
| 25 ms | 11 | 11 | 0 |
| 100 ms | 12 | 12 | 0 |

Never generalize these numbers across Tomcat versions or environments. Scheduling, GC, network jitter, channel send options, and load all alter update-loss probability.

### 14.2. Dimensions to Record

- Trial count per delay.
- Update count and serialized byte size.
- JVM heap/GC, Tomcat Manager, and channel config.
- Replication send failures and queue backlog where exposed.
- HTTP status and serving node.
- Missing/stale state rate.
- Load generator stability.

### 14.3. Do Not Pick Synchronous Mode Blindly

Synchronous acknowledgements impact latency and availability without turning session state into a durable database transaction. When update loss is unacceptable, trim session attributes, use durable storage, or adjust SLA/RPO rather than merely cranking up replication timeouts.

## 15. Verify Failover **Through the LB**, Not Directly Against B

Hitting B directly and seeing the marker proves only that **B holds the state**, not that the LB will route real clients to B.

Test both layers:

- **Manager/storage check:** B or the backup holds valid state in staging.
- **End-to-end check:** The same client cookie hits the public staging hostname through the LB and observes the new node and state.

### 15.1. `JSESSIONID` Route Suffixes

When cookies carry a `jvmRoute` suffix pointing to A, the LB must override affinity once A becomes unhealthy. During valid rerouting, the cookie may change; tests should not demand an immutable full cookie string unless the product contract requires it.

Rely on the **marker and logical session correctness**, alongside cookie security/affinity checks.

### 15.2. Keep-Alive and HTTP/2

Proxies may retain pooled upstream sockets briefly after deregistration, or multiplex streams on HTTP/2 connections. Test:

- New connections.
- Reused connections.
- Requests started just before the fault.
- Requests started right around the fault.

A single `curl` opening a fresh socket does not prove full production path safety.

### 15.3. Readiness on the Exact Context

Never rely on Tomcat's ROOT page to declare `/orders` ready when the `/orders` Context itself may have failed deployment, missed a JNDI dependency, or stopped.

## 16. `BackupManager`: Backup Dies Before Primary

With assumed layout:

~~~text
A: primary for S100
B: backup for S100
C: another member
~~~

### 16.1. Steps

1. Create `S100` on A and verify backup placement via supported telemetry/Manager.
2. Confirm B is actually the current backup; never guess from node names.
3. Fail B cleanly within staging scope.
4. Observe membership and backup reassignment.
5. Mutate `S100` on A during the failure window.
6. In a separate trial, fail A after a controlled delay.
7. Send GET through the LB to surviving nodes and measure state/RTO/RPO.
8. Recover all nodes and verify cluster health.

### 16.2. Two Very Different Moments

- Immediately after B dies: backup reassignment may still be incomplete.
- After membership settles: a new backup may be elected, yet still requires verification.

Testing only steady state misses the highest-risk data-loss window.

### 16.3. Failover to a Non-Backup Node

In multi-node clusters, the LB may route to C when B held the backup. Verify session recovery behavior for your exact implementation and version; never assume every node holds every session locally.

## 17. `DeltaManager`: Node Join and State Transfer

In all-to-all replication, a newly joined node D may need to receive many session replicas. Process startup finishing does not mean D is ready for existing users.

### 17.1. Scenario

1. Populate a bounded number of synthetic sessions on A, B, and C.
2. Verify marker versions across peers.
3. Start D with a matching Context and WAR.
4. Watch membership, state transfer, and memory/network load.
5. Admit traffic to D only after readiness/state-transfer criteria pass.
6. Route a client holding an existing session to D.
7. GET marker/sequence and compare against expected state.
8. Test mutations while D is actively joining.
9. Restart D and verify recovery again.

### 17.2. Issues to Catch

- D accepts traffic before state transfer completes.
- `InvalidClassException` or `ClassNotFoundException` during deserialization.
- Large state transfers trigger CPU, heap, or GC spikes.
- Growing replication backlogs.
- Replicated session copies miscounted as unique active users.

### 17.3. Replicas Do Not Equal Online Users

`DeltaManager` duplicates logical sessions across multiple JVMs; summing `activeSessions` across nodes double-counts users. Track unique users via a dedicated logical-session metric.

## 18. Network Partitions and Split-Brain

~~~text
Partition A: Tomcat 1, Tomcat 2
Partition B: Tomcat 3

Client/Proxy reaches both sides
Replication channel cannot cross between the two groups
~~~

Session state can diverge across partitions. Tomcat clustering does not provide distributed consensus to resolve arbitrary conflicting writes.

### 18.1. Experiment

1. Run only in an isolated staging network authorized for fault injection.
2. Initialize a session at `version=10`.
3. Block only the replication path between groups without disrupting shared infrastructure.
4. Send controlled mutations to A and C.
5. Inspect what state each partition observes.
6. Restore networking and watch membership/state reconciliation.
7. Document eventual outcome and conflicts.
8. Confirm synthetic order/payment data still obeys durable transaction contracts.

### 18.2. Sticky Routing Can Mask Split-Brain

If a client stays pinned to A, it may never see divergence. Test a client routed across both partitions in an isolated lab to expose inconsistencies.

### 18.3. Never Use `HttpSession` as the Source of Truth for Transactions

When strong consistency is required, use database transactions, optimistic locking, or idempotency keys. Session replication addresses only session state availability.

## 19. Testing Expiration, Invalidation, and Logout

Beyond crashes, verify the full session lifecycle.

### 19.1. Session Expiry

1. Initialize a probe and record marker/sequence.
2. Set a short timeout on the test Context.
3. Send no requests during the wait interval.
4. Wait past the configured TTL/idle timeout.
5. Run read-only GET across A/B.
6. Confirm the expired probe cannot be resurrected.

A polling GET mid-wait refreshes last-access time, so **never poll the session continuously** during expiry tests.

### 19.2. Invalidation via Logout

1. Log in as a test user and save a probe.
2. Log out / invalidate per business flow.
3. Route the client to another node per test policy.
4. Verify the old session and privileges are rejected.
5. Record cookie cleanup and application authorization results.

If B still accepts an invalidated logged-out session, that is a serious security defect, not merely a UX bug.

### 19.3. Session ID Rotation

Many apps rotate session IDs upon authentication to prevent session fixation. Do not fail a test simply because the cookie changed in a valid login flow; verify **no reuse of pre-login privileges** and compliance with security contracts.

## 20. Cookie Policies and Proxies: Sources of False Replication Bugs

| Cookie / Route | What to Verify |
|---|---|
| `Path` | Cookie sent under `/orders` Context |
| `Domain` | Matches public host/proxy path |
| `Secure` | Browser sends cookie only over HTTPS when required |
| `HttpOnly` | JavaScript cannot read `JSESSIONID` |
| `SameSite` | Cross-site redirects/login flows work |
| `Expires`/`Max-Age` | Lifetime complies with security policy |
| `jvmRoute` suffix | LB handles affinity and failover cleanly |

When HTTPS terminates at the LB while Tomcat sees plain HTTP, forwarded-header and scheme configuration affects redirects, cookie flags, and virtual-host routing.

**Test through the public staging HTTPS host**, not just direct backend HTTP.

### 20.1. Never Relax Security to Make Tests Pass

Never disable `Secure`, `HttpOnly`, `SameSite`, or authentication just to make failover tests pass. Test with valid credentials and production-like infrastructure.

### 20.2. Never Print `JSESSIONID`

Raw session cookies act as bearer credentials. Log synthetic markers or sanitized hashes only; never attach cookie jars to shared reports.

## 21. Concurrent Requests and Lost Updates

A user may edit a cart across two tabs simultaneously. Session replication does not turn updates into distributed transactions.

~~~text
R1 reads cart version 4 on A
R2 reads cart version 4 on B
R1 adds item X and writes version 5
R2 adds item Y and writes a different version 5
=> One update can be lost
~~~

### 21.1. `synchronized` in One JVM Is Not a Distributed Lock

A monitor/`synchronized` block on A does not lock requests running on B. Where strict correctness matters, use DB transactions, optimistic version checks, durable operation logs, or atomic store operations.

### 21.2. Concurrency Test

1. Create a session with known state and version.
2. Send two concurrent operations sharing the cookie with distinct action IDs.
3. Record serving nodes, read/write timestamps, and expected business outcome.
4. Read final state and verify both changes.
5. Repeat on one node and across multiple nodes per topology.
6. Test during and after failover.
7. Record stale reads, conflicting writes, and lost operations.

**The Probe Servlet in Section 9 lacks atomic increments**; never use concurrent probe results to claim Tomcat has a bug. Build a fixture with an explicit concurrency contract when testing that.

## 22. Rolling WAR Deployments: Class and Session Compatibility

A cluster may run two WAR versions simultaneously:

~~~text
T0: A(v1), B(v1)
T1: A(v2), B(v1)
T2: A(v2), B(v2)
~~~

If `HttpSession` holds DTOs written by v1 that B(v2) must deserialize, `InvalidClassException`, `ClassNotFoundException`, or silent semantic mismatches can occur.

### 22.1. Test Procedure

1. Deploy v1 on A and B; create a session on A.
2. Record marker, sequence, and representative attributes.
3. Drain B, deploy v2, and return B to service when ready.
4. Route requests with the same cookie from A(v1) to B(v2).
5. Verify deserialization, authorization, and state correctness.
6. Create a new session on B(v2) and test routing back to A(v1).
7. Test controlled rollback if required by the pipeline.
8. Complete rollout and verify final state.

### 22.2. `serialVersionUID` Is Not Enough

Matching `serialVersionUID` does not guarantee nested object graphs, field types, or library changes stay compatible. Keep session DTOs small and explicitly versioned, and store durable business state in a database. Tomcat clustering never replicates WARs or class definitions.

Across Tomcat 9 and 10.1+, the `javax.servlet`/`jakarta.servlet` boundary also applies; never mix generations across a cluster.

## 23. WebSockets, SSE, and Long Polling

An open WebSocket on A is a live TCP socket that **cannot migrate** to B via `HttpSession` replication.

### 23.1. Client Recovery Path Test

1. Open a WebSocket as a test user and record acknowledged event IDs.
2. Stop or crash A per test case.
3. Verify the client receives protocol-appropriate close/error signals.
4. Reconnect through the LB to B/C.
5. Re-authenticate if required by policy.
6. Re-subscribe and resume from the cursor / last acknowledged event.
7. Detect missed or duplicated events beyond contract guarantees.

SSE and long polling also need reconnect, cursor, and timeout tests. Measure connection RTO separately from `HttpSession` RTO.

### 23.2. Never Equate Active HTTP Requests with WebSocket Connections

Post-upgrade, WebSockets are no longer ordinary HTTP requests. Track open sockets and reconnects with dedicated telemetry instead of Servlet in-flight counters.

## 24. Retrying POSTs After Failover and Business Correctness

A checkout may commit to the DB right before A crashes prior to sending the HTTP response:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant LB as LB
    participant A as Tomcat A
    participant DB as Database
    participant B as Tomcat B

    U->>LB: POST checkout key=op123
    LB->>A: Request
    A->>DB: COMMIT order
    Note over A: Crashes before response
    U->>LB: Retry same key
    LB->>B: POST
    B->>DB: Lookup operation key
    DB-->>B: Existing order
    B-->>U: Return recorded result
~~~

### 24.1. Assertions

- Each operation ID produces one durable business outcome per contract.
- Retrying with the same key returns the already-recorded result.
- No duplicate payments, orders, or emails outside policy.
- Timeouts reconcile via operation key.
- Stale session markers never create duplicate transactions.

### 24.2. Never Store Idempotency Keys Only in `HttpSession`

If replication lags, node B may not know A processed the key. Durable deduplication belongs in transactional storage, not in-memory sessions.

### 24.3. Proxies Must Not Blindly Retry Every POST

An HTTP proxy unaware of business semantics can duplicate committed writes. Retries require explicit idempotency contracts and bounded attempts.

## 25. Failover Under Load: `N - 1` Capacity

A single test client can PASS while thousands of active sessions shifting nodes cause Tomcat worker saturation, heap spikes, JDBC pool exhaustion, or replication backlogs.

| Workload | Purpose |
|---|---|
| Read-only GET | Routing, latency |
| Mutation POST | Replication throughput |
| Login / logout | Security / session lifecycle |
| Synthetic order POST | Durable idempotency |
| Valid slow request | In-flight draining |
| WebSocket / SSE | Reconnect storms |

### 25.1. Phases

~~~text
Phase 1: warm-up and steady baseline
Phase 2: populate bounded synthetic sessions
Phase 3: inject A crash/drain with event marker
Phase 4: measure LB reroute and state recovery
Phase 5: sustain capped load on B/C
Phase 6: bring A back, measure state transfer
Phase 7: return to baseline, verify resource cleanup
~~~

### 25.2. Never Confuse VUs with Actual Arrival Rates

An under-provisioned generator drops iterations below configured RPS. Record actual arrivals/completions, dropped iterations, timeouts, and generator resource usage.

### 25.3. Remaining Capacity After Losing a Node

If three nodes run near saturation, losing one overloads the remaining two. Account for CPU, Connector/executor threads, session heap, DB connections, locks, and downstream limits.

### 25.4. Measure Replication Cost

Measure session mutations/s, average serialized bytes, network bandwidth, replication queues, GC, and p95/p99 latency. `DeltaManager` fan-out scales with peers; `BackupManager` incurs different primary/backup recovery costs.

## 26. Observability and Event Timelines

| Layer | Signals to Collect |
|---|---|
| LB / Ingress | Backend health, routing, 502/503/504, upstream latency |
| Tomcat Connector | Busy threads, request count, errors, p95/p99 |
| Session Manager | Sessions created/expired, replication failures |
| Tribes | Membership join/leave, sender/receiver errors |
| Shared store | Availability, read/write latency, TTL |
| JVM | Heap, GC, CPU, threads |
| DB / JNDI | Active/waiters/idle, transaction states |
| Application | Marker, sequence, login, business outcomes |
| Generator | Actual RPS, dropped iterations, errors |

### 26.1. JMX Manager Metrics

An ObjectName may look like:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

Exact ObjectNames and attributes vary by Tomcat and Manager version; inspect MBeans on the live instance before hardcoding metric names.

### 26.2. Replica Count Differs from User Count

`DeltaManager` and `BackupManager` maintain copies of logical sessions across nodes. Never sum `activeSessions` across nodes and report that as unique online users.

### 26.3. Event Markers

~~~text
T0 test started
T1 mutation confirmed on A
T2 fault injected
T3 LB marks A unhealthy
T4 first request served by B
T5 first response with correct session state
T6 A restored, membership stable
~~~

Session RTO is measured as `T5 - T2` per contract; `T4` is insufficient if B's response lost the marker.

### 26.4. Redaction

Never log raw `JSESSIONID` values, `Authorization` headers, user PII, or full session attribute dumps. Use synthetic markers, sequences, node IDs, and correlation IDs.

## 27. Risk-Based Failover Test Matrix

| Scenario | Expectation |
|---|---|
| Baseline sticky | Marker/sequence stable |
| Graceful drain | Admits no new work; state meets RPO |
| Crash A | LB fails over within RTO; session meets RPO |
| Crash after POST 200 | Replication lag / lost-update window measured |
| Backup B dies before A | Backup reassignment verified |
| Delta node join | State transfer and readiness clean |
| Network partition | Business data remains transactionally accurate |
| Logout invalidation | Peers reject old privileges |
| Session expiry | Expired state never restored |
| Session ID rotation | Security contract preserved |
| Concurrent mutations | No unexpected lost updates |
| Mixed WAR v1/v2 | Serialization compatible |
| WebSocket reconnect | Reconnect and re-subscribe clean |
| `N - 1` load | SLOs remain met |
| Slow/down DB | Safe retry and backpressure |
| Stale LB affinity | Reroutes to healthy node |
| Node restore | Membership and backups normalize |

For login/checkout apps, prioritize invalidation, idempotency, crash-after-mutation, failover under load, and mixed-version sessions. Mark unexecuted cases **`NOT_TESTED`**, never PASS.

## 28. Explicit Test Case Template

~~~text
TEST_ID: SESS-FAILOVER-CRASH-001
Environment: isolated staging
Topology: 3 nodes + LB + selected session Manager
Precondition: nodes ready; session created on A
Input: one synthetic cookie jar, marker, sequence=5
Fault: A crashed at recorded T0
Action: GET same cookie through staging LB
Assert route: another healthy node
Assert state: same marker; sequence within approved RPO
Assert RTO: within approved threshold
Assert business: no duplicate durable operation
Cleanup: restore A; wait for stable membership
Outcome: PASS / FAIL / INCONCLUSIVE
Evidence: sanitized logs, metrics, versions, timestamps
~~~

An HTTP 200 assertion never replaces route, state, auth, and business-correctness checks. Repeat trials at bounded rates with fixed parameters to avoid lucky passes.

## 29. Diagnosing Failover Failures

| Symptom | Hypothesis | Evidence |
|---|---|---|
| GET probe returns 409 | Session/probe not restored | Cookie, Manager, logs |
| GET 200 with different marker | New session or response cache | Session creation, `no-store` |
| Sequence regresses | Delta did not reach peer | Replication timeline |
| 401/302 spike | Inconsistent auth/cookie/routing | Security, LB logs |
| Traffic still sent to dead A | Stale affinity/health check | LB routing decisions |
| 502/504 | Upstream timeout or reset | Proxy / Connector |
| `NotSerializableException` | Non-`Serializable` attribute | Stack trace |
| `InvalidClassException` | DTO/WAR mismatch | Class versions |
| `ClassNotFoundException` | Node missing class/JAR | WAR checksum |
| Missing cluster member | Tribes/discovery/network issue | Membership logs |
| Backup recovery fails | Backup placement/reassignment issue | Manager telemetry |
| p99 spikes on node join | State transfer / GC | JVM / network |
| Session count spikes | Replica counting / session leak | Manager metrics |
| Concurrent lost update | Unsynchronized writes | Request traces |
| Duplicate order | Retry without idempotency | DB operation IDs |
| Logged out user still active on peer | Invalidation failed | Auth/session traces |
| WebSocket drops | Connections do not migrate | Client reconnect |
| Direct B works, LB fails | Routing / proxy config | LB routes and cookies |

### 29.1. Ordered Diagnostic Procedure

1. Confirm right cookie jar, host, and Context.
2. Identify which node actually served the request.
3. Distinguish total session loss from stale state.
4. Inspect Manager/store and replication events.
5. Check WAR/serialization compatibility after recent deploys.
6. Check LB affinity, forwarded headers, and cookie policies.
7. Cross-check durable DB state by operation key.
8. Reproduce in staging and document root cause.

Never tweak `maxThreads`, raise timeouts, or swap Session Managers by guesswork before identifying the root cause.

## 30. Distinguishing Tomcat Clustering Tests from Spring Session Tests

Two apps on Tomcat may rely on **completely different session stores**.

### 30.1. Tomcat Native Clustering

A webapp on standalone or embedded Tomcat may use `SimpleTcpCluster` with `DeltaManager` or `BackupManager` to replicate attributes.

Observe:

- Tomcat session Manager.
- Apache Tribes membership/transport.
- `ReplicationValve` / `ClusterSessionListener` where configured.
- `web.xml` `<distributable/>`.
- `Serializable` session classes.
- Classloader/deployment compatibility.
- `jvmRoute` and routing.

### 30.2. Spring Boot with a Shared Session Store

A Spring Boot app may use **Spring Session** with a supported backing store. Session data is read/written via the external store rather than `DeltaManager`/`BackupManager`.

Observe:

- Spring Session filter and repository config.
- Backing store availability and HA.
- TTL/expiration semantics.
- Store read/write latency.
- Serialization format and class compatibility.
- Authentication integration with the session store.
- Network partitions and store failover.

**Never inspect Tribes membership and conclude an external session store is healthy**, and never assume every Spring Boot app uses Spring Session.

### 30.3. Verify the Runtime Source of Truth Before Fault Injection

Confirm **which Manager or store the runtime actually uses** before testing. A dependency in the build file does not prove it is active at runtime.

### 30.4. Coexistence Must Be Explicitly Designed

Avoid accidentally running both Tomcat replication and external session storage for the same state without a clear contract. Where complex setups exist intentionally, test with architecture owner approval while monitoring both layers.

## 31. Automating Tests in CI and Staging

Not every test belongs on every pull request. Tier by scope:

| Tier | When Run | Scope |
|---|---|---|
| Unit | Every commit | Probe DTO serialization, state business rules |
| Integration | PR / CI | Session create/read/update/logout on one instance |
| Multi-node integration | Selected CI / staging | Session propagation, sticky routing, basic failover |
| Fault injection | Authorized staging | Crashes, backup loss, partitions |
| Release gate | Pre-deploy / canary | Version compatibility, `N - 1` load, critical session flows |
| Scheduled resilience | Approved cadence | Rejoins, long soaks, store failover |

### 31.1. Deterministic Fixtures

Test data must:

- Use distinct test identities and operation IDs.
- Carry easily comparable markers and sequences.
- Have explicit start and expiration bounds.
- Include cleanup, TTL, and quotas.
- Avoid all production data and credentials.
- Record logs/traces under proper access controls.

### 31.2. Why Fault Injection Should Not Run on Every PR by Default

Killing Pods/VMs or cutting networks can disrupt sibling CI jobs sharing infrastructure. Require authorized isolation, concurrency locking, timeouts, and cleanup.

### 31.3. Guarding Against False PASS

Automation should assert:

1. The fault hit **the intended node**.
2. Post-fault requests actually routed to **another node**.
3. Pre-fault session state was confirmed and recorded.
4. RTO, RPO, and business outcomes were all measured.
5. Cleanup succeeded.
6. The load generator did not starve or drop errors.
7. Missing evidence returns **`INCONCLUSIVE`**, never PASS.

### 31.4. Store Comparable Results

Record Tomcat/JDK/WAR checksums, Manager config, session population, LB policy, resource limits, and trial parameters. Two runs with differing workloads cannot be directly compared for RPO or latency.

## 32. Staging Single-Node Failover Runbook

### 32.1. Before Starting

1. Confirm authorization and exact target namespace/instances.
2. Confirm at least one healthy backup node with sufficient capacity.
3. Verify synthetic session data only; zero real customer data.
4. Open HTTP, Tomcat, JVM, Manager/store, and DB dashboards.
5. Prepare isolated cookie jars and test operation IDs.
6. Document node recovery commands and timing.
7. Verify rate caps, duration limits, and kill switch.
8. Set explicit abort criteria if out-of-scope systems show impact.

### 32.2. Executing a Single Trial

~~~text
A. Create/confirm session on A:
   record marker, sequence, node label

B. Establish baseline:
   same cookie GET succeeds, Manager/store healthy

C. Inject exactly one planned failure:
   record real fault event timestamp

D. Observe failover via LB:
   same cookie, node changed, expected state

E. Verify business correctness:
   no duplicate or missing durable transaction

F. Recover:
   restore node, membership, backup placement

G. Cleanup:
   revoke test sessions, remove synthetic data,
   protect/delete cookie jars

H. Report:
   PASS / FAIL / INCONCLUSIVE with evidence
~~~

### 32.3. Abort Conditions

Abort immediately if:

- Testing begins impacting out-of-scope infrastructure.
- Error rates or latencies on shared dependencies breach safety bounds.
- DB storage, JVM heap, or network traffic exceeds approved limits.
- Ability to recover the test node is lost.
- Exact target instance identity becomes uncertain.
- Real customer data or credentials appear in use.

### 32.4. Recovery Is Not Done When the Process Restarts

After restart, wait for readiness, membership/backup placement, or store connectivity; watch JVM GC, HTTP SLOs, and re-verify session continuity. A running process does not guarantee full cluster recovery.

## 33. Exercise A — Two Tomcat Nodes, Session Marker

### 33.1. Goal

Contrast local sessions against HA sessions using one client cookie.

Environment:

~~~text
LB https://staging.example.com/orders
  |
  +-- Tomcat A (node-a)
  +-- Tomcat B (node-b)

Test Context /orders
SessionProbeServlet protected
Synthetic cookie jar
~~~

### 33.2. Run 1: Local Session with Sticky Routing

1. Keep the baseline local session Manager.
2. POST `init` through the LB to create a probe on A.
3. GET with the same cookie; confirm A holds the state.
4. Remove A from the upstream pool and send GET through the LB.
5. Record that B misses the session or prompts re-login, matching expected design.
6. Restore A.

The goal is observing that **sticky-only is not HA**; do not mistake expected local session loss for a Tomcat bug.

### 33.3. Run 2: With Supported Session HA

1. Configure the environment's supported replication or shared store.
2. Create a new probe and POST to increment sequence on A.
3. Inspect replication/store telemetry.
4. Crash A within staging scope.
5. Send GET through the LB with the same cookie.
6. Record marker, sequence, node, and RTO/RPO.
7. Restore A and check membership.
8. Compare both runs on session continuity and operational overhead.

### 33.4. Self-Check Questions

- Why is a session marker more informative than checking HTTP 200 alone?
- Why must the GET probe never auto-create a new session?
- Why can the cookie route change after failover while logical state stays intact?
- What happens if POST returns 200 before the delta reaches B?

## 34. Exercise B — Three Nodes, `DeltaManager` vs. `BackupManager`

### 34.1. Goal

Evaluate the effect of **replica placement** and node membership.

~~~text
Tomcat A, B, C
Session S1 created on A

Test mode 1: DeltaManager
Test mode 2: BackupManager

Same WAR/checksum, same session fixture, same load profile
~~~

### 34.2. `DeltaManager` Trial

1. Create a bounded set of small sessions.
2. Verify state when requests route to a peer per supported topology.
3. Restart C and watch state transfer.
4. Force failover from A to B/C.
5. Record sequence, RTO/RPO, and network/heap cost.
6. Repeat under a small representative load.

### 34.3. `BackupManager` Trial

1. Switch the whole test cluster consistently to `BackupManager`.
2. Record primary/backup locations for `S1` from live telemetry.
3. Kill the backup before the primary.
4. Verify backup replacement and the vulnerable window.
5. In a separate bounded trial, kill the primary.
6. Test failover to the backup node and to another non-backup node.
7. Record state, recovery time, and failure rate.

### 34.4. Comparing Results

| Metric | `DeltaManager` | `BackupManager` |
|---|---|---|
| Session continuity level | Record result | Record result |
| Session update bytes/s | Measure | Measure |
| Heap overhead | Measure | Measure |
| Join/recovery time | Measure | Measure |
| RTO/RPO on primary crash | Measure | Measure |
| Complexity on backup loss | Evaluate | Evaluate |
| SLO under `N - 1` load | Measure | Measure |

Never declare "Delta is better" or "Backup is better" from a single test; evaluate topology, session size/update rate, and SLA requirements.

## 35. Technical Report Template

~~~text
LESSON: Testing Failover and Session Data
TEST_RUN_ID:
DATE/TIMEZONE:
OWNER:
ENVIRONMENT: isolated staging

SOFTWARE:
  JDK:
  Tomcat:
  Application WAR/checksum:
  Manager/store:
  Session serialization version:

TOPOLOGY:
  Nodes:
  LB/affinity:
  Context:
  Replication/store endpoints:
  Resource quotas:

WORKLOAD:
  Session count:
  Session payload size:
  Mutation rate:
  Actual HTTP arrival rate:
  Test generator limits:

FAULT:
  Type:
  Target node:
  T_fault:
  T_first_healthy_response:
  T_first_correct_session_response:

RESULTS:
  Marker preserved:
  Sequence before:
  Sequence after:
  Lost confirmed updates:
  RTO:
  RPO:
  HTTP 5xx/timeout:
  Auth/session outcomes:
  Durable business transaction results:
  Recovery/rejoin status:

QUALITY GATES:
  Route PASS/FAIL:
  Session PASS/FAIL:
  Business PASS/FAIL:
  RTO/RPO PASS/FAIL:
  Recovery PASS/FAIL:

FINAL: PASS / FAIL / INCONCLUSIVE
BLOCKERS:
ROOT CAUSE / HYPOTHESES:
EVIDENCE LINKS:
RETEST PLAN:
~~~

### 35.1. Separate Facts from Hypotheses

- **Fact:** GET after crash returned `sequence=19`; pre-crash POST returned `sequence=20`.
- **Hypothesis:** The replication message had not reached B yet.
- **Additional evidence needed:** Tribes send/receive logs, network metrics, event timeline.

Never present an unverified hypothesis as proven fact.

### 35.2. Gate-Based Verdict

A test whose routing passes while session continuity fails is **FAIL** when the goal requires continuity. If continuity is not contracted and re-login is expected by design, that can pass for that product spec, provided the limitation is explicitly documented.

### 35.3. Never Self-Grade Unrun Tests

Mark **`NOT_TESTED`** for any failure modes out of scope so readers know exactly what evidence is absent.

## 36. Pre-PASS Checklist

- [ ] Testing hits only authorized staging with an owner and rollback plan.
- [ ] Test accounts and synthetic data contain zero real customer info.
- [ ] Runtime session Manager or external store is positively identified.
- [ ] Tomcat/JDK/WAR checksums, Context, and Servlet API version recorded.
- [ ] All nodes share compatible serialization/session configs.
- [ ] If clustered, `<distributable/>`, Tribes, and membership verified.
- [ ] LB affinity/`jvmRoute` and health checks verified.
- [ ] Readiness reflects real Context and dependency state.
- [ ] Test marker/sequence is small, `Serializable`, and immutable.
- [ ] GET probe never auto-creates or repairs sessions.
- [ ] Separate cookie jars per logical client; `JSESSIONID` never leaked.
- [ ] Probe endpoint is protected and never deployed to public production.
- [ ] Baseline create/read/update PASS before fault injection.
- [ ] Fault `T0` matches actual injection timestamp.
- [ ] Post-fault requests genuinely land on another healthy node.
- [ ] Post-failover session marker/sequence meets RPO.
- [ ] RTO measured to the **first valid-state response**, not merely HTTP 200.
- [ ] HTTP 401/302/502/503/504 analyzed by phase.
- [ ] Retried business POSTs enforce idempotency and durable correctness.
- [ ] Logout invalidation prevents peers from accepting old privileges.
- [ ] Expired sessions cannot be resurrected.
- [ ] Concurrency/lost-update behavior tested per business contract.
- [ ] Mixed-version WAR session serialization tested.
- [ ] Backup loss/reassignment and node joins tested where applicable.
- [ ] Network partitions evaluated per architecture and authorized scope.
- [ ] WebSocket/SSE reconnects tested separately from session continuity.
- [ ] `N - 1` capacity and actual generator throughput measured.
- [ ] JVM/GC, Tomcat Connector, JDBC, LB, and Manager metrics monitored.
- [ ] Session copies never miscounted as unique online users.
- [ ] No raw session cookies or secrets in reports or logs.
- [ ] Cluster/store confirmed healthy after node restoration.
- [ ] Evidence and PASS/FAIL/INCONCLUSIVE recorded per test case.
- [ ] Unrun cases marked `NOT_TESTED`.
- [ ] Never marked PASS solely from HTTP 200.
- [ ] Retested after changes to Manager, LB, WAR, or session store.

## 37. Summary

**Testing failover and session data** exercises multiple layers across the Tomcat stack:

~~~mermaid
flowchart TD
    Client["Client + cookie jar"]
    LB["Load balancer"]
    Tomcat["Tomcat/Servlet/Session Manager"]
    Replicas["Replicas or shared session store"]
    Business["Durable business database"]
    Assert["Assertions: route + marker + version + RTO/RPO + correctness"]

    Client --> LB
    LB --> Tomcat
    Tomcat --> Replicas
    Tomcat --> Business
    Replicas --> Assert
    Business --> Assert
    Tomcat --> Assert
    LB --> Assert
~~~

Core takeaways:

1. **Failover routing and session continuity are distinct.** Node B returning 200 is insufficient; verify the same cookie, marker, sequence, and business state.
2. **`DeltaManager`, `BackupManager`, and shared session stores fail differently.** Align tests to the actual runtime implementation and topology.
3. **Measure RTO/RPO with timestamps and session versions.** Never assume in-memory replication preserves every acknowledged update.
4. **Graceful draining does not replace crash tests.** Explicitly test sudden stops, replication races, and backup/member loss.
5. **Sessions are neither DB transactions nor WebSocket connections.** Retries after lost responses need durable idempotency; long-lived streams need reconnect cursors.
6. **Serialization, security, and rolling deploys govern recoverability.** Incompatible classes or broken logout invalidation break failover even when replicas exist.
7. **Conclusions require end-to-end evidence.** Record test plan, topology, fault timestamps, cookie isolation, node labels, business outcomes, metrics, and cleanup.

A Tomcat session failover test is truly complete only when **users reroute to a healthy node within the time budget, session state meets RPO, authorization and business data stay accurate, and the cluster recovers cleanly afterward**.
