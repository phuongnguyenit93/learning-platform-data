# Warming Up Connection Pools, Caches, and Initialization Components Before Receiving Traffic

A new Pod may already have a running process and an open HTTP port yet still be unready to serve production traffic. Connection pools may not have opened enough connections, local caches remain cold, dependency clients have not completed DNS/TLS handshakes, models or metadata are not yet loaded, and critical initialization steps are still running. If the load balancer sends traffic immediately, the first requests can be slow, time out, or fail even when the application version has no bugs.

**Warm-up** is the process of preparing required resources and components before an instance receives live load. This lesson belongs to the **Sessions and Connections** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. It focuses on warming connection pools, caches, and initialization components; determining readiness timing; controlling warm-up load; observing state before opening traffic; and coordinating graceful shutdown during Kubernetes or cloud rollouts.

## 1. Why warm up before receiving traffic?

When a new instance starts, many costs occur only on first use:

- Opening connections to databases, Redis, message brokers, or external APIs.
- DNS lookups, TCP connects, TLS handshakes, and credential authentication.
- Initializing connection pools, ORM metadata, prepared statements, or HTTP clients.
- Loading frequently accessed data into local or distributed caches.
- Loading configurations, feature flags, routing tables, templates, schemas, or models.
- Initializing thread pools, workers, schedulers, and libraries with high startup cost.
- JIT compilation, class loading, or lazy initialization in the runtime.

If an instance receives full traffic the moment its process opens a port, initial requests pay all these startup costs. When many Pods start together after a deploy or scale-out, they can connect simultaneously to databases and caches, triggering a connection storm or cache stampede.

Warm-up helps:

1. Catch configuration, credential, network, and dependency errors early.
2. Pre-establish a suitable number of connections to reduce first-request latency.
3. Preload critical data to cut cache misses when traffic opens.
4. Finish required initialization steps before accepting requests.
5. Reduce latency spikes during rollouts or autoscaling.
6. Provide evidence for readiness to decide whether the instance qualifies to serve.

Warm-up does not guarantee every request is fast. Caches can expire, connections can drop, dependencies can degrade, and fresh data still needs fetching. The goal is preparing critical components within reasonable bounds while ensuring fallbacks exist if resources are unready or lost later.

## 2. Distinguishing startup, readiness, and liveness

Kubernetes uses three probe types to manage Pod lifecycles. They answer three different questions:

| Probe | Question | Meaning on failure |
|---|---|---|
| Startup probe | Has the application finished initial startup? | Kubelet keeps waiting within configured limits; once exceeded, container restarts |
| Readiness probe | Can the instance accept production requests right now? | Pod is marked NotReady and typically removed from Service endpoints |
| Liveness probe | Is the process alive and able to keep running? | Container restarts after enough consecutive probe failures |

Readiness is the right place to reflect mandatory warm-up status. A process may have started yet still return NotReady while building pools, loading critical caches, or fetching essential configs. Once mandatory conditions pass, the app flips readiness to Ready.

Never use liveness to check every dependency. If a database briefly drops connectivity, a database-dependent liveness probe can restart all Pods simultaneously, making recovery much harder. Liveness should detect hung or unrecoverable processes; readiness signals ability to serve traffic; startup probes protect slow-starting apps.

### Readiness states should be explicitly designed

| State | Example | Receive production traffic? |
|---|---|---|
| Starting | Process starting, reading configs and initializing runtime | No |
| Initializing | Creating pools, loading metadata, or connecting mandatory dependencies | No |
| Warming | Loading caches or running warm-up workload | Per policy; open only after mandatory parts pass |
| Ready | Mandatory conditions met; requests can be served | Yes |
| Degraded | An optional dependency is unavailable, but fallback works | Possibly, per policy |
| Draining | Rejecting new requests; finishing active requests/connections | No new requests |
| Failed | Unable to serve safely or initialization failed | No |

Do not hold a Pod NotReady forever just because a non-critical cache has not populated yet. Classify components into mandatory and optional, defining timeouts and fallbacks for each.

## 3. Ordering initialization before warm-up

Warm-up needs a clear dependency order. For example, you cannot run cache-warming queries before loading database config and opening valid connections.

A reference sequence:

1. Load and validate required configs, secrets, certificates, and feature flags.
2. Initialize runtime, thread pools, HTTP clients, and serializers.
3. Resolve DNS and verify connectivity to mandatory dependencies.
4. Create connection pools and test connections with lightweight, safe operations.
5. Initialize ORM metadata, prepared statements, or needed client state.
6. Load critical data/configs into caches.
7. Run internal smoke checks with zero side effects.
8. Mark readiness Ready once all mandatory conditions pass.
9. Continue optional background warm-up if the app can serve safely before caches are full.

~~~text
Container starts
      |
      v
Load and validate config/secrets
      |
      v
Initialize runtime and clients
      |
      v
Connect dependencies / create pools
      |
      v
Warm critical cache and metadata
      |
      v
Run safe readiness checks
      |
      v
Readiness = Ready
      |
      v
Receive production traffic
~~~

Database migrations should generally run as a separate release step or controlled Job, not concurrently during startup across every replica. If the application requires a new schema, verify migration completed compatibly before allowing new Pods to go Ready.

## 4. Warming up connection pools

Connection pools reuse connections to databases or dependencies to avoid opening a fresh connection per request. Pools maintain a minimum idle count, grow under load, and close idle connections per settings.

When a new Pod starts, the pool may start empty. The first request waits for connection creation, authentication, TLS handshake, and sometimes session initialization. If many requests arrive at once, they queue up or force the pool to open many connections simultaneously.

Pool warm-up typically includes:

- Pre-opening a number of idle connections sized for expected initial load.
- Verifying connectivity with a lightweight check such as a session check or simple read-only query.
- Confirming the pool can acquire and release connections.
- Initializing critical metadata or prepared statements if needed.
- Measuring connection acquire latency and idle/active counts.

### Avoid opening the full maximum pool at startup

Opening maximum connections on every Pod simultaneously can trigger a connection storm. If each Pod has a max pool of 40 and a rollout adds 20 Pods, potential connections spike by 800, excluding other services.

Estimate total maximum connections:

$$
C_{total} \approx N_{pods} \times C_{pool,max} + C_{other}
$$

Where:

- `N_pods`: Pods running concurrently, including `maxSurge` and rollout replicas.
- `C_pool,max`: per-Pod connection cap.
- `C_other`: connections from workers, migration jobs, admins, monitoring, and other services.

This cap must sit below real database capacity with headroom for failover and operations. Include autoscaled peak replica counts, not just steady-state replicas.

### Tuning pools by goal

| Parameter | Meaning | Considerations |
|---|---|---|
| Minimum idle | Minimum idle connections pool tries to maintain | Too high wastes connections under low load |
| Maximum pool size | Max connections per instance | Sum across all Pods must not exceed DB capacity |
| Connection timeout | Time a request waits to borrow a connection | Too long hangs requests; too short fails brief bursts |
| Idle timeout | Time before closing idle connections | Must align with database/proxy timeouts |
| Max lifetime | Maximum age of a connection | Rotates connections before infrastructure drops them |
| Validation/keepalive | Checks if a connection is still usable | Avoids stale connections without excessive query overhead |
| Acquisition metric | Wait time and borrow counts | Detects pool exhaustion and contention |

Exact values depend on driver, pool library, database proxy, and workload. Never copy one pool config across all services without measuring connection usage and latency.

### Warm-up queries must be safe

Warm-up queries should be:

- Read-only, time-bounded, and small in data size.
- Free of long locks or full production table scans.
- Never creating transactions, orders, payments, or events.
- Warming only genuinely critical query paths.
- Concurrency-limited so multiple Pods do not hammer one resource at once.

A lightweight connectivity check like `SELECT 1` verifies basic connectivity, yet it does not prove business queries, table permissions, indexes, or prepared statements are ready. Run representative smoke queries only when needed and load-controlled.

## 5. Warming up HTTP clients and dependency connections

Beyond databases, apps call Redis, brokers, internal services, payment providers, or partner APIs. HTTP clients may need to initialize connection pools, DNS, TLS sessions, proxy configs, and auth tokens.

Steps to consider:

- Initialize shared HTTP clients instead of creating one per request.
- Configure total and per-host connection limits.
- Verify DNS and TLS to critical dependencies.
- Refresh tokens or fetch credentials securely.
- Issue a read-only health/smoke request if the dependency supports one.
- Configure sensible timeouts, retries, and circuit breakers.
- Monitor connection reuse, handshakes, request latency, and auth failures.

Never call real data-creating APIs just to warm up. For example, never submit real payment, shipment, or email requests to test connectivity. Use health/read-only endpoints or designated test sandboxes.

