# Distinguishing Process Health, Readiness, and Business Capability

An API can still return **200 OK** from its health check endpoint while users are unable to place orders. The process is running and the HTTP server still responds, yet connectivity to the payment system is lost, the order confirmation queue is jammed, or a tenant's access permissions are misconfigured. Conversely, a newly starting instance may be **not yet ready to receive traffic** even though the process is completely healthy; repeatedly restarting that instance can worsen an outage.

In the **API Observability and Operations** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, designing an API means designing a **communication contract between systems**, encompassing request–response, HTTP status codes, reliability, errors, compatibility, and incident behavior. This lesson distinguishes three levels of observability:

1. **Process health (liveness):** Is the process still running and capable of making progress, or is it stuck to the point of needing a restart?
2. **Readiness:** Should this instance currently be placed in the pool receiving new traffic?
3. **Business capability / service health:** Does a meaningful user operation—such as order creation, payment, or export completion—actually meet its success criteria under the contract?

The three levels are closely related yet **not identical**. You cannot conclude business capability merely because a PID is alive, a port is open, or an internal probe returns HTTP 200.

## 1. Three Questions That Must Be Answered Separately

| Observation level | Core question | Measured target | Example signals | Common operational consequence |
| --- | --- | --- | --- | --- |
| **Liveness** | Can the process still make progress? | A process/container | Event loop not wedged, live endpoint responds | May restart instance when truly unable to self-recover |
| **Readiness** | Should this instance receive new requests? | Instance/pod and current serving conditions | Initialization done, listener active, mandatory dependencies usable | Add or remove instance from traffic-receiving endpoints |
| **Business capability** | Can users complete a specific operation? | End-to-end business path through API and dependencies | Checkout success rate, payment confirmation, export file actually ready | Product incident alert, feature degradation, traffic shift, or reconciliation trigger |

Sometimes there is also a **startup probe**: a separate question of whether a slow-starting process **has finished initialization**. Startup is not proof of business health; it prevents treating slow startup as a liveness failure.

### 1.1. States That Can Coexist Simultaneously

| Situation | Liveness | Readiness | Order placement business |
| --- | --- | --- | --- |
| Service running normally, all dependencies healthy | Pass | Pass | Can succeed |
| Loading config and warming cache during startup | Pass | Not yet pass | Not yet receiving normal traffic |
| Instance proactively draining before shutdown | Pass | Fail | In-flight requests can continue |
| Event loop deadlocked, making no progress | Fail | Usually fail | Not serving via that instance |
| Transactional database temporarily disconnected | May pass | Depends on policy and endpoint type | Order creation may fail |
| Payment Provider outage, catalog still works | Pass | May pass | Catalog healthy, payments degraded or unavailable |
| Export API returns 202, worker stopped processing | Pass | May pass | Requests accepted yet exports never finish |
| One tenant has misconfigured permissions | Pass | Pass | That tenant cannot complete business flows |

The **"may"** cells are intentional: there is no single universal readiness formula for all systems. Policy decides which dependencies are **mandatory for the whole instance**, which degrade only **one feature**, and which can tolerate temporary faults.

### 1.2. Why a 200 Health Check Is Not Enough

Suppose:

~~~http
GET /health HTTP/1.1
Host: api.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "UP"
}
~~~

This response is trustworthy only within the scope of **what the endpoint actually checks**. If code simply returns a constant 200 whenever the web server handles a request, it proves one small slice of **HTTP responsiveness**. It **does not prove** the database is reachable, the queue has consumers, the payment provider can confirm charges, or callers have permission for the required operations.

**"Healthy" is a status name chosen by the system, not automatic proof that every business flow succeeds.** Evaluating it requires knowing check contents, scope, frequency, and observation point.

## 2. Liveness: Can the Process Still Make Progress on Its Own?

**Liveness** signals to the operations platform when a process is no longer functioning in a recoverable way. In orchestrators like Kubernetes, repeated liveness probe failures can cause the container to be restarted per policy.

### 2.1. Liveness Does Not Mean Dependencies Are Healthy

A liveness implementation may verify that:

- The HTTP server or an internal mechanism can respond.
- The main event loop/worker can still execute the check step.
- The process has not entered a deadlock or unrecoverable broken state that the probe is designed to detect.

**Do not by default call databases, brokers, payment gateways, identity providers, and every other microservice inside liveness.** If a regional dependency suffers an outage, hundreds of pods could be restarted simultaneously even though the pods themselves are not broken. That increases startup load, clears warm caches, lengthens recovery, and triggers a **restart storm**.

However, an overly shallow liveness probe also has limits: checking only that the process exists can miss a wedged event loop or deadlock. Choose a **check depth that catches failures a restart can actually fix**, rather than turning liveness into a copy of business monitoring.

### 2.2. Example Dedicated Path for Liveness

~~~http
GET /internal/health/live HTTP/1.1
Host: order-api.internal
~~~

~~~http
HTTP/1.1 204 No Content
~~~

In this example, **204** means the probe reached the application and internal liveness invariants passed. This is **not a mandatory standard**: another system might return 200 with a short body. If returning 204, **send no body**.

Liveness probes should execute quickly without expensive business queries. If a dedicated HTTP thread always responds while the main processing thread is deadlocked, probe design should include a **watchdog/progress signal** that genuinely represents workload progress.

### 2.3. When Does a Restart Help?

| Cause | Does restart usually help? | Analysis |
| --- | --- | --- |
| Unrecoverable process deadlock | Possibly | Spawns a fresh process to escape the stuck state |
| Corrupted resource/heap unable to recover | Possibly | Still requires finding root cause |
| Region-wide 2-minute database outage | Usually not | Restarting API cannot fix the database |
| Payment Provider returns 503 | Usually not | Requires bounded retries, circuit breakers, graceful degradation, or throttling |
| Misconfigured JWT signing key across all instances | Does not resolve cause | Repeated restarts still load the same bad config |
| Dead connection pool failing to reconnect | Temporarily possibly | Fix reconnect logic and monitor pool health |
| High CPU from legitimate load | Not automatically | May need autoscaling, load shedding, or optimization instead of restarts |

**A liveness failure is a process-lifecycle decision**, not a verdict that the whole product is "down." Ensure sufficient logs/metrics to investigate failures and avoid using restarts to mask chronic bugs.

## 3. Readiness: Should This Instance Receive New Traffic?

**Readiness** decides whether an instance qualifies **to enter the traffic distribution pool**. In Kubernetes, if a readiness probe fails, the pod is removed from corresponding EndpointSlices/service endpoints for routing while the container keeps running. This differs from a liveness failure, which can trigger a restart.

### 3.1. What Readiness Typically Checks

- Essential initialization has finished: config, routing, dependency injection, schema checks, or required warm-up.
- Server listeners and request-handling components are ready.
- Required local resources are not chronically exhausted: e.g., worker pools, connection pools, or internal queues above unavailable thresholds.
- Dependencies **mandatory for the instance to fulfill its general serving promise** are reachable under reasonable policy.
- The instance is not in a **draining/maintenance** state requiring it to stop taking new requests.

Not every dependency failure warrants returning unready. If an API serves **GET catalog** and **POST checkout** while Payment Provider is down, removing all pods from the load balancer would break catalog access too. Instead, keep readiness passing and mark **checkout degraded/unavailable** per its own contract.

### 3.2. Example Unready Response

~~~http
GET /internal/health/ready HTTP/1.1
Host: order-api.internal
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{
  "status": "NOT_READY",
  "reason_code": "STARTUP_INITIALIZATION_PENDING"
}
~~~

In this example, **503** indicates the instance is currently not ready for normal requests. Some orchestrator HTTP probes treat 200–399 as success and codes outside that range as failure; check your specific probe mechanism to pick the right code. **`Cache-Control: no-store`** prevents health responses from being improperly cached along cached paths.

### 3.3. Readiness Is "At Check Time"

A readiness probe passing at T0 does not guarantee a request arriving at T0+1 second will succeed. Between those moments, a dependency may drop, quotas may exhaust, or a database may fail over. Readiness provides a **routing signal**, not an end-to-end transaction guarantee.

If readiness checks too many remote dependencies on every cycle, health checks themselves can cause load, timeouts, or cascading failures. Define **timeouts, controlled state caching, debounce/hysteresis**, and ways to distinguish transient blips from sustained failures.

### 3.4. When a Pod Becomes Unready, What Happens to In-Flight Requests?

**Unready primarily affects routing of new requests**; it does not automatically roll back transactions or guarantee all running requests finish. When stopping an instance safely:

1. Transition to **draining/unready**.
2. Allow load balancers and routers time to update endpoints given real propagation lag.
3. Stop accepting new work where appropriate; finish or hand off in-flight requests/jobs.
4. Commit/respond within deadlines or defined cancellation rules.
5. Shut down the process and let other workers resume recoverable tasks.

Do not assume that merely having readiness return 503 causes already-arrived requests to magically migrate to another instance. For payment POSTs, retries after dropped connections still need **idempotency** to prevent duplicate side effects.

## 4. Startup Probe: Slow Startup Does Not Mean a Dead Process

Some services need time to load schemas, establish connections, warm data, or initialize models. If liveness probes start evaluating too early, the process can be killed before initialization finishes, creating a restart loop.

**Startup probes** give services a dedicated initialization window. In Kubernetes, when a startup probe is configured, liveness/readiness probes wait until the startup probe succeeds; if the startup probe fails repeatedly past its threshold, the container can be restarted per configuration.

Example:

~~~text
T0: Process starts running.
T1: /internal/health/startup fails, service is loading config.
T2: /internal/health/startup succeeds.
T3: Readiness evaluates conditions to accept traffic.
T4: Instance is added to service endpoints once readiness passes.
~~~

**Startup success does not mean payments succeed**, just as readiness does not prove end-to-end checkout. Separating the three signals reduces unnecessary restarts and isolates errors at the right layer.

## 5. Business Capability: Is the System Delivering Its Commitments?

An API can pass liveness and readiness while its **business path** still fails due to an external system, permission config, data logic, async workers, or load limits. This observation level should explicitly be called **business capability**, **business transaction health**, or **service-level availability** per organizational definition; do not treat it as a single generic health endpoint sharing one meaning across every application.

### 5.1. One API, Multiple Distinct Business Capabilities

Suppose Order Platform provides:

| Capability | Primary path | Critical dependencies | What is business success? |
| --- | --- | --- | --- |
| View catalog | GET /v1/catalog | Catalog DB/index/cache | Returns product list within permissions and committed freshness |
| Create draft order | POST /v1/orders | Order DB, rules, inventory check per contract | Order durably created once, returning URI/ID |
| Confirm order | POST /v1/orders/{id}/confirm | Inventory, payment, order state | Final state matches published conditions |
| Payment | POST /v1/payments | Payment provider, ledger, reconciliation | Payment state confirmed by authoritative source; no double charge |
| Export report | POST /v1/reports, GET /v1/operations/{id} | Database, queue, worker, object storage | Result file actually exists and is downloadable within permissions |
| Send webhook | Outbox publisher → webhook receiver | Outbox, network, receiver, retries | Delivery meets policy; not automatically equal to receiver business completion |

A payment provider failure can render **payments unavailable** while GET catalog stays healthy. If dashboards show only one **API UP** label, operations can miss the checkout outage. If readiness returns 503 for the whole API just because payments failed, the system unnecessarily drops catalog read traffic that could still be served.

### 5.2. Three Views of an Asynchronous Workflow

An export request:

~~~http
POST /v1/order-exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-orders-orgsun-001
Content-Type: application/json

{
  "format": "csv",
  "from": "2026-11-01",
  "to": "2026-11-27"
}
~~~

API responds:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_501
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "queued"
}
~~~

At this milestone:

- **Liveness:** the API process handled the corresponding check/request.
- **Readiness:** the API instance is deemed eligible to accept requests and persist an operation, per policy.
- **Business capability:** **no proof yet that the export completed**. The "accept export request" capability may be healthy, yet "successfully generate file" is confirmed only once the worker processes it, commits the result, and the file is accessible.

If the worker dies after the API returns 202, a dashboard tracking only **HTTP 202** rates stays green. Meanwhile, **overdue queued** operations keep climbing and users cannot download reports. This is a business incident even though request intake continues operating.

### 5.3. Success Criteria Must Be Observable

Do not define:

~~~text
Business healthy = /health returns 200.
~~~

Instead:

~~~text
Export capability:
  - Valid requests are recorded per contract.
  - Workers pick up jobs within a published wait bound.
  - A defined percentage of operations reach terminal state on time.
  - When succeeded, the file actually exists, matches tenant, and downloads.
  - Post-202 errors are recorded as failed/recovery_required and queryable.
~~~

For payments, **HTTP 200/201/202 is only the result of one call**; business success criteria must reflect **transactions actually confirmed by an authoritative source**, including timeouts requiring reconciliation. **Never treat merely sending a request to the provider as a successful payment.**

### 5.4. When to Report Degraded Instead of Down?

A platform might represent:

~~~json
{
  "overall": "DEGRADED",
  "capabilities": {
    "catalog_read": "AVAILABLE",
    "order_create": "AVAILABLE",
    "payment_confirm": "UNAVAILABLE",
    "report_export": "DEGRADED"
  },
  "observed_at": "2026-11-27T08:10:00Z"
}
~~~

This is an **illustrative operational status format**, not a mandatory response schema APIs must expose. Some capabilities may be observed only via dashboards and synthetic monitors; avoid exposing such an endpoint publicly if it leaks internal architecture.

**Degraded** must carry concrete meaning: what still works, what does not, impact scope, and observation time. Never use a degraded banner as an excuse for clients to ignore per-request status/error contracts.

## 6. Dependency Health Is Not Endpoint Readiness

An API may depend on databases, caches, message brokers, payment providers, object storage, and identity providers. Each dependency may need monitoring, yet **do not combine them with a rigid logical AND** where any single fault makes the entire pod unready.

### 6.1. Capability-Based Dependency Map

~~~mermaid
flowchart TD
    U[Client] --> A[Order API]
    A --> C[Catalog capability]
    A --> O[Order creation]
    A --> P[Payment capability]
    A --> E[Export acceptance]
    C --> IDX[(Catalog index)]
    O --> DB[(Order database)]
    P --> PP[Payment provider]
    P --> DB
    E --> Q[Queue / operation store]
    Q --> W[Export worker]
    W --> S[Object storage]
~~~

If **object storage** fails, exports can fail after 202, yet GET order still works. If **Order DB** becomes unreachable, creating/updating orders and many other flows fail. Readiness policy must reflect **the capabilities the instance is expected to serve at its entry point**, not merely a checklist of every component the service ever touches.

### 6.2. Four Key Dependency Classes

| Class | Example | Readiness and business perspective |
| --- | --- | --- |
| **Mandatory for almost all requests** | Primary database for a service solely serving that data | Can make readiness fail if persistent with no serving fallback |
| **Mandatory for one endpoint group** | Payment provider | Need not make the whole instance unready; report payment capability unavailable |
| **Optional/gracefully degradable** | Recommendation engine | Can fall back, while measuring fallback rate and quality |
| **Asynchronous post-acceptance** | Report worker, webhook publisher | Intake API can stay ready while end-to-end completion degrades |