If an optional dependency fails, the app can still become Ready if a proper fallback exists. For instance, a search service can serve basic results if the recommendation service is temporarily down. However, if the primary database is mandatory for business requests, readiness must reflect inability to serve safely.

## 6. Warming up caches

Caches keep hot data to reduce latency and load on origin stores. When a new instance starts, local caches start empty. Even with a shared cache like Redis where data already exists, the new Pod's client pool still needs initialization; if caches are partitioned by instance or version, data may also need preloading.

Cache warm-up can include:

- Loading high-frequency keys.
- Loading metadata, catalogs, configs, or small lookup tables.
- Preloading data required for critical endpoints.
- Preparing cache serialization/deserialization or compiled templates.
- Pre-fetching a curated set of records.

### Choosing what data to warm

Do not scan the entire database to warm a cache if most data is rarely accessed. Select data by:

1. Access frequency and criticality.
2. Cache-miss cost and origin query latency.
3. Data size and memory budget.
4. Change rate/TTL and freshness requirements.
5. Tenant/region/locale scope served.
6. Ability to reload without impacting the origin store.

For example, a checkout service can warm regional tax rules, shipping method catalogs, and payment method metadata. It does not need to pre-warm every customer's entire order history.

### Local cache vs. shared cache

| Cache type | Examples | How to warm | Key considerations |
|---|---|---|---|
| Local/in-process | Caffeine, in-memory maps, app caches | Each Pod loads needed keys locally | New Pods start cold; scale-out multiplies origin reads |
| Distributed/shared | Redis, Memcached, or managed caches | Populate shared cache or verify keys exist | Manage cache keys/versions, TTLs, and write load |
| CDN/edge cache | Static assets, response caches | Preload URLs or let traffic warm edges | Purge/invalidation and versioned cache keys |
| Runtime cache | JIT, class metadata, templates/regex | Exercise representative paths or precompile | Warm-up does not replace load testing; varies across runtimes |

A shared Redis cache may already be warm while local caches inside new Pods start cold. Know which cache layers each request path reads and warm at the right layer.

## 7. Preventing cache stampedes on multi-instance startup

A cache stampede occurs when many concurrent requests notice a missing or expired key and simultaneously query the origin. Rollouts or scale-outs create the same hazard: many new Pods warm the same key set at once, overloading the database or origin API.

Mitigations:

- Cap warm-up workers per Pod and cluster-wide.
- Batch keys and add jitter to warm-up timing.
- Use single-flight/request coalescing so a key loads only once concurrently within scope.
- Use distributed locks only when cross-instance coordination is genuinely required; set leases and handle dead lock owners.
- Use stale-while-revalidate for data tolerant of brief staleness.
- Jitter TTLs so keys do not expire simultaneously.
- Rate-limit and concurrency-limit origin reads.
- Monitor cache misses, load rates, origin queries, and warm-up duration.

Do not use distributed locks as a blanket default for every cache miss. Badly designed locks create bottlenecks or leave keys stuck locked. For many apps, in-process single-flight plus origin rate limiting suffices; reach for distributed coordination only when cluster-wide deduplication is essential.

## 8. Cache data must match versions and freshness

Warm-up can load stale data, wrong-tenant data, or payloads incompatible with a new release. Manage keys, schemas, and invalidation explicitly.

Principles:

- Include appropriate namespaces/versions in cache keys when formats or semantics change.
- Never share keys across tenants if isolation is required.
- Align TTLs and invalidation with data mutation rates.
- Never warm sensitive data into unprotected caches.
- Ensure old and new releases do not overwrite each other's cache entries with incompatible formats.
- Define fallbacks when cache misses, caches become unavailable, or warm-up fails.
- Avoid treating caches as the primary source of truth when canonical data lives in a database.

Example versioned keys:

~~~text
checkout:v3:shipping-rules:region-01
checkout:v3:payment-methods:tenant-42
~~~

When changing cache structures, populate the new key namespace and gradually switch readers. Never delete old keys while older versions still rely on them for rollback.

### Cache warming can amplify stale data

If warm-up reads from an asynchronous replica, data may lag. If read-after-write consistency is required, read from an appropriately consistent source or omit that data from pre-warming until eligible. For configuration data, track versions or timestamps so you know which snapshot the cache loaded.

## 9. Warming up other initialization components