This classification is an **architectural decision**. A dedicated payments-only API might treat the payment provider as mandatory for readiness; a multi-purpose API likely should not.

### 6.3. How Caching Masks Dependency Failures

Suppose the catalog DB disconnects while cache still holds fresh data:

- **GET catalog** can keep returning valid data if the contract allows it.
- **POST update product** fails because it must write to the database.
- A DB-dependent readiness check might return 503 even though GET catalog still serves.
- A cache-only readiness check might return 200 even though all write operations fail.

Do not ask generically "is the database up?" as a stand-in for full business analysis. Know **which endpoints can serve via which fallbacks**, data freshness bounds, and write success criteria.

### 6.4. Timeouts, Rate Limits, and Circuit Breakers on Dependency Paths

When a payment provider slows down, the API needs appropriate **timeouts, retry budgets, backoff, and circuit breakers** per operation. If liveness waits on a deep health probe calling the provider, liveness itself stalls alongside the dependency. A sound design typically:

- Keeps **liveness independent** of providers.
- Reflects dependencies in readiness only when they truly govern traffic intake capability.
- Observes error rates/latencies of **payment capability** via real traffic and out-of-band checks.
- Prevents retry storms when many instances hit faults together.
- Uses idempotency and reconciliation for side-effecting operations like payments.

An **open circuit breaker** does not prove the process is dead. It can be proper overload protection while the dependency is unavailable.

## 7. Different Vantage Points Answer Different Questions

An "UP" status measured **inside a container** does not mean the public endpoint is actually reachable by users. Issues can sit in DNS, TLS, firewalls, gateways, routing, CDNs, authentication, or response contracts.

### 7.1. Three-Perspective Model

~~~mermaid
flowchart LR
    K[Orchestrator / local probe] --> L[Liveness / Readiness]
    S[External synthetic client] --> G[DNS / CDN / Gateway]
    G --> A[API Instance]
    A --> B[Dependencies / business workflow]
    R[Real users / RUM + API metrics] --> M[SLI / business outcome]
    B --> M
~~~

| Vantage point | What it measures | What it does not prove |
| --- | --- | --- |
| **Local process probe** | One instance responds and is eligible for traffic | Public URL reachable from every region |
| **External synthetic monitor** | A test scenario over a path close to users | Every tenant, permission, real dataset, and production load is fine |
| **Real request telemetry** | Latency, errors, and outcomes of live traffic | Health of features nobody used during the window |
| **Business outcome monitor** | Operations finish, files download, payments reconcile | Every pod is live or ready |

Combining vantage points separates **"the API has an HTTP listener"** from **"the integration experience is working."**

### 7.2. Probes Before or After the Gateway?

A probe calling only **localhost** misses:

- Public DNS failures or expired TLS certificates.
- API gateway misrouting paths/versions.
- CORS or response headers altered by proxies.
- Tenant-specific authentication errors.
- CDNs serving improperly scoped cached 503/404s.
- Network blocks from a user region.

Therefore, synthetic tests should traverse **paths close to real clients** where appropriate, while local liveness/readiness probes keep fast orchestration goals. **Never replace local probes with internet-routed checkout tests**, as expensive multi-system checks can trigger unnecessary restarts.

## 8. Configuring Probes: Meaning First, Parameters Second

Orchestrators need simple endpoints to decide restarts or traffic routing. The Kubernetes example below is for a **hypothetical HTTP application** exposing three paths:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.test/order-api:release-42
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /internal/health/startup
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /internal/health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /internal/health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
~~~

**Configuration note:** **`terminationGracePeriodSeconds`** belongs to the **pod spec** alongside **`containers`**, not inside an individual container entry. Values like **5/10 seconds, 2-second timeout, `failureThreshold`**, and termination grace periods are illustrative only and must be tuned to actual startup characteristics, load, and shutdown duration.

Specifically, a `startupProbe` with **`periodSeconds: 5`** and **`failureThreshold: 30`** creates an inspection window of roughly 150 seconds before hitting the failure threshold per configuration. Actual duration also depends on probe scheduling timing and orchestrator behavior. Never copy these numbers as a "universal recipe" for every JVM, Node.js, or migration-running service.

### 8.1. A Configuration Mistake That Causes Restart Loops

Bad example:

~~~text
/internal/health/live:
    GET Payment Provider /health
    if payment 503 -> API live = false
~~~

During a region-wide payment provider outage:

~~~text
Payment outage
   -> every API pod fails liveness
   -> orchestrator restarts all pods en masse
   -> warm caches lost, DB connections spike at boot
   -> API cannot even serve GET catalog
   -> liveness fails again and loop repeats
~~~

For a payment-dependent feature, measure **payment capability** separately and apply fail-fast/circuit breakers. Order API liveness should not default to mirroring Payment Provider health.

### 8.2. The Opposite Mistake: Overly Shallow Readiness

If readiness always returns 200 even when the instance cannot process new requests due to incomplete routing or uninitialized connection pools, load balancers keep sending traffic and getting 5xx. This is commonly called **false ready**.

To avoid both extremes, define a **readiness contract**: conditions required **for the instance's current traffic role**, how long errors persist before turning unready, and how recovery occurs once dependencies heal.

### 8.3. Resource-Heavy Probes Can Also Cause Outages

A probe running every second that executes a full table scan or creates a test payment transaction can impose massive load across thousands of pods. If a probe mutates data, it can also trigger unintended business side effects. Operational principle:

> Local probes run cheap checks meant for orchestration. Deep/synthetic business checks run in dedicated environments and cadences, measuring outcomes meaningful to customers.

## 9. Internal Endpoint Design and State Machine

An API team might design three internal endpoints:

| Endpoint | Meaning | Passing response | Failing response |
| --- | --- | --- | --- |
| **/internal/health/startup** | Essential initialization completed | 204 or 200 | 503 if still initializing |
| **/internal/health/live** | Process can still make progress | 204 or 200 | 503/timeout when unrecoverable |
| **/internal/health/ready** | Instance can currently receive new traffic | 204 or 200 | 503 when not ready or draining |

Paths and response codes are **illustrative conventions**; infrastructure may use TCP probes, gRPC health services, exec/command probes, or other endpoint names. More important than route names is **not collapsing three distinct decisions into one vague status**.

### 9.1. State Machine During Startup and Shutdown

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: Initialization complete, ready conditions met
    STARTING --> FAILED: Unable to initialize
    READY --> UNREADY: Traffic-serving conditions unmet
    UNREADY --> READY: Conditions restored
    READY --> DRAINING: Shutdown signal received
    UNREADY --> DRAINING: Shutdown signal received
    DRAINING --> TERMINATED: Completed or grace period expired
    FAILED --> TERMINATED
    TERMINATED --> [*]
~~~

Liveness can pass during **STARTING**, **UNREADY**, and **DRAINING**. Only when the process is truly wedged in a non-self-recovering state should liveness fail. The state machine above models instance lifecycle; states like **payment=unavailable** or **export=degraded** sit on a **separate axis**.

### 9.2. Illustrative TypeScript Health Endpoint Example

~~~typescript
type Phase = "starting" | "ready" | "unready" |
  "draining" | "terminated";

type ProbeResponse = {
  status: 204 | 503;
  reason?: string;
};

class InstanceHealth {
  private phase: Phase = "starting";
  private startupFinished = false;
  private liveWatchdogOk = true;
  private essentialLocalStateOk = false;

  onStartupComplete(): void {
    this.startupFinished = true;
    this.essentialLocalStateOk = true;
    this.phase = "ready";
  }

  setLocalReadiness(ok: boolean): void {
    this.essentialLocalStateOk = ok;
    if (this.phase !== "draining" && this.phase !== "terminated") {
      this.phase = ok ? "ready" : "unready";
    }
  }

  onShutdownRequested(): void {
    this.phase = "draining";
  }

  onWatchdogLostProgress(): void {
    this.liveWatchdogOk = false;
  }

  startup(): ProbeResponse {
    return this.startupFinished
      ? { status: 204 }
      : { status: 503, reason: "STARTUP_PENDING" };
  }

  live(): ProbeResponse {
    return this.phase !== "terminated" && this.liveWatchdogOk
      ? { status: 204 }
      : { status: 503, reason: "PROCESS_NOT_PROGRESSING" };
  }

  ready(): ProbeResponse {
    return this.phase === "ready" && this.essentialLocalStateOk
      ? { status: 204 }
      : { status: 503, reason: "INSTANCE_NOT_READY" };
  }
}
~~~

This is a **state skeleton**, not a full production health server. Real code must handle thread safety/races, debouncing, listener health, meaningful watchdogs, lifecycle signals, and reliably updating **`essentialLocalStateOk`**. **Never treat a boolean set to true at boot as permanent proof of readiness**; update it whenever traffic-serving conditions change.

In particular, HTTP handlers returning **204 must send no response body**. To provide a **`reason_code`**, return a JSON body with 503 as shown earlier, while restricting internal details and limiting access to authorized observability systems.

### 9.3. Health Checks Should Not Use Real Customer Credentials

Internal probes should not require logging into real customer accounts or holding real refresh tokens solely to measure liveness. When testing authentication as a business capability, use a least-privileged **synthetic identity** with clear expiry/rotation and safe operations. Never turn a public endpoint returning all dependency versions, database hosts, stack traces, or secrets into an information board for unauthorized callers.

## 10. Asynchronous States: Accepting Work Differs from Completing Work

API systems frequently include **job queues, workers, outboxes, and webhooks**. In these architectures, HTTP service readiness cannot represent the entire pipeline.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant Q as Operation Store / Queue
    participant W as Worker
    participant S as Object Storage
    C->>A: POST /v1/reports
    A->>Q: Durably persist operation
    Q-->>A: Commit
    A-->>C: 202 + operation_id
    W->>Q: Pick up job
    W->>S: Generate and store file
    S-->>W: Success
    W->>Q: Mark succeeded
    C->>A: GET /v1/operations/{id}
    A-->>C: 200 + status succeeded
~~~

**Failure scenario:** The HTTP API returns 202 normally and stays ready, yet workers stop consuming the queue. If the system measures only HTTP responses:

~~~text
HTTP acceptance success rate: 99.9%
Worker consumption rate: 0 events/min
Oldest queued operation age: rising continuously
Business completion rate: drops sharply
~~~

Therefore, maintain two distinct axes:

- **Acceptance availability:** valid requests are authenticated, validated, and persisted per contract.
- **Completion availability:** workflows actually finish meeting committed criteria and deadlines.

**`202 Accepted` does not equal `succeeded`.** For webhooks, **2xx from the receiver** usually confirms delivery per the provider contract, **not automatically confirming the order was updated, email sent, or payment reconciled**.

### 10.1. Additional SLIs for Queues/Workers

| Signal | Meaning |
| --- | --- |
| Queue depth | How many jobs are unprocessed |
| Age of oldest pending operation | How long the oldest job has been waiting |
| Worker processing rate | Jobs completed per unit time |
| Terminal success/failed/recovery_required | Final outcome distribution of jobs |
| Retry count and dead-letter volume | Repeated failures, jobs needing manual handling |
| End-to-end completion latency | From 202 to valid terminal state |
| Missing completion callback | Completion events failing to reach recipients |

Queue depth can grow due to legitimate seasonal load; combine with **job age, throughput, and business deadlines** to distinguish normal backlogs from outages. A live worker process does not prove it can process jobs with new payload versions or access the right tenants.

## 11. SLI, SLO, and Error Budget: Turning "Business Capability" into Something Measurable

A **Service Level Indicator (SLI)** is a quantitative measure of a service property; a **Service Level Objective (SLO)** is a target for an SLI over a measurement window. A **Service Level Agreement (SLA)**, if present, is a contractual commitment with specific terms. Do not equate all three concepts.

A dashboard showing 100% **Ready** pods is not a checkout availability SLO. Conversely, an API may have one unready pod during a deploy while users still call the service normally through remaining pods.

### 11.1. Acceptance SLI and Completion SLI

Suppose an export service supports POST returning 202 and background execution.

~~~text
Acceptance SLI:
  Valid export creation requests durably recorded
  --------------------------------------------------
         Valid export creation requests

Completion SLI:
  Accepted operations completing successfully within deadline
  ------------------------------------------------------------
       Accepted operations in eligible measurement cohort
~~~

Not every 4xx from malformed client input belongs in the server **availability** denominator; yet **anomalous 401/403 spikes from a misconfigured authentication system** can be service failures despite being 4xx HTTP codes. Define error classification methods, served populations, and eligible requests before calculating SLOs.

*Illustrative* target examples, not mandatory industry standards:

| SLO | Denominator/window | Illustrative target |
| --- | --- | --- |
| **GET catalog succeeds within 500 ms** | Valid customer GETs over 28 days | 99.9% |
| **POST order accepted on time** | Valid eligible POSTs over 28 days | 99.95% |
| **Checkout completes within 2 minutes** | Accepted checkouts, excluding valid business declines per policy | 99% |
| **Export completes within 10 minutes** | Valid accepted exports with sufficient observation time for terminal state | 98% |
| **Webhook delivery meets policy** | Events requiring delivery in measurement period | 99.9% within defined deadline |

If checkout receives a **legitimate payment decline** because a bank rejects the card, that is not necessarily an **availability failure**: the system processed the request accurately per business rules. Separate **expected business rejections** from **technical failures preventing request processing**. Similarly, user-cancelled operations can be classified separately from worker timeouts.

### 11.2. Do Not Let a Fast Request Hide Minutes of Backlog

Suppose in one hour 10,000 export POSTs receive 202 and only 100 operations finish, leaving 9,900 jobs in the queue:

~~~text
HTTP acceptance observed: nearly 100% success
Business completion: very low within illustrative deadline
Queue wait age: rising
User experience: most lack downloadable files
~~~

Using only **POST HTTP status** as the SLI makes the system look green while users fail to reach their goal. For async systems, measure **completion by accepted operation cohort** and corresponding deadlines; do not merely divide succeeded count in an hour by created count in that same hour when many operations are still running or lack observation time.

### 11.3. Separate Individual Capabilities from Overall API Score

For example, Order Platform might publish SLIs by endpoint group:

~~~text
catalog_read.availability
order_create.acceptance_availability
checkout.completion_availability
export.completion_availability
payment.reconciliation_lag
webhook.delivery_success_within_deadline
~~~

A single overall average can hide broken critical paths when catalog receives far more requests than checkout. Set **targets for critical user journeys** and treat overall dashboards as summaries rather than substitutes for checking each capability.

### 11.4. Error Budgets and Burn Signals

If an availability SLO is **99.9%** over a given window, the error budget for the eligible request set is **0.1%**. However, you cannot translate that directly into "allowed down for exactly X minutes" when the denominator is request-based, traffic varies by hour, or exclusions apply.

To alert, monitor **burn rate** across short/long windows to spot when errors are consuming budget rapidly. A pure alert like "one pod unready for 10 seconds" creates noise if the service still meets its SLO; conversely, "checkout success fell sharply in a region" must take priority even when all pods are ready.