Beyond pools and caches, many components carry significant startup costs. Identify which directly affect requests and which can defer.

| Component | Warm-up example | Suggested readiness condition |
|---|---|---|
| Runtime/JIT | Run representative code paths, load classes/modules | No critical init failures remain; no need to wait for full JIT optimization |
| ORM/metadata | Load entity mappings, verify schema compatibility | Metadata valid and critical queries runnable |
| Templates/serialization | Compile templates, initialize serializers | Mandatory formats ready |
| TLS/certificates | Load trust stores, build clients, verify handshakes | Valid credentials, critical dependencies reachable |
| DNS/service discovery | Resolve hostnames, fetch endpoints | Required endpoints present; refresh on DNS changes |
| Feature flags/config | Fetch config snapshot and validate schema | Valid config or defined fallback present |
| Models/ML artifacts | Load model, verify checksum, allocate memory | Mandatory models loaded and inference smoke check passes |
| Schedulers/workers | Register handlers, verify queue subscriptions | Worker ready without prematurely running duplicate jobs |
| Search/index clients | Init client and check index/version | Dependency and needed indexes reachable |

Do not stuff all warm-up inside constructors if it blocks startup, prevents timeouts, or hides concurrency limits. Structure initialization into discrete steps with states, timeouts, and metrics.

## 10. When should readiness flip to Ready?

Readiness must reflect the service's ability to fulfill its contract. Classify items:

- **Critical initialization:** until finished, requests cannot be processed correctly; Pod must stay NotReady.
- **Optional warm-up:** can continue after accepting traffic; requests succeed via cache misses or safe fallbacks.
- **Background optimization:** improves performance but is not required to serve.

Examples:

| Component | Classification | Policy |
|---|---|---|
| Mandatory configs and secrets | Critical | Stay NotReady if missing or invalid |
| Primary database connection | Critical for DB-backed APIs | Stay NotReady if business requests cannot run |
| Minimum pool connections | Critical or partially critical | Wait for minimum pool; do not wait for max pool |
| Tax rules cache | Critical without valid fallback | Ready only once valid or verified fallback active |
| Recommendations cache | Optional if skippable | Ready with fallback; warm in background |
| User history cache | Optional/on-demand | Do not pre-scan all data |
| JIT for rare endpoints | Optimization | Do not hold Pod NotReady indefinitely |
| Optional telemetry exporter | Usually optional | Do not block business traffic on exporter failure unless mandated |

Set timeouts per step and for total warm-up. If a critical step fails, report a clear reason, remain NotReady, and retry with backoff or let the orchestrator restart per policy. If an optional step fails, log/record metrics and proceed with the defined fallback.

## 11. Kubernetes probes and lifecycle example

The manifest below illustrates a Deployment with separate startup, readiness, and liveness probes. The app manages internal warm-up state and responds accordingly on each endpoint.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v3
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
~~~

Meaning of the example:

- `/startupz` succeeds once base startup crosses the point needed for subsequent checks.
- `/readyz` succeeds only once critical components are warmed and the instance can take traffic.
- `/livez` verifies the process is alive; it should not depend on all external services.
- `/drain` instructs the app to stop accepting new requests and handle running requests per shutdown policy.
- `minReadySeconds` lets the Deployment wait for Pods to stay Ready for an interval before considering rollout progress stable.

These endpoints are application-implemented contracts, not built-in Kubernetes endpoints. `startupProbe` gives slow-starting apps longer startup time without premature liveness/readiness checks. `terminationGracePeriodSeconds` must cover draining and connection closure; `preStop` must finish inside the grace period. Tune real settings by warm-up times, timeouts, retries, and workload type.

Never run heavy queries inside a readiness probe because kubelet polls probes repeatedly. Readiness endpoints should read internal state updated by a warm-up coordinator rather than re-running warm-up on every probe.

## 12. Application warm-up logic pattern

A warm-up coordinator can track mandatory steps, timeouts, and outcomes. Pseudocode:

~~~text
state = STARTING

initialize_config_and_secrets()
initialize_runtime_clients()

state = INITIALIZING
pool = create_connection_pool()
pool.open_minimum_idle_connections()
pool.validate_connections()

initialize_required_metadata()

state = WARMING
warm_critical_cache_with_rate_limit()
run_read_only_smoke_checks()

if all_critical_steps_succeeded:
    state = READY
else:
    state = FAILED_OR_RETRYING

background_warm_optional_cache()
~~~