## 12. Synthetic Business Checks: Verifying Real Outcomes Without Real Transactions

**Synthetic monitoring** simulates a system-chosen scenario from defined vantage points. It complements liveness and request metrics, especially when a rarely used feature lacks enough real traffic to detect failures.

### 12.1. Designing a Safe Synthetic Transaction

For Order API, a sandbox scenario:

1. Authenticate using a **least-privileged synthetic test identity** inside a test tenant.
2. GET catalog and verify at least one known test product.
3. POST a **draft order** using a per-attempt stable `Idempotency-Key`.
4. GET the order via `Location` and verify **draft** state, currency, and amount.
5. Conditionally update `shipping_note` using ETag if supported by the contract.
6. Delete/cancel the draft within sandbox scope and confirm no unintended side effects remain.
7. Record outcome, duration, error codes, and break points; do not log secrets.

**Do not execute real payments or real orders merely as health checks.** For payments, prefer **provider-supported test modes**, simulated transactions, or low-risk technical signals paired with telemetry and reconciliation on real transactions. Never invent "refund then pay again" in production without proper business processes and controls.

### 12.2. End-to-End Checks Within Bounds

A synthetic test requires:

- **Overall deadline** so it never hangs indefinitely.
- **Controlled frequency** to avoid burning quotas or adding load during incidents.
- **Idempotency and cleanup** to avoid piling up duplicate records each run.
- **Distinct identifiers** so test orders do not pollute business or revenue reports.
- **Least-privileged scope** with credentials stored in a secret store.
- **Alerts pinpointing which step failed**, not just a generic FAILED label.
- **Separating sandbox vs. production failures** if test environments use different dependencies.

A synthetic test can pass while a specific production tenant still hits permission or config failures. Cross-check against **real-traffic telemetry** across regions/tenant cohorts with privacy controls.

### 12.3. Which Signals Suit Each Capability?

| Capability | Possible synthetic probe | Real data still needed |
| --- | --- | --- |
| Catalog | GET test product, verify schema/content | Real errors/latency by region |
| Create order | Create and clean up sandbox draft order | Real order creation rate, constraints, tenant permissions |
| Checkout | Provider test mode with simulated transaction | Confirmed real payments, reconciliation lag |
| Report export | Create small export, poll, and download test file | Large-job completion time, backlog, file retention |
| Webhook | Emit signed test event; receiver records inbox and dedupes | Real deliveries, retries, queues/DLQ, and business handling |

This is a **testing model**, not advice to run every probe every few seconds. Multi-step end-to-end tests cost more and carry higher risk than local readiness, so schedule them at appropriate cadences.

## 13. Why an "UP" Status Can Mislead Operations

In distributed systems, observed status depends on **measurement point, time, permissions, region, and the action tested**. Below are classic false-green scenarios.

### 13.1. Pod Ready Yet Gateway/TLS Fails

~~~text
Pod /ready: 204
Service endpoints: pods ready
Gateway: /v1/payments route misconfigured
Public client GET/POST: 404/502
~~~

Probes running inside the cluster network bypass the gateway. Run an **external synthetic request** along a client-like path and monitor HTTP statuses outside pod boundaries.

### 13.2. Authentication Fails for One Tenant

~~~text
Pod /ready: 204
Database: UP
Identity provider: UP
Tenant org_sun: new policy causes GET /orders to wrongly return 403
Tenant org_moon: operating normally
~~~

Checking "IDP up" does not prove **authorization policies are applied properly**. Monitor **anomalous 401/403 error rates**, safe cohort breakdowns, and synthetic identity/permission matrices, not just whether the token endpoint responds.

### 13.3. Search Index or Replica Too Stale

~~~text
GET /orders/{id} from primary DB: sees new order
GET /orders?status=confirmed from search index: missing
/ready: 204
~~~

The API can stay ready while **search/listing capability** violates contractual freshness bounds. Measure **replication/index lag** and verify read consistency. If eventual consistency is published, lag within limits is expected behavior; exceeding limits is business degradation.

### 13.4. Worker Process Alive Yet Consuming Zero Jobs

Worker liveness passes, yet it lacks queue read permissions after a credential rotation. If the service uses queue depth and **age of oldest job** as signals, the outage is caught; if it relies only on "worker PID exists," dashboards miss thousands of stuck operations.

### 13.5. Cache Serves Stale or Wrong-Tenant Data

A CDN can boast high hit ratios and low p95 while its cache key omits **cursors/filters** or reuses data under an old token. An API returning 200 yet **returning wrong or unauthorized data** is never "business healthy." Verify correctness via **contract tests, authorization tests, and synthetic checks** beyond latency metrics.

### 13.6. Only One Region or Client Type Fails

A synthetic monitor running from a nearby datacenter succeeds, while users in another region hit DNS, CDN, or routing errors. Place vantage points in key regions, verify IPv4/IPv6 if required, and slice errors by client/API version without exploding metric cardinality.

**General lesson:** **Process** status does not represent **user journeys**, and one test journey does not represent every tenant, role, or region. Scope every signal clearly.

## 14. Designing Alerts: Right Person, Right Cause, Right Impact

If every signal triggers an "API DOWN" page, operations wastes time determining **whether it is one pod, a dependency, or a business journey**. Alerts must point to concrete actions the recipient can take.

### 14.1. Tiered Alerting Table

| Signal | Impact level to evaluate | Reasonable first action |
| --- | --- | --- |
| One pod fails liveness, others serve fine | Instance/local | Check restarts, crashes, deadlocks, OOMs |
| All pods fail readiness after deploy | Entire service may lose endpoints | Check boot failure, config, migrations, readiness policy |
| Readiness flaps continuously | Routing/stability | Check timeouts, hysteresis, dependency spikes, probe load |
| Public synthetic GET fails while pods ready | Edge/public path | Check DNS, TLS, CDN, gateway, routes, and authentication |
| Checkout success drops, catalog normal | Capability/payment | Check payment provider, inventory, business errors, retries |
| Export queue age climbs, HTTP 202 healthy | Async pipeline | Check workers, queues, object storage, dead-letter queue |
| 401/403 spikes after policy rollout | Tenant/identity/scope | Verify policy/permission changes, roll back flag if needed |
| 5xx rises on a specific release | Deployment | Compare canary/control and safe rollback options |
| Cache returns cross-tenant data | Critical security | Isolate/bypass cache, block bad responses, investigate impact scope |

Not every alert needs to wake on-call. One pod briefly unready during a rolling deploy can be expected; conversely, **unauthorized data exposure** demands immediate action even at low request volumes.

### 14.2. Avoiding Alert Storms When a Shared Dependency Fails

If a shared database goes down, dozens of services log 5xx. Layer the information:

~~~text
Database connectivity outage (infrastructure cause)
  -> Order read availability drops
  -> Order create availability drops
  -> Checkout completion drops
~~~

Operations needs both **suspected cause** and **user impact**. Alerting only "database down" lacks impact scope; firing 20 separate endpoint alerts creates noise. Group alerts by service dependency/incident and include business SLIs for fast localization.

### 14.3. Using Appropriate Delays and Thresholds

A single readiness probe failure may be jitter or a GC pause; a sustained string of failures means something else. Tune **`failureThreshold`**, timeouts, recovery conditions, and alert windows to match **realistic response characteristics**.

However, never use long debounce windows to mask critical errors. For security breaches or payment flows risking double charges, **immediate alerting/degradation** outweighs avoiding an occasional false alarm.

### 14.4. Measuring Degree of Degradation Instead of Only True/False

A synthetic checkout failing 1 out of 10 runs is neither completely unavailable nor "healthy." A good dashboard reveals:

- Error rate and **error type** by endpoint/capability.
- p50/p95/p99 latency, timeouts, retries, and saturation.
- Number of affected users/tenants/regions.
- Backlog state and business delays.
- Release/config revisions aligned with failure onset.
- Recovery trajectory after rollback, failover, or load shedding.

**A composite status is useful only if its calculation is transparent.** Never bury a broken payment capability inside a high API-wide average dominated by catalog GET traffic.

## 15. Troubleshooting Runbook: From Signal to Operational Decision

When an API malfunctions, a clear investigation sequence prevents harmful reactions like restarting the whole fleet or enabling unbounded retries.

### 15.1. Triage Flowchart

~~~mermaid
flowchart TD
    A[User reports error or alert fires] --> B{Do public requests reach service?}
    B -->|No| C[Inspect DNS, TLS, gateway, CDN, network]
    B -->|Yes| D{Instances live and ready?}
    D -->|Not live| E[Investigate crashes, deadlocks, OOMs, and restarts]
    D -->|Live yet unready| F[Inspect boot, draining, capacity, and readiness dependencies]
    D -->|Yes| G{Which business flow fails?}
    G -->|HTTP synchronous| H[Inspect dependencies, errors, latency, permissions, data]
    G -->|Async pipeline| I[Inspect queue age, workers, job states, and outbox]
    G -->|Single tenant/role| J[Inspect auth policies, cache scopes, and config]
    C --> K[Verify recovery]
    E --> K
    F --> K
    H --> K
    I --> K
    J --> K
    K --> L[Re-measure business SLIs, check side effects, and communicate]
~~~

**Never assume only a single cause.** A database glitch can trigger an API retry storm, spiking CPU and subsequently failing readiness; trace the causal chain rather than stopping at the final symptom.

### 15.2. Questions in the First 5 Minutes of an Incident

1. Do errors occur **externally** or only from an internal monitor?
2. When did it start, and does it align with a recent **release/config/migration/certificate**?
3. Does it affect **all endpoints**, one capability, one tenant/role, or one region?
4. Do requests return **503/504**, or 200 with wrong business outcomes?
5. Are operations stuck **queued/running past deadlines**?
6. Is the system causing **duplicate side effects** due to retries or restarts?
7. Is **private/cross-tenant** data being served via cache or broken permissions?
8. Can we **gracefully degrade** safely to keep independent paths serving?
9. Do we have **request IDs, trace IDs, operation IDs** to reconcile without leaking secrets?
10. Could our planned fix drop uncommitted data, duplicate jobs, or sever connections abruptly?

### 15.3. "Quick Fixes" That Can Make Incidents Worse

| Action | Risk |
| --- | --- |
| Restart all pods because Payment Provider is down | Clears caches, triggers connection storms, does not fix upstream |
| Add deep checks for all dependencies into liveness | Turns external dependency outages into service-wide restart storms |
| Disable readiness to "force pods into traffic" | Sends traffic to uninitialized instances, increasing 5xx |
| Retry all payment POSTs with new keys | Risks double-charging or duplicating business effects |
| Purge the queue when backlog grows | Loses accepted work, violating contracts |
| Return 200 from every endpoint to turn dashboards green | Hides real errors, causing clients to make wrong decisions |
| Remove authorization from synthetic tests for convenience | Probes no longer reflect real client paths |
| Enable shared caching to shed load during an incident | Risks serving cross-tenant or dangerously stale data |

An effective runbook tracks **durable confirmation points**, **retry/idempotency rules**, and **authoritative business terminal states** before replaying work or shifting traffic.

## 16. Graceful Shutdown and Zero-Downtime Deployments

During a rolling deployment, a pod may be stopped while processing requests. This moment clearly separates liveness from readiness: **the pod is alive yet actively stops taking new work**.

### 16.1. Safe Shutdown Sequence

~~~text
T0: Termination signal received.
T1: Transition readiness to false / draining state.
T2: Routing updates endpoints, accounting for propagation delay.
T3: Stop accepting new work at API/workers per policy.
T4: Finish in-flight requests or hand off/mark retryable.
T5: Durably flush recoverable operation/outbox/inbox records.
T6: Close listeners, connections, and process before grace period expires.
~~~

Exact sequencing depends on frameworks, orchestrators, load balancers, keep-alive connections, and shutdown configs. Never promise "zero new requests" the instant readiness flips; connections/requests already in flight at the router can still arrive.

### 16.2. Testing During Deployment

To verify:

- Send continuous read GETs through the gateway during a rolling build update.
- Send a POST with `Idempotency-Key` and terminate the instance after commit yet before responding.
- Test a request exceeding the graceful timeout and inspect the returned error.
- Have a worker pick up a job and stop it before/after committing side effects; test resume/dedup.
- Verify the **unready startup phase** receives no normal traffic.
- Verify one unready pod does not bring down the API while remaining ready pods have sufficient capacity.
- Measure 5xx, timeouts, retries, and backlogs throughout the rollout.

If a client times out on a POST that the server may have committed, the client needs to **look up by idempotency key/operation ID** instead of creating a new intent. This ties **operational lifecycle** directly to the **request-response contract**.

### 16.3. Autoscaling Does Not Replace Readiness or Completion

When an API autoscales from 3 to 20 pods, each new pod should receive traffic only after passing readiness. Yet adding API pods **will not fix** a dead worker pool or a rate-limited payment provider. Async systems may need to autoscale workers on **queue age/throughput**, not HTTP API CPU alone.

Conversely, scaling too aggressively during a dependency outage can open thousands of extra connections, hammering the database and slowing everything down. Pair autoscaling with concurrency limits, retry budgets, circuit breakers, and saturation monitoring.

## 17. Test Matrix: Process, Readiness, and Business Health

A test suite must prove **the three layers can change independently** while the system picks the right behavior. Tests check more than 200/503 codes; they inspect **routing, process lifecycle, business state, data, and recovery**.