Readiness handler simply reads state:

~~~text
GET /readyz
  if state == READY and required_dependencies_available:
      return 200
  else:
      return 503 with reason
~~~

In real code, prevent race conditions when multiple goroutines/threads update state using proper synchronization. Readiness failure reasons should carry category codes without leaking secrets, connection strings, or sensitive data to callers.

### Timeouts and retries

Every warm-up step needs:

- Individual timeout and overall deadline.
- Retry count or bounded retry policy.
- Exponential backoff and jitter for transient dependencies.
- Metrics for attempts, duration, and outcome.
- Expiration behavior: fail startup, hold NotReady, or transition to degraded per policy.

Never retry indefinitely on bad credentials or incompatible schemas. Permanent config errors must surface immediately so bad releases halt early.

## 13. Limiting warm-up concurrency and rate

When rolling out many Pods, warm-up can place heavy load on databases, Redis, or upstream APIs. Bound concurrency both inside each Pod and across the total number of warming Pods.

Measures:

- Use `maxSurge` to cap how many new Pods start at once in Rolling Updates.
- Cap concurrent connection openings during pool warming.
- Batch cache keys and rate-limit loads.
- Add jitter so Pods do not execute warm-up simultaneously.
- Use semaphores or worker pools to bound warm-up tasks.
- Apply quotas or rate limits at dependencies if needed to protect systems.
- Monitor DB connections, cache ops, CPU, I/O, and warm-up duration.
- Do not scale warm-up workers past origin store capacity.

### Calculating connection budgets during rollout

Suppose a Deployment has 12 replicas, max pool 20 connections per Pod, and `maxSurge` of 2. During rollout, up to 14 Pods of this workload can coexist. Potential connection budget for this service alone is:

$$
14 \times 20 = 280\ \text{connections}
$$

If pools open only 5 minimum idle connections at startup, initial usage is lower, yet traffic bursts can still drive pools up to max. Add connections from other services, migrations, monitoring, and admin tools before finalizing pool sizes.

### Warm-up must not starve production traffic

If warm-up queries run concurrently with live requests and exhaust connections, they can degrade the service before warm-up even finishes. Use separate pools/priorities or cap warm-up resources where appropriate. For heavy workloads, prebuild data in a dedicated job or use snapshots/precomputed data before opening new Pods.

## 14. Warm-up in Rolling Update, Blue-Green, and Canary

Warm-up is part of release readiness, not a separate deployment strategy. Coordination depends on how the new version receives traffic.

| Strategy | How to warm up | Controls needed |
|---|---|---|
| Recreate | Initialize pools/caches for new version before opening endpoints | Downtime possible while old version stopped; warm-up must be fast and bounded |
| Rolling Update | New Pods warm before Ready; only then replace old endpoints | `maxSurge`, `maxUnavailable`, connection budgets, and schema compatibility |
| Blue-Green | Warm all of Green while Blue still serves; cut over only after Green passes gates | Green can generate substantial DB/cache load even before receiving user traffic |
| Canary | Warm candidate before sending initial small traffic slice | Avoid turning Canary's first user requests into uncontrolled warm-up; compare post-warm metrics with stable |

### Rolling Update

With Rolling Update, readiness probes act as a key gate. New Pods enter Service endpoints only after critical warm-up finishes. If Pods go Ready too early, first requests hit cache misses or trigger sudden pool growth. If warm-up takes too long, rollouts drag out and old Pods bear load longer; budget capacity and rollout deadlines accordingly.

### Blue-Green

Green can be warmed with synthetic requests or curated key lists prior to cutover. If Green shares Redis/databases with Blue, warm-up still consumes resources and can alter shared cache state. Separate cache namespaces or confirm format compatibility.

### Canary

Warming candidate before raising traffic makes Canary metrics better reflect steady-state behavior. However, do not ignore cold-start behavior entirely: production scale-outs will keep creating cold Pods. Measure warm-up duration and early-Pod latency separately while keeping readiness gating intact.

## 15. Warm-up during autoscaling and scale-to-zero

Autoscaling spins up new Pods when load rises. If each Pod needs 30 seconds to warm pools/caches, the system lacks effective capacity during that window even after HPA/KEDA adds replicas.

Mitigations:

- Maintain minimum replicas sized for baseline load if cold starts are long.
- Gate readiness so new Pods do not take traffic before warm-up completes.
- Use schedule-based or leading-indicator pre-scaling for cyclical workloads.
- Optimize initialization and shrink data needed for warm-up.
- Use shared caches or precomputed snapshots where applicable.
- Cap scale-up rates and max replicas to match dependency capacity.
- Measure Pod-creation-to-Ready time and time to reach steady-state latency.

With scale-to-zero, cold starts are inherent to the design. Decide whether users tolerate startup latency; if not, retain minimum replicas or use activation/prewarming mechanisms. Readiness prevents traffic from hitting unready Pods, but it does not eliminate cold start latency.

## 16. Graceful shutdown and connection draining

Warm-up prepares new instances; proper shutdown protects old instances during rollouts or scale-downs. When a Pod terminates, stop accepting new requests, finish in-flight work, and close pools/clients cleanly.

Typical sequence:

1. Receive drain/termination signal.
2. Flip readiness to NotReady so endpoint controllers/load balancers stop sending new requests.
3. Stop taking new work from queues or schedulers.
4. Wait for active requests/transactions to complete within bounds.
5. ACK or requeue messages under safe semantics; never ACK before work truly commits.
6. Close connection pools, HTTP clients, and workers.
7. Exit the process before the termination grace period expires.

Readiness removal and load balancer propagation are rarely instantaneous. Handle late-arriving requests, keep-alive connections, HTTP/2 streams, and long-lived connections. For workers, graceful shutdown must coordinate visibility timeouts, leases, heartbeats, and idempotency to avoid duplicate execution.

Never close pools immediately upon SIGTERM while requests/transactions remain active. Conversely, never wait forever, as the Pod will be SIGKILLed when the grace period expires.

## 17. Observing warm-up state

Warm-up needs dedicated metrics to show which step slows Pods down or pressures dependencies.

| Category | Suggested metrics/logs | Question |
|---|---|---|
| Startup | Process start to startup complete duration | Does the runtime boot reliably? |
| Readiness | Container start to Ready time; readiness failures | Does warm-up gate traffic at the right time? |
| Connection pool | Active, idle, pending acquires, acquire latency, creation/errors | Does the pool hold enough connections without exhaustion? |
| Database | Connection count, query latency, lock waits, CPU/IO | Is warm-up overloading the database? |
| Cache | Warmed key count, hit/miss, warm duration, origin load rate | Are critical caches populated? |
| Dependency client | DNS/TLS/connect errors, connection reuse, request latency | Are clients ready with valid credentials? |
| Initialization | Step durations, retry counts, failure reasons | Which step drags out or fails? |
| Traffic | Request count/latency/errors by Pod age or release | Are initial post-Ready requests slow? |
| Shutdown | Drain duration, in-flight requests, active connections at exit | Do old Pods shut down cleanly? |

Attach release ID, Pod identity, and warm-up phase to telemetry. Avoid using user IDs, cache keys, or message IDs as metric labels due to unbounded cardinality. Use controlled traces/logs for individual debugging.

### Essential dashboard panels

- Pods by state: Starting, Warming, Ready, Degraded, and Draining.
- Startup-to-ready time distribution by release.
- Connection pool active/idle/pending and acquire p95/p99.
- Cache warm progress, hit ratio, and origin read rate.
- Latency/error rate of newly Ready Pods vs. warmed Pods.
- Database connection counts and rollout load.
- Warm-up failures or timeout counts.
- Drain duration and remaining in-flight requests at Pod termination.

Do not look solely at Ready status. A Pod can be Ready yet suffer low cache hit ratios or high connection acquire latency; track both cold-start and steady-state behavior.

## 18. Common failures and remediation

| Symptom | Possible cause | Remediation |
|---|---|---|
| Pod goes Ready quickly yet first requests are slow | Readiness only checks process/port | Gate readiness on critical warm-up steps |
| Pod stays NotReady too long | Warm-up scans too much data or optional dependency failed | Split critical/optional, bound batches, set timeouts |
| DB connections spike after deploy | Every Pod opens max pool at once | Limit `maxSurge`, minimum idle, creation concurrency, and total budget |
| Cache misses spike on rollout | New Pods have cold local caches | Warm hot keys, rate-limit loads, keep fallbacks |
| DB overloaded during warm-up | Heavy warm queries or many Pods loading same data | Shrink batches/concurrency, stagger warm-up, or use precomputed snapshots |
| Readiness flapping | Probe queries flaky dependency or timeout too tight | Readiness reads internal state; tune timeouts/hysteresis |
| Liveness restarts Pods en masse | Liveness depends on external DB/API | Decouple liveness from dependency health |
| New cache overwrites old format | Two releases share unversioned keys | Namespace keys by schema/release and keep compatibility window |
| Pod terminates mid-request | Short grace period or broken drain | Flip readiness false, stop new admission, drain in-flight, close pool with deadline |
| Warm-up passes yet fails under real load | Warmed only one tiny request without testing concurrency | Load-test and ramp traffic in stages |

## 19. Lab exercise: warming up Checkout API before opening traffic

**Context:** `checkout-api` v2 deploys via Rolling Update on Kubernetes. The service uses PostgreSQL, Redis, and an internal pricing service. New Pods must initialize connection pools, warm shipping-rule caches, and verify the pricing client before accepting requests.

### Part A — Define readiness criteria

1. List critical vs. optional dependencies.
2. Determine pool minimum idle, maximum size, and total connection budget including `maxSurge`.
3. Select cache keys to warm, TTLs, version namespaces, and data sources.
4. Set per-step and total warm-up timeouts.
5. Define startup, readiness, liveness, and drain endpoints.

### Part B — Implement warm-up

1. At process start, load configs/secrets and initialize shared clients.
2. Open minimum idle DB connections and verify with read-only operations.
3. Initialize Redis/pricing clients and verify DNS/TLS/auth.
4. Warm small batches of frequent shipping rules with rate limiting.
5. Run smoke checks without creating orders, payments, or events.
6. Switch readiness to Ready once all critical steps pass.

### Part C — Rollout and observe

1. Start Rolling Update with capacity-appropriate `maxSurge`.
2. Confirm new Pods in Warming state receive zero production traffic.
3. Monitor startup-to-ready time, connection counts, cache hit/miss, and DB load.
4. Once Ready, compare request latency of new Pods against already-warmed Pods.
5. Continue rollout only while SLOs and dependency loads stay within thresholds.

### Part D — Failure testing and shutdown

1. In staging, slow down the pricing service or make Redis unavailable.
2. Verify readiness follows policy: stay NotReady if critical, or Degraded if valid fallback exists.
3. Launch a new Pod to observe retry/backoff and timeouts.
4. Terminate a Pod serving requests; verify draining and connection pool shutdown.
5. Reconcile that zero requests were dropped, no transactions hung, and no messages were ACKed prematurely.

### Results log

| Item | Evidence to capture |
|---|---|
| Initialization plan | Critical/optional list, ordering, and timeouts |
| Connection pool | Min idle, max size, total connection budget, acquire latency |
| Cache | Key scope/version, warmed key count, duration, hit ratio, origin load |
| Dependencies | DNS/TLS/auth checks, health, and fallback |
| Readiness | Time to Ready, NotReady reasons, probe failures |
| Rollout | `maxSurge`/`maxUnavailable`, Warming/Ready Pod counts, release ID |
| Production impact | p95/p99, error rate, DB/cache load before and after warm-up |
| Failure test | Dependency faults, timeouts, retries, degraded behavior |
| Shutdown | Drain duration, in-flight requests, pool close outcome |

## 20. Lab completion criteria

Learners complete the lesson when they can:

1. Explain why new instances need warm-up before receiving traffic.
2. Distinguish startup, readiness, and liveness probes and choose proper checks for each.
3. Design initialization ordering across configs, clients, connection pools, caches, and smoke checks.
4. Estimate connection budgets across replicas, `maxSurge`, and maximum pool sizes.
5. Warm connection pools without triggering connection storms or heavy queries.
6. Select hot cache keys, warm in batches, and prevent cache stampedes.
7. Distinguish local caches, distributed caches, CDNs, and runtime caches.
8. Classify critical vs. optional components and define timeouts/fallbacks.
9. Coordinate warm-up across Recreate, Rolling Update, Blue-Green, Canary, and autoscaling.
10. Design graceful shutdown, request draining, and safe connection closure.
11. Track startup-to-ready, pools, caches, dependencies, and latency by release.
12. Practice detecting and handling warm-up failures before opening traffic.

Warm-up succeeds when applications receive traffic only after mandatory conditions pass, while preparation itself stays bounded so dependencies are never overloaded. Readiness, connection pools, caches, and initialization must be designed together; graceful shutdown completes the lifecycle by letting old instances leave traffic safely once the new version is ready.