| ID | Fault-injection scenario | Expected liveness | Expected readiness | Expected business/operational behavior |
| --- | --- | --- | --- | --- |
| **HL-01** | Process running normally | Pass | Pass after init | API serves valid requests |
| **HL-02** | Process booting, essential config unloaded | May pass | Fail | Instance kept out of traffic |
| **HL-03** | Slow boot yet making progress | No premature restart while startup probe within threshold | Evaluated after startup per config | Service gets allotted initialization window |
| **HL-04** | Real deadlock in core component | Liveness detects failure as designed | Usually fail | Restart policy triggered, failure evidence recorded |
| **HL-05** | Process draining | Pass | Fail | In-flight requests finished/handed off |
| **HL-06** | Single readiness blip from jitter | Liveness unaffected | Governed by thresholds/hysteresis | No restart storm |
| **HL-07** | One pod unready, other pods ready | Pod alive as actual | Faulty pod removed from routing | API keeps serving within remaining capacity |
| **HL-08** | All pods unready | Not necessarily dead | No instance receives normal traffic | Endpoint/dependency loss alert fires |
| **DP-01** | Transactional DB loses connection | Passes if process progresses | Per readiness policy | Order creation fails structurally; catalog may continue |
| **DP-02** | Payment Provider returns 503 | Never restart API for provider | Do not force whole API unready | Checkout degrades; catalog unaffected unnecessarily |
| **DP-03** | Object storage fails | Pass | Export intake API may pass | Export completion fails/retries; jobs observed |
| **DP-04** | Queue stops accepting jobs | May pass | Depends on committed intake capability | No fake 202 ACK without durable operation persistence |
| **DP-05** | Workers stop consuming queue | HTTP API may pass | HTTP API may pass | Queue age grows, completion SLI drops, alert fires |
| **DP-06** | Cache serves fresh catalog while DB read temporarily fails | Pass | Per serving capability | GETs may work, write POSTs still fail |
| **DP-07** | Payment circuit breaker open | Pass | Per capability policy | Structured fail-fast payments, avoids retry storms |
| **BZ-01** | API returns 202 for export, worker finishes later | Pass | Pass | Marked succeeded only once real result exists |
| **BZ-02** | API returns 202, worker crashes before processing | Pass | May pass | 202 not treated as completion; job recovers/fails |
| **BZ-03** | Timeout after order creation committed | Pass or depends on fault | Per instance state | Retry with same key creates no second order |
| **BZ-04** | Webhook receiver ACKs after inbox write yet worker fails | Pass | Pass | Delivery accepted differs from business processed; retries |
| **EX-01** | Public DNS/TLS fails while local probes pass | Pass | Pass | External synthetic fails, alerts outside cluster |
| **EX-02** | API v2 gateway route misconfigured | Pass | Pass | Contract tests via gateway catch it |
| **EX-03** | Only tenant `org_sun` gets wrong 403 | Pass | Pass | Detected via cohorts and policy checks |
| **EX-04** | Search index lags past freshness bound | Pass | May pass | Business read freshness alert fires |
| **SEC-01** | Tenant A data leaks to Tenant B via cache | Pass | May pass | **Critical FAIL**, never marked healthy |
| **OP-01** | Rolling deploy, new pod not yet ready | Per state | Fail until ready | Receives no traffic before boot finishes |
| **OP-02** | Graceful shutdown between committed POST and response | Passes until exit | Flips unready when draining | Recovers via idempotency, no duplicate side effects |
| **OP-03** | Deep liveness check hits failing provider | Dependency outage must not become restart storm | Per design | Tests catch misconfigured health check |

**"May"** cells must be made concrete by the application's **readiness policy**. The table is not an automatic formula dictating HTTP codes for every dependency outage; it is a catalog of scenarios requiring **explicit contract-defined expected behavior**.

### 17.1. Testing at Unit, Integration, and End-to-End Levels

| Level | What to test |
| --- | --- |
| **Unit/state machine** | Transitions startup → ready, ready → unready/draining, watchdog fail, timeouts, recovery conditions |
| **Service integration** | Simulate DB/queue/cache/provider failures; verify probe and business endpoint responses |
| **Orchestrator integration** | Verify pods restart or drop from endpoints as intended, startup probe protects slow boots |
| **External synthetic** | DNS, TLS, gateway, auth, routing, response schemas, and safe test actions |
| **Business end-to-end** | Order creation/checkout/export completion, once-only side effects, queue workers, reconciliation |
| **Chaos/failure injection** | Sever dependencies, delay responses, alter permissions, kill workers, drop connections between commit and ACK |

Do not run dangerous production tests to prove everything. Double-charge prevention belongs in sandboxes/test-doubles verifying idempotency; high-impact chaos tests must run in controlled environments under approved procedures.

### 17.2. Test Routing, Not Just Direct Pod Calls

A common mistake is curling **`/internal/health/ready`** directly, seeing 503, and assuming Kubernetes drops the pod instantaneously. Integration tests must observe **EndpointSlice/service routing** or load balancer pools, including update lag. If traffic is running, verify draining handles it per contract.

Similarly, when all pods are unready, a proxy may return 503 or 502 depending on infrastructure. **Never promise clients a single fixed HTTP code derived solely from readiness status**; test the real HTTP path end-to-end and document error contracts/fallbacks.

### 17.3. Testing False Greens and False Reds

Two vital test groups:

- **False green:** Probes report healthy while key business flows fail—e.g., export workers stuck, payment provider down, DB queries violating permissions.
- **False red:** Probes report unhealthy and drop traffic even while the API can still serve vital capabilities—e.g., recommendation engine down while catalog still serves.

A test suite checking only "service completely up" and "process killed" fails to verify the boundaries between the three states.

## 18. Runbook Matrix Across the Three Signals

A runbook for Order Platform can be structured as:

| Signal | Interpretation to avoid jumping to | Verification action |
| --- | --- | --- |
| **live 204** | "All features are working" | Check readiness, request error rates, and business outcomes |
| **live fail** | "The database is definitely down" | Inspect process, watchdog, OOMs, threads/event loop, restart history |
| **ready 503** | "Platform-wide business has failed" | Check boot/drain phase, mandatory dependencies, other ready instances |
| **ready 204** | "Every request will succeed" | Check real responses and per-route dependencies |
| **POST returns 202** | "The export is finished" | Query operation status, queue age, output file |
| **Webhook receiver returns 2xx** | "Order paid and invoice sent" | Check inbox, consumer, payment status, reconciliation |
| **High GET 200 rate** | "Checkout is fine" | Inspect checkout completion and payment success separately |
| **Completion SLO met** | "All tenants are fine" | Slice by cohort/region/role and check low-volume critical faults |

### 18.1. Concise Incident Report Example

~~~text
Incident: INC-2026-11-27-001
Scope: Payment confirmation, org_sun and part of org_moon
Start: 08:02Z
Process liveness: 100% of pods responding
Readiness: Order API receiving traffic, 3/3 pods ready
Business impact: checkout completion dropped sharply; catalog GET stable
Evidence: payment provider timeouts rising, circuit breaker open
Async operations: payment_unknown rising; reconciliation required
Immediate action: keep catalog serving, fail-fast checkout per contract
Safety: do not retry payment with a new key; do not assume fail before reconciliation
Recovery criterion: payment outcomes verified, backlog and SLIs back to target
~~~

Figures and IDs are **examples**, not a real incident report. The format emphasizes **user impact scope**, **local signals**, and **business evidence**, instead of a single `"service unhealthy"` line.

### 18.2. Incident Closure Criteria

Never close an incident merely because:

~~~text
All pods ready.
~~~

Depending on the incident, also verify:

1. End-to-end requests along client paths meet correctness criteria.
2. Errors/latency have returned to acceptable levels.
3. Backlogs and overdue operations are cleared or have an execution plan.
4. Payments/uncertain-outcome states have been **reconciled**.
5. Duplicate records or missing side effects have been remediated.
6. Any security alerts have been contained and scoped.
7. Rollouts/feature flags and dependencies are stable.

**Returning readiness is an infrastructure recovery milestone, not sole proof to close a business incident.**

## 19. Applied Scenario: Green API Yet Checkout Never Completes

An e-commerce company operates **Order Platform** on Kubernetes. The API exposes three monitoring endpoints:

~~~text
GET /internal/health/live
GET /internal/health/ready
GET /internal/health/startup
~~~

The system provides capabilities:

- **GET /v1/catalog** reads product data.
- **POST /v1/orders** creates draft orders.
- **POST /v1/orders/{id}/confirm** accepts confirmation jobs and returns **202**.
- **GET /v1/operations/{id}** checks confirmation status.
- A payment worker calls Payment Provider and handles reconciliation webhooks.

### 19.1. Incident Facts

At 09:00:

~~~text
API pods:                    6/6 Running
Liveness probe:              6/6 passing
Readiness probe:             6/6 passing
GET catalog success rate:    99.9% in illustrative period
POST order 201 success rate: 99.8%
POST confirm 202 rate:       99.9%
Payment completion:          dropped from 98% to 30%
Oldest pending operation:    rose from 10 seconds to 35 minutes
Payment Provider:            many timeouts/503s
Export worker:               normal
~~~

Operations discovers liveness is also calling Payment Provider and decides to restart all API pods as the provider returns 503. Within minutes, pod restarts spike, catalog slows down from constant cache cold-starts, and checkout still fails to complete.

A customer clicks **"Pay"** twice because the UI showed only **HTTP 202** without an operation ID or final confirmation state. Two requests go out with **two different `Idempotency-Key`s**.

Once Payment Provider recovers, old operations finish late, yet several orders end in **`payment_unknown`** needing reconciliation before confirming payment.

### 19.2. Learner Questions

1. Before operations restarted pods, what did passing liveness and readiness prove? Did they prove checkout succeeded?
2. Does a Payment Provider outage require marking **all Order API pods unready**? What decides that?
3. Why was calling Payment Provider inside liveness dangerous here?
4. Which SLIs should be separated for **POST confirm acceptance** and **checkout completion**?
5. Why is oldest pending operation age climbing to 35 minutes critical even while HTTP 202 rates remain high?
6. If business rules require payments to finish within 2 minutes, how should operations **pending for 35 minutes** be classified and handled?
7. How do you keep catalog serving while degrading checkout instead of pulling all API pods from traffic?
8. Why do two "Pay" clicks with two different `Idempotency-Key`s risk duplicate side effects?
9. When Payment Provider returns, what conditions allow marking a payment **`succeeded`**, and when must it stay **`payment_unknown/recovery_required`**?
10. Propose at least **ten tests** covering liveness, readiness, startup, dependency outages, queues, synthetic payments, duplicate requests, and graceful shutdown.
11. Design alerting to avoid 6 identical per-pod alerts while still reflecting **checkout impact**.
12. Once all pods become ready again after restarts, can the incident be closed immediately? What else must be verified?

### 19.3. Reference Answers

**Question 1:** Passing liveness means each process passed its liveness check, and passing readiness means each instance was eligible for traffic per policy. They **do not prove payment processing and reconciliation succeeded**.

**Questions 2–3:** Because Order API also serves catalog, draft creation, and async intake, Payment Provider may belong only to the **payment capability**, not mandatory **overall API readiness**. Checking the provider in liveness turns an external outage into a **restart storm** without fixing the root cause.

**Questions 4–5:** Separate **acceptance SLI** (valid requests properly recorded) from **completion SLI** (operations finishing within published deadlines). Queue age, backlog, worker errors, and `payment_unknown` expose jobs stuck after 202.

**Question 6:** Overdue operations must be tracked per policy: bounded retries if safe, transition to **failed** if failure is proven, or **`recovery_required/payment_unknown`** when side effects are uncertain. **Never mark failed merely from client timeout** when payment may actually have been captured.

**Question 7:** Keep API pods serving catalog; the payment path can **fail-fast with 503/appropriate operation status**, circuit breakers, and degradation notices. If split into separate services or routes, readiness can be scoped specifically to each service's role.

**Questions 8–9:** A new key can be interpreted by the server as a brand-new intent; without business-level guards and provider idempotency, double charging can occur. Look up the existing operation and reuse the same key for the same intent. Payments become `succeeded` only upon **authoritative proof**, never merely from sending an HTTP request.

**Questions 10–11:** Use tests HL-02/03/04/05, DP-02/04/05/07, BZ-02/03, and EX-01 from the matrix. Group alerts by Payment Provider cause and tie them to checkout completion business impact instead of paging per-pod liveness failures.

**Question 12:** No. Still verify checkout actually completes, handle overdue operations, reconcile `payment_unknown`, check duplicate side effects, and verify reconciliation reports. Pod readiness is only one recovery step.

## 20. API Design and Operations Checklist

### 20.1. Probe Design

- [ ] Liveness defined by **process ability to make progress**, not every dependency's status.
- [ ] Startup probe or equivalent allows **legitimate slow initialization** without premature restarts.
- [ ] Readiness reflects **ability to accept new traffic**, including startup and draining.
- [ ] Dependencies classified as mandatory, optional, or feature-scoped.
- [ ] Probes have measured timeouts, failure thresholds, frequencies, and overhead.
- [ ] Probe endpoints never trigger business transactions or expensive scans.
- [ ] Stack traces, tokens, connection strings, or sensitive internals are never exposed publicly.
- [ ] Tested single-pod faults, full dependency outages, and recovery to prevent false greens/false reds.

### 20.2. Business Capability Observability

- [ ] **Critical capabilities** named with verifiable success criteria.
- [ ] HTTP acceptance separated from **business completion**, especially with 202/webhooks/queues.
- [ ] SLIs/SLOs align with user journeys, not just average HTTP 200.
- [ ] Monitored queue depth, worker throughput, oldest pending age, and terminal states.
- [ ] Timeouts or 504s **are never assumed to mean "definitely uncommitted."**
- [ ] Payment/fulfillment/export flows implement **idempotency, retry budgets, and reconciliation**.
- [ ] Synthetic checks run safely in sandboxes/test identities without uncontrolled real transactions.
- [ ] External vantage points cover DNS/TLS/gateway and key regions.
- [ ] Single-tenant/role/region failures detected even when averages look healthy.
- [ ] Alerts catch **unauthorized** or contract-violating responses, not just slow responses.

### 20.3. Operations and Deployment

- [ ] Graceful shutdown flips instances **unready/draining** before stopping.
- [ ] In-flight requests/jobs finish or hand off under a recoverable policy.
- [ ] Write operations use idempotency so retries after lost responses create no duplicate side effects.
- [ ] Scaling targets the right bottleneck: HTTP CPU/RPS, queue age, or worker capacity.
- [ ] Readiness and liveness have **canary/rolling deployment test coverage**.
- [ ] Runbooks separate process faults, readiness issues, public gateways, and business dependencies.
- [ ] Capability to degrade gracefully or fail-fast without taking down healthy features.
- [ ] Alerts include owners, severity, and triage guidance, avoiding redundant noise.
- [ ] Incident closure criteria cover **business recovery, backlog/reconciliation, and security**.

## 21. Summary: Three Health Levels Cannot Substitute for One Another

A reliable API observability architecture must always separate:

| Question | Primary signal | What must not be inferred |
| --- | --- | --- |
| **Is the process alive and progressing?** | Liveness | "Every endpoint and business flow works" |
| **Should the instance take new requests?** | Readiness | "Every request is guaranteed to succeed" |
| **Has initialization completed?** | Startup probe | "End-to-end business meets all conditions" |
| **Did a user operation reach its goal?** | Business SLIs, operation state, synthetics, and telemetry | "All pods are ready" or "all secondary side effects finished" |

Core principles:

1. **Liveness should catch faults restarts can fix**, never turning dependency outages into fleet-wide restart storms.
2. **Readiness is a traffic-routing decision**, not business success status.
3. **Startup has its own goal:** avoid killing a legitimately slow-initializing process.
4. **Business capability is verified via authoritative outcomes**, not just HTTP 200/201/202.
5. **Acceptance success and completion success are distinct SLIs** for async jobs and webhooks.
6. **Each feature has distinct dependencies and degradation modes**; a payment provider fault should not needlessly break catalog reads.
7. **Observation point dictates what is proven:** local probes, external synthetics, real traffic metrics, and business reconciliation complement one another.
8. **Both overly deep and overly shallow probes carry risks**: restart storms vs. false ready.
9. **Graceful shutdown and retries/idempotency belong to the same operational story**, especially when responses drop after commits.
10. **Closing incidents must rely on business recovery**, job states, and data safety, not merely ready pod counts.

**Operational questions must always be asked at the right layer:** "Is the process progressing?", "Can this instance take new requests?", and "Can customers complete the business operations promised by the API contract?". Separating these three questions and pairing each with suitable probes, metrics, SLOs, and tests enables engineering teams to **detect the right problems, avoid harmful fixes, and recover APIs more reliably**.
